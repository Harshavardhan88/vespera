"""
Project Vespera — Physical Motorsport Foley & Engine Character Layer Generator (Zero Pure Sine-Wave Synth).
Generates 8 realistic motorsport audio assets into V:/VesperaStudio/FMODProjects/VesperaAudio/Assets/Foley/:
  1. foley_wind_rush.wav      — Aerodynamic chassis/A-pillar wind rush (filtered pink/brown turbulence, seamless 3.0s)
  2. foley_kerb_rumble.wav    — FIA sawtooth kerb tire-carcass impact thumps (45-180 Hz damped pulses, seamless 1.5s)
  3. foley_wet_spray.wav      — Wet-track water displacement & wheel-well rooster-tail spray (seamless 2.5s)
  4. foley_exhaust_pop.wav    — Sequential ignition-cut / downshift overrun crackle convolved with EngineSim exhaust IR (0.24s)
  5. foley_gearbox_whine.wav  — Straight-cut spur-gear tooth-mesh harmonic transmission whine + bearing grit (seamless 2.0s)
  6. foley_gravel_rattle.wav  — Stochastic gravel-trap pebbles slamming into carbon floor & wheel arches (seamless 2.0s)
  7. layer_f1_turbine.wav     — 2026 F1 100k+ RPM MGU-H/turbo compressor jet whistle + high-RPM exhaust air (seamless 2.0s)
  8. layer_porsche_itb.wav    — Porsche 911 GT3 RS 4.0L 6-ITB metallic airbox induction howl (seamless 2.0s)
"""
import os
import wave
import numpy as np

SR = 48000
IR_PATH = r"V:\VesperaStudio\EngineSim\engine-sim-v0.1.14a\assets\sound-library\archive\engine_01.wav"
OUT_DIR = r"V:\VesperaStudio\FMODProjects\VesperaAudio\Assets\Foley"
os.makedirs(OUT_DIR, exist_ok=True)


