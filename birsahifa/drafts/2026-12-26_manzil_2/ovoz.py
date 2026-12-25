"""Ovozni kesadi, tozalaydi, tenglashtiradi va script.json yozadi.  python3 ovoz.py yozuv.wav(48k mono) ovoz_out.wav"""
import sys, json, os, numpy as np
from scipy.io import wavfile
from scipy import signal
SR = 48000; x = wavfile.read(sys.argv[1])[1].astype(float) / 32768
x = signal.sosfiltfilt(signal.butter(2, 75, 'high', fs=SR, output='sos'), x)
# (nom, boshi, oxiri, keyingi jimlik, balandlik)  soniya, 10_manzil_2.mp3 da; 2,13-2,78 "Ikkinchi qism, Kalit" kesilgan. Takror yo'q.
P = [('p1', 5.10, 6.55, .30, 1), ('p2', 7.46, 8.17, .16, 1), ('p3', 9.27, 10.85, .60, 1), ('p4', 12.58, 13.30, .10, 1), ('p5', 13.36, 15.11, .85, 1), ('p6', 19.19, 20.50, .20, 1), ('p7', 21.13, 21.62, .75, .8), ('p8', 24.57, 25.24, .22, 1), ('p9', 26.66, 27.14, .40, .8),
     ('p10', 29.11, 29.90, .10, 1), ('p11', 30.16, 31.10, .85, 1), ('p12', 33.88, 34.32, .10, 1), ('p13', 34.97, 36.55, .50, 1), ('p14', 37.52, 38.12, .22, 1), ('p15', 38.88, 40.11, .75, 1), ('p16', 42.21, 43.31, .75, 1), ('p17', 44.15, 44.80, .14, 1), ('p18', 45.32, 46.57, .85, 1),
     ('p19', 47.53, 48.69, .80, 1), ('p20', 49.97, 50.80, .10, 1), ('p21', 50.87, 52.45, .75, 1), ('p22', 55.16, 56.38, .70, 1), ('p23', 57.71, 59.72, .25, 1)]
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
mth = lambda c, *ns: [[0, 0]] + [k for n in ns for k in ([R(n, c, -.05), 0], [R(n, c, .05), .8], [Z(n, c, -.10), .8], [Z(n, c), 0])]
c2, c3, c4, c5, c6, c7, c8, c9, c10, c11, c12 = s_('p2') - .15, s_('p4') - .25, s_('p6') - .30, s_('p8') - .30, s_('p10') - .15, s_('p12') - .30, s_('p14') - .22, s_('p17') - .30, s_('p19') - .30, s_('p20') - .25, s_('p23') - .25
U = lambda **k: dict(set='T', **k)
shots = [
 U(frame='rear', start=0, xf=0, phase=.45, tracks=dict(eyes=[[0, .3], [.5, .3], [1.1, 1]], lean=.35, push=[[0, .5], [2, 1.2]])),
 U(frame='key', who='usta', start=c2, xf=.1, phase=ph(c2), glint=R('p3', c2, .5), tracks=dict(rise=[[0, .72], [.5, 1]], push=[[0, 0], [2.8, .8]])),
 U(frame='photo', start=c3, xf=.12, phase=ph(c3, .2), tracks=dict(push=[[0, 0], [3.4, .3]])),
 U(frame='driver', start=c4, xf=.1, phase=ph(c4), tracks=dict(look=[[0, .3], [.4, 1]], shock=.25, mouth=mth(c4, 'p6'), push=.3)),
 U(frame='rear', start=c5, xf=.1, phase=ph(c5, .5), tracks=dict(eyes=[[0, 1], [Z('p8', c5, .2), 1], [Z('p8', c5, .8), 0]], lean=.2, mouth_u=mth(c5, 'p8'), push=.2)),
 U(frame='mirror', start=c6, xf=.1, phase=ph(c6, .3), tracks=dict(eyes=[[0, 0], [.5, 0], [1.2, 1]], mouth_u=mth(c6, 'p10', 'p11'), push=[[0, 0], [2.6, .9]])),
 U(frame='driver', start=c7, xf=.1, phase=ph(c7, .2), tracks=dict(look=[[0, .9], [.9, .9], [1.6, 0]], shock=[[0, 1], [2.4, .5]], push=[[0, .4], [2.6, 1.2]])),
 U(frame='mirror', start=c8, xf=.1, phase=ph(c8, .1), tracks=dict(turn=[[R('p14', c8, .3), 0], [Z('p15', c8, .35), 1]], eyes=[[0, 0], [R('p16', c8, -.15), 0], [R('p16', c8, .25), 1]], push=[[0, 0], [R('p16', c8), .2], [R('p16', c8, 1.6), 1.2]])),
 U(frame='rear', start=c9, xf=.08, phase=ph(c9, .4), tracks=dict(eyes=1, lean=.45, mouth_u=mth(c9, 'p17', 'p18'), push=[[0, .5], [3, 1.2]])),
 U(frame='lap', cuff=1, start=c10, xf=.12, phase=ph(c10, .3), tracks=dict(push=[[0, .5], [2.2, 1.5]])),
 U(frame='duo', start=c11, xf=.12, phase=ph(c11, .3), tracks=dict(near=[[R('p21', c11, .1), 0], [Z('p21', c11, .1), 1]], look=[[0, 0], [Z('p21', c11, .1), 0], [Z('p21', c11, .5), .5]], shock=[[0, .2], [R('p21', c11, .6), .2], [Z('p21', c11, .2), .9]], mouth_u=mth(c11, 'p22'), push=[[0, 0], [5, 1.2]])),
 U(frame='rear', start=c12, xf=.1, phase=ph(c12, .5), tracks=dict(eyes=1, lean=.55, mouth_u=mth(c12, 'p23'), push=[[0, .5], [2.6, 1.4]])),
 U(frame='front', start=YE - .12, end=DUR, xf=.1, phase=ph(YE, .9), tracks=dict(look=1, shock=1, eyes=1, lean=.8, dark=[[0, 0], [2.4, .45]], push=[[0, 0], [3, .5]]))]
