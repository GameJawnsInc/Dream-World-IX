"""The field's own tune: a music-box lullaby that climbs a whole tone with every phrase and never gets any higher.

    python3 music.py            -> DR_COUNTERPANE/music/counterpane.ogg, out/music.wav, out/music.png (what it looks like), the checks

Six phrases of four bars, C D E F# G# A#, each led into the next by its own two chords (the ii and the V of the key to come). A
phrase only ever falls, and the next one starts higher. Every voice sounds in up to three octaves at once; how loud each of them
is goes by how high the KEY stands (``octaves``), so while the tune climbs its upper octave thins out and a lower one fills in.
After six phrases that is the very sound of the first: the loop has no seam and no top. The road does the same with its colours,
which go once round the wheel from bed to bed.

The fourth phrase, the one farthest from home, is played backwards: each note swells and stops where it should have started.

Written from nothing (numpy), no samples and no borrowed tune. The file has two bars before the loop; ``LOOP`` goes into
field.toml as loop_start / loop_end.
"""
from __future__ import annotations

import subprocess
import sys
import zlib

import numpy as np
from scipy import ndimage, signal

import layout as L

SR = 44100
BEAT = 33075                                                    # 80 to the minute, a whole number of samples
BAR = 3 * BEAT
LEAD = 16000                                                    # samples of quiet before the first bar
INTRO, LOOP_BARS, OVER = 2, 24, 4                               # bars: before the loop, in it, and what the loop starts late
LOOP = (LEAD + (INTRO + OVER) * BAR, LEAD + (INTRO + OVER + LOOP_BARS) * BAR)
BARS = INTRO + LOOP_BARS + OVER                                 # the file
SPARE = 2                                                       # rendered beyond it, so that what sounds before a note is there
LEN = LEAD + (BARS + SPARE) * BAR + 8 * SR


def dice(*what):
    """Small unevenness that is the same every time the same phrase comes round, or the loop would show."""
    return np.random.default_rng(zlib.crc32(repr(what).encode()))

# ------------------------------------------------------------------- the tune, in C; numbers are semitones above middle C
CHORDS = ("I", "IV", "iii", "V/")                               # C  F  Em7  A7 (which is the V of D)
PAD = {"I": (-8, -5, -1, 2), "IV": (-5, -3, 0, 2), "iii": (-5, -1, 2, 4), "V/": (-5, -1, 1, 4)}
BASS = {"I": -24, "IV": -19, "iii": -20, "V/": -27}
HARP = {"I": (-12, -5, 2, 4, 2, -5), "IV": (-7, 0, 7, 9, 7, 0), "iii": (-8, -1, 2, 7, 2, -1), "V/": (-15, -8, -5, 1, -5, -8)}
GUIDE = {"I": 4, "IV": 9, "iii": 11, "V/": 7}
PLAIN = [(19, 2), (16, 1), (17, 1), (16, 1), (12, 1), (14, 2), (11, 1), (13, 3)]                      # (note, beats)
SIXTH = [(11, 2), (7, 1), (9, 1), (7, 1), (4, 1), (7, 2), (2, 1), (4, 3)]                             # under it
TURNED = [(19, 1), (21, .5), (19, .5), (16, 1), (17, 1), (19, .5), (17, .5), (12, 1), (14, 1), (16, .5), (14, .5), (11, 1), (13, 2), (16, 1)]
LONG = [(19, 3), (16, 3), (14, 3), (13, 3)]


def hz(n):
    return 440 * 2 ** ((n - 9) / 12)


def octaves(t):
    """(octave, how loud) for a key ``t`` semitones above C: the same at 0 and at 12, one octave on."""
    out = []
    for k in (-2, -1, 0, 1):
        x = 12 * k + t
        if abs(x) < 18:
            out.append((k, np.cos(np.pi * x / 36) ** 1.6))
    return out


# ------------------------------------------------------------------- the instruments: mono, the note starts at sample 0
def edge(y, a=.0015):
    n = max(2, int(a * SR))
    y[:n] *= .5 - .5 * np.cos(np.pi * np.arange(n) / n)
    m = min(len(y), int(.03 * SR))
    y[-m:] *= np.linspace(1, 0, m)
    return y


def tine(f, v, seed):
    """A steel tooth: nearly pure, a few high partials that are gone at once, and the pin letting go of it."""
    r = np.random.default_rng(seed)
    tau = 1.25 * (520 / f) ** .5
    t = np.arange(int(SR * min(6.5, 6 * tau))) / SR
    y = np.zeros(len(t))
    for q, a, d in ((1, 1, 1), (2.003, .26, .5), (3.01, .09, .3), (5.43, .07 * v, .13), (8.93, .035 * v, .06)):
        if f * q < 14000:
            y += a * np.exp(-t / (tau * d)) * np.sin(2 * np.pi * f * q * t + r.uniform(0, .6))
    n = int(.006 * SR)
    y[:n] += .05 * v * r.standard_normal(n) * np.hanning(2 * n)[n:]
    return edge(y) * v


