"""Ovozni kesadi, tozalaydi, tenglashtiradi va script.json yozadi.  python3 ovoz.py yozuv.wav(48k mono) ovoz_out.wav"""
import sys, json, os, numpy as np
from scipy.io import wavfile
from scipy import signal
SR = 48000; x = wavfile.read(sys.argv[1])[1].astype(float) / 32768
x = signal.sosfiltfilt(signal.butter(2, 75, 'high', fs=SR, output='sos'), x)
# (nom, boshi, oxiri, keyingi jimlik)  soniya, asl yozuvda; takror gap (52,7-54,7) va 43,5-46,5 dagi tovush olib tashlangan
P = [('p1', 1.33, 3.40, .42), ('p2', 5.00, 6.10, .40), ('p3', 6.98, 8.34, .18), ('p4', 8.72, 9.52, .62), ('p5', 11.29, 14.91, .42), ('p6', 16.27, 17.26, .15), ('p7', 17.62, 20.30, .55),
     ('p8', 22.11, 23.17, .22), ('p9', 24.57, 26.34, .55), ('p10', 30.05, 31.23, .28), ('p11', 31.85, 32.99, .60), ('p12', 34.96, 36.10, .38), ('p13', 37.18, 38.41, .20), ('p14', 39.76, 41.39, .15), ('p15', 41.78, 42.95, .90),
     ('p16', 46.81, 50.75, .42), ('p17', 57.01, 58.91, .58), ('p18', 61.32, 63.41, .20), ('p19', 63.53, 64.60, 0)]
T0 = .10; END = 2.5; t = T0; out = np.zeros(SR * 60); T = {}
for n, a, b, g in P:
    y = x[int(a * SR):int(b * SR)].copy(); f = int(.02 * SR); w = np.hanning(2 * f); y[:f] *= w[:f]; y[-f:] *= w[f:]
    e = np.sqrt(np.convolve(y * y, np.ones(960) / 960, 'same')); act = e > .1 * e.max(); y *= .1 / np.sqrt(np.mean(y[act] ** 2))   # gaplar bir xil balandlikda
    i = int(t * SR); out[i:i + len(y)] += y; T[n] = (t, t + b - a); t += b - a + g
VEND = t; DUR = round((VEND + END) * 30) / 30; out = out[:int(DUR * SR)]
e = np.abs(out); a1, r1 = np.exp(-1 / (.004 * SR)), np.exp(-1 / (.12 * SR)); env = np.empty_like(e); c = 0.   # yumshoq kompressor 3:1
for i, v in enumerate(e): c = max(v, a1 * c + (1 - a1) * v) if v > c else r1 * c + (1 - r1) * v; env[i] = c
th = .11; out *= (np.maximum(env, th) / th) ** (1 / 3 - 1); out += .12 * signal.sosfilt(signal.butter(2, [2500, 6000], 'band', fs=SR, output='sos'), out)
wavfile.write(sys.argv[2], SR, (out / np.abs(out).max() * .7 * 32767).astype(np.int16))
def mouth(t0, t1, k0=.6):
    return [[round(q - t0, 2), round(float(np.clip(np.sqrt(np.mean(out[int(q * SR):int((q + .1) * SR)] ** 2) + 1e-12) / .13, 0, 1) ** .8 * k0), 2)] for q in np.arange(t0, min(t1, DUR - .1), .1)]
s_ = lambda n: T[n][0]; e_ = lambda n: T[n][1]
c2, c3, c5, c6, c8, c9, c10, c13, c15b, c16, c17, c18, c19 = s_('p2') - .12, s_('p3') - .15, s_('p5') - .2, s_('p6') - .12, s_('p8') - .2, s_('p9') - .1, s_('p10') - .2, s_('p13') - .2, s_('p15') + .62, s_('p16') - .3, s_('p17') - .15, s_('p18') - .3, s_('p19') - .1
R = lambda n, c, d=0.: round(T[n][0] - c + d, 2)
shots = [
 dict(set='P', start=0, xf=0, ui=[[0, 'ring'], [.95, 'talk']], bubble=[1.25, 'Pul yubor, iltimos!'], tracks=dict(push=[[0, 0], [2, .6]])),
 dict(set='B', start=c2, xf=0, frame='close', still=True, ear=True, phase=9, cars=[.7], tracks=dict(sad=.25, look=.2, pitch=.06, push=.3)),
 dict(set='U', start=c3, xf=.12, frame='man', red=R('p4', c3), tracks=dict(push=[[0, 0], [R('p4', c3), .5], [R('p4', c3, .5), 1.3]])),
 dict(set='U', start=c5, xf=.2, frame='screen', t0=.4, t1=round(e_('p5') - c5 - .5, 2)),
 dict(set='P', start=c6, xf=.2, ui=[[0, 'voice']], play=[R('p7', c6), R('p7', c6, 1.6)], phase=3),
 dict(set='P', start=c8, xf=.1, ui=[[0, 'pay']], bubble=[.1, 'Tezroq yubor!'], phase=5, tracks=dict(push=.6)),
 dict(set='U', start=c9, xf=.1, frame='man', phase=4, tracks=dict(push=1.0)),
 dict(set='P', start=c10, xf=.12, ui=[[0, 'pay'], [R('p11', c10, .32), 'stop'], [R('p12', c10, -.12), 'hang'], [R('p12', c10, .75), 'ended']], tap=[R('p12', c10, .62)], phase=8, tracks=dict(push=.3)),
 dict(set='P', start=c13, xf=.2, ui=[[0, 'list'], [R('p15', c13, .1), 'dial']], tap=[R('p15', c13, -.05)], hl=R('p14', c13, .1), phase=11),
 dict(set='B', start=c15b, xf=.15, frame='close', still=True, ear=True, phase=14, cars=[.4], tracks=dict(sad=0, look=.2, pitch=.04, push=.2, smile=[[0, 0], [.6, .7]])),
 dict(set='G', start=c16, xf=.2, frame='face', phase=7, no_gifts=True, tracks=dict(mouth=mouth(c16, c17), smile=.25, smile_s=[[1.5, 0], [2.6, .45]], sad=.2, warm=1.2)),
 dict(set='P', start=c17, xf=.2, ui=[[0, 'secret']], phase=15),
 dict(set='B', start=c18, xf=.2, frame='close', glow_phone=True, still=True, phase=20, cars=[1.2], tracks=dict(sad=0, pitch=.14, read=[[1.5, 1], [2.0, .3]], smile=[[.4, 0], [1.3, .7]])),
 dict(set='E', start=c19, end=DUR, xf=.2, tracks=dict(lift=[[-.2, 0], [.8, 1]], smile=[[.7, .1], [1.8, 1]], brow=[[.3, 0], [.9, 1], [3, .5]], mouth=[[1.6, 0], [1.9, .4], [2.2, .1], [2.5, .4], [2.9, .1]], warm=[[1, 1.1], [3, 1.4]]))]
