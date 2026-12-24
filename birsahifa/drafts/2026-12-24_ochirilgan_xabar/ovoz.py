"""Ovozni kesadi, tozalaydi, tenglashtiradi va script.json yozadi.  python3 ovoz.py yozuv.wav(48k mono) ovoz_out.wav"""
import sys, json, os, numpy as np
from scipy.io import wavfile
from scipy import signal
SR = 48000; x = wavfile.read(sys.argv[1])[1].astype(float) / 32768
x = signal.sosfiltfilt(signal.butter(2, 75, 'high', fs=SR, output='sos'), x)
# (nom, boshi, oxiri, keyingi jimlik, balandlik)  soniya, asl yozuvda
P = [('p1', 1.72, 2.35, .32, 1), ('p2', 3.92, 5.14, .30, 1), ('p3', 6.62, 7.44, .55, 1), ('p4', 8.62, 9.42, .50, 1), ('p5', 10.76, 11.66, 1.0, .8), ('p6', 15.98, 16.72, .35, 1), ('p7', 18.10, 19.02, .60, 1), ('p8', 22.44, 23.42, .35, 1),
     ('p9', 26.20, 26.92, .28, .9), ('p10', 27.32, 28.05, .55, 1), ('p11', 30.12, 31.05, .32, 1), ('p12', 32.54, 33.25, .60, .9), ('p13', 35.88, 37.18, .28, 1), ('p14', 38.20, 39.55, .60, 1), ('p15', 42.26, 46.40, .55, 1), ('p17', 48.84, 49.75, .30, .9),
     ('p18', 50.70, 52.90, .65, 1), ('p19', 57.48, 59.68, .70, 1), ('p20', 62.30, 63.02, .30, 1), ('p21', 63.70, 64.68, 0, 1)]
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
cB, cC, cE, cF, cG, cH, cI, cJ, cK, cL, cM = s_('p4') - .28, s_('p5') - .22, s_('p8') - .25, s_('p9') - .18, s_('p11') - .25, s_('p12') - .16, s_('p13') - .35, s_('p15') - .35, s_('p17') - .25, s_('p19') - .4, s_('p20') - .32
R = lambda n, c, d=0.: round(T[n][0] - c + d, 2); Z = lambda n, c, d=0.: round(T[n][1] - c + d, 2)
KE = 'Kechir, men nohaq edim'; OLD = [['him', 'Ertaga kelasanmi?'], ['me', 'Menga boshqa yozma.']]; Q = [['me', 'Qalaysan?']]; YE = VEND + .30
shots = [
 dict(set='M', start=0, xf=0, chat=dict(old=OLD, date='3 oy oldin', type=[[-1, 0, 'Ke'], [0, Z('p1', 0, .1), 'chir, '], [s_('p2') - .1, e_('p2') + .05, 'men nohaq edim']], pulse=Z('p2', 0, .1)), tracks=dict(push=[[0, .3], [3.6, 1.1]])),
 dict(set='B', start=cB, xf=.1, frame='close', glow_phone=True, still=True, phase=4, cars=[1.0], tracks=dict(sad=.9, pitch=.16, read=1, push=.4)),
 dict(set='M', start=cC, xf=.1, phase=3, chat=dict(old=OLD, date='3 oy oldin', type=[[-1, 0, KE], [R('p6', cC, -.1), R('p6', cC, .6), 'Qalaysan?']], **{'del': [R('p5', cC, .02), R('p5', cC, 1.15)]}, msgs=[[R('p7', cC, .42), 'me', 'Qalaysan?']], tap=R('p7', cC, .34)), tracks=dict(push=[[0, .6], [2, 1.1]])),
 dict(set='B', start=cE, xf=.12, who='dost', frame='close', glow_phone=True, still=True, phase=9, cars=[.5], tracks=dict(sad=.7, pitch=.14, read=1, push=.3)),
 dict(set='M', start=cF, xf=.1, phase=6, chat=dict(old=Q, date='bugun', typing=[-1, R('p9', cF)], msgs=[[R('p9', cF), 'him', 'Yaxshi.'], [R('p10', cF), 'him', 'O‘zing-chi?']]), tracks=dict(push=.7)),
 dict(set='B', start=cG, xf=.12, frame='close', glow_phone=True, still=True, phase=14, cars=[2.0], tracks=dict(sad=.5, pitch=.15, read=1, push=.5)),
 dict(set='M', start=cH, xf=.1, phase=9, chat=dict(old=[['me', 'Qalaysan?'], ['him', 'Yaxshi.'], ['him', 'O‘zing-chi?']], type=[[-1, 0, 'Yaxshi.']], msgs=[[R('p12', cH, .12), 'me', 'Yaxshi.']], tap=R('p12', cH, .04)), tracks=dict(push=.8)),
 dict(set='B', start=cI, xf=.2, who='split', frame='close', glow_phone=True, still=True, phase=17, cars=[], tracks=dict(sad=1., pitch=[[0, .15], [R('p14', cI), .15], [R('p14', cI, .8), .24]], read=[[0, 1], [R('p14', cI), 1], [R('p14', cI, .8), .6]])),
 dict(set='B', start=cJ, xf=.25, who='two', still=True, phase=22, cars=[2.6], tracks=dict(sad=.8, pitch=.16, read=1)),
 dict(set='B', start=cK, xf=.35, who='two', still=True, phase=22 + round(cK - cJ, 2), p0=1.0, cars=[], unsent=[R('p17', cK, .05), KE], tracks=dict(sad=.8, pitch=.16, read=1)),
 dict(set='B', start=cL, xf=.25, frame='close', glow_phone=True, still=True, yaw=.42, phase=30, cars=[1.6], tracks=dict(sad=[[0, .8], [1.4, .3]], pitch=[[0, .16], [1.1, .02]], read=[[.3, 1], [.9, 0]], look=[[.3, 0], [1.1, .5]], gx=[[.3, -.2], [1., 0]], push=.5)),
 dict(set='M', start=cM, xf=.15, phase=12, chat=dict(old=[['him', 'Yaxshi.'], ['him', 'O‘zing-chi?'], ['me', 'Yaxshi.']], type=[[-1, 0, KE]], pulse=0, msgs=[[Z('p21', cM, .05), 'me', KE]], tap=Z('p21', cM, -.05)), tracks=dict(push=.6)),
 dict(set='B', start=YE, end=DUR, xf=.2, who='dost', frame='close', glow_phone=True, still=True, phase=36, cars=[1.2], tracks=dict(sad=[[0, .5], [.6, 0]], pitch=.10, read=[[0, 1], [1.3, 1], [1.7, .3]], smile=[[.2, 0], [.9, .9]], push=.2))]
