"""Starlane — original instrumental music for the TeleOS Game Gallery.

Render from the repository root with FFmpeg (including libmp3lame) and
    uv run --no-project --python 3.12 --with numpy==2.5.5 tools/score.py
All voices, percussion, and room reflections are synthesized here.
"""

from pathlib import Path
from subprocess import run

import numpy as np

RATE = 44_100
BEAT = 60 / 90
TAU = 2 * np.pi

# Bass and four independently voiced piano notes in MIDI pitch numbers.
VOICES = {
    "Fmaj9": (41, 52, 57, 60, 67),
    "C/E": (40, 48, 55, 62, 67),
    "Dm9": (38, 53, 57, 60, 64),
    "G69": (43, 50, 57, 59, 64),
    "Bbmaj9": (34, 53, 57, 60, 62),
    "Am7": (33, 52, 55, 60, 64),
    "Gm9": (31, 53, 58, 62, 69),
    "C13sus": (36, 50, 53, 58, 69),
    "F69": (41, 50, 57, 60, 67),
    "Am/E": (40, 52, 57, 60, 67),
    "G/B": (35, 50, 55, 62, 69),
    "C69": (36, 52, 57, 62, 67),
    "D7sus": (38, 50, 55, 60, 69),
    "D7": (38, 50, 54, 60, 69),
    "F/A": (33, 53, 60, 64, 67),
    "A7sus": (33, 52, 55, 62, 69),
    "Am/C": (36, 52, 55, 60, 69),
    "Cmaj9": (36, 52, 55, 59, 62),
    "C13": (36, 52, 58, 62, 69),
}

# A bar contains sixteen ticks. Each chime is (onset, pitch, hold).
# The A–D leap, step down to C and lift to E return under different harmonies.
HOOK = [(2, 69, 2), (5, 74, 2), (7, 72, 2), (10, 76, 5)]
SCORE = [
    # Opening phrase
    ("Fmaj9", HOOK),
    ("C/E", [(0, 74, 3), (6, 67, 5), (14, 72, 2)]),
    ("Dm9", [(2, 69, 2), (5, 76, 2), (7, 77, 2), (10, 74, 5)]),
    ("G69", [(1, 71, 2), (4, 69, 2), (6, 67, 5)]),
    ("Bbmaj9", [(3, 65, 2), (6, 69, 3), (10, 74, 4), (14, 72, 2)]),
    ("Am7", [(5, 76, 2), (7, 72, 2), (10, 69, 4)]),
    ("Gm9", [(2, 67, 2), (5, 70, 2), (8, 77, 3), (12, 74, 3)]),
    ("C13sus", [(1, 72, 5), (10, 67, 4)]),
    # Brighter voicings and a higher answer
    ("F69", HOOK),
    ("Am/E", [(0, 79, 4), (6, 76, 2), (9, 72, 5)]),
    ("Dm9", [(0, 69, 2), (3, 72, 2), (6, 74, 6), (14, 76, 2)]),
    ("G/B", [(3, 74, 2), (6, 71, 4), (11, 69, 3)]),
    ("Bbmaj9", [(0, 65, 3), (5, 69, 2), (7, 70, 2), (10, 74, 5)]),
    ("C69", [(2, 79, 3), (6, 76, 3), (12, 72, 3)]),
    ("D7sus", [(1, 67, 2), (4, 69, 3), (10, 72, 6)]),
    ("D7", [(6, 69, 5), (13, 66, 2)]),
    # Four bars of suspended time
    ("Gm9", [(0, 67, 8)]),
    ("C13sus", [(6, 62, 3), (10, 65, 5)]),
    ("F/A", [(1, 64, 3), (6, 60, 6)]),
    ("A7sus", [(10, 64, 2), (12, 67, 2), (14, 69, 2)]),
    # The lower answer
    ("Dm9", [(0, 65, 4), (6, 69, 2), (9, 72, 3), (12, 74, 4)]),
    ("Am/C", [(3, 76, 2), (6, 72, 4)]),
    ("Bbmaj9", [(2, 65, 2), (5, 70, 2), (7, 69, 2), (10, 72, 4)]),
    ("G/B", [(0, 71, 5), (9, 67, 3), (14, 69, 2)]),
    ("Cmaj9", [(2, 67, 3), (7, 71, 2), (10, 74, 5)]),
    ("Am7", [(0, 76, 3), (6, 72, 2), (10, 69, 6)]),
    ("Gm9", [(4, 70, 3), (8, 74, 3), (13, 77, 2)]),
    ("C13", [(0, 76, 2), (3, 74, 3), (7, 72, 4), (14, 67, 2)]),
    # Return with a descending response. Leave room for the opening pickup.
    ("Fmaj9", HOOK),
    ("C/E", [(1, 74, 3), (6, 72, 3), (11, 67, 4)]),
    ("Dm9", [(2, 69, 2), (5, 76, 2), (7, 77, 2), (10, 74, 5)]),
    ("G69", [(0, 79, 3), (6, 76, 2), (10, 71, 4)]),
    ("Bbmaj9", [(2, 70, 2), (5, 74, 2), (7, 72, 2), (10, 69, 4)]),
    ("Am7", [(0, 67, 4), (6, 64, 3), (12, 60, 3)]),
    ("Gm9", [(2, 62, 3), (7, 65, 2), (10, 69, 5)]),
    ("C13sus", [(1, 67, 6), (10, 62, 3)]),
]


