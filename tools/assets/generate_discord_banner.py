"""Discord banner for the README and the CurseForge description (2026-12-15).

The scene (sky, stars, striped sun, grid floor, the Discord mark) is pixel art drawn at 400 x 100 and scaled 3x with
NEAREST, so every pixel stays crisp. The text and the neon glow are drawn at the final 1200 x 300 size. The mark is
the Discord logo from simple-icons (discord-mark.svg in tools/assets/discord_banner/), rasterised with ImageMagick and
cut to a hard mask, as Discord's brand rules allow for linking to a server.

    uv run python tools/assets/generate_discord_banner.py

Writes docs/images/discord-banner.png.
"""
import math
import os
import random
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.environ.get("FS_DISCORD_BANNER_OUT", os.path.join(ROOT, "docs", "images", "discord-banner.png"))
FONT = os.path.join(ROOT, "forever-stuwave", "Media", "Fonts", "FSDisplay-Bold.ttf")
MONO = os.path.join(ROOT, "forever-stuwave", "Media", "Fonts", "MononokiNerdFontMono-Bold.ttf")

W, H, S = 400, 100, 3          # native size and the scale
HZ = 64                        # horizon row
SUN_X, SUN_R = 104, 44
SUN_CY = HZ - 10
PINK, CYAN, GOLD, AMBER = (255, 46, 151), (34, 224, 255), (255, 210, 63), (255, 176, 46)
BG, INK = (22, 12, 43), (226, 232, 240)


