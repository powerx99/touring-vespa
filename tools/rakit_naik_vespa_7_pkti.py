import numpy as np, io, json, struct, heapq, sys
import json,struct,io,numpy as np
from PIL import Image
CT={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}
NC={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
def load(path):
    b=open(path,'rb').read()
    n=struct.unpack('<I',b[12:16])[0]
    j=json.loads(b[20:20+n]); bin_=b[20+n+8:]
    def acc(i):
        a=j['accessors'][i]; bv=j['bufferViews'][a['bufferView']]
        dt=np.dtype(CT[a['componentType']]); k=NC[a['type']]
        off=bv.get('byteOffset',0)+a.get('byteOffset',0)
        stride=bv.get('byteStride',0) or dt.itemsize*k
        raw=np.frombuffer(bin_,np.uint8,count=stride*(a['count']-1)+dt.itemsize*k,offset=off)
        out=np.stack([np.frombuffer(raw[s*stride:s*stride+dt.itemsize*k].tobytes(),dt) for s in range(a['count'])])
        if a.get('normalized'): out=out/np.iinfo(dt).max
        return out
    def img(ti):
        im=j['images'][j['textures'][ti]['source']]; bv=j['bufferViews'][im['bufferView']]
        o=bv.get('byteOffset',0); return bin_[o:o+bv['byteLength']], im.get('mimeType')
    prims=[]
    def mat_of(nd):
        T=np.eye(4)
        if 'matrix' in nd: return np.array(nd['matrix']).reshape(4,4).T
        x,y,z,w=nd.get('rotation',[0,0,0,1])
        R=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
        T[:3,:3]=R@np.diag(nd.get('scale',[1,1,1])); T[:3,3]=nd.get('translation',[0,0,0]); return T
    def walk(i,P):
        nd=j['nodes'][i]; M=P@mat_of(nd)
        if 'mesh' in nd:
            for p in j['meshes'][nd['mesh']]['primitives']:
                at=p['attributes']
                V=acc(at['POSITION']).astype(float)@M[:3,:3].T+M[:3,3]
                N=acc(at['NORMAL']).astype(float)@np.linalg.inv(M[:3,:3])
                N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-12
                F=acc(p['indices']).ravel().astype(np.int64).reshape(-1,3) if 'indices' in p else np.arange(len(V)).reshape(-1,3)
                if np.linalg.det(M[:3,:3])<0: F=F[:,::-1]
                m=j['materials'][p['material']]
                d=dict(node=nd.get('name'),mat=m.get('name'),V=V,N=N,F=F,m=m,
                  uv=acc(at['TEXCOORD_0']).astype(float) if 'TEXCOORD_0' in at else None,
                  col=acc(at['COLOR_0']).astype(float) if 'COLOR_0' in at else None,img=None)
                bt=m.get('pbrMetallicRoughness',{}).get('baseColorTexture')
                if bt:
                    d['img']=img(bt['index'])
                    tt=bt.get('extensions',{}).get('KHR_texture_transform')
                    if tt and d['uv'] is not None:
                        d['uv']=d['uv']*tt.get('scale',[1,1])+tt.get('offset',[0,0])
                prims.append(d)
        for c in nd.get('children',[]): walk(c,M)
    for r in j['scenes'][j.get('scene',0)]['nodes']: walk(r,np.eye(4))
    return prims,j

from PIL import Image
U='/mnt/user-data/uploads/'
EX,EXJ=load(U+'Kakek_naik_Vespa_contoh.glb')
VES={p['mat']:p for p in EX if p['mat']!='karakter'}
S=0.40                       # skala karakter -> ruang Vespa (sama untuk ketiganya)
FLOOR=0.527                  # permukaan strip lantai
RNG=np.random.default_rng(1)
def nz(v): return v/(np.linalg.norm(v)+1e-12)
def Rx(a): c,s=np.cos(a),np.sin(a); return np.array([[1,0,0],[0,c,-s],[0,s,c]])
def frame(d,hint):
    a=nz(d); b=nz(hint-a*(hint@a)); return np.stack([a,b,np.cross(a,b)],1)

# ---------- ukur titik pasang dari model contoh ----------
def rayY(p,xz):   # y tertinggi permukaan di (x,z)
    V,F=p['V'],p['F']; A,B,C=V[F[:,0]],V[F[:,1]],V[F[:,2]]
    out=np.full(len(xz),-np.inf)
    d=(B[:,2]-C[:,2])*(A[:,0]-C[:,0])+(C[:,0]-B[:,0])*(A[:,2]-C[:,2]); ok=np.abs(d)>1e-10
    A,B,C,d=A[ok],B[ok],C[ok],d[ok]
    for i,(x,z) in enumerate(xz):
        a=((B[:,2]-C[:,2])*(x-C[:,0])+(C[:,0]-B[:,0])*(z-C[:,2]))/d
        b=((C[:,2]-A[:,2])*(x-C[:,0])+(A[:,0]-C[:,0])*(z-C[:,2]))/d
        c=1-a-b; m=(a>=-1e-9)&(b>=-1e-9)&(c>=-1e-9)
        if m.any(): out[i]=(a*A[:,1]+b*B[:,1]+c*C[:,1])[m].max()
    return out
def grip(side):
    h=VES['hitam']; v=h['V'][h['V'][:,1]>1.2]; v=v[(v[:,0]*side>0)]
    c=(v.min(0)+v.max(0))/2; u=v-v.mean(0); ax=np.linalg.svd(u,full_matrices=False)[2][0]
    if ax[0]*side<0: ax=-ax
    r=np.linalg.norm((v-c)-np.outer((v-c)@ax,ax),axis=1)
    return c,ax,np.median(r)

# ---------- penyederhanaan mesh (quadric edge collapse) ----------
def decimate(V,F,target):
    u,inv=np.unique(V.round(4),axis=0,return_inverse=True); V=u.copy(); F=inv.ravel()[F]
    F=F[(F[:,0]!=F[:,1])&(F[:,1]!=F[:,2])&(F[:,0]!=F[:,2])]
    Q=np.zeros((len(V),4,4)); vf=[set() for _ in V]; faces=[list(f) for f in F]
    for i,f in enumerate(faces):
        a,b,c=V[f]; n=nz(np.cross(b-a,c-a)); pl=np.r_[n,-n@a]
        for k in f: Q[k]+=np.outer(pl,pl); vf[k].add(i)
    ver=[0]*len(V); heap=[]
    def push(a,b):
        q=Q[a]+Q[b]; best=min((np.r_[p,1]@q@np.r_[p,1]+1e-4*np.sum((V[a]-V[b])**2),k) for k,p in enumerate((V[a],V[b],(V[a]+V[b])/2)))
        heapq.heappush(heap,(best[0],a,b,best[1],ver[a],ver[b]))
    for f in faces:
        for a,b in ((f[0],f[1]),(f[1],f[2]),(f[2],f[0])):
            if a<b: push(a,b)
    alive=len(faces)
    while alive>target and heap:
        _,a,b,k,va,vb=heapq.heappop(heap)
        if ver[a]!=va or ver[b]!=vb or not vf[a] or not vf[b]: continue
        V[a]=(V[a],V[b],(V[a]+V[b])/2)[k]; Q[a]+=Q[b]
        for i in list(vf[b]):
            f=faces[i]
            if a in f:
                for x in f: vf[x].discard(i)
                faces[i]=None; alive-=1
            else: f[f.index(b)]=a; vf[a].add(i)
        vf[b]=set(); ver[a]+=1; ver[b]+=1
        for x in {x for i in vf[a] for x in faces[i]}-{a}: push(a,x)
    F=np.array([f for f in faces if f is not None]); used=np.unique(F); m=-np.ones(len(V),int); m[used]=np.arange(len(used))
    V,F=V[used],m[F]
    N=np.zeros_like(V); fn=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]])
    for k in range(3): np.add.at(N,F[:,k],fn)
    N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-12
    return V,N,F

