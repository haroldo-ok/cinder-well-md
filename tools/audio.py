"""Synthesises every sound effect and drum (numpy only, 13.3 kHz), builds the soundtrack, and writes res/audio.res and src/audio_data.[ch]"""
import sys,os,wave,numpy as np
sys.path.insert(0,'tools');from config import SFX
from scipy.signal import butter,sosfilt,sosfiltfilt
R=13300;rng=np.random.default_rng(11);pi=np.pi
def t(s):return np.arange(int(s*R))/R
def nz(s):return rng.uniform(-1,1,int(s*R))
def flt(x,lo=None,hi=None,o=2):
    if lo and hi:return sosfilt(butter(o,[lo,hi],'band',fs=R,output='sos'),x)
    return sosfilt(butter(o,lo or hi,'high' if lo else 'low',fs=R,output='sos'),x)
def ex(x,k):return np.exp(-x*k)
def env(x,a,d):n=len(x)/R;return np.minimum(1,x/a)*np.where(x>d,np.maximum(0,1-(x-d)/(n-d+1e-9)),1)
def osc(f,shape='sin'):
    p=np.cumsum(f)/R
    return np.sin(2*pi*p) if shape=='sin' else 2*(p%1)-1 if shape=='saw' else np.where(p%1<.5,1.,-1.) if shape=='sq' else 4*np.abs(p%1-.5)-1
def sweep(x,*pts):
    """frequency through (time,Hz) points"""
    a,b=zip(*pts);return np.exp(np.interp(x,a,np.log(b)))
def mix(*l):
    n=max(len(a)+int(o*R) for a,o,_ in l);z=np.zeros(n)
    for a,o,g in l:i=int(o*R);z[i:i+len(a)]+=a*g
    return z
def drive(x,k):return np.tanh(x*k)/np.tanh(k)
def vowel(x,fs):return sum(g*flt(x,f*.88,min(f*1.13,R*.47)) for f,g in fs)
def ring(fs,s,k,start=0):
    x=t(s);return sum(g*np.sin(2*pi*f*x+i)*ex(x,k*(1+.25*i)) for i,(f,g) in enumerate(fs))
def room(x,s=.22,g=.35):
    """a short stone tail"""
    n=int(s*R);h=nz(s)*ex(t(s),18/s/4);h=flt(h,hi=3200)[:n];h/=np.sqrt((h**2).sum())+1e-9;y=np.convolve(x,h)*g;y[:len(x)]+=x;return y
