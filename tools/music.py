"""The soundtrack. The original three-voice tunes are the A sections; here they get FM instruments, chords, echoes, a B section
and sampled drums, and are written as VGM files (5 FM + 3 PSG + noise + PCM on the DAC) for rescomp's XGM2 driver."""
import struct,math,os,numpy as np,sys
sys.path.insert(0,'tools')
NOTE={'c':0,'d':2,'e':4,'f':5,'g':7,'a':9,'b':11}
def parse(s):
    o=[]
    for t in s.split():
        n,l=(t.split(':')+['1'])[:2]
        if n=='r':o.append((None,int(l)))
        else:o.append((NOTE[n[0]]+12*(int(n[-1])+1)+n[1:-1].count('#')-n[1:-1].count('b'),int(l)))
    return o
def steps(v):return sum(l for _,l in v)
def fit(v,n):
    """repeat a voice until it fills n steps"""
    o=[];t=0;i=0
    while t<n:
        m,l=v[i%len(v)];i+=1;l=min(l,n-t);o.append((m,l));t+=l
    return o
def tr(v,k):return [(None if m is None else m+k,l) for m,l in v]
# ---- instruments: algorithm, feedback, 4 operators (S1,S2,S3,S4 as heard: mul,detune,TL,AR,D1R,D2R,D1L,RR,rate scale), fms/ams
P={
 # a breathy flute-oboe for the quiet tunes
 'reed':(4,3,[(1,0,34,20,8,2,3,6,0),(1,0,8,17,6,2,2,7,0),(2,3,46,20,10,3,4,6,0),(1,3,14,17,6,2,2,7,0)],2),
 'choir':(4,2,[(1,3,40,13,4,1,2,5,0),(1,0,12,12,3,1,1,6,0),(2,5,48,12,4,1,2,5,0),(2,2,18,12,3,1,1,6,0)],2),
 'string':(4,4,[(1,3,34,16,5,1,2,5,0),(1,5,14,13,3,1,1,6,0),(3,1,46,16,5,1,3,5,0),(1,2,14,13,3,1,1,6,0)],1),
 'harp':(4,2,[(4,0,44,31,16,8,4,6,1),(1,0,9,31,12,8,5,6,1),(1,0,38,31,14,7,4,6,1),(1,3,13,31,12,8,5,6,1)],0),
 'bell':(4,1,[(7,3,36,31,12,6,5,5,1),(2,0,12,31,11,6,6,5,1),(3,5,42,31,10,5,5,4,1),(1,1,12,31,10,5,5,4,1)],0),
 'bass':(0,4,[(0,0,38,31,10,4,3,7,0),(1,0,34,31,9,4,3,7,0),(1,3,30,31,8,4,3,7,0),(1,0,6,31,8,4,3,9,0)],0),
 'drive':(3,6,[(1,0,30,31,11,5,3,8,1),(2,3,40,31,12,5,3,8,1),(1,0,26,31,9,4,3,8,0),(1,0,5,31,8,4,3,10,0)],0),
 'saw':(3,6,[(1,3,28,31,6,2,2,7,0),(3,0,44,31,8,3,3,7,0),(1,5,24,31,5,2,2,7,0),(1,0,8,27,5,2,2,9,0)],1),
 'horn':(2,5,[(1,0,32,18,7,2,2,7,0),(1,3,42,18,7,2,2,7,0),(1,0,24,17,6,2,2,7,0),(1,0,8,18,5,2,1,8,0)],1),
 'stab':(4,5,[(1,0,28,31,13,7,4,8,1),(1,3,10,31,11,7,5,8,1),(2,0,36,31,13,7,4,8,1),(1,5,13,31,11,7,5,8,1)],0),
 'ice':(5,1,[(3,0,38,31,14,7,6,5,1),(1,3,16,31,11,6,6,5,1),(2,0,17,31,11,6,6,5,1),(5,5,26,31,13,7,6,5,1)],0),
}
CAR={0:[3],1:[3],2:[3],3:[3],4:[1,3],5:[1,2,3],6:[1,2,3],7:[0,1,2,3]}   # carriers, in S1 S2 S3 S4 order
SLOT=[0,8,4,12]                                                          # register offset of S1 S2 S3 S4
SR=44100
class Vgm:
    def __init__(s):s.d=bytearray();s.n=0;s.loop=None;s.reg={}
    def ym(s,port,r,v,force=False):
        if not force and s.reg.get((port,r))==v:return
        s.reg[port,r]=v;s.d+=bytes([0x52+port,r,v])
    def psg(s,v):s.d+=bytes([0x50,v&255])
    def frame(s):s.d.append(0x62);s.n+=735
    def head(s,pcm):
        pre=bytearray()
        for p in pcm:pre+=b'\x67\x66\x00'+struct.pack('<I',len(p))+p
        body=pre+s.d+b'\x66';h=bytearray(0x100);h[:4]=b'Vgm ';struct.pack_into('<I',h,4,0x100+len(body)-4);struct.pack_into('<I',h,8,0x160)
        struct.pack_into('<I',h,0xC,3579545);struct.pack_into('<I',h,0x18,s.n)
        if s.loop is not None:struct.pack_into('<I',h,0x1C,0x100+len(pre)+s.loop[0]-0x1C);struct.pack_into('<I',h,0x20,s.n-s.loop[1])
        struct.pack_into('<I',h,0x24,60);struct.pack_into('<H',h,0x28,9);h[0x2A]=16;struct.pack_into('<I',h,0x2C,7670454);struct.pack_into('<I',h,0x34,0xCC)
        return bytes(h+body)