def bar(f, v, seed, shake=5.33):
    """A struck bar under a slow shutter: the shake is what makes it swim. (``shake`` fits a whole number of times into a bar.)"""
    tau = 1.9 * (330 / f) ** .4
    t = np.arange(int(SR * min(7, 5 * tau))) / SR
    y = np.exp(-t / tau) * np.sin(2 * np.pi * f * t) + .16 * np.exp(-t / (tau * .35)) * np.sin(2 * np.pi * 3.98 * f * t)
    y += .05 * np.exp(-t / (tau * .1)) * np.sin(2 * np.pi * min(9.6 * f, 13000) * t)
    return edge(y * (1 - .34 * (.5 - .5 * np.cos(2 * np.pi * shake * t))), .004) * v


def string(f, v, seed):
    """Something plucked behind a curtain."""
    tau = .62 * (200 / f) ** .35
    t = np.arange(int(SR * min(4, 6 * tau))) / SR
    y = np.zeros(len(t))
    for q in range(1, 9):
        if f * q < 5000:
            y += (1 / q ** 1.55) * np.exp(-t / tau * (1 + .55 * (q - 1))) * np.sin(2 * np.pi * f * q * t * (1 + .00012 * q * q))
    return edge(y, .004) * v


def low(f, v, seed):
    t = np.arange(int(SR * 2.6)) / SR
    y = np.exp(-t / .95) * (np.sin(2 * np.pi * f * t) + .42 * np.exp(-t / .5) * np.sin(4 * np.pi * f * t) + .16 * np.exp(-t / .25) * np.sin(6 * np.pi * f * t))
    return edge(y, .012) * v


def glass(f, v, seconds, seed):
    """One held voice of the pad: three glasses a little out of tune with each other."""
    r = np.random.default_rng(seed)
    t = np.arange(int(SR * seconds)) / SR
    y = np.zeros((2, len(t)))
    for k, cents in enumerate((-5.5, 0, 6)):
        g = f * 2 ** (cents / 1200)
        ph = r.uniform(0, 6.28)
        s = np.sin(2 * np.pi * g * t + ph) + .30 * np.sin(4 * np.pi * g * t + 2 * ph) + .10 * np.sin(6 * np.pi * g * t + 1.3) + .035 * np.sin(10 * np.pi * g * t)
        y += s * np.array([[(.9, .6, .25)[k]], [(.25, .6, .9)[k]]])
    up, down = int(.95 * SR), int(1.35 * SR)
    w = np.ones(len(t))
    w[:up] = np.sin(np.linspace(0, np.pi / 2, up)) ** 2
    w[-down:] = np.cos(np.linspace(0, np.pi / 2, down)) ** 2
    return y * w * v


class Desk:
    """One stereo strip an instrument."""

    def __init__(self):
        self.s = {}

    def put(self, name, y, at, pan=0.0, gain=1.0):
        b = self.s.setdefault(name, np.zeros((2, LEN)))
        if y.ndim == 1:
            a = (pan + 1) * np.pi / 4
            y = y * np.array([[np.cos(a)], [np.sin(a)]]) * 1.3
        i = LEAD + int(at)
        if i < 0:
            y, i = y[:, -i:], 0
        n = min(y.shape[1], LEN - i)
        if n > 0:
            b[:, i:i + n] += gain * y[:, :n]


def melody(d, name, tune, at, t, make, v=1.0, up=0, pan=0.0, back=False):
    p = at
    die = dice(name, t, up, back)
    for k, (n, beats) in enumerate(tune):
        for o, w in octaves(t):
            f = hz(n + t + 12 * (o + up))
            if not 60 < f < 5200:
                continue
            slip = die.normal(0, .004) * SR
            y = make(f * 2 ** (die.normal(0, 1.6) / 1200), v * w * (1 if p % BAR == 0 or beats > 1 else .8), int(die.integers(1 << 30)))
            if back:                                             # swells through its own bar and stops where it should have started
                y = y[:int(min(beats * BEAT / SR + .2, 2.4) * SR)][::-1].copy()
                y[:int(.3 * SR)] *= np.linspace(0, 1, int(.3 * SR))
                y[-int(.012 * SR):] *= np.linspace(1, 0, int(.012 * SR))
                d.put(name, y, p + beats * BEAT + slip - len(y), pan + .25 * o)
            else:
                d.put(name, y, p + slip, pan + .18 * o)
        p += int(beats * BEAT)


