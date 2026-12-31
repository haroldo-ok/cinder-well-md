// Footage encoder for the Mega Drive version of Cinderwell.
//   vq pal  MANIFEST OUT.q          pick 3 palettes of 15 (of 512 colours), dither every frame
//   vq enc  MANIFEST IN.q QUAL OUT  build the scene's tile codebook and the clip streams
//   vq view MANIFEST IN.q OUT.vid PNGRAW  decode everything again, as the console will
// MANIFEST: one line per clip:  file nframes kind(loop|back|end|entry) hub(0/1) q
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <vector>
#include <array>
#include <string>
#include <map>
#include <algorithm>
#include <random>
using namespace std;typedef unsigned char u8;typedef unsigned short u16;
enum{W=320,H=144,CW=40,CH=18,NC=720,FB=W*H*3};
static const float WT[3]={.95f,1.3f,.75f};
struct Clip{string file;int n;string kind;int hub;float q,w;vector<u8> rgb;};
static vector<Clip> clips;
// a console picture wants a little more light and colour than the render: the 512 colours are sparse in the dark
static void grade(vector<u8>&v){static float g[256];for(int i=0;i<256;i++)g[i]=255*powf(i/255.f,.90f);
 #pragma omp parallel for
 for(size_t i=0;i<v.size();i+=3){float r=g[v[i]],G=g[v[i+1]],b=g[v[i+2]],l=.3f*r+.59f*G+.11f*b;float o[3]={r,G,b};for(int k=0;k<3;k++){float x=l+(o[k]-l)*1.16f;x=x<0?0:x>255?255:x;v[i+k]=(u8)(x+.5f);}}}
static void manifest(const char*f,bool px){FILE*m=fopen(f,"r");char a[512],k[32];int n,h;float q,w;
 while(fscanf(m,"%511s %d %31s %d %f %f",a,&n,k,&h,&q,&w)==6){Clip c;c.file=a;c.n=n;c.kind=k;c.hub=h;c.q=q;c.w=w;if(px){c.rgb.resize((size_t)n*FB);FILE*r=fopen(a,"rb");if(!r||fread(c.rgb.data(),1,c.rgb.size(),r)!=c.rgb.size()){fprintf(stderr,"short %s\n",a);exit(1);}fclose(r);grade(c.rgb);}clips.push_back(c);}fclose(m);}
static float lev(int l){return l*255.f/7;}
struct Pal{int c[16];float f[16][3];void set(int i,int v){c[i]=v;for(int k=0;k<3;k++)f[i][k]=lev((v>>(3*k))&7);}};  // c: r|g<<3|b<<6
static Pal P[3];
struct L{u8 a,b,k;float e;};static vector<L> lut[3];
static void mklut(int p){lut[p].resize(32768);
 #pragma omp parallel for
 for(int q=0;q<32768;q++){float t[3]={(q&31)*8.226f,((q>>5)&31)*8.226f,(q>>10)*8.226f};L o{0,0,0,1e18f};
  for(int a=1;a<16;a++)for(int b=a;b<16;b++){float d[3],dd=0,dt=0;for(int k=0;k<3;k++){d[k]=P[p].f[b][k]-P[p].f[a][k];dd+=d[k]*d[k]*WT[k];dt+=d[k]*(t[k]-P[p].f[a][k])*WT[k];}
   float r=dd>0?dt/dd:0;int kk=(int)floorf(r*16+.5f);kk=kk<0?0:kk>16?16:kk;r=kk/16.f;float e=0;for(int k=0;k<3;k++){float x=P[p].f[a][k]+d[k]*r-t[k];e+=WT[k]*x*x;}
   float m=(d[0]+d[1]+d[2])/3,ch=0;for(int k=0;k<3;k++)ch+=(d[k]-m)*(d[k]-m);e+=(.11f*dd+.12f*ch)*r*(1-r);if(e<o.e)o=L{(u8)a,(u8)b,(u8)kk,e};}
  lut[p][q]=o;}}
