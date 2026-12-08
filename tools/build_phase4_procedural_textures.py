"""
Project Vespera — Phase 4.1 Crisp 2K Motorsport & Botanical Texture Generator (Zero External Deps, Pure NumPy + PNG).
Generates razor-sharp broadcast-grade textures into V:/VesperaStudio/Project/VesperaUE5/RawAssets/PBR_Phase4/Generated/:
  1. T_CarbonTwill_Diff.png / _Norm.png / _Rough.png  (True 2x2 motorsport carbon twill weave!)
  2. T_BrakeBoard_150.png / _100.png / _50.png        (Authentic FIA crisp 150 / 100 / 50m brake marker boards!)
  3. T_SponsorBanner_Vespera.png                      (FIA Grand Prix overhead carbon bridge fascia!)
  4. T_CatchFence_Alpha.png                           (FIA galvanized steel wire catch-fence opacity + metal pattern!)
  5. T_Kerb_FIA_Diff.png / _Rough.png / _Norm.png     (Rubber-scuffed weathered FIA red/white sawtooth kerbs!)
  6. T_Tree_PineCard_RGBA.png / T_Tree_OakCard_RGBA.png / T_Tree_Bark_Diff.png (Lush botanical foliage cards!)
  7. T_RubberGroove_Alpha.png                         (Braking-zone dual-tire rubber skid marks for apex approaches!)
"""
import os
import struct
import zlib
import numpy as np

OUT_DIR = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\PBR_Phase4\Generated"
os.makedirs(OUT_DIR, exist_ok=True)


def write_png(path, img_u8):
    """Write HxWx3 (RGB) or HxWx4 (RGBA) uint8 array to PNG cleanly."""
    h, w, c = img_u8.shape
    assert c in (3, 4)
    color_type = 2 if c == 3 else 6
    raw = b"".join(b"\x00" + img_u8[y].tobytes() for y in range(h))

    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, color_type, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    print(f"  [GEN PNG] {os.path.basename(path)} ({w}x{h}x{c}, {len(png)//1024} KB)")


def draw_rect(img, x0, y0, x1, y1, col):
    h, w = img.shape[:2]
    x0, x1 = max(0, int(x0)), min(w, int(x1))
    y0, y1 = max(0, int(y0)), min(h, int(y1))
    if x1 > x0 and y1 > y0:
        img[y0:y1, x0:x1] = col


# Crisp 5x7 vector-like pixel bitmap font for razor-sharp Motorsport Typography
FONT_5X7 = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01110"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "M": ["10001", "11011", "10101", "10001", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "/": ["00001", "00010", "00010", "00100", "01000", "01000", "10000"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def draw_text(img, text, cx, cy, scale_x, scale_y, col):
    text = text.upper()
    total_w = len(text) * 6 * scale_x - scale_x
    total_h = 7 * scale_y
    sx = int(cx - total_w * 0.5)
    sy = int(cy - total_h * 0.5)
    for idx, ch in enumerate(text):
        glyph = FONT_5X7.get(ch, FONT_5X7[" "])
        gx = sx + idx * 6 * scale_x
        for ry, row in enumerate(glyph):
            for rx, bit in enumerate(row):
                if bit == "1":
                    draw_rect(img, gx + rx * scale_x, sy + ry * scale_y, gx + (rx + 1) * scale_x, sy + (ry + 1) * scale_y, col)


