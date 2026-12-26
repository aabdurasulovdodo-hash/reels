"""Ovozni kesadi, tozalaydi, tenglashtiradi va script.json yozadi.  python3 ovoz.py yozuv.wav(48k mono) ovoz_out.wav"""
import sys, json, os, numpy as np
from scipy.io import wavfile
from scipy import signal
SR = 48000; x = wavfile.read(sys.argv[1])[1].astype(float) / 32768
x = signal.sosfiltfilt(signal.butter(2, 75, 'high', fs=SR, output='sos'), x)
# (nom, boshi, oxiri, keyingi jimlik, balandlik)  soniya, 10_manzil_3.mp3 da; 1,98-2,58 "Uchinchi qism, Qora qo'llar" kesilgan. "Men, men bugun" duduqlanishi tabiiy, qoldi.
P = [('p1', 9.40, 10.06, .20, 1), ('p2', 11.12, 12.12, .55, 1), ('p3', 12.96, 13.76, .45, 1), ('p4', 14.72, 15.31, .12, .9), ('p5', 15.40, 16.52, .80, 1), ('p6', 18.42, 19.21, .08, 1), ('p7', 19.27, 20.77, .75, 1), ('p8', 21.86, 22.62, .75, 1), ('p9', 23.74, 24.26, .65, .85), ('p10', 25.14, 26.05, .65, 1), ('p11', 26.90, 28.25, .75, 1),
     ('p12', 33.22, 34.47, .60, 1), ('p13', 35.58, 36.77, .60, 1), ('p14', 37.82, 38.66, 1.00, .95), ('p15', 39.70, 40.67, .50, 1), ('p16', 41.58, 42.82, 1.00, 1), ('p17', 45.80, 46.76, 1.00, 1.1), ('p18', 47.66, 48.66, .80, .9), ('p19', 51.82, 52.42, .55, .85), ('p20', 53.30, 55.54, .50, 1)]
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
c2, c3, c4, c5, c6, c7, c8, c9, c10, c11, c12, c13, c14, c15, c16 = s_('p3') - .22, s_('p4') - .18, s_('p6') - .35, s_('p8') - .10, s_('p9') - .22, s_('p10') - .30, s_('p11') - .20, s_('p12') - .35, s_('p13') - .25, s_('p15') - .32, s_('p16') - .22, s_('p17') - .50, s_('p18') - .45, s_('p19') - .40, VEND
U = lambda **k: dict(set='T', **k); L = lambda **k: dict(set='K', **k); ST = dict(still=1, soot=1, phase=.94)
shots = [
 U(frame='duo', start=0, xf=0, phase=.45, tracks=dict(near=[[0, .75], [2.6, 1]], look=[[0, .2], [.9, .2], [1.4, .8]], shock=[[0, .3], [1.6, .8]], push=[[0, .5], [3, 1.5]])),
 U(frame='key', who='usta', start=c2, xf=.1, phase=ph(c2), glint=R('p3', c2, .3), tracks=dict(push=[[0, .3], [1.6, .9]])),
 U(frame='rear', start=c3, xf=.1, phase=ph(c3, .3), tracks=dict(eyes=[[0, .4], [.5, 1]], lean=[[0, .3], [1.8, .8]], push=[[0, .5], [2.6, 1.7]])),
 L(start=c4, xf=.12, phase=ph(c4), tap=[R('p7', c4, .35)], ui=[[0, 'call'], [round(c5 - c4 - .02, 2), 'miss']], tracks=dict(push=[[0, 0], [3, .5]])),
 L(start=c5, xf=0, phase=ph(c5), ui=[[0, 'miss']], tracks=dict(push=[[0, .5], [1.4, .8]])),
 U(frame='driver', start=c6, xf=.1, phase=ph(c6, .2), tracks=dict(look=[[0, 0], [.35, 0], [.75, 1]], shock=.55, push=[[0, .2], [1.4, .7]])),
 L(start=c7, xf=.08, phase=ph(c7), ui=[[0, 'call'], [R('p10', c7, .02), 'miss']], n=2, tracks=dict(push=[[0, .5], [1.6, 1.2]])),
 U(frame='driver', start=c8, xf=.1, phase=ph(c8, .2), tracks=dict(look=[[0, 0], [1.2, 0], [1.7, .9]], shock=[[0, .7], [1.6, 1]], down=.4, push=[[0, .5], [2, 1.3]])),
 U(frame='front', start=c9, xf=.1, phase=ph(0, .25), tracks=dict(look=.4, shock=.5, eyes=0, push=[[0, .2], [2, .8]])),
 U(frame='lap', hands=1, soot=1, start=c10, xf=.12, phase=ph(c10, .3), tracks=dict(lamp=[[0, .02], [R('p13', c10, .7), .10], [R('p14', c10, -.05), .55], [R('p14', c10, .5), 1], [R('p14', c10, 2.), .8]], push=[[0, .1], [R('p14', c10), .5], [R('p14', c10, 1.6), 1.5]])),
 U(frame='pedal', start=c11, xf=.06, phase=.40, press=Z('p15', c11, -.04), brake=Z('p15', c11, -.04)),
 U(frame='lock', start=c12, xf=.08, press=Z('p16', c12, .03), **ST),
 U(frame='driver', start=c13, xf=.08, tracks=dict(look=[[0, .2], [.08, .2], [.42, 1]], shock=1, mouth=mth(c13, 'p17'), dive=[[0, .7], [.6, 0]], push=[[0, .4], [.8, .7], [1.3, 1.7]]), **ST),
 U(frame='rear', start=c14, xf=.1, tracks=dict(eyes=[[0, 1], [R('p18', c14, .1), 1], [R('p18', c14, .9), .1]], bow=[[0, 0], [R('p18', c14, .1), 0], [R('p18', c14, 1.), 1]], lean=.2, push=[[0, .2], [2, .5]]), **ST),
 U(frame='rear', start=c15, xf=.25, tracks=dict(eyes=[[0, .1], [R('p20', c15, .1), .1], [R('p20', c15, .9), 1]], bow=[[0, 1], [R('p20', c15, -.3), 1], [R('p20', c15, .8), 0]], lean=.35, mouth_u=mth(c15, 'p19', 'p20'), push=[[0, .7], [3.6, 1.9]]), **ST),
 U(frame='front', start=c16, end=DUR, xf=.1, tracks=dict(look=1, shock=1, eyes=1, lean=.3, dark=[[0, 0], [2.4, .45]], push=[[0, 0], [3, .5]]), **ST)]