static inline int key(const u8*c){return (c[0]*31+127)/255|((c[1]*31+127)/255)<<5|((c[2]*31+127)/255)<<10;}
struct TileRef{int c,f,t;};
static const u8*tpx(const TileRef&r,int y){return &clips[r.c].rgb[(size_t)r.f*FB+((r.t/CW*8+y)*W+r.t%CW*8)*3];}
static mt19937 rng(7);
// 15 colours for a weighted set of 15-bit colours: k-means, pushed outwards a little, snapped to 9 bits, then refined by swaps
static void choose(vector<pair<int,float>>&h,Pal&pal){
 vector<array<float,3>> C;double best=1e30;vector<array<float,3>> B;
 for(int tr=0;tr<3;tr++){C.clear();
  // k-means++ seeding
  vector<float> d(h.size(),1e12f);uniform_real_distribution<float> U(0,1);
  auto col=[&](int q){return array<float,3>{(q&31)*8.226f,((q>>5)&31)*8.226f,(q>>10)*8.226f};};
  size_t pick=0;double tot=0;for(auto&x:h)tot+=x.second;double r=U(rng)*tot;for(size_t i=0;i<h.size();i++){r-=h[i].second;if(r<=0){pick=i;break;}}
  C.push_back(col(h[pick].first));
  while(C.size()<15){double s=0;for(size_t i=0;i<h.size();i++){auto v=col(h[i].first);float e=0;for(int k=0;k<3;k++)e+=WT[k]*(v[k]-C.back()[k])*(v[k]-C.back()[k]);d[i]=min(d[i],e);s+=d[i]*h[i].second;}
   r=U(rng)*s;pick=h.size()-1;for(size_t i=0;i<h.size();i++){r-=d[i]*h[i].second;if(r<=0){pick=i;break;}}C.push_back(col(h[pick].first));}
  double err=0;for(int it=0;it<12;it++){double S[15][4]={};err=0;for(auto&x:h){auto v=col(x.first);float b=1e12f;int bi=0;for(int j=0;j<15;j++){float e=0;for(int k=0;k<3;k++)e+=WT[k]*(v[k]-C[j][k])*(v[k]-C[j][k]);if(e<b){b=e;bi=j;}}err+=b*x.second;for(int k=0;k<3;k++)S[bi][k]+=v[k]*x.second;S[bi][3]+=x.second;}
   for(int j=0;j<15;j++)if(S[j][3]>0)for(int k=0;k<3;k++)C[j][k]=S[j][k]/S[j][3];}
  if(err<best){best=err;B=C;}}
 float m[3]={0,0,0};for(auto&c:B)for(int k=0;k<3;k++)m[k]+=c[k]/15;
 vector<int> u;pal.set(0,0);
 auto snap=[&](array<float,3>c,float g){int v=0;for(int k=0;k<3;k++){int l=(int)floorf((m[k]+(c[k]-m[k])*g)/255*7+.5f);l=l<0?0:l>7?7:l;v|=l<<(3*k);}return v;};
 for(auto&c:B){int v=snap(c,1.08f);if(find(u.begin(),u.end(),v)!=u.end())v=snap(c,1.f);if(find(u.begin(),u.end(),v)==u.end())u.push_back(v);}
 // fill duplicates with the worst served colours
 while(u.size()<15){double wb=-1;int wv=0;for(auto&x:h){float t[3]={(x.first&31)*8.226f,((x.first>>5)&31)*8.226f,(x.first>>10)*8.226f};float b=1e12f;for(int v:u){float e=0;for(int k=0;k<3;k++){float q=t[k]-lev((v>>(3*k))&7);e+=WT[k]*q*q;}b=min(b,e);}
   int v=0;for(int k=0;k<3;k++)v|=(int)floorf(t[k]/255*7+.5f)<<(3*k);if(b*x.second>wb&&find(u.begin(),u.end(),v)==u.end()){wb=b*x.second;wv=v;}}if(wb<0){for(wv=0;find(u.begin(),u.end(),wv)!=u.end();wv++);}u.push_back(wv);}
 sort(u.begin(),u.end(),[](int a,int b){auto l=[](int v){return (v&7)*3+((v>>3)&7)*6+((v>>6)&7);};return l(a)<l(b);});
 for(int i=0;i<15;i++)pal.set(i+1,u[i]);}
