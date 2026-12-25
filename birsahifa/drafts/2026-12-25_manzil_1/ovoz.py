"""Ovozni kesadi, tozalaydi, tenglashtiradi va script.json yozadi.  python3 ovoz.py yozuv.wav(48k mono) ovoz_out.wav"""
import sys, json, os, numpy as np
from scipy.io import wavfile
from scipy import signal
SR = 48000; x = wavfile.read(sys.argv[1])[1].astype(float) / 32768
x = signal.sosfiltfilt(signal.butter(2, 75, 'high', fs=SR, output='sos'), x)
# (nom, boshi, oxiri, keyingi jimlik, balandlik)  soniya, 10_manzil_1.mp3 da (= 10_manzil_HAMMASI.mp3 vaqti)
# 1,46-2,46 "Birinchi qism, Manzil" kesilgan; "Taksichiman" 3,80 da BOSHLANADI; 29,6 dagi birinchi "Tanimay..." adashish, 32,0 dagisi olingan.
P = [('p1', 3.70, 4.46, .30, 1), ('p2', 5.02, 5.92, .14, 1), ('p3', 6.24, 8.22, .50, 1), ('p4', 9.64, 10.46, .55, 1), ('p5', 11.86, 12.98, .95, 1), ('p6', 14.48, 15.44, .35, 1), ('p7', 15.94, 17.26, .70, 1), ('p8', 18.30, 19.16, .14, 1), ('p9', 19.48, 20.31, .42, 1),
     ('p10', 21.74, 22.96, .85, 1), ('p11', 25.10, 26.37, .16, 1), ('p12', 26.70, 27.12, .85, .8), ('p13', 31.95, 33.15, .22, 1), ('p14', 33.54, 33.95, 1.0, .8), ('p15', 37.07, 37.66, .30, .9), ('p16', 38.21, 39.72, 1.0, 1), ('p17', 40.61, 41.55, .55, 1), ('p18', 42.12, 43.17, .25, 1)]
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
c2, c3, c4, c5, c6, c7, c8, c9 = s_('p4') - .22, s_('p5') - .20, s_('p6') - .30, s_('p8') - .25, s_('p11') - .30, s_('p13') - .40, s_('p15') - .30, s_('p17') - .22
R = lambda n, c, d=0.: round(s_(n) - c + d, 2); Z = lambda n, c, d=0.: round(e_(n) - c + d, 2); ph = lambda c, d=0.: round(c + d, 2)
shots = [
 dict(set='T', frame='front', start=0, xf=0, phase=.55, tracks=dict(look=[[R('p3', 0, .2), 0], [R('p3', 0, .8), .85], [Z('p3', 0, -.1), .85], [Z('p3', 0, .4), .2]], eyes=[[0, 0], [R('p3', 0, .9), 0], [Z('p3', 0), .6]], push=[[0, 0], [c2, .3]])),
 dict(set='T', frame='rear', start=c2, xf=.1, phase=ph(c2, .3), tracks=dict(eyes=.7, lean=[[0, .1], [1.0, .5]], mouth_u=[[0, 0], [.14, 0], [.24, .8], [.95, .8], [1.05, 0]], push=.1)),
 dict(set='T', frame='driver', start=c3, xf=.08, phase=ph(c3, .4), tracks=dict(look=[[0, 0], [1.15, .0], [1.7, .75]], shock=[[.05, 0], [.40, 1]], push=[[0, 0], [2, .9]])),
 dict(set='T', frame='mirror', start=c4, xf=.1, phase=ph(c4, .2), tracks=dict(eyes=[[0, 0], [R('p7', c4, -.1), 0], [R('p7', c4, .5), 1]], push=[[0, 0], [3, .6]])),
 dict(set='T', frame='lap', start=c5, xf=.12, phase=ph(c5), tracks=dict(push=[[0, 0], [2.2, .3], [4.2, 1.1]])),
 dict(set='T', frame='driver', start=c6, xf=.1, phase=ph(c6, .1), tracks=dict(look=.9, shock=.25, mouth=[[R('p11', c6, -.05), 0], [R('p11', c6, .05), .7], [Z('p11', c6, -.05), .7], [Z('p11', c6, .05), 0]], push=.2)),
 dict(set='T', frame='rear', start=c7, xf=.1, phase=ph(c7, .5), tracks=dict(eyes=[[0, 1], [Z('p13', c7), 1], [Z('p13', c7, .7), 0]], lean=.35, mouth_u=[[R('p13', c7, -.05), 0], [R('p13', c7, .05), .8], [Z('p13', c7, -.1), .8], [Z('p13', c7), 0]], push=[[0, .5], [2.6, 1.3]])),
 dict(set='T', frame='key', who='usta', start=c8, xf=.12, phase=ph(c8), glint=R('p16', c8, 1.35), tracks=dict(rise=[[0, .30], [.55, .62], [R('p16', c8, .35), .66], [R('p16', c8, 1.0), 1]], push=[[0, 0], [3.4, .7]])),
 dict(set='T', frame='key', who='haydovchi', start=c9, xf=0, phase=ph(c9), glint=R('p18', c9, .45), tracks=dict(rise=1, push=[[0, .7], [3, 1.3]])),
 dict(set='T', frame='front', start=YE - .12, end=DUR, xf=.1, phase=ph(YE, .9), tracks=dict(look=1, shock=.9, eyes=1, lean=[[0, .2], [2.6, 1.]], dark=[[0, 0], [2.4, .45]], push=[[0, 0], [3, .4]]))]
