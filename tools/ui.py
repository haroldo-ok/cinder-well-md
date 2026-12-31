"""Everything that lives in the fourth palette: letters, icons, bars, the stone panel, big digits, motes, companions -> src/ui_data.[ch]"""
import sys,os,subprocess,numpy as np
from PIL import Image,ImageDraw,ImageFont
PAL=[(0,0,0),(0,0,1),(7,7,5),(7,5,2),(7,1,1),(3,0,1),(7,3,0),(7,6,1),(1,3,7),(3,7,7),(1,5,2),(1,1,2),(4,4,5),(5,1,6),(4,2,1),(7,7,7)]
RGB=np.array(PAL,float)*255/7
def pack(T):return (T.reshape(-1,2)[:,0]<<4|T.reshape(-1,2)[:,1]).astype(np.uint8)
# ---- letters: a hot-metal gradient with a shadow
G=np.load('tools/font1bpp.npy');bits=((G[:,:,None]>>np.arange(7,-1,-1))&1).astype(np.uint8)
grad=[15,15,2,2,2,3,3,3];T=np.zeros((96,8,8),np.uint8)
for i in range(91):
    g=bits[i]
    for y in range(8):
        for x in range(8):
            if g[y,x]:T[i,y,x]=grad[y]
            elif (y and x and g[y-1,x-1]) or (y and g[y-1,x]):T[i,y,x]=1
def icon(ch,rows):
    m={'.':0,'#':1,'r':4,'R':5,'o':6,'y':7,'b':8,'c':9,'g':10,'d':11,'l':12,'v':13,'n':14,'w':15,'p':2,'q':3}
    T[ord(ch)-32]=[[m[c] for c in r] for r in rows]
icon('#',['.RR.RR..','RwrRrrR.','RrrrrrR#','RrrrrrR#','.RrrrR#.','..RrR#..','...R#...','....#...'])
icon('$',['..nnn...','.nyyyn..','nywqqyn.','nyqyynn#','nyqqqyn#','.nyyyn#.','..nnn#..','...##...'])
icon('&',['...o....','...oo...','..oyo.o.','.oyyooo.','.oywyyo.','.oywwyo.','..oyyo..','...oo...'])
icon('*',['..nnn...','..lwl...','..l.l...','.lwrrl..','lwrrrrl.','lrrrrrl#','.lllll#.','..####..'])
icon('@',['...v....','..vwv...','.vwwvv..','vwwvvvv.','.vvvvv#.','..vvv#..','...v#...','....#...'])
icon('>',['.y......','.yyy....','.ywwyy..','.ywwwwyo','.ywwyyo#','.yyyo##.','.yo##...','..#.....'])
icon('<',['........','yyyyyyyo','.ywwwyo#','..ywyo#.','...yo#..','....#...','........','........'])
icon('_',['........','........','nnnnnnnn','qqqqqqqq','nnnnnnnn','########','........','........'])
icon('^',['...q....','..qyq...','.qyyyq..','qyyyyyq.','.#####..','........','........','........'])
for k in range(5):
    t=np.zeros((8,8),np.uint8);t[1]=t[6]=14
    for x in range(8):
        on=x<k*2
        for y in range(2,6):t[y,x]=([2,4,4,5][y-2] if on else 1)
    T[91+k]=t
# ---- the panel, 320x80: worn masonry, bronze edge
def noise(w,h,s,seed,wrap):
    r=np.random.default_rng(seed).random((h//s,w//s));y,x=np.mgrid[0:h,0:w]/s;y0,x0=y.astype(int),x.astype(int);f=lambda t:t*t*(3-2*t);fy,fx=f(y-y0),f(x-x0)
    g=lambda a,b:r[a%r.shape[0],b%r.shape[1]];return (g(y0,x0)*(1-fx)+g(y0,x0+1)*fx)*(1-fy)+(g(y0+1,x0)*(1-fx)+g(y0+1,x0+1)*fx)*fy
B=np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]])/16
n=.6*noise(32,32,8,3,1)+.4*noise(32,32,4,5,1);tile=np.where(np.tile(n,(3,10))[:80]*1.0+(np.tile(B,(24,80))[:80]-.5)*.35>.56,11,1)
for y in range(80):
    r=y//16
    for x in range(320):
        if y%16==15 or (x+(r&1)*16)%32==31:tile[y,x]=0
