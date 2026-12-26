"""'sirli' sound (MANZIL parts 2-5): atmosphere instead of a melody. Not run directly: `sound_ovozli.py script.json voice.wav out.wav --sirli` executes it after its helpers.
script.json "sirli": {"drone": [[t, dB]...], "swell": [[t0, t1, dB]...], "heart": [[t0, t1, bpm0, bpm1, dB]...], "hits": [{"rise": [a, b], "hit": t, "g": dB}], "hum": [[t, dB]...], "piano": [[t, note, vel, len]...]}
Levels are dB relative to each layer's normal level. Before every hit the whole bed fades out (true silence from rise end + .03 s to the hit). During each phrase the bed is held >= GAP dB below the voice."""
from scipy.signal import fftconvolve
SI = S['sirli']; v = S['voice']; M_ = N + PAD; tq = np.arange(M_) / SR; GAP = 16.5
def curve(p, lo=-90.):
    if not p: return np.zeros(M_)
    x = np.array(p, float); i = np.clip(np.searchsorted(x[:, 0], tq, 'right') - 1, 0, len(x) - 1); j = np.minimum(i + 1, len(x) - 1); u = np.clip((tq - x[i, 0]) / np.maximum(x[j, 0] - x[i, 0], 1e-6), 0, 1); u = u * u * (3 - 2 * u); y = db(x[:, 1]); return y[i] * (1 - u) + y[j] * u
def unit(x): return x / (np.sqrt(np.mean(x[:N] ** 2)) + 1e-12)
def st(x, w=.3): return np.stack([x, x], 1) if x.ndim == 1 else x
# --- car interior hum: engine partials (some at 120-250 Hz for phones), soft tyre noise, slow wander
inside = window(spans(lambda s: s['set'] in 'TK'), .5, .5) if any(s['set'] in 'TK' for s in SH) else np.zeros(M_)
hum = np.zeros((M_, 2)); w1 = 3 * slow(rng(81), M_, .4, -1, 1)
e = sum(g * np.sin(2 * np.pi * f * tq + k * w1) for k, (f, g) in enumerate(((41, .8), (82, .7), (123, .5), (164, .28), (205, .12)), 1))
for c in range(2): hum[:, c] = e * .55 + nz(rng(83 + c), M_, 50, 240, 1) * .9 + nz(rng(85 + c), M_, 260, 700, 1) * .28 * slow(rng(87), M_, .5, .5, 1.2)
hum = unit(hum) * db(-46) * inside[:, None] * curve(SI.get('hum', [[0, 0]]))[:, None]
# --- low drone: D-A with a slow half-tone shadow; every partial breathes on its own
dr = np.zeros((M_, 2))
for k, (f, g) in enumerate(((36.7, .6), (55., .8), (73.4, 1.), (77.8, .35), (110., .75), (146.8, .55), (155.6, .22), (220., .30), (293.7, .10))):
    r = rng(300 + k)
    for c in range(2): dr[:, c] += g * slow(r, M_, .16, .15, 1.) * np.sin(2 * np.pi * f * (1 + (c - .5) * .0016) * tq + 1.5 * slow(rng(330 + k), M_, .2, -1, 1) + r.uniform(0, 6))
dr = unit(filt(dr, 30, 420, 1)) * db(-41) * curve(SI.get('drone'))[:, None]
bed = hum + dr
# --- low strings that swell slowly and lean out before the end of the span
sw = bus()
for k, (a, b, g) in enumerate(SI.get('swell', [])):
    L = b - a; x = np.zeros((int((L + .7) * SR), 2))
    for j, (n_, q) in enumerate((('D2', 1.), ('A2', .8), ('D3', .65), ('D#3', .30), ('A3', .22))): y = strings(midi(n_), L, 500 + 10 * k + j, L * .85, .6); x[:len(y)] += q * y[:len(x)]
    x = filt(x, 60, 900, 1); u = np.arange(len(x)) / SR / L; x *= (.12 + .88 * np.clip(u, 0, 1) ** 1.6)[:, None]; add(sw, x / (np.abs(x).max() + 1e-9), a, db(-23 + g))
