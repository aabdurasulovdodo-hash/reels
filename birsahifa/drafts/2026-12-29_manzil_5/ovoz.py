"""Ovozni kesadi, tozalaydi, tenglashtiradi va script.json yozadi.  python3 ovoz.py yozuv.wav(48k mono) ovoz_out.wav"""
import sys, json, os, numpy as np
from scipy.io import wavfile
from scipy import signal
SR = 48000; x = wavfile.read(sys.argv[1])[1].astype(float) / 32768
x = signal.sosfiltfilt(signal.butter(2, 75, 'high', fs=SR, output='sos'), x)
# (nom, boshi, oxiri, keyingi jimlik, balandlik)  soniya, 10_manzil_5.mp3 da. Olinmadi: 28,62-29,05 (birinchi "Dada", takror), 68,45-71,7 (o'qib yuborilgan ko'rsatma "to'g'ridan-to'g'ri tomoshabinga") va 71,9-76,1 (oxirgi gapning birinchi o'qilishi, ko'rsatmaga yopishgan).
P = [('p1', 1.69, 2.46, .22, 1), ('p2', 3.09, 4.60, 0.35, 1), ('p3', 5.41, 6.54, .22, 1), ('p4', 6.57, 8.30, 0.95, 1), ('p5', 10.90, 12.22, 0.65, 1), ('p6', 12.86, 14.00, 0.22, 1), ('p7', 14.45, 15.40, 0.22, 1), ('p8', 15.94, 17.80, 0.62, 1),
     ('p9', 20.11, 21.02, 0.35, .9), ('p10', 22.08, 22.82, 0.90, .8), ('p11', 24.92, 25.50, .28, .85), ('p12', 25.96, 27.44, 0.55, .9), ('p13', 30.86, 31.50, 0.30, .95), ('p14', 32.22, 32.98, 0.70, .95),
     ('p15', 40.51, 41.52, 0.18, 1), ('p16', 42.18, 44.04, 0.50, 1), ('p17', 46.16, 47.10, 0.20, 1), ('p18', 47.44, 49.54, 0.28, 1), ('p19', 51.24, 52.14, .22, .9), ('p20', 52.44, 53.14, 0.45, .9), ('p21', 54.81, 55.76, 0.25, 1), ('p22', 56.55, 58.56, 0.45, 1),
     ('p23', 60.13, 60.98, .25, .95), ('p24', 61.56, 62.16, 0.42, .75), ('p25', 63.63, 64.26, 0.65, .95), ('p26', 66.91, 67.60, 0.80, .85), ('p27', 78.40, 80.00, 0.42, 1), ('p28', 80.98, 81.60, .16, .95), ('p29', 81.73, 83.12, .50, 1)]
T0 = .06; END = 2.95; t = T0; out = np.zeros(SR * 70); T = {}
for n, a, b, g, lv in P:
    y = x[int(a * SR):int(b * SR)].copy(); f = int(.02 * SR); w = np.hanning(2 * f); y[:f] *= w[:f]; y[-f:] *= w[f:]
    e = np.sqrt(np.convolve(y * y, np.ones(960) / 960, 'same')); act = e > .1 * e.max(); y *= .1 * lv / np.sqrt(np.mean(y[act] ** 2))
    i = int(t * SR); out[i:i + len(y)] += y; T[n] = (t, t + b - a); t += b - a + g
