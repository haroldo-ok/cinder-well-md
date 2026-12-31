"""Runs the original game's scripted playtests (tests/scripts/*.txt) against the Mega Drive ROM.  usage: scripts.py [name ...]"""
import sys,re,glob,os;sys.path.insert(0,'tests')
from md import MD
OP={'>=':lambda a,b:a>=b,'<=':lambda a,b:a<=b,'==':lambda a,b:a==b,'!=':lambda a,b:a!=b,'>':lambda a,b:a>b,'<':lambda a,b:a<b}
K={'1':'a','2':'b','up':'up','down':'down','left':'left','right':'right','start':'start','pause':'start'}
def var(v):                                          # save_t is padded differently here: everything after best[] moves 3 bytes on
    m=re.match(r'sv\+(\d+)$',v);return f'sv+{int(m[1])+(3 if int(m[1])>=53 else 0)}' if m else v
def play(f,out='tests/artifacts'):
    m=MD();hold=[];ok=True;said=''
    def run(n):m.run(n,*hold)
    def val(v,w):return m.get(var(v),int(w[1:]) if w else 1)
    for no,l in enumerate(open(f),1):
        a=l.split()
        if not a or a[0] in('symbols','expectpace'):continue
        c=a[0]
        if c=='echo':said=l[5:].strip();print(f'{os.path.basename(f):14}{said}')
        elif c=='run':run(int(a[1]))
        elif c=='tap':m.run(3,K[a[1]]);m.run(2)
        elif c=='pause':m.run(3,'start');m.run(2)
        elif c in('expectvdp','expectcolors'):
            n=len({tuple(x) for x in m.frame().reshape(-1,3)});ok=ok and n>8
        elif c=='hold':hold=[] if a[1]=='none' else [K[a[1]]]
        elif c=='poke':m.put(var(a[1]),int(a[2]),int(a[3][1:]))
        elif c=='print':print('   ',a[1],val(a[1],a[2]))
        elif c=='reset':m.L.retro_reset();m.run(1)
        elif c=='screenshot':m.shot(f"{out}/{os.path.basename(a[1]).replace('.ppm','.png')}")
        elif c=='expect':
            v=val(a[1],a[4] if len(a)>4 else 'w1')
            if not OP[a[2]](v,int(a[3])):print(f'    FAIL line {no}: {l.strip()} (it is {v})');ok=False
        elif c in('pressuntil','waituntil'):
            press=c=='pressuntil'
            lim=int(a[4]) if not press else int(a[5])*int(a[6]);w=[x for x in a[4:] if x.startswith('w')]
            for i in range(lim*2):                    # a little patience: footage may run longer here
                if OP[a[2]](val(a[1],w[0] if w else 'w1'),int(a[3])):break
                if press and i%int(a[6])==0:m.run(3,K[a[4]])
                else:run(1)
            else:print(f'    FAIL line {no}: {l.strip()} (it is {val(a[1],w[0] if w else "w1")}, state {m.get("game_state")} menu {m.get("in_menu")})');ok=False;m.shot(f'{out}/fail.png');break
        else:raise SystemExit(f'{f}:{no}: {c}?')
    print('    ok' if ok else '    FAILED');return ok
if __name__=='__main__':
    fs=[f'tests/scripts/{n}.txt' for n in sys.argv[1:]] or sorted(glob.glob('tests/scripts/*.txt'));bad=[f for f in fs if not play(f)]
    print(len(fs)-len(bad),'of',len(fs),'passed');sys.exit(bool(bad))