def closest_dist(pts,V,F):   # jarak titik ke permukaan (sampel rapat)
    bc=np.array([(i,j,8-i-j) for i in range(9) for j in range(9-i)])/8
    smp=np.einsum('sk,fkd->fsd',bc,V[F]).reshape(-1,3)
    from scipy.spatial import cKDTree
    return cKDTree(smp).query(pts)[0]

def sph(part,target):
    part['V'],part['N'],part['F']=decimate(part['V'],part['F'],target); part['uv']=None

def build(key,fname,node):
    P,J=load(U+fname)
    body=[p for p in P if p['node']==node]; extra=[p for p in P if p['node']!=node]
    head_extra=[]; bottle=[]; notes={}
    # ----- tubuh: gabung semua primitif -----
    off=0;F=[];
    for p in body: F.append(p['F']+off); off+=len(p['V'])
    F=np.vstack(F); V=np.vstack([p['V'] for p in body]); N=np.vstack([p['N'] for p in body])
    owner=np.concatenate([[i]*len(p['V']) for i,p in enumerate(body)])
    u,first,inv=np.unique(V.round(3),axis=0,return_index=True,return_inverse=True); inv=inv.ravel()
    W0=V[first]; fw=inv[F]
    surf=lambda: (V,F)
    # ----- perbaikan aksesori (di koordinat asli) -----
    for p in extra:
        n=p['node']
        if key=='om' and n.startswith('Cube'):      # alis melayang -> tempel ke dahi
            c=(p['V'].min(0)+p['V'].max(0))/2; y=4.555; x=c[0]
            sk=[b for b in body if b['mat']=='Skin'][0]
            A=sk['V'][sk['F']]
            zs=[]
            for a,b,cc in A:
                d=(b[1]-cc[1])*(a[0]-cc[0])+(cc[0]-b[0])*(a[1]-cc[1])
                if abs(d)<1e-10: continue
                l1=((b[1]-cc[1])*(x-cc[0])+(cc[0]-b[0])*(y-cc[1]))/d
                l2=((cc[1]-a[1])*(x-cc[0])+(a[0]-cc[0])*(y-cc[1]))/d
                if min(l1,l2,1-l1-l2)>=0: zs.append(l1*a[2]+l2*b[2]+(1-l1-l2)*cc[2])
            z=max(zs); q=(p['V']-c)*[0.85,0.55,1.0]; p['V']=q+[x,y,z+0.005]
            p['N']=np.sign(q)*np.abs(p['N']); p['N']/=np.linalg.norm(p['N'],axis=1,keepdims=True)
        elif key=='om':                              # kumis: ikuti lekuk wajah agar terlihat utuh
            sph(p,140); x=p['V'][:,0]; c=(p['V'].min(0)+p['V'].max(0))/2
            p['V'][:,2]+=np.clip(0.09-np.abs(x)*0.45,0,None); p['V'][:,1]+=0.015
        elif key=='nenek' and n in('Cylinder','Cylinder.001','Cylinder.002','Cylinder.003'): bottle.append(p); continue
        elif key=='nenek' and (n=='Cylinder.004' or n=='Sphere.003' or n in('Torus','Torus.001','Torus.002','Torus.003')):
            continue                                 # jari palsu pemegang botol: dibuang
        elif n=='Torus.007': continue                # bando headphone lama: dibangun ulang
        head_extra.append(p)
    # anting/headphone melayang -> geser ke dalam sampai menyentuh kepala/rambut
    hv=[V]; hf=[F]; o=len(V)
    for p in head_extra:
        if p['node'].startswith('helai') or p['node'].startswith('Sphere'):
            hv.append(p['V']); hf.append(p['F']+o); o+=len(p['V'])
    hv=np.vstack(hv); hf=np.vstack(hf); hf=hf[(hv[hf][:,:,1]>3.9).all(1)]
    def snap(parts):
        for side in (-1,1):
            g=[p for p in parts if p['V'][:,0].mean()*side>0]
            if not g: continue
            pts=np.vstack([p['V'] for p in g]); moved=0
            while closest_dist(pts-[side*moved,0,0],hv,hf).min()>0.015 and moved<0.2: moved+=0.005
            for p in g: p['V']=p['V']-[side*moved,0,0]
            notes[f'geser_{g[0]["node"]}']=round(moved,3)
    if key=='mbak': snap([p for p in head_extra if p['node'].startswith('Torus')])
    if key=='nenek':
        cups=[p for p in head_extra if p['node'] in('Cylinder.005','Cylinder.006','Cylinder.007','Cylinder.008','Torus.008','Torus.009')]
        snap(cups)
        a=max(abs(p['V'][:,0]).max() for p in cups if p['node'] in('Cylinder.005','Cylinder.007'))-0.06
        y0=4.40; b=4.97-y0; nt,nr=20,6; vv=[];ff=[]
        for i in range(nt+1):
            t=np.pi*i/nt; c=np.array([a*np.cos(t),y0+b*np.sin(t),0]); out=nz(np.array([np.cos(t)/a,np.sin(t)/b,0]))
            for k in range(nr):
                th=2*np.pi*k/nr; vv.append(c+out*0.038*np.cos(th)+np.array([0,0,0.055])*np.sin(th))
        for i in range(nt):
            for k in range(nr):
                q=i*nr+k; r=i*nr+(k+1)%nr; ff+= [[q,q+nr,r],[r,q+nr,r+nr]]
        vv=np.array(vv); ff=np.array(ff)
        cen=np.repeat([[a*np.cos(np.pi*i/nt),y0+b*np.sin(np.pi*i/nt),0] for i in range(nt+1)],nr,axis=0)
        nn=vv-cen; nn/=np.linalg.norm(nn,axis=1,keepdims=True)
        fn=np.cross(vv[ff[:,1]]-vv[ff[:,0]],vv[ff[:,2]]-vv[ff[:,0]])
        if np.sum(fn*nn[ff[:,0]])<0: ff=ff[:,::-1]
        ref=[p for p in cups if p['node']=='Cylinder.005'][0]
        head_extra.append(dict(node='bando',mat='headphone',m=ref['m'],V=vv,N=nn,F=ff,uv=None,col=None,img=None))
    # sederhanakan aksesori
    for p in head_extra:
        n=p['node']
        if n.startswith('helai'): sph(p,72)
        elif n.startswith('Torus'): sph(p,120)
        elif n.startswith('Sphere') and key!='om': sph(p,min(200,int(len(p['F'])*0.5)))
    # ----- tutup lubang kepala Om -----
    if key=='om':
        from collections import Counter
        E=Counter()
        for t in fw:
            for a,b in ((t[0],t[1]),(t[1],t[2]),(t[2],t[0])): E[(a,b)]+=1
        nxt={b:a for (a,b) in E if (b,a) not in E and W0[a,1]>4 }   # arah tutup berlawanan tepi
        start=next(iter(nxt)); loop=[start]
        while nxt[loop[-1]]!=start: loop.append(nxt[loop[-1]])
        L=W0[loop]; c=L.mean(0); nrm=np.linalg.svd(L-c)[2][2]
        if nrm[1]<0: nrm=-nrm
        rings=[L]+[c+(L-c)*np.cos(t)+nrm*0.19*np.sin(t) for t in (np.pi/6,np.pi/3)]
        cv=np.vstack(rings+[[c+nrm*0.19]]); n=len(L); cf=[]
        for r in range(2):
            for i in range(n):
                a=r*n+i;b=r*n+(i+1)%n; cf+=[[a,b,b+n],[a,b+n,a+n]]
        for i in range(n): cf.append([2*n+i,2*n+(i+1)%n,3*n])
        cf=np.array(cf)
        fn=np.cross(cv[cf[:,1]]-cv[cf[:,0]],cv[cf[:,2]]-cv[cf[:,0]])
        if np.sum(fn@nrm)<0: cf=cf[:,::-1]; fn=-fn
        cn=np.zeros_like(cv)
        for k in range(3): np.add.at(cn,cf[:,k],fn)
        cn/=np.linalg.norm(cn,axis=1,keepdims=True)
        sk=[b for b in body if b['mat']=='Skin'][0]
        head_extra.append(dict(node='tempurung',mat='Skin',m=sk['m'],V=cv,N=cn,F=cf,uv=None,col=None,img=None))
    # ----- sendi: diukur dari irisan vertex -----
    X=W0[:,0];Y=W0[:,1]
    def cen(m): v=W0[m]; return (v.min(0)+v.max(0))/2
    jt={}
    for s,sx in (('L',1),('R',-1)):
        ax=X*sx
        jt['sh'+s]=np.array([sx*0.50,3.68,cen((ax>0.45)&(ax<0.62)&(Y>3.4)&(Y<3.95))[2]])
        jt['el'+s]=cen((ax>0.55)&(Y>2.88)&(Y<3.18))
        jt['wr'+s]=cen((ax>0.66)&(Y>2.38)&(Y<2.55))
        leg=(ax>0.02)&(ax<0.58)
        jt['hp'+s]=np.array([sx*0.23,2.28,cen(leg&(Y>2.1)&(Y<2.45))[2]])
        jt['kn'+s]=cen(leg&(Y>1.15)&(Y<1.45))
        jt['an'+s]=cen(leg&(Y>0.6)&(Y<0.8))*[1,0,1]+[0,0.40,0]
        jt['an'+s][0]=sx*0.43; jt['an'+s][2]=-0.06
    sole=W0[Y<0.6][:,1].min()
    # ----- bobot tulang -----
    B=['pel','tor','head','uaL','faL','haL','thL','snL','ftL','uaR','faR','haR','thR','snR','ftR']; bi={b:i for i,b in enumerate(B)}
    def segd(p,a,b):
        t=np.clip((p-a)@(b-a)/((b-a)@(b-a)),0,1); return np.linalg.norm(p-a-t*(b-a))
    Wt=np.zeros((len(W0),len(B)))
    for i,p in enumerate(W0):
        x,y,z=p; ax=abs(x); s='L' if x>0 else 'R'
        arm=(1.7<y<3.2 and ax>0.555) or (3.2<=y<3.75 and ax>0.50) or (3.75<=y<3.97 and ax>0.52)
        if arm:
            tip=jt['wr'+s]+(jt['wr'+s]-jt['el'+s])*0.9
            d=[segd(p,jt['sh'+s],jt['el'+s]),segd(p,jt['el'+s],jt['wr'+s]),segd(p,jt['wr'+s],tip)]
            b=('ua','fa','ha')[int(np.argmin(d))]
            if y<2.38: b='ha'
            Wt[i,bi[b+s]]=1
        elif y<2.30 and not(ax<0.04 and y>1.9):
            b='th' if y>jt['kn'+s][1] else ('sn' if y>0.50 else 'ft'); Wt[i,bi[b+s]]=1
        elif y<2.55: Wt[i,0]=1
        elif y<4.0: Wt[i,1]=1
        else: Wt[i,2]=1
    adj=[set() for _ in W0]
    for t in fw:
        for a in t: adj[a].update(t)
    jp=np.array([jt[k] for k in jt]+[[0,2.55,0.05]])
    near=np.array([np.linalg.norm(jp-p,axis=1).min()<0.42 or 2.05<p[1]<2.7 and abs(p[0])<0.55 for p in W0])
    rigid=((np.abs(X)>0.6)&(Y<2.38)) | (Y<0.3) | (Y>4.15)
    for it in range(3):
        new=Wt.copy()
        for i in np.where(near&~rigid)[0]:
            new[i]=0.5*Wt[i]+0.5*Wt[list(adj[i])].mean(0)
        Wt=new/new.sum(1,keepdims=True)
    W=Wt[inv]
    # ----- pose -----
    J_={k:v*S for k,v in jt.items()}
    spine=np.array([0,2.55,0.05])*S; neck=np.array([0,4.0,0.02])*S
    jokm=VES['jok']; G={s:grip(sx) for s,sx in (('L',1),('R',-1))}
    def solve(a,c,l1,l2,pole):
        d=c-a; L=np.linalg.norm(d); dn=d/L
        if L>l1+l2-1e-4: raise ValueError('jangkauan kurang %.3f>%.3f'%(L,l1+l2))
        x=(l1*l1-l2*l2+L*L)/(2*L); h=np.sqrt(max(l1*l1-x*x,0)); pp=nz(pole-dn*(pole@dn))
        return a+dn*x+pp*h
    def pose(hipy,hipz,lean):
        T={}; info={}
        hip0=(J_['hpL']+J_['hpR'])/2
        tp=np.array([0,hipy,hipz])-hip0
        T['pel']=(np.eye(3),tp)
        Rt=Rx(lean); sp=spine+tp
        T['tor']=(Rt,sp-Rt@spine)
        nk=Rt@neck+T['tor'][1]; Rh=Rx(np.radians(2))
        T['head']=(Rh,nk-Rh@neck)
        for s,sx in (('L',1),('R',-1)):
            hp,kn,an=J_['hp'+s],J_['kn'+s],J_['an'+s]
            H=hp+tp
            A=np.array([sx*0.118,FLOOR+(jt['an'+s][1]-sole)*S,0.075])
            K=solve(H,A,np.linalg.norm(kn-hp),np.linalg.norm(an-kn),np.array([sx*0.08,1,1]))
            hint=np.array([1,0,0])
            for nm,a0,b0,a1,b1 in (('th',hp,kn,H,K),('sn',kn,an,K,A)):
                R=frame(b1-a1,hint)@frame(b0-a0,hint).T; T[nm+s]=(R,a1-R@a0)
            fv=W0[(X*sx>0.02)&(Y<0.30)]; mid=np.median(fv[:,2])
            toe=fv[fv[:,2]>mid].mean(0)-fv[fv[:,2]<=mid].mean(0); yaw=np.arctan2(toe[0],toe[2])
            c_,s_=np.cos(-yaw),np.sin(-yaw); Ry=np.array([[c_,0,s_],[0,1,0],[-s_,0,c_]])   # luruskan jari kaki ke depan
            T['ft'+s]=(Ry,A-Ry@an)
            info['lutut'+s]=np.degrees(np.arccos(nz(H-K)@nz(A-K)))
            # tangan: jari ke depan-bawah, telapak menghadap bawah, buku jari searah grip
            sh,el,wr=J_['sh'+s],J_['el'+s],J_['wr'+s]
            # bidang telapak diukur dari vertex tangan (PCA), per sisi
            hv_=W0[(X*sx>0.66)&(Y<jt['wr'+s][1]-0.09)&(Y>1.7)]; hm=hv_.mean(0)
            n0=np.linalg.svd(hv_-hm)[2][2]
            if n0[0]*sx>0: n0=-n0
            f0=nz(hm-jt['wr'+s]); n0=nz(n0-f0*(n0@f0))
            gc,gax,gr=G[s]
            f1=nz(np.array([-sx*0.10,-0.30,0.95])); f1=nz(f1-gax*(f1@gax))
            n1=np.cross(gax,f1); n1=n1 if n1[1]<0 else -n1
            Rha=frame(f1,n1)@frame(f0,n0).T
            local=((hm-jt['wr'+s])*1.10+n0*0.075)*S      # pusat genggaman relatif pergelangan
            Wp=gc-Rha@local
            Sh=Rt@sh+T['tor'][1]
            E=solve(Sh,Wp,np.linalg.norm(el-sh),np.linalg.norm(wr-el),np.array([sx*0.8,-1,0]))
            for nm,a0,b0,a1,b1 in (('ua',sh,el,Sh,E),('fa',el,wr,E,Wp)):
                R=frame(b1-a1,hint)@frame(b0-a0,hint).T; T[nm+s]=(R,a1-R@a0)
            T['ha'+s]=(Rha,Wp-Rha@wr)
            info['siku'+s]=180-np.degrees(np.arccos(nz(Sh-E)@nz(Wp-E)))
        return T,info
    def skin(T):
        Vs=V*S; out=np.zeros_like(Vs); Ns=np.zeros_like(Vs)
        for k,b in enumerate(B):
            R,t=T[b]; out+=W[:,k:k+1]*(Vs@R.T+t); Ns+=W[:,k:k+1]*(N@R.T)
        Ns/=np.linalg.norm(Ns,axis=1,keepdims=True)+1e-12
        return out,Ns
    # ----- dudukkan: cari tinggi pinggul agar pantat menyentuh jok -----
    bc=np.array([(i,j,6-i-j) for i in range(7) for j in range(7-i)])/6
    lw=W[:,[0,bi['thL'],bi['thR']]].sum(1)
    sf=F[(lw[F]>0.5).all(1)]
    def seat(hipz,lean):
        hipy=1.10
        for it in range(10):
            T,info=pose(hipy,hipz,lean); Vp,_=skin(T)
            smp=np.einsum('sk,fkd->fsd',bc,Vp[sf]).reshape(-1,3)
            top=rayY(jokm,smp[:,[0,2]]); gap=(smp[:,1]-top)[np.isfinite(top)]
            err=gap.min()+0.004
            if abs(err)<0.001: break
            hipy-=err
        return hipy,info,float(gap.min())
    # cari posisi duduk: siku menekuk ~35 derajat, condong dan geser sekecil mungkin
    best=None
    for hz in (-0.45,-0.43,-0.41,-0.39,-0.37,-0.35,-0.33,-0.31,-0.29,-0.27):
        for ld in range(10,23):
            try: hy,inf,g=seat(hz,np.radians(ld))
            except ValueError: continue
            el=(inf['sikuL']+inf['sikuR'])/2
            cost=abs(el-35)/6+abs(ld-13)/8+abs(hz+0.36)*8
            if best is None or cost<best[0]: best=(cost,hz,np.radians(ld))
    _,hipz,lean=best
    hipy,info,gmin=seat(hipz,lean)
    T,info=pose(hipy,hipz,lean); Vp,Np=skin(T)
    info.update(pinggul=(round(float(hipy),3),hipz),condong_deg=round(float(np.degrees(lean))),sela_jok=gmin)
    # ----- susun primitif hasil -----
    parts=[]
    off=0
    for i,p in enumerate(body):
        n=len(p['V']); parts.append(dict(p,V=Vp[off:off+n],N=Np[off:off+n],region='body',W=W[off:off+n])); off+=n
    R,t=T['head']
    for p in head_extra:
        parts.append(dict(p,V=(p['V']*S)@R.T+t,N=p['N']@R.T,region='head'))
    if bottle:   # botol diikat berdiri di rak belakang
        pv=np.vstack([p['V'] for p in bottle]); 
        q=J['nodes'][[n['name'] for n in J['nodes']].index('Cylinder')]['rotation']
        x,y,z,w=q
        Rb=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
        tr={n['name']:np.array(n.get('translation',[0,0,0])) for n in J['nodes']}
        ymid={'Cylinder':0.23,'Cylinder.003':0.23,'Cylinder.001':0.56,'Cylinder.002':0.70}   # badan, label, leher, tutup: satu sumbu
        for p in bottle:
            n=p['node']; v=(((p['V']-tr[n])@Rb)+[0,ymid[n],0])*S+[0,0.901,-0.785]
            d=dict(p,V=v,N=p['N']@Rb,region='bottle'); sph(d,44) if len(d['F'])>60 else d.update(uv=None)
            parts.append(d)
    return parts,info,notes

