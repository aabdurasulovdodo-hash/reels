#!/usr/bin/env python3
"""Ovozli video uchun musiqa + effekt + ovoz (hammasi o'zimizniki).  python3 sound_ovozli.py script.json voice.wav out.wav
Asboblar sound_pul_keldi.py dan olinadi. script.json da "voice": {"p1": [[t0, t1], ...]} bo'lsin. Musiqa ovozdan ~10 dB past, gap paytida yana biroz pasayadi."""
import sys, os, json
SCRIPT, VOICE, OUT = sys.argv[1:4]; HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'sound_pul_keldi.py')).read(); cut = lambda a, b: src[src.index(a):src.index(b)]
import numpy as np, subprocess, re
from scipy import signal
from scipy.io import wavfile
from scipy.ndimage import minimum_filter1d
SR = 48000; S = json.load(open(SCRIPT)); DUR = float(S['duration']); N = int(round(DUR * SR)); PAD = SR * 4; SH = S['shots']
for i, s in enumerate(SH): s['e'] = s.get('end', SH[i + 1]['start'] if i + 1 < len(SH) else DUR)
exec(cut('# ---------- helpers', '# ---------- cues')); exec(cut('# ================= effects', 'stem = {}; last')); exec(cut('# ---------- ambiences', "fx['amb'] = ")); exec(cut('def mtof', 'A0 = next')); exec(cut('def limit', 'gain = .16'))
if '--sirli' in sys.argv: exec(open(os.path.join(HERE, 'sound_sirli.py')).read()); sys.exit()   # MANZIL 2-5: sirli muhit, musiqa yo'q
inside = spans(lambda s: s['set'] != 'B'); WI, WO = window(inside), window(spans(lambda s: s['set'] == 'B'))
fx = bus()
for q, s in enumerate(SH):
    a = s['start']
    if s['set'] == 'B':
        c = bus()
        for tc in s.get('cars', []): add(c, car(tc, 1, q), a + tc - 2.8, .10)
        fx += c * WO[:, None]
        if not s.get('still'):
            for k in range(20):
                t = a + k * .56 - s.get('phase', 0.) % .56
                if a < t < s['e'] - .1: add(fx, step(k, q), t, .22, .1 * (-1) ** k)
    if s['set'] == 'D' and s.get('tracks', {}).get('ring', 1):
        k = 0
        while a + 1.5 * k < s['e'] - .05:
            tone, buz = ringtone(min(1.05, s['e'] - a - 1.5 * k), k); add(fx, tone, a + 1.5 * k, .13); add(fx, buz, a + 1.5 * k, .13); k += 1
        add(fx, pickup(), s['e'] + .02, .3)
    if s['set'] == 'G' and s.get('hand_back'):   # quti dasturxon ustida suriladi
        n = int(1.5 * SR); x = nz(rng(5, q), n, 300, 2200) * np.sin(np.pi * np.arange(n) / n) ** 1.5 * .02; add(fx, x, a + .65, 1., .1)
def tone(f, L, a=.004, d=.08): n = int(L * SR); t = np.arange(n) / SR; return edges(np.sin(2 * np.pi * f * t) * np.exp(-t / d), a, .02)
for t, k, g in S.get('sfx', []):   # [vaqt, tur, balandlik]
    if k == 'ring': x, b = ringtone(.85, 1); add(fx, x, t, g); add(fx, b, t, g)
    if k == 'tap': add(fx, tone(1900, .06, .001, .008) * .5 + tone(320, .06, .001, .015), t, g * .5)
    if k == 'pop': add(fx, tone(620, .14, .003, .03) + tone(930, .14, .003, .04) * .6, t, g)
    if k == 'dial': [add(fx, edges(np.sin(2 * np.pi * 425 * np.arange(int(.8 * SR)) / SR), .02, .04), t + 1.6 * j, g * .5) for j in range(1)]
    if k == 'hit': n = int(1.4 * SR); q = np.arange(n) / SR; add(fx, edges(np.sin(2 * np.pi * (46 * q + 6 * (1 - np.exp(-q / .05)))) * np.exp(-q / .35) + nz(rng(6, t), n, 90, 700) * np.exp(-q / .12) * .25, .003, .1), t, g)
    if k == 'jingle':   # keys
        for j, (dt, f) in enumerate(((0, 3900), (.05, 5200), (.11, 4400), (.19, 6100), (.24, 4700))): n = int(.5 * SR); add(fx, edges(modes((f, f * 1.51, f * 2.27), (.09, .06, .04), (.5, .3, .2), n), .001, .05), t + dt, g * (1 - .13 * j), .2)
    if k == 'rise': n = int(1.6 * SR); add(fx, nz(rng(9, t), n, 120, 900) * (np.arange(n) / n) ** 3, t - 1.6, g)
    if k == 'tick': [add(fx, tone(f_, .05, .001, .006) + tone(f_ * .43, .05, .001, .010), t + .36 * j, g * (1. if j % 2 == 0 else .7)) for j, f_ in enumerate((1500, 1150) * 3)]   # turn signal
    if k == 'chime': add(fx, chime(), t, g)
