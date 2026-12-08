from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
WEB = ROOT / "web"


INK = (11, 12, 15)
INK_TOP = (24, 27, 33)
LIME = (200, 242, 90)
PAPER = (236, 238, 241)


def vertical_gradient(size, top, bottom):
    image = Image.new("RGB", (size, size))
    draw = ImageDraw.Draw(image)
    for y in range(size):
        t = y / float(size - 1)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        draw.line([(0, y), (size, y)], fill=color)
    return image


def make_logo(size=512):
    scale = 4
    big = size * scale
    base = vertical_gradient(big, INK_TOP, INK).convert("RGBA")
    mask = Image.new("L", (big, big), 0)
    radius = int(big * 0.22)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, big - 1, big - 1), radius=radius, fill=255)
    out = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    out.paste(base, (0, 0), mask)
    draw = ImageDraw.Draw(out)
    inset = int(big * 0.012)
    draw.rounded_rectangle(
        (inset, inset, big - 1 - inset, big - 1 - inset),
        radius=radius - inset,
        outline=(255, 255, 255, 26),
        width=max(2, int(big * 0.006)),
    )
    heights = [0.50, 0.36, 0.22, 0.12, 0.22, 0.36, 0.50]
    colors = [PAPER, PAPER, PAPER, LIME, LIME, LIME, LIME]
    bar_w = big * 0.078
    gap = big * 0.04
    total = len(heights) * bar_w + (len(heights) - 1) * gap
    x = (big - total) / 2.0
    for height, color in zip(heights, colors):
        bar_h = big * height
        top = (big - bar_h) / 2.0
        draw.rounded_rectangle((x, top, x + bar_w, top + bar_h), radius=bar_w / 2.0, fill=color + (255,))
        x += bar_w + gap
    return out.resize((size, size), Image.LANCZOS)


def make_chevron():
    image = Image.new("RGBA", (24, 16), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.line([(5, 4), (12, 11), (19, 4)], fill=(139, 145, 156, 255), width=3, joint="curve")
    return image


def make_check():
    image = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.line([(5, 12), (10, 17), (19, 7)], fill=(11, 12, 15, 255), width=3, joint="curve")
    return image


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    WEB.mkdir(parents=True, exist_ok=True)
    big = make_logo(512)
    big.save(ASSETS / "logo.png")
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
