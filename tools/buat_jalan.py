"""Pembuat 4 desain jalan (GLB ringan, warna per-vertex, maks. 3 draw call per segmen).

  Blender :  blender -b -P tools/buat_jalan.py
  Python  :  python3 tools/buat_jalan.py      (tanpa Blender, hasil geometri sama)

Koordinat mengikuti game/glTF: x = kiri-kanan, y = atas, z = arah jalan (-30..30).
Semua pola tersambung mulus antar segmen 60 m.
Material: "solid" (Lambert), "glow" (Basic/menyala), "glass" (transparan).
"""
import json, math, os, random, struct

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'models', 'jalan')

# ---------- geometri dasar ----------
def sub(a, b): return [a[i] - b[i] for i in range(3)]
def cross(a, b): return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
def dot(a, b): return sum(x*y for x, y in zip(a, b))
def norm(a):
    l = math.sqrt(dot(a, a)) or 1
    return [x / l for x in a]
def mul(c, k): return tuple(min(1, x*k) for x in c[:3])

class Road:
    def __init__(self):
        self.b = {n: {'p': [], 'n': [], 'c': [], 'i': []} for n in ('solid', 'glow', 'glass')}

    def poly(self, mat, pts, col, out=(0, 1, 0), alpha=1.0, cols=None):
        """Poligon cembung datar; urutan titik dibalik otomatis agar menghadap `out`."""
        cols = list(cols or [col]*len(pts))
        pts = list(pts)
        n = cross(sub(pts[1], pts[0]), sub(pts[2], pts[0]))
        if dot(n, out) < 0:
            pts.reverse(); cols.reverse(); n = [-x for x in n]
        n = norm(n)
        d = self.b[mat]; s = len(d['p'])
        for p, c in zip(pts, cols):
            d['p'].append(p); d['n'].append(n); d['c'].append((c[0], c[1], c[2], alpha))
        for k in range(1, len(pts) - 1):
            d['i'] += [s, s + k, s + k + 1]

    def quad(self, mat, x0, x1, z0, z1, y, col, alpha=1.0):
        self.poly(mat, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], col, alpha=alpha)

    def solid(self, mat, faces, pts, col, alpha=1.0):
        """Benda cembung dari daftar sisi (indeks titik)."""
        c = [sum(p[i] for p in pts)/len(pts) for i in range(3)]
        for f in faces:
            fp = [pts[i] for i in f]
            m = [sum(p[i] for p in fp)/len(fp) for i in range(3)]
            self.poly(mat, fp, col, out=sub(m, c), alpha=alpha)

    def gem(self, mat, x, y, z, rx, ry, rz, col, alpha=1.0):
        p = [(x+rx, y, z), (x-rx, y, z), (x, y+ry, z), (x, y-ry, z), (x, y, z+rz), (x, y, z-rz)]
        self.solid(mat, [(a, b, c) for a in (0, 1) for b in (2, 3) for c in (4, 5)], p, col, alpha)

    def prism(self, mat, base, top, r0, r1, sides, col, tip=None, tipmat=None, tipcol=None):
        ring = lambda c, r: [(c[0]+r*math.cos(2*math.pi*k/sides), c[1],
                              c[2]+r*math.sin(2*math.pi*k/sides)) for k in range(sides)]
        a, b = ring(base, r0), ring(top, r1)
        mid = [(base[i]+top[i])/2 for i in range(3)]
        for k in range(sides):
            j = (k+1) % sides
            f = [a[k], a[j], b[j], b[k]]
            m = [sum(p[i] for p in f)/4 for i in range(3)]
            self.poly(mat, f, col, out=sub(m, mid))
            if tip:
                t = [b[k], b[j], tip]
                m = [sum(p[i] for p in t)/3 for i in range(3)]
                self.poly(tipmat or mat, t, tipcol or col, out=sub(m, top))
        if not tip:
            self.poly(mat, b, col)