# ---------- tulis GLB ----------
def write(path,parts,name):
    b=open(U+'Kakek_naik_Vespa_contoh.glb','rb').read(); n=struct.unpack('<I',b[12:16])[0]
    src=EXJ; sbin=b[20+n+8:]
    out=dict(asset={'version':'2.0','generator':'rakit_naik_vespa.py'},scene=0,scenes=[{'nodes':[]}],nodes=[],meshes=[],materials=[],textures=[],images=[],
             samplers=[{'magFilter':9729,'minFilter':9987,'wrapS':10497,'wrapT':10497}],accessors=[],bufferViews=[],buffers=[])
    buf=bytearray()
    def view(data,target=None):
        while len(buf)%4: buf.append(0)
        d={'buffer':0,'byteOffset':len(buf),'byteLength':len(data)}
        if target: d['target']=target
        buf.extend(data); out['bufferViews'].append(d); return len(out['bufferViews'])-1
    def acc(a,ct,typ,target,minmax=False,norm=False):
        d={'bufferView':view(a.tobytes(),target),'componentType':ct,'count':len(a),'type':typ}
        if minmax: d['min']=a.min(0).tolist(); d['max']=a.max(0).tolist()
        if norm: d['normalized']=True
        out['accessors'].append(d); return len(out['accessors'])-1
    def image(data,mime):
        out['images'].append({'bufferView':view(data),'mimeType':mime}); out['textures'].append({'source':len(out['images'])-1,'sampler':0}); return len(out['textures'])-1
    def prim(V,N,F,mat,uv=None,col=None):
        a={'POSITION':acc(V.astype('<f4'),5126,'VEC3',34962,True),'NORMAL':acc(N.astype('<f4'),5126,'VEC3',34962)}
        if uv is not None: a['TEXCOORD_0']=acc(uv.astype('<f4'),5126,'VEC2',34962)
        if col is not None: a['COLOR_0']=acc((np.clip(col,0,1)*65535).round().astype('<u2'),5123,'VEC4',34962,norm=True)
        return {'attributes':a,'indices':acc(F.ravel().astype('<u2'),5123,'SCALAR',34963),'material':mat}
    def node(nm,prims):
        out['meshes'].append({'name':nm,'primitives':prims}); out['nodes'].append({'name':nm,'mesh':len(out['meshes'])-1})
        out['scenes'][0]['nodes'].append(len(out['nodes'])-1)
    for p in EX:                                  # Vespa: persis dari contoh
        if p['mat']=='karakter': continue
        m=json.loads(json.dumps(p['m'])); pm=m['pbrMetallicRoughness']
        if 'baseColorTexture' in pm: pm['baseColorTexture']={'index':image(*p['img'])}
        out['materials'].append(m)
        node('vespa_'+p['mat'],[prim(p['V'],p['N'],p['F'],len(out['materials'])-1,p['uv'])])
    def merge(lst):
        o=0;F=[]
        for p in lst: F.append(p['F']+o); o+=len(p['V'])
        return np.vstack([p['V'] for p in lst]),np.vstack([p['N'] for p in lst]),np.vstack(F)
    for group,nm in ((('body','head'),name),(('bottle',),'botol')):
        sel=[p for p in parts if p['region'] in group]
        if not sel: continue
        flat=[p for p in sel if p['img'] is None]; prims=[]
        if flat:
            V,N,F=merge(flat)
            col=np.vstack([np.tile(p['m']['pbrMetallicRoughness'].get('baseColorFactor',[1,1,1,1]),(len(p['V']),1)) for p in flat])
            out['materials'].append({'name':nm+'_warna','pbrMetallicRoughness':{'metallicFactor':0,'roughnessFactor':0.9},'doubleSided':True})
            prims.append(prim(V,N,F,len(out['materials'])-1,col=col))
        imgs={}
        for p in sel:
            if p['img'] is not None: imgs.setdefault(p['img'][0],[]).append(p)
        for k,(data,lst) in enumerate(imgs.items()):
            V,N,F=merge(lst); uv=np.vstack([p['uv'] for p in lst])
            im=Image.open(io.BytesIO(data)).convert('RGB').resize((256,256),Image.LANCZOS); bb=io.BytesIO(); im.save(bb,'JPEG',quality=85)
            out['materials'].append({'name':f'{nm}_kain{k}','pbrMetallicRoughness':{'baseColorTexture':{'index':image(bb.getvalue(),'image/jpeg')},'metallicFactor':0,'roughnessFactor':0.9},'doubleSided':True})
            prims.append(prim(V,N,F,len(out['materials'])-1,uv))
        node(nm,prims)
    while len(buf)%4: buf.append(0)
    out['buffers']=[{'byteLength':len(buf)}]
    js=json.dumps(out,separators=(',',':')).encode(); js+=b' '*(-len(js)%4)
    open(path,'wb').write(struct.pack('<4sII',b'glTF',2,28+len(js)+len(buf))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(buf),b'BIN\0')+bytes(buf))

CH=[('om','Om_Botak.glb','OmBotak'),('mbak','Mbak_Galak.glb','MbakGalak'),('nenek','Nenek_Mabuk.glb','NenekMabuk')]
if __name__=='__main__':
    import os
    os.makedirs('/mnt/user-data/outputs',exist_ok=True)
    for key,f,node in CH:
        parts,info,notes=build(key,f,node)
        write(f'/mnt/user-data/outputs/{key}-naik-vespa.glb',parts,key)
        print(key,{k:(round(float(v),3) if np.isscalar(v) else v) for k,v in info.items()},notes)