def write():
    d = Desk()
    # two bars of the first chord, then six phrases, then the first again for as long as the file runs on
    plan = [("intro", 0, 0)] + [("phrase", k, INTRO + 4 * k) for k in range(6)] + [("phrase", 0, INTRO + 24), ("phrase", 1, INTRO + 28)]
    for what, k, b0 in plan:
        t = 2 * k
        bars = [(b0 + i, c) for i, c in enumerate(CHORDS)] if what == "phrase" else [(0, "I"), (1, "I")]
        under = what == "phrase" and k == 3
        for i, (b, c) in enumerate(bars):
            at = b * BAR
            die = dice("bar", what, k, i)
            for o, w in octaves(t):
                for q, n in enumerate(PAD[c]):
                    f = hz(n + t + 12 * o)
                    if 90 < f < 1500:
                        d.put("pad", glass(f, w * (.8 if q in (0, 3) else 1) * (1.35 if under else 1), BAR / SR + 1.35, 700 * k + 70 * i + 7 * q + o + 2), at - .28 * SR)
                f = hz(BASS[c] + t + 12 * o)
                if 36 < f < 190:
                    d.put("bass", low(f, w, 0), at)
                    if c == "iii" and not under:
                        d.put("bass", low(f * 2 ** (-5 / 12) if f > 60 else f * 2 ** (7 / 12), .55 * w, 0), at + 2 * BEAT)
                if not under:
                    for e, n in enumerate(HARP[c]):
                        f = hz(n + t + 12 * o)
                        if 70 < f < 1400:
                            swing = .035 * BEAT if e % 2 else 0
                            d.put("harp", string(f, w * (1, .62, .7, .8, .62, .55)[e] * (.75 if what == "intro" else 1), 0), at + e * BEAT / 2 + swing + die.normal(0, .003) * SR,
                                  .55 * np.sin(2 * np.pi * (b - INTRO + e / 6) / 8))
            if what == "phrase" and k in (1, 2, 4, 5):          # the swimming voice answers on the second beat
                for o, w in octaves(t):
                    f = hz(GUIDE[c] + t + 12 * o)
                    if 140 < f < 1200:
                        d.put("bar", bar(f, .75 * w, 0), at + BEAT, -.35)
            if what == "phrase" and k in (2, 4):                # stars: one note of the chord, high up, off the beat
                for e in (1, 4) if i % 2 else (3, 5):
                    n = PAD[c][int(die.integers(4))] + t
                    n += 12 * int(np.ceil((26 - n) / 12))
                    d.put("star", tine(hz(n), .34 + .2 * die.random(), int(die.integers(1 << 30))), at + e * BEAT / 2, .8 * (1 if (i + e) % 2 else -1))
        if what == "intro":
            continue
        at = b0 * BAR
        if k == 3:
            melody(d, "back", LONG, at, t, tine, 1.0, 0, 0, back=True)
            melody(d, "bar", LONG, at + BEAT, t, bar, .42, -1, .3)
        elif k == 4:
            melody(d, "bar", PLAIN, at, t, bar, 1.05, 0, .1)
            melody(d, "box", PLAIN, at + int(1.5 * BEAT), t, tine, .30, 1, -.5)
        else:
            melody(d, "box", TURNED if k in (1, 5) else PLAIN, at, t, tine, 1.0, 0, .05)
            if k in (2, 5):
                melody(d, "box", SIXTH, at, t, tine, .5, 0, -.25)
    return d


# ------------------------------------------------------------------- the room it is played in
def room(seconds=5.0):
    """What a big soft room gives back: noise that dies away, the high part first."""
    r = np.random.default_rng(77)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    out = np.zeros((2, n))
    for lo, hi, t60, g in ((90, 350, 2.7, .8), (350, 1400, 3.5, 1), (1400, 4200, 2.4, .8), (4200, 9500, 1.1, .5)):
        sos = signal.butter(2, (lo, hi), "bandpass", fs=SR, output="sos")
        out += g * signal.sosfilt(sos, r.standard_normal((2, n)), axis=1) * np.exp(-6.9 * t / t60)
    out *= np.clip(t / .035, 0, 1) ** 1.5
    return out / np.sqrt((out ** 2).sum(1, keepdims=True))


