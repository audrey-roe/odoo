"""Generate GPI white-label brand assets (logo, favicon, icons).

Run once to (re)generate the PNG/ICO assets used by the gpi_branding module:
    python3 gen_assets.py

Requires Pillow. Brand color is kept in sync with branding_variables.scss.
"""
from PIL import Image, ImageDraw, ImageFont
import os

HERE = os.path.dirname(os.path.abspath(__file__))

BRAND = (28, 100, 242)        # #1C64F2 GPI primary
BRAND_DARK = (23, 78, 191)    # #174EBF
WHITE = (255, 255, 255, 255)


def _font(size):
    for path in (
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/Library/Fonts/Arial.ttf",
    ):
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _rounded_badge(size, radius_ratio=0.22):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = int(size * radius_ratio)
    d.rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill=BRAND + (255,))
    f = _font(int(size * 0.42))
    text = "GPI"
    bbox = d.textbbox((0, 0), text, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text(((size - tw) / 2 - bbox[0], (size - th) / 2 - bbox[1]), text, font=f, fill=WHITE)
    return img


def make_icon():
    """Module icon (Apps list) + apple-touch-icon."""
    img = _rounded_badge(256)
    img.save(os.path.join(HERE, "..", "..", "description", "icon.png"))
    img.resize((180, 180), Image.LANCZOS).save(os.path.join(HERE, "apple-touch-icon.png"))


def make_favicon():
    base = _rounded_badge(64)
    base.save(os.path.join(HERE, "favicon.png"))
    base.save(
        os.path.join(HERE, "favicon.ico"),
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64)],
    )


def make_pwa_icons():
    """Installable-app (PWA / webmanifest) icons."""
    for size in (192, 512):
        _rounded_badge(size).save(os.path.join(HERE, f"gpi-icon-{size}x{size}.png"))


def make_logo():
    """Wide wordmark used on the login page and as company logo."""
    W, H = 520, 160
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # accent mark: brand-colored rounded square with a white dot
    mark = H
    badge = Image.new("RGBA", (mark, mark), (0, 0, 0, 0))
    bd = ImageDraw.Draw(badge)
    r = int(mark * 0.24)
    bd.rounded_rectangle([0, 0, mark - 1, mark - 1], radius=r, fill=BRAND + (255,))
    dot = int(mark * 0.30)
    off = (mark - dot) // 2
    bd.ellipse([off, off, off + dot, off + dot], fill=WHITE)
    img.alpha_composite(badge, (0, 0))
    # wordmark
    f = _font(100)
    text = "GPI"
    bbox = d.textbbox((0, 0), text, font=f)
    th = bbox[3] - bbox[1]
    d.text((mark + 30, (H - th) / 2 - bbox[1]), text, font=f, fill=BRAND + (255,))
    img.save(os.path.join(HERE, "gpi_logo.png"))
    # tiny version for the "Powered by" badge
    img.resize((140, 40), Image.LANCZOS).save(os.path.join(HERE, "gpi_logo_tiny.png"))


if __name__ == "__main__":
    make_icon()
    make_favicon()
    make_pwa_icons()
    make_logo()
    print("Generated:", sorted(os.listdir(HERE)))
