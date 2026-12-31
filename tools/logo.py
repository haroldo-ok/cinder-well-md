"""the title, set in Cinzel Decorative (OFL), burnt into the footage of the well"""
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from scipy.ndimage import binary_dilation,distance_transform_edt,gaussian_filter
W,H=320,144;_c={}
def mask():
    if 'm' not in _c:
        S=4;f=ImageFont.truetype('art_src/CinzelDecorative-Black.ttf',50*S);t='CinderweLL'
        im=Image.new('L',(W*S,H*S),0);d=ImageDraw.Draw(im);b=d.textbbox((0,0),t,font=f)
        k=min(1,(W-22)*S/(b[2]-b[0]))
        f=ImageFont.truetype('art_src/CinzelDecorative-Black.ttf',int(50*S*k));b=d.textbbox((0,0),t,font=f)
        d.text(((W*S-(b[2]-b[0]))//2-b[0],128*S-b[3]),t,font=f,fill=255)
        _c['m']=np.array(im.resize((W,H),Image.LANCZOS)).astype(float)/255
        _c['box']=np.argwhere(_c['m']>.5)
    return _c['m']
def put(fr):
    m=mask();y0,y1=_c['box'][:,0].min(),_c['box'][:,0].max();a=fr.astype(float)
    hard=m>.5;shade=gaussian_filter(binary_dilation(hard,iterations=4).astype(float),4);a*=(1-.75*np.clip(shade,0,1))[...,None]
    glow=gaussian_filter(m,7)[...,None];a+=glow*np.array([150,60,10])
    out=binary_dilation(hard,iterations=2);a[out]=[22,6,16]
    e=np.clip(distance_transform_edt(hard)/2.2,0,1);gy,gx=np.gradient(gaussian_filter(m,.8));li=np.clip(.5-(gy*1.1+gx*.6)*1.5,0,1)
    t=np.clip((np.arange(H)-y0)/(y1-y0),0,1)[:,None,None]
    top,mid,bot=np.array([255,250,205.]),np.array([255,190,60.]),np.array([200,50,20.])
    col=np.where(t<.45,top+(mid-top)*t/.45,mid+(bot-mid)*(t-.45)/.55);col=col*(.62+.62*li[...,None])
    k=np.clip(m*1.5-.25,0,1)[...,None];a=a*(1-k)+np.clip(col,0,255)*k
    return np.clip(a,0,255).astype(np.uint8)
if __name__=='__main__':
    a=np.fromfile('build/title1.raw',np.uint8).reshape(H,W,3);Image.fromarray(put(a)).resize((960,432),0).save('prev/logo.png')
