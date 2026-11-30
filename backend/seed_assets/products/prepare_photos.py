"""Turns the downloaded product photos into 600x600 JPGs for AgriMart.

    python prepare_photos.py DOWNLOAD_DIR

products.json lists every product with the photo's source (GitHub repository, path and URL) and how
to frame it: "fit" (product shot on a plain background: trimmed and centred on white), "crop"
(photo with a scene: centre-cropped to a square) or "crop-top" (cropped from the top). See CREDITS.md.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageOps

HERE = Path(__file__).parent
SIZE = 600
PAD = 36


def on_white(im: Image.Image) -> Image.Image:
    im = im.convert("RGBA")
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    bg.alpha_composite(im)
    return bg.convert("RGB")


def trim(im: Image.Image) -> Image.Image:
    """Cut away plain near-white borders."""
    diff = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255)))
    box = diff.convert("L").point(lambda v: 255 if v > 18 else 0).getbbox()
    return im.crop(box) if box else im


def fit(im: Image.Image) -> Image.Image:
    im = trim(on_white(im))
    inner = SIZE - 2 * PAD
    scale = min(inner / im.width, inner / im.height)
    im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.LANCZOS)
    canvas = Image.new("RGB", (SIZE, SIZE), "white")
    canvas.paste(im, ((SIZE - im.width) // 2, (SIZE - im.height) // 2))
    return canvas


def crop(im: Image.Image, top: bool = False) -> Image.Image:
    return ImageOps.fit(on_white(im), (SIZE, SIZE), Image.LANCZOS, centering=(0.5, 0.0 if top else 0.5))


def main(download_dir: Path):
    for p in json.loads((HERE / "products.json").read_text()):
        im = Image.open(download_dir / p["local"])
        out = fit(im) if p["mode"] == "fit" else crop(im, top=p["mode"] == "crop-top")
        out.save(HERE / f"{p['slug']}.jpg", quality=88)
    print("done")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