P=tile.astype(np.uint8)
P[:16][P[:16]==11]=1;P[0]=14;P[79]=14;P[78]=0;P[1]=0;P[14]=0;P[15]=14      # status rows on plain dark, a rule under them
for c in(0,312):
    col=np.array([14,3,14,1,1,14,3,14] if 0 else [14,3,14,1,1,0,14,1]);P[:,c:c+8]=col if c==0 else col[::-1]
    for y0 in range(20,80,24):                                             # studs
        for dy,row in enumerate(['..nn..','.nqqn.','nqwyqn','nqyyqn','.nqqn.','..nn..']):
            for dx,ch in enumerate(row):
                if ch!='.':P[y0+dy,c+1+dx]={'n':14,'q':3,'w':15,'y':7}[ch]
tiles=[];mp=[]
for y in range(10):
    for x in range(40):
        t=P[y*8:y*8+8,x*8:x*8+8].tobytes()
        if t not in tiles:tiles.append(t)
        mp.append(tiles.index(t))
assert len(tiles)<=60,len(tiles)
PT=np.frombuffer(b''.join(tiles),np.uint8).reshape(-1,8,8)
# ---- big digits and BLOCK, 16x16, column by column as sprites want them
F=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',14);big=[]
for i,ch in enumerate('0123456789+-BLOCK'):
    im=Image.new('L',(16,16));d=ImageDraw.Draw(im);b=d.textbbox((0,0),ch,font=F);d.text((7-(b[0]+b[2])/2,7.5-(b[1]+b[3])/2 if ch in'+-' else 2-b[1]),ch,font=F,fill=255)
    m=np.array(im)>110;q=np.zeros((16,16),np.uint8);o=np.zeros_like(m)
    for dy in(-1,0,1,2):
        for dx in(-1,0,1):o|=np.roll(np.roll(m,dy,0),dx,1)
    q[o]=1;ys=np.arange(16)[:,None]*np.ones((1,16),int);cols=np.array([15,15,15,15,2,2,7,7,3,6,6,4,4,4,4,4] if i<12 else [15,15,15,15,15,9,9,9,8,8,8,8,8,8,8,8]);q[m]=cols[ys[m]];big.append(q)
def col(q,n):return b''.join(pack(q[y:y+8,x:x+8]).tobytes() for x in range(0,n*8,8) for y in range(0,n*8,8))
BIG=b''.join(col(q,2) for q in big)
# ---- motes
M=np.zeros((12,8,8),np.uint8)
def dots(i,l):
    for x,y,c in l:M[i,y,x]=c
dots(0,[(3,3,12)]);dots(1,[(3,3,12),(4,3,11),(3,4,11)]);dots(2,[(3,1,8),(3,2,8),(3,3,9)]);dots(3,[(3,0,8),(3,1,8),(3,2,9),(3,3,15)])
dots(4,[(3,3,6)]);dots(5,[(3,3,7),(3,4,6)]);dots(6,[(3,3,7),(4,3,7),(3,4,6),(4,4,6)]);dots(7,[(3,2,6),(2,3,6),(3,3,7),(4,3,6),(3,4,4)])
dots(8,[(3,3,15)]);dots(9,[(3,3,9)]);dots(10,[(3,3,15),(4,3,15),(3,4,15),(4,4,9)]);dots(11,[(3,2,9),(2,3,9),(3,3,15),(4,3,9),(3,4,9)])
# ---- companions, 32x32, from their own footage
def shots(s,c,n,box):
    f=f'build/{s}_{c}.raw'
    if not os.path.exists(f):subprocess.check_call(['build/render',s,c,str(n),f])
    o=[]
    for fr in np.fromfile(f,np.uint8).reshape(-1,144,320,3):
        im=Image.fromarray(fr).crop(box).resize((32,32),Image.BOX);v=np.array(im).astype(float);lum=v.max(2);on=lum>62
        use=np.array([1,2,3,4,5,6,7,8,9,12,14,15] if s=='stam' else [9,10,15,8,2])
        t=np.clip((v-128)*1.25+145,0,255);y,x=np.mgrid[0:32,0:32];t=np.clip(t+(B[y%4,x%4]-.5)[...,None]*26,0,255)
        q=use[((t[:,:,None]-RGB[use][None,None])**2*[1,1.3,.8]).sum(3).argmin(2)].astype(np.uint8)
        if s=='swisp':
            from scipy.ndimage import binary_erosion as E
            i1=E(on,iterations=2);i2=E(on,iterations=4);r=y>23;q[on]=9;q[on&r]=10;q[i1]=np.where(r[i1],10,9);q[i2]=15;eye=E(on,iterations=2)&(lum<190)&(y>16)&(y<27);q[eye]=1
        d=np.zeros_like(on);d[1:]|=on[:-1];d[:-1]|=on[1:];d[:,1:]|=on[:,:-1];d[:,:-1]|=on[:,1:]
        q[~on]=0;q[d&~on]=1;o.append(q)
    return o