# ---------- bagian bersama: dasar, trotoar miring, garis tepi, tiang, marka ----------
def frame(r, stone, neon, mark, marky):
    r.quad('solid', -8, 8, -30, 30, 0.02, mul(stone, .5))
    for s in (-1, 1):
        prof = [(8.15, 0.0), (8.0, 0.55), (7.8, 0.72), (7.4, 0.72), (7.2, 0.3)]
        for k in range(len(prof)-1):
            (xa, ya), (xb, yb) = prof[k], prof[k+1]
            r.poly('solid', [(s*xa, ya, -30), (s*xb, yb, -30), (s*xb, yb, 30), (s*xa, ya, 30)],
                   mul(stone, 1.25 if k == 2 else 1), out=(s*(1 if k < 2 else -.2), 1, 0))
        r.quad('glow', s*7.68-.09, s*7.68+.09, -30, 30, 0.735, neon)
        for z in range(-25, 30, 10):
            r.prism('solid', (s*7.95, .5, z), (s*7.95, 1.25, z), .2, .13, 5, mul(stone, 1.4))
            r.gem('glow', s*7.95, 1.55, z, .2, .32, .2, neon)
    for k in range(10):
        z = -27 + 6*k
        r.poly('glow', [(0, marky, z-1.5), (.24, marky, z), (0, marky, z+1.5), (-.24, marky, z)], mark)

def glass(r, tint):
    r.quad('glass', -7.3, 7.3, -30, 30, 0.66, tint, alpha=.08)
    for z in range(-30, 30, 10):   # sambungan panel kaca
        r.quad('glow', -7.2, 7.2, z, z+.07, 0.665, mul(tint, .7))

# ---------- 1. kaca ikan ----------
def fish(r, x, y, z, ang, size, col):
    ca, sa = math.cos(ang), math.sin(ang)
    P = lambda u, v, w: (x+size*(u*sa+w*ca), y+min(size, 1)*v, z+size*(u*ca-w*sa))  # u=depan w=samping
    pts = [P(.8, 0, 0), P(.15, .18, 0), P(.15, -.12, 0), P(.15, 0, .3), P(.15, 0, -.3), P(-.6, 0, 0)]
    faces = [(e, a, b) for e in (0, 5) for a in (1, 2) for b in (3, 4)]
    r.solid('glow', faces, pts, col)
    r.poly('glow', [P(-.5, .01, 0), P(-1.05, .01, .34), P(-.88, .01, 0), P(-1.05, .01, -.34)], mul(col, .7))
    for w in (-1, 1):
        r.poly('glow', [P(.25, .02, w*.22), P(-.2, .02, w*.55), P(-.05, .02, w*.2)], mul(col, .7))
        r.gem('solid', *P(.5, .1, w*.13), .06*size, .05*size, .06*size, (.01, .01, .02))

def jalan_ikan(r):
    rnd = random.Random(1)
    stone, neon = (.05, .25, .4), (.2, .95, 1)
    frame(r, stone, neon, (1, .85, .3), .685)
    for i in range(12):            # dasar pasir berpetak
        for j in range(30):
            r.quad('solid', -7.2+i*1.2, -6+i*1.2, -30+j*2, -28+j*2, .1,
                   mul((.015, .09, .17), rnd.uniform(.7, 1.3)))
    for _ in range(40):            # kerikil
        s = rnd.uniform(.18, .45)
        r.gem('solid', rnd.uniform(-6.6, 6.6), .12, rnd.uniform(-29, 29), s, s*.5, s*.8, (.05, .16, .22))
    for k in range(9):             # karang bercabang
        x = rnd.choice((-1, 1))*rnd.uniform(4.8, 6.6); z = -27+k*6.6+rnd.uniform(-1, 1)
        col = rnd.choice([(.85, .2, .4), (.9, .4, .1), (.2, .8, .55)])
        for b in range(5):
            a = b*1.26+rnd.random()
            tip = (x+math.cos(a)*.8, .42, z+math.sin(a)*.8)
            r.prism('glow', (x, .1, z), (tip[0], .36, tip[2]), .15, .08, 4, col, tip=tip)
    cols = [(1, .55, .1), (1, .85, .2), (.95, .3, .55), (.3, .9, .9)]
    for i in range(16):
        fish(r, rnd.uniform(-4.8, 4.8), .34, -28+i*3.7, rnd.uniform(-.5, .5)+(i % 2)*math.pi,
             rnd.uniform(1.5, 2.3), cols[i % 4])
    r.quad('glass', -7.2, 7.2, -30, 30, .48, (.02, .3, .62), alpha=.16)
    for _ in range(30):
        s = rnd.uniform(.08, .2)
        r.gem('glass', rnd.uniform(-6.5, 6.5), .56, rnd.uniform(-29, 29), s, s*.4, s, (.8, .95, 1), alpha=.5)
    glass(r, (.6, .9, 1))

