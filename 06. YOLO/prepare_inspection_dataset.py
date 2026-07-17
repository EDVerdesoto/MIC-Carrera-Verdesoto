"""Descarga capturas de inspection y crea etiquetas YOLO desde la base activa.

La operacion de base de datos es estrictamente de solo lectura. Cada imagen se
extrae de screenshot_url en video_minute y cada etiqueta se construye con los
bounding boxes de inspection_details.

Las cajas almacenadas fueron generadas por el modelo desplegado. Por tanto, el
resultado es un dataset de pseudo-etiquetas y no reemplaza una validacion con
anotaciones manuales independientes.

Uso:
    python prepare_inspection_dataset.py
    python prepare_inspection_dataset.py --workers 8 --retries 3
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from pathlib import Path

import cv2
import psycopg2
from dotenv import load_dotenv


SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
ENV_FILE = PROJECT_ROOT / "03. Server" / "AuditAIServer" / ".env"
DEFAULT_OUTPUT = SCRIPT_DIR / "dataset_inspections"

CLASS_NAMES = (
    "tomato",
    "lettuce",
    "onion",
    "pickles",
    "pepper",
    "bacon",
    "ketchup",
    "mayo",
    "jalapeno",
)
CLASS_IDS = {name: index for index, name in enumerate(CLASS_NAMES)}


@dataclass(frozen=True)
class Box:
    class_id: int
    xmin: int
    ymin: int
    xmax: int
    ymax: int


@dataclass(frozen=True)
class InspectionSample:
    inspection_id: int
    video_url: str
    second: float
    model_version: str | None
    boxes: tuple[Box, ...]


@dataclass(frozen=True)
class DownloadResult:
    inspection_id: int
    split: str
    image: str | None
    label: str | None
    width: int | None
    height: int | None
    status: str
    error: str | None = None


READ_QUERY = """
SELECT
    i.id,
    i.screenshot_url,
    i.video_minute,
    i.model_version,
    c.name,
    d.bbox_xmin,
    d.bbox_ymin,
    d.bbox_xmax,
    d.bbox_ymax
FROM public.inspection AS i
JOIN public.inspection_details AS d ON d.inspection_id = i.id
JOIN public.food_category AS c ON c.id = d.category_id
WHERE i.screenshot_url IS NOT NULL
  AND i.screenshot_url NOT IN ('', 'N/A')
  AND d.bbox_xmin IS NOT NULL
  AND d.bbox_ymin IS NOT NULL
  AND d.bbox_xmax IS NOT NULL
  AND d.bbox_ymax IS NOT NULL
  AND d.bbox_xmax > d.bbox_xmin
  AND d.bbox_ymax > d.bbox_ymin
