/* Ajabo: small orthographic SDF ray marcher for the "temir" Short (hands, bars, table). Built and called by render.py. Units: cm. */
#include <math.h>
#include <stdlib.h>
typedef struct { float x, y, z; } v3;
static inline v3 V(float x, float y, float z) { v3 r = {x, y, z}; return r; }
static inline v3 add(v3 a, v3 b) { return V(a.x + b.x, a.y + b.y, a.z + b.z); }
static inline v3 sub(v3 a, v3 b) { return V(a.x - b.x, a.y - b.y, a.z - b.z); }
static inline v3 mul(v3 a, float s) { return V(a.x * s, a.y * s, a.z * s); }
static inline v3 had(v3 a, v3 b) { return V(a.x * b.x, a.y * b.y, a.z * b.z); }
static inline float dot(v3 a, v3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline float len(v3 a) { return sqrtf(dot(a, a)); }
static inline v3 nrm(v3 a) { return mul(a, 1.f / (len(a) + 1e-12f)); }
static inline float cl(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static inline float sst(float a, float b, float x) { x = cl((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); }
static inline v3 mixv(v3 a, v3 b, float t) { return add(mul(a, 1 - t), mul(b, t)); }
static inline float smin(float a, float b, float k) { float h = fmaxf(k - fabsf(a - b), 0) / k; return fminf(a, b) - h * h * k * .25f; }

/* noise */
static inline float hs(int x, int y, int z) { unsigned h = (unsigned)x * 374761393u + (unsigned)y * 668265263u + (unsigned)z * 2147483647u; h = (h ^ (h >> 13)) * 1274126177u; return (float)((h ^ (h >> 16)) & 0xffffff) / 16777215.f; }
static float vn(v3 p) {
    float fx = floorf(p.x), fy = floorf(p.y), fz = floorf(p.z); int i = fx, j = fy, k = fz; float x = p.x - fx, y = p.y - fy, z = p.z - fz;
    x = x * x * (3 - 2 * x); y = y * y * (3 - 2 * y); z = z * z * (3 - 2 * z);
#define L(a, b, t) ((a) + ((b) - (a)) * (t))
    return L(L(L(hs(i, j, k), hs(i + 1, j, k), x), L(hs(i, j + 1, k), hs(i + 1, j + 1, k), x), y), L(L(hs(i, j, k + 1), hs(i + 1, j, k + 1), x), L(hs(i, j + 1, k + 1), hs(i + 1, j + 1, k + 1), x), y), z);
}
static float fbm(v3 p) { return .5f * vn(p) + .27f * vn(mul(p, 2.1f)) + .15f * vn(mul(p, 4.3f)) + .08f * vn(mul(p, 8.7f)); }

/* round cones */
typedef struct { v3 a, ba; float r1, r2, l2, rr, a2, il2; } RC;
static RC mk(const float *a, const float *b) {
    RC c; c.a = V(a[0], a[1], a[2]); c.ba = sub(V(b[0], b[1], b[2]), c.a); c.r1 = a[3]; c.r2 = b[3]; c.l2 = dot(c.ba, c.ba); c.rr = c.r1 - c.r2; c.a2 = c.l2 - c.rr * c.rr; c.il2 = 1 / c.l2; return c;
}
static inline float rc(v3 p, const RC *c) {
    v3 pa = sub(p, c->a); float y = dot(pa, c->ba), z = y - c->l2; v3 t = sub(mul(pa, c->l2), mul(c->ba, y)); float x2 = dot(t, t), y2 = y * y * c->l2, z2 = z * z * c->l2;
    float k = (c->rr > 0 ? 1 : -1) * c->rr * c->rr * x2;
    if ((z > 0 ? 1 : -1) * c->a2 * z2 > k) return sqrtf(x2 + z2) * c->il2 - c->r2;
    if ((y > 0 ? 1 : -1) * c->a2 * y2 < k) return sqrtf(x2 + y2) * c->il2 - c->r1;
    return (sqrtf(x2 * c->a2 * c->il2) + y * c->rr) * c->il2 - c->r1;
}

/* hand: 5 fingers x 4 joints (x,y,z,r); palm cones; forearm cones; sleeve cones */
#define MP 16
static float J[5][4][4]; static RC F[5][3], P[MP], A[2], S[2]; static int nP; static v3 dorsal[5], sidev[5];
static float M[9], T[3], SC = 1, FLIP = 1; static int HAND = 0, CLIPZ = 0, NBAR = 0, TABLE = 0, SECT = 0; static float BAR[4][7], CLIPV = 0;
static v3 KEY = {-.45f, -.52f, .73f}; static float POOL[4] = {0, 0, 24, 0};
void set_hand(const float *j, const float *palm, int np, const float *arm, const float *slv, const float *m, const float *t, float sc, float flip, int clipz, float clipv) {
    for (int i = 0; i < 80; i++) ((float *)J)[i] = j[i];
    nP = np; for (int i = 0; i < np; i++) P[i] = mk(palm + 8 * i, palm + 8 * i + 4);
    for (int i = 0; i < 2; i++) { A[i] = mk(arm + 8 * i, arm + 8 * i + 4); S[i] = mk(slv + 8 * i, slv + 8 * i + 4); }
    for (int i = 0; i < 5; i++) {
        for (int k = 0; k < 3; k++) F[i][k] = mk(J[i][k], J[i][k + 1]);
        v3 u = nrm(F[i][2].ba), up = i == 0 ? nrm(V(-.42f, .10f, .9f)) : V(0, 0, 1); sidev[i] = nrm(V(u.y * up.z - u.z * up.y, u.z * up.x - u.x * up.z, u.x * up.y - u.y * up.x)); v3 s = sidev[i]; dorsal[i] = V(s.y * u.z - s.z * u.y, s.z * u.x - s.x * u.z, s.x * u.y - s.y * u.x);
    }
    for (int i = 0; i < 9; i++) M[i] = m[i];
    for (int i = 0; i < 3; i++) T[i] = t[i];
    SC = sc; FLIP = flip; CLIPZ = clipz; CLIPV = clipv; HAND = 1;
}
void set_scene(int hand, int nbar, const float *bars, int table, int sect, const float *pool) { HAND = hand; NBAR = nbar; TABLE = table; SECT = sect; for (int i = 0; i < nbar * 7; i++) ((float *)BAR)[i] = bars[i]; for (int i = 0; i < 4; i++) POOL[i] = pool[i]; }
static inline v3 toloc(v3 p) { p = V(p.x - T[0], p.y - T[1], p.z - T[2]); v3 q = V(M[0] * p.x + M[1] * p.y + M[2] * p.z, M[3] * p.x + M[4] * p.y + M[5] * p.z, M[6] * p.x + M[7] * p.y + M[8] * p.z); q.x *= FLIP; return mul(q, 1 / SC); }

static float nailmask(v3 q, int i, float *edge) {
    *edge = 0;
    v3 a = V(J[i][2][0], J[i][2][1], J[i][2][2]); v3 u = nrm(F[i][2].ba), w = sub(q, a); float L = sqrtf(F[i][2].l2), r = J[i][3][3]; float dz = dot(w, dorsal[i]); if (dz < 0) return 0;
    float s = dot(w, u), b = dot(w, sidev[i]); float c0 = L * .40f, c1 = L + r * .80f, bw = r * .74f; float x = (s - .5f * (c0 + c1)) / (.5f * (c1 - c0)), y = b / bw; float g = powf(x * x * x * x * fabsf(x) + 1e-9f, 1) + powf(fabsf(y), 3.2f);
    *edge = sst(.62f, .95f, g) * (1 - sst(1.0f, 1.12f, g)); return 1 - sst(.92f, 1.03f, g);
}
static float BND = 2;
static float handd(v3 p, int *mat, int fine) {
    v3 q = toloc(p);
    /* cheap bounds: hand sphere + arm */
    v3 c = V(-1, 8.5f, 1); float dh = len(sub(q, c)) - 12.6f; float da = rc(q, &S[0]), db = rc(q, &S[1]); float dsl = smin(da, db, 1.6f);
    float cut = q.y + 4.4f;
    if (mat) *mat = 0;
    if (dh > BND && dsl > BND) return fminf(dh, dsl) * SC * .95f;
    float d = 1e9f;
    if (cut < 3) {
        float y = q.y, th = atan2f(q.z - 2, q.x);
        float cuff = sst(-7.6f, -7.2f, y); float dis = cuff * (.10f + .035f * sinf(th * 34)) + (1 - cuff) * (.16f * sinf(y * 1.15f + 1.3f * sinf(th * 2) + .5f) * sinf(th * 1.5f + y * .35f) + .05f * sinf(y * 2.7f - th * 2)) - .10f * expf(-(y + 7.4f) * (y + 7.4f) * 9);
        float o = dsl - dis; float e = fabsf(o + .16f) - .16f; /* cloth shell */ d = smin(e, 1e9f, .1f); float k = .16f, m1 = fmaxf(k + d, 0), m2 = fmaxf(k + cut, 0); d = fminf(-k, fmaxf(d, cut)) + sqrtf(m1 * m1 + m2 * m2); if (cut < -4) d = o;
        if (mat) *mat = 1;
    }
    float arm = smin(rc(q, &A[0]), rc(q, &A[1]), 1.5f);
    float s = arm;
    if (dh < BND) {
        float pl = 1e9f; for (int i = 0; i < nP; i++) pl = i ? smin(pl, rc(q, &P[i]), .95f) : rc(q, &P[i]);
        pl = smin(pl, arm, 1.7f); s = pl;
        for (int i = 0; i < 5; i++) {
            float f = smin(rc(q, &F[i][0]), rc(q, &F[i][1]), .10f); f = smin(f, rc(q, &F[i][2]), .10f);
            float fd = 1 - sst(.12f, .48f, f);
            if (f < .5f) {
                for (int k = 1; k < 3; k++) {      /* joints: slight fullness and skin creases on top */
                    v3 j = V(J[i][k][0], J[i][k][1], J[i][k][2]), w = sub(q, j); v3 u = nrm(add(nrm(F[i][k - 1].ba), nrm(F[i][k].ba))); float a = dot(w, u), up = dot(nrm(w), dorsal[i]); float g = expf(-a * a * (k == 1 ? 2.6f : 6.f));
                    f -= fd * g * (k == 1 ? .035f : .018f); if (fine && up > .1f) f += fd * .024f * (k == 1 ? 1.f : .7f) * sst(.1f, .8f, up) * (.5f + .5f * cosf(a * (k == 1 ? 15.f : 21.f) + .5f * sinf(dot(w, sidev[i]) * 5 + i))) * expf(-a * a * (k == 1 ? 7.f : 16.f));
                }
                if (fine && f < .2f) { float e, n = nailmask(q, i, &e); float nf = 1 - sst(.06f, .19f, f); f += nf * (.030f * e - .012f * n); }
            }
            float b = smin(f, pl, i ? 1.0f : 1.2f); s = smin(s, b, .10f);
        }
        if (fine && s < .3f) s += (1 - sst(.1f, .29f, s)) * (.005f * (vn(mul(q, 9)) - .5f) + .03f * (vn(V(q.x * 1.6f, q.y * .55f, q.z)) - .5f));
    }
    if (s < d) { d = s; if (mat) *mat = 0; }
    d *= SC;
    if (CLIPZ) d = fmaxf(d, CLIPV - p.z);
    return d;
}
static inline float boxd(v3 p, const float *b) { v3 q = V(fabsf(p.x - b[0]) - b[3] + b[6], fabsf(p.y - b[1]) - b[4] + b[6], fabsf(p.z - b[2]) - b[5] + b[6]); v3 m = V(fmaxf(q.x, 0), fmaxf(q.y, 0), fmaxf(q.z, 0)); return len(m) + fminf(fmaxf(q.x, fmaxf(q.y, q.z)), 0) - b[6]; }
/* materials: 0 skin 1 sleeve 2 table 10+i bars */
static float map(v3 p, int *mat, int fine) {
    float d = 1e9f; int m = 2;
    if (HAND) d = handd(p, mat ? &m : 0, fine);
    for (int i = 0; i < NBAR; i++) { float b = boxd(p, BAR[i]); if (b < d) { d = b; m = 10 + i; } }
    if (TABLE && p.z < d) { d = p.z; m = 2; }
    if (mat) *mat = m; return d;
}
static v3 normal(v3 p, float e) { v3 a = V(1, -1, -1), b = V(-1, -1, 1), c = V(-1, 1, -1), d = V(1, 1, 1); v3 n = add(add(mul(a, map(add(p, mul(a, e)), 0, 1)), mul(b, map(add(p, mul(b, e)), 0, 1))), add(mul(c, map(add(p, mul(c, e)), 0, 1)), mul(d, map(add(p, mul(d, e)), 0, 1)))); return nrm(n); }
static float march(v3 o, v3 d, float t0, float t1, int *mat, int fine) { float t = t0; for (int i = 0; i < 170 && t < t1; i++) { float h = map(add(o, mul(d, t)), 0, fine); if (h < .0025f) { map(add(o, mul(d, t)), mat, 0); return t; } t += h * .86f; } return -1; }
static float shadow(v3 p, v3 l, float k, float tmax) { float r = 1, t = .06f; for (int i = 0; i < 48 && t < tmax; i++) { float h = map(add(p, mul(l, t)), 0, 0); r = fminf(r, .5f + .5f * k * h / t); if (r < 0) break; t += cl(h, .07f, 3); } r = cl(r, 0, 1); return r * r * (3 - 2 * r); }
static float occl(v3 p, v3 n, float r) { float o = 0, w = 1; for (int i = 1; i <= 5; i++) { float h = r * i / 5; o += w * fmaxf(0, h - map(add(p, mul(n, h)), 0, 0)); w *= .72f; } return cl(1 - 1.15f * o / r, 0, 1); }

/* the room as a light source: window behind, warm lamp upper left in front, dim indigo elsewhere */
static v3 env(v3 p, v3 d, float ro) {
    v3 c = mixv(V(.030f, .034f, .065f), V(.10f, .11f, .20f), sst(-.2f, 1, d.z));
    if (d.y > .02f) { float t = (62 - p.y) / d.y; float x = p.x + d.x * t, z = p.z + d.z * t; float s = 3 + 30 * ro; float w = sst(-s, s, 20 - fabsf(x)) * sst(-s, s, 20 - fabsf(z - 50)); c = add(c, mul(V(.62f, .68f, .86f), w * 1.05f)); }
    { float g = fmaxf(0, dot(d, nrm(V(-.50f, .10f, .86f)))); float e = 60 * (1 - ro) * (1 - ro) + 4; c = add(c, mul(V(1.0f, .80f, .56f), .95f * powf(g, e))); }
    { float g = fmaxf(0, dot(d, nrm(V(.55f, .45f, .70f)))); c = add(c, mul(V(.55f, .56f, .62f), .28f * powf(g, 10))); }
    return c;
}
static float pool(v3 p) { float x = (p.x - POOL[0]) / POOL[2], y = (p.y - POOL[1]) / POOL[2]; return POOL[3] + (1 - POOL[3]) * expf(-(x * x + y * y)); }
static v3 KC = {2.35f, 1.72f, 1.18f}, WC = {.34f, .42f, .80f};

static void shade(v3 p, v3 rd, int m, v3 *amb, v3 *key) {
    v3 L = nrm(KEY), W = nrm(V(.10f, .80f, .55f)), h = nrm(sub(L, rd)); float at = pool(p);
    *amb = *key = V(0, 0, 0);
    if (m == 0) {
        v3 n = normal(p, .012f), q = toloc(p); float ao = occl(p, n, 1.5f), nl = dot(n, L), sh = shadow(add(p, mul(n, .05f)), L, 9, 26); float fr = powf(1 - fmaxf(0, -dot(n, rd)), 4);
        v3 alb = V(.540f, .275f, .162f); float mot = fbm(mul(q, .9f)); alb = mul(alb, .86f + .30f * mot);
        float red = 0, nm = 0, ne = 0;
        for (int i = 0; i < 5; i++) { for (int k = 0; k < 4; k++) { v3 w = sub(q, V(J[i][k][0], J[i][k][1], J[i][k][2])); red += (k == 3 ? .8f : k == 1 ? .55f : .30f) * expf(-dot(w, w) / (k == 3 ? 1.1f : 1.0f)); } if (rc(q, &F[i][2]) < .2f) { float e; nm = fmaxf(nm, nailmask(q, i, &e)); ne = fmaxf(ne, e); } }
        alb = mixv(alb, V(.560f, .185f, .115f), cl(red * .55f, 0, .6f));
        alb = mixv(alb, V(.68f, .37f, .27f), nm * .85f); alb = mul(alb, 1 - .42f * ne);
        float df = cl(nl, 0, 1), wr = cl((nl + .38f) / 1.38f, 0, 1); v3 sss = V(fmaxf(wr * wr - df * .55f, 0) * .55f, fmaxf(wr * wr - df * .8f, 0) * .16f, fmaxf(wr * wr - df * .9f, 0) * .07f);
        *key = had(KC, had(alb, add(mul(V(df, df, df), sh), mul(sss, .35f + .65f * sh))));
        float rr = nm > .5f ? 70 : 20; float sp = powf(fmaxf(0, dot(n, h)), rr) * (nm > .5f ? .30f : .085f) * sh; *key = add(*key, mul(KC, sp)); *key = mul(*key, at);
        float hemi = .5f + .5f * n.z; v3 a = mul(mixv(V(.10f, .075f, .085f), V(.20f, .22f, .36f), hemi), .95f); *amb = mul(had(alb, a), .25f + .75f * ao);
        float wl = cl((dot(n, W) + .15f) / 1.15f, 0, 1); *amb = add(*amb, mul(had(add(alb, V(.05f, .06f, .08f)), WC), wl * ao * .95f)); *amb = add(*amb, mul(WC, fr * ao * .30f)); return;
    }
    if (m == 1) {
        v3 n = normal(p, .02f), q = toloc(p); float ao = occl(p, n, 1.8f), sh = shadow(add(p, mul(n, .06f)), L, 9, 22); float kn = vn(V(q.x * 9, q.y * 5, q.z * 9)); v3 alb = mul(V(.050f, .074f, .185f), .72f + .5f * kn); float fr = powf(1 - fmaxf(0, -dot(n, rd)), 3);
        *key = mul(had(KC, alb), cl((dot(n, L) + .15f) / 1.15f, 0, 1) * sh * fmaxf(at, .35f)); float wl = cl((dot(n, W) + .2f) / 1.2f, 0, 1); *amb = mul(had(alb, add(V(.24f, .27f, .42f), mul(WC, 1.5f * wl))), .3f + .7f * ao); *amb = add(*amb, mul(WC, fr * .10f * ao)); return;
    }
    if (m == 2) {
        float pw = 9.5f, yy = p.y / pw + 40.37f, id = floorf(yy), f = yy - id; v3 g = V(p.x * .10f + id * 17, p.y * 1.7f, id * 3); float gr = fbm(add(g, V(0, 1.2f * fbm(V(p.x * .05f, p.y * .25f, id)), 0))), fi = vn(V(p.x * .8f, p.y * 16, id));
        float gap = sst(.0f, .010f, f) * sst(.0f, .010f, 1 - f); v3 alb = mul(mixv(V(.0062f, .0086f, .026f), V(.019f, .025f, .064f), sst(.25f, .75f, gr)), (.86f + .28f * fi) * (.35f + .65f * gap) * (.88f + .24f * hs((int)id, 3, 5)));
        v3 n = nrm(V(.0f, .05f * (gr - .5f) + (f < .02f ? .25f : f > .98f ? -.25f : 0), 1)); float ao = occl(p, V(0, 0, 1), 4), sh = shadow(add(p, V(0, 0, .03f)), L, 7, 40);
        *key = add(mul(had(KC, alb), cl(dot(n, L), 0, 1) * sh * at * 1.25f), mul(KC, .035f * powf(fmaxf(0, dot(n, h)), 22) * sh * at));
        v3 r = sub(rd, mul(n, 2 * dot(rd, n))); r = nrm(r); v3 rc_ = V(0, 0, 0);
        for (int i = 0; i < 6; i++) {      /* satin reflection of the bars and the window */
            v3 d = nrm(add(r, mul(V(hs(i, (int)(p.x * 60), (int)(p.y * 60)) - .5f, hs(i + 9, (int)(p.x * 60), (int)(p.y * 60)) - .5f, 0), .16f))); int mm; float t = march(add(p, V(0, 0, .02f)), d, .02f, 14, &mm, 0);
            if (t > 0 && mm != 2) { v3 c = mm >= 10 ? (mm % 2 ? V(.13f, .075f, .035f) : V(.15f, .155f, .165f)) : V(.20f, .12f, .08f); rc_ = add(rc_, mul(c, .8f * expf(-t * .16f))); } else rc_ = add(rc_, mul(env(p, d, .5f), 1)); }
        float fre = .045f + .22f * powf(1 - fmaxf(0, -dot(n, rd)), 4); *amb = add(mul(had(alb, V(.60f, .72f, 1.15f)), .15f + .85f * ao), mul(rc_, fre / 6 * (.45f + .55f * gap) * (.7f + .6f * gr) * 1.6f)); return;
    }
    int bi = m - 10; const float *b = BAR[bi]; v3 n = normal(p, .03f), q = V(p.x - b[0], p.y - b[1], p.z - b[2]); float ao = occl(p, n, 3), sh = shadow(add(p, mul(n, .05f)), L, 9, 30); int front = SECT && n.y < -.7f;
    if (bi % 2 == 0) {                     /* brushed steel, brushing along x */
        float s1 = vn(V(q.x * .22f, q.y * 21, q.z * 21)), s2 = vn(V(q.x * .6f + 9, q.y * 46, q.z * 46)), s3 = vn(V(q.x * .07f + 30, q.y * 7, q.z * 7)); float br = .45f * s1 + .30f * s2 + .25f * s3; v3 c = V(0, 0, 0);
        for (int i = 0; i < 14; i++) { float u = (i + .5f) / 14 - .5f; v3 nn = nrm(add(n, V(.05f * (br - .5f), u * .85f + .16f * (s2 - .5f), n.z > .7f ? 0 : u * .5f))); v3 r = sub(rd, mul(nn, 2 * dot(rd, nn))); v3 e = env(p, nrm(r), .30f); c = add(c, mul(e, 1.f / 14)); }
        v3 F0 = V(.64f, .63f, .62f); float tone = .72f + .56f * br; *amb = mul(had(c, F0), tone * (.30f + .70f * ao) * 1.35f); *amb = add(*amb, mul(V(.030f, .031f, .034f), tone * ao));
        float ny = dot(n, h), an = expf(-powf((ny - 1) / .10f, 2)); *key = mul(had(KC, F0), (.15f * cl(dot(n, L), 0, 1) + .26f * an) * tone * sh * at);
        if (front) { float gr = fbm(mul(q, 2.6f)); *amb = mul(V(.050f, .058f, .078f), (.75f + .5f * gr) * (.6f + .4f * ao)); *key = mul(had(KC, V(.018f, .022f, .031f)), (.7f + .6f * gr) * sh * at); }
    } else {                               /* oak, grain along x */
        float wob = 1.3f * fbm(V(q.x * .07f, q.y * .32f, q.z * .32f + 7)) + .25f * vn(V(q.x * .35f, q.y * 1.1f, q.z)); float r = sqrtf((q.y + 2.2f) * (q.y + 2.2f) + (q.z + 7.5f) * (q.z + 7.5f)) + wob * 1.5f; float ph = r * 2.15f, a = ph - floorf(ph); float ring = sst(0, .72f, a) * (1 - sst(.86f, 1, a)); float po = vn(V(q.x * 1.1f, q.y * 30, q.z * 30)), fi = vn(V(q.x * .30f, q.y * 14, q.z * 14 + 4));
        v3 alb = mixv(V(.440f, .245f, .115f), V(.230f, .105f, .042f), ring * .80f); alb = mul(alb, (.80f + .40f * fi) * (1 - .38f * sst(.72f, .92f, po))); alb = mul(alb, .85f);
        *key = add(mul(had(KC, alb), cl(dot(n, L), 0, 1) * sh * at * .92f), mul(KC, .040f * powf(fmaxf(0, dot(n, h)), 26) * sh * at)); float wl = cl((dot(n, W) + .1f) / 1.1f, 0, 1);
        *amb = mul(had(alb, add(V(.20f, .21f, .30f), mul(WC, .55f * wl))), .25f + .75f * ao); v3 rr = sub(rd, mul(n, 2 * dot(rd, n))); *amb = add(*amb, mul(env(p, rr, .6f), .035f * ao));
        if (front) { *key = mul(*key, .30f); *amb = mul(had(alb, V(.20f, .19f, .22f)), .6f + .4f * ao); }
    }
}

/* out: h*w*7  = amb rgb, key rgb (linear, premultiplied by coverage), alpha.  pos: h*w*4 = world xyz of the centre sample, material (-1 none) */
void render(int w, int h, float cx, float cy, float s, float pitch, int ss, float yback, float *out, float *pos) {
    v3 rd = V(0, cosf(pitch), -sinf(pitch)), up = V(0, sinf(pitch), cosf(pitch));
#pragma omp parallel for schedule(dynamic, 4)
    for (int j = 0; j < h; j++) for (int i = 0; i < w; i++) {
        float *o = out + 7 * (j * w + i), acc[7] = {0}; if (pos) pos[4 * (j * w + i) + 3] = -1;
        for (int a = 0; a < ss * ss; a++) {
            float x = i + (a % ss + .5f) / ss, y = j + (a / ss + .5f) / ss; v3 ro = add(add(V((x - cx) / s, 0, 0), mul(up, (cy - y) / s)), mul(rd, -90)); float tmax = 190;
            int m; float t = march(ro, rd, 20, tmax, &m, 1); if (t < 0) continue; v3 p = add(ro, mul(rd, t)); if (m == 2 && p.y > yback) continue;
            v3 A_, K_; shade(p, rd, m, &A_, &K_); acc[0] += A_.x; acc[1] += A_.y; acc[2] += A_.z; acc[3] += K_.x; acc[4] += K_.y; acc[5] += K_.z; acc[6] += 1;
            if (pos && a == (ss * ss) / 2) { float *q = pos + 4 * (j * w + i); q[0] = p.x; q[1] = p.y; q[2] = p.z; q[3] = m; }
        }
        for (int k = 0; k < 7; k++) o[k] = acc[k] / (ss * ss);
    }
}
/* shadow of the hand (moved by off) on static points: out n*2 = key factor, ambient factor */
void cast(int n, const float *pos, const float *off, float *out) {
    v3 L = nrm(KEY), W = nrm(V(.05f, .70f, .70f)); int sb = NBAR, st = TABLE; NBAR = 0; TABLE = 0; int cz = CLIPZ; CLIPZ = 0; BND = 9;
#pragma omp parallel for schedule(dynamic, 256)
    for (int i = 0; i < n; i++) { const float *q = pos + 4 * i; if (q[3] < 0) { out[2 * i] = out[2 * i + 1] = 1; continue; } v3 p = V(q[0] - off[0], q[1] - off[1], q[2] - off[2] + .03f); out[2 * i] = shadow(p, L, 6, 60); float d = map(p, 0, 0); float c = .28f + .72f * (1 - expf(-fmaxf(d, 0) * .55f)); out[2 * i + 1] = c * (.72f + .28f * shadow(p, W, 2.2f, 45)); }
    NBAR = sb; TABLE = st; CLIPZ = cz; BND = 2;
}