static float terr(const TileRef&r,int p){float e=0;for(int y=0;y<8;y++){const u8*s=tpx(r,y);for(int x=0;x<8;x++)e+=lut[p][key(s+x*3)].e;}return e;}
static double fit(vector<TileRef>&S,vector<int>&as,int iters){double tot=0;
 for(int it=0;it<iters;it++){
  for(int p=0;p<3;p++){vector<float> h(32768,0);for(size_t i=0;i<S.size();i++)if(as[i]==p)for(int y=0;y<8;y++){const u8*s=tpx(S[i],y);for(int x=0;x<8;x++)h[key(s+x*3)]++;}
   vector<pair<int,float>> v;for(int q=0;q<32768;q++)if(h[q]>0)v.push_back({q,powf(h[q],.75f)});if(v.empty())v.push_back({0,1});choose(v,P[p]);mklut(p);}
  tot=0;
  #pragma omp parallel for reduction(+:tot)
  for(size_t i=0;i<S.size();i++){float b=1e30f;for(int p=0;p<3;p++){float e=terr(S[i],p);if(e<b){b=e;as[i]=p;}}tot+=b;}}
 return tot/S.size()/64;}
static float ER[NC][3];
static void do_pal(const char*out){
 vector<TileRef> S;size_t all=0;for(auto&c:clips)all+=(size_t)(c.n*c.w);
 vector<TileRef> A;for(size_t c=0;c<clips.size();c++)for(int f=0;f<clips[c].n;f++)for(int t=0;t<NC;t++)if((c==0&&f==0)||(int)(rng()%1000)<min(1000.f,24000000.f*clips[c].w/(all*NC)))A.push_back({(int)c,f,t});
 S=A;vector<array<float,3>> M(S.size());for(size_t i=0;i<S.size();i++){float m[3]={0,0,0};for(int y=0;y<8;y++){const u8*s=tpx(S[i],y);for(int x=0;x<24;x++)m[x%3]+=s[x]/64.f;}M[i]={m[0],m[1],m[2]};}
 double best=1e30;Pal B[3];
 for(int tr=0;tr<4;tr++){vector<int> as(S.size());array<float,3> C[3];for(auto&c:C)c=M[rng()%M.size()];
  for(int it=0;it<8;it++){double s[3][4]={};for(size_t i=0;i<S.size();i++){float b=1e30f;for(int j=0;j<3;j++){float e=0,la=M[i][0]+M[i][1]+M[i][2]+40,lb=C[j][0]+C[j][1]+C[j][2]+40;for(int k=0;k<3;k++){float d=tr&1?(M[i][k]/la-C[j][k]/lb)*400:M[i][k]-C[j][k];e+=d*d;}if(tr&1)e+=(la-lb)*(la-lb)*.05f;if(e<b){b=e;as[i]=j;}}for(int k=0;k<3;k++)s[as[i]][k]+=M[i][k];s[as[i]][3]++;}
   for(int j=0;j<3;j++)if(s[j][3])for(int k=0;k<3;k++)C[j][k]=s[j][k]/s[j][3];}
  double e=fit(S,as,5);if(e<best){best=e;memcpy(B,P,sizeof P);}}
 memcpy(P,B,sizeof P);for(int p=0;p<3;p++)mklut(p);
 static const int by[4][4]={{0,8,2,10},{12,4,14,6},{3,11,1,9},{15,7,13,5}};
 FILE*o=fopen(out,"wb");for(int p=0;p<3;p++)for(int i=0;i<16;i++){u16 v=P[p].c[i];fwrite(&v,2,1,o);}
 for(size_t c=0;c<clips.size();c++){vector<u8> pv(NC,255);for(int f=0;f<clips[c].n;f++){vector<u8> px(NC*64),pl(NC);
  #pragma omp parallel for
  for(int t=0;t<NC;t++){TileRef r{(int)c,f,t};int b=0;for(int p=0;p<3;p++){ER[t][p]=terr(r,p);if(ER[t][p]<ER[t][b])b=p;}pl[t]=b;}
  // neighbours prefer to share a palette, and a cell prefers to keep the one it had
  for(int it=0;it<3;it++)for(int t=0;t<NC;t++){int x=t%CW,y=t/CW,b=0;float bs=1e30f;for(int p=0;p<3;p++){int d=(x&&pl[t-1]!=p)+(x<CW-1&&pl[t+1]!=p)+(y&&pl[t-CW]!=p)+(y<CH-1&&pl[t+CW]!=p)+(pv[t]<3&&pv[t]!=p);float s=ER[t][p]*(1+.05f*d)+(420.f*d);if(s<bs){bs=s;b=p;}}pl[t]=b;}
  #pragma omp parallel for
  for(int t=0;t<NC;t++){TileRef r{(int)c,f,t};int b=pl[t];
   for(int y=0;y<8;y++){const u8*s=tpx(r,y);for(int x=0;x<8;x++){const L&l=lut[b][key(s+x*3)];px[t*64+y*8+x]=by[y&3][x&3]<l.k?l.b:l.a;}}}
  pv=pl;fwrite(pl.data(),1,NC,o);fwrite(px.data(),1,NC*64,o);}}
 fclose(o);printf("%.1f\n",sqrt(best));}
