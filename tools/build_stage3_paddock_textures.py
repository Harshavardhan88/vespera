"""
Project Vespera — Phase 5 Stage 3: Crisp 2K FIA Paddock, Trackside Hoarding, Garage Shutter,
LED Flag Matrix, Pit Box & Persistent Track Wear Decal Texture Generator (Pure NumPy + PNG).
Outputs cleanly to V:/VesperaStudio/Project/VesperaUE5/RawAssets/PBR_Phase4/Generated/
"""
import os
import struct
import zlib
import numpy as np

OUT_DIR = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\PBR_Phase4\Generated"
os.makedirs(OUT_DIR, exist_ok=True)


def write_png(path, img_u8):
    h, w, c = img_u8.shape
    color_type = 2 if c == 3 else 6
    raw = b"".join(b"\x00" + img_u8[y].tobytes() for y in range(h))

    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, color_type, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    print(f"  [STAGE3 PNG] {os.path.basename(path)} ({w}x{h}x{c}, {len(png)//1024} KB)")


def draw_rect(img, x0, y0, x1, y1, col):
    h, w = img.shape[:2]
    x0, x1 = max(0, int(x0)), min(w, int(x1))
    y0, y1 = max(0, int(y0)), min(h, int(y1))
    if x1 > x0 and y1 > y0:
        img[y0:y1, x0:x1] = col


FONT = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10001", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "/": ["00001", "00010", "00010", "00100", "01000", "01000", "10000"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def draw_text(img, text, cx, cy, sx, sy, col):
    text = text.upper()
    tw = len(text) * 6 * sx - sx
    th = 7 * sy
    x0 = int(cx - tw * 0.5)
    y0 = int(cy - th * 0.5)
    for idx, ch in enumerate(text):
        g = FONT.get(ch, FONT[" "])
        gx = x0 + idx * 6 * sx
        for ry, row in enumerate(g):
            for rx, b in enumerate(row):
                if b == "1":
                    draw_rect(img, gx + rx * sx, y0 + ry * sy, gx + (rx + 1) * sx, y0 + (ry + 1) * sy, col)


def gen_track_hoarding():
    """Continuous FIA Grand Prix barrier sponsor hoarding strip (2048x256) with 4 distinct European motorsport panels."""
    w, h = 2048, 256
    img = np.zeros((h, w, 3), dtype=np.uint8)
    panels = [
        ([18, 22, 34],   [215, 28, 32], "VESPERA GP",     [245, 246, 250]),
        ([235, 236, 240],[24, 28, 36],  "VESPERA CERAMIC",[196, 22, 28]),
        ([180, 20, 26],  [242, 198, 44],"MOTEC DATA",     [248, 248, 252]),
        ([20, 28, 46],   [242, 198, 44],"STUTTGART AERO", [244, 246, 250]),
    ]
    pw = w // 4
    for i, (bg, bar, label, fg) in enumerate(panels):
        x0 = i * pw
        draw_rect(img, x0, 0, x0 + pw, h, bg)
        draw_rect(img, x0, 0, x0 + pw, 22, bar)
        draw_rect(img, x0, h - 22, x0 + pw, h, bar)
        draw_rect(img, x0, 0, x0 + 6, h, [14, 16, 20])
        draw_text(img, label, x0 + pw * 0.5, h * 0.52, 5, 11, fg)
    # Realistic slight rubber & track-dust weathering near bottom edge
    yy = np.linspace(0, 1, h)[:, None, None]
    grime = np.clip((yy - 0.65) * 0.65, 0.0, 0.28)
    img = np.clip(img * (1.0 - grime), 0, 255).astype(np.uint8)
    write_png(os.path.join(OUT_DIR, "T_TrackHoarding_Strip.png"), img)


def gen_pitbay_headers():
    """Illuminated Pit Complex Team Bay Fascia Signs (2048x256)."""
    w, h = 2048, 256
    img = np.full((h, w, 3), [14, 16, 22], dtype=np.uint8)
    bays = [
        ("01 VESPERA FACTORY", [215, 26, 30]),
        ("02 STUTTGART GT3",   [238, 186, 36]),
        ("03 APEX CARBON F1",  [26, 152, 228]),
        ("04 ALPINE WORKS",    [215, 26, 30]),
    ]
    bw = w // 4
    for i, (txt, acc) in enumerate(bays):
        x0 = i * bw
        draw_rect(img, x0 + 8, 12, x0 + bw - 8, h - 12, [20, 23, 30])
        draw_rect(img, x0 + 8, 12, x0 + bw - 8, 30, acc)
        draw_rect(img, x0 + 8, h - 22, x0 + bw - 8, h - 12, acc)
        draw_text(img, txt, x0 + bw * 0.5, h * 0.54, 4, 9, [242, 245, 250])
    write_png(os.path.join(OUT_DIR, "T_PitBay_Header.png"), img)