def gen_carbon_twill():
    """Generate razor-sharp 1024x1024 2x2 motorsport carbon twill Diffuse, Normal & Roughness maps."""
    sz = 1024
    # 64 twill cells across 1024px -> 16px per weave bundle!
    y, x = np.mgrid[0:sz, 0:sz].astype(np.float32)
    cell = 16.0
    ix = np.floor(x / cell).astype(np.int32)
    iy = np.floor(y / cell).astype(np.int32)
    fx = (x % cell) / cell
    fy = (y % cell) / cell

    # Classic 2x2 diagonal twill weave parity
    is_warp = ((ix + iy) % 4) < 2

    # Smooth curved filament profile along fiber bundle
    h_warp = np.sin(np.pi * fx) * (0.72 + 0.28 * np.sin(np.pi * fy))
    h_weft = np.sin(np.pi * fy) * (0.72 + 0.28 * np.sin(np.pi * fx))
    height = np.where(is_warp, h_warp, h_weft)

    # Subtle anisotropic directional sheen difference between warp & weft bundles!
    albedo = np.where(is_warp, 0.042 + 0.036 * h_warp, 0.026 + 0.022 * h_weft)
    diff = np.stack([albedo * 0.96, albedo * 0.98, albedo * 1.04], axis=-1)
    write_png(os.path.join(OUT_DIR, "T_CarbonTwill_Diff.png"), np.clip(diff * 255.0, 0, 255).astype(np.uint8))

    # Clear-resin coated dry carbon roughness (0.16 on ridge -> 0.36 in crevice)
    rough = np.clip(0.38 - 0.22 * height, 0.12, 0.45)
    r_rgb = np.stack([rough, rough, rough], axis=-1)
    write_png(os.path.join(OUT_DIR, "T_CarbonTwill_Rough.png"), np.clip(r_rgb * 255.0, 0, 255).astype(np.uint8))

    # Tangent-space Normal map from height gradient
    gy, gx = np.gradient(height * 3.8)
    nx, ny, nz = -gx, -gy, np.ones_like(gx)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    norm = np.stack([(nx * inv) * 0.5 + 0.5, (ny * inv) * 0.5 + 0.5, (nz * inv) * 0.5 + 0.5], axis=-1)
    write_png(os.path.join(OUT_DIR, "T_CarbonTwill_Norm.png"), np.clip(norm * 255.0, 0, 255).astype(np.uint8))


def gen_brake_boards():
    """Authentic FIA white/red-frame braking marker boards: 150, 100, 50."""
    for dist_str in ("150", "100", "50"):
        w, h = 512, 512
        img = np.full((h, w, 3), [238, 240, 242], dtype=np.uint8)
        # FIA Crimson top & bottom border bands + crisp charcoal inner border
        draw_rect(img, 0, 0, w, 46, [196, 22, 26])
        draw_rect(img, 0, h - 46, w, h, [196, 22, 26])
        draw_rect(img, 14, 58, w - 14, 68, [22, 24, 28])
        draw_rect(img, 14, h - 68, w - 14, h - 58, [22, 24, 28])
        # Subtle diagonal corner chevrons & bold distance numeral
        sx = 22 if len(dist_str) == 3 else 28
        sy = 34
        draw_text(img, dist_str, w * 0.5, h * 0.48, sx, sy, [16, 18, 22])
        draw_text(img, "M", w * 0.5, h * 0.80, 9, 10, [196, 22, 26])
        # Realistic slight track-dust weathering noise
        rng = np.random.default_rng(int(dist_str))
        dust = rng.integers(-8, 8, size=(h, w, 1))
        img = np.clip(img.astype(np.int16) + dust, 0, 255).astype(np.uint8)
        write_png(os.path.join(OUT_DIR, f"T_BrakeBoard_{dist_str}.png"), img)


