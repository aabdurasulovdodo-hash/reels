"""Ovozni kesadi, tozalaydi, tenglashtiradi va script.json yozadi.  python3 ovoz.py yozuv.wav(48k mono) ovoz_out.wav"""
import sys, json, os, numpy as np
from scipy.io import wavfile
from scipy import signal
SR = 48000; x = wavfile.read(sys.argv[1])[1].astype(float) / 32768
x = signal.sosfiltfilt(signal.butter(2, 75, 'high', fs=SR, output='sos'), x)
# (nom, [(boshi, oxiri, keyingi jimlik)...])  soniya, asl yozuvda
P = [('p1', [(2.00, 3.76, .30)]), ('p2', [(5.13, 6.10, .12), (6.44, 7.80, .50)]), ('p3', [(10.18, 11.84, .28)]), ('p4', [(13.02, 13.60, .12), (14.08, 15.92, .38)]),
     ('p5', [(16.65, 17.82, .15), (18.24, 19.15, .42)]), ('p6', [(21.57, 22.12, .28)]), ('p7', [(23.12, 24.38, .55)]), ('p8', [(25.62, 26.78, .12), (27.24, 29.05, .42)]),
     ('p9', [(30.37, 31.40, .15), (31.92, 32.76, .42)]), ('p10', [(34.36, 35.42, .18), (36.24, 37.30, .65)]), ('p11', [(40.02, 40.68, .30), (41.98, 43.42, .25), (44.26, 45.76, .75)]),
     ('p12', [(50.92, 52.84, .38)]), ('p13', [(54.38, 55.62, .38)]), ('p14', [(56.82, 57.72, .15), (59.18, 60.44, 0)])]
T0 = .12; END = 2.45; t = T0; out = np.zeros(SR * 60); T = {}; W = []
for n, seg in P:
    for a, b, g in seg:
        y = x[int(a * SR):int(b * SR)].copy(); f = int(.02 * SR); w = np.hanning(2 * f); y[:f] *= w[:f]; y[-f:] *= w[f:]
        e = np.sqrt(np.convolve(y * y, np.ones(960) / 960, 'same')); act = e > .1 * e.max(); y *= .1 / np.sqrt(np.mean(y[act] ** 2))   # gaplar bir xil balandlikda
        i = int(t * SR); out[i:i + len(y)] += y; T.setdefault(n, []).append((t, t + b - a)); t += b - a + g
VEND = t; DUR = round((VEND + END) * 30) / 30; out = out[:int(DUR * SR)]
# yumshoq kompressor 3:1
e = np.abs(out); a1, r1 = np.exp(-1 / (.004 * SR)), np.exp(-1 / (.12 * SR)); env = np.empty_like(e); c = 0.
for i, v in enumerate(e): c = max(v, a1 * c + (1 - a1) * v) if v > c else r1 * c + (1 - r1) * v; env[i] = c
th = .11; out *= (np.maximum(env, th) / th) ** (1 / 3 - 1); out += .12 * signal.sosfilt(signal.butter(2, [2500, 6000], 'band', fs=SR, output='sos'), out)
wavfile.write(sys.argv[2], SR, (out / np.abs(out).max() * .7 * 32767).astype(np.int16))
def mouth(t0, t1):
    """og'iz harakati ovoz balandligidan"""
    k = []
    for q in np.arange(t0, t1, .1):
        s = out[int(q * SR):int((q + .1) * SR)]; k.append([round(q - t0, 2), round(float(np.clip(np.sqrt(np.mean(s ** 2) + 1e-12) / .13, 0, 1) ** .8 * .6), 2)])
    return k
