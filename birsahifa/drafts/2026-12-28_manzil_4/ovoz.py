"""Ovozni kesadi, tozalaydi, tenglashtiradi va script.json yozadi.  python3 ovoz.py yozuv.wav(48k mono) ovoz_out.wav"""
import sys, json, os, numpy as np
from scipy.io import wavfile
from scipy import signal
SR = 48000; x = wavfile.read(sys.argv[1])[1].astype(float) / 32768
x = signal.sosfiltfilt(signal.butter(2, 75, 'high', fs=SR, output='sos'), x)
# (nom, boshi, oxiri, keyingi jimlik, balandlik)  soniya, 10_manzil_4.mp3 da; 43 s gacha birinchi, chalkash urinish. 45,56-47,10 (takror) va 57,28-58,16 (ikkinchi "Pech ustasiman") olinmadi.
P = [('p1', 49.34, 51.12, .15, 1), ('p2', 51.84, 52.26, .55, .75), ('p3', 53.42, 54.66, .65, .9), ('p4', 59.72, 60.86, .50, 1), ('p5', 61.38, 62.62, .45, 1), ('p6', 64.38, 65.32, .10, 1), ('p7', 65.62, 67.30, .45, 1), ('p8', 68.42, 69.68, .85, 1),
     ('p9', 74.86, 75.68, .40, 1), ('p10', 76.42, 77.20, .40, 1), ('p11', 78.16, 79.46, .70, 1), ('p12', 80.72, 81.46, .08, 1), ('p13', 81.80, 82.62, .45, 1), ('p14', 83.16, 84.04, .40, 1), ('p15', 84.48, 85.22, .10, 1), ('p16', 85.38, 86.64, .50, 1), ('p17', 87.32, 88.96, .65, 1),
     ('p18', 90.18, 90.98, .50, .85), ('p19', 91.58, 92.92, .70, 1), ('p20', 95.46, 96.48, .30, 1), ('p21', 96.82, 98.32, .50, 1), ('p22', 98.86, 99.74, .35, 1), ('p23', 99.86, 100.62, .35, 1), ('p24', 101.02, 101.90, 1.00, 1), ('p25', 103.76, 105.02, .50, .95)]
T0 = .08; END = 3.1; t = T0; out = np.zeros(SR * 60); T = {}
for n, a, b, g, lv in P:
    y = x[int(a * SR):int(b * SR)].copy(); f = int(.02 * SR); w = np.hanning(2 * f); y[:f] *= w[:f]; y[-f:] *= w[f:]
    e = np.sqrt(np.convolve(y * y, np.ones(960) / 960, 'same')); act = e > .1 * e.max(); y *= .1 * lv / np.sqrt(np.mean(y[act] ** 2))
    i = int(t * SR); out[i:i + len(y)] += y; T[n] = (t, t + b - a); t += b - a + g
