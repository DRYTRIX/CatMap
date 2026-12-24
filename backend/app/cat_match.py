"""Photo matching for missing cats: "does this sighting look like that cat?"

Each photo gets an *appearance embedding*: the cat is located with the
detection model, cropped, and described by a small self-supervised vision model
(DINOv2-small, quantised ONNX, ~24 MB). Two photos are compared with cosine
similarity of their embeddings.

This ranks look-alikes for a person to check; it is not identity recognition.
Calibrated on photos of individual cats (same cat vs. different cats, including
hard pairs such as black vs. black-and-white):

* ``MATCH_STRONG`` — almost no different-cat pairs score this high;
* ``MATCH_POSSIBLE`` — most same-cat pairs score at least this.

Everything degrades gracefully: without the model, embeddings are None and the
features that use them simply show no similarity.
"""

from __future__ import annotations

import io
import logging
from pathlib import Path
from typing import Literal

import numpy as np
from PIL import Image, ImageOps

from .config import get_settings

logger = logging.getLogger("catmap")

EMBEDDING_VERSION = 1
_INPUT = 224
_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

MATCH_STRONG = 0.60
MATCH_POSSIBLE = 0.50

# A located cat smaller than this share of the photo is too small to describe.
MIN_BOX_AREA = 0.02

_session = None
_session_failed = False

MatchStatus = Literal["disabled", "ready", "unavailable"]


def _model_path() -> Path:
    path = Path(get_settings().cat_match_model_path)
    if not path.is_absolute():
        path = Path(__file__).resolve().parent.parent / path
    return path


def _get_session():
    global _session, _session_failed  # noqa: PLW0603
    if _session is not None or _session_failed:
        return _session
    path = _model_path()
    if not path.is_file():
        logger.warning("Cat matching model not found at %s — matching unavailable.", path)
        _session_failed = True
        return None
    try:
        import onnxruntime as ort

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1  # small model; don't starve request threads
        _session = ort.InferenceSession(
            str(path), sess_options=opts, providers=["CPUExecutionProvider"]
        )
    except Exception:  # noqa: BLE001
        logger.exception("Failed to load the cat matching model — matching unavailable.")
        _session_failed = True
    return _session


def get_match_status() -> MatchStatus:
    if not get_settings().cat_match_enabled:
        return "disabled"
    return "ready" if _get_session() is not None else "unavailable"


# ---------- embeddings ----------


def _crop_for_embedding(img: Image.Image, box: tuple[float, float, float, float] | None):
    """Square crop around the cat (or the whole photo), padded, at model size."""
    w, h = img.size
    if box is not None:
        x1, y1, x2, y2 = box
        px, py = (x2 - x1) * 0.05, (y2 - y1) * 0.05
        img = img.crop(
            (
                int(max(0.0, x1 - px) * w),
                int(max(0.0, y1 - py) * h),
                max(int(min(1.0, x2 + px) * w), 1),
                max(int(min(1.0, y2 + py) * h), 1),
            )
        )
    side = max(img.size)
    square = Image.new("RGB", (side, side), (124, 116, 104))
    square.paste(img, ((side - img.size[0]) // 2, (side - img.size[1]) // 2))
    return square.resize((_INPUT, _INPUT), Image.Resampling.BICUBIC)


def embed_image(img: Image.Image) -> bytes | None:
    """Embedding bytes for an RGB image, or None (no model / cat too small)."""
    if not get_settings().cat_match_enabled:
        return None
    session = _get_session()
    if session is None:
        return None
    from .cat_detection import locate_cat

    box = locate_cat(img)
    if box is not None and (box[2] - box[0]) * (box[3] - box[1]) < MIN_BOX_AREA:
        return None  # a few pixels of cat in a wide shot: not comparable
    arr = (np.asarray(_crop_for_embedding(img, box), dtype=np.float32) / 255.0 - _MEAN) / _STD
    tokens = session.run(None, {session.get_inputs()[0].name: arr.transpose(2, 0, 1)[None]})[0][0]
    # CLS token (global look) + mean of patch tokens (coat details).
    vec = np.concatenate([tokens[0], tokens[1:].mean(axis=0)]).astype(np.float32)
    norm = float(np.linalg.norm(vec))
    if norm == 0:
        return None
    return pack(vec / norm)


def embed_bytes(image_bytes: bytes) -> bytes | None:
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            return embed_image(ImageOps.exif_transpose(img).convert("RGB"))
    except Exception:  # noqa: BLE001
        logger.exception("Cat embedding failed.")
        return None


def pack(vec: np.ndarray) -> bytes:
    return bytes([EMBEDDING_VERSION]) + vec.astype(np.float16).tobytes()


def unpack(raw: bytes | None) -> np.ndarray | None:
    if not raw or raw[0] != EMBEDDING_VERSION or (len(raw) - 1) % 2:
        return None
    return np.frombuffer(raw[1:], dtype=np.float16).astype(np.float32)


def similarity(a: bytes | None, b: bytes | None) -> float | None:
    """Cosine similarity of two packed embeddings; None if either is missing."""
    va, vb = unpack(a), unpack(b)
    if va is None or vb is None or va.shape != vb.shape:
        return None
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    return round(float(va @ vb) / denom, 4) if denom else None


def best_similarity(left: list[bytes | None], right: list[bytes | None]) -> float | None:
    """Best score over every photo pair (posts can have several photos)."""
    scores = [s for a in left for b in right if (s := similarity(a, b)) is not None]
    return max(scores) if scores else None