VEND = T['p29'][1]; DUR = round((VEND + END) * 30) / 30; out = out[:int(DUR * SR)]
e = np.abs(out); a1, r1 = np.exp(-1 / (.004 * SR)), np.exp(-1 / (.12 * SR)); env = np.empty_like(e); c = 0.   # yumshoq kompressor 3:1
for i, v in enumerate(e): c = max(v, a1 * c + (1 - a1) * v) if v > c else r1 * c + (1 - r1) * v; env[i] = c
th = .11; out *= (np.maximum(env, th) / th) ** (1 / 3 - 1); out += .12 * signal.sosfilt(signal.butter(2, [2500, 6000], 'band', fs=SR, output='sos'), out)
wavfile.write(sys.argv[2], SR, (out / np.abs(out).max() * .7 * 32767).astype(np.int16))
s_ = lambda n: T[n][0]; e_ = lambda n: T[n][1]
S = lambda n, d=-.05: s_(n) + d; YE = VEND + .30
R = lambda n, c, d=0.: round(s_(n) - c + d, 2); Z = lambda n, c, d=0.: round(e_(n) - c + d, 2)
mth = lambda c, *ns: [[0, 0]] * (s_(ns[0]) - c > .06) + [k for n in ns for k in ([R(n, c, -.05), 0], [R(n, c, .05), .8], [Z(n, c, -.10), .8], [Z(n, c), 0])]
c = lambda n, d=.25: s_(n) - d
c2, c3, c4, c5, c6, c7, c8, c9, c10, c11, c12, c13, c14, c15, c16, c17, c18, c19, c20, c21, c22 = c('p3', .20), c('p4', .10), c('p5', .28), e_('p5') + .06, c('p6', .06), c('p7', .16), c('p8', .18), c('p9', .30), c('p10', .20), c('p11', .30), c('p13', .35), c('p15', .30), c('p17', .30), c('p19', .16), c('p21', .30), c('p22', .20), c('p23', .30), c('p26', .45), c('p27', .40), c('p28', .22), YE - .02
HH = lambda **k: dict(set='H', **k); D_ = 'haydovchi'
shots = [
 HH(frame='door', start=0, xf=0, phase=1, knock=[.10 + .20 * j for j in range(4)] + [1.30 + .20 * j for j in range(5)], tracks=dict(put=1, push=[[0, .5], [3, 1.1]])),
 HH(frame='face', who=D_, start=c2, xf=.06, phase=2, tracks=dict(brow=1, sad=.6, squint=-.2, turn=[[0, -.25], [.9, .15]], gx=[[0, -.5], [.8, .4]], talk=.15, push=[[0, .3], [1.4, .9]])),
 dict(set='T', frame='dash', still=1, phase=.94, start=c3, xf=.08, glint=.75, tracks=dict(push=[[0, 0], [2.2, 1.1]])),
 HH(frame='turnkey', start=c4, xf=.08, phase=4, tracks=dict(put=[[0, .25], [R('p5', c4, .55), 1]], open=[[R('p5', c4, .75), 0], [R('p5', c4, 1.15), 1]], push=[[0, .2], [1.8, .9]])),
 HH(frame='opendoor', start=c5, xf=.05, phase=6, tracks=dict(open=[[0, .02], [.65, 1]], push=[[0, 0], [.8, .8]])),
 HH(frame='window', start=c6, xf=.08, phase=2, tracks=dict(open=[[0, 0], [.75, 1]], push=[[0, .1], [1.5, .7]])),
 HH(frame='stove', start=c7, xf=.08, phase=2, tracks=dict(fire=[[0, 1], [.25, 1], [1.05, .04]], push=[[0, .2], [1.3, .7]])),
 HH(frame='yard', opened=1, start=c8, xf=.10, phase=5, tracks=dict(push=[[0, .2], [2.6, 1.2]], amb=[[0, .5], [1, 1]])),
 HH(frame='yard', view='up', opened=1, start=c9, xf=.25, phase=8, tracks=dict(push=[[0, 0], [2.0, 1]], hush=.35, amb=.5)),
 HH(frame='yard', opened=1, start=c10, xf=.20, phase=11, tracks=dict(push=[[0, 1.6], [2.4, 2.1]], hush=.45, amb=.5)),
 HH(frame='grip', start=c11, xf=.20, phase=3, tracks=dict(put=[[0, 0], [R('p12', c11, .35), .05], [R('p12', c11, 1.25), 1]], push=[[0, 0], [3, 1.0]], amb=.4)),
 HH(frame='kid', start=c12, xf=.14, phase=1, tracks=dict(talk=mth(c12, 'p13', 'p14'), gy=[[0, .1], [.8, .35]], gx=.25, turn=.10, brow=.2, shiver=1, smile=[[Z('p14', c12, .1), 0], [Z('p14', c12, .6), .22]], push=[[0, .2], [2.6, 1.1]], amb=.4)),
 HH(frame='family', start=c13, xf=.16, phase=2, tracks=dict(smile=[[0, .2], [1.2, 1]], push=[[0, 0], [3.4, 1.0]], amb=.4)),
 HH(frame='face', who=D_, doc=1, start=c14, xf=.12, phase=3, tracks=dict(brow=.5, sad=.7, turn=-.22, gx=-.45, gy=.15, push=[[0, .2], [3.2, .9]], amb=1)),
 HH(frame='face', who=D_, start=c15, xf=.10, phase=7, tracks=dict(brow=.3, sad=1, shut=[[R('p20', c15), 0], [R('p20', c15, .12), 1], [Z('p20', c15, .25), 1], [Z('p20', c15, .35), 0]], bow=[[.5, 0], [1.3, .6]], push=[[0, .8], [2, 1.5]], amb=.8)),
 HH(frame='face', who='usta', start=c16, xf=.10, phase=2, tracks=dict(sad=.8, brow=.2, bow=[[0, .8], [1.2, .5]], gx=-.2, push=[[0, .2], [1.4, .8]], amb=.6)),
 HH(frame='face', who=D_, start=c17, xf=.08, phase=5, tracks=dict(brow=.25, sad=.9, turn=.18, gx=.4, talk=mth(c17, 'p22'), push=[[0, .7], [2.4, 1.4]], amb=.6)),
 HH(frame='face', who='usta', start=c18, xf=.10, phase=6, tracks=dict(sad=.9, brow=.2, bow=[[0, .8], [R('p25', c18, -.5), .8], [R('p25', c18, 0), 0]], gx=[[R('p25', c18, -.5), 0], [R('p25', c18, 0), -.3]], gy=[[R('p25', c18, -.5), 0], [R('p25', c18, 0), .12]], talk=mth(c18, 'p23', 'p25'), push=[[0, .4], [3.6, 1.3]], amb=.5)),
 HH(frame='face', who=D_, start=c19, xf=.12, phase=9, tracks=dict(brow=.15, sad=1, turn=.12, gx=[[0, .4], [.5, .3], [1.3, 0]], bow=[[Z('p26', c19), 0], [Z('p26', c19, .6), .7]], talk=mth(c19, 'p26'), push=[[0, .9], [2.2, 1.6]], amb=.3)),
 HH(frame='flue', what='shut', start=c20, xf=.16, phase=3, tracks=dict(push=[[0, 0], [2.2, 1]])),
 HH(frame='flue', what='brush', day=1, start=c21, xf=.12, tracks=dict(push=[[0, 0], [2.4, .7]])),
 HH(frame='yard', start=c22, end=DUR, xf=.35, phase=14, tracks=dict(dawn=1, push=[[0, .1], [3.2, .7]]))]