// ---------------------------------------------------------------- codebook and streams
enum{FD=52};
struct Tile{u8 pal,px[64];int type,id;};            // type 0: 2 colours, 1: 4 colours, 2: raw
static vector<Tile> T;static vector<float> F;static map<string,int> exact;
static void feat(const float px[64][3],float*f){int n=0;for(int y=0;y<8;y+=2)for(int x=0;x<8;x+=2)for(int k=0;k<3;k++)f[n++]=(px[y*8+x][k]+px[y*8+x+1][k]+px[y*8+x+8][k]+px[y*8+x+9][k])*.25f*sqrtf(WT[k]);
 // how busy each half is, so that texture is not swapped for mush
 for(int q=0;q<4;q++){float v=0;int y0=q/2*4,x0=q%2*4;for(int y=0;y<4;y++)for(int x=0;x<3;x++){int i=(y0+y)*8+x0+x;for(int k=0;k<3;k++)v+=fabsf(px[i][k]-px[i+1][k]);}f[n++]=v/36*1.2f;}}
static void tfeat(const Tile&t,float*f){float p[64][3];for(int i=0;i<64;i++)for(int k=0;k<3;k++)p[i][k]=P[t.pal].f[t.px[i]][k];feat(p,f);for(int q=48;q<52;q++)f[q]*=.55f;}
static inline float dist(const float*a,const float*b){float s=0;for(int i=0;i<FD;i++){float d=a[i]-b[i];s+=d*d;}return s/48;}
static int ncol(const u8*p){int m=0;for(int i=0;i<64;i++)m|=1<<p[i];return __builtin_popcount(m);}
static bool reduce(Tile&t,int n,float lim){Tile o=t;int cnt[16]={};for(int i=0;i<64;i++)cnt[t.px[i]]++;int al=0;for(int i=0;i<16;i++)al+=cnt[i]>0;float cost=0;
 while(al>n){float b=1e30f;int bi=0,bj=0;for(int i=0;i<16;i++)if(cnt[i])for(int j=0;j<16;j++)if(j!=i&&cnt[j]){float e=0;for(int k=0;k<3;k++){float d=P[t.pal].f[i][k]-P[t.pal].f[j][k];e+=WT[k]*d*d;}e*=cnt[i];if(e<b){b=e;bi=i;bj=j;}}
  for(int i=0;i<64;i++)if(o.px[i]==bi)o.px[i]=bj;cnt[bj]+=cnt[bi];cnt[bi]=0;al--;cost+=b;if(cost/64>lim*4)return false;}
 float a[FD],c[FD];tfeat(t,a);tfeat(o,c);if(cost/64>lim*2.2f||dist(a,c)>lim)return false;t=o;return true;}
static int cnt[3];
static int addtile(Tile t,float lim){
 string k((char*)&t.pal,65);auto it=exact.find(k);if(it!=exact.end())return it->second;
 int n=ncol(t.px);if(n>2&&reduce(t,2,lim*.5f))n=2;else if(n>4&&reduce(t,4,lim))n=4;
 string k2((char*)&t.pal,65);auto i2=exact.find(k2);if(i2!=exact.end()){exact[k]=i2->second;return i2->second;}
 t.type=n<=2?0:n<=4?1:2;t.id=cnt[t.type]++;T.push_back(t);int id=T.size()-1;exact[k]=exact[k2]=id;F.resize(T.size()*FD);tfeat(t,&F[id*FD]);return id;}
