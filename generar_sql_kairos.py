from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

READ_ENCODINGS = ["utf-8-sig", "utf-8", "cp1252", "latin1"]
EXPECTED_FILES = [
    "1 AccionesTerapeuticas.csv",
    "2 Productos.csv",
    "3 Laboratorios.csv",
    "4 Lineas.csv",
    "5 Presentaciones.csv",
    "6 Precios.csv",
    "7 AccionesTerapeuticasProductos.csv",
]


def read_csv_rows(path: Path) -> tuple[list[dict[str, str]], list[str], str]:
    last_error: Exception | None = None
    for enc in READ_ENCODINGS:
        try:
            with path.open("r", encoding=enc, newline="") as f:
                reader = csv.DictReader(f)
                return [dict(row) for row in reader], reader.fieldnames or [], enc
        except Exception as e:
            last_error = e
    raise ValueError(f"No se pudo leer {path.name}: {last_error}")


def sql_literal(value: object) -> str:
    if value is None:
        return "NULL"
    text = str(value).replace("\ufeff", "").strip()
    if text == "":
        return "NULL"
    if text.lower() in {"nan", "null", "none", "<na>", "nat"}:
        return "NULL"
    text = text.replace("'", "''")
    return f"'{text}'"


@dataclass(frozen=True)
class SqlSpec:
    input_file: str
    output_file: str
    table_name: str
    target_columns: list[str]
    row_builder: Callable[[dict[str, str], int, str, str, str], list[object]]


def build_row_acciones(row: dict[str, str], idx: int, timestamp: str, user: str, ip: str) -> list[object]:
    return [row.get("CLAVE"), row.get("DESCRIPCION"), timestamp, user, ip]


def build_row_productos(row: dict[str, str], idx: int, timestamp: str, user: str, ip: str) -> list[object]:
    impuesto = row.get("IMPUESTO")
    if str(impuesto).strip().lower() in {"", "nan", "null", "none"}:
        impuesto = "0.00"
    return [
        row.get("CLAVE"),
        row.get("DESCRIPCION"),
        row.get("LABORATORIOPRODUCTOR"),
        row.get("LABORATORIOCOMERCIALIZADOR"),
        row.get("ORIGEN"),
        row.get("PSICOFARMACO"),
        row.get("CONDICIONVENTA"),
        row.get("ESTUPEFACIENTE"),
        row.get("CERTIFICADO"),
        impuesto,
        timestamp,
        user,
        ip,
    ]


def build_row_laboratorios(row: dict[str, str], idx: int, timestamp: str, user: str, ip: str) -> list[object]:
    return [
        row.get("CLAVE"), row.get("ABREVIATURA"), row.get("DESCRIPCION"), row.get("DIRECCION"), row.get("LOCALIDAD"),
        row.get("CIUDAD"), row.get("SECCION"), row.get("PROVINCIA"), row.get("CODIGOPOSTAL"), row.get("TELEFONOS"),
        row.get("FAX"), row.get("WEB"), timestamp, user, ip,
    ]


def build_row_lineas(row: dict[str, str], idx: int, timestamp: str, user: str, ip: str) -> list[object]:
    return [
        idx, row.get("CLAVELABORATORIO"), row.get("CLAVELINEA"), row.get("ABREVIATURA"), row.get("DESCRIPCION"),
        row.get("DIRECCION"), row.get("LOCALIDAD"), row.get("CIUDAD"), row.get("SECCION"), row.get("PROVINCIA"),
        row.get("CODIGOPOSTAL"), row.get("TELEFONOS"), row.get("FAX"), row.get("WEB"), timestamp, user, ip,
    ]


def build_row_presentaciones(row: dict[str, str], idx: int, timestamp: str, user: str, ip: str) -> list[object]:
    return [
        row.get("CLAVEPRODUCTO"), row.get("CLAVEPRESENTACION"), row.get("ORDEN"), row.get("DESCRIPCION"),
        row.get("FACTORFRACCION"), row.get("USO"), row.get("PAMI"), row.get("TROQUEL"), row.get("IOMA"),
        row.get("SIFAR"), row.get("DESCUENTO"), row.get("CODIGOBARRAS"), row.get("REGISTRO"), timestamp, user, ip,
    ]


def build_row_precios(row: dict[str, str], idx: int, timestamp: str, user: str, ip: str) -> list[object]:
    return [
        idx, row.get("CLAVEPRODUCTO"), row.get("CLAVEPRESENTACION"), row.get("FECHAINGRESO"), row.get("FECHAVIGENCIA"),
        row.get("PRECIOFABRICA"), row.get("PRECIOPUBLICO"), row.get("PRECIOFABRICA12"), row.get("PRECIOPUBLICO12"),
        row.get("PRECIOFABRICA17"), row.get("PRECIOPUBLICO17"), row.get("PRECIOFABRICA18"), row.get("PRECIOPUBLICO18"),
        row.get("PRECIOFABRICA19"), row.get("PRECIOPUBLICO19"), timestamp, user, ip,
    ]