bed += sw
# --- muffled heartbeat
hb = bus()
def thump(f, d, g): n = int(.42 * SR); q = np.arange(n) / SR; return edges((np.sin(2 * np.pi * (f * q + 1.1 * (1 - np.exp(-q / .03)))) * np.exp(-q / d) + .45 * np.sin(2 * np.pi * 2.6 * f * q) * np.exp(-q / (d * .6))), .012, .1) * g
for a, b, p0, p1, g in SI.get('heart', []):
    t = a
    while t < b - .45:
        u = (t - a) / (b - a); env = np.sin(np.pi / 2 * min(1, .25 + u / .3, (b - t) / 1.1)) ** 2; add(hb, thump(54, .085, 1.), t, db(-23 + g) * env); add(hb, thump(63, .06, .65), t + .27 * 72 / (p0 + (p1 - p0) * u) , db(-23 + g) * env); t += 60 / (p0 + (p1 - p0) * u)
bed += hb
# --- real silence before each hit: the bed fades out over the end of the rise and comes back slowly after the hit
gate = np.ones(M_); HT = bus(); RS = bus()
for k, h_ in enumerate(SI.get('hits', [])):
    a, b = h_['rise']; t = h_['hit']; g = db(h_.get('g', 0)); f0 = b - min(.22, .7 * (b - a)); down = np.clip((tq - f0) / (b + .02 - f0), 0, 1); back = np.clip((tq - t - .05) / 1.6, 0, 1); gate *= 1 - np.where(tq < t + .05, .5 - .5 * np.cos(np.pi * down), .5 + .5 * np.cos(np.pi * back))
    n = int((b - a) * SR); u = np.arange(n) / n; x = (nz(rng(9, k), n, 110, 700) * .5 + np.sin(2 * np.pi * np.cumsum(90 + 90 * u) / SR) * .6) * u ** 1.5 * np.clip((1 - u) / .16, 0, 1) ** .8; add(RS, edges(x, .02, .02), a, .12 * g)
    n = int(1.7 * SR); q = np.arange(n) / SR; tail = h_.get('tail', .30)
    x = np.sin(2 * np.pi * (47 * q + 1.4 * (1 - np.exp(-q / .05)))) * np.exp(-q / (tail * 1.25)) + .75 * np.sin(2 * np.pi * (141 * q + 1.2 * (1 - np.exp(-q / .03)))) * np.exp(-q / (tail * .55)) + .45 * np.sin(2 * np.pi * 212 * q + .5) * np.exp(-q / (tail * .4)) + .22 * np.sin(2 * np.pi * 318 * q) * np.exp(-q / (tail * .28)) + nz(rng(6, k), n, 110, 420) * np.exp(-q / .07) * .30
    add(HT, edges(x, .009, .3), t, .20 * g)
