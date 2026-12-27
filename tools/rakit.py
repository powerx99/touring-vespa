"""Rakit ulang 'Kakek naik Vespa'.  python3 rakit.py vespa.glb keluaran.glb
Butuh glb.py, buat_jalan.py, buat_karakter.py, buat_kakek.py di folder yang sama."""
import math, sys, os, json, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb import muat, bagian, sinar_y
from buat_jalan import Road, norm, sub, cross, dot
from buat_karakter import add, mix, ik, tube, ball, lin
import buat_kakek as K

S = .72                                   # skala Vespa (panjang jadi ~2 m)
j, bin_, src = bagian(sys.argv[1])
MAT = [m['name'] for m in j['materials']]
BUANG = {'Cube', 'Cube.001', 'stang', 'stang.001', 'Torus',
         'Cylinder', 'Cylinder.001', 'Cylinder.002', 'Cylinder.003', 'Cylinder.004', 'Cylinder.005',
         'Cylinder.007', 'Cylinder.008', 'Cylinder.009', 'Cylinder.010', 'Cylinder.039',
         'Cylinder.040', 'Cylinder.041', 'Cylinder.042', 'Cylinder.043',
         'Sphere.001', 'Sphere.003', 'Sphere.005'}
for d in src:
    d['p'] = [tuple(c*S for c in p) for p in d['p']]
    dz = {'Cube.002': .032, 'Sphere.007': .018}.get(d['nama'], 0)   # plat & lampu belakang menempel
    d['p'] = [(p[0], p[1], p[2]+dz) for p in d['p']]
bodi = [d for d in src if d['nama'] == 'bodi']
def atas(x, z):
    h = sinar_y(bodi, x, z); return max(h) if h else None

v = Road(); v.b = {m: {'p': [], 'n': [], 'c': [], 'i': []} for m in MAT}
W = (1, 1, 1)
def pipa(mat, pts, r, seg=8):
    for a, b in zip(pts, pts[1:]):
        tube(v, a, b, r, r, W, mat, seg, cap=False)
    for p in pts: ball(v, p, r, r, r, W, mat, seg, 4)
def kotak(mat, x0, x1, y0, y1, z0, z1):
    p = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    v.solid(mat, [(0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)], p, W)

# ---- lantai rata (dek) ----
LANTAI = .462
kotak('hitam', -.2, .2, .40, LANTAI-.004, -.13, .335)
for x in (-.19, -.065, .065, .19):
    kotak('chrome', x-.008, x+.008, LANTAI-.004, LANTAI, -.11, .32)

# ---- pengendara ----
HIP = (0, 1.0, -.355); LEAN = .17
def T(p):
    a = sub(p, (0, .9, 0))
    return add(HIP, (a[0], a[1]*math.cos(LEAN)-a[2]*math.sin(LEAN), a[1]*math.sin(LEAN)+a[2]*math.cos(LEAN)))
GRIP = {s: (s*.315, 1.262, .29) for s in (-1, 1)}
SUMBU = {s: norm((s, 0, -.17)) for s in (-1, 1)}     # arah grip, ujung luar sedikit ke belakang

def genggam(r, s, G, a):
    """Telapak di atas grip, empat jari melingkar ke depan-bawah, jempol dari bawah."""
    up = norm(sub((0, 1, 0), tuple(a[i]*a[1] for i in range(3))))
    f = norm(cross(a, up))
    if f[2] < 0: f = tuple(-x for x in f)
    R = .030
    def P(off, deg, rr=R):
        t = math.radians(deg)
        return tuple(G[i]+a[i]*off+(f[i]*math.cos(t)+up[i]*math.sin(t))*rr for i in range(3))
    wrist = add(add(G, up, .036), f, -.072)
    K.loft(r, [(wrist, .024, .024), (P(0, 122, .040), .042, .019), (P(0, 82, .034), .044, .015)],
           K.KULIT, 8, jit=0)
    for off, p in ((-.031, -3), (-.010, 0), (.011, 0), (.031, 5)):
        pts = [P(off, d) for d in (92, 40, -15, -70, -112+p)]
        for k, (x, y) in enumerate(zip(pts, pts[1:])):
            tube(r, x, y, .0105-k*.0007, .0098-k*.0007, K.KULIT, seg=6, cap=False)
            ball(r, y, .0098-k*.0007, .0098-k*.0007, .0098-k*.0007, K.KULIT, seg=6, rings=4)
    jempol = [P(-.040, 135, .040), P(-.052, 195, .034), P(-.048, 250, .031), P(-.030, 285, .030)]
    for x, y in zip(jempol, jempol[1:]):
        tube(r, x, y, .0135, .0115, K.KULIT, seg=6, cap=False)
        ball(r, y, .0115, .0115, .0115, K.KULIT, seg=6, rings=4)
    return wrist