for s in shots: s['start'] = round(s['start'], 3)
low = dict(y=1300, size=78, plate=True, color='white'); tx = lambda text, a, b, **k: dict(text=text, start=round(a, 2), end=round(b, 2), **{**low, **k})
texts = [
 tx('*Taksichiman.*', 0, S('p2'), size=92), tx('Yarim tunda', S('p2'), S('p3'), size=86), tx('mashinamga *notanish*\nodam o‘tirdi.', S('p3'), c2, size=68), tx('Manzilni aytdi.', c2, c3 + .1, size=84), tx('*MENING UYIM* edi.', c3 + .1, e_('p5') + .6, size=80),
 tx('Ko‘zguga qaradim.', c4 + .1, S('p7'), size=82), tx('Umrimda *ko‘rmaganman.*', S('p7'), c5 - .05, size=68), tx('Tizzasida\n*qora sumka.*', S('p8'), S('p10'), size=84), tx('Qo‘llari *titrayapti.*', S('p10'), e_('p10') + .5, size=82),
 tx('«Kimnikiga borasiz?»\ndedim.', S('p11'), c7 - .05, size=70), tx('*«Tanimaysiz»,* dedi.', S('p13'), e_('p14') + .55, size=82), tx('Keyin cho‘ntagidan', c8 + .1, s_('p16') + .62, size=78), tx('*kalit* chiqardi.', s_('p16') + .62, c9 - .10, size=92),
 tx('O‘sha kalitdan', S('p17'), S('p18'), size=86), tx('menda ham *BOR.*', S('p18'), YE - .02, size=86), tx('*Davomi ertaga,* 20:27', YE + .55, DUR, y=1030, size=64)]
badges = [dict(kind='sub', start=round(s_('p6') + .15, 2), end=round(s_('p6') + 2.2, 2)), dict(kind='like', start=round(s_('p9') + .35, 2), end=round(s_('p9') + 2.15, 2))]
a = lambda n, d=0.: round(s_(n) + d, 2); end = dict(start=round(YE + .15, 2), y=1270); pr = end['start'] + 1.05
sfx = [[a('p5', -.05), 'hit', .30], [a('p16', .55), 'jingle', .10], [a('p17', -.22), 'jingle', .13], [a('p18', .35), 'hit', .42], [end['start'], 'pop', .3], [round(pr, 2), 'tap', .6], [round(pr + .08, 2), 'chime', .24], [badges[0]['start'], 'pop', .12], [badges[1]['start'], 'pop', .12]]
sc = dict(duration=DUR, fade_out=.2, part='1/5', shots=shots, texts=texts, badges=badges, end_sub=end, sfx=sfx, voice={k: [[round(v[0], 2), round(v[1], 2)]] for k, v in T.items()}, music=dict(stop=a('p13', -.2), back=a('p15', -.5), warm=round(YE - .1, 2), dark=True))
json.dump(sc, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'script.json'), 'w'), ensure_ascii=False, indent=1, default=float)
print('davomiylik', DUR, 'ovoz oxiri', VEND)
for q, r in zip(shots, shots[1:] + [dict(start=DUR)]): print(q['start'], round(r['start'] - q['start'], 2), q['set'], q.get('frame', ''), q.get('who', ''))
for q in texts: print(q['start'], round(q['end'] - q['start'], 2), q['text'].replace('\n', ' / '))
print(badges, end)