def save_wav_16bit(path, samples, peak_level=0.84):
    s = samples - np.mean(samples)
    peak = np.max(np.abs(s)) + 1e-12
    s = (s / peak) * peak_level
    pcm = np.clip(s * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def load_ir(path):
    if not os.path.exists(path):
        return np.array([1.0], dtype=np.float64)
    with wave.open(path, "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    if sw == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    else:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float64) / 2147483648.0
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    return data / max(np.sqrt(np.mean(data * data)), 1e-6)


def make_wind_rush():
    n = SR * 3
    rng = np.random.default_rng(2026)
    white = rng.normal(0.0, 1.0, n)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    pink = 1.0 / np.maximum(freqs, 28.0) ** 0.65
    hp = 1.0 / np.sqrt(1.0 + (75.0 / np.maximum(freqs, 1.0)) ** 4)
    lp = 1.0 / np.sqrt(1.0 + (freqs / 1650.0) ** 3)
    shaping = pink * hp * lp
    shaping[0] = 0.0
    out = np.fft.irfft(spec * shaping, n=n)
    t = np.arange(n, dtype=np.float64) / SR
    mod = 1.0 + 0.09 * np.sin(2.0 * np.pi * (2.0 / 3.0) * t) + 0.05 * np.sin(2.0 * np.pi * (5.0 / 3.0) * t + 1.1)
    return out * mod


def make_kerb_rumble():
    n = int(SR * 1.5)
    rng = np.random.default_rng(505)
    hits = 27
    period = n / float(hits)
    sig = np.zeros(n, dtype=np.float64)
    for k in range(hits):
        c = int(round(k * period + rng.uniform(-12.0, 12.0))) % n
        win = int(0.055 * SR)
        dt = np.arange(win, dtype=np.float64) / SR
        thump = (
            np.exp(-dt / 0.014) * np.sin(2.0 * np.pi * 78.0 * dt) * 1.0
            + np.exp(-dt / 0.009) * np.sin(2.0 * np.pi * 152.0 * dt + 0.5) * 0.48
            + np.exp(-dt / 0.004) * rng.normal(0.0, 0.35, win)
        ) * rng.uniform(0.88, 1.12)
        idxs = (np.arange(win) + c) % n
        sig[idxs] += thump
    spec = np.fft.rfft(sig)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    lp = 1.0 / np.sqrt(1.0 + (freqs / 420.0) ** 4)
    out = np.fft.irfft(spec * lp, n=n)
    return np.tanh((out / (np.std(out) + 1e-9)) * 1.15)


def make_wet_spray():
    n = int(SR * 2.5)
    rng = np.random.default_rng(777)
    white = rng.normal(0.0, 1.0, n)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    spray_curve = (
        0.95 * np.exp(-0.5 * ((freqs - 2800.0) / 1800.0) ** 2)
        + 0.45 * np.exp(-0.5 * ((freqs - 6200.0) / 2400.0) ** 2)
        + 0.25 * np.exp(-0.5 * ((freqs - 420.0) / 240.0) ** 2)
    )
    spray_curve[0] = 0.0
    return np.fft.irfft(spec * spray_curve, n=n)


def make_exhaust_pop():
    n = int(SR * 0.24)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(991)
    burst1 = rng.normal(0.0, 1.0, n) * np.exp(-t / 0.016) * (1.0 - np.exp(-t / 0.0012))
    t2 = np.maximum(0.0, t - 0.058)
    burst2 = np.where(t >= 0.058, rng.normal(0.0, 0.52, n) * np.exp(-t2 / 0.018), 0.0)
    raw = burst1 + burst2
    ir = load_ir(IR_PATH)
    ir_len = min(len(ir), int(SR * 0.08))
    conv = np.convolve(raw, ir[:ir_len], mode="full")[:n]
    spec = np.fft.rfft(conv)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    hp = 1.0 / np.sqrt(1.0 + (55.0 / np.maximum(freqs, 1.0)) ** 4)
    lp = 1.0 / np.sqrt(1.0 + (freqs / 3400.0) ** 3)
    out = np.fft.irfft(spec * hp * lp, n=n)
    fade_out = np.clip((0.24 - t) / 0.045, 0.0, 1.0)
    return np.tanh((out / (np.std(out) + 1e-9)) * 1.35) * fade_out


def make_gearbox_whine():
    """Physical GT3/F1 straight-cut spur-gear tooth mesh resonance (narrow-Q filtered noise + gearbox housing resonance)."""
    n = SR * 2
    rng = np.random.default_rng(3141)
    white = rng.normal(0.0, 1.0, n)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)

    # Spur-gear meshing harmonics centered at ~1180 Hz (base @ ~140 km/h) + sideband shaft modulation + 2nd/3rd mesh harmonic
    reson = (
        1.00 * np.exp(-0.5 * ((freqs - 1180.0) / 36.0) ** 2)
        + 0.35 * np.exp(-0.5 * ((freqs - 1120.0) / 22.0) ** 2)
        + 0.35 * np.exp(-0.5 * ((freqs - 1240.0) / 22.0) ** 2)
        + 0.58 * np.exp(-0.5 * ((freqs - 2360.0) / 72.0) ** 2)
        + 0.25 * np.exp(-0.5 * ((freqs - 3540.0) / 110.0) ** 2)
        + 0.16 * np.exp(-0.5 * ((freqs - 680.0) / 140.0) ** 2)  # aluminum transaxle casing rumble
    )
    reson[0] = 0.0
    out = np.fft.irfft(spec * reson, n=n)
    # Subtle mechanical shaft rotation AM (exact integer cycles -> seamless loop)
    t = np.arange(n, dtype=np.float64) / SR
    shaft_mod = 1.0 + 0.07 * np.sin(2.0 * np.pi * 16.0 * t)
    return np.tanh((out / (np.std(out) + 1e-9)) * 0.95) * shaft_mod


def make_gravel_rattle():
    """Stochastic physical FIA gravel-trap pebbles clattering inside carbon wheel wells & diffuser (seamless 2.0s)."""
    n = SR * 2
    rng = np.random.default_rng(8842)
    sig = np.zeros(n, dtype=np.float64)

    # Continuous rolling crunch bed (coarse stone displacement under 300mm slicks)
    bed = rng.normal(0.0, 1.0, n)
    bspec = np.fft.rfft(bed)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    bed_shape = (
        0.55 * np.exp(-0.5 * ((freqs - 320.0) / 220.0) ** 2)
        + 0.45 * np.exp(-0.5 * ((freqs - 1800.0) / 1200.0) ** 2)
    )
    bed_shape[0] = 0.0
    sig += np.fft.irfft(bspec * bed_shape, n=n) * 0.42

    # 340 randomized individual pebble-on-carbon impacts (2-14 ms damped transient pings!)
    for _ in range(340):
        pos = int(rng.integers(0, n))
        win = int(rng.uniform(0.004, 0.015) * SR)
        dt = np.arange(win, dtype=np.float64) / SR
        f_pebble = rng.uniform(900.0, 5400.0)
        tau = rng.uniform(0.0012, 0.0042)
        amp = rng.uniform(0.35, 1.35)
        ping = (
            np.exp(-dt / tau)
            * (np.sin(2.0 * np.pi * f_pebble * dt) * 0.65 + rng.normal(0.0, 0.55, win))
            * amp
        )
        idxs = (np.arange(win) + pos) % n
        sig[idxs] += ping

    return np.tanh((sig / (np.std(sig) + 1e-9)) * 1.15)


def make_f1_turbine_layer():
    """2026 Formula 1 110,000 RPM MGU-H / Turbo compressor whistle + razor-sharp exhaust air harmonics (seamless 2.0s)."""
    n = SR * 2
    rng = np.random.default_rng(20261)
    white = rng.normal(0.0, 1.0, n)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)

    # Compressor blade-pass whistle (~3.1 kHz & 6.2 kHz) + high-velocity turbo intake rush (1.4..4.5 kHz)
    shape = (
        1.00 * np.exp(-0.5 * ((freqs - 3150.0) / 85.0) ** 2)
        + 0.55 * np.exp(-0.5 * ((freqs - 6300.0) / 170.0) ** 2)
        + 0.30 * np.exp(-0.5 * ((freqs - 1850.0) / 520.0) ** 2)
        + 0.22 * np.exp(-0.5 * ((freqs - 4400.0) / 900.0) ** 2)
    )
    shape[0] = 0.0
    out = np.fft.irfft(spec * shape, n=n)
    return out