def build_row_relaciones(row: dict[str, str], idx: int, timestamp: str, user: str, ip: str) -> list[object]:
    return [
        idx, row.get("CLAVEACCIONTERAPEUTICA"), row.get("CLAVEPRODUCTO"), row.get("ESPECIFICACION"),
        row.get("VIAADMINISTRACION"), row.get("MEDIO"), row.get("IMPORTANCIA"), timestamp, user, ip,
    ]


SQL_SPECS = [
    SqlSpec("1 AccionesTerapeuticas.csv", "1_acciones_terap.sql", "sch_clinica.tbl_kairo_accion_terapeutica",
            ["kairo_accion_terapeutica_cod", "kairo_accion_terapeutica_dsc", "kairo_accion_terapeutica_fcreacion", "kairo_accion_terapeutica_usrcreacion", "kairo_accion_terapeutica_ipcreacion"], build_row_acciones),
    SqlSpec("2 Productos.csv", "2_productos.sql", "sch_clinica.tbl_kairo_producto",
            ["kairo_producto_cod", "kairo_producto_dsc", "kairo_producto_labpro", "kairo_producto_labcom", "kairo_producto_origen", "kairo_producto_psicofarmaco", "kairo_producto_conven", "kairo_producto_estupefaciente", "kairo_producto_certificado", "kairo_producto_impuesto", "kairo_producto_fcreacion", "kairo_producto_usrcreacion", "kairo_producto_ipcreacion"], build_row_productos),
    SqlSpec("3 Laboratorios.csv", "3_laboratorios.sql", "sch_clinica.tbl_kairo_laboratorio",
            ["kairo_laboratorio_cod", "kairo_laboratorio_abr", "kairo_laboratorio_dsc", "kairo_laboratorio_direccion", "kairo_laboratorio_localidad", "kairo_laboratorio_ciudad", "kairo_laboratorio_seccion", "kairo_laboratorio_provincia", "kairo_laboratorio_codpos", "kairo_laboratorio_telefono", "kairo_laboratorio_fax", "kairo_laboratorio_web", "kairo_laboratorio_fcreacion", "kairo_laboratorio_usrcreacion", "kairo_laboratorio_ipcreacion"], build_row_laboratorios),
    SqlSpec("4 Lineas.csv", "4_lineas.sql", "sch_clinica.tbl_kairo_lab_linea",
            ["kairo_lab_linea_cod", "kairo_lab_linea_labcod", "kairo_lab_linea_lcod", "kairo_lab_linea_abr", "kairo_lab_linea_dsc", "kairo_lab_linea_direccion", "kairo_lab_linea_localidad", "kairo_lab_linea_ciudad", "kairo_lab_linea_seccion", "kairo_lab_linea_provincia", "kairo_lab_linea_codpos", "kairo_lab_linea_telefono", "kairo_lab_linea_fax", "kairo_lab_linea_web", "kairo_lab_linea_fcreacion", "kairo_lab_linea_usrcreacion", "kairo_lab_linea_ipcreacion"], build_row_lineas),
    SqlSpec("5 Presentaciones.csv", "5_presentaciones.sql", "sch_clinica.tbl_kairo_pro_presentacion",
            ["kairo_pro_presentacion_procod", "kairo_pro_presentacion_precod", "kairo_pro_presentacion_orden", "kairo_pro_presentacion_dsc", "kairo_pro_presentacion_facfra", "kairo_pro_presentacion_uso", "kairo_pro_presentacion_pami", "kairo_pro_presentacion_troquel", "kairo_pro_presentacion_ioma", "kairo_pro_presentacion_sifar", "kairo_pro_presentacion_dscto", "kairo_pro_presentacion_codbar", "kairo_pro_presentacion_registro", "kairo_pro_presentacion_fcreacion", "kairo_pro_presentacion_usrcreacion", "kairo_pro_presentacion_ipcreacion"], build_row_presentaciones),
    SqlSpec("6 Precios.csv", "6_precios.sql", "sch_clinica.tbl_kairo_precio",
            ["kairo_precio_cod", "kairo_precio_procod", "kairo_precio_precod", "kairo_precio_fingreso", "kairo_precio_fvigencia", "kairo_precio_prefab", "kairo_precio_prepub", "kairo_precio_prefab12", "kairo_precio_prepub12", "kairo_precio_prefab17", "kairo_precio_prepub17", "kairo_precio_prefab18", "kairo_precio_prepub18", "kairo_precio_prefab19", "kairo_precio_prepub19", "kairo_precio_fcreacion", "kairo_precio_usrcreacion", "kairo_precio_ipcreacion"], build_row_precios),
    SqlSpec("7 AccionesTerapeuticasProductos.csv", "7_acciones_tera_prod.sql", "sch_clinica.tbl_kairo_accter_pro",
            ["kairo_accter_pro_cod", "kairo_accter_pro_atcod", "kairo_accter_pro_procod", "kairo_accter_pro_esp", "kairo_accter_pro_viaadm", "kairo_accter_pro_medio", "kairo_accter_pro_importancia", "kairo_accter_pro_fcreacion", "kairo_accter_pro_usrcreacion", "kairo_accter_pro_ipcreacion"], build_row_relaciones),
]


