from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
WEB = ROOT / "web"


def gradient(size, start, end):
    image = Image.new("RGB", (size, size))
    pixels = image.load()
    span = 2.0 * (size - 1)
    for y in range(size):
        for x in range(size):
            t = (x + y) / span
            pixels[x, y] = tuple(int(start[i] + (end[i] - start[i]) * t) for i in range(3))
    return image


def make_icon(size=512):
    base = gradient(size, (109, 94, 252), (34, 211, 238)).convert("RGBA")
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), radius=int(size * 0.23), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(base, (0, 0), mask)
    draw = ImageDraw.Draw(out)
    heights = [0.20, 0.40, 0.62, 0.40, 0.20]
    bar_w = size * 0.085
    gap = size * 0.055
    total = len(heights) * bar_w + (len(heights) - 1) * gap
    x = (size - total) / 2.0
    for h in heights:
        bar_h = size * h
        top = (size - bar_h) / 2.0
        draw.rounded_rectangle((x, top, x + bar_w, top + bar_h), radius=bar_w / 2.0, fill=(255, 255, 255, 245))
        x += bar_w + gap
    return out


def make_chevron():
    image = Image.new("RGBA", (24, 16), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.line([(5, 4), (12, 11), (19, 4)], fill=(154, 166, 184, 255), width=3, joint="curve")
    return image


def make_check():
    image = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.line([(5, 12), (10, 17), (19, 7)], fill=(255, 255, 255, 255), width=3, joint="curve")
    return image


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    WEB.mkdir(parents=True, exist_ok=True)
    big = make_icon(512)
    icon256 = big.resize((256, 256), Image.LANCZOS)
    icon256.save(ASSETS / "icon.png")
    icon256.save(
        ASSETS / "icon.ico",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    big.resize((64, 64), Image.LANCZOS).save(WEB / "favicon.png")
    icon256.save(WEB / "icon.png")
    make_chevron().save(ASSETS / "chevron_down.png")
    make_check().save(ASSETS / "check.png")
    print("assets written")


if __name__ == "__main__":
    main()
