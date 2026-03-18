from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

from limpiar_kairos import EXPECTED_FILES, KairosProcessor
from generar_sql_kairos import SqlGenerator

PROJECT_ROOT = Path(__file__).resolve().parent
INPUT_DIR = PROJECT_ROOT / "input"
OUTPUT_DIR = PROJECT_ROOT / "output"
SQL_DIR = PROJECT_ROOT / "sql"
LOGS_DIR = PROJECT_ROOT / "logs"
ARCHIVE_DIR = PROJECT_ROOT / "archive"
CONFIG_PATH = PROJECT_ROOT / "config.json"

DEFAULT_CONFIG = {
    "user": "sysadmin",
    "ip": "172.16.16.102",
    "block_size": 1000,
    "archive_previous_runs": True,
    "clean_output_before_run": True,
    "open_result_folders": False,
}


def ensure_config() -> dict:
    if not CONFIG_PATH.exists():
        CONFIG_PATH.write_text(json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2), encoding="utf-8")
        return DEFAULT_CONFIG.copy()
    data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    merged = DEFAULT_CONFIG.copy()
    merged.update(data)
    return merged


def archive_previous_run() -> None:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    for folder in (OUTPUT_DIR, SQL_DIR, LOGS_DIR):
        if folder.exists() and any(folder.iterdir()):
            dest = ARCHIVE_DIR / f"{folder.name}_{timestamp}"
            if dest.exists():
                shutil.rmtree(dest)
            shutil.copytree(folder, dest)


def clear_folder(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for child in folder.iterdir():
        if child.is_file() or child.is_symlink():
            child.unlink()
        else:
            shutil.rmtree(child)


def validate_inputs() -> None:
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    missing = [name for name in EXPECTED_FILES if not (INPUT_DIR / name).exists()]
    if missing:
        raise FileNotFoundError(
            "Faltan archivos en la carpeta input:\n - " + "\n - ".join(missing) +
            "\n\nCopia tus 7 CSV en la carpeta input y vuelve a ejecutar."
        )


def write_run_summary() -> None:
    resumen = {
        "fecha_ejecucion": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "input": str(INPUT_DIR),
        "output": str(OUTPUT_DIR),
        "sql": str(SQL_DIR),
        "logs": str(LOGS_DIR),
    }
    (LOGS_DIR / "ejecucion.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    try:
        cfg = ensure_config()
        validate_inputs()
        if cfg["archive_previous_runs"]:
            archive_previous_run()
        if cfg["clean_output_before_run"]:
            for folder in (OUTPUT_DIR, SQL_DIR, LOGS_DIR):
                clear_folder(folder)

        print("=" * 60)
        print("KAIROS AUTOMATIZACIÓN")
        print("=" * 60)
        print("FASE 1: Limpieza de CSV")
        processor = KairosProcessor(INPUT_DIR, OUTPUT_DIR, LOGS_DIR)
        processor.run()

        print("FASE 2: Generación de SQL")
        generator = SqlGenerator(
            input_dir=OUTPUT_DIR,
            output_dir=SQL_DIR,
            logs_dir=LOGS_DIR,
            user=cfg["user"],
            ip=cfg["ip"],
            block_size=int(cfg["block_size"]),
        )
        generator.run()
        write_run_summary()

        print("=" * 60)
        print("PROCESO TERMINADO CORRECTAMENTE")
        print(f"CSV limpios : {OUTPUT_DIR}")
        print(f"SQL generado: {SQL_DIR}")
        print(f"Logs        : {LOGS_DIR}")
        print("=" * 60)
        return 0
    except Exception as exc:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        (LOGS_DIR / "error_pipeline.txt").write_text(str(exc), encoding="utf-8")
        print("\nERROR EN EL PIPELINE")
        print(str(exc))
        print(f"Se guardó detalle en: {LOGS_DIR / 'error_pipeline.txt'}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
