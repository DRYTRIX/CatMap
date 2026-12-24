#!/usr/bin/env python3
"""Download the ONNX models: YOLOv10s (cat detection, required) and DINOv2-small
(photo matching for missing cats, optional — the app runs without it)."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import httpx

# Prefer the GitHub release asset first because recent Docker/CI failures have
# come from Hugging Face's CAS bridge timing out for several minutes in a row.
MODEL_SOURCES = [
    ("https://github.com/THU-MIG/yolov10/releases/download/v1.1/yolov10s.onnx", 2),
    ("https://huggingface.co/onnx-community/yolov10s/resolve/main/onnx/model.onnx", 2),
    ("https://hf-mirror.com/onnx-community/yolov10s/resolve/main/onnx/model.onnx", 1),
]
MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
OUTPUT = MODELS_DIR / "yolov10s.onnx"
MIN_BYTES = 10_000_000  # Real model is ~29 MB; LFS pointers are tiny.

# Quantised DINOv2-small (~24 MB): appearance embeddings for missing-cat matching.
_DINO = "onnx-community/dinov2-small/resolve/main/onnx/model_quantized.onnx"
MATCH_MODEL_SOURCES = [
    (f"https://huggingface.co/{_DINO}", 2),
    (f"https://hf-mirror.com/{_DINO}", 1),
]
MATCH_OUTPUT = MODELS_DIR / "dinov2-small-q.onnx"
MATCH_MIN_BYTES = 15_000_000
TIMEOUT = httpx.Timeout(30.0, read=300.0)


def is_valid_model(path: Path, min_bytes: int = MIN_BYTES) -> bool:
    if not path.is_file():
        return False
    if path.stat().st_size < min_bytes:
        return False
    with path.open("rb") as fh:
        header = fh.read(32)
    if header.startswith(b"version https://git-lfs"):
        return False
    return True


def _download_once(url: str, output: Path) -> None:
    output.unlink(missing_ok=True)
    with httpx.stream("GET", url, timeout=TIMEOUT, follow_redirects=True) as response:
        response.raise_for_status()
        with output.open("wb") as fh:
            for chunk in response.iter_bytes():
                fh.write(chunk)


def download_model(
    sources: list[tuple[str, int]], output: Path, min_bytes: int = MIN_BYTES
) -> str | None:
    """Try each source with its own retry budget. Returns error message on failure."""
    last_error: str | None = None

    for url, max_attempts in sources:
        for attempt in range(1, max_attempts + 1):
            try:
                print(f"Downloading from {url} (attempt {attempt}/{max_attempts}) …")
                _download_once(url, output)
                if is_valid_model(output, min_bytes):
                    return None
                output.unlink(missing_ok=True)
                last_error = "Downloaded file failed validation (too small or Git LFS pointer)."
            except Exception as exc:  # noqa: BLE001
                output.unlink(missing_ok=True)
                last_error = str(exc)
                print(f"Attempt {attempt} failed: {exc}", file=sys.stderr)

            if attempt < max_attempts:
                delay = 2 ** attempt
                print(f"Retrying in {delay}s …", file=sys.stderr)
                time.sleep(delay)

    return last_error


def ensure_model(sources: list[tuple[str, int]], output: Path, min_bytes: int) -> str | None:
    output.parent.mkdir(parents=True, exist_ok=True)
    if is_valid_model(output, min_bytes):
        print(f"Model already present: {output}")
        return None
    if output.is_file():
        print(f"Removing invalid model at {output}", file=sys.stderr)
        output.unlink()
    print(f"Downloading model to {output} …")
    return download_model(sources, output, min_bytes)


def main() -> int:
    error = ensure_model(MODEL_SOURCES, OUTPUT, MIN_BYTES)
    if error is not None:
        print(f"Failed to download model: {error}", file=sys.stderr)
        return 1

    # Optional: without it the app runs, just without photo matching.
    error = ensure_model(MATCH_MODEL_SOURCES, MATCH_OUTPUT, MATCH_MIN_BYTES)
    if error is not None:
        print(f"Photo-matching model unavailable ({error}); continuing.", file=sys.stderr)

    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
