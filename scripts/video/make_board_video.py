"""Render a short explainer video of how a RISE 20 board moves.

Scenes: title -> full board -> the fill -> the split (everyone moves up,
the Legend steps down) -> one member's ladder -> end card.
Frames are drawn with Pillow and piped straight into ffmpeg.

Usage:  python scripts/video/make_board_video.py [out.mp4]
Needs:  Pillow, ffmpeg on PATH.
"""

import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720
FPS = 30
BG = (15, 26, 46)
GOLD = (231, 193, 111)
WHITE = (255, 255, 255)
MUTED = (138, 151, 173)
LINE = (52, 70, 105)

ROLE_FILL = {"legend": GOLD, "guide": (46, 67, 112), "builder": (31, 51, 87), "spark": (22, 38, 63)}
ROLE_TEXT = {"legend": (16, 27, 48), "guide": WHITE, "builder": WHITE, "spark": (170, 185, 210)}
ROLE_LABEL = {"legend": "L", "guide": "G", "builder": "B", "spark": "S"}


def font(sz, bold=False):
    try:
        return ImageFont.truetype(f"C:/Windows/Fonts/{'arialbd' if bold else 'arial'}.ttf", sz)
    except OSError:
        return ImageFont.load_default()


F_SMALL, F_CAP, F_H2, F_TITLE = font(18), font(26), font(34, True), font(64, True)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


# One seat per index, wheel layout: Legend centre; per branch from the centre
# outward: 1 Guide, 2 Builders, 4 Sparks. Coordinates are (dx, dy) from centre.
POS = {
    1: (0, 0),
    2: (-110, 0), 3: (110, 0),
    4: (-225, -55), 5: (-225, 55), 6: (225, -55), 7: (225, 55),
    8: (-350, -130), 9: (-350, -44), 10: (-350, 44), 11: (-350, 130),
    12: (350, -130), 13: (350, -44), 14: (350, 44), 15: (350, 130),
}
LEFT = {2, 4, 5, 8, 9, 10, 11}


def layout(cx, cy, s=1.0):
    return {i: (cx + dx * s, cy + dy * s) for i, (dx, dy) in POS.items()}


def crown(d, x, y, s=1.0, color=GOLD):
    w, h = 26 * s, 16 * s
    pts = [(x - w / 2, y + h / 2), (x - w / 2, y - h / 4), (x - w / 4, y + h / 6),
           (x, y - h / 2), (x + w / 4, y + h / 6), (x + w / 2, y - h / 4), (x + w / 2, y + h / 2)]
    d.polygon(pts, fill=color)


def circle(d, x, y, r, fill, ring, label, tcolor, dotted=False):
    if dotted:
        d.ellipse([x - r, y - r, x + r, y + r], fill=fill)
        for a in range(0, 360, 30):
            d.arc([x - r, y - r, x + r, y + r], a, a + 14, fill=ring, width=3)
    else:
        d.ellipse([x - r, y - r, x + r, y + r], fill=fill, outline=ring, width=3)
    if label:
        d.text((x, y), label, font=F_SMALL, fill=tcolor, anchor="mm")