for q in shots: q['start'] = round(q['start'], 3)
low = dict(y=1300, size=78, plate=True, color='white'); tx = lambda text, a, b, **k: dict(text=text, start=round(a, 2), end=round(b, 2), **{**low, **k})
texts = [
 tx('*Uyda* xotinim\nva *bolalarim.*', 0, c2, size=84, y=1370), tx('Eshik\n*ochilmayapti.*', c2 + .05, c3 - .02, size=84, y=1370), tx('*Kalitim* mashinada\nqoldi.', c3 + .05, c4 - .02, size=78, y=1380), tx('*USTA* o‘z kalitini\nsoldi.', c4 + .05, c5 + .55, size=80, y=1380),
 tx('Derazalarni\n*ochdik.*', c6 + .05, c7 - .02, size=80, y=1380), tx('Pechni *o‘chirdik.*', c7 + .05, c8 - .02, size=80, y=1450), tx('Hammasini *hovliga*\nolib chiqdik.', c8 + .05, c9 - .02, size=78, y=1380),
 tx('*Qor* yog‘yapti.', c9 + .1, c10 - .02, size=84, y=1430), tx('*Jimlik.*', S('p10'), e_('p10') + .55, size=92, y=1430), tx('Keyin *kichkinam*\nko‘zini ochdi:', c11 + .1, c12 - .02, size=78, y=1385),
 tx('«Dada, *SOVUQ.»*', c12 + .1, c13 - .02, size=92, y=1450), tx('Umrimda', c13 + .05, S('p16') - .02, size=84, y=1430), tx('bundan *yaxshi gap*\neshitmaganman.', S('p16'), c14 - .02, size=76, y=1390),
 tx('Shifokor aytdi:', c14 + .05, S('p18') - .02, size=78, y=1430), tx('«Yana *ozgina*\nkechiksangiz...»', S('p18'), c15 - .02, size=80, y=1380), tx('Gapini *tugatmadi.*', c15 + .05, c16 - .02, size=80, y=1430),
 tx('*Ustaga* qaradim:', c16 + .05, c17 - .02, size=80, y=1430), tx('«Nega darrov\n*AYTMADINGIZ?»*', c17 + .05, c18 - .02, size=84, y=1380), tx('*«Qo‘rqdim»,* dedi.', c18 + .05, S('p25') - .1, size=82, y=1430), tx('«Siz-chi?»', S('p25'), c19 - .02, size=96, y=1420),
 tx('*«Men ham.»*', S('p26'), c20 - .02, size=100, y=1420), tx('Is gazining\n*HIDI YO‘Q.*', c20 + .1, c21 - .02, size=96, y=1370), tx('Bugun *mo‘ringizni*\ntekshiring.', c21 + .05, c22 + .1, size=84, y=1380)]
