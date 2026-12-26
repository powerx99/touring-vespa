"""Karakter Kakek Racing (low-poly bersegi), pose 'berdiri' dan 'duduk'.
  python3 tools/buat_kakek.py   atau   blender -b -P tools/buat_kakek.py
Ukuran diambil dari gambar konsep (tampak depan). Menghadap +z, y = atas, meter.
"""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buat_jalan import Road, write_glb, export_blender, norm, sub, cross, dot
from buat_karakter import lin, add, mix, ik, tube, ball, tri

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'models', 'karakter')
KULIT, JAKET, JAKET2 = lin(0xc98f62), lin(0x10917c), lin(0x0c7565)
PUTIH, RAMBUT, CELANA = lin(0xf0eef2), lin(0xd9d5de), lin(0x4b546b)
TOPI, TOPI2, PET = lin(0x34364c), lin(0x555a72), lin(0x147f6b)
SEPATU, HITAM = lin(0x7c4b33), lin(0x17151c)
rnd = random.Random(7)

def loft(r, path, col, seg=10, jit=.0022, caps=True):
    """Permukaan bersegi (flat) dari cincin elips; path = [(pusat, lebar, tebal)]."""
    rings = []
    for k, (c, rx, rz) in enumerate(path):
        t = norm(sub(path[min(k+1, len(path)-1)][0], path[max(k-1, 0)][0]))
        u = norm(add((1, 0, 0), t, -t[0])); w = cross(u, t)
        if w[2] < 0: w = [-x for x in w]
        ring = []
        for i in range(seg):
            a = 2*math.pi*(i+.5*(seg % 4 != 0))/seg
            p = add(add(c, u, rx*math.cos(a)), w, rz*math.sin(a))
            j = jit if 0 < k < len(path)-1 and abs(math.cos(a)) > .05 else 0
            ring.append(tuple(p[n]+rnd.uniform(-j, j) for n in range(3)))
        rings.append(ring)
    for k in range(len(path)-1):
        mid = mix(path[k][0], path[k+1][0], .5)
        for i in range(seg):
            a, b = rings[k][i], rings[k][(i+1) % seg]
            c, d = rings[k+1][(i+1) % seg], rings[k+1][i]
            for t in ((a, b, c), (a, c, d)):
                r.poly('solid', list(t), col, out=sub([sum(p[n] for p in t)/3 for n in range(3)], mid))
    if caps:
        for k, o in ((0, 1), (len(path)-1, len(path)-2)):
            r.poly('solid', rings[k], col, out=sub(path[k][0], path[o][0]))
    return rings