ORDER BY i.id, c.id
"""


def load_samples() -> tuple[list[InspectionSample], int]:
    """Lee inspecciones con una transaccion read-only y conserva las de 9 cajas."""
    load_dotenv(ENV_FILE)
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError(f"DATABASE_URL no esta configurado en {ENV_FILE}")

    grouped: dict[int, dict] = defaultdict(lambda: {"boxes": []})
    connection = psycopg2.connect(database_url, connect_timeout=20)
    try:
        connection.set_session(readonly=True, autocommit=False)
        with connection.cursor() as cursor:
            cursor.execute(READ_QUERY)
            for row in cursor.fetchall():
                inspection_id, url, second, model_version, category, xmin, ymin, xmax, ymax = row
                normalized_category = category.lower().strip()
                if normalized_category not in CLASS_IDS:
                    continue

                sample = grouped[inspection_id]
                sample.update(
                    video_url=url.split("#", 1)[0],
                    second=float(second),
                    model_version=model_version,
                )
                sample["boxes"].append(
                    Box(CLASS_IDS[normalized_category], xmin, ymin, xmax, ymax)
                )
        connection.rollback()
    finally:
        connection.close()

    samples: list[InspectionSample] = []
    rejected = 0
    expected_classes = set(range(len(CLASS_NAMES)))
    for inspection_id, values in grouped.items():
        boxes = tuple(values["boxes"])
        if len(boxes) != 9 or {box.class_id for box in boxes} != expected_classes:
            rejected += 1
            continue
        samples.append(
            InspectionSample(
                inspection_id=inspection_id,
                video_url=values["video_url"],
                second=values["second"],
                model_version=values["model_version"],
                boxes=boxes,
            )
        )

    return sorted(samples, key=lambda item: item.inspection_id), rejected


def yolo_label(box: Box, width: int, height: int) -> str:
    """Convierte xyxy absoluto a class x_center y_center width height normalizado."""
    xmin = max(0, min(box.xmin, width - 1))
    ymin = max(0, min(box.ymin, height - 1))
    xmax = max(xmin + 1, min(box.xmax, width))
    ymax = max(ymin + 1, min(box.ymax, height))
    x_center = ((xmin + xmax) / 2.0) / width
    y_center = ((ymin + ymax) / 2.0) / height
    box_width = (xmax - xmin) / width
    box_height = (ymax - ymin) / height
    return (
        f"{box.class_id} {x_center:.6f} {y_center:.6f} "
        f"{box_width:.6f} {box_height:.6f}"
    )


def read_frame(video_url: str, second: float) -> tuple[object | None, str | None]:
    capture = cv2.VideoCapture(video_url)
    if not capture.isOpened():
        capture.release()
        return None, "no se pudo abrir el video"

    capture.set(cv2.CAP_PROP_POS_MSEC, second * 1000.0)
    success, frame = capture.read()
    capture.release()
    if not success or frame is None:
        return None, f"no se pudo leer el segundo {second}"
    if frame.size == 0:
        return None, "frame vacio"
    return frame, None


def prepare_one(
    sample: InspectionSample,
    split: str,
    output_dir: Path,
    retries: int,
) -> DownloadResult:
    image_dir = output_dir / split / "images"
    label_dir = output_dir / split / "labels"
    image_path = image_dir / f"inspection_{sample.inspection_id:06d}.jpg"
    label_path = label_dir / f"inspection_{sample.inspection_id:06d}.txt"

    frame = cv2.imread(str(image_path)) if image_path.exists() else None
    status = "reused" if frame is not None else "downloaded"
    error = None
    if frame is None:
        for _ in range(retries):
            frame, error = read_frame(sample.video_url, sample.second)
            if frame is not None:
                break
        if frame is None:
            return DownloadResult(
                sample.inspection_id, split, None, None, None, None, "failed", error
            )

        if not cv2.imwrite(str(image_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 95]):
            return DownloadResult(
                sample.inspection_id, split, None, None, None, None, "failed", "no se pudo guardar JPEG"
            )

    height, width = frame.shape[:2]
    labels = [yolo_label(box, width, height) for box in sorted(sample.boxes, key=lambda box: box.class_id)]
    label_path.write_text("\n".join(labels) + "\n", encoding="utf-8")
    return DownloadResult(
        inspection_id=sample.inspection_id,
        split=split,
        image=str(image_path),
        label=str(label_path),
        width=width,
        height=height,
        status=status,
    )


def split_samples(
    samples: list[InspectionSample],
    val_fraction: float,
    seed: int,
) -> dict[int, str]:
    """Asigna train/val de forma determinista; 1.0 usa todo para validacion."""
    shuffled = list(samples)
    random.Random(seed).shuffle(shuffled)
    val_count = len(shuffled) if val_fraction == 1.0 else max(1, round(len(shuffled) * val_fraction))
    val_ids = {sample.inspection_id for sample in shuffled[:val_count]}
    return {sample.inspection_id: ("val" if sample.inspection_id in val_ids else "train") for sample in samples}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Crea un dataset YOLO desde inspection e inspection_details.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument(
        "--val-fraction",
        type=float,
        default=1.0,
        help="Fraccion para validacion; 1.0 descarga todas las inspecciones en val.",
    )
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.workers <= 0 or args.retries <= 0:
        print("ERROR: workers y retries deben ser positivos.", file=sys.stderr)
        return 1
    if not 0.0 < args.val_fraction <= 1.0:
        print("ERROR: val-fraction debe estar en (0, 1].", file=sys.stderr)
        return 1

    try:
        samples, rejected = load_samples()
    except Exception as exc:
        print(f"ERROR al leer la base: {exc}", file=sys.stderr)
        return 1

    if not samples:
        print("ERROR: no hay inspecciones con nueve cajas validas.", file=sys.stderr)
        return 1

    output_dir = args.output.resolve()
    for split in ("train", "val"):
        (output_dir / split / "images").mkdir(parents=True, exist_ok=True)
        (output_dir / split / "labels").mkdir(parents=True, exist_ok=True)

    assignments = split_samples(samples, args.val_fraction, args.seed)
    print(f"Inspecciones elegibles: {len(samples)}; rechazadas: {rejected}")
    print(f"Descargando en: {output_dir}")

    results: list[DownloadResult] = []
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(
                prepare_one,
                sample,
                assignments[sample.inspection_id],
                output_dir,
                args.retries,
            ): sample.inspection_id
            for sample in samples
        }
        completed = 0
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            completed += 1
            if result.status == "failed":
                print(f"[{completed}/{len(samples)}] {result.inspection_id}: ERROR {result.error}")
            elif completed % 10 == 0 or completed == len(samples):
                print(f"[{completed}/{len(samples)}] capturas procesadas")

    results.sort(key=lambda item: item.inspection_id)
    successful = [item for item in results if item.status != "failed"]
    failed = [item for item in results if item.status == "failed"]
    model_versions = sorted({sample.model_version for sample in samples if sample.model_version})
    manifest = {
        "source": "public.inspection + public.inspection_details",
        "annotation_type": "pseudo_labels_from_deployed_model",
        "model_versions": model_versions,
        "eligible_inspections": len(samples),
        "successful_images": len(successful),
        "failed_images": len(failed),
        "train_images": sum(item.split == "train" for item in successful),
        "validation_images": sum(item.split == "val" for item in successful),
        "classes": list(CLASS_NAMES),
        "results": [asdict(item) for item in results],
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Completadas: {len(successful)}; fallidas: {len(failed)}")
    print(f"Manifest: {manifest_path}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
