"""A tiny headless front end for the Genesis Plus GX libretro core: run frames, press buttons, read and write the game's variables by
name, take screenshots, record sound.  Needs the core (GPGX_CORE=...so) and out/release/symbol.txt from the build."""
import ctypes as C,os,re,wave,numpy as np
from PIL import Image
CORE=os.environ.get('GPGX_CORE','tests/.core/genesis_plus_gx_libretro.so')
BT=dict(b=0,a=1,start=3,up=4,down=5,left=6,right=7,c=8)      # libretro pad ids as the core maps them: Y=A B=B A=C
class Info(C.Structure):_fields_=[('path',C.c_char_p),('data',C.c_void_p),('size',C.c_size_t),('meta',C.c_char_p)]
ENV=C.CFUNCTYPE(C.c_bool,C.c_uint,C.c_void_p);VID=C.CFUNCTYPE(None,C.c_void_p,C.c_uint,C.c_uint,C.c_size_t);AUD=C.CFUNCTYPE(None,C.c_int16,C.c_int16)
AUB=C.CFUNCTYPE(C.c_size_t,C.POINTER(C.c_int16),C.c_size_t);POL=C.CFUNCTYPE(None);INP=C.CFUNCTYPE(C.c_int16,C.c_uint,C.c_uint,C.c_uint,C.c_uint)
class MD:
    def __init__(s,rom='out/rom.bin',sym='out/release/symbol.txt',region=None):
        s.L=C.CDLL(CORE);s.keys=set();s.fmt=0;s.img=None;s.snd=[];s.rec=False;s.region=region;s.n=0
        def env(cmd,data):
            if cmd==10:s.fmt=C.cast(data,C.POINTER(C.c_int))[0];return True
            if cmd==9:C.cast(data,C.POINTER(C.c_char_p))[0]=b'/tmp';return True
            if cmd==31:C.cast(data,C.POINTER(C.c_char_p))[0]=b'/tmp';return True
            return False
        def vid(d,w,h,p):
            if d:s.img=np.frombuffer(C.string_at(d,h*p),np.uint8).reshape(h,p)[:, :w*(4 if s.fmt==1 else 2)].copy();s.wh=(w,h)
        def aub(d,n):
            if s.rec:s.snd.append(np.frombuffer(C.string_at(d,n*4),np.int16).copy())
            return n
        s.cb=[ENV(env),VID(vid),AUD(lambda l,r:None),AUB(aub),POL(lambda:None),INP(lambda p,dv,i,id_:1 if p==0 and id_ in s.keys else 0)]
        for n,c in zip(('environment','video_refresh','audio_sample','audio_sample_batch','input_poll','input_state'),s.cb):getattr(s.L,'retro_set_'+n)(c)
        s.L.retro_init();d=open(rom,'rb').read()
        if region==b'pal':                      # a European copy of the cartridge: the core then runs at 50 Hz by itself
            d=d[:0x1F0]+b'8   '+d[0x1F4:];rom='/tmp/cinderwell_pal.bin';open(rom,'wb').write(d)
        s.buf=C.create_string_buffer(d,len(d));i=Info(rom.encode(),C.cast(s.buf,C.c_void_p),len(d),None);assert s.L.retro_load_game(C.byref(i))
        s.L.retro_get_memory_data.restype=C.c_void_p;s.L.retro_get_memory_size.restype=C.c_size_t
        s.ram=(C.c_uint8*65536).from_address(s.L.retro_get_memory_data(2));s.sym={}
        for l in open(sym):
            m=re.match(r'([0-9a-fA-F]+)\s+\w\s+(\S+)',l)
            if m:
                k=m[2].split('.')[0]              # a plain name beats a compiler-made local copy
                if k not in s.sym or k==m[2]:s.sym[k]=int(m[1],16)
    def run(s,n=1,*k):
        s.keys={BT[x] for x in k}
        for _ in range(n):s.L.retro_run();s.n+=1
        s.keys=set()
    def tap(s,k,after=8):s.run(3,k);s.run(after)
    def adr(s,name):
        m=re.match(r'(\w+)(?:\+(\d+))?$',name);return (s.sym[m[1]]+int(m[2] or 0))&0xFFFF
    def get(s,name,w=1,signed=False):
        a=s.adr(name);return int.from_bytes(bytes(s.ram[(a+i)^1] for i in range(w)),'big',signed=signed)
    def put(s,name,v,w=1):
        a=s.adr(name)
        for i,b in enumerate((v&((1<<8*w)-1)).to_bytes(w,'big')):s.ram[(a+i)^1]=b
    def until(s,f,limit=900,key=None,every=30):
        for i in range(limit):
            if f():return i
            if key and i%every==0:s.run(2,key)
            else:s.run()
        raise AssertionError(f'timed out at frame {s.n}: state {s.get("game_state")} menu {s.get("in_menu")}')
    def frame(s):
        w,h=s.wh
        if s.fmt==1:return s.img.reshape(h,w,4)[:,:,2::-1].copy()
        v=s.img.view(np.uint16).reshape(h,w)
        return np.stack([(v>>11)*255//31,((v>>5)&63)*255//63,(v&31)*255//31],2).astype(np.uint8)
    def shot(s,p):os.makedirs(os.path.dirname(p) or '.',exist_ok=True);Image.fromarray(s.frame()).save(p)
    def wav(s,p):
        a=np.concatenate(s.snd);w=wave.open(p,'wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(44100);w.writeframes(a.tobytes());w.close();s.snd=[];return a.reshape(-1,2)
def grid(ps,out,cols=3):
    i=[np.array(Image.open(p)) for p in ps]
    while len(i)%cols:i.append(i[0]*0)
    g=np.concatenate([np.concatenate(i[k:k+cols],1) for k in range(0,len(i),cols)]);Image.fromarray(g).save(out)