VEND = t; DUR = round((VEND + END) * 30) / 30; out = out[:int(DUR * SR)]
e = np.abs(out); a1, r1 = np.exp(-1 / (.004 * SR)), np.exp(-1 / (.12 * SR)); env = np.empty_like(e); c = 0.   # yumshoq kompressor 3:1
for i, v in enumerate(e): c = max(v, a1 * c + (1 - a1) * v) if v > c else r1 * c + (1 - r1) * v; env[i] = c
th = .11; out *= (np.maximum(env, th) / th) ** (1 / 3 - 1); out += .12 * signal.sosfilt(signal.butter(2, [2500, 6000], 'band', fs=SR, output='sos'), out)
wavfile.write(sys.argv[2], SR, (out / np.abs(out).max() * .7 * 32767).astype(np.int16))
s_ = lambda n: T[n][0]; e_ = lambda n: T[n][1]
S = lambda n, d=-.05: s_(n) + d; YE = VEND + .30
R = lambda n, c, d=0.: round(s_(n) - c + d, 2); Z = lambda n, c, d=0.: round(e_(n) - c + d, 2); ph = lambda c, d=0.: round(c + d, 2)
mth = lambda c, *ns: [[0, 0]] * (s_(ns[0]) - c > .06) + [k for n in ns for k in ([R(n, c, -.05), 0], [R(n, c, .05), .8], [Z(n, c, -.10), .8], [Z(n, c), 0])]
c = lambda n, d=.25: s_(n) - d
c2, c3, c4, c5, c6, c7, c8, c9, c10, c11, c12, c13, c14, c15, c16, c17, c18, c19, c20 = c('p3', .20), c('p4', .30), c('p5', .20), c('p6', .20), c('p8', .22), c('p9', .30), c('p10', .20), c('p11', .22), c('p12', .35), c('p14', .20), c('p15', .22), c('p17', .25), c('p18', .32), c('p19', .25), c('p20', .35), c('p21', .16), c('p22', .30), c('p24', .22), c('p25', .55)
U = lambda **k: dict(set='T', soot=1, **k); HH = lambda **k: dict(set='H', **k); ST = dict(still=1, phase=.94)
shots = [
 U(frame='rear', start=0, xf=0, tracks=dict(eyes=1, lean=.45, mouth_u=mth(0, 'p1', 'p2'), push=[[0, .7], [2.8, 1.35]]), **ST),
 U(frame='driver', start=c2, xf=.08, tracks=dict(look=[[0, 1], [1.2, .8]], shock=1, push=[[0, .3], [1.9, 1.5]]), **ST),
 U(frame='lap', start=c3, xf=.10, tracks=dict(lamp=[[0, .35], [.5, 1]], push=[[0, .2], [1.6, 1.2]]), **ST),
 HH(frame='flue', what='brush', day=1, start=c4, xf=.12, tracks=dict(push=[[0, 0], [1.7, .6]])),
 HH(frame='flue', what='rag', day=1, start=c5, xf=.08, tracks=dict(put=[[0, 0], [R('p7', c5, .2), .25], [R('p7', c5, 1.25), 1]], push=[[0, .2], [3, .9]])),
 U(frame='rear', start=c6, xf=.12, tracks=dict(eyes=[[0, .8], [.5, .8], [1.3, .0]], bow=[[0, 0], [.6, 0], [1.5, 1]], lean=.3, mouth_u=mth(c6, 'p8'), push=[[0, .5], [2, 1.2]]), **ST),
 HH(frame='flue', what='shut', start=c7, xf=.12, phase=3, tracks=dict(push=[[0, 0], [1.4, 1]])),
 HH(frame='stove', start=c8, xf=.08, phase=2, tracks=dict(push=[[0, 0], [1.3, .9]])),
 HH(frame='yard', start=c9, xf=.10, phase=5, tracks=dict(push=[[0, .2], [2.2, 1.3]], hush=.45)),
 U(frame='rear', start=c10, xf=.12, tracks=dict(eyes=[[0, 0], [.7, 0], [1.4, .8]], bow=[[0, .9], [.8, .8], [1.6, 0]], lean=.3, mouth_u=mth(c10, 'p12', 'p13'), push=[[0, .3], [2.2, .9]]), **ST),
 U(frame='duo', start=c11, xf=.08, tracks=dict(near=.75, look=.6, shock=.8, push=[[0, .3], [1.4, .8]]), **ST),
 U(frame='key', who='usta', start=c12, xf=.10, glint=R('p16', c12, .5), tracks=dict(push=[[0, .2], [2.6, 1.0]]), **ST),
 U(frame='rear', start=c13, xf=.10, tracks=dict(eyes=1, lean=.6, mouth_u=mth(c13, 'p17'), push=[[0, .8], [2.2, 1.45]]), **ST),
 U(frame='driver', start=c14, xf=.10, tracks=dict(look=[[0, .9], [.6, .2]], shock=.9, down=.3, mouth=mth(c14, 'p18'), push=[[0, .8], [1.6, 1.5]]), **ST),
 U(frame='photo', start=c15, xf=.14, tracks=dict(push=[[0, 0], [2.3, 1.3]]), **ST),
 U(frame='pedal', gas=1, start=c16, xf=.05, phase=.40, press=R('p20', c16, .30)),
 dict(set='K', caller='tez', start=c17, xf=.08, phase=round(c17, 2), ui=[[0, 'call']], tracks=dict(push=[[0, .1], [2, .9]])),
 HH(frame='yard', start=c18, xf=.10, phase=9, tracks=dict(lights=[[0, 1], [1.2, .7], [2.6, .15]], push=[[0, .3], [R('p23', c18, -.1), .5], [R('p23', c18, .8), 2.0]])),
 HH(frame='door', start=c19, xf=.08, phase=1, knock=[R('p24', c19, .10), R('p24', c19, .37), R('p24', c19, .64)], tracks=dict(put=[[0, 1], [R('p24', c19, 1.0), 1], [R('p24', c19, 1.6), 0]], push=[[0, .2], [2, .7]])),
 HH(frame='yard', start=c20, end=DUR, xf=.25, phase=14, tracks=dict(push=[[0, .9], [4.6, 0]], hush=[[0, .1], [2.2, .7]]))]