rm = conv(HT, ir(rng(72), 1.1, 1.3, .015, 90, 1300)); HT += filt(rm, None, 500) * .22
# --- small real sounds, all dull (nothing sharp above ~1.5 kHz)
FX = bus(); IN = {}
def dull(f, d, L=.12, a=.003): n = int(L * SR); q = np.arange(n) / SR; return edges(np.sin(2 * np.pi * f * q) * np.exp(-q / d), a, .02)
def put(k, x, t, g, pan=0.): add(FX, filt(np.pad(x, (0, 2400)), None, 1700), t, g, pan)
for t, k, g in S.get('sfx', []):
    if k == 'tick':
        for j in range(6): put(k, dull(760 if j % 2 == 0 else 610, .008) + dull(240, .014) * .8, t + .42 * j, g * .75 * (1. if j % 2 == 0 else .75))
    if k == 'jingle':
        for j, (dt, f) in enumerate(((0, 1420), (.06, 1180), (.12, 1510), (.19, 1290))): put(k, dull(f, .022) + dull(f * .52, .02) * .7, t + dt, g * .8 * (1 - .15 * j), .2)
    if k == 'pop': put(k, dull(420, .03, .14) + dull(630, .025, .14) * .4, t, g * .7)
    if k == 'tap': put(k, dull(300, .016) + dull(900, .008) * .4, t, g * .45)
    if k == 'chime': put(k, dull(392, .16, .9, .008) + np.pad(dull(587, .16, .78, .008), (int(.12 * SR), 0)) * .7, t, g * .30)
    if k == 'dial':   # a call heard from the handset: soft, far away
        n = int(.85 * SR); q = np.arange(n) / SR; put(k, edges(np.sin(2 * np.pi * 425 * q) + .25 * np.sin(2 * np.pi * 212 * q), .05, .10), t, g)
    if k == 'brake':  # tyres dig into snow, weight goes forward; no squeal
        n = int(1.0 * SR); q = np.arange(n) / SR; put(k, edges(nz(rng(41), n, 130, 800) * np.exp(-q / .38) * (.7 + .3 * np.sin(2 * np.pi * 17 * q)) + .8 * np.sin(2 * np.pi * (70 * q - 14 * q * q)) * np.exp(-q / .3), .05, .3), t, g * .45)
    if k == 'lock':   # central locking: two dull clunks
        for j, dt in enumerate((0, .085)): put(k, dull(180, .022, .16) + dull(430, .012, .16) * .6 + dull(980, .006, .16) * .25, t + dt, g * (1 - .3 * j))
    if k == 'knock':
        for j in range(3): put(k, dull(150, .035, .2) + dull(330, .02, .2) * .6 + dull(720, .008, .2) * .2, t + .27 * j, g * (1 - .1 * j))
    if k == 'key':
        for j, f in enumerate((880, 640, 760)): put(k, dull(f, .012) + dull(f * .4, .02) * .8, t + .13 * j, g * .8)
    if k == 'door': n = int(.9 * SR); q = np.arange(n) / SR; put(k, edges(nz(rng(43), n, 90, 500) * np.exp(-((q - .25) / .2) ** 2) * .5 + np.sin(2 * np.pi * 95 * q) * np.exp(-((q - .5) / .06) ** 2), .05, .2), t, g)
if SI.get('piano'):
    P = bus()
    for k, (t, n_, vel, L) in enumerate(SI['piano']): add(P, piano(midi(n_), vel, L, 900 + k), t)
    P = filt(P, 60, 1500); FX += (P + .5 * conv(P, ir(rng(71), 2.0, 2.4, .02, 150, 1500))) * db(SI.get('piano_db', -14))