def gen_garage_shutter():
    """Corrugated aluminum pit garage roller door Diffuse & Normal (512x512)."""
    sz = 512
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    rib = np.sin(2.0 * np.pi * (yy / 24.0)) * 0.5 + 0.5
    seam_v = ((xx % 256) < 3).astype(np.float32)
    hmap = rib * 0.85 * (1.0 - seam_v * 0.7)
    base = 0.24 + 0.14 * hmap
    # Subtle grime gradient near floor
    floor_dust = np.clip((yy / sz - 0.72) * 0.45, 0.0, 0.14)
    diff = np.clip(base - floor_dust, 0.08, 0.52)
    rgb = np.stack([diff * 0.96, diff * 0.98, diff * 1.04], axis=-1)
    write_png(os.path.join(OUT_DIR, "T_GarageShutter_Diff.png"), (rgb * 255).astype(np.uint8))

    gy, gx = np.gradient(hmap * 6.0)
    nx, ny, nz = -gx, -gy, np.ones_like(gx)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    norm = np.stack([(nx * inv) * 0.5 + 0.5, (ny * inv) * 0.5 + 0.5, (nz * inv) * 0.5 + 0.5], axis=-1)
    write_png(os.path.join(OUT_DIR, "T_GarageShutter_Norm.png"), (norm * 255).astype(np.uint8))


def gen_telemetry_desk_screen():
    """Glowing motorsport pit-wall multi-monitor telemetry display texture (512x256)."""
    w, h = 512, 256
    img = np.full((h, w, 3), [10, 14, 22], dtype=np.uint8)
    # 3 monitor bezels
    for m in range(3):
        x0 = 10 + m * 166
        draw_rect(img, x0, 16, x0 + 156, h - 16, [16, 22, 34])
        draw_rect(img, x0, 16, x0 + 156, 34, [196, 26, 30] if m == 0 else ([24, 140, 210] if m == 1 else [36, 178, 92]))
        # Timing rows or waveform graphs
        if m == 0:
            for r in range(8):
                ry = 48 + r * 22
                draw_rect(img, x0 + 10, ry, x0 + 144, ry + 10, [48, 56, 72] if r > 0 else [220, 180, 42])
        elif m == 1:
            for x in range(x0 + 8, x0 + 148):
                t = (x - x0) * 0.08
                y1 = int(120 + 48 * np.sin(t))
                y2 = int(150 + 36 * np.cos(t * 1.4))
                draw_rect(img, x, y1, x + 2, y1 + 3, [46, 232, 130])
                draw_rect(img, x, y2, x + 2, y2 + 3, [242, 74, 58])
        else:
            # Track sector radar map box
            draw_rect(img, x0 + 26, 62, x0 + 130, 194, [24, 34, 52])
            draw_rect(img, x0 + 42, 84, x0 + 114, 170, [16, 22, 34])
            draw_rect(img, x0 + 40, 82, x0 + 116, 86, [242, 198, 44])
            draw_rect(img, x0 + 40, 168, x0 + 116, 172, [46, 222, 118])
    write_png(os.path.join(OUT_DIR, "T_PitTelemetryScreen.png"), img)