struct Rec{vector<pair<int,int>> ch;vector<char> isnew;};
struct Stream{int c0[3];vector<Rec> r;int snap;};
int main(int c,char**v){string m=v[1];manifest(v[2],m!="view");
 if(m=="pal"){do_pal(v[3]);return 0;}
 FILE*q=fopen(v[3],"rb");for(int p=0;p<3;p++)for(int i=0;i<16;i++){u16 x;fread(&x,2,1,q);P[p].set(i,x);}
 if(m!="enc")return 1;
 float Q=atof(v[4]);vector<vector<u8>> pl(clips.size()),px(clips.size());
 for(size_t i=0;i<clips.size();i++){pl[i].resize(clips[i].n*NC);px[i].resize((size_t)clips[i].n*NC*64);for(int f=0;f<clips[i].n;f++){fread(&pl[i][f*NC],1,NC,q);fread(&px[i][(size_t)f*NC*64],1,NC*64,q);}}fclose(q);
 vector<int> disp(NC,-1);double es=0;long en=0;long nch=0,nfr=0;
 FILE*pv=c>6?fopen(v[6],"wb"):0;
 auto step=[&](int ci,int f,bool full){Rec r;float qq=clips[ci].q*Q;size_t old=T.size();
  for(int t=0;t<NC;t++){float sp[64][3];const TileRef tr{ci,f,t};for(int y=0;y<8;y++){const u8*s=tpx(tr,y);for(int x=0;x<8;x++)for(int k=0;k<3;k++)sp[y*8+x][k]=s[x*3+k];}
   float g[FD];feat(sp,g);float act=(g[48]+g[49]+g[50]+g[51])/4;float lum=0;for(int i=0;i<48;i++)lum+=g[i]/48;float th=26*qq*(.45f+min(act,24.f)/12)*(.55f+min(lum,110.f)/110);
   Tile n;n.pal=pl[ci][f*NC+t];memcpy(n.px,&px[ci][((size_t)f*NC+t)*64],64);
   float own[FD];tfeat(n,own);float e0=dist(g,own);
   if(disp[t]>=0&&dist(g,&F[disp[t]*FD])<e0+th){if(full){r.ch.push_back({t,disp[t]});r.isnew.push_back(0);}es+=dist(g,&F[disp[t]*FD]);en++;continue;}
   int b=-1;float be=1e30f;string k((char*)&n.pal,65);auto it=exact.find(k);if(it!=exact.end()){b=it->second;be=0;}
   else{for(size_t i=0;i<T.size();i++){float e=dist(g,&F[i*FD]);if(e<be){be=e;b=i;}}if(be>=e0+th*.95f)b=-1;}
   bool nw=false;if(b<0){size_t s0=T.size();b=addtile(n,th*.8f);nw=T.size()>s0;}
   if(b!=disp[t]||full){r.ch.push_back({t,b});r.isnew.push_back(nw);}disp[t]=b;es+=dist(g,&F[b*FD]);en++;}
  nch+=r.ch.size();nfr++;
  if(pv){vector<u8> o(FB);for(int t=0;t<NC;t++)for(int i=0;i<64;i++)for(int k=0;k<3;k++)o[((t/CW*8+i/8)*W+t%CW*8+i%8)*3+k]=(u8)P[T[disp[t]].pal].f[T[disp[t]].px[i]][k];fwrite(o.data(),1,FB,pv);}
  return r;};
 // hubs first: every other clip starts and ends on one
 vector<Stream> st(clips.size()*2);vector<vector<int>> hub(clips.size());int h0=0;for(size_t i=0;i<clips.size();i++)if(clips[i].hub){h0=i;break;}
 for(size_t i=0;i<clips.size();i++)if(clips[i].hub||clips[i].kind=="entry"){Stream&s=st[i*2];memcpy(s.c0,cnt,12);s.r.push_back(step(i,0,true));hub[i]=disp;s.snap=1;}
 for(int pass=0;pass<2;pass++)for(size_t i=0;i<clips.size();i++)if(clips[i].hub==1-pass){Stream&s=st[i*2+1];memcpy(s.c0,cnt,12);bool own=clips[i].hub||clips[i].kind=="entry";disp=own?hub[i]:hub[h0];s.r.clear();for(int f=own?1:0;f<clips[i].n;f++)s.r.push_back(step(i,f,false));}
 if(pv)fclose(pv);
 // ---- write: header, palettes, codebook, streams
 int b4=cnt[0],b16=cnt[0]+cnt[1],tot=T.size();if(tot>8191){printf("too many tiles %d\n",tot);return 2;}
 vector<u8> o;auto w8=[&](int x){o.push_back(x);};auto w16=[&](int x){w8(x>>8&255);w8(x&255);};
 vector<int> ord[3];for(int i=0;i<tot;i++)ord[T[i].type].push_back(i);
 FILE*fo=fopen(v[5],"wb");
 w16(cnt[0]);w16(cnt[1]);w16(cnt[2]);w16(clips.size());
 for(int p=0;p<3;p++)for(int i=0;i<16;i++)w16((P[p].c[i]&7)<<1|((P[p].c[i]>>3)&7)<<5|((P[p].c[i]>>6)&7)<<9);
 for(int i:ord[2])for(int k=0;k<64;k+=2)w8(T[i].px[k]<<4|T[i].px[k+1]);
 for(int i:ord[1]){int cl[4]={0,0,0,0},n=0;for(int k=0;k<64;k++)if(find(cl,cl+n,(int)T[i].px[k])==cl+n)cl[n++]=T[i].px[k];for(;n<4;n++)cl[n]=cl[0];w16(cl[0]<<12|cl[1]<<8|cl[2]<<4|cl[3]);for(int y=0;y<8;y++){int a=0,b=0;for(int x=0;x<8;x++){int z=find(cl,cl+4,(int)T[i].px[y*8+x])-cl;a=a<<1|(z&1);b=b<<1|(z>>1);}w8(a);w8(b);}}
 for(int i:ord[0])for(int y=0;y<8;y++){int a=0,c0=T[i].px[0];for(int x=0;x<8;x++)a=a<<1|(T[i].px[y*8+x]!=c0);w8(a);}
 for(int i:ord[0]){int c0=T[i].px[0],c1=c0;for(int k=0;k<64;k++)if(T[i].px[k]!=c0)c1=T[i].px[k];w8(c0<<4|c1);}
 size_t tiles=o.size();if(o.size()&1)w8(0);
 vector<pair<size_t,int>> tab;vector<u8> s;auto x8=[&](int x){s.push_back(x);};
 for(auto&z:st){if(z.r.empty()){tab.push_back({0,0});continue;}if(s.size()&1)x8(0);tab.push_back({s.size(),(int)z.r.size()});for(int k=0;k<3;k++){x8(z.c0[k]>>8);x8(z.c0[k]&255);}
  for(auto&r:z.r){int p=0;for(size_t i=0;i<r.ch.size();){int t=r.ch[i].first;int sk=t-p;while(sk>126){x8(126);sk-=126;}if(sk)x8(sk);
    // cells: 0x80|pal<<2|type = next new tile, 0xC0|... = known tile (2 bytes: 11pp iiii iiii iiii + i12 in the length?)
    while(i<r.ch.size()&&r.ch[i].first==t){Tile&u=T[r.ch[i].second];if(r.isnew[i])x8(0x80|u.pal<<2|u.type);else{int id=(u.type==0?0:u.type==1?b4:b16)+u.id;if(id<1024*0+4096)x8(0xC0|u.pal<<4|id>>8);else{x8(0x90|u.pal);x8(id>>8);}x8(id&255);}t++;i++;}p=t;}
   x8(0);}}
 for(auto&t:tab){size_t a=t.second?t.first:0;w16(a>>16);w16(a&65535);w16(t.second);}
 o.insert(o.end(),s.begin(),s.end());if(o.size()&1)o.push_back(0);
 fwrite(o.data(),1,o.size(),fo);fclose(fo);
 printf("%zu %d %d %d %zu %.2f %.0f\n",o.size(),cnt[0],cnt[1],cnt[2],s.size(),sqrt(es/en),(double)nch/nfr);}