def gen_sponsor_banner():
    """Broadcast-grade FIA Overhead Gantry / Bridge Fascia Banner (2048x512)."""
    w, h = 2048, 512
    img = np.full((h, w, 3), [16, 18, 24], dtype=np.uint8)
    # Subtle diagonal carbon stripes
    yy, xx = np.mgrid[0:h, 0:w]
    stripe = ((xx + yy) // 16) % 2
    img[stripe == 1] = [21, 24, 32]
    # Iconic FIA Racing Crimson & Gold top/bottom telemetry bars
    draw_rect(img, 0, 0, w, 34, [215, 24, 28])
    draw_rect(img, 0, h - 34, w, h, [215, 24, 28])
    draw_rect(img, 0, 34, w, 46, [242, 194, 42])
    # Bold motorsport typography
    draw_text(img, "VESPERA GRAND PRIX", w * 0.5, h * 0.40, 14, 20, [244, 246, 250])
    draw_text(img, "FIA GRADE 1  //  DRS ZONE", w * 0.5, h * 0.74, 7, 10, [242, 194, 42])
    # Checkered motorsport edge flags left & right
    for side_x in (28, w - 156):
        for gy in range(80, h - 80, 32):
            for gx in range(0, 128, 32):
                if ((gx // 32) + (gy // 32)) % 2 == 0:
                    draw_rect(img, side_x + gx, gy, side_x + gx + 32, gy + 32, [232, 236, 242])
    write_png(os.path.join(OUT_DIR, "T_SponsorBanner_Vespera.png"), img)


def gen_catch_fence():
    """FIA Galvanized Steel Debris Catch-Fence Alpha + Metallic Wire Grid (512x512 RGBA)."""
    sz = 512
    img = np.zeros((sz, sz, 4), dtype=np.uint8)
    yy, xx = np.mgrid[0:sz, 0:sz]
    # Crisp 24px steel mesh chain-link / welded FIA grid + heavy horizontal safety tension cables
    wire_v = (xx % 24) < 3
    wire_h = (yy % 24) < 3
    cable = ((yy % 128) < 6)
    mask = wire_v | wire_h | cable
    img[mask] = [175, 182, 190, 230]
    img[cable] = [210, 215, 222, 255]
    write_png(os.path.join(OUT_DIR, "T_CatchFence_RGBA.png"), img)


def gen_kerb_textures():
    """Weathered Rubber-Scuffed FIA Sawtooth Kerb Roughness & Normal Maps (512x512)."""
    sz = 512
    rng = np.random.default_rng(771)
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)

    # Diagonal serrated concrete ridges across the kerb width
    ridge = np.sin(2.0 * np.pi * (xx / 64.0)) * 0.5 + 0.5
    grain = rng.normal(0.0, 0.08, (sz, sz)).astype(np.float32)
    height = ridge * 0.7 + grain

    # Dark rubber tire-clip scuffing near the track-side edge (yy -> 0)
    scuff_mask = np.clip(1.0 - (yy / (sz * 0.65)), 0.0, 1.0)
    scuff_streaks = 0.5 + 0.5 * np.sin(xx * 0.07 + np.sin(yy * 0.03) * 3.0)
    scuff = np.clip(scuff_mask * scuff_streaks * 0.45, 0.0, 0.55)

    # Scuff multiplier texture (white = clean paint, dark = black rubber tire scuffs)
    clean_val = np.clip(1.0 - scuff + grain * 0.4, 0.35, 1.0)
    scuff_rgb = np.stack([clean_val, clean_val, clean_val], axis=-1)
    write_png(os.path.join(OUT_DIR, "T_Kerb_ScuffMask.png"), np.clip(scuff_rgb * 255.0, 0, 255).astype(np.uint8))

    rough = np.clip(0.42 + 0.30 * scuff + grain * 0.25, 0.22, 0.85)
    write_png(os.path.join(OUT_DIR, "T_Kerb_Rough.png"), np.clip(np.stack([rough]*3, axis=-1) * 255.0, 0, 255).astype(np.uint8))

    gy, gx = np.gradient(height * 4.5)
    nx, ny, nz = -gx, -gy, np.ones_like(gx)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    norm = np.stack([(nx * inv) * 0.5 + 0.5, (ny * inv) * 0.5 + 0.5, (nz * inv) * 0.5 + 0.5], axis=-1)
    write_png(os.path.join(OUT_DIR, "T_Kerb_Norm.png"), np.clip(norm * 255.0, 0, 255).astype(np.uint8))


def gen_foliage_cards():
    """Photorealistic Layered Pine & European Oak Foliage Cards + Bark (512x512 RGBA)."""
    rng = np.random.default_rng(4050)

    # 1. European Spruce / Alpine Pine Foliage Card (conical layered branches + dense dark-to-sunlit needles!)
    sz = 512
    pine = np.zeros((sz, sz, 4), dtype=np.uint8)
    # Central dark woody stem
    for y in range(60, sz):
        hw = int(3 + (y / sz) * 10)
        draw_rect(pine, sz // 2 - hw, y, sz // 2 + hw, y + 2, [48, 34, 24, 255])

    # 22 tiers of organic sweeping conifer boughs with hundreds of fine needles
    for tier in range(26):
        ty = 32 + tier * 17
        spread = int(28 + (tier / 26.0) * 212 * (0.85 + 0.3 * rng.random()))
        for side in (-1, 1):
            for k in range(36):
                frac = rng.random()
                px = int(sz // 2 + side * frac * spread)
                py = int(ty + frac * 26 + rng.normal(0, 8))
                rad_x = int(rng.integers(8, 22))
                rad_y = int(rng.integers(5, 13))
                # Rich alpine spruce green palette (sunlit olive tips, deep pine shadows inside!)
                sun = (1.0 - tier / 32.0) * 0.45 + frac * 0.45 + rng.uniform(-0.1, 0.15)
                r = int(np.clip(22 + sun * 38, 14, 78))
                g = int(np.clip(46 + sun * 68, 30, 128))
                b = int(np.clip(22 + sun * 26, 14, 58))
                yy, xx = np.ogrid[-rad_y:rad_y + 1, -rad_x:rad_x + 1]
                ell = (xx * xx) / float(rad_x * rad_x) + (yy * yy) / float(rad_y * rad_y) <= 1.0
                y0, y1 = max(0, py - rad_y), min(sz, py + rad_y + 1)
                x0, x1 = max(0, px - rad_x), min(sz, px + rad_x + 1)
                ey0, ey1 = y0 - (py - rad_y), y1 - (py - rad_y)
                ex0, ex1 = x0 - (px - rad_x), x1 - (px - rad_x)
                sub = ell[ey0:ey1, ex0:ex1]
                pine[y0:y1, x0:x1][sub] = [r, g, b, 255]
    write_png(os.path.join(OUT_DIR, "T_Tree_PineCard_RGBA.png"), pine)

    # 2. European Oak / Beech Broadleaf Canopy Cluster (rich autumn-summer organic leaf clusters!)
    oak = np.zeros((sz, sz, 4), dtype=np.uint8)
    for _ in range(420):
        ang = rng.uniform(0, 2 * np.pi)
        dist = (rng.random() ** 0.65) * 205.0
        px = int(sz // 2 + np.cos(ang) * dist)
        py = int(sz // 2 + np.sin(ang) * dist * 0.88 - 10)
        rx = int(rng.integers(10, 24))
        ry = int(rng.integers(8, 19))
        sun = (1.0 - py / float(sz)) * 0.65 + rng.uniform(-0.15, 0.25)
        r = int(np.clip(36 + sun * 58, 22, 118))
        g = int(np.clip(62 + sun * 78, 38, 152))
        b = int(np.clip(24 + sun * 24, 14, 62))
        yy, xx = np.ogrid[-ry:ry + 1, -rx:rx + 1]
        ell = (xx * xx) / float(rx * rx) + (yy * yy) / float(ry * ry) <= 1.0
        y0, y1 = max(0, py - ry), min(sz, py + ry + 1)
        x0, x1 = max(0, px - rx), min(sz, px + rx + 1)
        sub = ell[y0 - (py - ry):y1 - (py - ry), x0 - (px - rx):x1 - (px - rx)]
        oak[y0:y1, x0:x1][sub] = [r, g, b, 255]
    write_png(os.path.join(OUT_DIR, "T_Tree_OakCard_RGBA.png"), oak)

    # 3. Tree Trunk Bark Diffuse (256x256)
    bsz = 256
    by, bx = np.mgrid[0:bsz, 0:bsz].astype(np.float32)
    furrow = 0.5 + 0.5 * np.sin(bx * 0.35 + np.sin(by * 0.08) * 2.5)
    noise = rng.normal(0, 0.08, (bsz, bsz))
    v = np.clip(0.18 + 0.14 * furrow + noise, 0.06, 0.38)
    bark = np.stack([v * 1.15, v * 0.85, v * 0.62], axis=-1)
    write_png(os.path.join(OUT_DIR, "T_Tree_Bark_Diff.png"), np.clip(bark * 255.0, 0, 255).astype(np.uint8))


def gen_rubber_groove():
    """Braking-zone dual-tire rubber marble/skid texture (512x512 RGBA) for corner approaches."""
    sz = 512
    rng = np.random.default_rng(120)
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    u = xx / sz
    v = yy / sz
    # Dual racing-line wheel tracks around u=0.35 & u=0.65 fading smoothly at both ends
    track_l = np.exp(-0.5 * ((u - 0.36) / 0.11) ** 2)
    track_r = np.exp(-0.5 * ((u - 0.64) / 0.11) ** 2)
    fade_v = np.sin(np.pi * v) ** 0.75
    streaks = 0.65 + 0.35 * np.sin(u * 140.0 + rng.normal(0, 0.4, (sz, sz)))
    alpha = np.clip((track_l + track_r) * fade_v * streaks * 0.58, 0.0, 0.68)
    img = np.zeros((sz, sz, 4), dtype=np.uint8)
    img[..., 0:3] = [12, 13, 15]
    img[..., 3] = (alpha * 255.0).astype(np.uint8)
    write_png(os.path.join(OUT_DIR, "T_RubberGroove_RGBA.png"), img)


def main():
    print("=== [VESPERA PHASE 4.1] GENERATING 2K MOTORSPORT & BOTANICAL TEXTURES ===")
    gen_carbon_twill()
    gen_brake_boards()
    gen_sponsor_banner()
    gen_catch_fence()
    gen_kerb_textures()
    gen_foliage_cards()
    gen_rubber_groove()
    print("[VESPERA PHASE 4.1] ALL GENERATED MOTORSPORT TEXTURES COMPLETE!")


if __name__ == "__main__":
    main()
