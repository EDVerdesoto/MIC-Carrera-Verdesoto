"""
Compara YOLOv8n y YOLO11n sobre el mismo conjunto de validacion.

Metricas reportadas:
  - Precision
  - Recall
  - F1-score
  - mAP@50
  - mAP@50-95

Por defecto evalua las nueve clases del dataset, igual que durante el
entrenamiento. Para medir solamente la localizacion de bandejas agrupando todas
las clases, use --no-class-aware.

Ejemplos:
    python demo.py
    python demo.py --device 0 --batch 16
    python demo.py --plots
    python demo.py --no-class-aware
    python demo.py --strict
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_MODELS = (
    SCRIPT_DIR / "runs" / "auditai_20260716_150607" / "weights" / "best.pt",
    SCRIPT_DIR / "runs" / "auditai_20260509_184456" / "weights" / "best.pt",
)
# Evaluacion independiente del dataset usado durante el entrenamiento.
DEFAULT_DATA = SCRIPT_DIR / "data_inspections.yaml"
DEFAULT_OUTPUT = SCRIPT_DIR / "runs" / "comparison_trained"
DEFAULT_MIN_PRECISION = 0.95
IMAGE_EXTENSIONS = {".bmp", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}


@dataclass(frozen=True)
class ModelMetrics:
    model: str
    run: str
    weights: str
    precision: float
    recall: float
    f1_score: float
    map50: float
    map50_95: float
    min_precision_required: float
    requirement_met: bool


def resolve_path(value: str | Path, base: Path = SCRIPT_DIR) -> Path:
    """Resuelve rutas relativas respecto a la carpeta de demo.py."""
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (base / path).resolve()


def find_validation_images(data_yaml: Path) -> list[Path]:
    """Valida la configuracion y devuelve las imagenes del split `val`."""
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError("Falta PyYAML. Instale las dependencias de Ultralytics.") from exc

    try:
        config = yaml.safe_load(data_yaml.read_text(encoding="utf-8")) or {}
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise RuntimeError(f"No se pudo leer el dataset YAML: {data_yaml}") from exc

    if "val" not in config:
        raise RuntimeError(f"El archivo {data_yaml} no define el split 'val'.")

    dataset_root = config.get("path")
    if dataset_root:
        dataset_root = resolve_path(dataset_root, data_yaml.parent)
    else:
        dataset_root = data_yaml.parent

    val_entries = config["val"]
    if isinstance(val_entries, (str, Path)):
        val_entries = [val_entries]

    if not isinstance(val_entries, list) or not val_entries:
        raise RuntimeError("El split 'val' debe ser una ruta o una lista de rutas.")

    images: list[Path] = []
    for entry in val_entries:
        val_path = resolve_path(entry, dataset_root)
        if val_path.is_dir():
            images.extend(
                path
                for path in val_path.rglob("*")
                if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
            )
        elif val_path.is_file() and val_path.suffix.lower() == ".txt":
            for line in val_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line:
                    images.append(resolve_path(line, val_path.parent))
        elif val_path.is_file() and val_path.suffix.lower() in IMAGE_EXTENSIONS:
            images.append(val_path)
        else:
            raise RuntimeError(f"No existe la ruta de validacion: {val_path}")

    images = sorted(set(images))
    if not images:
        raise RuntimeError("El split de validacion no contiene imagenes.")

    missing_labels = []
    for image_path in images:
        parts = list(image_path.parts)
        try:
            images_index = len(parts) - 1 - parts[::-1].index("images")
        except ValueError:
            continue
        parts[images_index] = "labels"
        label_path = Path(*parts).with_suffix(".txt")
        if not label_path.exists():
            missing_labels.append(label_path)

    if missing_labels:
        example = missing_labels[0]
        raise RuntimeError(
            f"Faltan {len(missing_labels)} etiquetas de validacion. Ejemplo: {example}"
        )

    return images


def harmonic_f1(precision: float, recall: float) -> float:
    """Calcula F1 a partir de la precision y el recall globales."""
    denominator = precision + recall
    return 0.0 if denominator == 0.0 else 2.0 * precision * recall / denominator


def training_run_name(model_path: Path) -> str:
    """Obtiene el nombre del run desde runs/<run>/weights/best.pt."""
    if model_path.parent.name.lower() == "weights":
        return model_path.parent.parent.name
    return model_path.stem


def architecture_name(model: Any, model_path: Path) -> str:
    """Obtiene un nombre legible como YOLOv8n o YOLO11n desde el checkpoint."""
    model_yaml = getattr(model.model, "yaml", {}) or {}
    checkpoint = getattr(model, "ckpt", None) or {}
    train_args = checkpoint.get("train_args") or {}
    architecture = model_yaml.get("yaml_file") or train_args.get("model") or model_path.stem
    architecture = Path(str(architecture)).stem.lower()

    if architecture.startswith("yolov8"):
        return "YOLOv8" + architecture.removeprefix("yolov8")
    if architecture.startswith("yolo11"):
        return "YOLO11" + architecture.removeprefix("yolo11")
    return architecture


def evaluate_model(
    model_path: Path,
    data_yaml: Path,
    output_dir: Path,
    min_precision: float,
    args: argparse.Namespace,
) -> ModelMetrics:
    """Ejecuta la validacion Ultralytics y normaliza sus metricas."""
    from ultralytics import YOLO

    model = YOLO(str(model_path))
    model_name = architecture_name(model, model_path)
    run_name = training_run_name(model_path)
    validation: Any = model.val(
        data=str(data_yaml),
        split="val",
        imgsz=args.imgsz,
        batch=args.batch,
        conf=args.conf,
        iou=args.iou,
        device=args.device or None,
        workers=args.workers,
        single_cls=not args.class_aware,
        plots=args.plots,
        project=str(output_dir),
        name=f"{model_name}_{run_name}",
        exist_ok=True,
        verbose=False,
    )

    precision = float(validation.box.mp)
    recall = float(validation.box.mr)
    f1_score = harmonic_f1(precision, recall)

    return ModelMetrics(
        model=model_name,
        run=run_name,
        weights=str(model_path),
        precision=precision,
        recall=recall,
        f1_score=f1_score,
        map50=float(validation.box.map50),
        map50_95=float(validation.box.map),
        min_precision_required=min_precision,
        requirement_met=precision >= min_precision,
    )


def print_comparison(results: list[ModelMetrics], class_aware: bool) -> None:
    """Imprime una tabla comparable y la comprobacion no funcional."""
    mode = "localizacion de bandejas (una clase)" if not class_aware else "deteccion sensible a clases"
    print("\n" + "=" * 100)
    print(f"COMPARACION YOLO - {mode}")
    print("=" * 100)
    print(
        f"{'Modelo':<18} {'Precision':>11} {'Recall':>11} {'F1-score':>11} "
        f"{'mAP@50':>11} {'mAP@50-95':>13} {'Req. 95%':>11}"
    )
    print("-" * 100)

    for item in results:
        status = "CUMPLE" if item.requirement_met else "NO CUMPLE"
        print(
            f"{item.model:<18} {item.precision:>10.2%} {item.recall:>10.2%} "
            f"{item.f1_score:>10.2%} {item.map50:>10.2%} "
            f"{item.map50_95:>12.2%} {status:>11}"
        )

    print("=" * 100)
    for item in results:
        relation = ">=" if item.requirement_met else "<"
        print(
            f"{item.model}: Precision {item.precision:.2%} {relation} "
            f"{item.min_precision_required:.2%} -> "
            f"{'CUMPLE' if item.requirement_met else 'NO CUMPLE'} el requisito no funcional."
        )
        print(f"  Run: {item.run}")

    best = max(results, key=lambda item: item.map50_95)
    print(f"Mejor mAP@50-95: {best.model} ({best.map50_95:.2%})")


def save_results(
    results: list[ModelMetrics],
    output_dir: Path,
    data_yaml: Path,
    image_count: int,
    args: argparse.Namespace,
) -> tuple[Path, Path]:
    """Guarda un reporte reutilizable en JSON y CSV."""
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "metrics_comparison.json"
    csv_path = output_dir / "metrics_comparison.csv"

    report = {
        "dataset": str(data_yaml),
        "validation_images": image_count,
        "evaluation_mode": "class_aware" if args.class_aware else "tray_localization_single_class",
        "configuration": {
            "imgsz": args.imgsz,
            "batch": args.batch,
            "conf": args.conf,
            "iou": args.iou,
            "min_precision": args.min_precision,
        },
        "models": [asdict(item) for item in results],
    }
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    fieldnames = list(asdict(results[0]).keys())
    with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(asdict(item) for item in results)

    return json_path, csv_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compara YOLOv8n y YOLO11n con metricas de deteccion.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--models",
        nargs="+",
        default=[str(path) for path in DEFAULT_MODELS],
        help="Pesos .pt que se evaluaran sobre el mismo dataset.",
    )
    parser.add_argument("--data", default=str(DEFAULT_DATA), help="Archivo data.yaml del dataset.")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="Directorio de reportes.")
    parser.add_argument("--min-precision", type=float, default=DEFAULT_MIN_PRECISION)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument(
        "--conf",
        type=float,
        default=0.001,
        help="Confianza minima; 0.001 conserva predicciones para calcular curvas mAP.",
    )
    parser.add_argument("--iou", type=float, default=0.7, help="IoU usado por NMS.")
    parser.add_argument("--device", default="", help="Dispositivo: vacio=auto, cpu o indice CUDA (ej. 0).")
    parser.add_argument("--workers", type=int, default=0, help="Workers del dataloader (0 es estable en Windows).")
    parser.add_argument("--plots", action="store_true", help="Genera graficos de validacion de Ultralytics.")
    parser.add_argument(
        "--class-aware",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Evalua las nueve clases; use --no-class-aware para medir solo localizacion.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Devuelve codigo 2 si algun modelo no alcanza la precision minima.",
    )
    return parser.parse_args()


def validate_args(args: argparse.Namespace) -> tuple[list[Path], Path, Path, list[Path]]:
    if not 0.0 <= args.min_precision <= 1.0:
        raise RuntimeError("--min-precision debe estar entre 0 y 1.")
    if not 0.0 <= args.conf <= 1.0:
        raise RuntimeError("--conf debe estar entre 0 y 1.")
    if not 0.0 <= args.iou <= 1.0:
        raise RuntimeError("--iou debe estar entre 0 y 1.")
    if args.imgsz <= 0 or args.batch <= 0 or args.workers < 0:
        raise RuntimeError("imgsz y batch deben ser positivos; workers no puede ser negativo.")

    model_paths = [resolve_path(path) for path in args.models]
    missing_models = [path for path in model_paths if not path.is_file()]
    if missing_models:
        raise RuntimeError("No se encontraron los modelos: " + ", ".join(map(str, missing_models)))

    data_yaml = resolve_path(args.data)
    if not data_yaml.is_file():
        raise RuntimeError(f"No se encontro el archivo del dataset: {data_yaml}")

    output_dir = resolve_path(args.output)
    validation_images = find_validation_images(data_yaml)
    return model_paths, data_yaml, output_dir, validation_images


def main() -> int:
    args = parse_args()

    try:
        from ultralytics import YOLO  # noqa: F401
    except ImportError:
        print("ERROR: Instale Ultralytics con: pip install ultralytics", file=sys.stderr)
        return 1

    try:
        model_paths, data_yaml, output_dir, validation_images = validate_args(args)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Dataset: {data_yaml}")
    print(f"Imagenes de validacion: {len(validation_images)}")
    print(f"Precision minima requerida: {args.min_precision:.2%}")
    print("Modo: " + ("sensible a clases" if args.class_aware else "localizacion de bandejas (single_cls)"))

    results: list[ModelMetrics] = []
    errors: list[str] = []
    for index, model_path in enumerate(model_paths, start=1):
        print(
            f"\n[{index}/{len(model_paths)}] Evaluando "
            f"{training_run_name(model_path)} ({model_path})..."
        )
        try:
            results.append(
                evaluate_model(
                    model_path=model_path,
                    data_yaml=data_yaml,
                    output_dir=output_dir,
                    min_precision=args.min_precision,
                    args=args,
                )
            )
        except Exception as exc:  # Ultralytics puede emitir errores de datos, CUDA o pesos.
            message = f"{model_path.name}: {exc}"
            errors.append(message)
            print(f"ERROR al evaluar {message}", file=sys.stderr)

    if not results:
        return 1

    print_comparison(results, args.class_aware)
    json_path, csv_path = save_results(results, output_dir, data_yaml, len(validation_images), args)
    print(f"\nJSON: {json_path}")
    print(f"CSV:  {csv_path}")

    if errors:
        print("\nLa comparacion quedo incompleta:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1

    if args.strict and any(not item.requirement_met for item in results):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
