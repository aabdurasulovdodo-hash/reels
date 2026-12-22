#!/usr/bin/env python3
"""Sound of "Pul keldi": everything synthesised here (numpy/scipy), no samples, no voices.
  python3 sound_pul_keldi.py [script.json] [out.wav] [--stems DIR]
All timing comes from script.json (see README.md). Automatic story cues:
  june = 2nd set-C shot (music stops), dec = last set-C shot (swell), ring = set D, pickup = the shot after D,
  son = first white text starting with a dash after the pickup (music returns). Override: script["sound"] = {"june": s, ...}"""
import sys, os, json, re, subprocess
import numpy as np
from scipy import signal
from scipy.io import wavfile
from scipy.ndimage import minimum_filter1d
SR = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[1:]; STEMS = None
if '--stems' in argv: k = argv.index('--stems'); STEMS = argv[k + 1]; del argv[k:k + 2]
SCRIPT = argv[0] if argv else os.path.join(HERE, '../drafts/2026-12-22_pul_keldi/script.json')
OUT = argv[1] if len(argv) > 1 else '/tmp/beta/audio.wav'
S = json.load(open(SCRIPT)); DUR = float(S['duration']); N = int(round(DUR * SR)); PAD = SR * 4
SH = S['shots']
for i, s in enumerate(SH): s['e'] = s.get('end', SH[i + 1]['start'] if i + 1 < len(SH) else DUR)

# ---------- helpers ----------
def rng(*k): return np.random.default_rng([int(abs(x) * 1000) for x in k])
def db(x): return 10 ** (x / 20)
def bus(): return np.zeros((N + PAD, 2))
def add(b, x, t, g=1., pan=0.):
    """mix mono/stereo x into bus b at time t (equal-power pan -1..1)"""
    if x.ndim == 1: a = (pan + 1) * np.pi / 4; x = np.stack([x * np.cos(a), x * np.sin(a)], 1) * 1.414 ** .5
    i = int(round(t * SR))
    if i < 0: x = x[-i:]; i = 0
    n = min(len(x), len(b) - i)
    if n > 0: b[i:i + n] += g * x[:n]
def filt(x, lo=None, hi=None, o=2):
    if lo and hi: q = signal.butter(o, [lo, hi], 'band', fs=SR, output='sos')
    elif lo: q = signal.butter(o, lo, 'high', fs=SR, output='sos')
    else: q = signal.butter(o, hi, 'low', fs=SR, output='sos')
    return signal.sosfilt(q, x, axis=0)
def nz(r, n, lo=None, hi=None, o=2):
    """unit-RMS band noise (filter settled)"""
    x = filt(r.standard_normal(n + 4800), lo, hi, o)[4800:]; return x / (np.sqrt(np.mean(x * x)) + 1e-12)
def slow(r, n, f, lo=0., hi=1.):
    """smooth random curve lo..hi with about f wiggles per second"""
    m = int(n / SR * f) + 5; k = r.uniform(lo, hi, m); x = np.linspace(1, m - 3, n); i = x.astype(int); u = x - i; u = u * u * (3 - 2 * u)
    return k[i] * (1 - u) + k[i + 1] * u