# --- voice and the 14 dB rule
def lufs(x): write('/tmp/_m.wav', x * .5); return measure('/tmp/_m.wav')[0] + 6.02
vo = wavfile.read(VOICE)[1].astype(float) / 32768; vo = np.pad(vo, (0, max(0, N - len(vo))))[:N]; vo = np.stack([vo, vo], 1) * db(-16.6 - lufs(np.stack([vo, vo], 1)))
back_ = filt((bed * gate[:, None] + HT + FX), 28, None)[:N]; back_ = filt(back_, None, 1500, 2)
back_[:int(.5 * SR)] *= (np.sin(np.pi / 2 * np.linspace(0, 1, int(.5 * SR))) ** 2)[:, None]
# drop the filter's slow leftovers inside the silences
for h_ in SI.get('hits', []): a, t = h_['rise'][1] + .02, h_['hit']; back_ *= (1 - np.interp(np.arange(N) / SR, [a - .02, a, t - .004, t + .001], [0, 1, 1, 0]))[:, None]
rms = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9); sl = lambda a, b: slice(int(a * SR), int(b * SR)); duck = np.zeros(N); PH = sorted((a, b, k) for k, q in v.items() for a, b in q)
for a, b, k in PH: duck = np.minimum(duck, np.interp(np.arange(N) / SR, [a - .30, a - .01, b + .01, b + .55], [0, 1, 1, 0]) * min(0, rms(vo[sl(a, b)]) - GAP - rms(back_[sl(a, b)])))
back_ *= db(duck)[:, None]
hp = int(.04 * SR); w = int(.2 * SR); ex = np.zeros(N // hp + 1); lvl = rms(vo[sl(PH[0][0], PH[-1][1])])   # quiet word endings too: at least 15 dB in every 0.2 s of speech
for a, b, k in PH:
    for i in range(int(a * SR), int(b * SR) - w + 1, hp):
        V_ = rms(vo[i:i + w])
        if V_ > lvl - 16: j = i // hp; ex[j:j + 6] = np.minimum(ex[j:j + 6], min(0, V_ - rms(back_[i:i + w]) - 15.))
ex = np.convolve(minimum_filter1d(ex, 11), np.hanning(13)[1:-1] / np.hanning(13).sum(), 'same'); back_ *= db(np.interp(np.arange(N) / hp, np.arange(len(ex)) + .5, ex))[:, None]; back_ += filt(RS, 60, 1200)[:N]; mix = vo + back_; fo = int(.6 * SR); mix[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 1.5; g = 1.
for _ in range(8):
    y, gr = limit(mix * g, db(-2.0)); write(OUT, y); I, TP, LRA = measure(OUT)
    if abs(I + 16) < .1: break
    g *= db(-16 - I)
# --- measurements
B = back_ * g; Vv = vo * g; print(f'MIX {I} LUFS, true peak {TP} dBTP, LRA {LRA}, limiter max {20 * np.log10(gr.min()):.1f} dB')
d = [(rms(Vv[sl(a, b)]) - rms(B[sl(a, b)]), k, a) for a, b, k in PH]; print('voice minus background per phrase, dB:', ' '.join(f'{k}:{x:.1f}' for x, k, _ in d), '| min %.1f' % min(d)[0])
w = int(.2 * SR); act = [i for a, b, _ in PH for i in range(int(a * SR), int(b * SR) - w, w)]; x = [(float(round(rms(Vv[i:i + w]) - rms(B[i:i + w]), 1)), round(i / SR, 1)) for i in act if rms(Vv[i:i + w]) > -30]; print('same in 0.2 s windows with voice: median %.1f, lowest (dB, second):' % np.median([q[0] for q in x]), sorted(x)[:5])
f, p = signal.welch(B.mean(1), SR, nperseg=8192); band = lambda a, b: 10 * np.log10(p[(f >= a) & (f < b)].sum() + 1e-20); tot = band(0, 24000); print('background spectrum, dB of total:', ' '.join(f'{a}-{b}Hz {band(a, b) - tot:.1f}' for a, b in ((20, 120), (120, 400), (400, 1500), (1500, 24000))))
vp = np.abs(Vv).max()
for h_ in SI.get('hits', []):
    a, b = h_['rise']; t = h_['hit']; X = B[sl(t, t + .35)].mean(1); F = np.abs(np.fft.rfft(X * np.hanning(len(X)))) ** 2; q = np.fft.rfftfreq(len(X), 1 / SR); print(f'hit {t:.2f}: rise {a:.2f}-{b:.2f} ({rms(B[sl(a, b)]):.1f} dB), silence {b + .02:.2f}-{t:.2f} ({rms((Vv + B)[sl(b + .02, t - .005)]):.0f} dB), hit rms {rms(X):.1f} dB, peak {20 * np.log10(np.abs(X).max()):.1f} dB (voice peak {20 * np.log10(vp):.1f}), share 120-400 Hz {100 * F[(q > 120) & (q < 400)].sum() / F.sum():.0f}%, covers words: {any(a_ < t + .12 and b_ > a for a_, b_, _ in PH)}')
E1 = [rms(B[sl(k * .5, k * .5 + .5)]) for k in range(int(DUR * 2))]; print('background level each 0.5 s:', ' '.join(f'{x:.0f}' for x in E1)); J_ = [(float(round(rms(B[i:i + 2400]) - rms(B[i - 2400:i]), 1)), round(i / SR, 2)) for i in range(2400, N - 2400, 2400) if rms(B[i:i + 2400]) > -34]; print('largest 50 ms level rises of the background (dB, second):', sorted(J_)[::-1][:6]); F_ = signal.sosfilt(signal.butter(4, 1500, 'high', fs=SR, output='sos'), B.mean(1)); print(f'background above 1.5 kHz: {rms(F_):.1f} dB rms, loudest 0.2 s {max(rms(F_[i:i + w]) for i in range(0, N - w, w)):.1f} dB (voice {lvl:.1f} dB)')
if '--stems' in sys.argv: write(OUT.replace('.wav', '_fon.wav'), B)