for s in shots: s['start'] = round(s['start'], 3)
low = dict(y=1250, size=78, plate=True, color='white'); tx = lambda text, a, b, **k: dict(text=text, start=round(a, 2), end=round(b, 2), **{**low, **k}); S = lambda n, d=-.05: s_(n) + d
texts = [
 tx('— *Kechir,*', 0, S('p2'), size=96), tx('men *nohaq* edim,', S('p2'), S('p3'), size=88), tx('deb yozdim.', S('p3'), cB), tx('O‘qidim.', cB, cC, size=92), tx('*O‘chirdim.*', cC + .1, e_('p5') + .55, size=100),
 tx('— *Qalaysan?*', S('p6'), S('p7'), size=92), tx('deb yubordim.', S('p7'), e_('p7') + .4), tx('U yozdi:', cE + .1, cF), tx('— *Yaxshi.*', cF, S('p10'), size=92), tx('O‘zing-chi?', S('p10'), cG, size=92),
 tx('Men ham yozdim:', cG, cH), tx('— *Yaxshi.*', cH, cI, size=92), tx('Ikkalamiz ham', S('p13'), S('p14')), tx('yaxshi *emas* edik.', S('p14'), e_('p14') + .35, size=86),
 tx('Ba’zan *ikki odamning*\norasida', S('p15'), s_('p15') + 2.45, size=68), tx('*yo‘l* turmaydi.', s_('p15') + 2.45, S('p17'), size=88), tx('Bitta', S('p17'), S('p18')), tx('*yuborilmagan* xabar\nturadi.', S('p18'), e_('p18') + .45),
 tx('Sizda ham *shunday*\nxabar *bormi?*', S('p19'), cM - .02), tx('*Bugun*', S('p20'), S('p21'), size=100), tx('uni *o‘chirmang.*', S('p21'), YE, size=92)]
badges = [dict(kind='sub', start=round(s_('p6') - .05, 2), end=round(s_('p6') + 2.1, 2)), dict(kind='like', start=round(s_('p10') - .7, 2), end=round(cG - .02, 2), y=285)]
a = lambda n, d=0.: round(s_(n) + d, 2); end = dict(start=round(YE + .15, 2), y=1240); pr = end['start'] + 1.05
keysfx = [[round(q, 2), 'tap', .10] for q0, q1, dt in ((.05, e_('p1') + .1, .13), (s_('p2') - .08, e_('p2'), .11), (s_('p5') + .02, s_('p5') + 1.12, .10), (s_('p6') - .1, s_('p6') + .6, .10)) for q in np.arange(q0, q1, dt)]
sfx = keysfx + [[a('p7', .34), 'tap', .3], [a('p7', .42), 'pop', .22], [a('p9'), 'pop', .24], [a('p10'), 'pop', .2], [a('p12', .12), 'pop', .22], [a('p17', .05), 'hit', .35], [round(e_('p21') - .05, 2), 'tap', .35], [round(e_('p21') + .05, 2), 'pop', .28], [end['start'], 'pop', .3], [round(pr, 2), 'tap', .6], [round(pr + .08, 2), 'chime', .32], [badges[0]['start'], 'pop', .14], [badges[1]['start'], 'pop', .14]]
sc = dict(duration=DUR, fade_out=.2, shots=shots, texts=texts, badges=badges, end_sub=end, sfx=sfx, voice={k: [[round(v[0], 2), round(v[1], 2)]] for k, v in T.items()}, music=dict(stop=a('p5', .1), back=round(s_('p6') - .15, 2), warm=round(cL + .2, 2)))
json.dump(sc, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'script.json'), 'w'), ensure_ascii=False, indent=1, default=float)
print('davomiylik', DUR, 'ovoz oxiri', VEND)
for q, r in zip(shots, shots[1:] + [dict(start=DUR)]): print(q['start'], round(r['start'] - q['start'], 2), q['set'], q.get('who', ''))
for q in texts: print(q['start'], round(q['end'] - q['start'], 2), q['text'].replace('\n', ' / '))
print(badges, end)