def breath():
    """Somebody asleep: two bars in and out, and hardly there."""
    r = np.random.default_rng(5)
    n = LEN
    y = np.tile(r.standard_normal((2, LOOP_BARS * BAR)), 2)[:, :n]
    y = signal.sosfilt(signal.butter(2, (260, 1500), "bandpass", fs=SR, output="sos"), y, axis=1)
    b = (np.arange(n) - LEAD) / BAR
    t = (b / 2) % 1
    w = np.where(t < .36, np.sin(np.pi * t / .36) ** 2 * .7, np.where((t > .42) & (t < .93), np.sin(np.pi * (t - .42) / .51) ** 2, 0))
    k = (b - INTRO) % 24                                         # nearest while the tune runs backwards
    return y * w * (.45 + .55 * np.clip(1 - np.abs(k - 14) / 5, 0, 1))


def lowpass(y, f, order=2):
    return signal.sosfilt(signal.butter(order, f, "lowpass", fs=SR, output="sos"), y, axis=1)


def mix(d):
    s = d.s
    n = LEN
    trem = 1 - .16 * (.5 - .5 * np.cos(2 * np.pi * (np.arange(n) - LEAD) / (BAR / 2)))
    gain = {"box": .30, "back": .34, "bar": .21, "star": .22, "harp": .15, "bass": .27, "pad": .034}
    send = {"box": .34, "back": .75, "bar": .42, "star": .8, "harp": .22, "bass": .04, "pad": .5}
    s["pad"] = lowpass(s["pad"], 2600) * trem
    s["harp"] = lowpass(s["harp"], 3000)
    s["breath"] = breath()
    gain["breath"], send["breath"] = .065, .5
    # an echo a beat and a half behind, from the other side each time, duller each time
    echo = np.zeros((2, n))
    for name, g in (("box", .34), ("back", .3), ("bar", .22), ("star", .5)):
        y = s[name] * gain[name] * g
        for k in range(1, 6):
            y = lowpass(y[::-1], 3400 - 380 * k, 1)
            i = int(1.5 * BEAT) * k
            echo[:, i:] += y[:, :n - i]
            y = y * .52
    dry = sum(s[k] * gain[k] for k in s) + echo
    wet = signal.fftconvolve(sum(s[k] * gain[k] * send[k] for k in s) + .5 * echo, room(), axes=1)[:, :n]
    rms = lambda q: 20 * np.log10(np.sqrt((q ** 2).mean()) + 1e-9)                                       # noqa: E731
    print("      " + ", ".join(f"{k} {rms(s[k] * gain[k]):.0f}" for k in s) + f", echo {rms(echo):.0f}, room {rms(.52 * wet):.0f} dB")
    y = dry + .52 * wet
    y = signal.sosfilt(signal.butter(2, 34, "highpass", fs=SR, output="sos"), y, axis=1)
    y = lowpass(y, 11500, 1)
    # the tape it is on: a slow and a slower waver, both a whole number of times into the loop
    T = LOOP_BARS * BAR
    i = np.arange(n, dtype=np.float64)
    off = 52 * np.sin(2 * np.pi * 25 * i / T) + 130 * np.sin(2 * np.pi * 6 * i / T + 1)
    p = np.clip(i + off - off[0], 0, n - 2)
    a = p.astype(np.int64)
    f = p - a
    y = y[:, a] * (1 - f) + y[:, a + 1] * f
    return y


def level(y):
    """Loudness by ITU-R BS.1770 (the K weighting and the two gates), LUFS."""
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585]      # for 48 kHz
    z = signal.resample_poly(y, 160, 147, axis=1)
    z = signal.lfilter(b1, a1, z, axis=1)
    z = signal.lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], z, axis=1)
    w, h = int(.4 * 48000), int(.1 * 48000)
    c = np.cumsum(np.pad((z ** 2).sum(0), (1, 0)))
    e = (c[w::h] - c[:-w:h][:len(c[w::h])]) / w
    e = e[e > 10 ** ((-70 + .691) / 10)]
    e = e[e > e.mean() * .1]
    return -.691 + 10 * np.log10(e.mean())


def master(y, want=-17.0):
    y = y * 10 ** ((want - level(y[:, :LEAD + BARS * BAR])) / 20)
    # a soft hand on the few loudest moments, the same for both sides
    knee, m = .66, np.abs(y).max(0)
    need = np.where(m > knee, (knee + (.9 - knee) * np.tanh((m - knee) / (.9 - knee))) / np.maximum(m, 1e-9), 1)
    k = int(.006 * SR)
    need = ndimage.minimum_filter1d(need, 2 * k + 1)
    need = ndimage.uniform_filter1d(ndimage.uniform_filter1d(need, k), k)
    return y * need