fx += ambience() * .8
car_in = spans(lambda s: s['set'] == 'T')
if car_in:   # inside the taxi: engine, tyres, a lamp post swishing past
    M_ = N + PAD; q = np.arange(M_) / SR; w4 = window(car_in, .2, .2); e = np.sin(2 * np.pi * 41 * q + 2.2 * slow(rng(81), M_, .5, -1, 1)) * .010 + np.sin(2 * np.pi * 82 * q + 3 * slow(rng(82), M_, .6, -1, 1)) * .005
    for c in range(2): fx[:, c] += w4 * (e + nz(rng(83 + c), M_, 45, 210, 1) * .016 + nz(rng(85 + c), M_, 300, 1100, 1) * .0045 * slow(rng(87), M_, .8, .6, 1.2))
    for t0 in np.arange(.94, DUR, 2.35): n = int(1.1 * SR); add(fx, nz(rng(88, t0), n, 250, 1500) * np.hanning(n) ** 2 * .012, t0 - .55, 1., .35)
# ---- musiqa: D major; savol paytida siyrak, "ovozingni kutardim" dan keyin iliqroq
v = S['voice']; mu = S.get('music')   # {'stop', 'back', 'warm'}: birinchi qism sirli (minor), keyin iliq
warm, stop, back = (mu['warm'], mu['stop'], mu['back']) if mu else (v['p11'][2][0], v['p6'][0][0] - .1, v['p8'][0][0] - .3)
CH = [('B2', 'F#3', 'D4', 'F#4', 'C#5'), ('G2', 'D3', 'B3', 'D4', 'B4'), ('D2', 'A2', 'F#3', 'D4', 'A4'), ('A2', 'E3', 'C#4', 'E4', 'B4')]
WC = [('G2', 'D3', 'B3', 'G4', 'B4'), ('A2', 'E3', 'C#4', 'A4', 'C#5'), ('B2', 'F#3', 'D4', 'F#4', 'D5'), ('D2', 'A2', 'F#3', 'F#4', 'A4')]
def run(a, z, chords, bar, vel, last=False):
    n = max(1, round((z - a) / bar)); bar = (z - a) / n
    for k in range(n):
        c = chords[(k + (4 - n % 4) % 4 if last else k) % 4]; t = a + k * bar
        for j, (b, m, u) in enumerate(((0, 0, .8), (.03, 4, 1.), (.25, 1, .55), (.5, 3, .75), (.75, 2, .5))): add(P, piano(midi(c[m]), vel * u, min(bar * 1.3, z + .5 - t - b * bar), k * 10 + j), t + b * bar)
        for m in c[:3]: add(Q, strings(midi(m), bar, k * 7 + int(a), .8, .8), t, .8)
DARK = [('B2', 'F#3', 'D4', 'F#4', 'B4'), ('G2', 'D3', 'B3', 'D4', 'F#4'), ('E2', 'B2', 'G3', 'B3', 'E4'), ('F#2', 'C#3', 'A#3', 'C#4', 'F#4')]
if mu and mu.get('dark'): CH = WC = DARK
P, Q = bus(), bus(); run(.03, stop, [('B2', 'F#3', 'D4', 'F#4', 'B4'), ('G2', 'D3', 'B3', 'D4', 'F#4'), ('E2', 'B2', 'G3', 'B3', 'F#4'), ('F#2', 'C#3', 'A3', 'C#4', 'F#4')] if mu else CH, 2.0 if mu else 2.5, .42); run(back, warm, CH, 2.6, .40); run(warm, DUR - .6, WC, 2.3, .55, True)
P = filt(P, None, 4200); Q = filt(Q, 60, 1500); rv = lambda x: x.std() + 1e-9; m = P + Q * .5 * rv(P) / rv(Q); h = conv(filt(m, 160), ir(rng(71), 2.3, 3., .02, 150, 2400)); m = (m + .33 * h * rv(m) / rv(h))[:N]; m -= .4 * filt(m, None, 110, 1)
vo = wavfile.read(VOICE)[1].astype(float) / 32768; vo = np.pad(vo, (0, max(0, N - len(vo))))[:N]
def lufs(x): write('/tmp/_m.wav', x * .5); return measure('/tmp/_m.wav')[0] + 6.02
vo = np.stack([vo, vo], 1) * db(-17 - lufs(np.stack([vo, vo], 1))); m = m * db(-26.0 - lufs(m)); f = fx[:N]
act = np.zeros(N)
for seg in v.values():
    for a, b in seg: act[int(a * SR):int(b * SR)] = 1
w = int(.35 * SR); act = np.convolve(act, np.hanning(w) / np.hanning(w).sum(), 'same'); m *= db(-3.0 * act)[:, None]; f = f * db(-4.0 * act)[:, None]
print('ovoz', lufs(vo), 'musiqa', lufs(m), 'effekt', lufs(f)); print('gap paytida ovoz/musiqa farqi, dB:', round(20 * np.log10(vo[act > .9].std() / m[act > .9].std()), 1), ' effekt bilan:', round(20 * np.log10(vo[act > .9].std() / (m + f)[act > .9].std()), 1))
mix = vo + m + f; fo = int(.5 * SR); mix[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 1.5; g = 1.
for _ in range(6):
    y, gr = limit(mix * g, db(-1.8)); write(OUT, y); I, TP, LRA = measure(OUT)
    if abs(I + 16) < .1: break
    g *= db(-16 - I)
print(OUT, 'LUFS', I, 'TP', TP, 'LRA', LRA, 'limiter max', round(20 * np.log10(gr.min()), 1), 'dB')