def pengendara():
    K.rnd.seed(7)
    r = Road()
    geser = sub(HIP, (0, .9, 0))
    O = lambda y, rx, rz, z=0: (add(HIP, (0, y, z)), rx, rz)
    K.loft(r, [O(-.098, .085, .06), O(-.07, .132, .092), O(.0, .14, .088), O(.05, .112, .072)], K.CELANA, 12)
    K.gabung(r, K.buat_badan(), geser, LEAN)
    kep = K.buat_kepala()
    for d in kep.b.values():
        d['p'] = [(p[0]*1.06, 1.5+(p[1]-1.5)*1.04, p[2]*1.05) for p in d['p']]
    K.gabung(r, kep, sub(T((0, 1.5, 0)), (0, 1.5, 0)))
    info = {}
    for s in (-1, 1):
        sh = T((s*.18, 1.385, -.005))
        wrist = genggam(r, s, GRIP[s], SUMBU[s])
        siku, _ = ik(sh, wrist, .30, .265, (s*.7, -.7, 0))
        rings = K.loft(r, [(add(sh, (-s*.05, .012, 0)), .036, .045), (add(sh, (s*.006, -.018, 0)), .056, .058),
                           (mix(sh, siku, .55), .042, .044), (siku, .037, .038), (mix(siku, wrist, .45), .036, .035),
                           (mix(siku, wrist, .9), .028, .028)], K.JAKET, 8, jit=.003)
        K.loft(r, [(mix(siku, wrist, .85), .032, .032), (wrist, .028, .028)], K.JAKET2, 8, jit=0)
        for t0, t1, p0, p1, r0, r1 in ((0, 1, add(sh, (s*.006, -.018, 0)), siku, .058, .039),
                                       (0, 1, siku, mix(siku, wrist, .85), .039, .031)):
            n = norm(sub((s*.8, .6, 0), tuple(x*dot((s*.8, .6, 0), norm(sub(p1, p0))) for x in norm(sub(p1, p0)))))
            tube(r, add(p0, n, r0-.002), add(p1, n, r1-.001), .006, .005, K.PUTIH, seg=5)
        h0 = add(HIP, (s*.078, -.02, 0))
        mk = (s*.112, LANTAI+.104, .07)
        lutut, _ = ik(h0, mk, .43, .41, (s*.05, .8, .6))
        K.loft(r, [(add(h0, (0, .012, -.03)), .068, .07), (mix(h0, lutut, .3), .07, .072), (mix(h0, lutut, .75), .052, .056),
                   (lutut, .048, .05), (mix(lutut, mk, .3), .05, .054), (mix(lutut, mk, .65), .039, .042),
                   (mk, .039, .042)], K.CELANA, 8, jit=.003)
        ball(r, lutut, .05, .051, .051, K.CELANA, seg=8, rings=5)
        x, y, z = mk; b = LANTAI
        K.loft(r, [((x, y+.02, z), .032, .038), ((x, y-.045, z-.005), .044, .05)], K.SEPATU, 8, jit=0)
        # sepatu dengan sol rata tepat di lantai
        for mat_col, profil in ((K.SEPATU, [(-.06, .028, .016, .076, 0), (-.02, .048, .016, .09, .004),
                                            (.07, .054, .016, .064, .016), (.14, .04, .016, .046, .028)]),
                                (lin(0x3d2418), [(-.066, .032, 0, .018, 0), (-.02, .053, 0, .018, .004),
                                                 (.07, .059, 0, .018, .016), (.145, .044, 0, .018, .028)])):
            cin = [[(x+s*o-w, b+y0, z+dz), (x+s*o+w, b+y0, z+dz), (x+s*o+w*.75, b+y1, z+dz), (x+s*o-w*.75, b+y1, z+dz)]
                   for dz, w, y0, y1, o in profil]
            pts = [p for c in cin for p in c]
            for k in range(len(cin)-1):
                for e in range(4):
                    q = [cin[k][e], cin[k][(e+1) % 4], cin[k+1][(e+1) % 4], cin[k+1][e]]
                    tengah = mix(mix(cin[k][0], cin[k][2], .5), mix(cin[k+1][0], cin[k+1][2], .5), .5)
                    r.poly('solid', q, mat_col, out=sub([sum(p[i] for p in q)/4 for i in range(3)], tengah))
            r.poly('solid', cin[0], mat_col, out=(0, 0, -1)); r.poly('solid', cin[-1], mat_col, out=(0, 0, 1))
        info[s] = dict(bahu=sh, siku=siku, pergelangan=wrist, pinggul=h0, lutut=lutut, mata_kaki=mk)
    return r, info