# ---------- 2. kaca lava ----------
def jitter_grid(rnd, nx, nz, x0, x1, jx, jz):
    dx, dz = (x1-x0)/nx, 60/nz
    g = [[(x0+i*dx+(rnd.uniform(-jx, jx) if 0 < i < nx else 0),
           -30+j*dz+(rnd.uniform(-jz, jz) if 0 < j < nz else 0)) for j in range(nz+1)] for i in range(nx+1)]
    for i in range(nx+1):          # baris pertama = baris terakhir agar mulus
        g[i][nz] = (g[i][0][0], 30)
    return g

def jalan_lava(r):
    rnd = random.Random(2)
    stone, neon = (.16, .1, .1), (1, .45, .1)
    frame(r, stone, neon, (1, .8, .2), .685)
    nx, nz = 10, 30                # lava: gradasi panas-dingin
    hot = [[rnd.choice([(.9, .25, .02), (1, .45, .03), (.75, .12, .01), (1, .6, .08)])
            for j in range(nz)] for i in range(nx+1)]
    for i in range(nx):
        for j in range(nz):
            x0, x1, z0, z1 = -7.2+i*1.44, -7.2+(i+1)*1.44, -30+j*2, -30+(j+1)*2
            r.poly('glow', [(x0, .14, z0), (x1, .14, z0), (x1, .14, z1), (x0, .14, z1)], None,
                   cols=[hot[i][j], hot[i+1][j], hot[i+1][(j+1) % nz], hot[i][(j+1) % nz]])
    g = jitter_grid(rnd, 5, 18, -7.2, 7.2, .7, .9)
    for i in range(5):             # lempeng basalt retak
        for j in range(18):
            q = [g[i][j], g[i+1][j], g[i+1][j+1], g[i][j+1]]
            cx, cz = sum(p[0] for p in q)/4, sum(p[1] for p in q)/4
            k = rnd.uniform(.76, .9); y = rnd.uniform(.34, .46)
            top = [(cx+(p[0]-cx)*k, y, cz+(p[1]-cz)*k) for p in q]
            low = [(cx+(p[0]-cx)*(k+.06), .14, cz+(p[1]-cz)*(k+.06)) for p in q]
            r.poly('solid', top, mul((.12, .09, .1), rnd.uniform(.7, 1.4)))
            for e in range(4):
                f = (e+1) % 4
                r.poly('glow', [low[e], low[f], top[f], top[e]], None,
                       out=((top[e][0]+top[f][0])/2-cx, .2, (top[e][2]+top[f][2])/2-cz),
                       cols=[(1, .35, .02), (1, .35, .02), (.12, .03, .02), (.12, .03, .02)])
    for _ in range(60):
        s = rnd.uniform(.05, .13)
        r.gem('glow', rnd.uniform(-6.6, 6.6), .54, rnd.uniform(-29, 29), s, s, s, (1, .6, .1))
    glass(r, (1, .8, .6))