X={};HALF=set()
def add(n,x,gain=.95,half=False,tail=True):
    x=np.asarray(x,float);x=x-x.mean();k=min(200,len(x)//4);x[-k:]*=np.linspace(1,0,k);X[n]=x/(np.abs(x).max()+1e-9)*gain
    if half:HALF.add(n)
def swing(s=.26,f0=700,f1=2600,g=1):
    x=t(s);n=nz(s);y=np.zeros_like(x);c=sweep(x,(0,f0),(s*.45,f1),(s,f0*.8))
    for i in range(0,len(x),64):                       # moving band
        pass
    lo=flt(n,f0*.7,f0*1.6);md=flt(n,(f0+f1)*.38,(f0+f1)*.6);hi=flt(n,f1*.8,min(f1*1.5,6200));w=np.clip((c-f0)/(f1-f0),0,1)
    return (lo*(1-w)+md*np.sin(w*pi)*1.2+hi*w)*np.sin(pi*np.clip(x/s,0,1))**1.6*g
def thud(f=110,s=.22,k=16):x=t(s);return np.sin(2*pi*np.cumsum(f*(1+2.4*ex(x,55)))/R)*ex(x,k)
def crack(s=.05,lo=1500):return flt(nz(s),lo)*ex(t(s),70)
def growl(s,f,fm,forms,rough=.5,noise=.25):
    x=t(s);w=osc(f(x),'saw')*(1-rough+rough*np.sin(2*pi*np.cumsum(fm(x))/R))+noise*nz(s);return drive(vowel(w,forms),2.2)
def sfx():
    add('swing',swing(),.8)
    add('hit',room(mix((thud(140,.2,18),0,1),(crack(.06),0,.7),(flt(nz(.12),300,1400)*ex(t(.12),30),0,.9)),.12,.25))
    x=t(.32);add('hurt',mix((thud(95,.3,11),0,1.1),(drive(flt(nz(.2),150,900)*ex(t(.2),17),3),0,.8),(growl(.26,lambda x:sweep(x,(0,210),(.08,260),(.26,120)),lambda x:x*0+31,[(620,1),(1100,.7),(2500,.25)],.3,.2)*env(t(.26),.01,.08),.03,.6)))
    add('whoosh',mix((swing(.4,260,1500),0,1),(flt(nz(.4),90,300)*np.sin(pi*t(.4)/.4)**2,0,.9)),.8,True)
    x=t(.75);add('boom',room(mix((np.sin(2*pi*np.cumsum(sweep(x,(0,170),(.08,70),(.75,34)))/R)*ex(x,5),0,1.3),(drive(flt(nz(.6),60,1100)*ex(t(.6),7.5),3),0,.9),(crack(.08,900),0,.7)),.3,.3),.98,True)
    add('clang',mix((ring([(523,1),(1247,.8),(1893,.7),(2741,.55),(3719,.4),(4831,.25)],.55,8),0,1),(crack(.04,2500),0,.8)),.85)
    add('growl',growl(.5,lambda x:80+18*np.sin(x*14)-25*x,lambda x:27+6*np.sin(x*9),[(420,1),(900,.6),(2100,.2)],.7,.3)*env(t(.5),.07,.25),.9,True)
    x=t(.85);add('die',mix((growl(.8,lambda x:sweep(x,(0,190),(.8,42)),lambda x:sweep(x,(0,40),(.8,11)),[(500,1),(1150,.6),(2300,.25)],.7,.35)*env(t(.8),.02,.25),0,1),(flt(nz(.5),1200)*ex(t(.5),7),.25,.25),(thud(60,.4,8),.42,.9)),.92,True)
    c=lambda f:ring([(f,1),(f*2.76,.5),(f*5.4*.5,.35)],.26,16);add('coin',mix((c(1980),0,1),(c(2640),.07,.9),(c(2217),.16,.5),(c(2960),.21,.4)),.75)
    y=np.zeros(1);
    for i,m in enumerate([62,66,69,74,78,81,86,90]):
        f=440*2**((m-69)/12);x=t(.34);y=mix((y,0,1),((np.sin(2*pi*f*x+1.6*np.sin(2*pi*f*2.01*x)*ex(x,9)))*ex(x,8),i*.05,.6))
    add('magic',room(y,.25,.3),.8)
    add('step',mix((thud(120,.09,45),0,.8),(flt(nz(.08),500,2600)*ex(t(.08),50),0,.7)),.55,True)
    x=t(.5);f=sweep(x,(0,210),(.2,330),(.35,260),(.5,380));p=np.cumsum(f)/R;cr=np.where((p%1)<.12,1.,0)*(.6+.4*np.sin(x*31));add('creak',vowel(cr+.05*nz(.5),[(700,1),(1500,.8),(2700,.5)])*env(x,.03,.4),.75)
    y=np.zeros(1)
    for i in range(3):x=t(.13);y=mix((y,0,1),(np.sin(2*pi*np.cumsum(sweep(x,(0,240),(.09,560),(.13,300)))/R)*np.sin(pi*x/.13)+.2*flt(nz(.13),400,1500)*np.sin(pi*x/.13),i*.17,1))
    add('drink',y,.75,True)
    x=t(.045);add('cursor',(np.sin(2*pi*1318*x)+.4*np.sin(2*pi*2637*x))*ex(x,80),.4)
    f=lambda h,s:(np.sin(2*pi*h*t(s)+.9*np.sin(2*pi*h*2*t(s))*ex(t(s),22)))*ex(t(s),15);add('ok',mix((f(784,.1),0,1),(f(1175,.2),.055,1)),.55)
    y=np.zeros(1)
    for i,m in enumerate([60,64,67,72,76,79,84]):y=mix((y,0,1),(f(440*2**((m-69)/12),.42)*1.0+0,i*.07,.7))
    add('heal',room(y,.25,.3),.75)
    x=t(.6);add('fall',mix((np.sin(2*pi*np.cumsum(sweep(x,(0,900),(.6,110)))/R)*env(x,.02,.3)*.7+.5*swing(.6,300,1100),0,1)),.75,True)
    x=t(.65);cr=flt((rng.random(len(x))<.012)*rng.uniform(-1,1,len(x)),900);add('flame',mix((flt(nz(.65),120,1500)*np.sin(pi*np.clip(x/.65,0,1))**.7*(.7+.3*np.sin(x*41)),0,1),(cr*4,0,.8)),.85,True)
    # voices
    x=t(.6);b=np.zeros(1)
    for i in range(7):s=.07+.03*rng.random();q=t(s);f0=180+rng.random()*260;b=mix((b,0,1),(np.sin(2*pi*np.cumsum(sweep(q,(0,f0),(s,f0*2.2)))/R)*np.sin(pi*q/s),i*.075,.8))
    add('cry_murk',mix((b,0,1),(growl(.55,lambda x:70+12*np.sin(x*20),lambda x:x*0+19,[(300,1),(700,.6)],.8,.4)*env(t(.55),.05,.3),0,.9)),.9,True)
    x=t(.5);cl=(np.sin(2*pi*np.cumsum(28+22*x)/R)>.75)*1.;add('cry_spider',mix((flt(nz(.5),2200,5600)*cl*env(x,.01,.35),0,1),(osc(1500+500*np.sin(x*60),'tri')*env(x,.02,.3)*.35*(1-cl),0,1)),.8)
    x=t(.6);add('cry_knight',room(mix((growl(.55,lambda x:98-14*x,lambda x:x*0+49,[(260,1),(820,.8),(1900,.3)],.35,.1)*env(t(.55),.06,.3),0,1),(ring([(330,1),(790,.7),(1310,.5)],.4,9),0,.4)),.3,.4),.9,True)
    x=t(.9);v=1+.03*np.sin(x*36);f=sweep(x,(0,520),(.25,880),(.9,430))*v;add('cry_wraith',room(vowel(.5*osc(f,'saw')+.6*nz(.9),[(900,1),(1700,.8),(3100,.4)])*env(x,.16,.45),.35,.5),.85)
    x=t(.6);f=300+190*np.sin(x*17)*ex(x,2);add('cry_eye',(np.sin(2*pi*np.cumsum(f)/R+4*np.sin(2*pi*np.cumsum(f*1.5)/R)*ex(x,2)))*env(x,.02,.3),.8,True)
    x=t(.75);gr=flt(nz(.75),70,700)*(.4+.6*(np.sin(2*pi*np.cumsum(23-9*x)/R)>0));add('cry_golem',mix((drive(gr,4)*env(x,.05,.45),0,1),(np.sin(2*pi*48*x)*env(x,.05,.4),0,.7)),.95,True)
    a=X['creak'][:int(.24*R)];add('cry_mimic',mix((a,0,1),(crack(.05,800),.25,1),(thud(170,.1,30),.25,1),(growl(.34,lambda x:sweep(x,(0,260),(.34,150)),lambda x:x*0+44,[(650,1),(1500,.8),(2900,.4)],.6,.35)*env(t(.34),.01,.15),.29,.9)),.9)
    x=t(.7);add('cry_cskull',mix((growl(.65,lambda x:sweep(x,(0,150),(.12,230),(.65,90)),lambda x:x*0+35,[(700,1),(1250,.8),(2600,.35)],.55,.3)*env(t(.65),.03,.3),0,1),(X['flame'],0,.5)),.92,True)
    x=t(1.25);f=sweep(x,(0,70),(.3,175),(.6,150),(1.25,48));add('cry_wyrm',room(mix((growl(1.25,lambda q:f*(1+.05*np.sin(q*50)),lambda q:sweep(q,(0,23),(.4,41),(1.25,17)),[(380,1),(850,.9),(1700,.45)],.6,.4)*env(x,.12,.6),0,1),(np.sin(2*pi*np.cumsum(f*.5)/R)*env(x,.1,.6),0,.5)),.35,.35),.98,True)
    x=t(.8);f=sweep(x,(0,330),(.25,311),(.5,247),(.8,233))*(1+.012*np.sin(x*33));add('cry_lost',room(vowel(osc(f,'saw')*.7+.35*nz(.8),[(480,1),(1000,.5),(2400,.2)])*env(x,.12,.45),.35,.5),.8,True)
    x=t(1.4);f=sweep(x,(0,233),(.35,466),(.8,440),(1.4,110))*(1+.012*np.sin(x*30));add('cry_winter',room(mix((growl(1.4,lambda q:f,lambda q:q*0+29,[(500,1),(1150,.8),(2300,.4)],.35,.15)*env(x,.15,.8),0,1),(growl(1.4,lambda q:f*.25,lambda q:q*0+17,[(200,1),(600,.6)],.5,.3)*env(x,.1,.8),0,.9)),.4,.5),.97,True)
    add('hit_soft',mix((thud(90,.2,17),0,1),(flt(nz(.16),180,900)*ex(t(.16),24),0,1),(b[:int(.12*R)],.03,.4)),.9,True)
    add('hit_shell',mix((crack(.04,1200),0,1),(ring([(610,1),(1430,.6),(2310,.4)],.09,45),0,.9),(thud(150,.12,30),0,.9),(crack(.03,2000),.05,.5)))
    add('hit_metal',mix((ring([(415,1),(987,.9),(1661,.8),(2489,.6),(3520,.4),(5100,.2)],.45,10),0,1),(thud(130,.15,25),0,.9),(crack(.03,2200),0,.7)),.92)
    x=t(.38);add('hit_ghost',mix((np.sin(2*pi*np.cumsum(sweep(x,(0,780),(.38,240)))/R+2*np.sin(2*pi*np.cumsum(sweep(x,(0,1170),(.38,300)))/R))*ex(x,8),0,.7),(swing(.3,500,2400),0,.9)),.8)
    add('hit_stone',mix((thud(75,.24,14),0,1.1),(crack(.05,700),0,1),(flt(nz(.25),250,1500)*ex(t(.25),16)*(rng.random(int(.25*R))<.3),.02,1)),.95,True)
    add('hit_wood',mix((ring([(230,1),(540,.7),(910,.4)],.14,30),0,1),(crack(.04,900),0,.8),(thud(120,.1,30),0,.7)))
    add('hit_ice',mix((crack(.05,2600),0,.9),(ring([(1810,1),(2670,.8),(3930,.6),(5230,.4)],.4,12),0,.6),(ring([(2210,1),(3370,.7),(4710,.5)],.3,15),.05,.45),(thud(140,.12,28),0,.7)),.85)
    n=lambda m,s:(osc(t(s)*0+440*2**((m-69)/12),'saw')+osc(t(s)*0+443*2**((m-69)/12),'saw'))*env(t(s),.01,s*.5);add('warn',flt(mix((n(57,.13),0,1),(n(63,.13),.13,1),(n(57,.13),.26,1),(n(63,.3),.39,1)),hi=2600),.8,True)
    y=np.zeros(1)
    for i,m in enumerate((76,83,88)):y=mix((y,0,1),(f_(m),i*.06,.8))
    add('ally',y,.7)
def f_(m):h=440*2**((m-69)/12);x=t(.24);return np.sin(2*pi*h*x+.8*np.sin(2*pi*3*h*x)*ex(x,30))*ex(x,13)
def drums():
    x=t(.26);k=np.sin(2*pi*np.cumsum(46+160*ex(x,42))/R)*ex(x,11)+.4*crack(.26,1500)
    s=.7*np.sin(2*pi*np.cumsum(170+90*ex(t(.22),40))/R)*ex(t(.22),20)+.9*flt(nz(.22),900)*ex(t(.22),15)
    x=t(.34);a=np.sin(2*pi*np.cumsum(105+90*ex(x,18))/R)*ex(x,9)+.15*crack(.34,800)
    x=t(.62);T=np.sin(2*pi*np.cumsum(52+75*ex(x,16))/R)*ex(x,5.5)+.35*flt(nz(.62),80,500)*ex(x,9)+.2*crack(.62,900)
    c=flt(nz(.9),2300)*ex(t(.9),4.2);an=ring([(940,1),(2230,.8),(3510,.6),(4870,.4)],.3,14)
    o=[]
    for d,g in((k,.95),(s,.8),(a,.85),(T,.98),(c,.5),(an,.42)):d=drive(d/np.abs(d).max(),1.4)*g;d[-150:]*=np.linspace(1,0,150);o.append(bytes((np.clip(d*127,-127,127).astype(int)+128).astype(np.uint8)))
    return o
if __name__=='__main__':
    sfx();D=drums();os.makedirs('res/sfx',exist_ok=True);os.makedirs('res/music',exist_ok=True)
    import music;secs=music.songs(D);tot=0
    PRI=dict(cursor=0,step=0,ok=1,whoosh=1,swing=2,coin=2,creak=2,drink=2,flame=2,magic=3,heal=3,fall=3,growl=3,ally=2);res=[];rows=['{ 0, 0, 0, 0 }']
    for n in SFX[1:]:
        x=X[n]
        if n in HALF:x=sosfiltfilt(butter(6,3000,'low',fs=R,output='sos'),x)[::2]
        x=np.concatenate([x,np.zeros(-len(x)%256)]);tot+=len(x)
        w=wave.open(f'res/sfx/{n}.wav','wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(R//2 if n in HALF else R);w.writeframes((np.clip(x,-1,1)*32000).astype('<i2').tobytes());w.close()
        res.append(f'WAV sfx_{n} "sfx/{n}.wav" XGM2 {R//2 if n in HALF else R} FALSE');rows.append(f'{{ sfx_{n}, sizeof(sfx_{n}), {int(n in HALF)}, {PRI.get(n,4)} }}')
    M=list(secs);res+=[f'XGM2 mus_{n} "music/{n}.vgm"' for n in M]
    open('res/audio.res','w').write('NEAR\n'+'\n'.join(res)+'\n')
    h='/* generated by tools/audio.py */\n'+''.join(f'#define MUS_{n.upper()} {i+1}\n' for i,n in enumerate(M))+''.join(f'#define SFX_{n.upper()} {i}\n' for i,n in enumerate(SFX))
    open('src/audio_data.h','w').write(h)
    open('src/audio_data.c','w').write('/* generated by tools/audio.py */\n#include <genesis.h>\n#include "audio.h"\n#include "../res/audio.h"\nconst sfx_t sfx_tab[] = {\n\t'+',\n\t'.join(rows)+'\n};\nconst u8 *const mus_tab[] = { 0, '+', '.join('mus_'+n for n in M)+' };\n')
    print('effects',tot//1024,'KB;',' '.join(f'{k} {v:.0f}s' for k,v in secs.items()))