rider, sendi = pengendara()

# ---- jok: atas rata di bawah pantat, bawah menempel mengikuti bodi ----
pantat = min(p[1] for p in rider.b['solid']['p'] if abs(p[2]-HIP[2]) < .06 and abs(p[0]) < .1)
JOK = pantat+.008
prof = [(-.68, .085, -.025), (-.63, .135, 0), (-.50, .168, .0), (-.36, .162, 0), (-.24, .13, -.004),
        (-.15, .092, -.02), (-.08, .05, -.055)]
TEBAL = .085
def cincin(z, w, dy):
    xs = [-1, -.8, -.4, 0, .4, .8, 1]
    puncak = [(x*w, JOK+dy-.03*abs(x)**3, z) for x in xs]
    bawah = [(x*w*.95, max(JOK+dy-TEBAL, (atas(x*w*.95, z) or atas(0, z))-.012), z) for x in xs]
    puncak = [(p[0], max(p[1], q[1]+.03), z) for p, q in zip(puncak, bawah)]
    tepi = [(x*w*1.03, max(p[1]-.035, b[1]+.012), z) for x, p, b in ((-1, puncak[0], bawah[0]), (1, puncak[-1], bawah[-1]))]
    return [tepi[0]]+puncak+[tepi[1]]+bawah[::-1], bawah
def kulit(mat, rings):
    n = len(rings[0])
    for k in range(len(rings)-1):
        c = [sum(p[i] for p in rings[k]+rings[k+1])/(2*n) for i in range(3)]
        for e in range(n):
            q = [rings[k][e], rings[k][(e+1) % n], rings[k+1][(e+1) % n], rings[k+1][e]]
            for t in ([q[0], q[1], q[2]], [q[0], q[2], q[3]]):
                if sum(x*x for x in cross(sub(t[1], t[0]), sub(t[2], t[0]))) < 1e-12: continue
                m = [sum(p[i] for p in t)/3 for i in range(3)]
                v.poly(mat, t, W, out=sub(m, c))
    mulai = 1 if n == 16 else 0                      # tutup ujung per bilah agar tidak bolong
    for k, o in ((0, -1), (len(rings)-1, 1)):
        g = rings[k]
        for i in range(mulai, mulai+6):
            q = [g[i], g[i+1], g[n-2-i], g[n-1-i]]
            for t in ([q[0], q[1], q[2]], [q[0], q[2], q[3]]):
                if sum(x*x for x in cross(sub(t[1], t[0]), sub(t[2], t[0]))) > 1e-14:
                    v.poly(mat, t, W, out=(0, 0, o))
        if mulai:
            for t in ([g[0], g[1], g[n-1]], [g[7], g[8], g[9]]):
                v.poly(mat, t, W, out=(0, 0, o))