def clock(seconds):
    return np.arange(round(RATE * seconds)) / RATE


def attack(t, seconds):
    return np.sin(np.minimum(t / seconds, 1) * np.pi / 2) ** 2


def tone(note, t):
    return TAU * 440 * 2 ** ((note - 69) / 12) * t


def place(bus, wave, when, pan):
    """Route note tails across bar 36 into bar 1 at full sample precision."""
    start = round(when * RATE) % len(bus)
    span = min(len(bus) - start, len(wave))
    pair = wave[:, None] * np.sqrt([(1 - pan) * 0.5, (1 + pan) * 0.5])
    bus[start:start + span] += pair[:span]
    if span < len(wave):
        bus[:len(wave) - span] += pair[span:]


def tine(note, length, solo=False):
    """Electric piano pickup with a short inharmonic strike and a soft damper."""
    t = clock(length + (1.15 if solo else 0.53))
    p = tone(note, t)
    p += 0.024 * np.sin(TAU * 4.4 * t) * attack(t, 0.38)
    bell = (0.26 if solo else 0.15) * np.exp(-7.4 * t)
    body = np.sin(p + bell * np.sin(2.006 * p))
    body += 0.18 * np.sin(2.003 * p + 0.32) * np.exp(-4.6 * t)
    body += 0.055 * np.sin(4.09 * p) * np.exp(-10 * t)
    if solo:
        body += 0.29 * np.sin(p * 0.5) + 0.16 * np.sin(p * 1.0025)
        body += 0.053 * np.sin(5.2 * p) * np.exp(-17 * t)
    envelope = attack(t, 0.010 if solo else 0.019) * np.exp(-t * (1.38 if solo else 0.93))
    return body * envelope * attack(t[::-1], t[-1] - length)


def bass(note, length):
    t = clock(length + 0.24)
    p = tone(note, t) + 0.19 * (1 - np.exp(-35 * t))
    body = np.sin(p) + 0.21 * np.sin(2 * p) + 0.09 * np.sin(3 * p + 0.3)
    return body * attack(t, 0.035) * np.exp(-0.72 * t) * attack(t[::-1], 0.24)


def brush(rng, long):
    t = clock(0.32 if long else 0.115)
    grain = rng.normal(size=len(t))
    # A wide, quiet swish with both the hiss and low rumble rolled off.
    rise, fall = (24, 75) if long else (10, 23)

    def smooth(width):
        window = np.hanning(width)
        return np.convolve(grain, window / window.sum(), "same")

    return (smooth(rise) - smooth(fall)) * attack(t, 0.024) * attack(t[::-1], 0.06) * np.exp(-3.9 * t / t[-1])


def light_percussion(mix):
    """A felted wooden tap behind the brushes, with occasional shaker pickups."""
    # Keep this timing independent of the keys, bass, brushes and room.
    rng = np.random.default_rng(9216)
    t = clock(0.14)
    touch = attack(t, 0.0025) * attack(t[::-1], 0.036)
    for bar, (_, phrase) in enumerate(SCORE):
        if 16 <= bar < 20:
            continue
        start = bar * 4 * BEAT
        lift = 8 <= bar < 16 or 24 <= bar < 32
        for tick in (4, 12):
            if bar == 35 and tick == 12:
                continue
            # Short inharmonic resonances vary slightly with each strike.
            phase = TAU * t * rng.uniform(0.96, 1.04)
            tap = np.sin(475 * phase) * np.exp(-52 * t)
            tap += 0.83 * np.sin(1020 * phase) * np.exp(-78 * t)
            tap += 0.75 * np.sin(1580 * phase) * np.exp(-110 * t)
            tap += 0.48 * np.sin(2425 * phase) * np.exp(-148 * t)
            level = (0.029 if tick == 12 else 0.023) * rng.uniform(0.9, 1.05)
            stamp = start + BEAT * tick / 4 + rng.uniform(0.009, 0.019)
            place(mix, tap * touch * level * (1.1 if lift else 1), stamp, -0.23)

        # Leave phrase endings and the space around each chime clear.
        if bar % 4 == 3:
            continue
        for tick in ((3, 15) if lift else (15,)):
            if any(abs(tick - onset) <= 1 for onset, _, _ in phrase):
                continue
            stamp = start + BEAT * (tick / 4 + 0.019) + rng.uniform(-0.006, 0.006)
            place(mix, brush(rng, False) * rng.uniform(0.051, 0.068), stamp, 0.32)