YE = VEND + .30
for s in shots: s['start'] = round(s['start'], 3)
low = dict(y=1300, size=78, plate=True, color='white'); tx = lambda text, a, b, **k: dict(text=text, start=round(a, 2), end=round(b, 2), **{**low, **k})
texts = [
 tx('Bu odam *uyimga*\nketyapti.', 0, c2, size=84), tx('*Kaliti* bor.', c2 + .04, c3 - .02, size=92), tx('Va u\n*SHOSHILYAPTI.*', c3 + .04, c4 - .02, size=84),
 tx('Yashirincha *xotinimga*\nqo‘ng‘iroq qildim.', c4 + .06, c5 - .02, size=66, y=1385), tx('Ko‘tarmadi.', S('p8'), c6 - .02, size=88, y=1420), tx('Yana.', S('p9'), c7 - .02, size=92), tx('*KO‘TARMADI.*', S('p10'), c8 - .02, size=88, y=1420), tx('U *doim* ko‘taradi.', S('p11'), c9 - .02, size=80),
 tx('Chiroq ostidan\no‘tdik.', c9 + .1, c10 - .02, size=80), tx('Uning *qo‘llarini*\nko‘rdim.', c10 + .06, S('p14'), size=80), tx('*QOP-QORA.*', S('p14'), c11 - .02, size=100),
 tx('Tormozni bosdim.', S('p15'), c12 - .02, size=80), tx('Eshiklarni\n*qulfladim.*', S('p16'), c13 - .02, size=84), tx('*«KIMSIZ?!»*', S('p17'), c14 - .02, size=110), tx('U boshini egdi.', S('p18'), c15, size=80),
 tx('«Men...', S('p19'), S('p20'), size=92), tx('men bugun\no‘sha uyda *EDIM.»*', S('p20'), YE - .02, size=78), tx('*Davomi ertaga,* 20:27', YE + .55, DUR, y=1030, size=64)]
a = lambda n, d=0.: round(s_(n) + d, 2); z = lambda n, d=0.: round(e_(n) + d, 2)
badges = [dict(kind='sub', start=a('p8', -.1), end=a('p8', 1.95)), dict(kind='like', start=a('p11', -.05), end=a('p11', 1.65))]
end = dict(start=round(YE + .15, 2), y=1270); pr = end['start'] + 1.05
sfx = [[z('p7', .06), 'dial', .030], [z('p9', .10), 'dial', .022], [z('p15', .02), 'brake', .11], [z('p16', .03), 'lock', .10], [end['start'], 'pop', .3], [round(pr, 2), 'tap', .6], [round(pr + .08, 2), 'chime', .24], [badges[0]['start'], 'pop', .10], [badges[1]['start'], 'pop', .10]]
# «sirli» tovush: sound_sirli.py
h1, h2 = z('p14', .42), z('p20', .50)
sirli = dict(
 hum=[[0, 0], [c9, 0], [c10, 1], [z('p15'), 2], [z('p15', .8), -6], [z('p16', .15), -8], [z('p16', .5), -40], [a('p17', .3), -40], [a('p18', .5), -9], [DUR, -12]],
 drone=[[0, 1], [c4, 1], [c4 + .8, -4], [a('p11'), 0], [z('p11', .3), -2], [c9 + .3, -26], [c10, -20], [a('p14'), 2], [z('p14', 2.0), 1], [a('p16'), -8], [z('p16', .1), -14], [z('p16', .4), -50], [z('p17', .2), -50], [z('p18', .4), -10], [a('p20'), -2], [z('p20'), 3], [YE + 1, 0], [DUR, -12]],
 swell=[[.1, z('p5', .15), 0], [a('p8'), z('p11', .1), 1], [a('p13', -.2), z('p14', .1), 2], [a('p19', -.3), z('p20', .05), 3]],
 heart=[[a('p8', -.1), a('p8', 5.1), 62, 76, 0], [round(z('p17', .3), 2), round(min(z('p17', 5.4), z('p20')), 2), 80, 85, 0]],
 hits=[dict(rise=[z('p14', .04), z('p14', .27)], hit=h1, g=-.5, tail=.24), dict(rise=[z('p20', .03), z('p20', .30)], hit=h2, g=-1.5, tail=.34)])
sc = dict(duration=DUR, fade_out=.2, part='3/5', sleeve=2.3, shots=shots, texts=texts, badges=badges, end_sub=end, sfx=sfx, voice={k: [[round(v[0], 2), round(v[1], 2)]] for k, v in T.items()}, sirli=sirli)
json.dump(sc, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'script.json'), 'w'), ensure_ascii=False, indent=1, default=float)
print('davomiylik', DUR, 'ovoz oxiri', VEND)
for q, r in zip(shots, shots[1:] + [dict(start=DUR)]): print(q['start'], round(r['start'] - q['start'], 2), q['set'], q.get('frame', ''), q.get('who', ''))
for q in texts: print(q['start'], round(q['end'] - q['start'], 2), q['text'].replace('\n', ' / '))
print(badges, end)
