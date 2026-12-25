"""python3 muqova.py 1 cover.jpg  -> "MANZIL" muqovasi (5 qismda bir uslub)"""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../render'))
import reel, sets; from sets4 import *
n = sys.argv[1]; sets.SS = 1.
shot = dict(set='T', frame='front', phase=.80, tracks=dict(look=1, shock=.8, eyes=1, lean=.2, push=.1)); f = sets.SETS['T'](shot).frame(.1, 3., 7)
sc = dict(texts=[dict(text='*MANZIL*', start=0, end=9, y=1130, size=200, color='white'), dict(text=f'{n}-qism', start=0, end=9, y=1390, size=100, color='white', plate=True)]); f[1050:] *= .75
reel.draw_texts(f, sc, 1.); cv2.imwrite(sys.argv[2], to8(f)[..., ::-1], [1, 93])
