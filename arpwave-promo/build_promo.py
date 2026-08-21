#!/usr/bin/env python3
"""Build the ARPwave at Just Right Body promo from the 9-panel story map."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
FRAMES = ROOT / "frames"
OVERLAYS = ROOT / "overlays"
WORK = ROOT / "work"
AUDIO = ROOT / "audio"
OUTPUT = ROOT / "output"
FONTS = ROOT / "fonts"

W, H = 1920, 1080
FPS = 30
SR = 44100
XFADE = 0.40

CYAN = (0, 210, 255, 255)
MAGENTA = (196, 64, 255, 255)
WHITE = (245, 248, 255, 255)
SOFT = (198, 210, 230, 230)
MUTED = (160, 176, 196, 210)

INTER_BOLD = "/usr/share/fonts/truetype/macos/Inter-Bold.ttf"
INTER_SEMI = "/usr/share/fonts/truetype/macos/Inter-SemiBold.ttf"
INTER_MED = "/usr/share/fonts/truetype/macos/Inter-Medium.ttf"
INTER_REG = "/usr/share/fonts/truetype/macos/Inter-Regular.ttf"
INTER_ITAL = "/usr/share/fonts/truetype/macos/Inter-Italic.ttf"
VIBES = str(FONTS / "GreatVibes-Regular.ttf")
ORBITRON = str(FONTS / "Orbitron-Bold.ttf")


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def measure(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def new_overlay() -> Image.Image:
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def gradient_scrim(side: str = "bottom", height: int = 420, alpha: int = 210) -> Image.Image:
    img = new_overlay()
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    if side == "bottom":
        for y in range(H - height, H):
            t = (y - (H - height)) / height
            a = int(alpha * (t**1.35))
            arr[y, :, :] = (0, 0, 0, a)
    elif side == "top":
        for y in range(height):
            t = 1 - (y / height)
            a = int(alpha * (t**1.25))
            arr[y, :, :] = (0, 0, 0, a)
    elif side == "left":
        width = 980
        for x in range(width):
            t = 1 - (x / width)
            a = int(alpha * (t**1.15))
            arr[:, x, :] = (0, 0, 0, a)
    elif side == "full":
        arr[:, :, 3] = 90
    img = Image.fromarray(arr, "RGBA")
    return img


def draw_glow_text(
    base: Image.Image,
    xy: tuple[int, int],
    text: str,
    fnt: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    glow: tuple[int, int, int, int] = (0, 180, 255, 90),
    radius: int = 10,
) -> None:
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text(xy, text, font=fnt, fill=glow)
    layer = layer.filter(ImageFilter.GaussianBlur(radius=radius))
    base.alpha_composite(layer)
    d2 = ImageDraw.Draw(base)
    d2.text(xy, text, font=fnt, fill=fill)


def draw_multiline(
    base: Image.Image,
    x: int,
    y: int,
    lines: list[str],
    fnt: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    gap: int = 10,
    glow: tuple[int, int, int, int] | None = None,
) -> int:
    d = ImageDraw.Draw(base)
    cy = y
    for line in lines:
        if glow:
            draw_glow_text(base, (x, cy), line, fnt, fill, glow=glow, radius=6)
        else:
            d.text((x, cy), line, font=fnt, fill=fill)
        _w, h = measure(d, line if line else "Ag", fnt)
        cy += h + gap
    return cy


def draw_rule(base: Image.Image, x: int, y: int, width: int, color=CYAN, thickness: int = 3) -> None:
    d = ImageDraw.Draw(base)
    d.rectangle([x, y, x + width, y + thickness], fill=color)
    glow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.rectangle([x, y - 2, x + width, y + thickness + 2], fill=(color[0], color[1], color[2], 70))
    glow = glow.filter(ImageFilter.GaussianBlur(6))
    base.alpha_composite(glow)
    d.rectangle([x, y, x + width, y + thickness], fill=color)


def draw_arpwave(base: Image.Image, x: int, y: int, scale: float = 1.0, centered: bool = False) -> tuple[int, int, int, int]:
    arp_f = font(INTER_BOLD, int(76 * scale))
    wave_f = font(VIBES, int(92 * scale))
    d = ImageDraw.Draw(base)
    arp_w, arp_h = measure(d, "ARP", arp_f)
    wave_w, wave_h = measure(d, "wave", wave_f)
    total_w = arp_w + int(wave_w * 0.78)
    if centered:
        x = x - total_w // 2
    draw_glow_text(base, (x, y), "ARP", arp_f, CYAN, glow=(0, 190, 255, 110), radius=12)
    wx = x + arp_w - int(18 * scale)
    wy = y + int(8 * scale)
    draw_glow_text(base, (wx, wy), "wave", wave_f, MAGENTA, glow=(190, 40, 255, 120), radius=10)
    return x, y, total_w, max(arp_h, wave_h + int(16 * scale))


def step_badge(base: Image.Image, x: int, y: int, number: str, label: str) -> int:
    fnt = font(ORBITRON, 36)
    small = font(INTER_SEMI, 28)
    d = ImageDraw.Draw(base)
    text = f"STEP {number}   {label}"
    tw, th = measure(d, text, fnt)
    pad_x, pad_y = 22, 14
    box = [x, y, x + tw + pad_x * 2, y + th + pad_y * 2]
    glow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.rounded_rectangle(box, radius=8, outline=(0, 210, 255, 160), width=2)
    glow = glow.filter(ImageFilter.GaussianBlur(8))
    base.alpha_composite(glow)
    d.rounded_rectangle(box, radius=8, outline=CYAN, width=2, fill=(0, 12, 24, 140))
    # draw STEP n in orbitron and label in inter
    prefix = f"STEP {number}"
    pw, _ = measure(d, prefix, fnt)
    draw_glow_text(base, (x + pad_x, y + pad_y - 2), prefix, fnt, CYAN, glow=(0, 180, 255, 80), radius=6)
    d.text((x + pad_x + pw + 18, y + pad_y + 4), "•", font=small, fill=MAGENTA)
    d.text((x + pad_x + pw + 36, y + pad_y + 2), label, font=small, fill=WHITE)
    return box[3]


def knockout_black(path: Path, thresh: int = 22) -> Image.Image:
    im = Image.open(path).convert("RGBA")
    arr = np.array(im)
    lum = arr[:, :, 0].astype(np.int16) + arr[:, :, 1].astype(np.int16) + arr[:, :, 2].astype(np.int16)
    arr[:, :, 3] = np.where(lum < thresh * 3, 0, arr[:, :, 3])
    # boost remaining alpha on midtones
    return Image.fromarray(arr, "RGBA")


def crop_to_16x9(im: Image.Image) -> Image.Image:
    im = im.convert("RGB")
    src_w, src_h = im.size
    target_ratio = 16 / 9
    src_ratio = src_w / src_h
    if src_ratio > target_ratio:
        new_w = int(src_h * target_ratio)
        left = (src_w - new_w) // 2
        im = im.crop((left, 0, left + new_w, src_h))
    else:
        new_h = int(src_w / target_ratio)
        top = (src_h - new_h) // 2
        im = im.crop((0, top, src_w, top + new_h))
    return im.resize((2400, 1350), Image.Resampling.LANCZOS)


def prepare_plates() -> dict[str, Path]:
    WORK.mkdir(exist_ok=True)
    mapping = {
        "intro": None,
        "p1": FRAMES / "panel_01_sprint.png",
        "p2": FRAMES / "panel_02_hardware_software.png",
        "p3": FRAMES / "panel_03_compensation.png",
        "p4": FRAMES / "panel_04_pattern.png",
        "p5": FRAMES / "panel_05_diagnose.png",
        "p6": FRAMES / "panel_06_stimulate.png",
        "p7": FRAMES / "panel_07_retrain.png",
        "p8": FRAMES / "panel_08_result.png",
        "p9": FRAMES / "panel_09_cta.png",
    }
    out = {}
    # intro plate: dark with faint energy wash from panel 9
    intro = Image.new("RGB", (2400, 1350), (4, 6, 10))
    src = crop_to_16x9(Image.open(FRAMES / "panel_09_cta.png"))
    src = Image.blend(intro, src, 0.22)
    intro_path = WORK / "plate_intro.png"
    src.save(intro_path, "PNG")
    out["intro"] = intro_path
    for key, path in mapping.items():
        if path is None:
            continue
        plate = crop_to_16x9(Image.open(path))
        dest = WORK / f"plate_{key}.png"
        plate.save(dest, "PNG")
        out[key] = dest
    return out


def make_overlays() -> dict[str, Path]:
    OVERLAYS.mkdir(exist_ok=True)
    paths: dict[str, Path] = {}

    # INTRO
    img = new_overlay()
    img.alpha_composite(gradient_scrim("full", alpha=70))
    cx, cy = W // 2, H // 2 - 40
    _, _, lw, lh = draw_arpwave(img, cx, cy - 30, scale=1.35, centered=True)
    sub = font(INTER_MED, 28)
    d = ImageDraw.Draw(img)
    line = "AT JUST RIGHT BODY"
    tw, th = measure(d, line, sub)
    d.text((cx - tw // 2, cy + 110), line, font=sub, fill=SOFT)
    draw_rule(img, cx - 90, cy + 96, 180, MAGENTA, 2)
    kicker = font(INTER_SEMI, 20)
    k = "NEUROMUSCULAR RETRAINING"
    kw, _ = measure(d, k, kicker)
    draw_glow_text(img, (cx - kw // 2, cy - 96), k, kicker, CYAN, glow=(0, 200, 255, 140), radius=8)
    p = OVERLAYS / "intro.png"
    img.save(p)
    paths["intro"] = p

    # P1
    img = new_overlay()
    img.alpha_composite(gradient_scrim("bottom", 460, 200))
    img.alpha_composite(gradient_scrim("top", 180, 90))
    draw_arpwave(img, 72, 48, scale=0.55)
    kicker_f = font(INTER_SEMI, 22)
    title_f = font(INTER_BOLD, 54)
    body_f = font(INTER_REG, 28)
    d = ImageDraw.Draw(img)
    d.text((72, 820), "HOW DOES ARPWAVE WORK?", font=kicker_f, fill=CYAN)
    draw_glow_text(img, (72, 858), "A 3-step process.", title_f, WHITE, glow=(0, 0, 0, 180), radius=8)
    draw_multiline(
        img,
        72,
        936,
        ["Find the source. Retrain the pattern.", "Restore better movement."],
        body_f,
        SOFT,
        gap=6,
    )
    p = OVERLAYS / "p1.png"
    img.save(p)
    paths["p1"] = p

    # P2
    img = new_overlay()
    img.alpha_composite(gradient_scrim("bottom", 400, 220))
    img.alpha_composite(gradient_scrim("top", 220, 160))
    d = ImageDraw.Draw(img)
    top = font(INTER_SEMI, 26)
    t = "Think of your body as hardware and software."
    tw, th = measure(d, t, top)
    pad_x, pad_y = 32, 14
    bx = (W - tw) // 2
    pill = [bx - pad_x, 48, bx + tw + pad_x, 48 + th + pad_y * 2]
    d.rounded_rectangle(pill, radius=22, fill=(0, 8, 18, 210), outline=CYAN, width=2)
    d.text((bx, 48 + pad_y), t, font=top, fill=WHITE)
    left_title = font(INTER_BOLD, 48)
    right_title = font(INTER_BOLD, 48)
    cap = font(INTER_REG, 22)
    draw_glow_text(img, (120, 900), "HARDWARE", left_title, WHITE)
    d.text((124, 968), "musculoskeletal system", font=cap, fill=CYAN)
    rw, _ = measure(d, "SOFTWARE", right_title)
    draw_glow_text(img, (W - 120 - rw, 900), "SOFTWARE", right_title, WHITE, glow=(180, 40, 255, 90))
    sw, _ = measure(d, "neurological system", cap)
    d.text((W - 120 - sw, 968), "neurological system", font=cap, fill=MAGENTA)
    p = OVERLAYS / "p2.png"
    img.save(p)
    paths["p2"] = p

    # P3
    img = new_overlay()
    img.alpha_composite(gradient_scrim("bottom", 400, 200))
    d = ImageDraw.Draw(img)
    k = font(INTER_SEMI, 22)
    draw_glow_text(img, (80, 816), "THE BODY ADAPTS", k, (255, 140, 90, 255), glow=(255, 80, 40, 140), radius=7)
    draw_glow_text(img, (80, 858), "Your body compensates.", font(INTER_BOLD, 52), WHITE)
    draw_multiline(img, 80, 936, ["It learns to protect you."], font(INTER_REG, 30), SOFT)
    p = OVERLAYS / "p3.png"
    img.save(p)
    paths["p3"] = p

    # P4
    img = new_overlay()
    img.alpha_composite(gradient_scrim("bottom", 430, 215))
    d = ImageDraw.Draw(img)
    draw_glow_text(img, (80, 796), "THEN IT STICKS", font(INTER_SEMI, 22), (226, 150, 255, 255), glow=(190, 40, 255, 140), radius=7)
    draw_glow_text(img, (80, 842), "Compensation becomes the pattern.", font(INTER_BOLD, 46), WHITE)
    draw_multiline(
        img,
        80,
        920,
        ["And the pattern keeps you from performing your best."],
        font(INTER_REG, 28),
        SOFT,
    )
    p = OVERLAYS / "p4.png"
    img.save(p)
    paths["p4"] = p

    # P5
    img = new_overlay()
    img.alpha_composite(gradient_scrim("top", 360, 170))
    img.alpha_composite(gradient_scrim("bottom", 220, 120))
    y2 = step_badge(img, 72, 56, "1", "DIAGNOSE")
    draw_multiline(
        img,
        80,
        y2 + 28,
        ["Identify the pattern reinforced by pain.", "We find where the signal is broken down."],
        font(INTER_REG, 28),
        WHITE,
        gap=8,
        glow=(0, 0, 0, 140),
    )
    p = OVERLAYS / "p5.png"
    img.save(p)
    paths["p5"] = p

    # P6
    img = new_overlay()
    img.alpha_composite(gradient_scrim("top", 360, 170))
    img.alpha_composite(gradient_scrim("bottom", 220, 110))
    y2 = step_badge(img, 72, 56, "2", "STIMULATE")
    draw_multiline(
        img,
        80,
        y2 + 28,
        ["Deliver a precise electrical signal.", "Rebuild proper neuromuscular signaling."],
        font(INTER_REG, 28),
        WHITE,
        gap=8,
        glow=(0, 0, 0, 140),
    )
    p = OVERLAYS / "p6.png"
    img.save(p)
    paths["p6"] = p

    # P7
    img = new_overlay()
    img.alpha_composite(gradient_scrim("bottom", 400, 200))
    img.alpha_composite(gradient_scrim("top", 220, 90))
    y2 = step_badge(img, 72, 56, "3", "RETRAIN")
    draw_multiline(
        img,
        80,
        860,
        ["Retrain by moving with the signal.", "Remove the compensatory pattern — and the pain."],
        font(INTER_REG, 28),
        WHITE,
        gap=8,
        glow=(0, 0, 0, 160),
    )
    p = OVERLAYS / "p7.png"
    img.save(p)
    paths["p7"] = p

    # P8
    img = new_overlay()
    img.alpha_composite(gradient_scrim("bottom", 420, 210))
    d = ImageDraw.Draw(img)
    draw_glow_text(img, (80, 800), "THE RESULT", font(INTER_SEMI, 22), CYAN, glow=(0, 200, 255, 130), radius=7)
    draw_glow_text(img, (80, 838), "Retrain the pattern. Restore the movement.", font(INTER_BOLD, 40), WHITE)
    draw_glow_text(
        img,
        (80, 910),
        "Better signals.  Better movement.  Better you.",
        font(INTER_SEMI, 34),
        CYAN,
        glow=(0, 180, 255, 80),
        radius=8,
    )
    p = OVERLAYS / "p8.png"
    img.save(p)
    paths["p8"] = p

    # P9 CTA
    img = new_overlay()
    img.alpha_composite(gradient_scrim("left", alpha=200))
    hex_icon = knockout_black(FRAMES / "hex_runner_icon.png")
    # square-crop the glowing mark
    bw, bh = hex_icon.size
    side = min(bw, bh)
    hex_icon = hex_icon.crop(((bw - side) // 2, (bh - side) // 2, (bw + side) // 2, (bh + side) // 2))
    hex_icon = hex_icon.resize((168, 168), Image.Resampling.LANCZOS)
    img.alpha_composite(hex_icon, (72, 210))
    draw_glow_text(img, (72, 410), "MOVE BETTER.", font(INTER_BOLD, 64), WHITE)
    draw_glow_text(img, (72, 490), "PERFORM BETTER.", font(INTER_BOLD, 64), WHITE, glow=(180, 40, 255, 90))
    draw_arpwave(img, 72, 600, scale=0.85)
    d = ImageDraw.Draw(img)
    d.text((76, 720), "AT JUST RIGHT BODY", font=font(INTER_SEMI, 26), fill=SOFT)
    draw_rule(img, 76, 768, 320, CYAN, 3)
    p = OVERLAYS / "p9.png"
    img.save(p)
    paths["p9"] = p

    return paths


SCENES = [
    # id, duration, zoom start/end, pan x per frame, pan y per frame, overlay fade in
    dict(id="intro", dur=2.3, z0=1.04, z1=1.10, px=0.0, py=0.0),
    dict(id="p1", dur=5.6, z0=1.00, z1=1.14, px=0.55, py=-0.05),
    dict(id="p2", dur=5.4, z0=1.02, z1=1.10, px=0.0, py=0.0),
    dict(id="p3", dur=5.0, z0=1.00, z1=1.12, px=0.15, py=0.12),
    dict(id="p4", dur=5.0, z0=1.02, z1=1.12, px=0.20, py=0.0),
    dict(id="p5", dur=5.6, z0=1.00, z1=1.16, px=0.10, py=-0.08),
    dict(id="p6", dur=5.6, z0=1.02, z1=1.18, px=0.08, py=0.10),
    dict(id="p7", dur=6.2, z0=1.00, z1=1.12, px=0.12, py=0.08),
    dict(id="p8", dur=5.3, z0=1.00, z1=1.13, px=0.50, py=-0.04),
    dict(id="p9", dur=6.6, z0=1.12, z1=1.02, px=-0.15, py=0.0),
]


def run_ffmpeg(cmd: list[str], label: str) -> None:
    print(label, flush=True)
    proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        print(proc.stderr[-4000:])
        raise RuntimeError(f"ffmpeg failed: {label}")


def zoompan_expr(scene: dict) -> str:
    frames = int(scene["dur"] * FPS) + 4
    z0, z1 = scene["z0"], scene["z1"]
    z = f"{z0}+({z1}-{z0})*on/{frames}"
    x = (
        f"min(iw-iw/zoom-1,max(0,iw/2-(iw/zoom/2)+({scene['px']})*on))"
    )
    y = (
        f"min(ih-ih/zoom-1,max(0,ih/2-(ih/zoom/2)+({scene['py']})*on))"
    )
    return (
        f"scale=2400:1350:flags=lanczos,"
        f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={W}x{H}:fps={FPS},"
        f"trim=duration={scene['dur']}:start=0,setpts=PTS-STARTPTS"
    )


def make_lightning_clip(dest: Path, duration: float) -> Path:
    """Looping magenta electrical arcs on black, for screen-blend overlay."""
    frames_dir = WORK / "lightning_frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True)
    rng = np.random.default_rng(21)
    n_unique = 18
    starts = [(420, 160), (680, 200), (510, 340), (780, 140), (390, 280)]
    ends = [(1380, 820), (1100, 640), (1480, 720), (1240, 880), (990, 760)]

    def bolt(draw: ImageDraw.ImageDraw, p0, p1, color, width: int, segs: int, jag: int) -> None:
        pts = [p0]
        for i in range(1, segs):
            t = i / segs
            x = int(p0[0] + (p1[0] - p0[0]) * t + int(rng.integers(-jag, jag + 1)))
            y = int(p0[1] + (p1[1] - p0[1]) * t + int(rng.integers(-jag // 2, jag // 2 + 1)))
            pts.append((x, y))
        pts.append(p1)
        draw.line(pts, fill=color, width=width, joint="curve")
        # branches
        if segs > 5:
            mid = pts[segs // 2]
            bx = mid[0] + int(rng.integers(-80, 80))
            by = mid[1] + int(rng.integers(-70, 70))
            draw.line([mid, (bx, by)], fill=color, width=max(1, width - 1))

    for i in range(n_unique):
        im = Image.new("RGB", (W, H), (0, 0, 0))
        glow = Image.new("RGB", (W, H), (0, 0, 0))
        gd = ImageDraw.Draw(glow)
        d = ImageDraw.Draw(im)
        p0 = starts[i % len(starts)]
        p1 = ends[i % len(ends)]
        bolt(gd, p0, p1, (90, 20, 140), 14, 9, 42)
        bolt(gd, p0, p1, (160, 40, 220), 8, 10, 36)
        glow = glow.filter(ImageFilter.GaussianBlur(10))
        im = Image.blend(im, glow, 0.85)
        d = ImageDraw.Draw(im)
        bolt(d, p0, p1, (230, 140, 255), 4, 11, 30)
        bolt(d, p0, p1, (255, 230, 255), 2, 12, 22)
        # occasional second bolt
        if i % 3 == 0:
            bolt(d, (p0[0] + 40, p0[1] + 30), (p1[0] - 30, p1[1] - 20), (210, 90, 255), 3, 9, 40)
        im.save(frames_dir / f"bolt_{i:02d}.png")

    # hold each unique frame 2 video frames at 30fps
    cmd = [
        "ffmpeg", "-y",
        "-framerate", "30",
        "-i", str(frames_dir / "bolt_%02d.png"),
        "-vf", f"loop=loop=-1:size={n_unique}:start=0,trim=duration={duration:.3f},fps={FPS}",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        str(dest),
    ]
    run_ffmpeg(cmd, "lightning overlay")
    return dest


def render_clip(scene: dict, plate: Path, overlay: Path, dest: Path) -> None:
    dur = scene["dur"]
    fade_out_start = max(0.2, dur - XFADE - 0.12)
    if scene["id"] == "p6":
        bolt = WORK / "lightning.mp4"
        make_lightning_clip(bolt, dur)
        vf = (
            f"[0:v]{zoompan_expr(scene)},format=gbrp,"
            f"eq=contrast=1.06:saturation=1.12:gamma=0.98,"
            f"vignette=PI/5,format=yuv420p[bg];"
            f"[2:v]format=yuv420p,eq=brightness='0.08*sin(2*PI*t*10)':saturation=1.3[lg];"
            f"[bg][lg]blend=all_mode=screen:all_opacity=0.78[lit];"
            f"[1:v]format=rgba,fade=t=in:st=0.28:d=0.42:alpha=1,"
            f"fade=t=out:st={fade_out_start:.2f}:d=0.32:alpha=1[ol];"
            f"[lit][ol]overlay=0:0:shortest=1,fps={FPS},format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-t", f"{dur:.3f}", "-i", str(plate),
            "-loop", "1", "-t", f"{dur:.3f}", "-i", str(overlay),
            "-i", str(bolt),
            "-filter_complex", vf,
            "-t", f"{dur:.3f}",
            "-r", str(FPS),
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-an",
            str(dest),
        ]
    else:
        vf = (
            f"[0:v]{zoompan_expr(scene)},format=gbrp,"
            f"eq=contrast=1.06:saturation=1.12:gamma=0.98,"
            f"vignette=PI/5,format=yuv420p[bg];"
            f"[1:v]format=rgba,fade=t=in:st=0.28:d=0.42:alpha=1,"
            f"fade=t=out:st={fade_out_start:.2f}:d=0.32:alpha=1[ol];"
            f"[bg][ol]overlay=0:0:shortest=1,fps={FPS},format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-t", f"{dur:.3f}", "-i", str(plate),
            "-loop", "1", "-t", f"{dur:.3f}", "-i", str(overlay),
            "-filter_complex", vf,
            "-t", f"{dur:.3f}",
            "-r", str(FPS),
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-an",
            str(dest),
        ]
    run_ffmpeg(cmd, f"render {dest.name}")


def concat_xfade(clips: list[Path], dest: Path) -> float:
    n = len(clips)
    durs = [ffprobe_dur(c) for c in clips]
    inputs = []
    for c in clips:
        inputs += ["-i", str(c)]
    filters = []
    last = "[0:v]"
    total = durs[0]
    offset = total - XFADE
    for i in range(1, n):
        out = f"[v{i}]" if i < n - 1 else "[vout]"
        filters.append(
            f"{last}[{i}:v]xfade=transition=fade:duration={XFADE}:offset={offset:.3f}{out}"
        )
        last = out
        total = total + durs[i] - XFADE
        offset = total - XFADE
    fc = ";".join(filters)
    cmd = [
        "ffmpeg", "-y", *inputs,
        "-filter_complex", fc,
        "-map", "[vout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(dest),
    ]
    print("xfade concat", "durs", [round(d, 2) for d in durs], flush=True)
    run_ffmpeg(cmd, "xfade concat")
    return total


# --- audio ---
def env_adsr(n: int, a: float, d: float, s: float, r: float) -> np.ndarray:
    ea, ed, er = int(a * n), int(d * n), int(r * n)
    ea, ed, er = max(ea, 1), max(ed, 1), max(er, 1)
    es = max(n - ea - ed - er, 1)
    return np.concatenate(
        [
            np.linspace(0, 1, ea, endpoint=False),
            np.linspace(1, s, ed, endpoint=False),
            np.full(es, s),
            np.linspace(s, 0, er),
        ]
    )[:n]


def midi(n: float) -> float:
    return 440.0 * (2 ** ((n - 69) / 12.0))


def make_audio(duration: float, path: Path) -> None:
    n = int(SR * (duration + 0.4))
    t = np.arange(n) / SR
    mix = np.zeros((n, 2), dtype=np.float64)
    bpm = 96.0
    beat = 60.0 / bpm

    # evolving sub drone
    drone_l = 0.16 * np.sin(2 * np.pi * 36.7 * t) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.07 * t))
    drone_r = 0.16 * np.sin(2 * np.pi * 36.7 * t + 0.15) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.07 * t + 1.2))
    pad = (
        0.07 * np.sin(2 * np.pi * midi(51) * t)
        + 0.05 * np.sin(2 * np.pi * midi(55) * t + 0.4)
        + 0.045 * np.sin(2 * np.pi * midi(58) * t + 0.9)
        + 0.04 * np.sin(2 * np.pi * midi(63) * t + 1.4)
    )
    pad_env = np.clip((t - 0.4) / 3.0, 0, 1) * np.clip((duration - t) / 2.8, 0, 1)
    mix[:, 0] += drone_l + pad * pad_env
    mix[:, 1] += drone_r + pad * pad_env * 0.92

    # shimmer
    shimmer = 0.012 * np.sin(2 * np.pi * midi(75) * t + 4 * np.sin(2 * np.pi * 0.2 * t))
    mix[:, 0] += shimmer * pad_env
    mix[:, 1] += np.roll(shimmer, 180) * pad_env

    # pulse / kick from ~2.2s, stronger after 12s
    rng = np.random.default_rng(7)
    start_kick = 2.15
    for i, bt in enumerate(np.arange(start_kick, duration - 0.3, beat)):
        k0 = int(bt * SR)
        kn = int(0.18 * SR)
        if k0 + kn >= n:
            break
        tt = np.arange(kn) / SR
        freq = 130 * np.exp(-22 * tt)
        kick = np.sin(2 * np.pi * freq * tt) * np.exp(-14 * tt)
        click = (rng.uniform(-1, 1, kn) * np.exp(-90 * tt)) * 0.18
        gain = 0.28 if i % 4 == 0 else 0.20
        if bt > 12:
            gain *= 1.25
        if bt > 24:
            gain *= 1.15
        if bt > duration - 7:
            gain *= 0.55
        mix[k0 : k0 + kn, 0] += (kick + click) * gain
        mix[k0 : k0 + kn, 1] += (kick + click * 0.7) * gain

        # hat
        hn = int(0.05 * SR)
        hat = rng.uniform(-1, 1, hn) * np.exp(-np.linspace(0, 28, hn))
        # highpass-ish by differentiating
        hat = np.convolve(hat, [1, -1], mode="same")
        hg = 0.045 if i % 2 == 0 else 0.03
        mix[k0 : k0 + hn, 0] += hat * hg
        mix[k0 : k0 + hn, 1] += np.roll(hat, 3) * hg

    # arp in the 3-step section (~18s to 38s)
    notes = [63, 67, 70, 75, 70, 67, 63, 58]  # Eb minor-ish
    arp_start, arp_end = 17.8, 39.0
    step = beat / 2
    k = 0
    tt0 = arp_start
    while tt0 < arp_end:
        note = notes[k % len(notes)]
        f = midi(note)
        a0 = int(tt0 * SR)
        ln = int(0.22 * SR)
        if a0 + ln >= n:
            break
        tt = np.arange(ln) / SR
        wave = np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(2 * np.pi * f * 2 * tt)
        wave *= np.exp(-6 * tt) * 0.07
        pan = 0.3 if k % 2 == 0 else 0.7
        mix[a0 : a0 + ln, 0] += wave * (1 - pan)
        mix[a0 : a0 + ln, 1] += wave * pan
        k += 1
        tt0 += step

    # electrical zaps around stimulate (~24-30s)
    for zt in (24.3, 25.8, 27.6, 29.1):
        a0 = int(zt * SR)
        ln = int(0.16 * SR)
        tt = np.arange(ln) / SR
        zap = np.sin(2 * np.pi * (420 + 1800 * tt) * tt + 8 * np.sin(2 * np.pi * 70 * tt))
        zap *= np.exp(-18 * tt) * 0.09
        mix[a0 : a0 + ln, 0] += zap
        mix[a0 : a0 + ln, 1] += zap * 0.85

    # whoosh at each transition-ish
    offsets = [2.1, 7.3, 12.3, 16.9, 21.5, 26.7, 31.9, 37.7, 42.6]
    for i, wt in enumerate(offsets):
        a0 = int(wt * SR)
        ln = int(0.55 * SR)
        if a0 + ln >= n:
            continue
        noise = rng.uniform(-1, 1, ln)
        # simple lowpass by moving average that opens
        who = np.convolve(noise, np.ones(24) / 24, mode="same")
        env = np.hanning(ln) ** 1.2
        g = 0.07
        mix[a0 : a0 + ln, 0] += who * env * g
        mix[a0 : a0 + ln, 1] += np.roll(who, 40) * env * g

    # lift choir-ish fifths for result/cta
    lift = np.clip((t - 38.5) / 2.0, 0, 1) * np.clip((duration + 0.2 - t) / 3.5, 0, 1)
    choir = (
        0.05 * np.sin(2 * np.pi * midi(63) * t)
        + 0.04 * np.sin(2 * np.pi * midi(70) * t + 0.3)
        + 0.035 * np.sin(2 * np.pi * midi(75) * t + 0.6)
    )
    mix[:, 0] += choir * lift
    mix[:, 1] += choir * lift * 0.95

    # fade in/out
    fade_in = np.clip(t / 0.8, 0, 1)
    fade_out = np.clip((duration - t) / 1.6, 0, 1)
    mix *= fade_in[:, None] * fade_out[:, None]

    # gentle limiter
    peak = np.max(np.abs(mix)) + 1e-9
    mix = mix / peak * 0.92
    # soft clip
    mix = np.tanh(mix * 1.15) / np.tanh(1.15)

    pcm = np.clip(mix, -1, 1)
    pcm_i16 = (pcm * 32767).astype(np.int16)
    import wave

    path.parent.mkdir(exist_ok=True)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm_i16.tobytes())
    print("audio", path, "dur", duration)


def mux(video: Path, audio: Path, dest: Path, duration: float) -> None:
    cmd = [
        "ffmpeg", "-y",
        "-i", str(video),
        "-i", str(audio),
        "-filter_complex",
        f"[0:v]fade=t=in:st=0:d=0.6,fade=t=out:st={duration-1.15:.2f}:d=1.1,format=yuv420p[v];"
        f"[1:a]aformat=sample_fmts=fltp:channel_layouts=stereo:sample_rates=48000,"
        f"afade=t=in:st=0:d=0.5,afade=t=out:st={duration-1.4:.2f}:d=1.3,"
        f"loudnorm=I=-14:TP=-1.5:LRA=11[a]",
        "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17",
        "-c:a", "aac", "-ar", "48000", "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        str(dest),
    ]
    run_ffmpeg(cmd, f"mux {dest.name}")


def ffprobe_dur(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=nw=1:nk=1", str(path),
        ],
        text=True,
    )
    return float(out.strip())


def main() -> int:
    for d in (WORK, OVERLAYS, AUDIO, OUTPUT):
        d.mkdir(parents=True, exist_ok=True)

    print("plates…")
    plates = prepare_plates()
    print("overlays…")
    overlays = make_overlays()

    clips = []
    for scene in SCENES:
        dest = WORK / f"clip_{scene['id']}.mp4"
        render_clip(scene, plates[scene["id"]], overlays[scene["id"]], dest)
        clips.append(dest)

    silent = WORK / "silent.mp4"
    total = concat_xfade(clips, silent)
    actual = ffprobe_dur(silent)
    print(f"video duration {actual:.2f}s (planned {total:.2f}s)")

    wav = AUDIO / "score.wav"
    make_audio(actual, wav)

    final = OUTPUT / "ARPwave_JustRightBody_promo.mp4"
    mux(silent, wav, final, actual)
    preview = OUTPUT / "ARPwave_JustRightBody_promo_720p.mp4"
    run_ffmpeg(
        [
            "ffmpeg", "-y", "-i", str(final),
            "-vf", "scale=1280:720",
            "-c:v", "libx264", "-preset", "fast", "-crf", "23",
            "-c:a", "aac", "-ar", "48000", "-b:a", "128k",
            "-movflags", "+faststart",
            str(preview),
        ],
        "720p preview",
    )
    print("wrote", final, "size", final.stat().st_size)
    print("wrote", preview, "size", preview.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