A=shots('swisp','idle',8,(106,12,214,120))+shots('stam','idle',4,(135,16,243,124))+shots('stam','act',4,(135,16,243,124))
ALLY=b''.join(col(q,4) for q in A)
def arr(n,b):
    b=bytes(b);return f'const u32 {n}_[{len(b)//4}] = {{\n'+',\n'.join(','.join('0x%08X'%int.from_bytes(b[j:j+4],'big') for j in range(i,min(i+32,len(b)),4)) for i in range(0,len(b),32))+'};\n'
c='/* generated by tools/ui.py */\n#include <genesis.h>\n';h='/* generated by tools/ui.py */\n'
for n,b in(('ui_font',pack(T).tobytes()),('ui_panel',pack(PT).tobytes()),('ui_big',BIG),('ui_motes',pack(M).tobytes()),('ally_tiles',ALLY)):
    c+=arr(n,b).replace(n+'_',n)
    h+=f'extern const u32 {n}[];\n'
c+='const u8 ui_map[400] = {'+','.join(map(str,mp))+'};\nconst u16 ui_pal[16] = {'+','.join('0x%03X'%(r<<1|g<<5|b<<9) for r,g,b in PAL)+'};\n'
h+=f'extern const u8 ui_map[]; extern const u16 ui_pal[];\n#define PANEL_N {len(tiles)}\n'
open('src/ui_data.c','w').write(c);open('src/ui_data.h','w').write(h);print('panel tiles',len(tiles))
# preview
X=RGB.copy();X[0]=(60,30,60);X=X.astype(np.uint8);S=P.copy()
def say(x,y,s):
    for i,ch in enumerate(s):
        g=T[ord(ch)-32];r=S[y*8:y*8+8,(x+i)*8:(x+i)*8+8];r[g>0]=g[g>0]
say(1,0,'#\x7f\x7f\x7f\x7f\x7d\x7b\x7b\x7b 21/30   &3/5   $118  *2  W1-3');say(2,1,'Burning Bone Murk');say(27,1,'\x7f'*7+'\x7c\x7b\x7b\x7b')
say(2,2,'The murk quivers, gathering itself.');say(2,6,'> Strike');say(4,7,'Flare   (1 oil)');say(4,8,'Guard');say(4,9,'Drink tonic')
im=np.zeros((80+40+34,320,3),np.uint8);im[:]=X[0];Y=RGB.astype(np.uint8);im[:80]=Y[S]
for i,q in enumerate(big):im[82:98,i*17:i*17+16]=X[q]
for i in range(12):im[82:90,295-0:295+0]=0
for i,q in enumerate(M):im[82+(i//4)*8:90+(i//4)*8,288+i%4*8:296+i%4*8]=X[q]
im=np.concatenate([im[:104],np.concatenate([X[q] for q in A[:8]]+[X[q]*0 for q in A[:2]],1),np.concatenate([X[q] for q in A[8:]]+[X[q]*0 for q in A[:2]],1)])
os.makedirs('prev',exist_ok=True);Image.fromarray(im).resize((960,im.shape[0]*3),0).save('prev/ui.png')