def room(bus, rng):
    # Circular stereo convolution joins the tail of the room to its own opening.
    t = clock(2.8)
    for channel in range(2):
        ir = rng.normal(size=len(t)) * np.exp(-2.48 * t) * attack(t, 0.056)
        ir[:850] = 0
        ir /= np.linalg.norm(ir)
        spectrum = np.fft.rfft(ir, len(bus))
        hz = np.fft.rfftfreq(len(bus), 1 / RATE)
        spectrum *= (1 - np.exp(-(hz / 195) ** 2)) / (1 + (hz / 4300) ** 4)
        spectrum *= np.fft.rfft(bus[:, channel])
        bus[:, channel] = np.fft.irfft(spectrum, len(bus))


# Shared notes float above the harmony, moving more slowly than the keys.
# The shorter notes in the middle answer the main tune while the brushes rest.
HALO = [
    (0.8, 72, 4.3), (3.3, 76, 2.7), (5.7, 72, 3.5),
    (9, 79, 4.8), (10.9, 76, 3.1), (12.5, 74, 4.2), (14.6, 69, 3.0),
    (15.9, 74, 4.9), (16.5, 81, 2.3), (17.1, 79, 2.8),
    (17.74, 77, 2.2), (18.21, 76, 4.5), (19.2, 74, 2.2),
    (21, 72, 3.7), (23.15, 74, 5.0), (25.3, 69, 3.5),
    (27, 74, 3.8), (29.4, 76, 4.5), (31, 79, 3.6), (33.9, 69, 4.5),
    (35.7, 74, 3.1),
]


def halo(mix, send):
    for i, (bar, note, duration) in enumerate(HALO):
        t = clock(duration)
        wave = np.sin(np.pi * t / duration) ** 2
        p = tone(note, t)
        level = 0.033 if 16 <= bar < 20 else 0.022
        drift = 0.12 * np.sin(TAU * 0.48 * t)
        for side in (-1, 1):
            phase = p * (1 + side * 0.0014) + side * drift
            voice = level * wave * (np.sin(phase) + 0.13 * np.sin(2.003 * phase))
            pan = side * 0.68 + 0.18 * np.cos(i)
            at = 4 * BEAT * bar - 0.5 * duration
            place(mix, voice, at, pan)
            place(send, voice, at, -pan)