for s in shots: s['start'] = round(s['start'], 3)
low = dict(y=1300, size=78, plate=True, color='white'); tx = lambda text, a, b, **k: dict(text=text, start=round(a, 2), end=round(b, 2), **{**low, **k})
texts = [
 tx('Mashinamda\n*notanish odam.*', 0, c2, size=84), tx('Qo‘lida', c2 + .05, S('p3'), size=92), tx('*MENING uyimning*\nkaliti.', S('p3'), c3, size=80), tx('Uyda esa', c3 + .05, S('p5'), size=88), tx('xotinim va\n*ikki bolam.*', S('p5'), c4, size=86),
 tx('«Sizni kutishyaptimi?»\ndedim.', c4 + .1, c5 - .02, size=68), tx('*«Yo‘q»,* dedi.', S('p8'), c6, size=90), tx('«Hammasi', c6 + .05, S('p11'), size=88), tx('*UXLAB* yotibdi.»', S('p11'), c7 - .02, size=88),
 tx('Men uyim ekanini\n*aytmadim.*', S('p12'), c8, size=80), tx('Sekin *boshqa ko‘chaga*\nburildim.', c8 + .05, S('p16'), size=66), tx('U darrov *sezdi.*', S('p16'), c9 - .02, size=84),
 tx('«Bu yo‘l u yerga\n*BORMAYDI.*»', S('p17'), c10 - .02, size=82), tx('Jim ketdik.', S('p19'), c11 - .02, size=88), tx('Keyin u oldinga\n*egildi:*', S('p20'), S('p22'), size=80), tx('*«Tezroq haydang.*', S('p22'), c12, size=84), tx('Bir soatdan keyin\n*KECH bo‘ladi.»*', S('p23'), YE - .02, size=82),
 tx('*Davomi ertaga,* 20:27', YE + .55, DUR, y=1030, size=64)]
badges = [dict(kind='sub', start=round(s_('p12') + .2, 2), end=round(s_('p12') + 2.2, 2)), dict(kind='like', start=round(s_('p19') + .1, 2), end=round(s_('p19') + 1.9, 2))]
a = lambda n, d=0.: round(s_(n) + d, 2); end = dict(start=round(YE + .15, 2), y=1270); pr = end['start'] + 1.05
sfx = [[round(c2 + .1, 2), 'jingle', .14], [a('p3', .1), 'hit', .28], [a('p11', -.05), 'hit', .25], [a('p14', .1), 'tick', .16], [a('p16', -.05), 'hit', .34], [a('p22', -.2), 'rise', .3], [a('p23', 1.25), 'hit', .42], [end['start'], 'pop', .3], [round(pr, 2), 'tap', .6], [round(pr + .08, 2), 'chime', .24], [badges[0]['start'], 'pop', .12], [badges[1]['start'], 'pop', .12]]
sc = dict(duration=DUR, fade_out=.2, part='2/5', sleeve=2.3, shots=shots, texts=texts, badges=badges, end_sub=end, sfx=sfx, voice={k: [[round(v[0], 2), round(v[1], 2)]] for k, v in T.items()}, music=dict(stop=a('p16', -.2), back=a('p19', -.3), warm=round(YE - .1, 2), dark=True))
json.dump(sc, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'script.json'), 'w'), ensure_ascii=False, indent=1, default=float)
print('davomiylik', DUR, 'ovoz oxiri', VEND)
for q, r in zip(shots, shots[1:] + [dict(start=DUR)]): print(q['start'], round(r['start'] - q['start'], 2), q['set'], q.get('frame', ''), q.get('who', ''))
for q in texts: print(q['start'], round(q['end'] - q['start'], 2), q['text'].replace('\n', ' / '))
print(badges, end)