def gen_pitbox_and_grid_markings():
    """FIA Pit Box Red/White Painted Brackets + Stenciled Grid P1..P8 Atlas (RGBA)."""
    # 1. Pit Box Brackets (512x512 RGBA)
    sz = 512
    pb = np.zeros((sz, sz, 4), dtype=np.uint8)
    # Crisp FIA crimson & white stop box outline + front-wheel stop bar
    draw_rect(pb, 24, 24, sz - 24, 48, [224, 28, 32, 235])
    draw_rect(pb, 24, sz - 48, sz - 24, sz - 24, [224, 28, 32, 235])
    draw_rect(pb, 24, 24, 48, sz - 24, [238, 240, 244, 230])
    draw_rect(pb, sz - 48, 24, sz - 24, sz - 24, [238, 240, 244, 230])
    # Front axle wheel-stop hash marks
    draw_rect(pb, sz - 120, 62, sz - 92, sz - 62, [242, 198, 42, 225])
    write_png(os.path.join(OUT_DIR, "T_PitBox_RGBA.png"), pb)

    # 2. Grid Numbers P1..P8 Atlas (2048x256 RGBA, 8 equal 256x256 cells)
    gw, gh = 2048, 256
    ga = np.zeros((gh, gw, 4), dtype=np.uint8)
    for i in range(8):
        cx = i * 256 + 128
        draw_text(ga, f"P{i+1}", cx, 128, 12, 18, [238, 240, 244, 225])
    write_png(os.path.join(OUT_DIR, "T_GridNumbers_RGBA.png"), ga)


def gen_persistent_wear_decals():
    """Persistent World Wear Decals: Barrier Impact Paint Scrape + Dragged Gravel Spill on Tarmac (RGBA)."""
    sz = 512
    rng = np.random.default_rng(5050)
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    u, v = xx / sz, yy / sz

    # 1. Barrier Impact Paint/Rubber Scrape Streak
    scrape = np.zeros((sz, sz, 4), dtype=np.uint8)
    horiz_env = np.sin(np.pi * u) ** 0.7
    band = np.exp(-0.5 * ((v - 0.5) / 0.14) ** 2)
    streaks = np.clip(0.55 + 0.45 * np.sin(v * 95.0 + rng.normal(0, 0.6, (sz, sz))), 0, 1)
    alpha = np.clip(horiz_env * band * streaks * 0.92, 0, 1)
    # Dark rubber + scraped metallic/white clearcoat paint scuffs
    scrape[:, :, 0] = np.clip(35 + 145 * (streaks > 0.78), 0, 255).astype(np.uint8)
    scrape[:, :, 1] = np.clip(36 + 145 * (streaks > 0.78), 0, 255).astype(np.uint8)
    scrape[:, :, 2] = np.clip(40 + 150 * (streaks > 0.78), 0, 255).astype(np.uint8)
    scrape[:, :, 3] = (alpha * 255).astype(np.uint8)
    write_png(os.path.join(OUT_DIR, "T_BarrierScrape_RGBA.png"), scrape)

    # 2. Dragged Gravel Stones on Asphalt Patch (physically reduces local grip!)
    grav = np.zeros((sz, sz, 4), dtype=np.uint8)
    # Scattered crisp light-grey/tan FIA trap pebbles clustered radially inside patch
    for _ in range(950):
        ang = rng.uniform(0, 2 * np.pi)
        rad = (rng.random() ** 0.75) * 215.0
        px = int(sz * 0.5 + np.cos(ang) * rad)
        py = int(sz * 0.5 + np.sin(ang) * rad * 0.72)
        pr = int(rng.integers(3, 9))
        shade = int(rng.integers(145, 205))
        draw_rect(grav, px - pr, py - pr, px + pr, py + pr, [shade, int(shade * 0.94), int(shade * 0.84), 235])
    # Subtle dusty gravel haze beneath stones
    dist2 = ((u - 0.5) / 0.44) ** 2 + ((v - 0.5) / 0.34) ** 2
    dust_a = np.clip((1.0 - dist2) * 0.42, 0.0, 0.42)
    mask_empty = grav[:, :, 3] == 0
    grav[mask_empty, 0] = 165
    grav[mask_empty, 1] = 155
    grav[mask_empty, 2] = 138
    grav[mask_empty, 3] = (dust_a[mask_empty] * 255).astype(np.uint8)
    write_png(os.path.join(OUT_DIR, "T_GravelSpill_RGBA.png"), grav)


def main():
    print("=== PHASE 5 STAGE 3: GENERATING 2K PADDOCK, HOARDING & PERSISTENT WEAR TEXTURES ===")
    gen_track_hoarding()
    gen_pitbay_headers()
    gen_garage_shutter()
    gen_telemetry_desk_screen()
    gen_pitbox_and_grid_markings()
    gen_persistent_wear_decals()
    print("[STAGE3 TEX] Complete!")


if __name__ == "__main__":
    main()