def caption(d, text):
    d.text((W // 2, H - 58), text, font=F_CAP, fill=WHITE, anchor="mm")


def draw_board(d, pos, roles, you=None, r=26, s=1.0):
    """roles: seat -> role or None (None = empty seat)."""
    for i, (x, y) in pos.items():
        role = roles.get(i)
        if role is None:
            circle(d, x, y, r, BG, MUTED, "", None, dotted=True)
            continue
        is_you = you == i
        fill = WHITE if is_you else ROLE_FILL[role]
        tcol = (16, 27, 48) if is_you else ROLE_TEXT[role]
        ring = GOLD if (is_you or role == "legend") else LINE
        circle(d, x, y, r, fill, ring, "YOU" if is_you else ROLE_LABEL[role], tcol)
        if role == "legend":
            crown(d, x, y - r - 12, 0.8 if r <= 20 else 1.1)


def full_board():
    roles = {1: "legend", 2: "guide", 3: "guide"}
    for i in range(4, 8):
        roles[i] = "builder"
    for i in range(8, 16):
        roles[i] = "spark"
    return roles


def new_frame():
    img = Image.new("RGB", (W, H), BG)
    return img, ImageDraw.Draw(img)


def scene_title(d0, d1):
    """3s: the title fades in."""
    for f in range(FPS * 3):
        img, d = new_frame()
        t = ease(f / (FPS * 1.0))
        d.text((W // 2, H // 2 - 60), "RISE 20", font=F_TITLE, fill=GOLD, anchor="mm")
        a = int(255 * t)
        d.text((W // 2, H // 2 + 20), "How the board moves", font=F_H2, fill=(*WHITE, a), anchor="mm")
        d.text((W // 2, H // 2 + 70), "join  -  fill  -  split  -  move up", font=F_CAP, fill=(*MUTED, a), anchor="mm")
        yield img


def scene_full(d0, d1):
    """6s: the 15-seat board, roles appear tier by tier."""
    pos = layout(W // 2, H // 2 - 20, 1.0)
    order = [[1], [2, 3], [4, 5, 6, 7], [8, 9, 10, 11, 12, 13, 14, 15]]
    for f in range(FPS * 6):
        img, d = new_frame()
        roles = {}
        for gi, group in enumerate(order):
            gt = ease((f / FPS - 0.4 - gi * 0.5) / 0.6)
            if gt <= 0:
                continue
            for i in group:
                roles[i] = {1: "legend", 2: "guide", 3: "guide"}.get(i, "builder" if i < 8 else "spark")
        draw_board(d, pos, roles)
        d.text((W // 2, 46), "A full board: 15 seats", font=F_H2, fill=WHITE, anchor="mm")
        caption(d, "Legend in the centre - one branch on each side")
        yield img


def scene_fill(d0, d1):
    """6s: the outside seats pulse as newcomers arrive; the Legend glows."""
    pos = layout(W // 2, H // 2 - 20, 1.0)
    roles = full_board()
    for f in range(FPS * 6):
        img, d = new_frame()
        draw_board(d, pos, roles, you=9)
        # pulse the spark ring as each newcomer lands
        t = f / FPS
        for k, i in enumerate([8, 9, 10, 11, 12, 13, 14, 15]):
            gt = ease((t - 0.3 - k * 0.25) / 0.5)
            if gt <= 0:
                continue
            x, y = pos[i]
            rr = 26 + 14 * (1 - gt)
            d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=GOLD, width=2)
        x, y = pos[1]
        d.text((x, y + 52), "ready to step down", font=F_SMALL, fill=GOLD, anchor="mm")
        d.text((W // 2, 46), "The outside fills with new members", font=F_H2, fill=WHITE, anchor="mm")
        caption(d, "When every seat is filled and confirmed, the board splits")
        yield img


def scene_split(d0, d1):
    """9s: one board becomes two; everyone moves one place closer to centre."""
    for f in range(FPS * 9):
        img, d = new_frame()
        t = ease((f / FPS - 3.0) / 2.2)  # split starts at 3s, ends 5.2s
        hold = f / FPS
        if hold < 3.0:
            pos = layout(W // 2, H // 2 - 20, 1.0)
            draw_board(d, pos, full_board(), you=9)
            d.line([(W // 2, 110), (W // 2, H - 110)], fill=GOLD, width=2)
            d.text((W // 2, 46), "The board splits down the middle", font=F_H2, fill=WHITE, anchor="mm")
            caption(d, "The Legend steps down - each half becomes a new board")
        else:
            # two boards: left keeps seats 2,4,5,8..11 ; right keeps 3,6,7,12..15
            # after the move: guide->legend, builder->guide, spark->builder, sparks empty
            lpos = layout(W // 4, H // 2 - 10, 0.52)
            rpos = layout(3 * W // 4, H // 2 - 10, 0.52)
            lroles = {1: "legend", 2: "guide", 3: "guide", 4: "builder", 5: "builder",
                      6: "builder", 7: "builder", 8: None, 9: None, 10: None, 11: None,
                      12: None, 13: None, 14: None, 15: None}
            rroles = dict(lroles)
            # slide the halves apart
            off = int((1 - t) * W // 8)
            lpos = {i: (x - off, y) for i, (x, y) in lpos.items()}
            rpos = {i: (x + off, y) for i, (x, y) in rpos.items()}
            draw_board(d, lpos, lroles, r=15, s=0.52)
            draw_board(d, rpos, rroles, r=15, s=0.52)
            # YOU: was a Spark on the left (seat 9) -> now a Builder on the left board
            yt = ease((f / FPS - 5.4) / 1.2)
            if yt > 0:
                x, y = lpos[4]
                d.ellipse([x - 19, y - 19, x + 19, y + 19], outline=GOLD, width=3)
                d.text((x, y + 26), "YOU: Spark to Builder", font=F_SMALL, fill=GOLD, anchor="mm")
            d.text((W // 2, 46), "Everyone moves one place closer to the centre", font=F_H2, fill=WHITE, anchor="mm")
            caption(d, "Guides become Legends - Builders become Guides - Sparks become Builders")
        yield img


def scene_ladder(d0, d1):
    """8s: one member's climb - Spark, Builder, Guide, Legend - then they leave."""
    steps = [("Spark", "outside edge"), ("Builder", "one in"), ("Guide", "beside the centre"),
             ("Legend", "the centre")]
    for f in range(FPS * 8):
        img, d = new_frame()
        t = f / FPS
        d.text((W // 2, 46), "One member's climb", font=F_H2, fill=WHITE, anchor="mm")
        for k, (role, where) in enumerate(steps):
            x = 180 + k * 310
            y = H // 2
            gt = ease((t - 0.5 - k * 1.4) / 0.8)
            if gt <= 0:
                circle(d, x, y, 34, BG, LINE, "", None, dotted=True)
                continue
            active = t < 0.5 + (k + 1) * 1.4
            fill = WHITE if active else ROLE_FILL["builder"]
            tcol = (16, 27, 48) if active else WHITE
            ring = GOLD if active else LINE
            circle(d, x, y, 34, fill, ring, role[0], tcol)
            if role == "Legend" and active:
                crown(d, x, y - 46, 1.2)
            d.text((x, y + 58), role, font=F_H2, fill=WHITE if active else MUTED, anchor="mm")
            d.text((x, y + 92), where, font=F_SMALL, fill=MUTED, anchor="mm")
            if k < 3:
                ax = x + 60
                d.line([(ax, y), (ax + 190, y)], fill=GOLD, width=3)
                d.polygon([(ax + 190, y - 8), (ax + 205, y), (ax + 190, y + 8)], fill=GOLD)
        if t > 6.6:
            a = int(255 * ease((t - 6.6) / 0.8))
            d.text((W // 2, H - 110), "At the centre, the board has done its job - and you step down",
                   font=F_CAP, fill=(*GOLD, a), anchor="mm")
        caption(d, "Three splits bring you to the centre")
        yield img


def scene_end(d0, d1):
    """4s: end card."""
    for f in range(FPS * 4):
        img, d = new_frame()
        t = ease(f / (FPS * 0.8))
        d.text((W // 2, H // 2 - 50), "Fill it. Split it. Move up.", font=F_TITLE, fill=GOLD, anchor="mm")
        d.text((W // 2, H // 2 + 40), "rise-20.com", font=F_H2, fill=(*WHITE, int(255 * t)), anchor="mm")
        yield img


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "board-explainer.mp4"
    scenes = [scene_title, scene_full, scene_fill, scene_split, scene_ladder, scene_end]
    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-preset", "medium", "-crf", "20", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    n = 0
    for sc in scenes:
        for img in sc(None, None):
            proc.stdin.write(img.tobytes())
            n += 1
    proc.stdin.close()
    proc.wait()
    print(f"{out}: {n} frames, {n / FPS:.1f}s, exit {proc.returncode}")


if __name__ == "__main__":
    main()