def compose():
    rng = np.random.default_rng(324155)
    mix = np.zeros((round(RATE * len(SCORE) * BEAT * 4), 2), dtype=np.float32)
    send = np.zeros_like(mix)
    pulse = clock(0.38)
    kick = np.sin(TAU * (56 * pulse + 1.82 * (1 - np.exp(-26 * pulse))))
    kick *= attack(pulse, 0.012) * np.exp(-12 * pulse) * attack(pulse[::-1], 0.085)

    # The arpeggio alternates between the two sides, leaving gaps under the lead.
    patterns = [
        [(0, 0), (4, 1), (6, 3), (12, 2)],
        [(2, 0), (5, 2), (8, 1), (11, 3), (14, 2)],
        [(0, 1), (3, 2), (8, 3), (12, 1)],
        [(0, 0), (6, 2), (9, 1), (12, 3), (14, 2)],
    ]
    steps = {1: 43, 5: 40, 7: 40, 9: 36, 11: 38, 13: 40, 20: 41, 25: 40, 29: 43, 31: 33, 33: 40}
    for bar, (name, phrase) in enumerate(SCORE):
        root, *chord = VOICES[name]
        start = bar * 4 * BEAT
        quiet = 16 <= bar < 20
        lift = 8 <= bar < 16 or 24 <= bar < 32

        def at(tick):
            swing = (0, 0.019, 0.038, 0.019)[tick % 4]
            return start + BEAT * (tick / 4 + swing) + rng.uniform(-0.009, 0.009)

        # Slow, slightly detuned sustained notes in the wings.
        t = clock(BEAT * 5.45)
        air = attack(t, 0.72) * attack(t[::-1], 0.98)
        for i, note in enumerate(chord[:3]):
            phase = tone(note, t) + rng.uniform(0, TAU)
            drift = 0.15 * np.sin(TAU * 0.35 * t + i)
            level = (0.058 if quiet else 0.049) * air
            pan = (-0.54, 0.72, -0.77)[i]
            place(mix, np.sin(phase + drift) * level, start - 0.46, pan)
            place(mix, np.sin(1.0023 * phase - drift) * level * 0.66, start - 0.4, -pan)

        for i, note in enumerate(chord):
            voice = tine(note, BEAT * (2.8 if quiet else 1.36)) * (0.097 - 0.008 * i)
            stamp = start + 0.014 * i
            place(mix, voice, stamp, (i - 1.5) * 0.32)
            place(send, voice, stamp, (1.5 - i) * 0.24)
            if not quiet and bar % 4 in (0, 2) and i in (1, 2, 3):
                place(mix, voice * 0.53, at(10) + i * 0.011, -0.23)
        for tick, note, held in phrase:
            voice = tine(note, BEAT * held / 4, True)
            accent = 0.83 if held < 3 else 1.0
            voice *= 0.19 * accent * rng.uniform(0.92, 1) * 2 ** ((69 - note) / 36)
            stamp = at(tick)
            pan = 0.15 * np.sin((bar * 16 + tick) * 0.074)
            place(mix, voice, stamp, pan)
            place(send, voice, stamp, -pan)
            place(mix, voice * 0.22, stamp + BEAT * 0.75, -0.63)
            place(mix, voice * 0.105, stamp + BEAT * 1.5, 0.67)

        for tick, index in patterns[bar % 4]:
            if (quiet and tick < 8) or (bar == 35 and tick > 9):
                continue
            t = clock(0.88)
            p = tone(chord[index] + 12, t)
            pluck = (np.sin(p) + 0.19 * np.sin(2.94 * p) * np.exp(-20 * t)) * attack(t, 0.009)
            pluck *= np.exp(-7.7 * t) * attack(t[::-1], 0.18) * (0.083 if lift else 0.063)
            stamp = at(tick)
            pan = 0.67 * np.cos(bar + tick * 0.51)
            place(mix, pluck, stamp, pan)
            place(send, pluck, stamp, -pan)

        low = bass(root, BEAT * (2.9 if quiet else 1.87))
        place(mix, low * (0.26 if quiet else 0.321), start + 0.016, 0)
        if quiet:
            continue
        if bar not in (3, 15, 23, 35):
            note = steps.get(bar, root + 12 if bar % 4 == 2 else root)
            place(mix, bass(note, BEAT * 0.85) * 0.174, at(9 if bar % 2 else 10), 0)
        place(mix, kick * 0.121, start, 0)
        if lift or bar % 2:
            place(mix, kick * 0.074, at(8 if bar % 2 else 10), 0)
        for tick in (4, 12):
            if bar == 35 and tick == 12:
                continue
            level = 0.148 if lift else (0.104 if tick == 4 else 0.126)
            place(mix, brush(rng, True) * level, at(tick) + 0.012, -0.17)
        for tick in ([2, 6, 10, 13, 14] if lift else [2, 6, 10]):
            place(mix, brush(rng, False) * rng.uniform(0.048, 0.071), at(tick), 0.39)

    halo(mix, send)
    room(send, rng)
    mix += 0.32 * send + 0.087 * np.roll(send, RATE // 2, axis=0)
    # Shape the phrases over several bars, including a breath at the bridge.
    bars = [0, 3, 6, 8, 10, 13, 15, 17, 19, 20, 23, 26, 28, 31, 33, 35, 36]
    dynamics = [0, -0.8, 0.4, 0.9, 1.3, 0.6, 0, -2.3, -1.6, -0.4, 0, 0.7, 1.2, 0.5, -0.3, -0.6, 0]
    gain = np.interp(np.arange(len(mix)) / (4 * BEAT * RATE), bars, dynamics)
    mix *= 10 ** (gain[:, None] / 20)
    mix -= mix.mean(axis=0, dtype=np.float64)
    mix = 0.704 * np.tanh(0.1535 * mix / np.sqrt(np.mean(mix ** 2)))
    # Add these quiet, dry strokes after leveling to preserve the piano mix.
    light_percussion(mix)
    # Start just before the downbeat where both channels are close to zero.
    before = mix[-8000:-2000]
    power = np.mean(before ** 2, axis=1)
    cut = np.argmin(power + np.convolve(power, np.ones(45) / 135, "same"))
    return np.roll(mix, 8000 - cut, axis=0)


def encode(mix, target):
    # The Xing header records encoder delay and padding for gapless decoding.
    run([
        "ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(RATE), "-ac", "2",
        "-i", "pipe:0", "-map_metadata", "-1", "-c:a", "libmp3lame", "-b:a", "160k",
        "-id3v2_version", "0", "-write_id3v1", "0", "-write_xing", "1", "-fflags", "+bitexact",
        str(target),
    ], input=mix.astype("<f4", copy=False).tobytes(), check=True)


if __name__ == "__main__":
    encode(compose(), Path(__file__).resolve().parents[1] / "assets" / "starlane.mp3")