# ------------------------------------------------------------------- what can be known about it without hearing it
def check(y):
    a, b = LOOP
    ok = True

    def say(good, text):
        nonlocal ok
        ok &= bool(good)
        print(("ok    " if good else "WRONG ") + text)

    say(np.abs(y).max() < .95, f"peak {np.abs(y).max():.2f}, loudness {level(y):.1f} LUFS, {y.shape[1] / SR:.1f} s; loop {a}..{b} ({(b - a) / SR:.1f} s)")
    m = min(int(.4 * SR), y.shape[1] - b)
    say(np.abs(y[:, a:a + m] - y[:, b:b + m]).max() < 2e-3 if m > 0 else True, f"the loop's end runs on as its start does: {np.abs(y[:, a:a + m] - y[:, b:b + m]).max() if m else 0:.5f}")
    j = np.concatenate([y[:, b - 2000:b], y[:, a:a + 2000]], 1)
    say(np.abs(np.diff(j, axis=1)[:, 1999]).max() < 3 * np.abs(np.diff(j, axis=1)).std() + 2e-3, f"no step where it goes round: {np.abs(np.diff(j, axis=1)[:, 1999]).max():.4f}")
    # every bar's strongest notes against its chord
    names = "C C# D D# E F F# G G# A A# B".split()
    bad = []
    for k in range(6):
        for i, c in enumerate(CHORDS):
            s = LEAD + (INTRO + 4 * k + i) * BAR
            z = y[:, s + BAR // 6:s + BAR].sum(0)
            p = np.abs(np.fft.rfft(z * np.hanning(len(z)))) ** 2
            f = np.fft.rfftfreq(len(z), 1 / SR)
            q = (f > 60) & (f < 2400)
            pc = np.round(12 * np.log2(f[q] / 440) + 9).astype(int) % 12
            e = np.bincount(pc, p[q], 12)
            tune, p = set(), 0
            for n, beats in LONG if k == 3 else TURNED if k in (1, 5) else PLAIN:
                tune |= {n} if 3 * i <= p < 3 * i + 3 else set()
                p += beats
            want = {(n + 2 * k) % 12 for n in (*PAD[c], *tune, BASS[c], GUIDE[c], *HARP[c])}
            share = sum(e[n] for n in want) / e.sum()
            if share < .8:
                bad.append((k, c, round(share, 2), [names[n] for n in np.argsort(-e)[:4]]))
    say(not bad, f"every bar sounds its own chord {bad}")
    # the centre of the sound's height must not climb from phrase to phrase, though the key does
    hs = []
    for k in range(6):
        s = LEAD + (INTRO + 4 * k) * BAR
        z = y[:, s:s + 4 * BAR].sum(0)
        p = np.abs(np.fft.rfft(z * np.hanning(len(z)))) ** 2
        f = np.fft.rfftfreq(len(z), 1 / SR)
        q = (f > 60) & (f < 4000)
        hs.append(float((np.log2(f[q]) * p[q]).sum() / p[q].sum()))
    say(max(hs) - min(hs) < .9, "how high the six phrases sound, octaves above A: " + ", ".join(f"{h - np.log2(440):+.2f}" for h in hs))
    return ok


def picture(y, path):
    from PIL import Image
    f, t, z = signal.stft(y.sum(0), SR, nperseg=8192, noverlap=8192 - 2205)
    db = 20 * np.log10(np.abs(z) + 1e-7)
    rows = np.geomspace(5000, 45, 520)
    im = np.stack([np.interp(rows, f, db[:, i]) for i in range(db.shape[1])], 1)
    im = (np.clip((im + 88) / 60, 0, 1) * 255).astype(np.uint8)
    Image.fromarray(im).save(path)


def main():
    y = master(mix(write()))
    n = LEAD + BARS * BAR + int(.05 * SR)                        # a breath longer than the loop needs
    out = y[:, :n]
    ok = check(y[:, :n + SR // 2])
    q = np.clip(out, -1, 1)
    r = np.random.default_rng(1)
    pcm = np.round(q * 32767 + (r.random(q.shape) - r.random(q.shape))).clip(-32768, 32767).astype("<i2")
    from scipy.io import wavfile
    wavfile.write(L.OUT / "music.wav", SR, pcm.T)
    picture(out, L.OUT / "music.png")
    dst = L.ROOM / "music" / "counterpane.ogg"
    dst.parent.mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(L.OUT / "music.wav"), "-c:a", "libvorbis", "-q:a", "7", "-map_metadata", "-1", str(dst)], check=True)
    print(f"{dst.stat().st_size / 1e6:.2f} MB; loop_start = {LOOP[0]}, loop_end = {LOOP[1]}")
    sys.exit(not ok)


if __name__ == "__main__":
    main()
