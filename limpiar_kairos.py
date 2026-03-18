from __future__ import annotations

import argparse
import csv
import json
import logging
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

EXPECTED_FILES = [
    "1 AccionesTerapeuticas.csv",
    "2 Productos.csv",
    "3 Laboratorios.csv",
    "4 Lineas.csv",
    "5 Presentaciones.csv",
    "6 Precios.csv",
    "7 AccionesTerapeuticasProductos.csv",
]

KEEP_EMPTY_COLUMNS = {
    "1 AccionesTerapeuticas.csv": [],
    "2 Productos.csv": ["ORIGEN", "PSICOFARMACO", "CONDICIONVENTA", "ESTUPEFACIENTE", "CERTIFICADO"],
    "3 Laboratorios.csv": ["LOCALIDAD", "SECCION", "PROVINCIA", "CODIGOPOSTAL", "FAX", "WEB"],
    "4 Lineas.csv": ["DIRECCION", "LOCALIDAD", "CIUDAD", "SECCION", "PROVINCIA", "CODIGOPOSTAL", "TELEFONOS", "FAX", "WEB"],
    "5 Presentaciones.csv": ["USO", "PAMI", "IOMA", "SIFAR", "REGISTRO"],
    "6 Precios.csv": [],
    "7 AccionesTerapeuticasProductos.csv": ["ESPECIFICACION", "VIAADMINISTRACION", "MEDIO"],
}

READ_ENCODINGS = ["utf-8-sig", "utf-8", "cp1252", "latin1"]
WRITE_ENCODING = "utf-8-sig"


