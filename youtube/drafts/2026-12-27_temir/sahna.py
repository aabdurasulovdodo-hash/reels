# -*- coding: utf-8 -*-
"""3D model of the hand, bars and table for render.py (geometry in cm, drawn by nur.c)."""
import os, math, ctypes, subprocess, hashlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); D = '/tmp/yt/temir/'
fp = lambda a: np.ascontiguousarray(a, np.float32).ctypes.data_as(ctypes.POINTER(ctypes.c_float))
def lib():
    src = HERE + '/nur.c'; h = hashlib.md5(open(src, 'rb').read()).hexdigest()[:10]; so = D + f'nur_{h}.so'; os.makedirs(D, exist_ok=True)
    if not os.path.exists(so): subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-fopenmp', '-shared', '-fPIC', '-o', so, src, '-lm'], check=True)
    l = ctypes.CDLL(so); l.tag = h; return l
F32 = ctypes.c_float
#        MCP x,y   z(rest) splay  phalanges        radii
FING = [((-3.05, 8.75), 1.62, -6.5, (4.5, 2.65, 1.75), (1.02, .92, .82, .70)),
        ((-.95, 9.25), 1.72, -.5, (4.95, 3.0, 1.85), (1.05, .95, .84, .71)),
        ((1.15, 8.85), 1.62, 5.0, (4.6, 2.85, 1.85), (1.0, .90, .80, .68)),
        ((3.05, 7.85), 1.42, 13.0, (3.55, 2.05, 1.65), (.88, .77, .69, .59))]
def joints(p):
    """p = 0 resting flat, 1 hovering relaxed. five fingers x four joints (x, y, z, r); thumb first"""
    J = np.zeros((5, 4, 4), np.float32); mix = lambda a, b: np.array(a) * (1 - p) + np.array(b) * p
    J[0] = np.stack([mix((-2.3, 2.9, 1.35, 1.32), (-2.3, 2.9, 1.25, 1.32)), mix((-4.6, 5.5, 1.12, 1.02), (-4.45, 5.6, .8, 1.02)), mix((-6.75, 7.75, .92, .92), (-5.95, 8.2, .35, .92)), mix((-8.05, 9.5, .74, .74), (-6.95, 10.15, -.05, .74))])
    for i, ((x, y), z, sp, ph, r) in enumerate(FING):
        th = math.radians(sp * (1 - .35 * p)); q = np.array([x, y, z]); J[i + 1, 0] = (*q, r[0]); a = 0
        rest = (math.degrees(math.asin((z - 1.10) / ph[0])), 5.0, 4.0 + (r[2] - r[3]) * 12); hov = (9 + 1.5 * i, 13 + 2 * i, 9)
        for k in range(3):
            a += (rest[k] - (rest[k - 1] if k else 0)) * (1 - p) + hov[k] * p; ar = math.radians(a); q = q + ph[k] * np.array([math.sin(th) * math.cos(ar), math.cos(th) * math.cos(ar), -math.sin(ar)]); J[i + 1, k + 1] = (*q, r[k + 1])
        if p < 1: J[i + 1, 1:, 2] = J[i + 1, 1:, 2] * p + np.maximum(J[i + 1, 1:, 2], np.array(r[1:]) * .97) * (1 - p)
    return J
PALM = [(-1.5, .9, 1.75, 1.45, -3.0, 8.5, 1.62, 1.02), (-.5, .9, 1.9, 1.45, -.95, 9.0, 1.75, 1.04), (.6, .9, 1.85, 1.45, 1.15, 8.6, 1.64, 1.0), (1.5, 1.0, 1.7, 1.4, 2.95, 7.6, 1.42, .95),
        (-1.6, 1.5, 1.35, 1.45, -3.9, 5.2, 1.15, 1.12), (2.2, 1.8, 1.25, 1.3, 3.0, 6.2, 1.12, 1.12), (0, 3.5, 1.35, 1.5, 0, 6.6, 1.3, 1.45)]
def hand(l, p, M, t, sc=.93, flip=1, clip=None, rise=22, armyaw=0):
    a, b = math.radians(rise), math.radians(armyaw); u = np.array([-math.sin(b) * math.cos(a), -math.cos(b) * math.cos(a), math.sin(a)]); w = np.array([0, .3, 1.85]); e = w + 46 * u
    arm = [(w[0] - 1.15, w[1], w[2], 1.62, e[0] - 1.5, e[1], e[2], 3.6), (w[0] + 1.15, w[1], w[2], 1.55, e[0] + 1.5, e[1], e[2], 3.5)]; slv = [(w[0] - 1.2, w[1], w[2], 2.15, e[0] - 1.6, e[1], e[2], 5.0), (w[0] + 1.2, w[1], w[2], 2.10, e[0] + 1.6, e[1], e[2], 4.9)]
    l.set_hand(fp(joints(p)), fp(PALM), len(PALM), fp(arm), fp(slv), fp(M), fp(t), F32(sc), F32(flip), int(clip is not None), F32(clip or 0))
def basis(deg):
    """world -> local for a palm-down hand whose fingers point at angle deg in the table plane (0 = +X, -90 = towards the viewer)"""
    a = math.radians(deg); f = np.array([math.cos(a), math.sin(a), 0]); z = np.array([0, 0, 1.]); return np.stack([np.cross(f, z), f, z])
def render(l, w, h, cx, cy, s, pitch, ss=2, yback=1e9):
    o = np.zeros((h, w, 7), np.float32); p = np.zeros((h, w, 4), np.float32); l.render(w, h, F32(cx), F32(cy), F32(s), F32(math.radians(pitch)), ss, F32(yback), fp(o), fp(p)); return o, p
def cast(l, pos, off):
    o = np.zeros(pos.shape[:2] + (2,), np.float32); q = np.ascontiguousarray(pos, np.float32); l.cast(q.shape[0] * q.shape[1], fp(q), fp(np.array(off, np.float32)), fp(o)); return o
def scene(l, hand=0, bars=(), table=0, sect=0, pool=(0, 0, 24, .12)): l.set_scene(hand, len(bars), fp(np.array(bars if len(bars) else [[0] * 7], np.float32)), table, sect, fp(pool))
def tone(x): x = np.maximum(x, 0); x = x * (1 + x * .06) / (1 + x * .55) * 1.12; return np.clip(x, 0, 1) ** (1 / 2.2)