for q in shots: q['start'] = round(q['start'], 3)
low = dict(y=1300, size=78, plate=True, color='white'); tx = lambda text, a, b, **k: dict(text=text, start=round(a, 2), end=round(b, 2), **{**low, **k})
texts = [
 tx('«Men bugun *o‘sha*\n*uyda* edim», dedi.', 0, c2, size=72, y=1385), tx('Yuragim\n*to‘xtab* qoldi.', c2 + .05, c3 - .02, size=84),
 tx('«Pech *ustasiman.*', c3 + .05, c4 - .02, size=84), tx('Mo‘risini\n*tozaladim.*', c4 + .05, c5 - .02, size=78, y=1380), tx('Ishlaganda ichiga *latta*\ntiqib qo‘ygan edim.', c5 + .05, c6 - .02, size=64, y=1400), tx('Olishni\n*UNUTIBMAN.»*', c6 + .05, c7 - .02, size=78, y=1380),
 tx('Mo‘ri *BERK.*', c7 + .05, c8 - .02, size=92, y=1450), tx('Pech *yoniq.*', c8 + .05, c9 - .02, size=92, y=1450), tx('*Is gazi* uyda\nqolyapti.', c9 + .05, c10 - .02, size=80, y=1375),
 tx('«Kechasi *esimga*\ntushdi.', c10 + .1, c11 - .02, size=76, y=1385), tx('Raqamlari *yo‘q.*', c11 + .05, c12 - .02, size=84), tx('*Kalit* esa menda\nqolib ketibdi.', c12 + .05, c13 - .02, size=80), tx('U yerda\n*ikkita BOLA* bor.»', c13 + .05, c14 - .02, size=76, y=1385),
 tx('«Bilaman», dedim.', c14 + .05, c15 - .02, size=80, y=1420), tx('«Ular *MENING*\nbolalarim.»', c15 + .05, c16 - .02, size=88),
 tx('*Gazni* bosdim.', c16 + .05, c17 - .02, size=92), tx('Yo‘lda *tez yordam*\nchaqirdik.', c17 + .05, c18 - .02, size=76, y=1385), tx('Uyga *yetdik.*', c18 + .05, S('p23') - .02, size=92, y=1420), tx('Chiroq *yoniq.*', S('p23'), c19 - .02, size=92, y=1420), tx('Eshikni *urdim.*', c19 + .05, c20 - .02, size=92),
 tx('Hech kim\n*OCHMADI.*', S('p25'), YE - .02, size=100), tx('*Davomi ertaga,* 20:25', YE + .55, DUR, y=1030, size=64)]
a = lambda n, d=0.: round(s_(n) + d, 2); z = lambda n, d=0.: round(e_(n) + d, 2)
badges = [dict(kind='sub', start=a('p14', -.1), end=a('p14', 1.75)), dict(kind='like', start=a('p21', 0), end=a('p21', 1.6))]
end = dict(start=round(YE + .15, 2), y=1270); pr = end['start'] + 1.05
sfx = [[a('p20', .28), 'brake', .05], [z('p21', .03), 'dial', .022], [a('p24', .10), 'knock', .10], [round(e_('p24') + .06, 2), 'knock', .13], [end['start'], 'pop', .3], [round(pr, 2), 'tap', .6], [round(pr + .08, 2), 'chime', .24], [badges[0]['start'], 'pop', .10], [badges[1]['start'], 'pop', .10]]
shots[18]['knock'] += [round(e_('p24') + .06 + .27 * j - c19, 2) for j in range(3)]; shots[18]['tracks']['put'] = [[0, 1], [round(c20 - c19 + .3, 2), 1]]
# «sirli» tovush: sound_sirli.py
h1, h2 = z('p8', .42), z('p25', .48)
sirli = dict(
 hum=[[0, -8], [c4 - .1, -9], [c4 + .2, -30], [c6, -30], [c6 + .4, -8], [c16, -6], [a('p20', .3), 2], [c18, 1], [c18 + .8, -20], [DUR, -30]],
 drone=[[0, 0], [c2, 1], [c3 + .3, -14], [c5, -8], [a('p8'), 1], [h1 + 1.5, 0], [a('p11'), 3], [z('p11', .3), 0], [c10 + .4, -24], [a('p15'), -18], [a('p17'), -4], [z('p17'), 0], [c15, -10], [z('p19', .2), -8], [a('p20', .4), 2], [z('p21'), 2], [z('p22'), -4], [z('p24', .5), -16], [a('p25'), -8], [YE + 1, 0], [DUR, -12]],
 swell=[[.1, z('p3', .2), 0], [a('p6'), z('p8', .1), 1], [a('p9'), z('p11', .2), 2], [a('p16'), z('p17', .15), 0], [a('p20'), z('p22', .1), 2]],
 heart=[[a('p9', -.1), z('p11', .3), 72, 82, 0], [a('p20', .2), z('p22', .1), 80, 85, 0]],
 hits=[dict(rise=[z('p8', .04), z('p8', .27)], hit=h1, g=-.5, tail=.26), dict(rise=[z('p25', .03), z('p25', .30)], hit=h2, g=-1.5, tail=.34)])
sc = dict(duration=DUR, fade_out=.2, part='4/5', sleeve=2.3, shots=shots, texts=texts, badges=badges, end_sub=end, sfx=sfx, voice={k: [[round(v[0], 2), round(v[1], 2)]] for k, v in T.items()}, sirli=sirli)
json.dump(sc, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'script.json'), 'w'), ensure_ascii=False, indent=1, default=float)
print('davomiylik', DUR, 'ovoz oxiri', VEND)
for q, r in zip(shots, shots[1:] + [dict(start=DUR)]): print(q['start'], round(r['start'] - q['start'], 2), q['set'], q.get('frame', ''), q.get('who', ''))
for q in texts: print(q['start'], round(q['end'] - q['start'], 2), q['text'].replace('\n', ' / '))
print(badges, end)