s_ = lambda n, k=0: round(T[n][k][0], 2); e_ = lambda n: round(T[n][-1][1], 2); L = .10
c2, c3, c5, c6, c8, c10b, c11, c12, c13, c15 = s_('p2') - L, s_('p3') - .2, s_('p5') - L, s_('p6') - .15, s_('p8') - .3, s_('p10', 1) - .1, s_('p11') - .3, s_('p12') - .35, s_('p13') - .1, VEND + .10
rel = lambda q: q - c8
shots = [
 dict(set='B', start=0, xf=0, frame='close', glow_phone=True, still=True, phase=9, cars=[.5], tracks=dict(sad=.7, pitch=.2, read=1, push=[[0, 0], [2, .6]])),
 dict(set='A', start=c2, frame='mid', tracks=dict(look=[[.5, .1], [1.2, 1]], down=.6, push=.2)),
 dict(set='B', start=c3, frame='close', glow_phone=True, phase=3, cars=[1.0, 3.2], tracks=dict(sad=.3, pitch=.12, read=[[1.8, 1], [2.3, .4]])),
 dict(set='E', start=c5, xf=.2, tracks=dict(lift=1, smile=.35, brow=.4, mouth=mouth(c5, c6), warm=1.1)),
 dict(set='D', start=c6, xf=.2, tracks=dict(ring=0)),
 dict(set='G', start=c8, tracks=dict(gift=[[.5, 0], [2.3, 1]], look_f=[[0, .25], [rel(s_('p9')) + .5, .25], [rel(s_('p9')) + 1.3, 1]], look_s=[[2.6, 0], [3.4, .9]], sit=[[rel(s_('p10')) - .05, 0], [rel(s_('p10')) + .95, 1]], hold=0), hand_back=2.5),
 dict(set='G', start=c10b, xf=.12, frame='hands', phase=5, tracks=dict(hold=[[0, .15], [.75, 1]])),
 dict(set='G', start=c11, frame='face', phase=7, tracks=dict(mouth=mouth(c11, c12), smile=[[3.2, .1], [4.6, .7]], sad=.6, warm=[[0, 1.1], [4, 1.35]])),
 dict(set='D', start=c12, caller='O‘g‘lim'),
 dict(set='E', start=c13, xf=.2, tracks=dict(lift=[[-.2, 0], [.8, 1]], smile=[[1.0, .1], [2.2, 1]], brow=[[.4, 0], [1, 1], [3, .5]], mouth=[[2.3, 0], [2.6, .4], [2.9, .1], [3.2, .4], [3.6, .1]], warm=[[1, 1.1], [3, 1.45]])),
 dict(set='A', start=c15, end=DUR, frame='mid', tracks=dict(smile=1, brow=.3, down=.1, warm=1.4, call=1))]
for s in shots: s['start'] = round(s['start'], 3)
top = dict(y=215, size=80, plate=False, color='white'); low = dict(y=1215, size=76, plate=True, color='white')
def tx(text, a, b, st, **k): return dict(text=text, start=round(a, 2), end=round(b, 2), **{**st, **k})
texts = [
 tx('*Uch yil* uyga\npul yubordim.', 0, c2, low, size=92),
 tx('Dadam esa *boshqa*\n*narsani* kutgan ekan.', c2, c3, low, y=1130, size=74),
 tx('Har oy\nqo‘ng‘iroq qilardim:', s_('p3') - .05, s_('p4') - .1, low),
 tx('— Dada, *pul*\nyetib bordimi?', s_('p4') - .1, c5, low),
 tx('— Yetdi, bolam,\nrahmat.', c5, c6, low, color='warm', y=1240),
 tx('Bo‘ldi. *Gap tugardi.*', s_('p6') - .05, c8, low, y=1270),
 tx('Qaytib kelganimda\n*sovg‘alarni* oldilariga\nqo‘ydim.', s_('p8') - .05, s_('p9') - .15, top, size=68),
 tx('Dadam ularga\n*qaramadi ham.*', s_('p9') - .1, s_('p10') - .15, top),
 tx('Yonimga o‘tirib,', s_('p10') - .1, s_('p10', 1) - .1, top, y=250),
 tx('*qo‘limni ushladilar.*', s_('p10', 1) - .1, c11, low, y=280),
 tx('— Bolam,', s_('p11') - .05, s_('p11', 1) - .05, low, color='warm', y=1240),
 tx('men pulni emas,', s_('p11', 1) - .05, s_('p11', 2) - .08, low, color='warm', y=1240),
 tx('*ovozingni*\nkutardim.', s_('p11', 2) - .08, c12, low, color='warm', y=1230, size=96),
 tx('Bugun *uyga*\nqo‘ng‘iroq qiling.', s_('p12') - .05, c13, low, y=1240),
 tx('Pul haqida emas.', s_('p13') - .05, s_('p14') - .1, low, y=1270),
 tx('Shunchaki\n*«yaxshimisiz?»* deng.', s_('p14') - .1, c15, low, y=1250),
 tx('Saqlab qo‘ying\nYaqiningizga yuboring\nObuna bo‘ling\n*@harkuni_birsahifa*', c15 + .05, DUR + 1, low, y=1090, size=70)]
sc = dict(duration=DUR, fade_out=.25, shots=shots, texts=texts, voice={k: [[round(a, 2), round(b, 2)] for a, b in v] for k, v in T.items()})
json.dump(sc, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'script.json'), 'w'), ensure_ascii=False, indent=1)
print('davomiylik', DUR); [print(q['start'], q['set'], q.get('frame', '')) for q in shots]; [print(q['start'], q['end'], round(q['end'] - q['start'], 2), q['text'].replace('\n', ' / ')) for q in texts]