class SqlGenerator:
    def __init__(self, input_dir: Path, output_dir: Path, logs_dir: Path, user: str, ip: str, block_size: int = 1000, timestamp: str | None = None) -> None:
        self.input_dir = input_dir
        self.output_dir = output_dir
        self.logs_dir = logs_dir
        self.user = user
        self.ip = ip
        self.block_size = block_size
        self.timestamp = timestamp or datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.summary: list[dict[str, object]] = []

    def run(self) -> None:
        self._validate_files()
        for spec in SQL_SPECS:
            self._generate_file(spec)
        self._write_reports()

    def _validate_files(self) -> None:
        missing = [name for name in EXPECTED_FILES if not (self.input_dir / name).exists()]
        if missing:
            raise FileNotFoundError("Faltan archivos CSV limpios: " + ", ".join(missing))

    def _generate_file(self, spec: SqlSpec) -> None:
        rows, _, used_encoding = read_csv_rows(self.input_dir / spec.input_file)
        out_path = self.output_dir / spec.output_file
        total_rows = len(rows)
        null_cells = 0
        blocks = 0
        header_sql = f"INSERT INTO {spec.table_name} (\n" + ",\n".join(f"    {col}" for col in spec.target_columns) + "\n) VALUES\n"
        with out_path.open("w", encoding="utf-8") as f:
            if total_rows == 0:
                f.write(f"-- Archivo sin registros: {spec.input_file}\n")
            else:
                for start in range(0, total_rows, self.block_size):
                    blocks += 1
                    chunk = rows[start:start + self.block_size]
                    f.write(header_sql)
                    value_lines = []
                    for offset, row in enumerate(chunk, start=start + 1):
                        values = spec.row_builder(row, offset, self.timestamp, self.user, self.ip)
                        null_cells += sum(1 for v in values if sql_literal(v) == "NULL")
                        value_lines.append("(" + ", ".join(sql_literal(v) for v in values) + ")")
                    f.write(",\n".join(value_lines))
                    f.write(";\n\n")
        self.summary.append({
            "archivo_csv": spec.input_file,
            "archivo_sql": spec.output_file,
            "tabla_destino": spec.table_name,
            "registros": total_rows,
            "bloques": blocks,
            "campos_null": null_cells,
            "codificacion_lectura": used_encoding,
        })

    def _write_reports(self) -> None:
        (self.logs_dir / "resumen_sql.json").write_text(json.dumps(self.summary, ensure_ascii=False, indent=2), encoding="utf-8")
        with (self.logs_dir / "resumen_sql.csv").open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["archivo_csv", "archivo_sql", "tabla_destino", "registros", "bloques", "campos_null", "codificacion_lectura"])
            writer.writeheader()
            writer.writerows(self.summary)
        total = sum(int(x["registros"]) for x in self.summary)
        lines = ["RESUMEN DE GENERACIÓN SQL", "=" * 35, f"Total general de registros: {total}", ""]
        for item in self.summary:
            lines.extend([
                f"CSV          : {item['archivo_csv']}",
                f"SQL          : {item['archivo_sql']}",
                f"Tabla        : {item['tabla_destino']}",
                f"Registros    : {item['registros']}",
                f"Bloques      : {item['bloques']}",
                f"Campos NULL  : {item['campos_null']}",
                "",
            ])
        (self.logs_dir / "resumen_sql.txt").write_text("\n".join(lines), encoding="utf-8")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Genera archivos SQL robustos para Kairos a partir de CSV limpios")
    parser.add_argument("--input-dir", type=Path, default=Path("output"))
    parser.add_argument("--output-dir", type=Path, default=Path("sql"))
    parser.add_argument("--logs-dir", type=Path, default=Path("logs"))
    parser.add_argument("--user", type=str, default="sysadmin")
    parser.add_argument("--ip", type=str, default="172.16.16.102")
    parser.add_argument("--block-size", type=int, default=1000)
    parser.add_argument("--timestamp", type=str, default=None)
    return parser


def main() -> None:
    parser = build_arg_parser()
    args = parser.parse_args()
    generator = SqlGenerator(args.input_dir, args.output_dir, args.logs_dir, args.user, args.ip, args.block_size, args.timestamp)
    generator.run()
    print(f"SQL generado en: {args.output_dir.resolve()}")


if __name__ == "__main__":
    main()