# ---------- 3. kristal ----------
def jalan_kristal(r):
    rnd = random.Random(3)
    stone, neon = (.22, .14, .38), (.75, .5, 1)
    frame(r, stone, neon, (.5, .95, 1), .66)
    g = jitter_grid(rnd, 8, 30, -7.2, 7.2, .55, .6)
    h = [[rnd.uniform(.38, .58) for j in range(31)] for i in range(9)]
    for i in range(9): h[i][30] = h[i][0]
    V = lambda i, j: (g[i][j][0], h[i][j], g[i][j][1])
    shades = [(.2, .1, .42), (.34, .18, .6), (.14, .16, .45), (.45, .26, .68), (.1, .3, .5)]
    for i in range(8):             # lantai bersegi seperti batu permata
        for j in range(30):
            a, b, c, d = V(i, j), V(i+1, j), V(i+1, j+1), V(i, j+1)
            tris = [(a, b, c), (a, c, d)] if (i+j) % 2 else [(a, b, d), (b, c, d)]
            for t in tris:
                r.poly('solid', t, rnd.choice(shades))
    for s in (-1, 1):
        for z in range(-20, 30, 10):   # rumpun kristal di luar trotoar
            col = rnd.choice([(.75, .5, 1), (.5, .95, 1), (1, .4, .8)])
            for dx, dz, hh, rr in ((0, 0, 2.3, .36), (.25, .9, 1.3, .24), (.2, -.8, 1.0, .2)):
                x = s*(8.35+dx); lean = s*hh*.14; zz = z+dz
                r.prism('solid', (x, 0, zz), (x+lean, hh*.7, zz), rr*.8, rr, 6, mul(col, .55),
                        tip=(x+lean*1.4, hh, zz), tipmat='glow', tipcol=col)

# ---------- 4. pelangi ----------
def icosphere():
    t = (1+5**.5)/2
    v = [norm(p) for p in [(-1,t,0),(1,t,0),(-1,-t,0),(1,-t,0),(0,-1,t),(0,1,t),(0,-1,-t),(0,1,-t),
                           (t,0,-1),(t,0,1),(-t,0,-1),(-t,0,1)]]
    f = [(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),(1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),
         (3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),(4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)]
    out = []
    for a, b, c in f:
        m = [norm([(v[x][i]+v[y][i])/2 for i in range(3)]) for x, y in ((a, b), (b, c), (c, a))]
        out += [(v[a], m[0], m[2]), (v[b], m[1], m[0]), (v[c], m[2], m[1]), (m[0], m[1], m[2])]
    return out

def puff(r, x, y, z, s, col):
    for tri in icosphere():
        pts = [(x+p[0]*s, y+p[1]*s*.65, z+p[2]*s) for p in tri]
        r.poly('solid', pts, col, out=[sum(p[i] for p in tri) for i in range(3)])
        d = r.b['solid']
        for k in range(1, 4):      # normal halus untuk awan
            p = d['p'][-k]
            d['n'][-k] = norm([p[0]-x, (p[1]-y)/.42, p[2]-z])

def jalan_pelangi(r):
    rnd = random.Random(4)
    stone, neon = (.55, .5, .7), (1, .85, .95)
    frame(r, stone, neon, (1, 1, 1), .53)
    bands = [(.85, .05, .08), (.95, .3, .02), (.95, .7, .05), (.1, .65, .2),
             (.04, .4, .85), (.12, .12, .7), (.45, .1, .7)]
    w = 14.4/7
    for i, c in enumerate(bands):
        for j in range(12):        # ubin selang-seling agar kecepatan terasa
            x = -7.2+i*w; z = -30+j*5
            r.quad('glow', x, x+w-.07, z, z+4.93, .5, mul(c, .9 if (i+j) % 2 else .66))
    r.quad('glow', -7.2, 7.2, -30, 30, .46, (.9, .85, 1))
    for s in (-1, 1):
        for z in range(-20, 30, 15):
            col = (.93, .9, 1) if rnd.random() < .5 else (1, .85, .93)
            for dx, dz, rr in ((0, 0, .75), (.15, .95, .52)):
                puff(r, s*(8.4+dx), .35, z+dz+(4 if s > 0 else 0), rr, col)

ROADS = {'jalan-kaca-ikan': jalan_ikan, 'jalan-kaca-lava': jalan_lava,
         'jalan-kristal': jalan_kristal, 'jalan-pelangi': jalan_pelangi}