hasil = [cincin(*q) for q in prof]
cin = [h[0] for h in hasil]
kulit('jok', cin)
dudukan = []
for (z, w, dy), (_, bawah) in zip(prof, hasil):
    kaki = [(p[0]*1.04, atas(p[0]*1.04, z) or atas(0, z), z) for p in bawah]
    kaki = [(p[0], p[1]-.012, z) for p in kaki]
    pucuk = [(p[0]*.94, max(p[1]+.006, q[1]+.006), z) for p, q in zip(bawah, kaki)]
    dudukan.append(pucuk+kaki[::-1])
kulit('cat', dudukan)
pipa('chrome', [c[0] for c in cin[1:5]], .007, 6); pipa('chrome', [c[8] for c in cin[1:5]], .007, 6)

# ---- stang, grip, tuas rem, spion ----
KEPALA = (0, 1.285, .635)
for s in (-1, 1):
    G, a = GRIP[s], SUMBU[s]
    dalam, luar = add(G, a, -.066), add(G, a, .066)
    pipa('chrome', [(s*.05, 1.272, .60), (s*.14, 1.268, .48), (s*.205, 1.264, .35), dalam, luar], .0135)
    tube(v, add(G, a, -.062), add(G, a, .062), .022, .022, W, 'hitam', 12, cap=False)
    for t, rr in ((-.064, .031), (.064, .027)):
        tube(v, add(G, a, t-.007), add(G, a, t+.007), rr, rr, W, 'hitam', 12, cap=False)
        for u, o in ((t-.007, -1), (t+.007, 1)):
            c = add(G, a, u); e1 = norm(cross(a, (0, 1, 0))); e2 = cross(a, e1)
            v.poly('hitam', [tuple(c[i]+rr*(e1[i]*math.cos(k*math.pi/6)+e2[i]*math.sin(k*math.pi/6)) for i in range(3))
                             for k in range(12)], W, out=tuple(o*x for x in a))
    pipa('chrome', [add(dalam, (0, 0, .024)), add(add(G, a, -.03), (0, -.004, .068)), add(add(G, a, .05), (0, -.01, .066))], .006, 6)
    akar = (s*.17, 1.266, .42); kaca = (s*.31, 1.50, .47)
    pipa('chrome', [akar, (s*.235, 1.40, .46), kaca], .007, 6)
    ball(v, kaca, .062, .048, .016, W, 'chrome', 12, 8)
    # lampu sein menempel lewat tangkai pendek
    sein = (s*.3*S, 1.5*S, 1.05*S)
    pipa('chrome', [(s*.045, 1.45*S, .93*S), sein], .011, 6)

# cincin lampu depan (poligon rendah)
q = (0.64, 0, 0, .7684)
from glb import qrot
pusat = (0, 1.8*S, 1.17*S)
ring = [add(pusat, qrot(q, (.165*S*math.cos(k*math.pi/10), 0, .165*S*math.sin(k*math.pi/10)))) for k in range(21)]
for a, b in zip(ring, ring[1:]):
    tube(v, a, b, .02*S, .02*S, W, 'chrome', 6, cap=False)

# ---- rak belakang berkaki, menempel ke bodi ----
RY, z0, z1 = 1.15*S, -1.22*S, -.96*S
for x in (-.11, -.037, .037, .11):
    pipa('chrome', [(x, RY, z0), (x, RY, z1)], .008, 6)
for z in (z0, z1):
    pipa('chrome', [(-.11, RY, z), (.11, RY, z)], .01, 6)
    for x in (-.085, .085):
        pipa('chrome', [(x, RY, z), (x, atas(x, z)-.015, z)], .01, 6)

