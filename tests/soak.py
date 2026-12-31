"""Mashes random buttons for a long time, topping up the player's life now and then so that it gets everywhere. usage: soak.py [frames] [seed] [pal]"""
import sys,random;sys.path.insert(0,'tests')
from md import *
n=int(sys.argv[1]) if len(sys.argv)>1 else 60000;r=random.Random(int(sys.argv[2]) if len(sys.argv)>2 else 1)
m=MD(region=b'pal' if 'pal' in sys.argv else None);m.run(200);sets={};zones=set();P=[];last=m.get('v_dbg_flips',2);still=0
while m.n<n:
    k=r.choices(['a','b','c','up','down','left','right','start'],[30,4,10,8,14,5,5,1])[0];m.run(r.randint(2,5),k);m.run(r.randint(3,28))
    if m.get('game_state')==4 and r.random()<.3:m.put('hp',max(m.get('hp',2),25),2)
    if m.get('game_state')==4 and r.random()<.12:m.put('ehp',min(m.get('ehp',2),9),2)
    if r.random()<.002:m.put('wisp',1);m.put('paid',1);m.put('returned',1)
    s=m.get('cur_set');zones.add(m.get('zone'))
    if s not in sets and m.get('bright')==7:
        m.run(6);sets[s]=m.n;m.shot(f'tests/artifacts/set_{s:02}.png')
    f=m.get('v_dbg_flips',2);still=0 if f!=last or m.get('in_pause') or m.get('held') else still+1;last=f
    if still>60:m.shot('tests/artifacts/stuck.png');raise SystemExit(f'FROZEN at frame {m.n}: state {m.get("game_state")} set {s} v {m.get("v_state")}')
print('ok:',m.n,'frames,',len(sets),'of 59 scenes seen, levels',sorted(z+1 for z in zones),'endings',bin(m.get('sv+15')),'runs',m.get('sv+12',2))
