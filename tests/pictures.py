"""Plays scenes in the ROM and compares every picture that appears with what the encoder meant to show (build/vid/*.rgb, from
`python3 tools/encode.py --view`). Any wrong tile, palette or half-drawn page shows up as a picture that matches nothing."""
import sys,glob;sys.path.insert(0,'tests');sys.path.insert(0,'tools')
from md import MD
import numpy as np
from config import SETS
names=list(SETS);LV=np.array([0,1,2,3,4,5,6,7])
def lv(a):return np.rint(a.astype(float)/255*7).astype(np.int8)
m=MD();m.run(200);m.put('sv+56',1);m.put('sv+17',8)          # guided; soft flashes: no motes, no flash, no shake
m.tap('a');m.until(lambda:m.get('in_menu')==1,900,'a',25)
cache={};bad=0;tot=0
def ref(s):
    if s not in cache:cache.clear();cache[s]=lv(np.fromfile(f'build/vid/{s}.rgb',np.uint8).reshape(-1,144,320,3))
    return cache[s]
def watch(n,what):
    global bad,tot
    last=None;seen=set();b=0;t=0;calm=0
    for i in range(n):
        m.run()
        if m.get('bright')<7 or m.get('flt_t') or m.get('tint') or m.get('ally'):calm=0;continue
        calm+=1
        if calm<4:continue                      # a fade or a number has just ended
        f=lv(m.frame()[:144]);k=f.tobytes()
        if k==last:continue
        last=k;t+=1;r=ref(names[m.get('cur_set')]);e=(np.abs(r-f).max(3)>0).reshape(len(r),-1).mean(1);j=int(e.argmin())
        if e[j]>.002:b+=1;m.shot(f'tests/artifacts/bad_{what}_{i}.png');print(f'   {what} frame {i}: {e[j]*100:.1f}% of pixels differ from the nearest picture ({names[m.get("cur_set")]} {j})')
        else:seen.add(j)
    print(f'{what:10} {t} pictures shown, {len(seen)} different ones, {b} wrong');bad+=b;tot+=t
m.run(60);watch(300,'rim')
m.tap('a');m.until(lambda:m.get('in_menu')==3,400);m.run(40);watch(200,'hero')
m.tap('a');m.until(lambda:m.get('in_menu')==2,2000,'a',30);m.run(30);watch(200,'doors')
for t in range(3):m.tap('left',2);watch(60,'door change')
m.put('force_room',4);m.tap('a');watch(1500 if len(sys.argv)>1 else 400,'corridor')
m.until(lambda:m.get('in_menu')==1,1500,'a',30);watch(200,'room');m.tap('down',4);m.tap('down',4);m.tap('a');watch(260,'room act')
m.until(lambda:m.get('in_menu')==2,3000,'a',30);m.put('force_room',1);m.tap('a');m.until(lambda:m.get('game_state')==4,1500)
def menu():
    m.until(lambda:m.get('in_menu')==1,2500,'a',30);m.run(20);m.put('hp',200,2);m.put('maxhp',200,2);m.put('ehp',900,2);m.put('emax',900,2);m.put('oil',9)
menu();
if m.get('trait'):m.put('trait',0);m.put('tint',0)
watch(200,'fight')
for w,d,i in(('strike',0,3),('flare',1,3),('guard',2,0),('attack',0,0),('trick',0,5),('charge',0,1)):
    menu();m.put('intent',i);[m.tap('down',4) for _ in range(d)];m.run(3,'a');watch(330,w)
print('ALL RIGHT' if not bad else 'WRONG PICTURES',tot,'pictures');sys.exit(bool(bad))