class FM:
    def __init__(s,v,ch,pan):s.v=v;s.port=ch//3;s.c=ch%3;s.key=ch+(ch>=3);s.pan=pan;s.ins=None;s.vol=0;s.t=0;s.note=None;s.off=0
    def patch(s,name):
        if s.ins==name:return
        s.ins=name;alg,fb,ops,fms=P[name];w=lambda r,x:s.v.ym(s.port,r+s.c,x)
        w(0xB0,fb<<3|alg);w(0xB4,s.pan|fms)
        for o,(mul,dt,tl,ar,d1,d2,sl,rr,rs) in zip(SLOT,ops):
            w(0x30+o,dt<<4|mul);w(0x50+o,rs<<6|ar);w(0x60+o,d1);w(0x70+o,d2);w(0x80+o,sl<<4|rr);w(0x90+o,0)
        s.vol=None
    def volume(s,vol):                                  # vol: extra attenuation on the carriers
        if s.vol==vol:return
        s.vol=vol;alg,fb,ops,_=P[s.ins]
        for i,o in enumerate(SLOT):s.v.ym(s.port,0x40+o+s.c,min(127,ops[i][2]+(vol if i in CAR[alg] else vol//6)))
    def pitch(s,m):
        f=440*2**((m-69)/12);b=max(0,min(7,int((m-9)//12)));n=int(round(144*f*2**20/7670454/2**(b-1))) if b else int(round(144*f*2**21/7670454))
        while n>2047 and b<7:b+=1;n>>=1
        s.v.ym(s.port,0xA4+s.c,b<<3|n>>8,True);s.v.ym(s.port,0xA0+s.c,n&255,True)
    def on(s,m,dur):s.v.ym(0,0x28,s.key,True);s.pitch(m);s.v.ym(0,0x28,0xF0|s.key,True);s.note=m;s.t=0;s.dur=dur
    def tick(s,vib):
        if s.note is None:return
        s.t+=1
        if s.t>=s.dur:s.v.ym(0,0x28,s.key,True);s.note=None
        elif vib and s.t>16 and s.t%3==0:s.pitch(s.note+min(.22,.02*(s.t-16)/3)*math.sin(s.t*.36))
def period(m):return max(1,min(1023,round(3579545/32/(440*2**((m-69)/12)))))
class PSG:
    def __init__(s,v,ch):s.v=v;s.ch=ch;s.note=None;s.t=0;s.vol=15;s.att=0
    def set(s,vol):
        vol=max(0,min(15,int(vol)))
        if vol!=s.vol:s.vol=vol;s.v.psg(0x90|s.ch<<5|vol)
    def on(s,m,dur,att,shape):
        p=period(m);s.v.psg(0x80|s.ch<<5|p&15);s.v.psg(p>>4);s.note=m;s.t=0;s.dur=dur;s.att=att;s.shape=shape;s.set(att+(6 if shape=='pad' else 0))
    def tick(s):
        if s.note is None:return
        s.t+=1
        if s.t>=s.dur:s.note=None;s.set(15);return
        s.set(s.att+(max(0,6-s.t//3) if s.shape=='pad' else s.t//4))
# ---- which chord is under a bar: the notes the accompaniment plays there
def chords(voices,n,w):
    o=[]
    for a in range(0,n,w):
        c={}
        for v,k in voices:
            t=0
            for m,l in v:
                ov=min(t+l,a+w)-max(t,a)
                if m is not None and ov>0:c[m%12]=c.get(m%12,0)+ov*k
                t+=l
        o.append([p for p,_ in sorted(c.items(),key=lambda x:-x[1])][:4])
    return o
def near(pc,ref):return min((pc+12*k for k in range(3,8)),key=lambda m:abs(m-ref))
def place(ch):
    """close voicing of up to 3 chord notes around e4, smooth from bar to bar"""
    o=[];ref=[64,60,67]
    for c in ch:
        c=(c*3)[:3] if c else [];r=[]
        left=list(dict.fromkeys(c))
        for q in ref:
            if not left:r.append(r[-1] if r else None);continue
            b=min(left,key=lambda p:abs(near(p,q)-q));left.remove(b);r.append(near(b,q))
        o.append(r);ref=[x if x else y for x,y in zip(r,ref)]
    return o
DR={'k':0,'s':1,'t':2,'T':3,'c':4,'a':5}               # samples; h and H are PSG noise
def build(name,step,sections,sound,loop=True,drums=None):
    """sections: list of dict(lead,arp,bass,drums, and switches). sound: instruments and levels"""
    v=Vgm();S=sound
    v.ym(0,0x22,8|S.get('lfo',3));v.ym(0,0x27,0);v.ym(0,0x2B,0x80)
    for k in range(6):v.ym(0,0x28,k+(k>=3),True)
    for k in range(4):v.psg(0x9F|k<<5)
    lead=FM(v,0,0xC0);echo=FM(v,1,0x40);arp=FM(v,2,0x80);bass=FM(v,3,0xC0);pad=FM(v,4,0xC0);p1=PSG(v,0);p2=PSG(v,1);p3=PSG(v,2)
    ev={}                                               # frame -> list of actions
    T=0;pcms=[];pcmid={}
    def at(f,fn):ev.setdefault(f,[]).append(fn)
    for sec in sections:
        L=parse(sec['lead']);n=sec.get('n') or steps(L);L=fit(L,n);A=fit(parse(sec['arp']),n);B=fit(parse(sec['bass']),n);w=sec.get('bar',8)
        E=max(1,S.get('echo',3));gate=S.get('gate',.9)
        ins=dict(S);ins.update(sec)
        def put(fm,voice,insname,att,off=0,g=gate,k=0):
            t=0
            for m,l in voice:
                if m is not None:
                    d=max(2,int(l*step*g)) if l*step>6 else l*step
                    def f(m=m,d=d,fm=fm):fm.patch(insname);fm.volume(att);fm.on(m+k,d)
                    if t+off<n:at((T+t+off)*step,f)
                t+=l
        put(lead,L,ins['li'],ins.get('la',0),k=ins.get('lk',0))
        if sec.get('harm'):
            # a second voice below the tune, on chord notes
            ch=chords([(A,1),(B,1)],n,w);H=[];t=0
            for m,l in L:
                if m is None:H.append((None,l))
                else:
                    c=ch[min(len(ch)-1,t//w)] or [m%12];H.append((max((q for p in c for q in(p+12*o for o in range(2,8)) if q<=m-3),default=m-12),l))
                t+=l
            put(echo,H,ins['li'],ins.get('la',0)+9)
        else:put(echo,L,ins['li'],ins.get('la',0)+15,off=E,k=ins.get('lk',0))
        put(arp,A,ins['ai'],ins.get('aa',8),g=1.0)
        put(bass,B,ins['bi'],ins.get('ba',2),g=.94)
        V=place(chords([(A,1),(B,.6),(L,.3)],n,w))
        for i,c in enumerate(V):
            d=w*step-3
            if not c[0]:continue
            f0=(T+i*w)*step+1
            if ins.get('pi'):at(f0,lambda c=c,d=d:(pad.patch(ins['pi']),pad.volume(ins.get('pa',14)),pad.on(c[0],d)))
            if ins.get('psg',True):
                sh=ins.get('ps','pad');att=ins.get('pp',9)
                if sh=='pad':
                    at(f0,lambda c=c,d=d,a=att:(p1.on(c[1],d,a,'pad') if c[1] else 0,p2.on(c[2],d,a+1,'pad') if c[2] else 0))
                else:                                   # a sparkle: broken chord, an octave up
                    for j in range(w):
                        q=c[(0,1,2,1)[j%4]];ch_=(p1,p2)[j&1]
                        if q:at((T+i*w+j)*step+1,lambda q=q,ch_=ch_,a=att:ch_.on(q+12,step*2-1,a,'pluck'))
        dr=(sec.get('drums') or '').replace(' ','')
        if dr:
            for t in range(n):
                fill=sec.get('fill');k=dr[t%len(dr)]
                if fill and t>=n-len(fill):k=fill[t-(n-len(fill))]
                if k in DR:
                    def f(k=k):
                        j=DR[k]
                        if j not in pcmid:pcmid[j]=len(pcms);pcms.append(drums[j])
                        v.d+=bytes([0x90,0,2,0,0x2A,0x91,0,0,1,0,0x92,0])+struct.pack('<I',13300)+bytes([0x95,0,pcmid[j]&255,pcmid[j]>>8,0])
                    at((T+t)*step,f)
                if k in 'hHks' and k!='.' and ins.get('hat',True):
                    a,dd={'h':(9,3),'H':(7,9),'k':(13,1),'s':(6,6)}[k];at((T+t)*step,lambda a=a,dd=dd,k=k:hat.__setitem__(slice(None),[a,dd,0,k]))
        if loop and sec.get('loop'):at(T*step,'loop')
        T+=n
    hat=[15,0,99,'h'];hv=15
    if loop and not any(s.get('loop') for s in sections):ev.setdefault(0,[]).insert(0,'loop')
    v.psg(0xE4)
    total=T*step+(0 if loop else 60);nz=None
    for f in range(total):
        for fn in ev.get(f,[]):
            if fn=='loop':v.loop=(len(v.d),v.n);[x.__setattr__('ins',None) for x in(lead,echo,arp,bass,pad)];v.reg.clear()
        for x in(lead,echo,arp,bass,pad):x.tick(x is lead)
        for x in(p1,p2):x.tick()
        for fn in ev.get(f,[]):
            if fn!='loop':fn()
        if hat[2]<40:
            q=min(15,hat[0]+(hat[2]*7)//max(1,hat[1]+1));z=0xE5 if hat[3]=='s' else 0xE4
            if hat[2]==0 and z!=nz:v.psg(z);nz=z
            if q!=hv:v.psg(0xF0|q);hv=q
            hat[2]+=1
        v.frame()
    if not loop:
        for x in(lead,echo,arp,bass,pad):v.ym(0,0x28,x.key,True)
        for k in range(4):v.psg(0x9F|k<<5)
        v.frame()
    d=v.head(pcms);open(f'res/music/{name}.vgm','wb').write(d);return total/60
# ================================================================ the tunes. A sections: the original score. B sections are new
def songs(D):
    o={}
    def S(name,*a,**k):o[name]=build(name,*a,drums=D,**k)
    A=dict(lead='d4:4 f4:4 a4:6 g4:2 f4:4 e4:4 d4:8 bb3:4 d4:4 f4:6 e4:2 d4:4 c4:4 a3:8 d4:4 f4:4 a4:6 c5:2 d5:4 c5:4 a4:8 bb4:4 a4:4 g4:4 f4:4 e4:4 c#4:4 d4:8',
     arp='d3 a3 d4 a3 '*4+'g3 bb3 d4 bb3 '*2+'d3 a3 d4 a3 '*2+'bb2 f3 bb3 f3 '*4+'f3 a3 c4 a3 '*2+'a2 e3 a3 e3 '*2+'d3 a3 d4 a3 '*4+'bb2 f3 bb3 f3 '*2+'f3 a3 c4 a3 '*2+'g3 bb3 d4 bb3 '*2+'d3 a3 d4 a3 '*2+'a2 e3 c#4 e3 '*2+'d3 a3 d4 a3 '*2,
     bass='d2:16 g2:8 d2:8 bb1:16 f2:8 a1:8 d2:16 bb1:8 f2:8 g2:8 d2:8 a1:8 d2:8')
    B=dict(lead='f4:6 g4:2 a4:8 g4:4 bb4:4 a4:8 f4:4 a4:4 d5:6 e5:2 f5:4 e5:4 c#5:8 d5:6 c5:2 bb4:8 a4:6 g4:2 f4:8 g4:4 f4:4 e4:4 g4:4 a4:12 r:4',
     arp='f3 c4 a3 c4 '*4+'g3 d4 bb3 d4 '*2+'f3 c4 a3 c4 '*2+'d3 a3 f4 a3 '*4+'d3 bb3 f4 bb3 '*2+'a3 e4 c#4 e4 '*2+'bb2 f3 d4 f3 '*4+'f3 c4 a3 c4 '*4+'c3 g3 e4 g3 '*4+'a2 e3 c#4 e3 '*4,
     bass='f2:16 g2:8 f2:8 d2:16 bb1:8 a1:8 bb1:16 f2:16 c2:16 a1:16')
    I=dict(lead='r:32',arp=A['arp'],bass='d2:16 d2:16',n=32)
    S('title',9,[I,dict(A,loop=1),dict(B,ps='pluck',pp=10,drums='T.......t.......'),dict(A,harm=1,drums='T...h...t...h...',ps='pluck',pp=10)],dict(li='reed',ai='harp',aa=8,bi='bass',ba=5,pi='choir',pa=15,echo=3))
    A=dict(lead='f4:3 g4:1 a4:4 c5:4 a4:4 bb4:3 a4:1 g4:4 e4:8 f4:3 g4:1 a4:4 d5:4 c5:4 bb4:2 a4:2 g4:4 f4:8',
     arp='f3 c4 a3 c4 '*4+'g3 d4 bb3 d4 '*2+'c3 g3 e3 g3 '*2+'f3 c4 a3 c4 '*2+'bb2 f3 d3 f3 '*2+'c3 g3 bb3 g3 '*2+'f3 c4 a3 c4 '*2,bass='f2:16 g2:8 c2:8 f2:8 bb1:8 c2:8 f2:8')
    B=dict(lead='d5:4 c5:4 bb4:3 a4:1 g4:4 a4:6 bb4:2 c5:8 bb4:4 a4:4 g4:3 f4:1 e4:4 f4:4 g4:4 c4:8',
     arp='bb2 f3 d4 f3 '*2+'g3 d4 bb3 d4 '*2+'f3 c4 a3 c4 '*4+'g3 d4 bb3 d4 '*2+'c3 g3 e4 g3 '*2+'d3 a3 f3 a3 '*2+'c3 g3 e4 g3 '*2,bass='bb1:8 g2:8 f2:16 g2:8 c2:8 d2:8 c2:8')
    S('rim',10,[A,dict(A,harm=1,ps='pluck',pp=11),B,dict(A,lk=0,harm=1)],dict(li='reed',ai='harp',aa=9,bi='bass',ba=8,pi='string',pa=20,pp=11,echo=2))
    A=dict(lead='r:4 a4:3 bb4:1 a4:8 r:4 g4:3 f4:1 e4:8 r:4 a4:3 c5:1 bb4:6 a4:2 g#4:4 a4:12',arp='a3 r e4 r a3 r f4 r a3 r e4 r a3 r bb3 r g3 r d4 r g3 r bb3 r e3 r b3 r e3 r f3 r',bass='a1:16 g2:8 e2:8 a1:8 bb1:8 e2:4 a1:12',drums='k.......h.......k...h.......s...')
    B=dict(lead='e5:6 d5:2 c5:4 b4:4 c5:6 a4:2 f4:8 d5:6 c5:2 bb4:4 a4:4 g#4:8 b4:8',arp='a3 r c4 r e4 r c4 r f3 r a3 r c4 r a3 r d3 r f3 r bb3 r f3 r e3 r g#3 r b3 r g#3 r ',bass='a1:16 f1:16 d2:8 bb1:8 e2:16',drums='T.......h...t...T.....h.k...a...')
    S('crypt',12,[dict(A,drums=''),A,B,dict(A,harm=1)],dict(li='bell',la=-4,ai='harp',aa=10,bi='bass',ba=5,pi='choir',pa=18,pp=11,echo=3))
    A=dict(lead='e4:2 g4:2 b4:4 a4:2 g4:2 f#4:4 e4:2 g4:2 b4:2 d5:2 c5:4 b4:4 e5:2 d5:2 b4:4 c5:2 b4:2 a4:4 g4:2 a4:2 b4:2 f#4:2 e4:8 g4:2 a4:2 b4:4 d5:2 b4:2 g4:4 a4:2 b4:2 c5:4 b4:2 a4:2 f#4:4 g4:2 f#4:2 e4:4 c4:2 d4:2 e4:4 f#4:2 g4:2 a4:2 b4:2 d#4:8',
     arp='e4 r b3 r g3 b3 r e4 '*2+'c4 r g3 r e3 g3 r c4 '+'d4 r a3 r f#3 a3 r d4 ',bass='e2 e2 e3 e2 '*4+'c2 c2 c3 c2 '*2+'d2 d2 d3 d2 '*2,drums='k.h.s.h.k.hks.hh',fill='k.ssttTT')
    B=dict(lead='b4:6 a4:1 b4:1 c5:4 b4:4 a4:6 g4:1 a4:1 b4:4 g4:4 e5:6 d5:1 e5:1 f#5:4 d5:4 b4:4 d#5:4 e5:4 f#5:4 g5:6 f#5:2 e5:4 d5:4 c5:6 b4:2 a4:4 c5:4 b4:4 a4:4 g4:4 f#4:4 b4:12 r:4',
     arp='e4 g4 b4 g4 '*2+'c4 e4 g4 e4 '*2+'a3 c4 e4 c4 '*2+'e4 g4 b4 g4 '*2+'c4 e4 g4 e4 '*2+'d4 f#4 a4 f#4 '*2+'b3 d#4 f#4 d#4 '*4+'e4 g4 b4 g4 '*4+'a3 c4 e4 c4 '*4+'c4 e4 g4 e4 '*2+'a3 c4 f#4 c4 '*2+'b3 d#4 f#4 d#4 '*4,
     bass='e2 e2 e3 e2 '*2+'c2 c2 c3 c2 '*2+'a1 a1 a2 a1 '*2+'e2 e2 e3 e2 '*2+'c2 c2 c3 c2 '*2+'d2 d2 d3 d2 '*2+'b1 b1 b2 b1 '*4+'e2 e2 e3 e2 '*4+'a1 a1 a2 a1 '*4+'c2 c2 c3 c2 '*2+'a1 a1 a2 a1 '*2+'b1 b1 b2 b1 '*4,drums='k.hks.h.k.k.s.hH',fill='s.sTs.tts.sskkss',li='horn',la=0)
    S('battle',6,[dict(A,drums='c.h.s.h.k.hks.hh'+'k.h.s.h.k.hks.hh'*7),dict(A,harm=1),B],dict(li='saw',la=2,ai='stab',aa=10,bi='drive',ba=1,pi='string',pa=22,pp=10,echo=2,gate=.85))
    A=dict(lead='d4:2 eb4:2 d4:2 a4:2 ab4:4 f4:4 d4:2 eb4:2 d4:2 bb4:2 a4:8 d5:2 c5:2 bb4:2 a4:2 ab4:4 b4:4 a4:2 f4:2 eb4:2 c#4:2 d4:8 f4:2 g4:2 ab4:4 g4:2 f4:2 eb4:4 f4:2 g4:2 ab4:2 b4:2 c5:8 d5:4 eb5:4 d5:2 c5:2 b4:2 ab4:2 a4:4 c#5:4 d5:8',
     arp='d4 d4 r f4 r d4 ab3 r '*2+'c4 c4 r eb4 r c4 g3 r '+'a3 a3 r c#4 r e4 a3 r ',bass='d2 d2 a1 d2 f2 d2 ab2 a2 '*2+'c2 c2 g2 c2 eb2 c2 f#2 g2 '+'a1 a1 e2 a1 c#2 a1 bb1 a1 ',drums='k.hks.h.kkh.s.hs',fill='s.s.ttttTTTTssss')
    B=dict(lead='d5:8 c#5:4 d5:4 f5:8 e5:4 eb5:4 d5:8 bb4:4 g4:4 a4:12 r:4 bb4:8 a4:4 bb4:4 d5:8 c5:4 bb4:4 a4:8 g4:4 f4:4 e4:4 g4:4 bb4:4 c#5:4',
     arp='d4 f4 a4 f4 '*4+'f4 a4 d5 a4 '*4+'g3 bb3 d4 bb3 '*4+'a3 c#4 e4 c#4 '*4+'g3 bb3 d4 bb3 '*4+'bb3 d4 f4 d4 '*4+'d4 f4 a4 f4 '*4+'a3 c#4 g4 c#4 '*4,
     bass='d2 d2 d3 d2 '*4+'bb1 bb1 bb2 bb1 '*4+'g1 g1 g2 g1 '*4+'a1 a1 a2 a1 '*4+'g1 g1 g2 g1 '*4+'bb1 bb1 bb2 bb1 '*4+'d2 d2 d3 d2 '*4+'a1 a1 a2 a1 '*4,drums='k.k.s.h.k.k.s.sh',fill='TTttssTTttsskkkk',li='horn',la=0,pi='choir',pa=12)
    S('boss',5,[dict(A,drums='c.hks.h.kkh.s.hs'+'k.hks.h.kkh.s.hs'*7),dict(A,harm=1),B],dict(li='saw',la=1,ai='stab',aa=9,bi='drive',ba=0,pi='string',pa=20,pp=9,echo=2,gate=.85))
    A=dict(lead='r:4 d5:2 r:2 c5:3 r:5 g4:2 a4:2 c5:8 r:4 d5:2 r:2 f5:3 e5:1 d5:4 c5:8 r:4 a4:3 g4:1 f4:8 g4:4 a4:2 c5:2 d5:12 r:4',arp='d4 a3 r f4 r a3 e4 r d4 a3 r f4 r c4 e4 r c4 g3 r e4 r g3 d4 r bb3 f3 r d4 r f3 c4 r ',bass='d2:16 c2:8 bb1:8 g2:8 a1:8 d2:16',drums='................h.......h...h...')
    B=dict(lead='f5:6 e5:2 d5:4 a4:4 g4:6 a4:2 bb4:8 e5:6 d5:2 c5:4 g4:4 a4:8 r:8',arp='d4 f4 a4 r f4 r d4 r g3 bb3 d4 r bb3 r g3 r c4 e4 g4 r e4 r c4 r f3 a3 c4 r a3 r e4 r',bass='d2:16 g1:16 c2:16 f1:8 a1:8',drums='T.......h.......t.......h...h...')
    S('cistern',11,[A,dict(A,harm=1,ps='pluck',pp=11),B],dict(li='ice',la=-7,ai='harp',aa=10,bi='bass',ba=6,pi='choir',pa=15,pp=11,echo=3))
    A=dict(lead='e4:3 f4:1 e4:4 b3:4 c4:4 b3:8 r:4 e4:3 f4:1 g4:4 f4:2 e4:2 d#4:4 e4:12 g4:3 a4:1 b4:4 a4:2 g4:2 f4:4 e4:8 d#4:4 f#4:4 b3:8',arp='e3 r b3 e3 r f3 c4 r e3 r b3 e3 r d#3 a3 r ',bass='e2:3 e2:1 e2:4 f2:3 f2:1 e2:4 e2:3 e2:1 e2:4 c2:4 b1:4',drums='k..ah...k..as...k..ah..hk.aas...')
    B=dict(lead='b4:4 c5:4 b4:4 g4:4 a4:6 g4:2 f4:8 e4:4 g4:4 b4:4 e5:4 d#5:8 b4:8',arp='e3 g3 b3 g3 e3 g3 b3 g3 c3 e3 g3 e3 c3 e3 g3 e3 f3 a3 c4 a3 f3 a3 c4 a3 b2 d#3 f#3 a3 b2 d#3 f#3 a3',bass='e2:3 e2:1 e2:4 c2:3 c2:1 c2:4 f2:3 f2:1 f2:4 b1:3 b1:1 b1:4',drums='T..ks.a.T..ks.aaT..ks.a.TTttssaa')
    S('furnace',9,[A,dict(A,harm=1),B],dict(li='horn',la=2,ai='stab',aa=10,bi='drive',ba=3,pi='choir',pa=16,pp=10,echo=2))
    A=dict(lead='r:4 g5:2 f#5:2 d5:8 r:4 bb4:2 a4:2 f#4:8 r:4 g4:2 bb4:2 eb5:4 d5:4 r:4 c5:2 bb4:2 a4:8',arp='g4 r d5 r bb4 r d5 r g4 r eb5 r c5 r eb5 r f#4 r d5 r a4 r d5 r g4 r d5 r bb4 r a4 r ',bass='g2:8 eb2:8 d2:8 g2:4 f#2:4')
    S('underwell',14,[A,dict(A,harm=1,drums='T...............T.......t.......')],dict(li='ice',la=-7,ai='bell',aa=10,bi='bass',ba=8,pi='choir',pa=11,pp=10,echo=3))
    A=dict(lead='g4:4 bb4:2 a4:2 g4:4 d5:4 eb5:6 d5:2 c5:4 bb4:4 a4:4 c5:2 bb4:2 a4:4 f#4:4 g4:12 r:4 g5:4 f5:2 eb5:2 d5:4 bb4:4 c5:6 d5:2 eb5:4 c5:4 d5:4 c5:2 bb4:2 a4:4 f#4:2 a4:2 g4:12 r:4',arp='g4 d4 bb3 d4 g4 d4 bb3 d4 eb4 c4 g3 c4 eb4 c4 g3 c4 f#4 d4 a3 d4 f#4 d4 a3 d4 g4 d4 bb3 d4 a4 f#4 d4 a3 ',
     bass='g2 g2 d2 g2 g2 g2 bb2 g2 c2 c2 g2 c2 c2 c2 eb2 c2 d2 d2 a2 d2 d2 d2 f#2 d2 g2 g2 d2 g2 d2 d2 f#2 a2 ',drums='k.hhs.hkk.hhs.hs',fill='ssttTTssttTTkkkk')
    B=dict(lead='eb5:8 d5:4 c5:4 d5:12 bb4:4 c5:8 bb4:4 a4:4 bb4:12 g4:4 eb5:8 f5:4 g5:4 f5:8 d5:8 eb5:4 d5:4 c5:4 bb4:4 a4:8 f#4:8',arp='c4 eb4 g4 eb4 '*4+'g3 bb3 d4 bb3 '*4+'a3 c4 eb4 c4 '*4+'g3 bb3 d4 bb3 '*4+'c4 eb4 g4 eb4 '*4+'bb3 d4 f4 d4 '*4+'c4 eb4 g4 eb4 '*4+'a3 d4 f#4 d4 '*4,
     bass='c2 c2 c3 c2 '*4+'g1 g1 g2 g1 '*4+'a1 a1 a2 a1 '*4+'g1 g1 g2 g1 '*4+'c2 c2 c3 c2 '*4+'bb1 bb1 bb2 bb1 '*4+'c2 c2 c3 c2 '*4+'d2 d2 d3 d2 '*4,drums='k.k.s.h.kkh.s.hh',fill='TTTTttttssssTtss',li='choir',la=-6)
    S('winter',5,[dict(A,drums='c.hhs.hkk.hhs.hs'+'k.hhs.hkk.hhs.hs'*7),dict(A,harm=1,ps='pluck',pp=10),B],dict(li='saw',la=2,ai='ice',aa=9,bi='drive',ba=0,pi='choir',pa=13,pp=9,echo=2,gate=.88))
    A=dict(lead='f4:3 g4:1 a4:4 c5:4 d5:3 c5:1 a4:8 g4:3 a4:1 bb4:4 d5:4 c5:12 f5:3 e5:1 d5:4 c5:4 a4:3 bb4:1 c5:8 d5:3 c5:1 bb4:4 g4:4 f4:12',arp='f3 c4 a3 c4 '*2+'d4 a3 f3 a3 '*2+'g3 d4 bb3 d4 '*2+'c4 g3 e3 g3 '*2+'f3 c4 a3 c4 '*2+'a3 f3 c4 f3 '*2+'bb3 f3 d4 f3 '*2+'f3 c4 a3 c4 '*2,bass='f2:8 d2:8 g2:8 c2:8 f2:8 a1:8 bb1:4 c2:4 f2:8')
    S('dawn',11,[A,dict(A,harm=1,ps='pluck',pp=10)],dict(li='reed',la=-1,ai='harp',aa=7,bi='bass',ba=5,pi='string',pa=14,pp=10,echo=2))
    A=dict(lead='d4:2 f#4:2 a4:4 d5:6 c#5:2 b4:4 a4:4 g4:2 a4:2 b4:4 a4:8 d5:4 e5:4 f#5:6 e5:2 d5:4 b4:4 a4:4 c#5:4 d5:16',arp='d4 a3 f#3 a3 '*4+'g3 b3 d4 b3 '*2+'d4 a3 f#3 a3 '*2+'b3 f#3 d3 f#3 '*2+'g3 b3 d4 b3 '*2+'a3 e3 c#3 e3 '+'d4 a3 f#3 a3 '*5,bass='d2:16 g2:8 d2:8 b1:8 g2:8 a1:4 d2:20')
    S('victory',9,[dict(A,drums='c...h...k...h...'+'k...h...s...h...'*5),dict(A,harm=1,drums='k...h...s...h...',ps='pluck',pp=10)],dict(li='horn',la=2,ai='harp',aa=6,bi='bass',ba=3,pi='string',pa=14,pp=9,echo=2))
    S('dirge',12,[dict(lead='a4:4 g4:2 f4:2 e4:6 d4:2 f4:4 e4:4 d4:2 c#4:2 d4:12',arp='f4:8 c#4:8 d4:8 a3:4 a3:12',bass='d2:8 a1:8 bb1:4 a1:4 d2:16',drums='T.......T.......T.......T...............')],dict(li='choir',la=-6,ai='string',aa=8,bi='bass',ba=3,pi='choir',pa=14,pp=9,echo=2),loop=False)
    return o