class KairosProcessor:
    def __init__(self, input_dir: Path, output_dir: Path, logs_dir: Path) -> None:
        self.input_dir = input_dir
        self.output_dir = output_dir
        self.logs_dir = logs_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.summary: List[Dict[str, object]] = []

        log_file = self.logs_dir / "proceso_kairos.log"
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s | %(levelname)s | %(message)s",
            handlers=[
                logging.FileHandler(log_file, encoding="utf-8"),
                logging.StreamHandler(),
            ],
        )
        self.logger = logging.getLogger("kairos.cleaner")

    def run(self) -> None:
        self.logger.info("Iniciando limpieza de archivos Kairos")
        self.validate_input_files()

        productos_df = self._read_standard_csv(self.input_dir / "2 Productos.csv")
        if "CLAVE" not in productos_df.columns:
            raise ValueError("2 Productos.csv no tiene la columna CLAVE")
        claves_validas = set(productos_df["CLAVE"].astype(str).str.strip())

        acciones_rows = self._read_two_column_special(self.input_dir / "1 AccionesTerapeuticas.csv")
        acciones_rows, cambios_1 = self._clean_rows(acciones_rows, file_name="1 AccionesTerapeuticas.csv")
        self._write_csv(self.output_dir / "1 AccionesTerapeuticas.csv", ["CLAVE", "DESCRIPCION"], acciones_rows)
        self._add_summary("1 AccionesTerapeuticas.csv", len(acciones_rows), len(acciones_rows), 0, cambios_1)

        self._process_standard_file("2 Productos.csv")
        self._process_standard_file("3 Laboratorios.csv")
        self._process_standard_file("4 Lineas.csv")
        self._process_presentaciones()
        self._process_standard_file("6 Precios.csv")
        self._process_relaciones(claves_validas)

        self._write_reports()
        self.logger.info("Limpieza finalizada")

    def validate_input_files(self) -> None:
        missing = [name for name in EXPECTED_FILES if not (self.input_dir / name).exists()]
        if missing:
            raise FileNotFoundError("Faltan archivos en input: " + ", ".join(missing))

    def _read_text_with_best_encoding(self, path: Path) -> tuple[str, str]:
        raw = path.read_bytes()
        last_error: Exception | None = None
        for enc in READ_ENCODINGS:
            try:
                return raw.decode(enc), enc
            except UnicodeDecodeError as e:
                last_error = e
        raise ValueError(f"No se pudo decodificar {path.name}: {last_error}")

    def _read_two_column_special(self, path: Path) -> List[Dict[str, str]]:
        text, used_encoding = self._read_text_with_best_encoding(path)
        lines = text.splitlines()
        if not lines:
            raise ValueError(f"El archivo {path.name} está vacío")
        header = lines[0].strip("\ufeff\r\n")
        if header != "CLAVE,DESCRIPCION":
            raise ValueError(f"Encabezado inesperado en {path.name}: {header}")
        self.logger.info("Leído %s con codificación %s", path.name, used_encoding)

        rows: List[Dict[str, str]] = []
        for line in lines[1:]:
            line = line.rstrip("\n\r")
            if not line.strip():
                continue
            left, sep, right = line.partition(",")
            if not sep:
                left, right = line, ""
            rows.append({"CLAVE": left, "DESCRIPCION": right})
        return rows

    def _read_standard_csv(self, path: Path) -> pd.DataFrame:
        last_error: Exception | None = None
        for enc in READ_ENCODINGS:
            try:
                df = pd.read_csv(
                    path,
                    dtype=str,
                    encoding=enc,
                    engine="python",
                    keep_default_na=False,
                )
                self.logger.info("Leído %s con codificación %s", path.name, enc)
                return df
            except Exception as e:
                last_error = e
        raise ValueError(f"No se pudo leer {path.name}: {last_error}")

    def _fix_mojibake(self, text: str) -> tuple[str, int]:
        repaired = text
        changes = 0
        if any(marker in text for marker in ("Ã", "Â", "â€", "ðŸ")):
            for source_enc in ("cp1252", "latin1"):
                try:
                    candidate = text.encode(source_enc).decode("utf-8")
                    if candidate != text:
                        repaired = candidate
                        changes += 1
                        break
                except Exception:
                    continue
        return repaired, changes

    def _sanitize_value(self, value: object, keep_empty: bool, file_name: str, col_name: str) -> Tuple[str, int]:
        if value is None:
            if file_name == "2 Productos.csv" and col_name == "IMPUESTO":
                return "0.00", 1
            return ("" if keep_empty else "null", 1)

        text = str(value)
        changes = 0

        if "\ufeff" in text:
            text = text.replace("\ufeff", "")
            changes += 1

        text, ch = self._fix_mojibake(text)
        changes += ch

        if "'" in text:
            text = text.replace("'", " ")
            changes += 1

        stripped = text.strip()
        if stripped != text:
            text = stripped
            changes += 1

        if text.lower() in {"nan", "none", "<na>", "nat"}:
            text = ""
            changes += 1

        if file_name == "2 Productos.csv" and col_name == "IMPUESTO":
            if text == "" or text.lower() == "null":
                return "0.00", changes + 1
            return text, changes

        if file_name == "5 Presentaciones.csv" and col_name == "CODIGOBARRAS":
            if text == "":
                return "0", changes + 1
            return text, changes

        if text == "":
            return ("" if keep_empty else "null", changes + 1)

        return text, changes

    def _clean_rows(self, rows: List[Dict[str, str]], file_name: str) -> Tuple[List[Dict[str, str]], int]:
        keep_empty_cols = set(KEEP_EMPTY_COLUMNS.get(file_name, []))
        total_changes = 0
        cleaned_rows: List[Dict[str, str]] = []
        for row in rows:
            new_row: Dict[str, str] = {}
            for col, val in row.items():
                keep_empty = col in keep_empty_cols
                clean_val, ch = self._sanitize_value(val, keep_empty=keep_empty, file_name=file_name, col_name=col)
                total_changes += ch
                new_row[col] = clean_val
            cleaned_rows.append(new_row)
        return cleaned_rows, total_changes

    def _process_standard_file(self, file_name: str) -> None:
        df = self._read_standard_csv(self.input_dir / file_name)
        rows = df.to_dict(orient="records")
        before = len(rows)
        rows, changes = self._clean_rows(rows, file_name=file_name)
        self._write_csv(self.output_dir / file_name, list(df.columns), rows)
        self._add_summary(file_name, before, len(rows), 0, changes)
        self.logger.info("Procesado %s", file_name)

    def _process_presentaciones(self) -> None:
        file_name = "5 Presentaciones.csv"
        df = self._read_standard_csv(self.input_dir / file_name)
        rows = df.to_dict(orient="records")
        before = len(rows)
        changes = 0
        for row in rows:
            if row.get("DESCUENTO", "") != "0":
                row["DESCUENTO"] = "0"
                changes += 1
            cb = str(row.get("CODIGOBARRAS", "")).strip()
            row["CODIGOBARRAS"] = cb if cb else "0"
            changes += 1
        rows, extra_changes = self._clean_rows(rows, file_name=file_name)
        changes += extra_changes
        self._write_csv(self.output_dir / file_name, list(df.columns), rows)
        self._add_summary(file_name, before, len(rows), 0, changes)
        self.logger.info("Procesado %s", file_name)

    def _process_relaciones(self, claves_validas: set[str]) -> None:
        file_name = "7 AccionesTerapeuticasProductos.csv"
        df = self._read_standard_csv(self.input_dir / file_name)
        rows = df.to_dict(orient="records")
        before = len(rows)
        filtered = [r for r in rows if str(r.get("CLAVEPRODUCTO", "")).strip() in claves_validas]
        removed = before - len(filtered)
        filtered, changes = self._clean_rows(filtered, file_name=file_name)
        self._write_csv(self.output_dir / file_name, list(df.columns), filtered)
        self._add_summary(file_name, before, len(filtered), removed, changes)
        self.logger.info("Procesado %s | eliminados=%s", file_name, removed)

    def _write_csv(self, path: Path, fieldnames: List[str], rows: List[Dict[str, str]]) -> None:
        with path.open("w", encoding=WRITE_ENCODING, newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)

    def _add_summary(self, file_name: str, rows_in: int, rows_out: int, rows_deleted: int, changes: int) -> None:
        self.summary.append(
            {
                "archivo": file_name,
                "registros_entrada": rows_in,
                "registros_salida": rows_out,
                "registros_eliminados": rows_deleted,
                "cambios_aplicados": changes,
            }
        )

    def _write_reports(self) -> None:
        pd.DataFrame(self.summary).to_csv(self.logs_dir / "resumen_limpieza.csv", index=False, encoding=WRITE_ENCODING)
        with (self.logs_dir / "resumen_limpieza.json").open("w", encoding="utf-8") as f:
            json.dump(self.summary, f, ensure_ascii=False, indent=2)
        lines = ["RESUMEN DE LIMPIEZA KAIROS", "=" * 40, ""]
        for item in self.summary:
            lines.extend(
                [
                    f"Archivo: {item['archivo']}",
                    f"  Registros de entrada : {item['registros_entrada']}",
                    f"  Registros de salida  : {item['registros_salida']}",
                    f"  Registros eliminados : {item['registros_eliminados']}",
                    f"  Cambios aplicados    : {item['cambios_aplicados']}",
                    "",
                ]
            )
        (self.logs_dir / "resumen_limpieza.txt").write_text("\n".join(lines), encoding="utf-8")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Limpieza automática de archivos Kairos")
    parser.add_argument("--input", default="input", help="Carpeta con CSV de entrada")
    parser.add_argument("--output", default="output", help="Carpeta con CSV limpios")
    parser.add_argument("--logs", default="logs", help="Carpeta de logs")
    return parser


def main() -> None:
    parser = build_arg_parser()
    args = parser.parse_args()
    base_dir = Path(__file__).resolve().parent
    processor = KairosProcessor(
        input_dir=(base_dir / args.input).resolve(),
        output_dir=(base_dir / args.output).resolve(),
        logs_dir=(base_dir / args.logs).resolve(),
    )
    processor.run()


if __name__ == "__main__":
    main()