# ---------- ekspor tanpa Blender ----------
def write_glb(path, road):
    blob = bytearray(); views = []; accs = []; prims = []; mats = []
    def add(data, ctype, count, typ, target, stride=None, **extra):
        while len(blob) % 4: blob.append(0)
        v = {'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(data), 'target': target}
        if stride: v['byteStride'] = stride
        views.append(v); blob.extend(data)
        accs.append({'bufferView': len(views)-1, 'componentType': ctype, 'count': count, 'type': typ, **extra})
        return len(accs)-1
    meshes, nodes = [], []
    for name, d in road.b.items():
        if not d['p']: continue
        n = len(d['p']); assert n < 65536
        flat = lambda a: [x for row in a for x in row]
        pos = add(struct.pack('<%df' % (3*n), *flat(d['p'])), 5126, n, 'VEC3', 34962,
                  min=[min(p[i] for p in d['p']) for i in range(3)],
                  max=[max(p[i] for p in d['p']) for i in range(3)])
        attrs = {'POSITION': pos}
        if name != 'glow':
            attrs['NORMAL'] = add(struct.pack('<%df' % (3*n), *flat(d['n'])), 5126, n, 'VEC3', 34962)
        attrs['COLOR_0'] = add(bytes(round(x*255) for x in flat(d['c'])), 5121, n, 'VEC4', 34962,
                               normalized=True)
        idx = add(struct.pack('<%dH' % len(d['i']), *d['i']), 5123, len(d['i']), 'SCALAR', 34963)
        m = {'name': name, 'pbrMetallicRoughness': {'metallicFactor': 0, 'roughnessFactor': 1}}
        if name == 'glass': m['alphaMode'] = 'BLEND'
        mats.append(m)
        meshes.append({'name': name, 'primitives': [{'attributes': attrs, 'indices': idx,
                                                     'material': len(mats)-1}]})
        nodes.append({'name': name, 'mesh': len(meshes)-1})
    while len(blob) % 4: blob.append(0)
    js = json.dumps({'asset': {'version': '2.0', 'generator': 'buat_jalan.py'}, 'scene': 0,
                     'scenes': [{'nodes': list(range(len(nodes)))}], 'nodes': nodes, 'meshes': meshes,
                     'materials': mats, 'accessors': accs, 'bufferViews': views,
                     'buffers': [{'byteLength': len(blob)}]}, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 28+len(js)+len(blob)))
        f.write(struct.pack('<II', len(js), 0x4E4F534A) + js)
        f.write(struct.pack('<II', len(blob), 0x004E4942) + bytes(blob))

# ---------- ekspor lewat Blender ----------
def export_blender(path, road):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name, d in road.b.items():
        if not d['p']: continue
        me = bpy.data.meshes.new(name)
        tris = [d['i'][k:k+3] for k in range(0, len(d['i']), 3)]
        me.from_pydata([(p[0], -p[2], p[1]) for p in d['p']], [], tris)
        ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        for k, c in enumerate(d['c']):
            ca.data[k].color = c
        me.color_attributes.active_color = ca
        if name != 'glow':
            me.normals_split_custom_set_from_vertices([(n[0], -n[2], n[1]) for n in d['n']])
        mat = bpy.data.materials.new(name); mat.use_nodes = True
        nt = mat.node_tree
        bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        att = nt.nodes.new('ShaderNodeAttribute'); att.attribute_name = 'Col'
        nt.links.new(att.outputs['Color'], bsdf.inputs['Base Color'])
        bsdf.inputs['Roughness'].default_value = 1
        if name == 'glass':
            nt.links.new(att.outputs['Alpha'], bsdf.inputs['Alpha'])
            mat.surface_render_method = 'BLENDED'
        me.materials.append(mat)
        bpy.context.collection.objects.link(bpy.data.objects.new(name, me))
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_vertex_color='ACTIVE',
                              export_texcoords=False)

if __name__ == '__main__':
    try:
        import bpy
        export = export_blender
    except ImportError:
        export = write_glb
    for nm, fn in ROADS.items():
        road = Road(); fn(road)
        p = os.path.join(OUT, nm + '.glb')
        export(os.path.abspath(p), road)
        print(nm, sum(len(d['i']) for d in road.b.values())//3, 'segitiga,', os.path.getsize(p)//1024, 'KB')