for s in shots: s['start'] = round(s['start'], 3)
low = dict(y=1250, size=76, plate=True, color='white')
def tx(text, a, b, **k): return dict(text=text, start=round(a, 2), end=round(b, 2), **{**low, **k})
S = lambda n, d=-.05: s_(n) + d
texts = [
 tx('*Do‘stingiz* qo‘ng‘iroq\nqilib pul so‘radi.', 0, c2, size=68),
 tx('Ovoz *o‘shaniki.*', c2, c3, size=88),
 tx('Lekin gapirayotgan', c3, S('p4')), tx('*u emas.*', S('p4'), c5, size=110),
 tx('Hozir *sun’iy intellekt*', S('p5'), s_('p5') + 1.55), tx('odamning *ovozini*\ntaqlid qila oladi.', s_('p5') + 1.55, c6),
 tx('Buning uchun', c6, S('p7')), tx('*qisqa yozuvning*\no‘zi yetishi mumkin.', S('p7'), c8),
 tx('— *Tezroq* yubor,', c8, c9, size=88), tx('keyin *tushuntiraman,*\ndeyishadi.', c9, c10),
 tx('Shoshiltirishdimi,', c10, S('p11')), tx('demak *to‘xtang.*', S('p11'), S('p12', -.12), size=92),
 tx('*Go‘shakni* qo‘ying.', S('p12', -.12), c13), tx('O‘sha odamning', c13, S('p14')), tx('*o‘zingizdagi* raqamiga', S('p14'), S('p15')), tx('*qayta* qo‘ng‘iroq\nqiling.', S('p15'), c16),
 tx('Yaqinlaringiz bilan', c16, s_('p16') + 1.55), tx('bitta *maxfiy so‘z*\nkelishib oling.', s_('p16') + 1.55, c17),
 tx('Uni *faqat siz*\nbilasiz.', c17, c18), tx('Bu videoni\n*yaqinlaringizga*\nham yuboring.', c18, c19, y=1190), tx('Ular ham *bilsin.*', c19, VEND + .05, size=88),
 tx('Saqlab qo‘ying\nYaqiningizga yuboring\nObuna bo‘ling\n*@harkuni_birsahifa*', VEND + .05, DUR + 1, y=1090, size=70)]
badges = [dict(kind='sub', start=round(S('p7', .25), 2), end=round(S('p7', 2.55), 2)), dict(kind='like', start=round(S('p13', .45), 2), end=round(S('p13', 2.45), 2))]
a = lambda n, d=0.: round(s_(n) + d, 2)
sfx = [[0, 'ring', .10], [.95, 'tap', .3], [a('p4', -.02), 'hit', .5], [round(c8 + .1, 2), 'pop', .25], [a('p11', .30), 'hit', .35], [a('p12', .62), 'tap', .45], [a('p15', -.05), 'tap', .4], [a('p15', .35), 'dial', .10], [round(VEND + .1, 2), 'chime', .3]] + [[badges[0]['start'], 'pop', .16], [badges[0]['start'] + 1.0, 'tap', .2], [badges[1]['start'], 'pop', .16]]
sc = dict(duration=DUR, fade_out=.25, shots=shots, texts=texts, badges=badges, sfx=sfx, voice={k: [[round(v[0], 2), round(v[1], 2)]] for k, v in T.items()}, music=dict(stop=round(s_('p11') + .3, 2), back=round(s_('p12') - .2, 2), warm=round(c16, 2)))
json.dump(sc, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'script.json'), 'w'), ensure_ascii=False, indent=1)
print('davomiylik', DUR)
for q, r in zip(shots, shots[1:] + [dict(start=DUR)]): print(q['start'], round(r['start'] - q['start'], 2), q['set'], q.get('ui', q.get('frame', '')))
for q in texts: print(q['start'], round(q['end'] - q['start'], 2), q['text'].replace('\n', ' / '))
print(badges)