a = lambda n, d=0.: round(s_(n) + d, 2); z = lambda n, d=0.: round(e_(n) + d, 2)
badges = [dict(kind='sub', start=a('p7', .1), end=a('p7', 1.95)), dict(kind='like', start=a('p17', .3), end=a('p17', 2.2))]
end = dict(start=round(YE + .20, 2), y=1270); pr = end['start'] + 1.05
sfx = [[.10, 'knock', .10], [1.30, 'knock', .12], [a('p5', .45), 'key', .06], [a('p5', 1.02), 'lock', .07], [round(c5 + .05, 2), 'door', .10], [round(c6 + .12, 2), 'door', .05], [end['start'], 'pop', .3], [round(pr, 2), 'tap', .6], [round(pr + .08, 2), 'chime', .24], [badges[0]['start'], 'pop', .10], [badges[1]['start'], 'pop', .10]]
# «sirli» tovush: sound_sirli.py. Taranglik eshik ochilguncha, keyin deyarli jimlik; "Sovuq"dan keyin siyrak, sekin pianino
h1 = z('p4', .44)
sirli = dict(
 hum=[[0, -30], [DUR, -30]],
 drone=[[0, 0], [c4, 2], [c6, 1], [c8, 0], [z('p8'), -4], [a('p9'), -20], [a('p11'), -22], [a('p13'), -26], [a('p15'), -14], [a('p17'), -8], [z('p20'), -6], [a('p22'), -6], [a('p25'), -14], [z('p26'), -12], [a('p27'), -6], [z('p27'), -8], [YE, -18], [DUR, -24]],
 swell=[[.05, z('p4', .1), 0], [a('p5', .1), z('p8', .1), 1], [a('p17'), z('p20', .1), -3]],
 heart=[[.10, z('p4', .1), 78, 85, -1]],
 hits=[dict(rise=[z('p4', .04), z('p4', .27)], hit=h1, g=-.5, tail=.26)],
 piano=[[a('p14', .95), 'D4', .34, 2.6], [z('p15', .05), 'A3', .28, 2.6], [z('p16', .05), 'F#4', .32, 3.0], [z('p16', .45), 'D4', .24, 2.6], [z('p20', .15), 'B3', .28, 2.8], [z('p22', .12), 'E4', .26, 2.6], [z('p25', .25), 'G3', .28, 3.0], [z('p26', .30), 'D4', .32, 3.0], [z('p26', .58), 'A3', .24, 3.0], [z('p29', .25), 'D4', .32, 3.0], [z('p29', .65), 'F#4', .28, 3.0], [z('p29', 1.55), 'A3', .26, 2.4]], piano_db=-15)
sc = dict(duration=DUR, fade_out=.3, part='5/5', sleeve=2.3, shots=shots, texts=texts, badges=badges, end_sub=end, sfx=sfx, voice={k: [[round(v[0], 2), round(v[1], 2)]] for k, v in T.items()}, sirli=sirli)
json.dump(sc, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'script.json'), 'w'), ensure_ascii=False, indent=1, default=float)
print('davomiylik', DUR, 'ovoz oxiri', VEND)
for q, r in zip(shots, shots[1:] + [dict(start=DUR)]): print(q['start'], round(r['start'] - q['start'], 2), q['set'], q.get('frame', ''), q.get('who', ''))
for q in texts: print(q['start'], round(q['end'] - q['start'], 2), q['text'].replace('\n', ' / '))
print(badges, end)
