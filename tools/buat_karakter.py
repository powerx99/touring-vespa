"""4 karakter pilihan (low-poly, 2 material: solid + glow), pose 'berdiri' dan 'duduk'.
  python3 tools/buat_karakter.py   atau   blender -b -P tools/buat_karakter.py
Menghadap +z, y = atas, satuan meter, kaki/dudukan dijelaskan di bawah.
Pose berdiri: telapak di y=0. Pose duduk: pinggul di (0, 0.64, 0), tinggi badan sekitar 1,75, tangan di depan untuk setang.
Butuh buat_jalan.py di folder yang sama (kelas Road dan penulis GLB).
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buat_jalan import Road, write_glb, export_blender, norm, sub, cross, dot

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'models', 'karakter')

def lin(h):  # warna sRGB hex -> linear
    return tuple(((h >> s & 255)/255)**2.2 for s in (16, 8, 0))

def add(a, b, k=1): return tuple(a[i]+b[i]*k for i in range(3))

def smooth(r, mat, pts, ns, col):
    out = [sum(n[i] for n in ns) for i in range(3)]
    d = r.b[mat]; s = len(d['p'])
    r.poly(mat, pts, col, out=out)
    for k in range(s, len(d['p'])):
        d['n'][k] = ns[pts.index(d['p'][k])]

def ball(r, c, rx, ry, rz, col, mat='solid', seg=10, rings=6, top=0.0, bot=1.0):
    """Elipsoid; top/bot = bagian lintang (0 = kutub atas, 1 = kutub bawah)."""
    def v(i, j):
        t = math.pi*(top+(bot-top)*j/rings); a = 2*math.pi*i/seg
        u = (math.sin(t)*math.cos(a), math.cos(t), math.sin(t)*math.sin(a))
        return (c[0]+u[0]*rx, c[1]+u[1]*ry, c[2]+u[2]*rz), tuple(norm((u[0]/rx, u[1]/ry, u[2]/rz)))
    for j in range(rings):
        for i in range(seg):
            q = [v(i, j), v(i+1, j), v(i+1, j+1), v(i, j+1)]
            if top == 0 and j == 0: q.pop(1)
            elif bot == 1 and j == rings-1: q.pop(2)
            smooth(r, mat, [p for p, _ in q], [n for _, n in q], col)

def tube(r, a, b, r0, r1, col, mat='solid', seg=8, cap=True):
    d = norm(sub(b, a))
    u = norm(cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0))); w = cross(d, u)
    def v(c, rad, i):
        t = 2*math.pi*i/seg
        n = tuple(u[k]*math.cos(t)+w[k]*math.sin(t) for k in range(3))
        return add(c, n, rad), n
    for i in range(seg):
        q = [v(a, r0, i), v(a, r0, i+1), v(b, r1, i+1), v(b, r1, i)]
        smooth(r, mat, [p for p, _ in q], [n for _, n in q], col)
    if cap:
        ball(r, a, r0, r0, r0, col, mat, seg, 4)
        ball(r, b, r1, r1, r1, col, mat, seg, 4)

def tri(r, a, b, c, col, mat='solid'):
    """Segitiga dua sisi (telinga, jubah, sayap)."""
    n = cross(sub(b, a), sub(c, a))
    r.poly(mat, [a, b, c], col, out=n)
    r.poly(mat, [a, b, c], col, out=[-x for x in n])

# ---------- tubuh manusia: permukaan menyatu (loft) ----------
def loft(r, path, col, seg=12, mat='solid', caps=True):
    """path = [(pusat, lebar, tebal)]; penampang elips tegak lurus arah jalur."""
    rings = []
    for k, (c, rx, rz) in enumerate(path):
        t = norm(sub(path[min(k+1, len(path)-1)][0], path[max(k-1, 0)][0]))
        u = norm(add((1, 0, 0), t, -t[0])); w = cross(u, t)
        if dot(w, (0, t[2], t[1]) if abs(t[1]) > abs(t[2]) else (0, 1, 0)) < 0: w = [-x for x in w]
        rings.append([add(add(c, u, rx*math.cos(2*math.pi*i/seg)), w, rz*math.sin(2*math.pi*i/seg))
                      for i in range(seg)])
    def nrm(k, i):
        du = sub(rings[k][(i+1) % seg], rings[k][(i-1) % seg])
        dv = sub(rings[min(k+1, len(path)-1)][i], rings[max(k-1, 0)][i])
        n = norm(cross(du, dv))
        if dot(n, sub(rings[k][i], path[k][0])) < 0: n = [-x for x in n]
        return tuple(n)
    for k in range(len(path)-1):
        for i in range(seg):
            q = [(k, i), (k, (i+1) % seg), (k+1, (i+1) % seg), (k+1, i)]
            smooth(r, mat, [rings[a][b] for a, b in q], [nrm(a, b) for a, b in q], col)
    if caps:
        for k, o in ((0, 1), (len(path)-1, len(path)-2)):
            r.poly(mat, rings[k], col, out=sub(path[k][0], path[o][0]))

def ik(a, b, l1, l2, bend):
    """Titik sendi (siku/lutut) antara a dan b, menekuk ke arah `bend`."""
    v = sub(b, a); d = min(math.sqrt(dot(v, v)), (l1+l2)*.999); v = norm(v)
    x = (l1*l1-l2*l2+d*d)/(2*d); h = math.sqrt(max(l1*l1-x*x, 0))
    side = norm(add(bend, v, -dot(bend, v)))
    return add(add(a, v, x), side, h), add(a, v, d)

def mix(a, b, t): return tuple(a[i]+(b[i]-a[i])*t for i in range(3))

def body(r, pose, o, female=False):
    sit = pose == 'duduk'
    hip = (0, .64, 0) if sit else (0, .9, 0)
    lean = .24 if sit else 0
    def T(x, y, z=0):      # titik badan; y = tinggi saat berdiri
        h = y-.9
        return (x, hip[1]+h*math.cos(lean)-z*math.sin(lean), hip[2]+h*math.sin(lean)+z*math.cos(lean))
    sw, ww, hw = (.165, .108, .168) if female else (.205, .132, .155)
    # batang tubuh: celana (pinggul) lalu baju
    loft(r, [(T(0, .83), .07, .06), (T(0, .88), hw*.92, .1), (T(0, .96), hw, .11), (T(0, 1.02), ww*1.12, .09)], o['celana'], 14)
    loft(r, [(T(0, 1.0), ww*1.16, .095), (T(0, 1.07), ww, .085), (T(0, 1.18), ww*1.12, .095),
             (T(0, 1.29, .008), sw*.86, .122 if female else .115), (T(0, 1.37), sw*.93, .105),
             (T(0, 1.43), sw*.95, .082), (T(0, 1.475), sw*.55, .065), (T(0, 1.5), .06, .055)], o['baju'], 14)
    loft(r, [(T(0, 1.0), ww*1.2, .1), (T(0, 1.045), ww*1.1, .094)], o['aksen'], 14, caps=False)
    loft(r, [(T(0, 1.47), .052, .052), (T(0, 1.53), .046, .048), (T(0, 1.59), .05, .052)], o['kulit'], 10)
    for s in (-1, 1):
        h0 = add(hip, (s*.088, -.005, 0))
        ankle = (s*.17, .1, .5) if sit else (s*.11, .085, 0)
        knee, ankle = ik(h0, ankle, .42, .41, (s*.12, .4, 1) if sit else (0, 0, 1))
        loft(r, [(add(h0, (0, .03, 0)), .075, .08), (mix(h0, knee, .35), .077, .082), (mix(h0, knee, .78), .056, .06),
                 (knee, .052, .055), (mix(knee, ankle, .28), .058, .064), (mix(knee, ankle, .65), .044, .047),
                 (ankle, .038, .04)], o['celana'])
        ball(r, knee, .055, .056, .058, o['celana'], seg=10, rings=6)
        ax, ay, az = ankle
        loft(r, [((ax, ay-.04, az-.075), .03, .025), ((ax, ay-.03, az-.04), .052, .055), ((ax, ay-.035, az+.04), .055, .048),
                 ((ax, ay-.052, az+.13), .048, .03), ((ax, ay-.058, az+.17), .025, .018)], o['sepatu'], 10)
        loft(r, [((ax, ay+.075, az), .048, .052), ((ax, ay-.02, az), .047, .052)], o['sepatu'], 10)
        sh = T(s*(sw-.02), 1.41)
        target = (s*.24, .99, .5) if sit else T(s*(sw+.1), .87, .03)
        elbow, wrist = ik(sh, target, .3, .265, (s*1, -.5, -.3) if sit else (s*.3, 0, -1))
        up = mix(sh, elbow, .55)
        loft(r, [(add(sh, (-s*.035, .015, 0)), .04, .045), (add(sh, (s*.008, -.005, 0)), .062, .062), (up, .045, .047),
                 (elbow, .037, .038)], o['baju'])
        loft(r, [(elbow, .038, .039), (mix(elbow, wrist, .3), .041, .04), (wrist, .026, .022)], o['lengan'])
        ball(r, elbow, .038, .038, .038, o['baju'], seg=8, rings=5)
        d = norm(sub(wrist, elbow))
        palm = add(wrist, d, .045); tip = add(wrist, d, .14)
        loft(r, [(wrist, .026, .022), (palm, .043, .022), (add(wrist, d, .09), .038, .02), (tip, .018, .012)], o['sarung'], 10)
        loft(r, [(add(wrist, d, .025), .018, .018), (add(add(wrist, d, .075), (-s*.048, 0, .012)), .011, .011)], o['sarung'], 8)
    head = add(T(0, 1.6), (0, .035, .012))
    face(r, head, o, female)
    return head, T(0, 1.33), T(0, 1.32, -.13)

def face(r, c, o, female):
    H = lambda x, y, z: add(c, (x, y, z))
    jaw = .9 if female else 1.0
    loft(r, [(H(0, -.128, .045), .006, .008), (H(0, -.118, .044), .025*jaw, .034), (H(0, -.1, .03), .048*jaw, .058), (H(0, -.065, .012), .068*jaw, .082),
             (H(0, -.025, .002), .08, .093), (H(0, .02, 0), .084, .098), (H(0, .065, -.004), .082, .096),
             (H(0, .1, -.008), .062, .076), (H(0, .12, -.012), .02, .028)], o['kulit'], 16)
    for s in (-1, 1):
        ball(r, H(s*.033, .006, .091), .019, .0105, .009, (.8, .8, .8), seg=8, rings=5)
        ball(r, H(s*.033, .006, .099), .0085, .0095, .004, o['mata'], seg=8, rings=4)
        tube(r, H(s*.014, .029, .1), H(s*.054, .033, .09), .0048 if female else .0062, .0035, o['rambut'], seg=5, cap=False)
        ball(r, H(s*.083, -.005, -.005), .013, .028, .018, o['kulit'], seg=8, rings=5)
    tip = H(0, -.03, .122); top = H(0, .01, .094)
    for s in (-1, 1):   # hidung
        tri(r, top, tip, H(s*.017, -.036, .093), o['kulit'])
        tri(r, tip, H(s*.017, -.036, .093), H(0, -.043, .095), mul_(o['kulit'], .8))
    lip = mul_(o['kulit'], .55) if not female else lin(0xb4505a)
    for y, w in ((-.063, .023), (-.072, .019)):
        tube(r, H(-w, y+.005, .087), H(0, y, .097), .0035, .0055, lip, seg=5, cap=False)
        tube(r, H(0, y, .097), H(w, y+.005, .087), .0055, .0035, lip, seg=5, cap=False)

def mul_(c, k): return tuple(min(1, x*k) for x in c)

def hair(r, head, col):
    ball(r, add(head, (0, .024, -.008)), .098, .117, .119, col, seg=16, rings=7, bot=.37)
    ball(r, add(head, (0, .012, -.034)), .094, .108, .086, col, seg=14, rings=8)

def cape(r, chest, pose, col, edge):
    n = 6
    fly = pose == 'duduk'
    def pt(i, j):
        t = j/n; x = (i/4-.5)*(.34+.34*t)
        dy, dz = ((.11-.42*t, -.14-.52*t) if fly else (.11-.82*t, -.13-.2*t))
        return add(chest, (x, dy, dz-.02*math.cos(i*math.pi)*t))
    for i in range(4):
        for j in range(n):
            a, b, c, d = pt(i, j), pt(i+1, j), pt(i+1, j+1), pt(i, j+1)
            tri(r, a, b, c, col); tri(r, a, c, d, col)
        tube(r, pt(i, n), pt(i+1, n), .011, .011, edge, 'glow', 6, cap=False)

def sekar(r, pose):      # penjaga lentera
    rambut = lin(0x2a1838)
    o = dict(kulit=lin(0xe0ac86), mata=lin(0x2b1a12), rambut=rambut, baju=lin(0x7b45bd), lengan=lin(0x7b45bd),
             aksen=lin(0xffd166), celana=lin(0x3b2c66), sepatu=lin(0x8a5a2a), sarung=lin(0xe0ac86))
    head, chest, back = body(r, pose, o, female=True)
    hair(r, head, rambut)
    loft(r, [(add(head, (0, .04, -.11)), .045, .045), (add(head, (0, -.05, -.17)), .055, .05),
             (add(head, (0, -.22, -.19)), .04, .035), (add(head, (0, -.34, -.2)), .012, .012)], rambut, 10)
    ball(r, add(head, (0, .035, -.125)), .032, .032, .03, lin(0xffd166), seg=8, rings=5)
    cape(r, chest, pose, lin(0x4a2585), lin(0xffd166))
    ball(r, add(chest, (0, .05, .115)), .022, .028, .012, lin(0xffd166), 'glow', 8, 5)

def bima(r, pose):       # petualang
    rambut = lin(0x1d1412)
    o = dict(kulit=lin(0xbd855c), mata=lin(0x1c1410), rambut=rambut, baju=lin(0x1f8079), lengan=lin(0xbd855c),
             aksen=lin(0x5a3820), celana=lin(0x3a3f55), sepatu=lin(0x4a2f20), sarung=lin(0xbd855c))
    head, chest, back = body(r, pose, o)
    hair(r, head, rambut)
    loft(r, [(add(head, (0, .048, -.006)), .101, .122), (add(head, (0, .082, -.008)), .095, .113)], lin(0x9c3d2e), 16, caps=False)
    ball(r, add(head, (0, .065, .117)), .012, .015, .007, lin(0x7df9ff), 'glow', 8, 5)
    loft(r, [(add(chest, (0, .13, .002)), .08, .075), (add(chest, (0, .17, .002)), .064, .062)], lin(0xd8602f), 14, caps=False)
    loft(r, [(add(back, (0, -.2, -.03)), .09, .05), (add(back, (0, -.14, -.06)), .13, .08),
             (add(back, (0, .02, -.055)), .125, .075), (add(back, (0, .08, -.02)), .07, .035)], lin(0x8a5a32), 12)

def kunang(r, pose):     # penari cahaya (manusia bersayap)
    rambut = lin(0x123c38)
    o = dict(kulit=lin(0xd9a47e), mata=lin(0x14343a), rambut=rambut, baju=lin(0x2e6f60), lengan=lin(0xd9a47e),
             aksen=lin(0xc8f26a), celana=lin(0x1f3f3c), sepatu=lin(0x9fbf55), sarung=lin(0xd9a47e))
    head, chest, back = body(r, pose, o, female=True)
    hair(r, head, rambut)
    for s in (-1, 1):
        ball(r, add(head, (s*.075, -.06, -.04)), .04, .1, .055, rambut, seg=10, rings=6)
        a = add(head, (s*.045, .12, .01)); b = add(head, (s*.1, .24, .03))
        tube(r, a, b, .005, .004, rambut, seg=5, cap=False)
        ball(r, b, .018, .018, .018, lin(0xfff27a), 'glow', 8, 5)
        for dy, dx in ((.34, .55), (-.18, .4)):
            tri(r, add(back, (s*.02, 0, 0)), add(back, (s*dx, dy, -.2)), add(back, (s*dx*.8, dy*.25, -.2)), lin(0x9ff5ff), 'glow')

def rimba(r, pose):      # pengelana berbandana telinga rubah
    rambut, fur, pale = lin(0x8a3f1c), lin(0xe8782f), lin(0xfbe8cf)
    o = dict(kulit=lin(0xc99470), mata=lin(0x241208), rambut=rambut, baju=lin(0xa33a68), lengan=lin(0xa33a68),
             aksen=lin(0x4a1a35), celana=lin(0x403047), sepatu=lin(0x2e1c28), sarung=lin(0x4a1a35))
    head, chest, back = body(r, pose, o)
    hair(r, head, rambut)
    for x in (-.045, .005, .05):
        ball(r, add(head, (x, .11, .055)), .045, .03, .045, rambut, seg=8, rings=5)
    for s in (-1, 1):
        tri(r, add(head, (s*.03, .12, 0)), add(head, (s*.09, .095, 0)), add(head, (s*.092, .21, -.01)), fur)
        tri(r, add(head, (s*.047, .122, .004)), add(head, (s*.08, .108, .004)), add(head, (s*.083, .178, -.002)), pale)
    root = (0, .66 if pose == 'duduk' else .92, -.13)
    loft(r, [(root, .025, .025), (add(root, (0, -.02, -.14)), .06, .06), (add(root, (0, .06, -.28)), .07, .07),
             (add(root, (0, .2, -.34)), .045, .045)], fur, 10)
    loft(r, [(add(root, (0, .2, -.34)), .045, .045), (add(root, (0, .3, -.35)), .006, .006)], pale, 10)
    loft(r, [(add(chest, (0, .125, .002)), .082, .077), (add(chest, (0, .175, .002)), .066, .064)], lin(0x7df9ff), 14, caps=False)

CHARS = {'sekar': sekar, 'bima': bima, 'kunang': kunang, 'rimba': rimba}

if __name__ == '__main__':
    try:
        import bpy; export = export_blender
    except ImportError:
        export = write_glb
    for name, fn in CHARS.items():
        for pose in ('berdiri', 'duduk'):
            r = Road(); fn(r, pose)
            p = os.path.abspath(os.path.join(OUT, f'{name}-{pose}.glb'))
            export(p, r)
            print(name, pose, sum(len(d['i']) for d in r.b.values())//3, 'segitiga,', os.path.getsize(p)//1024, 'KB')
