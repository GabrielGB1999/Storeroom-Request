"""Soundtrack for the brag video: 120 BPM, A minor, 22 s. Every event sits on the 16th-note grid from t=0."""
import wave
import numpy as np

SR, DUR, BPM = 44100, 22.0, 120
BEAT = 60 / BPM            # 0.5 s
S16 = BEAT / 4             # 0.125 s
N = int(SR * DUR)
rng = np.random.default_rng(7)

def hz(midi): return 440.0 * 2 ** ((midi - 69) / 12)
def env(n, a=0.005, d=0.2):
    t = np.arange(n) / SR
    return np.minimum(t / a, 1.0) * np.exp(-t / d)
def lp(x, a):  # one-pole low-pass, a in (0,1): smaller = darker
    y = np.empty_like(x); acc = 0.0
    for i, v in enumerate(x): acc += a * (v - acc); y[i] = acc
    return y
def hp(x, a): return x - lp(x, a)

bus = {k: np.zeros(N) for k in ('drums', 'bass', 'pad', 'lead', 'sfx')}
def add(name, t, sig, gain=1.0):
    i = int(round(t * SR)); j = min(N, i + len(sig))
    if i < N: bus[name][i:j] += gain * sig[: j - i]

# --- instruments ---
def kick():
    n = int(0.35 * SR); t = np.arange(n) / SR
    f = 45 + 90 * np.exp(-t / 0.03)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 0.12)
def clap():
    n = int(0.2 * SR); x = hp(rng.standard_normal(n), 0.25)
    return x * env(n, 0.002, 0.06) * 0.5
def hat():
    n = int(0.06 * SR); return hp(rng.standard_normal(n), 0.6) * env(n, 0.001, 0.015) * 0.25
def tone(midi, length, wave_='saw', d=0.3, a=0.005):
    n = int(length * SR); t = np.arange(n) / SR; ph = hz(midi) * t
    if wave_ == 'sine': x = np.sin(2 * np.pi * ph)
    elif wave_ == 'tri': x = 2 * np.abs(2 * (ph % 1) - 1) - 1
    else: x = 2 * (ph % 1) - 1
    return x * env(n, a, d)
def bell(midi, length=1.2):
    n = int(length * SR); t = np.arange(n) / SR; f = hz(midi)
    x = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t / 0.15)
    return x * env(n, 0.002, 0.45)
def tick():
    n = int(0.02 * SR); return hp(rng.standard_normal(n), 0.7) * env(n, 0.0005, 0.004)
def whoosh(length=0.5):
    n = int(length * SR); x = lp(hp(rng.standard_normal(n), 0.1), 0.15)
    t = np.arange(n) / n
    return x * t ** 2 * 0.6

# Chords per 2 s bar: Am F C G (roots in MIDI)
PROG = [(57, [57, 60, 64]), (53, [53, 57, 60]), (48, [55, 60, 64]), (55, [55, 59, 62])]
bars = int(DUR / (4 * BEAT))

# --- drums ---
for b in range(int(DUR / BEAT)):
    t = b * BEAT
    if t >= 21.0: break
    add('drums', t, kick(), 1.0)
    if b % 2 == 1 and t >= 2.5: add('drums', t, clap(), 0.6)
    if t >= 2.5:
        add('drums', t + BEAT / 2, hat(), 1.0)
        add('drums', t + BEAT / 4, hat(), 0.35); add('drums', t + 3 * BEAT / 4, hat(), 0.35)
add('drums', 21.0, kick(), 1.0)

# --- bass, pad, arpeggio (groove enters at 2.5 s) ---
for bar in range(bars):
    root, chord = PROG[bar % 4]
    t0 = bar * 4 * BEAT
    for k in range(8):
        t = t0 + k * BEAT / 2
        if 2.5 <= t < 19.0:
            add('bass', t, lp(tone(root - 12, 0.24, 'saw', 0.12), 0.08), 0.9)
    if t0 + 4 * BEAT > 2.5 and t0 < 19.0:
        start = max(t0, 2.5)
        pad = sum(lp(tone(m, t0 + 2.0 - start, 'saw', 3.0, 0.08), 0.04) for m in chord)
        add('pad', start, pad, 0.22)
        for k in range(8):  # 8th-note arpeggio
            t = t0 + k * BEAT / 2
            if t >= 2.5 and t < 19.0:
                m = chord[k % 3] + 12 + (12 if k in (3, 7) else 0)
                add('lead', t, lp(tone(m, 0.22, 'tri', 0.09), 0.3), 0.18)

# Outro: final A minor chord rings from 19 s
final = sum(lp(tone(m, 3.0, 'saw', 1.4, 0.01), 0.05) for m in [45, 57, 60, 64, 69])
add('pad', 19.0, final, 0.28)
add('lead', 19.0, bell(81, 2.5), 0.25)

# --- sound effects, pitched to A minor and on the grid ---
for i, m in enumerate([69, 72, 76, 81]):           # hook bubbles
    add('sfx', i * 0.25, lp(tone(m, 0.18, 'tri', 0.05), 0.4), 0.5)
add('sfx', 1.0, lp(tone(33, 0.6, 'saw', 0.25), 0.05), 0.9)   # title slam
for tc in (2.5, 5.0, 10.0, 14.0, 16.5, 19.0):       # soft whoosh into each cut
    w = whoosh(0.5); add('sfx', tc - 0.5, w, 0.35)
for a, b in [(5.5, 6.0), (6.0, 6.5), (6.5, 6.875), (7.0, 7.375), (7.625, 7.875)]:  # typing
    for t in np.arange(a, b, S16): add('sfx', t, tick(), 0.12)
for tc in (7.5, 8.0, 8.5, 11.75):                   # taps
    add('sfx', tc, lp(tone(88, 0.06, 'sine', 0.015), 0.5), 0.25)
for i in range(3):                                   # cards dropping
    add('sfx', 10.25 + i * 0.25, lp(tone([64, 67, 69][i], 0.2, 'tri', 0.06), 0.3), 0.35)
for i, m in enumerate([81, 84, 88]):                 # "ready" chime
    add('sfx', 14.0 + i * S16, bell(m), 0.3)
n = int(0.5 * SR); tt = np.arange(n) / SR             # blocked thud
add('sfx', 16.5, np.sin(2 * np.pi * np.cumsum(70 * np.exp(-tt / 0.2) + 30) / SR) * env(n, 0.002, 0.18), 0.9)

# --- mix ---
t = np.arange(N) / SR
duck = 1 - 0.45 * np.clip(1 - np.abs(t - 16.75) / 0.4, 0, 1)   # music dips under the block thud
music = bus['drums'] * 0.8 + bus['bass'] * 0.7 + bus['pad'] + bus['lead']
mix = music * duck + bus['sfx'] * 0.7
fade = np.clip((DUR - t) / 0.6, 0, 1)
mix = np.tanh(mix * 1.2) * fade
mix = mix / np.max(np.abs(mix)) * 0.89               # about -1 dBFS peak
st = np.stack([mix, mix], 1)
st[:, 1] = np.roll(mix, int(0.004 * SR)) * 0.97 + mix * 0.03  # tiny width
with wave.open('music.wav', 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((st * 32767).astype('<i2').tobytes())
print('wrote music.wav', N / SR, 's')
