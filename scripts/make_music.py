"""Writes a soft, original background music loop (docs/video/music.wav).
Gentle piano-like chords, C - G - Am - F at 72 bpm, made from sine waves, so
there is no licence to worry about. Usage: python3 scripts/make_music.py [seconds] [output.wav]"""
import sys, wave
from pathlib import Path
import numpy as np

SR = 44100
secs = float(sys.argv[1]) if len(sys.argv) > 1 else 180
bar = 4 * 60 / 72  # one chord per bar
chords = [[261.63, 329.63, 392.00], [196.00, 246.94, 392.00],
          [220.00, 261.63, 329.63], [174.61, 220.00, 349.23]]
n = int(SR * secs)
out = np.zeros(n)
t_bar = np.arange(int(SR * bar)) / SR

def note(f, t, decay):
    env = np.exp(-t / decay) * (1 - np.exp(-t * 40))
    return env * (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t) + 0.1 * np.sin(6 * np.pi * f * t))

i = 0
while i * len(t_bar) < n:
    ch = chords[i % 4]
    seg = sum(note(f, t_bar, 2.2) for f in ch) / 3
    seg += 0.6 * note(ch[0] / 2, t_bar, 3.0)  # soft bass
    # a light arpeggio on beats 2-4
    beat = len(t_bar) // 4
    for b, f in zip(range(1, 4), [ch[1] * 2, ch[2] * 2, ch[0] * 2]):
        tb = t_bar[: len(t_bar) - b * beat]
        seg[b * beat:] += 0.25 * note(f, tb, 0.8)
    s, e = i * len(t_bar), min(n, (i + 1) * len(t_bar))
    out[s:e] += seg[: e - s]
    i += 1
fade = int(SR * 3)
out[-fade:] *= np.linspace(1, 0, fade)
out[:SR] *= np.linspace(0, 1, SR)
out = out / np.max(np.abs(out)) * 0.8
dst = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent / "docs" / "video" / "music.wav"
with wave.open(str(dst), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((out * 32767).astype(np.int16).tobytes())
print("Wrote", dst)