def lerp(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def mark_mask(size):
    """The Discord mark as a hard 1 bit mask, `size` px wide."""
    svg = os.path.join(HERE, "discord_banner", "discord-mark.svg")
    with tempfile.TemporaryDirectory() as tmp:
        png = os.path.join(tmp, "mark.png")
        subprocess.run(["magick", "-background", "none", "-density", "1200", svg, "-resize", f"{size}x{size}", png],
                       check=True)
        im = Image.open(png).convert("RGBA")
    a = im.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
    a = a.crop(a.getbbox())
    padded = Image.new("L", (a.width + 2, a.height + 2), 0)
    padded.paste(a, (1, 1))
    return padded  # one empty px round it, so the dark outline is not clipped


def scene(phase=0.0):
    im = Image.new("RGB", (W, H), BG)
    px = im.load()
    # sky: stepped bands from the night to the horizon glow
    top, low = (10, 5, 26), (70, 14, 88)
    for y in range(HZ):
        t = (y // 4) / ((HZ - 1) // 4)
        c = lerp(top, low, t ** 1.6)
        for x in range(W):
            px[x, y] = c
    rnd = random.Random(7)
    for _ in range(70):
        x, y = rnd.randrange(W), rnd.randrange(HZ - 14)
        px[x, y] = lerp((120, 110, 170), INK, rnd.random())
    # sun: gold on top to pink at the bottom, the lower half cut by stripes that widen toward the horizon
    for y in range(SUN_CY - SUN_R, HZ):
        dy = SUN_CY - y
        half = math.sqrt(max(0, SUN_R * SUN_R - dy * dy))
        t = (y - (SUN_CY - SUN_R)) / (HZ - (SUN_CY - SUN_R))
        c = lerp(GOLD, PINK, min(1, t * 1.1))
        k = y - (SUN_CY - 4)
        if k >= 0:
            gap = 1 + k // 5
            if k % 6 < gap:
                continue
        for x in range(round(SUN_X - half), round(SUN_X + half) + 1):
            px[x, y] = c
    # floor: dark ground, perspective rows and rays to a vanishing point at the sun
    for y in range(HZ, H):
        for x in range(W):
            px[x, y] = (18, 5, 31)
    d = ImageDraw.Draw(im)
    d.line([(0, HZ), (W, HZ)], fill=PINK)
    k = 0
    while True:
        z = 1.0 + 0.9 * (k - phase)  # phase 0..1 walks every row one step toward the viewer
        k += 1
        if z <= 0.3:
            continue
        y = HZ + round(36 / z)
        if y < HZ + 2:
            break
        if y < H:
            d.line([(0, y), (W, y)], fill=lerp((120, 20, 90), PINK, min(1, (y - HZ) / 30)))
    for i in range(-20, 21):
        x0 = SUN_X + i * 34
        d.line([(SUN_X + i * 3, HZ), (x0, H)], fill=(150, 26, 110))
    # the mark in front of the sun: cyan with a dark 1 px outline, its eyes cut through to the sun
    m = mark_mask(40)
    mx, my = SUN_X - m.width // 2, SUN_CY - 8 - m.height // 2
    dil = m.filter(ImageFilter.MaxFilter(3))
    outline = Image.new("RGB", m.size, BG)
    im.paste(outline, (mx, my), dil)
    body = Image.new("RGB", m.size, CYAN)
    im.paste(body, (mx, my), m)
    return im, (mx, my, m)


def glow_text(base, xy, text, font, color, glow, blur):
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text(xy, text, font=font, fill=glow + (255,))
    halo = layer.filter(ImageFilter.GaussianBlur(blur))
    base.alpha_composite(halo)
    base.alpha_composite(halo)
    d = ImageDraw.Draw(base)
    d.text((xy[0] + 4, xy[1] + 4), text, font=font, fill=BG + (255,))
    d.text(xy, text, font=font, fill=color + (255,))


def build(phase=0.0):
    small, (mx, my, m) = scene(phase)
    big = small.resize((W * S, H * S), Image.NEAREST).convert("RGBA")
    # neon halo round the mark, under a re-paste of the crisp mark
    halo = Image.new("RGBA", big.size, (0, 0, 0, 0))
    mk = m.resize((m.width * S, m.height * S), Image.NEAREST)
    halo.paste(Image.new("RGBA", mk.size, CYAN + (255,)), (mx * S, my * S), mk)
    big.alpha_composite(halo.filter(ImageFilter.GaussianBlur(14)))
    crisp = small.resize((W * S, H * S), Image.NEAREST).convert("RGBA")
    dil = m.filter(ImageFilter.MaxFilter(3)).resize((m.width * S, m.height * S), Image.NEAREST)
    big.paste(crisp.crop((mx * S, my * S, (mx + m.width) * S, (my + m.height) * S)), (mx * S, my * S), dil)
    # text on the right, over a dark plate so it reads on the sky
    plate = Image.new("RGBA", big.size, (0, 0, 0, 0))
    ImageDraw.Draw(plate).polygon([(468, 26), (1176, 26), (1176, 244), (450, 244)], fill=BG + (205,))
    big.alpha_composite(plate)
    f1, f2, f3 = ImageFont.truetype(FONT, 40), ImageFont.truetype(FONT, 104), ImageFont.truetype(MONO, 24)
    glow_text(big, (500, 40), "JOIN THE", f1, CYAN, CYAN, 6)
    glow_text(big, (492, 82), "DISCORD", f2, PINK, PINK, 10)
    d = ImageDraw.Draw(big)
    d.text((502, 204), "questions / bugs / ideas / screenshots", font=f3, fill=AMBER + (255,))
    # chamfered frame, as on the download button
    w, h = big.size
    d.line([(24, 2), (w - 3, 2), (w - 3, h - 26), (w - 26, h - 3), (2, h - 3), (2, 24), (24, 2)], fill=CYAN + (255,),
           width=4)
    mask = Image.new("L", big.size, 0)
    ImageDraw.Draw(mask).polygon([(24, 0), (w, 0), (w, h - 24), (w - 24, h), (0, h), (0, 24)], fill=255)
    out = Image.new("RGBA", big.size, (0, 0, 0, 0))
    out.paste(big, (0, 0), mask)
    return out


FRAMES, FRAME_MS = 20, 70


def flat(im):
    """An RGBA frame on the page colour, for the GIF (no partial alpha there)."""
    bg = Image.new("RGBA", im.size, (13, 17, 23, 255))
    bg.alpha_composite(im)
    return bg.convert("RGB")


if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    build().save(OUT, optimize=True)
    print(OUT)
    frames = [flat(build(i / FRAMES)) for i in range(FRAMES)]
    pal = frames[0].quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    gif = os.path.splitext(OUT)[0] + ".gif"
    q[0].save(gif, save_all=True, append_images=q[1:], duration=FRAME_MS, loop=0, optimize=True, disposal=1)
    print(gif, os.path.getsize(gif))