# ---- knalpot silinder chrome + pipa masuk ke bodi ----
kx, ky = .262, .235
tube(v, (kx, ky, -.80), (kx, ky, -.47), .05, .05, W, 'chrome', 14, cap=False)
tube(v, (kx, ky, -.47), (kx, ky, -.43), .05, .022, W, 'chrome', 14, cap=False)
tube(v, (kx, ky, -.84), (kx, ky, -.80), .034, .05, W, 'chrome', 14, cap=False)
tube(v, (kx, ky, -.90), (kx, ky, -.84), .024, .024, W, 'chrome', 10, cap=False)
v.poly('hitam', [(kx+.019*math.cos(k*math.pi/5), ky+.019*math.sin(k*math.pi/5), -.901) for k in range(10)], W, out=(0, 0, -1))
pipa('chrome', [(kx, ky, -.44), (.20, .21, -.36), (.06, .25, -.30)], .02, 8)
pipa('chrome', [(kx, ky+.04, -.66), (.12, .30, -.66)], .012, 6)
# garpu depan
for s in (-1, 1):
    pipa('chrome', [(s*.062, .34*S, .98*S), (s*.04, .66*S, .9*S)], .016, 6)

# ---- tulis GLB: satu mesh per material untuk Vespa, satu untuk karakter ----
def tulis(path):
    blob = bytearray(); views = []; accs = []; meshes = []; nodes = []
    def add_(data, extra=None, target=None):
        while len(blob) % 4: blob.append(0)
        w = {'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(data)}
        if target: w['target'] = target
        views.append(w); blob.extend(data)
        if extra is None: return len(views)-1
        accs.append(dict(bufferView=len(views)-1, **extra)); return len(accs)-1
    flat = lambda a: [x for row in a for x in row]
    def mesh(nama, mat, P, N, I, UV=None, C=None):
        n = len(P); assert n < 65536
        at = {'POSITION': add_(struct.pack('<%df' % (3*n), *flat(P)), dict(componentType=5126, count=n, type='VEC3',
                    min=[min(p[i] for p in P) for i in range(3)], max=[max(p[i] for p in P) for i in range(3)]), 34962),
              'NORMAL': add_(struct.pack('<%df' % (3*n), *flat(N)), dict(componentType=5126, count=n, type='VEC3'), 34962)}
        if UV: at['TEXCOORD_0'] = add_(struct.pack('<%df' % (2*n), *flat(UV)), dict(componentType=5126, count=n, type='VEC2'), 34962)
        if C: at['COLOR_0'] = add_(bytes(round(max(0, min(1, x))*255) for x in flat(C)),
                                   dict(componentType=5121, count=n, type='VEC4', normalized=True), 34962)
        ix = add_(struct.pack('<%dH' % len(I), *I), dict(componentType=5123, count=len(I), type='SCALAR'), 34963)
        meshes.append({'name': nama, 'primitives': [{'attributes': at, 'indices': ix, 'material': mat}]})
        nodes.append({'name': nama, 'mesh': len(meshes)-1})
    mats = json.loads(json.dumps(j['materials']))
    for m in mats:
        if m['name'] == 'chrome':   # masih terbaca chrome tanpa environment map
            m['pbrMetallicRoughness'] = {'baseColorFactor': [.62, .66, .72, 1], 'metallicFactor': .65, 'roughnessFactor': .28}
    for mi, m in enumerate(MAT):
        P, N, I, UV = [], [], [], []
        pakai = [d for d in src if d['mat'] == mi and d['nama'] not in BUANG and d['nama'] not in ('glow', 'solid')]
        tex = 'baseColorTexture' in mats[mi].get('pbrMetallicRoughness', {})
        for d in pakai:
            b = len(P); P += d['p']; N += d['n']; I += [i+b for i in d['i']]
            if tex: UV += d['uv']
        nb = v.b[m]; b = len(P); P += nb['p']; N += nb['n']; I += [i+b for i in nb['i']]
        if tex:
            polos = max((d for d in pakai if d['nama'] == 'bodi'), key=lambda d: 1, default=None)
            u = polos['uv'][max(range(len(polos['p'])), key=lambda k: polos['p'][k][1]-abs(polos['p'][k][0])-abs(polos['p'][k][2]+.5))] if polos else (0, 0)
            UV += [u]*len(nb['p'])
        if P: mesh('vespa_'+m, mi, P, N, I, UV or None)
    mats.append({'name': 'karakter', 'pbrMetallicRoughness': {'metallicFactor': 0, 'roughnessFactor': 1}})
    P, N, I, C = [], [], [], []
    for d in rider.b.values():
        b = len(P); P += d['p']; N += d['n']; C += d['c']; I += [i+b for i in d['i']]
    mesh('kakek', len(mats)-1, P, N, I, C=C)
    images = []
    for im in j['images']:
        w = j['bufferViews'][im['bufferView']]; o = w.get('byteOffset', 0)
        images.append({'name': im['name'], 'mimeType': im['mimeType'], 'bufferView': add_(bin_[o:o+w['byteLength']])})
    while len(blob) % 4: blob.append(0)
    used = {m['primitives'][0]['material'] for m in meshes}; peta = {o: k for k, o in enumerate(sorted(used))}
    for m in meshes: m['primitives'][0]['material'] = peta[m['primitives'][0]['material']]
    js = json.dumps({'asset': {'version': '2.0', 'generator': 'rakit.py'}, 'scene': 0,
         'scenes': [{'nodes': list(range(len(nodes)))}], 'nodes': nodes, 'meshes': meshes,
         'materials': [mats[o] for o in sorted(used)], 'textures': j['textures'], 'samplers': j.get('samplers', [{}]),
         'images': images, 'accessors': accs, 'bufferViews': views, 'buffers': [{'byteLength': len(blob)}]},
         separators=(',', ':')).encode()
    js += b' '*(-len(js) % 4)
    open(path, 'wb').write(struct.pack('<III', 0x46546C67, 2, 28+len(js)+len(blob)) + struct.pack('<II', len(js), 0x4E4F534A) + js
                           + struct.pack('<II', len(blob), 0x004E4942) + bytes(blob))
    tri = sum(accs[m['primitives'][0]['indices']]['count'] for m in meshes)//3
    print('mesh/draw call', len(meshes), 'segitiga', tri, 'KB', os.path.getsize(path)//1024)

# alas roda menyentuh tanah (y = 0)
dasar = min(p[1] for d in src if d['mat'] == MAT.index('ban') for p in d['p'])
for d in src: d['p'] = [(p[0], p[1]-dasar, p[2]) for p in d['p']]
for grup in (v, rider):
    for d in grup.b.values(): d['p'] = [(p[0], p[1]-dasar, p[2]) for p in d['p']]
tulis(sys.argv[2])

# ---- pemeriksaan angka ----
def sudut(a, b, c):
    u, w = norm(sub(a, b)), norm(sub(c, b)); return math.degrees(math.acos(max(-1, min(1, dot(u, w)))))
for s, d in sendi.items():
    print('sisi', s, 'lutut %.0f  siku %.0f  betis dari vertikal %.0f' % (
        sudut(d['pinggul'], d['lutut'], d['mata_kaki']), sudut(d['bahu'], d['siku'], d['pergelangan']),
        sudut((d['mata_kaki'][0], d['mata_kaki'][1]+1, d['mata_kaki'][2]), d['mata_kaki'], d['lutut'])))
print('condong badan %.0f derajat; jok %.3f; lantai %.3f' % (math.degrees(LEAN), JOK-dasar, LANTAI-dasar))
B = [{'p': d['p'], 'i': d['i']} for d in bodi]
R = rider.b['solid']; contoh = list(R['p'])
for k in range(0, len(R['i']), 3):
    t = [R['p'][i] for i in R['i'][k:k+3]]
    contoh.append(tuple(sum(p[i] for p in t)/3 for i in range(3)))
tembus = 0
for p in contoh:
    h = sinar_y(B, p[0], p[2])
    if h and min(h)+.005 < p[1] < max(h)-.005: tembus += 1
print('titik karakter di dalam bodi:', tembus, 'dari', len(contoh))
print('titik terendah karakter minus lantai: %.4f' % (min(p[1] for p in R['p'])-(LANTAI-dasar)))