def edges(x, a=.004, z=.01):
    a, z = max(2, int(a * SR)), max(2, int(z * SR)); x = x.copy(); n = len(x); a = min(a, n // 2); z = min(z, n // 2)
    wa = .5 - .5 * np.cos(np.pi * np.arange(a) / a); wz = .5 + .5 * np.cos(np.pi * np.arange(1, z + 1) / z)
    if x.ndim > 1: wa, wz = wa[:, None], wz[:, None]
    x[:a] *= wa; x[-z:] *= wz; return x
def modes(fs, ds, gs, n, r=None):
    t = np.arange(n) / SR; x = np.zeros(n)
    for f, d, g in zip(fs, ds, gs): x += g * np.sin(2 * np.pi * f * t + (r.uniform(0, .5) if r is not None else 0)) * np.exp(-t / d)
    return x
def ir(r, rt, length, pre, lo=120., dark=2600., early=8):
    """own stereo reverb impulse: decaying noise whose high end dies faster, plus early reflections"""
    n = int(length * SR); t = np.arange(n) / SR; h = np.zeros((n, 2))
    for c in range(2):
        for f0, f1, k in ((lo, 400, 1.), (400, 1200, .9), (1200, dark, .62), (dark, dark * 2.4, .33)): h[:, c] += nz(r, n, f0, f1) * 10 ** (-3 * t / (rt * k)) * (1 - np.exp(-t / .012)) * (1., .9, .55, .22)[(k < 1.) + (k < .9) + (k < .6)]
        for _ in range(early): i = int(r.uniform(.004, .055) * SR); h[i, c] += r.choice([-1, 1]) * r.uniform(1., 3.5) * np.exp(-i / SR / .04)
    h = np.concatenate([np.zeros((int(pre * SR), 2)), h]); return edges(h, .0005, .2) / np.sqrt((h ** 2).sum() / 2)
def conv(b, h): return np.stack([signal.fftconvolve(b[:, c], h[:, c])[:len(b)] for c in range(2)], 1)
def window(spans, fi=.06, fo=.06):
    """0..1 envelope that is 1 inside the spans, equal-power edges centred on the cuts"""
    t = np.arange(N + PAD) / SR; e = np.zeros(N + PAD)
    for a, z in spans:
        up = np.clip((t - a) / fi + .5, 0, 1) if a > 0 else np.ones_like(t); dn = np.clip((z - t) / fo + .5, 0, 1) if z < DUR - .01 else np.ones_like(t); e = np.maximum(e, np.sin(np.pi / 2 * np.minimum(up, dn)))
    return e
def spans(p): 
    o = []
    for s in SH:
        if p(s):
            if o and abs(o[-1][1] - s['start']) < .02: o[-1][1] = s['e']
            else: o.append([s['start'], s['e']])
    return o

# ---------- cues ----------
C = [s for s in SH if s['set'] == 'C']; D = [i for i, s in enumerate(SH) if s['set'] == 'D']; Bs = [s for s in SH if s['set'] == 'B']
cue = {}
cue['june'] = C[1]['start']; cue['dec'] = C[-1]['start']; cue['pickup'] = SH[D[0] + 1]['start'] if D else None
cue['son'] = next((x['start'] for x in S['texts'] if x['start'] > (cue['pickup'] or 0) and x['text'].lstrip()[0] in '—–-' and x.get('color', 'white') == 'white'), cue['dec'] - 2.2)
glow = [s for s in Bs if s.get('glow_phone')]; cue['chime'] = glow[0]['start'] + .04 if glow else None
cue.update(S.get('sound', {}))

# ================= effects =================
def pen(text, t0, t1, a, z, seed):
    """scratch between a and z (absolute); strokes follow the renderer's nib: height ~ sin(p*len*6.9)"""
    n = int((z - a) * SR); r = rng(seed, a); p = (a + np.arange(n) / SR - t0) / (t1 - t0); th = p * len(text) * 6.9
    spd = np.abs(np.cos(th)); ch = np.clip((p * len(text)).astype(int), 0, len(text) - 1)
    gap = np.array([0. if c in ' ' else 1. for c in text])[ch]; gap = signal.filtfilt(np.ones(480) / 480, 1, gap, padlen=0) if n > 1500 else gap
    env = (.22 + .78 * spd ** .8) * (.12 + .88 * gap) * slow(r, n, 11, .55, 1.15)
    down = np.cos(th) > 0                                             # down-strokes press harder and sound a little lower
    x = nz(r, n, 1700, 4200) * np.where(down, 1., .55) + nz(r, n, 3600, 8200) * np.where(down, .42, .62)
    x = filt(x, 900, 9500, 1)
    g = r.random(n); grit = np.where(g > .9955, r.standard_normal(n) * 9, 0); x += signal.lfilter([1], [1, -.72, .45], grit) * .5    # paper fibres: stick-slip
    x *= env
    k = np.nonzero(np.diff(np.sign(np.sin(th))))[0]                   # nib taps, carried by the table top
    for i in k[::2]:
        m = min(n - i, 2400); x[i:i + m] += modes([210 * r.uniform(.9, 1.1), 480 * r.uniform(.9, 1.1), 1150], [.009, .006, .003], [.8, .5, .3], m) * r.uniform(.3, .8)
    x = 1.6 * np.tanh(x / 1.6); return edges(x, .003 if a <= .001 else .012, .02) * .25
def flip(seed, d=.8):
    n = int((d + .12) * SR); r = rng(seed, 77); t = np.arange(n) / SR; u = t / d; x = np.zeros((n, 2))
    env = .30 * np.exp(-((u - .10) / .07) ** 2) + np.exp(-((u - .46) / .20) ** 2) * .62 + .85 * np.exp(-((u - .88) / .055) ** 2)
    for c in range(2):
        a = nz(r, n, 500, 2200) * .8; b = nz(r, n, 2000, 9000) * .75; m = np.clip(.25 + .9 * np.sin(np.pi * np.clip(u, 0, 1)), 0, 1); x[:, c] = (a * (1 - .5 * m) + b * m) * env * slow(r, n, 38, .35, 1.2)
    cr = np.where(r.random(n) > .9988, r.standard_normal(n) * 6, 0) * env; cr = signal.lfilter([1], [1, -1.1, .55], cr); x += np.stack([cr * .9, np.roll(cr, 25)], 1)
    i = int(.86 * d * SR); m = n - i; x[i:, :] += (modes([95, 170, 330], [.05, .03, .015], [1.2, .7, .4], m) * (1 - np.exp(-np.arange(m) / 60)))[:, None]
    pan = np.clip(u, 0, 1); x *= np.stack([.65 + .5 * pan, 1.15 - .5 * pan], 1); x = 1.1 * np.tanh(x / 1.1); return edges(x, .02, .06) * .2      # right page travels to the left
def tick(k):
    r = rng(k, 5); n = int(.16 * SR); q = 1. if k % 2 == 0 else .83
    x = modes(np.array([410, 930, 1780, 2950, 4300]) * q * r.uniform(.995, 1.005), [.030, .016, .009, .006, .004], [.5, .55, .55, .35, .18], n) + nz(r, n, 1500, 6000) * np.exp(-np.arange(n) / 70) * .22
    y = np.zeros(n); d = int(.0125 * SR); y += x; y[d:] += .35 * x[:-d]; return edges(y, .0006, .03) * r.uniform(.88, 1.05)
def step(k, seed):
    """boot in snow: heel crunch, squeak-dry packing, toe push-off"""
    r = rng(seed, k, 3); n = int(.50 * SR); t = np.arange(n) / SR; x = np.zeros(n)
    dens = np.exp(-((t - .045) / .035) ** 2) + .75 * np.exp(-((t - .15) / .055) ** 2) + .22 * np.exp(-((t - .30) / .04) ** 2)
    g = np.where(r.random(n) < .035 * dens, r.standard_normal(n) * 3.2, 0)
    for f, w, a in ((950, 500, 1.), (2100, 1100, .9), (4300, 2400, .55)):
        b0, a0 = signal.iirpeak(f * r.uniform(.88, 1.12), f / w, fs=SR); x += signal.lfilter(b0, a0, g) * a * 6
    x += nz(r, n, 700, 5200) * dens * .16 * slow(r, n, 60, .2, 1.3)
    x += modes([72 * r.uniform(.92, 1.08), 128], [.055, .03], [.9, .35], n) * (1 - np.exp(-t / .006)) * np.exp(-t / .09)
    x = np.tanh(x / 1.1)                                             # snow is soft: no spiky grains
    return edges(x, .004, .06) * r.uniform(.82, 1.08) * .30
def car(tc, dirn, seed):
    d = 5.6; n = int(d * SR); r = rng(seed, tc, 8); t = np.arange(n) / SR - d / 2; x = t * 9.5; dist = np.sqrt(x * x + 9. ** 2); amp = (9. / dist) ** 1.7
    v = 9.5 * x / dist; dop = 1 - .0065 * v; ph = 2 * np.pi * np.cumsum(52 * dop * (1 + .01 * slow(r, n, 2, -1, 1))) / SR
    eng = sum(np.sin(ph * k + k * 1.3) / k ** 1.1 for k in range(1, 9)); eng = filt(eng, 60, 420) * .55
    tyre = nz(r, n, 250, 1100) * .55 + nz(r, n, 1000, 3400) * .30 * amp + nz(r, n, 60, 220) * .5
    y = (eng + tyre) * amp * np.sin(np.pi * np.arange(n) / n) ** .5; pan = np.clip(dirn * x / 13, -1, 1) * .75; a = (pan + 1) * np.pi / 4; return np.stack([y * np.cos(a), y * np.sin(a)], 1) * .3
def chime():
    n = int(1.5 * SR); y = np.zeros(n)
    for f, t0, g in ((987.77, 0, .85), (1174.66, .13, 1.)):
        i = int(t0 * SR); m = n - i; y[i:] += edges(modes([f, f * 2.002, f * 3.93], [.24, .10, .035], [1, .16, .10], m), .003, .05) * g
    return filt(y, 350) * .3
def ringtone(L, a0):
    """old keypad phone: soft two-tone warble from a tiny speaker, plus the motor rattling on the table (t from burst start)"""
    n = int(L * SR); r = rng(a0, 4); t = np.arange(n) / SR; w = (np.sin(2 * np.pi * 13.33 * t) > 0).astype(float); w = signal.filtfilt(np.ones(140) / 140, 1, w, padlen=0)
    s = lambda f: np.sin(2 * np.pi * f * t) + .30 * np.sin(2 * np.pi * 3 * f * t + .4) + .10 * np.sin(2 * np.pi * 5 * f * t)
    tone = filt((s(880.) * w + s(1108.73) * (1 - w)), 650, 4200) * .5 
    f = 158 * (1 - .5 * np.exp(-t / .035)); ph = 2 * np.pi * np.cumsum(f * (1 + .012 * slow(r, n, 9, -1, 1))) / SR; m = np.sin(ph) + .5 * np.sin(2 * ph + 1) + .35 * np.sin(3 * ph)
    hit = np.maximum(0, np.sin(ph)) ** 14 * (nz(r, n, 700, 3800) * .8 + .5) * slow(r, n, 24, .3, 1.2); buz = filt(m * .42 + hit * 1.0, 110, 5000)
    e = (1 - np.exp(-t / .02)); return edges(tone, .006, .010) * .30, edges(buz * e, .004, .012) * .30
def pickup():
    n = int(1.15 * SR); r = rng(9, 9); x = np.zeros(n); t = np.arange(n) / SR
    for t0, g, q in ((.0, 1., 1.), (.062, .6, 1.22)):
        i = int(t0 * SR); m = int(.09 * SR); x[i:i + m] += edges(modes(np.array([620, 1500, 2650, 4100]) * q, [.012, .007, .004, .003], [.7, .8, .6, .3], m) + nz(r, m, 1500, 7000) * np.exp(-np.arange(m) / 60) * .4, .0005, .02) * g
    x += nz(r, n, 400, 2600) * (np.exp(-((t - .30) / .13) ** 2) * .16 + np.exp(-((t - .82) / .12) ** 2) * .12) * slow(r, n, 22, .3, 1.2)   # sleeve, phone to the ear
    i = int(.98 * SR); m = n - i; x[i:] += edges(modes([180, 420], [.02, .01], [.35, .2], m), .003, .02); return edges(x, .0006, .05) * .5

stem = {}; last = -9.
fx = {k: bus() for k in ('pen', 'flip', 'clock', 'steps', 'cars', 'chime', 'ring', 'pickup', 'amb')}
for q, s in enumerate(SH):
    a, z = s['start'], s['e']
    if s['set'] == 'C':
        for l in s.get('lines', []):
            t0, t1 = a + l['t0'], a + l['t1']
            if l['t1'] <= 0 or l['t1'] - l['t0'] <= .2: continue                    # same rule as the renderer's pen
            a_, z_ = max(t0, a), min(t1, z); x = pen(l['text'], t0, t1, a_, z_, q * 10 + l['row']); june = abs(a - cue['june']) < .01
            add(fx['pen'], x, a_, .40 if june else 1., -.12); add(fx['pen'], filt(x, None, 3500), a_ + .0004, .3, .5)
        for f in s.get('flips', []): add(fx['flip'], flip(f), a + f)
    if s['set'] == 'B':
        for n, tc in enumerate(s.get('cars', [.6, 3.4])):
            y = car(tc, 1 if n % 2 == 0 else -1, q); add(fx['cars'], y, a + tc - 2.8, 1. if s.get('frame') != 'close' else .85)
        if not s.get('still'):                                                      # heel strikes: walk phase 0 and .5 of a 1.12 s cycle
            P = s.get('phase', 0.); k0 = int(np.ceil(P / .56 - 1e-6))
            for k in range(k0, k0 + 99):
                t = a + k * .56 - P
                if t > z - .05: break
                if t - last > .3: add(fx['steps'], step(k, q), t - .012, 1. if s.get('frame') != 'close' else .85, .10 * (-1) ** k); last = t
inside = spans(lambda s: s['set'] != 'B'); street = spans(lambda s: s['set'] == 'B')
WI, WO = window(inside), window(street)
fx['cars'] *= window(street, .12, .16)[:, None]
for k in range(int(DUR) + 1): add(fx['clock'], tick(k), k + .52, 1., .38)
fx['clock'] *= WI[:, None]
if cue['chime'] is not None: add(fx['chime'], chime(), cue['chime'], 1., .08)
for i in D:
    s = SH[i]; a, z = s['start'], s['e']; k = 0
    while a + 1.5 * k < z - .03:
        b = a + 1.5 * k; tone, buz = ringtone(min(1.05, z - b), k); add(fx['ring'], tone, b, 1., -.05); add(fx['ring'], buz, b + .002, 1., .05); k += 1
if cue['pickup']: add(fx['pickup'], pickup(), cue['pickup'] + .015, 1., .05)

# ---------- ambiences ----------
def ambience():
    M = N + PAD; x = np.zeros((M, 2)); t = np.arange(M) / SR; gust = slow(rng(31), M, .45, .25, 1.); g2 = slow(rng(32), M, 1.3, .6, 1.1)
    kett = window(spans(lambda s: s['set'] in 'ADE'), .3, .3) * slow(rng(33), M, 5, .75, 1.1); bub = np.where(rng(34).random(M) > .99965, 1., 0) 
    for c in range(2):
        r = rng(40 + c); far = rng(50); tone = nz(r, M, 50, 260, 1) * .0065 + nz(r, M, 200, 1400, 1) * .0022
        wind_in = nz(r, M, 260, 620) * gust ** 1.5 * .0060 + nz(far, M, 420, 520) * gust ** 2 * .0025
        ket = nz(r, M, 2600, 6500) * .0042 + signal.lfilter(*signal.iirpeak(720 + 60 * c, 5, fs=SR), bub * .9) * .10
        wind_out = nz(r, M, 180, 700) * gust * g2 * .030 + nz(far, M, 520, 700) * gust ** 2 * .010 + nz(r, M, 1500, 5000, 1) * .0055 * g2 + nz(r, M, 40, 160) * .012
        x[:, c] = WI * (tone + wind_in + ket * kett) + WO * wind_out
    return x
fx['amb'] = ambience()

# ================= music =================
def mtof(m): return 440 * 2 ** ((m - 69) / 12)
NOTE = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
def midi(s): return 12 * (int(s[-1]) + 1) + NOTE[s[0]] + s.count('#')
def piano(m, vel, dur, seed):
    """felt piano: stiff-string partials, 2-3 slightly detuned strings, double decay, soft felt hammer; stereo"""
    r = rng(seed, m, 1); f0 = mtof(m); L = min(dur + .5, 9.); n = int(L * SR); t = np.arange(n) / SR; x = np.zeros((n, 2)); B = 1.5e-4 * 2 ** ((m - 48) / 9.)
    fc = 520 + 1500 * vel ** 1.4 + .8 * f0; pan = np.clip((m - 62) / 30, -.6, .6); ns = 2 if m < 46 else 3; det = np.linspace(-1, 1, ns) * r.uniform(.5, .95) + r.normal(0, .12, ns); beta = 1 / 8.3
    T1 = 2.6 * (220 / f0) ** .45
    for h in range(1, 28):
        fh = h * f0 * np.sqrt(1 + B * h * h)
        if fh > 5200: break
        A = abs(np.sin(np.pi * h * beta)) / h ** .55 * np.exp(-fh / fc) * r.uniform(.8, 1.2)
        if A < 1e-4: continue
        tau = T1 / (1 + (fh / 900) ** 1.05)
        for j in range(ns):
            f = fh * 2 ** (det[j] / 1200); e = (.72 * np.exp(-t / (.45 * tau)) + .28 * np.exp(-t / (2.1 * tau))); w = A / ns * e * np.sin(2 * np.pi * f * t + r.uniform(-.5, .5)); p = np.clip(pan + .45 * (j / (ns - 1) - .5) * r.uniform(.6, 1.4), -1, 1); a = (p + 1) * np.pi / 4; x[:, 0] += w * np.cos(a); x[:, 1] += w * np.sin(a)
    at = int((.0045 + .004 * (1 - vel) + (.003 if m < 50 else 0)) * SR); x[:at] *= (.5 - .5 * np.cos(np.pi * np.arange(at) / at))[:, None]
    k = int(.12 * SR); th = nz(r, k, 90, 420) * np.exp(-np.arange(k) / (.016 * SR)) * .040 + nz(r, k, 500, 1900) * np.exp(-np.arange(k) / (.007 * SR)) * .014      # felt + key bed
    x[:k] += (edges(th, .003, .03) * (.5 + vel))[:, None]
    rel = np.clip((t - dur) / .35, 0, 1); x *= np.exp(-6 * rel)[:, None] * (1 - rel)[:, None] ** .5; return x * vel ** .9 * (1. if m > 50 else .9)
def strings(m, L, seed, att, rel):
    """four slightly different bowed players per voice, very dark"""
    r = rng(seed, m, 2); n = int((L + rel) * SR); t = np.arange(n) / SR; f0 = mtof(m); x = np.zeros((n, 2))
    for j in range(4):
        vib = 2 ** ((r.normal(0, 4.) + 5 * np.sin(2 * np.pi * r.uniform(4.6, 5.5) * t + r.uniform(0, 6)) * np.clip(t / 1.2 - .3, 0, 1) + 3 * slow(r, n, 1.5, -1, 1)) / 1200); ph = 2 * np.pi * np.cumsum(f0 * vib) / SR + r.uniform(0, 6); y = np.zeros(n)
        for h in range(1, 16):
            if f0 * h > 2600: break
            fr = f0 * h; y += np.sin(ph * h + r.uniform(0, 6)) / h * np.exp(-fr / 750) * (1 + .5 * np.exp(-((fr - 480) / 160) ** 2))
        y = y * slow(r, n, 3, .8, 1.1) + nz(r, n, 300, 1800) * .012; a = (np.clip(-.75 + .5 * j + r.uniform(-.1, .1), -1, 1) + 1) * np.pi / 4; x += np.stack([y * np.cos(a), y * np.sin(a)], 1)
    u = np.clip(t / att, 0, 1); v = np.clip((L + rel - t) / rel, 0, 1); return x * (np.sin(np.pi / 2 * u) ** 2 * np.sin(np.pi / 2 * v) ** 2)[:, None] * .25

A0 = next(s['start'] for s in SH if s['start'] > C[0]['start'] and s['set'] != 'C'); J = cue['june']; R0, DE = cue['son'], cue['dec']
rd = cue.get('read', glow[0]['start'] if glow else (A0 + J) / 2); aft = [s for s in SH if s['start'] > DE]; CT = aft[0]['start'] if aft else DE + 2.7; FIN = aft[1]['start'] if len(aft) > 1 else DUR - 2.9
# (from, to, beats, piano notes [beat, note, velocity], strings [beat, beats, notes, level])
# Motif: F#-C#-B falls while the voice is missing; from the son's line the same C# rises to D.
MUSIC = [
 (0., A0, 8, [(.06, 'F#4', .50), (1, 'B2', .36), (1.5, 'F#3', .28), (2, 'C#5', .47), (2.5, 'D4', .26), (3, 'B4', .40), (4, 'G2', .38), (4.5, 'D3', .27), (5, 'A4', .44), (5.5, 'B3', .25), (6.5, 'F#4', .36), (7.25, 'E4', .29)],
  [(.6, 3.6, ['B2', 'F#3'], .55), (4, 4.2, ['G2', 'D3', 'B3'], .62)]),
 (A0, rd, 8, [(0, 'E2', .36), (0.02, 'F#4', .46), (.75, 'B3', .27), (1.5, 'G4', .34), (2, 'E3', .24), (2.5, 'B4', .46), (4, 'A2', .43), (4.03, 'E4', .40), (4.75, 'B3', .33), (5.5, 'C#5', .52), (6.5, 'A4', .43), (7.25, 'E4', .34)],
  [(0, 4, ['E2', 'B2', 'G3'], .66), (4, 4.1, ['A2', 'E3', 'B3'], .85)]),
 (rd, J, 4, [(0, 'G2', .36), (.03, 'B4', .40), (.6, 'D3', .24), (1.2, 'A4', .34), (2, 'F#2', .33), (2.3, 'C#4', .25), (2.8, 'F#4', .31)], [(0, 2, ['G2', 'D3', 'B3'], .60), (2, 1.6, ['F#2', 'C#3', 'B3'], .52)]),
 (R0, DE, 3, [(0, 'D2', .46), (.04, 'F#4', .56), (.10, 'A3', .34), (.5, 'A2', .33), (1, 'C#5', .52), (1.5, 'F#3', .32), (1.75, 'D5', .62), (2.4, 'A4', .40)], [(-1.0, 4.1, ['D2', 'A2', 'F#3', 'A3'], .78)]),
 (DE, CT, 4, [(0, 'G2', .52), (.04, 'B4', .60), (.4, 'D3', .38), (.75, 'B3', .36), (1, 'A4', .47), (1.5, 'D4', .36), (2, 'A2', .52), (2.03, 'C#5', .60), (2.4, 'E3', .38), (2.75, 'C#4', .37), (3, 'E5', .60), (3.5, 'A3', .34)],
  [(0, 2.1, ['G2', 'D3', 'B3', 'D4'], 1.05), (2, 2.1, ['A2', 'E3', 'C#4', 'E4'], 1.15)]),
 (CT, FIN, 4, [(0, 'B2', .47), (.04, 'D5', .56), (.5, 'F#3', .34), (1, 'A4', .43), (1.5, 'D4', .32), (2, 'G2', .44), (2.03, 'B4', .46), (2.5, 'D3', .30), (3, 'A2', .40), (3.04, 'E4', .38), (3.5, 'C#4', .29)],
  [(0, 2.1, ['B2', 'F#3', 'D4'], .95), (2, 1.1, ['G2', 'D3', 'B3'], .88), (3, 1.1, ['A2', 'E3', 'C#4'], .84)]),
 (FIN, DUR, 4, [(0, 'D2', .50), (.05, 'A2', .36), (.10, 'F#3', .37), (.15, 'A3', .33), (.21, 'D4', .40), (.28, 'F#4', .53), (1.15, 'A4', .36), (1.9, 'D5', .33)], [(0, 3.2, ['D2', 'A2', 'F#3', 'D4'], .80)])]
pno, stg = bus(), bus(); H = rng(2026)
for q, (a, z, nb, P, T) in enumerate(MUSIC):
    bt = (z - a) / nb; stop = J if a < J else DUR + 1.5
    for k, (b, nt, v) in enumerate(P):
        t = a + b * bt + (np.clip(H.normal(0, .011), -.022, .022) if b >= .5 else 0) + (.05 if q == 0 and k == 0 else 0); m = midi(nt); v = np.clip(v * H.normal(1, .06), .15, .8)
        d = min(stop + .02, a + (4 if b % 8 < 4 and m < 60 and nb == 8 else nb + .6) * bt + (1.2 if m >= 60 else .35)) - t + H.uniform(0, .05)
        add(pno, piano(m, v, max(d, .25), q * 100 + k), t)
    for b, L, V_, g in T:
        t = a + b * bt; e = min(t + L * bt, stop - .5 if a < J else 99); at = 1.0 if t > 1 else 1.4
        for m in map(midi, V_): add(stg, strings(m, max(e - t, .5), q * 10 + b, at, .75), t, g * (1.15 if m < 48 else .8))
stg = filt(stg, 45, 1500)
SYM, STR, HALL = .16, .42, .36            # RMS relative to the piano / to the dry music
# sympathetic strings: with the pedal down the undamped strings of D major answer very quietly
def sympathetic():
    n = int(2.8 * SR); r = rng(61); t = np.arange(n) / SR; h = np.zeros((n, 2))
    for m in [38, 42, 45, 47, 50, 52, 54, 55, 57, 59, 62, 64, 66, 69, 71, 74]:
        for k in (1, 2, 3):
            for c in range(2): h[:, c] += np.sin(2 * np.pi * mtof(m) * k * 2 ** (r.normal(0, 2.) / 1200) * t + r.uniform(0, 6.28)) * np.exp(-t / (.9 / k ** .5)) / k
    h *= (1 - np.exp(-t / .02))[:, None]; return edges(h, .002, .3) / np.sqrt((h ** 2).sum() / 2)
hall = ir(rng(71), 2.3, 3.0, .020, 150, 2400); small = ir(rng(72), .42, .6, .003, 180, 3800, 12)
def wow(x):
    """tape-like drift, about +-2 cents"""
    n = len(x); t = np.arange(n); d = (slow(rng(81), n, .8, 0, 1) * .00055 + .00008 * np.sin(2 * np.pi * 5.1 * t / SR)) * SR; i = np.clip(t - d, 0, n - 1); return np.stack([np.interp(i, t, x[:, c]) for c in range(2)], 1)
pno = filt(wow(pno), None, 4200, 2); sy = conv(pno, sympathetic()); mus = pno + SYM * sy / (sy.std() + 1e-9) * pno.std()
def narrow(x, w): m, s = x.mean(1), (x[:, 0] - x[:, 1]) / 2 * w; return np.stack([m + s, m - s], 1)
rv = lambda x: x.std() + 1e-9
print(f'raw music rms: piano {rv(pno):.4f} strings {rv(stg):.4f}')
mus = mus - .32 * filt(mus, None, 130, 1); stg *= STR * rv(mus) / rv(stg); mus = mus + stg; h = conv(filt(mus, 160), hall); mus = narrow(mus + HALL * h * rv(mus) / rv(h), .55)      # relative levels, still fine on a mono phone speaker
# after the June cut the hall tail is hurried out; nothing of the music is left under the clock
t = np.arange(N + PAD) / SR; gm = np.ones(N + PAD); k = (t > J - .10) & (t < R0 - 1.6); gm[k] = np.exp(-(t[k] - J + .10) / .28); mus *= gm[:, None]
sw = 1 + .22 * np.clip((t - DE) / 1.6, 0, 1) - .30 * np.clip((t - CT) / 1.2, 0, 1); mus *= sw[:, None]

# ================= mix =================
G = dict(pen=.27, flip=.80, clock=.085, steps=.46, cars=.21, chime=.52, ring=.44, pickup=.70, amb=.95)
G.update(S.get('sound_mix', {})); wet = dict(pen=.10, flip=.16, clock=.45, ring=.22, pickup=.18, chime=.10)
jw = window([[J, C[1]['e']]], .3, .2); t_ = 1 + .75 * jw; fx['clock'] *= t_[:, None]                    # the clock is the only thing left in June
for k in fx: stem[k] = G[k] * (fx[k] + (wet[k] * conv(fx[k], small) if k in wet else 0))
MG = S.get('sound_mix', {}).get('music', 1.0) * .125 / np.sqrt(np.mean(mus[int(DE * SR):int(CT * SR)] ** 2)); stem['music'] = mus * MG
mix = sum(stem.values())[:N]
mix = filt(mix, 32)
fo = int(.65 * SR); mix[-fo:] *= (np.cos(np.linspace(0, np.pi / 2, fo)) ** 1.5)[:, None]; mix[:48] *= np.linspace(0, 1, 48)[:, None]
def limit(x, ceil):
    """look-ahead limiter on the 4x oversampled peak"""
    u = np.abs(signal.resample_poly(x, 4, 1, axis=0)).max(1); u = u[:len(x) * 4].reshape(-1, 4).max(1); g = np.minimum(1, ceil / np.maximum(u, 1e-9)); w = int(.006 * SR) | 1
    g = minimum_filter1d(g, 2 * w + 1); r = np.empty_like(g); c = np.exp(-1 / (.12 * SR)); y = 1.
    for i, v in enumerate(g): y = v if v < y else 1 - (1 - y) * c if 1 - (1 - y) * c < v else v; r[i] = y
    h = np.hanning(w + 2)[1:-1]; r = np.convolve(np.pad(r, w // 2, 'edge'), h / h.sum(), 'valid'); return x * r[:, None], r
def write(p, x): q = rng(1); d = q.random(x.shape) - q.random(x.shape); wavfile.write(p, SR, np.clip(np.round(x * 32767 + d), -32768, 32767).astype(np.int16))
def measure(p):
    e = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', p, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr; e = e[e.rindex('Summary'):]
    return float(re.search(r'I:\s+(-?[\d.]+) LUFS', e)[1]), float(re.search(r'Peak:\s+(-?[\d.]+)', e)[1]), float(re.search(r'LRA:\s+([\d.]+)', e)[1])
gain = .16 / np.sqrt(np.mean(mix ** 2)); 
for _ in range(5):
    y, gr = limit(mix * gain, db(-1.4)); write(OUT, y); I, TP, LRA = measure(OUT)
    if abs(I + 14) < .11: break
    gain *= db(np.clip(-14 - I, -6, 6) * 1.05)
print(f'{OUT}: {len(y) / SR:.3f} s, I {I} LUFS, TP {TP} dBTP, LRA {LRA}, deepest limiting {20 * np.log10(gr.min()):.1f} dB, >1 dB for {100 * np.mean(gr < db(-1)):.1f} % of time')
print('cues', {k: round(v, 2) for k, v in cue.items() if v is not None})
if STEMS:
    os.makedirs(STEMS, exist_ok=True); np.savez(os.path.join(STEMS, 'stems.npz'), gr=gr.astype(np.float32), **{k: (v[:N] * gain).astype(np.float32) for k, v in stem.items()})
