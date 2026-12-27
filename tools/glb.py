import json,struct
def muat(f):
    b=open(f,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); bin_=b[28+n:]
    return j,bin_
FMT={5120:'b',5121:'B',5122:'h',5123:'H',5125:'I',5126:'f'}; NC={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}
def baca(j,bin_,i):
    a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; c=NC[a['type']]; t=FMT[a['componentType']]
    sz=struct.calcsize(t)*c; st=v.get('byteStride',sz); o=v.get('byteOffset',0)+a.get('byteOffset',0)
    out=[struct.unpack_from('<%d%s'%(c,t),bin_,o+k*st) for k in range(a['count'])]
    if a.get('normalized'): out=[tuple(x/(255 if t=='B' else 65535) for x in r) for r in out]
    return [r[0] for r in out] if c==1 else out
def qrot(q,p):
    x,y,z,w=q; tx=2*(y*p[2]-z*p[1]); ty=2*(z*p[0]-x*p[2]); tz=2*(x*p[1]-y*p[0])
    return (p[0]+w*tx+y*tz-z*ty, p[1]+w*ty+z*tx-x*tz, p[2]+w*tz+x*ty-y*tx)
def dunia(nd,p,normal=False):
    s=nd.get('scale',[1,1,1]); q=nd.get('rotation',[0,0,0,1]); t=nd.get('translation',[0,0,0])
    if normal:
        r=qrot(q,[p[i]/s[i] for i in range(3)]); l=sum(x*x for x in r)**.5 or 1; return tuple(x/l for x in r)
    r=qrot(q,[p[i]*s[i] for i in range(3)]); return tuple(r[i]+t[i] for i in range(3))
def bagian(f):
    j,b=muat(f); out=[]
    for nd in j['nodes']:
        assert 'children' not in nd
        for pr in j['meshes'][nd['mesh']]['primitives']:
            a=pr['attributes']
            d={'nama':nd['name'],'mat':pr['material'],'p':[dunia(nd,p) for p in baca(j,b,a['POSITION'])],
               'i':baca(j,b,pr['indices'])}
            if 'NORMAL' in a: d['n']=[dunia(nd,p,True) for p in baca(j,b,a['NORMAL'])]
            if 'TEXCOORD_0' in a: d['uv']=baca(j,b,a['TEXCOORD_0'])
            if 'COLOR_0' in a: d['c']=baca(j,b,a['COLOR_0'])
            out.append(d)
    return j,b,out
def sinar_y(tris_bagian,x,z):
    hit=[]
    for d in tris_bagian:
        P=d['p']
        for k in range(0,len(d['i']),3):
            a,b,c=(P[i] for i in d['i'][k:k+3])
            den=(b[2]-c[2])*(a[0]-c[0])+(c[0]-b[0])*(a[2]-c[2])
            if abs(den)<1e-12: continue
            u=((b[2]-c[2])*(x-c[0])+(c[0]-b[0])*(z-c[2]))/den; v=((c[2]-a[2])*(x-c[0])+(a[0]-c[0])*(z-c[2]))/den
            if u>=-1e-6 and v>=-1e-6 and u+v<=1+1e-6: hit.append(u*a[1]+v*b[1]+(1-u-v)*c[1])
    return sorted(hit)
