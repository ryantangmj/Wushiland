"""Local brand asset library: files in data/assets/, nothing uploaded anywhere else.

Logos are placed on finished images by code, as a layer the browser draws. They are never sent to an image model, so the model can't
redraw them, and only their size changes (always proportionally).
"""

from __future__ import annotations

import io
import re
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from context import DATA_DIR

ASSETS_DIR = DATA_DIR / "assets"
KINDS = ("logos", "brand_kit", "photos", "past_ads")
MAX_BYTES = 15 * 1024 * 1024
FORMATS = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp"}

LOGO_WIDTH = 0.22  # share of the image width
LOGO_MARGIN = 0.04
MIN_CONTRAST = 60  # brightness gap (0-255) between a logo and what is behind it
POSITIONS = ("top_left", "top_right", "bottom_left", "bottom_right", "bottom_center")


class AssetError(ValueError):
    """A problem that is safe to show the user."""


def _path(kind: str, name: str) -> Path:
    if kind not in KINDS:
        raise AssetError(f"Unknown asset kind '{kind}'.")
    if not name or name != Path(name).name or name.startswith("."):
        raise AssetError(f"Bad file name '{name}'.")
    return ASSETS_DIR / kind / name


def asset_path(kind: str, name: str) -> Path:
    """Path of an existing asset. Raises KeyError if it does not exist."""
    path = _path(kind, name)
    if not path.is_file():
        raise KeyError(name)
    return path


def list_assets() -> dict:
    out: dict[str, list] = {}
    for kind in KINDS:
        folder = ASSETS_DIR / kind
        files = sorted(folder.iterdir()) if folder.is_dir() else []
        out[kind] = [{"name": f.name, "size": f.stat().st_size} for f in files if f.suffix.lower() in FORMATS.values() or f.suffix.lower() == ".jpeg"]
    return out


def save_asset(kind: str, filename: str, data: bytes) -> dict:
    """Save an upload byte for byte. Raises AssetError if it is not a usable image."""
    if len(data) > MAX_BYTES:
        raise AssetError("That file is over the 15 MB limit.")
    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt = img.format
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise AssetError("That file is not a readable image. Use PNG, JPG or WebP.") from None
    if fmt not in FORMATS:
        raise AssetError(f"{fmt} files are not supported. Use PNG, JPG or WebP.")
    stem = re.sub(r"[^a-z0-9]+", "_", Path(filename).stem.lower()).strip("_")[:60] or "asset"
    path = _path(kind, stem + FORMATS[fmt])
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 2
    while path.exists():
        path = path.with_name(f"{stem}_{n}{FORMATS[fmt]}")
        n += 1
    path.write_bytes(data)
    return {"name": path.name, "size": len(data)}


def delete_asset(kind: str, name: str) -> None:
    asset_path(kind, name).unlink()


def _brightness(img: Image.Image, mask: Image.Image | None = None) -> float | None:
    """Mean brightness, counting only pixels where the mask is mostly opaque."""
    gray = list(img.convert("L").tobytes())
    if mask is not None:
        gray = [g for g, a in zip(gray, mask.tobytes()) if a > 128]
    return sum(gray) / len(gray) if gray else None


def logo_layer(image: Image.Image, logo_path: Path, position: str) -> tuple[dict, list[str]]:
    """Where the logo starts on the image, as an editable layer (fractions of the image size). The browser draws
    the file itself, proportionally and unaltered. Returns (layer, warnings)."""
    warnings: list[str] = []
    logo = Image.open(logo_path).convert("RGBA")
    w, h = image.size
    target = round(w * LOGO_WIDTH)
    if logo.width >= target:
        logo = logo.resize((target, max(1, round(logo.height * target / logo.width))), Image.LANCZOS)
    else:  # enlarging would blur the logo, so it starts at its real size
        warnings.append(f"The logo file is small ({logo.width}px wide), so it is shown smaller than usual. "
                        "Upload a larger version for sharper results.")
    margin = round(w * LOGO_MARGIN)
    x = {"left": margin, "right": w - logo.width - margin, "center": (w - logo.width) // 2}[position.split("_")[1]]
    y = margin if position.startswith("top") else h - logo.height - margin
    box = (x, y, x + logo.width, y + logo.height)

    alpha = logo.getchannel("A")
    behind, front = _brightness(image.crop(box), alpha), _brightness(logo, alpha)
    if behind is not None and front is not None and abs(behind - front) < MIN_CONTRAST:
        warnings.append("The logo may be hard to see on this background. Move it, or try a lighter or darker logo.")
    layer = {"id": "logo", "kind": "logo", "name": logo_path.name, "x": x / w, "y": y / h, "w": logo.width / w}
    return layer, warnings