def make_porsche_itb_layer():
    """Porsche 911 GT3 RS 4.0L Naturally Aspirated 6-ITB metallic intake airbox resonance (seamless 2.0s)."""
    n = SR * 2
    rng = np.random.default_rng(9923)
    white = rng.normal(0.0, 1.0, n)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)

    # Metallic titanium/carbon plenum intake bark (3rd/6th firing-order resonances at 480, 960, 1440, 2400 Hz!)
    shape = (
        0.95 * np.exp(-0.5 * ((freqs - 480.0) / 65.0) ** 2)
        + 0.85 * np.exp(-0.5 * ((freqs - 960.0) / 95.0) ** 2)
        + 0.65 * np.exp(-0.5 * ((freqs - 1440.0) / 140.0) ** 2)
        + 0.45 * np.exp(-0.5 * ((freqs - 2450.0) / 280.0) ** 2)
    )
    shape[0] = 0.0
    out = np.fft.irfft(spec * shape, n=n)
    ir = load_ir(IR_PATH)
    ir_len = min(len(ir), int(SR * 0.025))
    conv = np.convolve(np.concatenate([out[-ir_len:], out]), ir[:ir_len], mode="valid")[:n]
    return np.tanh((conv / (np.std(conv) + 1e-9)) * 1.05)


def main():
    assets = [
        ("foley_wind_rush.wav", make_wind_rush, 0.80),
        ("foley_kerb_rumble.wav", make_kerb_rumble, 0.85),
        ("foley_wet_spray.wav", make_wet_spray, 0.78),
        ("foley_exhaust_pop.wav", make_exhaust_pop, 0.88),
        ("foley_gearbox_whine.wav", make_gearbox_whine, 0.76),
        ("foley_gravel_rattle.wav", make_gravel_rattle, 0.86),
        ("layer_f1_turbine.wav", make_f1_turbine_layer, 0.76),
        ("layer_porsche_itb.wav", make_porsche_itb_layer, 0.80),
    ]
    for fname, fn, pk in assets:
        p = os.path.join(OUT_DIR, fname)
        data = fn()
        save_wav_16bit(p, data, pk)
        print(f"  [OK] {fname} ({len(data)/SR:.2f}s) -> {p}")
    print("[VESPERA FOLEY] All 8 physical motorsport foley & engine-character WAV assets built cleanly!")


if __name__ == "__main__":
    main()