def depan(r, x, y, lebih=.004):
    """z permukaan terdepan pada (x, y), untuk menempelkan ritsleting, emblem, dll."""
    d = r.b['solid']; best = None
    for k in range(0, len(d['i']), 3):
        a, b, c = (d['p'][i] for i in d['i'][k:k+3])
        den = (b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(den) < 1e-12: continue
        u = ((b[1]-c[1])*(x-c[0])+(c[0]-b[0])*(y-c[1]))/den
        v = ((c[1]-a[1])*(x-c[0])+(a[0]-c[0])*(y-c[1]))/den
        if u >= -1e-6 and v >= -1e-6 and u+v <= 1+1e-6:
            z = u*a[2]+v*b[2]+(1-u-v)*c[2]
            if best is None or z > best: best = z
    return (best if best is not None else .08)+lebih

def tempel(r, sudut, col, n=6, lebih=.004):
    """Segi empat (kiri-atas, kanan-atas, kanan-bawah, kiri-bawah) menempel di dada."""
    def P(i, j):
        t = mix((*sudut[0], 0), (*sudut[1], 0), i/n); b = mix((*sudut[3], 0), (*sudut[2], 0), i/n)
        q = mix(t, b, j/n)
        return (q[0], q[1], depan(badan, q[0], q[1], lebih))
    for i in range(n):
        for j in range(n):
            a, b, c, d = P(i, j), P(i+1, j), P(i+1, j+1), P(i, j+1)
            for t in ((a, b, c), (a, c, d)):
                if dot(cross(sub(t[1], t[0]), sub(t[2], t[0])), cross(sub(t[1], t[0]), sub(t[2], t[0]))) > 1e-12:
                    r.poly('solid', list(t), col, out=(0, 0, 1))

# ---------- badan + jaket ----------
def buat_badan():
    global badan
    r = Road(); badan = r
    O = lambda y, rx, rz, z=0: ((0, y, z), rx, rz)
    loft(r, [O(.865, .153, .11), O(.93, .138, .098), O(1.04, .12, .08), O(1.13, .118, .082), O(1.22, .137, .096),
             O(1.31, .158, .108), O(1.37, .172, .1), O(1.41, .165, .082), O(1.445, .1, .066), O(1.465, .056, .052)],
         JAKET, 12, jit=.004)
    loft(r, [O(.858, .156, .113), O(.898, .149, .108)], JAKET2, 12, jit=0, caps=False)
    r2 = Road()
    tempel(r2, [(-.052, 1.458), (.052, 1.458), (.004, 1.35), (-.004, 1.35)], KULIT, lebih=.005)
    tempel(r2, [(-.005, 1.35), (.005, 1.35), (.005, .88), (-.005, .88)], lin(0x6d8f8a), 14, .006)
    tempel(r2, [(-.006, 1.352), (.006, 1.352), (.005, 1.325), (-.005, 1.325)], PUTIH, 2, .01)
    for i in range(7):              # emblem kotak-kotak
        for j in range(4):
            x0, y0 = .034+i*.0095, 1.34-j*.0105
            tempel(r2, [(x0, y0), (x0+.0095, y0), (x0+.0095, y0-.0105), (x0, y0-.0105)],
                   HITAM if (i+j) % 2 else PUTIH, 1, .009)
    for k in r.b:
        base = len(r.b[k]['p'])
        for f in ('p', 'n', 'c'): r.b[k][f] += r2.b[k][f]
        r.b[k]['i'] += [i+base for i in r2.b[k]['i']]
    for s in (-1, 1):               # kerah
        a, b, c = (s*.03, 1.485, .045), (s*.085, 1.452, .06), (s*.02, 1.375, depan(r, s*.02, 1.375, .012))
        d = (s*.062, 1.49, -.01)
        tri(r, a, b, c, JAKET); tri(r, a, d, b, JAKET2)
    loft(r, [O(1.44, .05, .048), O(1.5, .043, .045), O(1.55, .048, .05)], KULIT, 8, jit=0, caps=False)
    return r

# ---------- kepala ----------
def buat_kepala():
    r = Road()
    prof = [(1.49, .028, .028, .05), (1.515, .058, .064, .028), (1.55, .08, .084, .01), (1.59, .092, .094, 0),
            (1.63, .095, .098, 0), (1.672, .092, .097, -.004), (1.712, .072, .078, -.008)]
    loft(r, [((0, y, z), rx, rz) for y, rx, rz, z in prof], KULIT, 12, jit=.0012)
    def permukaan(deg, y, tebal):
        y = min(max(y, prof[0][0]), prof[-1][0])
        for p, q in zip(prof, prof[1:]):
            if p[0] <= y <= q[0]: break
        t = (y-p[0])/(q[0]-p[0]); rx, rz, z = (p[i]+(q[i]-p[i])*t for i in (1, 2, 3))
        a = math.radians(deg)
        if y < 1.55 and tebal: rx = max(rx, .074)     # dagu janggut membulat
        return ((rx+tebal)*math.sin(a), y, z+(rz+tebal)*math.cos(a))
    # janggut: tinggi di cambang, turun di bawah mulut
    kol = [-100, -78, -56, -36, -18, 0, 18, 36, 56, 78, 100]
    atas = [1.62, 1.6, 1.575, 1.545, 1.532, 1.53, 1.532, 1.545, 1.575, 1.6, 1.62]
    bawah = [1.565, 1.51, 1.468, 1.442, 1.43, 1.426, 1.43, 1.442, 1.468, 1.51, 1.565]
    def B(i, j):
        y = atas[i]+(bawah[i]-atas[i])*j/3
        tebal = (.008, .028, .033, .012)[j]+rnd.uniform(-.003, .003)
        p = permukaan(kol[i], y, tebal)
        if y < 1.5: p = (p[0], y, max(p[2], .094*math.cos(math.radians(kol[i])*.8)))
        return p
    g = [[B(i, j) for j in range(4)] for i in range(len(kol))]
    for i in range(len(kol)-1):
        for j in range(3):
            for t in ((g[i][j], g[i+1][j], g[i+1][j+1]), (g[i][j], g[i+1][j+1], g[i][j+1])):
                m = [sum(p[n] for p in t)/3 for n in range(3)]
                r.poly('solid', list(t), RAMBUT if j == 0 else PUTIH, out=(m[0], -.02, m[2]))
    for s in (-1, 1):
        # kumis, mata, alis, telinga, rambut samping
        loft(r, [((s*.002, 1.566, .107), .012, .01), ((s*.028, 1.565, .112), .016, .012),
                 ((s*.064, 1.548, .09), .003, .003)], PUTIH, 6, jit=0)
        ball(r, (s*.04, 1.624, .094), .0105, .012, .008, HITAM, seg=8, rings=5)
        ball(r, (s*.037, 1.629, .102), .003, .003, .002, (1, 1, 1), 'glow', 6, 4)
        loft(r, [((s*.016, 1.658, .1), .006, .006), ((s*.042, 1.668, .102), .007, .007),
                 ((s*.068, 1.66, .09), .003, .003)], PUTIH, 6, jit=0)
        loft(r, [((s*.096, 1.585, -.008), .008, .012), ((s*.108, 1.622, -.012), .011, .026),
                 ((s*.103, 1.645, -.015), .006, .016)], KULIT, 6, jit=0)
        for x, y, z, rr in ((.088, 1.662, .022, .022), (.094, 1.645, -.035, .032), (.082, 1.61, -.055, .034)):
            ball(r, (s*x, y, z), rr*.7, rr*1.1, rr, RAMBUT, seg=6, rings=4)
        # kacamata
        pusat = (s*.042, 1.621, .114)
        pts = [(pusat[0]+.031*math.cos(a*math.pi/7), pusat[1]+.028*math.sin(a*math.pi/7), .114) for a in range(15)]
        for a, b in zip(pts, pts[1:]): tube(r, a, b, .0024, .0024, HITAM, seg=5, cap=False)
        tube(r, (s*.072, 1.63, .114), (s*.105, 1.634, .06), .0028, .0028, HITAM, seg=5, cap=False)
        tube(r, (s*.105, 1.634, .06), (s*.11, 1.628, -.01), .0028, .0028, HITAM, seg=5, cap=False)
    tube(r, (-.012, 1.628, .116), (.012, 1.628, .116), .003, .003, HITAM, seg=5, cap=False)
    ball(r, (0, 1.63, -.06), .082, .072, .055, RAMBUT, seg=8, rings=5)
    # hidung bersegi
    a, t = (0, 1.64, .096), (0, 1.582, .132)
    for s in (-1, 1):
        sayap, dasar = (s*.022, 1.578, .094), (0, 1.568, .1)
        tri(r, a, t, sayap, KULIT); tri(r, t, dasar, sayap, KULIT)
    # mulut tersenyum
    pts = [(-.034, 1.546, .097), (-.016, 1.537, .109), (0, 1.535, .112), (.016, 1.537, .109), (.034, 1.546, .097)]
    for p, q in zip(pts, pts[1:]): tube(r, p, q, .0036, .0036, lin(0x7a3430), seg=6, cap=False)
    # topi: 8 panel, panel depan lebih terang, pet hijau
    n = len(r.b['solid']['c'])
    loft(r, [((0, 1.668, -.006), .102, .11), ((0, 1.722, -.008), .1, .106), ((0, 1.762, -.012), .075, .082),
             ((0, 1.78, -.014), .022, .024)], TOPI, 8, jit=0)
    d = r.b['solid']
    for k in range(n, len(d['c'])):
        if d['n'][k][2] > .7 and abs(d['n'][k][0]) < .3: d['c'][k] = (*TOPI2, 1)
    def brim(i, luar, dy):
        a = math.radians(-66+i*22); rr = 1+(.62*math.cos(a*1.3) if luar else 0)
        return (.103*math.sin(a)*(1.04 if luar else 1), 1.681+dy-(.012 if luar else 0), -.006+.108*math.cos(a)*rr)
    for i in range(6):
        for dy, arah in ((0, 1), (-.012, -1)):
            r.poly('solid', [brim(i, 0, dy), brim(i+1, 0, dy), brim(i+1, 1, dy), brim(i, 1, dy)], PET, out=(0, arah, .1*arah))
        r.poly('solid', [brim(i, 1, 0), brim(i+1, 1, 0), brim(i+1, 1, -.012), brim(i, 1, -.012)], PET, out=(0, 0, 1))
    loft(r, [((0, 1.668, -.006), .105, .113), ((0, 1.686, -.006), .105, .113)], PET, 8, jit=0, caps=False)
    for dd in r.b.values():
        for k in range(len(dd['p'])):
            if k >= (n if dd is r.b['solid'] else 10**9):
                p = dd['p'][k]; dd['p'][k] = (p[0], p[1]+.01, p[2])
    return r

# ---------- tangan, lengan, kaki ----------
def tangan(r, w, d, s):
    P = lambda jauh, samping=0, muka=0: add(add(add(w, d, jauh), (s, 0, 0), samping), (0, 0, 1), muka)
    loft(r, [(P(0), .023, .026), (P(.045), .026, .044), (P(.095), .02, .046)], KULIT, 6, jit=.001)
    for z, p in ((-.032, .07), (-.011, .085), (.011, .087), (.032, .075)):
        loft(r, [(P(.092, 0, z), .012, .011), (P(.092+p*.55, -.006, z), .011, .01),
                 (P(.092+p, -.022, z), .008, .008)], KULIT, 5, jit=0)
    loft(r, [(P(.025, -.008, .032), .016, .016), (P(.07, -.022, .062), .013, .013),
             (P(.108, -.03, .068), .008, .008)], KULIT, 5, jit=0)

def lengan_kaki(r, sit, T, hip):
    for s in (-1, 1):
        sh = T((s*.18, 1.385, -.005))
        if sit:
            target = (s*.25, 1.0, .5)
            siku, wrist = ik(sh, target, .3, .265, (s, -.5, -.3))
        else:
            siku, wrist = (s*.248, 1.12, -.012), (s*.31, .9, .012)
        rings = loft(r, [(add(sh, (-s*.05, .012, 0)), .036, .045), (add(sh, (s*.006, -.018, 0)), .056, .058),
                         (mix(sh, siku, .55), .042, .044), (siku, .037, .038), (mix(siku, wrist, .45), .036, .035),
                         (mix(siku, wrist, .9), .028, .028)], JAKET, 8, jit=.003)
        loft(r, [(mix(siku, wrist, .87), .033, .033), (wrist, .032, .032)], JAKET2, 8, jit=0)
        i = max(range(8), key=lambda i: sum(dot(sub(g[i], rings[1][0]), (s*.7, 0, .7)) for g in rings[2:3]))
        arah = norm((s*.65, .1 if sit else 0, .75))
        if sit: arah = norm((s*.8, .6, .1))
        for k in range(1, len(rings)-1):   # garis putih lengan
            j = lambda k: (i+1) % 8 if dot(sub(rings[k][(i+1) % 8], rings[k][i]), arah) > 0 else (i-1) % 8
            keluar = lambda p: add(p, arah, .0035)
            a, b = keluar(rings[k][i]), keluar(rings[k+1][i])
            c, e = keluar(mix(rings[k+1][i], rings[k+1][j(k+1)], .5)), keluar(mix(rings[k][i], rings[k][j(k)], .5))
            tri(r, a, b, c, PUTIH); tri(r, a, c, e, PUTIH)
        tangan(r, wrist, norm(sub(wrist, siku)), s)

        h0 = add(hip, (s*.078, -.02, 0))
        if sit:
            lutut, mk = ik(h0, (s*.16, .11, .5), .43, .41, (s*.12, .4, 1))
        else:
            lutut, mk = (s*.108, .475, .004), (s*.152, .1, -.008)
        loft(r, [(add(h0, (0, .05, 0)), .074, .082), (mix(h0, lutut, .3), .07, .075), (mix(h0, lutut, .75), .052, .056),
                 (lutut, .048, .05), (mix(lutut, mk, .3), .05, .054), (mix(lutut, mk, .65), .039, .042),
                 (mk, .039, .042)], CELANA, 8, jit=.004)
        x, y, z = mk
        loft(r, [((x, y+.02, z), .032, .038), ((x, y-.045, z-.005), .044, .05)], SEPATU, 8, jit=0)
        loft(r, [((x-s*.008, y-.062, z-.06), .028, .03), ((x, y-.058, z-.02), .05, .045),
                 ((x+s*.018, y-.068, z+.07), .056, .036), ((x+s*.034, y-.082, z+.14), .04, .022)], SEPATU, 8, jit=.002)
        loft(r, [((x-s*.008, y-.095, z-.065), .032, .008), ((x, y-.097, z-.02), .054, .009),
                 ((x+s*.018, y-.097, z+.07), .06, .009), ((x+s*.034, y-.099, z+.145), .042, .007)], lin(0x3d2418), 8, jit=0)

def gabung(r, sumber, geser, lean=0, pivot=(0, .9, 0)):
    ca, sa = math.cos(lean), math.sin(lean)
    for k, d in sumber.b.items():
        base = len(r.b[k]['p'])
        def rot(v): return (v[0], v[1]*ca-v[2]*sa, v[1]*sa+v[2]*ca)
        r.b[k]['p'] += [add(add(rot(sub(p, pivot)), pivot), geser) for p in d['p']]
        r.b[k]['n'] += [rot(n) for n in d['n']]
        r.b[k]['c'] += d['c']; r.b[k]['i'] += [i+base for i in d['i']]

def kakek(r, pose):
    rnd.seed(7)
    sit = pose == 'duduk'
    hip = (0, .64, 0) if sit else (0, .9, 0)
    lean = .22 if sit else 0
    geser = sub(hip, (0, .9, 0))
    def T(p):
        v = sub(p, (0, .9, 0))
        return add(hip, (v[0], v[1]*math.cos(lean)-v[2]*math.sin(lean), v[1]*math.sin(lean)+v[2]*math.cos(lean)))
    O = lambda y, rx, rz: (add(hip, (0, y, 0)), rx, rz)
    loft(r, [O(-.1, .04, .04), O(-.06, .125, .076), O(.0, .14, .086), O(.05, .11, .07)], CELANA, 12)
    gabung(r, buat_badan(), geser, lean)
    leher = T((0, 1.5, 0))
    kepala = buat_kepala()
    for d in kepala.b.values():
        d['p'] = [(p[0]*1.06, 1.5+(p[1]-1.5)*1.04, p[2]*1.05) for p in d['p']]
    gabung(r, kepala, sub(leher, (0, 1.5, 0)))
    lengan_kaki(r, sit, T, hip)

if __name__ == '__main__':
    try:
        import bpy; export = export_blender
    except ImportError:
        export = write_glb
    for pose in ('berdiri', 'duduk'):
        r = Road(); kakek(r, pose)
        p = os.path.abspath(os.path.join(OUT, f'kakek-{pose}.glb'))
        export(p, r)
        print(pose, sum(len(d['i']) for d in r.b.values())//3, 'segitiga,', os.path.getsize(p)//1024, 'KB')
