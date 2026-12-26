// Small packet SDF ray-marcher for the @harkuni_birsahifa reel engine (g++ -Ofast -march=native).
#include <math.h>
#include <string.h>
#include <stdlib.h>
#include <vector>
#include <algorithm>
#ifdef __AVX512F__
#include <immintrin.h>
#endif
#define W 16
typedef float vf __attribute__((vector_size(64)));
typedef int vi __attribute__((vector_size(64)));
static inline float vsqrt(float a){return sqrtf(a);}
static inline vf vsqrt(vf a){
#ifdef __AVX512F__
  return (vf)_mm512_sqrt_ps((__m512)a);
#else
  vf r; for(int i=0;i<W;i++) r[i]=sqrtf(a[i]); return r;
#endif
}
static inline float vmin(float a,float b){return a<b?a:b;} static inline float vmax(float a,float b){return a>b?a:b;}
static inline vf vmin(vf a,vf b){return a<b?a:b;} static inline vf vmax(vf a,vf b){return a>b?a:b;}
static inline vf vmin(vf a,float b){vf c=b-(vf){};return a<c?a:c;} static inline vf vmax(vf a,float b){vf c=b-(vf){};return a>c?a:c;}
template<class F> static inline F vabs(F a){return vmax(a,-a);}
template<class F> static inline F clamp01(F a){return vmin(vmax(a,0.f),1.f);}
template<class F> static inline F len3(F x,F y,F z){return vsqrt(x*x+y*y+z*z);}
template<class F> static inline F len2(F x,F y){return vsqrt(x*x+y*y);}
static inline bool anyv(vi m){
#ifdef __AVX512F__
  return _mm512_test_epi32_mask((__m512i)m,(__m512i)m)!=0;
#else
  int r=0; for(int i=0;i<W;i++) r|=m[i]; return r!=0;
#endif
}
#define NC 56
struct Prim{ float type,grp,op,k,mat,col[3],R[9],T[3],p[6],tex,tm,su,sv,ou,ov,bc[3],br,rough,spec,emi,a,b,c,noshadow,ds,sheen,sss,pad[10]; };
static_assert(sizeof(Prim)==NC*4,"prim");
struct Light{ float type,pos[3],col[3],ks,shadow,ref,spec,pad; };
struct Tex{const float*d;int w,h;};

template<class F> static inline F prim_d(const Prim&P,F x,F y,F z){
  F lx=P.R[0]*x+P.R[1]*y+P.R[2]*z+P.T[0], ly=P.R[3]*x+P.R[4]*y+P.R[5]*z+P.T[1], lz=P.R[6]*x+P.R[7]*y+P.R[8]*z+P.T[2];
  const float*p=P.p; F d;
  switch((int)P.type){
  case 0:{ F a=lx*(1/p[0]),b=ly*(1/p[1]),c=lz*(1/p[2]); F k0=len3(a,b,c); F a2=a*(1/p[0]),b2=b*(1/p[1]),c2=c*(1/p[2]); F k1=len3(a2,b2,c2)+1e-6f; d=k0*(k0-1.f)/k1; }break;
  case 1:{ float h=p[0],r1=p[1],r2=p[2]; float b=(r1-r2)/h; if(b>.999f)b=.999f; if(b<-.999f)b=-.999f; float a=sqrtf(1-b*b); F q=len2(lx,lz); F k=ly*a-q*b; // dot(q,(-b,a))
      F d1=len2(q,ly)-r1, d2=len2(q,ly-h)-r2, d3=q*a+ly*b-r1; d= k<0.f? d1 : (k>a*h? d2:d3); }break;
  case 2:{ F qx=vabs(lx)-(p[0]-p[3]),qy=vabs(ly)-(p[1]-p[3]),qz=vabs(lz)-(p[2]-p[3]); d=len3(vmax(qx,0.f),vmax(qy,0.f),vmax(qz,0.f))+vmin(vmax(qx,vmax(qy,qz)),0.f)-p[3]; }break;
  case 3:{ F q=len2(lx,lz)-p[0]; d=len2(q,ly)-p[1]; }break;
  case 4:{ F qx=len2(lx,lz)-(p[1]-p[2]),qy=vabs(ly)-(p[0]-p[2]); d=vmin(vmax(qx,qy),0.f)+len2(vmax(qx,0.f),vmax(qy,0.f))-p[2]; }break;
  case 5:{ // tapered rounded box: half (p0,p1,p2) at bottom, top scale p4, round p3
      F s=clamp01(ly*(.5f/p[1])+.5f); F m=1.f+(p[4]-1.f)*s; F qx=vabs(lx)-(p[0]*m-p[3]),qy=vabs(ly)-(p[1]-p[3]),qz=vabs(lz)-(p[2]*m-p[3]);
      d=(len3(vmax(qx,0.f),vmax(qy,0.f),vmax(qz,0.f))+vmin(vmax(qx,vmax(qy,qz)),0.f)-p[3])*.92f; }break;
  case 6:{ // capped torus in xy, opening around +y; p0=ra p1=rb p2=sin p3=cos
      F ax=vabs(lx); F k= p[3]*ax>p[2]*ly ? ax*p[2]+ly*p[3] : len2(ax,ly); d=vsqrt(vmax(lx*lx+ly*ly+lz*lz+p[0]*p[0]-2.f*p[0]*k,0.f))-p[1]; }break;
  case 7:{ // cut sphere (eyelid): r=p0, plane normal (0,p1,p2) offset p3, smoothing p4
      F s=len3(lx,ly,lz)-p[0]; F pl=ly*p[1]+lz*p[2]-p[3]; F h=vmax(p[4]-vabs(s-pl),0.f)*(1/p[4]); d=vmax(s,pl)+h*h*p[4]*.25f; }break;
  default: d=lx*0.f+1e9f;
  }
  return d*P.ds;
}
struct Act{ std::vector<const Prim*> v; };
template<class F> static inline F smin_(F a,F b,float k){ F h=vmax(k-vabs(a-b),0.f)*(1/k); return vmin(a,b)-h*h*(k*.25f); }
template<class F> static inline F map_(const Act&A,F x,F y,F z){
  F d=x*0.f+1e9f, dg=d; float g=-1;
  for(const Prim*P:A.v){
    if(P->grp!=g){ d=vmin(d,dg); dg=x*0.f+1e9f; g=P->grp; }
    F di=prim_d<F>(*P,x,y,z);
    if(P->op==0){ dg = P->k>0? smin_(dg,di,P->k):vmin(dg,di); }
    else { float k=P->k>0?P->k:1e-4f; dg=-smin_<F>(-dg,di,k); }
  }
  return vmin(d,dg);
}
static inline float hash3(int x,int y,int z){ unsigned h=x*374761393u+y*668265263u+z*2147483647u*3u; h=(h^(h>>13))*1274126177u; h^=h>>16; return (h&0xffffff)/16777215.f; }
static float vnoise(float x,float y,float z){ int ix=floorf(x),iy=floorf(y),iz=floorf(z); x-=ix;y-=iy;z-=iz; x=x*x*(3-2*x);y=y*y*(3-2*y);z=z*z*(3-2*z);
  #define L(a,b,t) ((a)+((b)-(a))*(t))
  return L(L(L(hash3(ix,iy,iz),hash3(ix+1,iy,iz),x),L(hash3(ix,iy+1,iz),hash3(ix+1,iy+1,iz),x),y),L(L(hash3(ix,iy,iz+1),hash3(ix+1,iy,iz+1),x),L(hash3(ix,iy+1,iz+1),hash3(ix+1,iy+1,iz+1),x),y),z); }
static float fbm(float x,float y,float z,int o){ float s=0,a=.5f; for(int i=0;i<o;i++){ s+=a*vnoise(x,y,z); x=x*2.03f+7.1f;y=y*2.01f+3.7f;z=z*2.02f+1.3f;a*=.5f;} return s; }
static inline float sm(float a,float b,float x){ x=(x-a)/(b-a); x=x<0?0:x>1?1:x; return x*x*(3-2*x); }

struct Surf{ float col[3],rough,spec,emi,sheen,sss; const Prim*P; };
static bool mapmat(const Act&A,float x,float y,float z,Surf&S){
  float best=1e9; bool ok=false; Surf cur; float dg=1e9,dom=1e9,g=-1; bool have=false;
  auto flush=[&](){ if(have&&dg<best){best=dg;S=cur;ok=true;} };
  for(const Prim*P:A.v){
    if(P->grp!=g){ flush(); have=false; dg=1e9;dom=1e9; g=P->grp; }
    float di=prim_d<float>(*P,x,y,z);
    if(P->op==0){ float w;
      if(!have) w=1; else if(P->k>0){ float h=.5f+.5f*(dg-di)/P->k; w=h<0?0:h>1?1:h; } else w=di<dg?1:0;
      if(w>0){ for(int i=0;i<3;i++) cur.col[i]=have?cur.col[i]+(P->col[i]-cur.col[i])*w:P->col[i];
        #define M(f) cur.f=have?cur.f+(P->f-cur.f)*w:P->f
        M(rough);M(spec);M(emi);M(sheen);M(sss);
        if(!have||di<dom){cur.P=P;dom=di;} have=true; }
      dg= P->k>0? smin_(dg,di,P->k):vmin(dg,di);
    } else if(have){ float k=P->k>0?P->k:1e-4f; dg=-smin_<float>(-dg,di,k); if(P->a>0){ float w=sm(k*1.2f,0,di); for(int i=0;i<3;i++) cur.col[i]+=(P->col[i]-cur.col[i])*w; } }
  }
  flush(); return ok;
}
static inline void local(const Prim&P,const float*p,float*l){ for(int i=0;i<3;i++) l[i]=P.R[i*3]*p[0]+P.R[i*3+1]*p[1]+P.R[i*3+2]*p[2]+P.T[i]; }
static void texuv(const Prim&P,const float*l,float&u,float&v){
  switch((int)P.tm){ case 1:u=l[0];v=l[1];break; case 2:u=atan2f(l[0],l[2]);v=l[1];break; case 3:u=l[0];v=l[2];break; case 4:u=l[2];v=l[1];break;
   case 5:{ float ax=fabsf(l[0]),az=fabsf(l[2]); if(az>ax){u=l[0]*(l[2]>0?1:-1);}else{u=l[2]*(l[0]>0?-1:1);} v=l[1];}break; default:u=l[0];v=l[1]; }
  u=u*P.su+P.ou; v=v*P.sv+P.ov; }
static void texs(const Tex&T,float u,float v,bool wrap,float*o){
  if(wrap){u-=floorf(u);v-=floorf(v);} else if(u<0||u>1||v<0||v>1){o[0]=o[1]=o[2]=o[3]=0;return;}
  float x=u*T.w-.5f,y=(1-v)*T.h-.5f; int x0=floorf(x),y0=floorf(y); float fx=x-x0,fy=y-y0; int x1=x0+1,y1=y0+1;
  if(wrap){x0=(x0+T.w)%T.w;x1%=T.w;y0=(y0+T.h)%T.h;y1%=T.h;} else {x0=std::max(0,x0);y0=std::max(0,y0);x1=std::min(T.w-1,x1);y1=std::min(T.h-1,y1);}
  const float*a=T.d+4*(y0*T.w+x0),*b=T.d+4*(y0*T.w+x1),*c=T.d+4*(y1*T.w+x0),*d=T.d+4*(y1*T.w+x1);
  for(int i=0;i<4;i++) o[i]=(a[i]*(1-fx)+b[i]*fx)*(1-fy)+(c[i]*(1-fx)+d[i]*fx)*fy; }
// bump height in world units
static float height(const Prim&P,const float*p){
  float l[3]; local(P,p,l);
  switch((int)P.mat){
   case 1: return .006f*P.b*fbm(l[0]*9,l[1]*9,l[2]*9,2);
   case 2:{ float u=atan2f(l[0],l[2])*P.a; float w=fbm(l[0]*2,l[1]*1.7f,l[2]*2+P.c,2)*2.5f; return P.b*(.6f*vnoise(u+w,l[1]*1.3f,P.c)+.4f*vnoise(u*2.7f+w*2,l[1]*2.f,P.c+5)); }
   case 3:{ // quilted: puffy channels; c selects axis (0: angle, 1: along y)
      float u=P.c>0.5f? l[1]*P.a : atan2f(l[0],l[2])*P.a; float f=u-floorf(u)-.5f; float puff=sqrtf(fmaxf(0,1-4*f*f)); return P.b*puff+.012f*fbm(l[0]*3.2f,l[1]*2.2f,l[2]*3.2f,3); }
   case 7: return P.b*(.7f*fbm(l[0]*2.1f*P.a,l[1]*1.6f*P.a,l[2]*2.1f*P.a,3)+.012f*vnoise(l[0]*60,l[1]*60,l[2]*60));
   case 8:{ float r=P.c>.5f? l[1]*P.a: atan2f(l[0],l[2])*P.a; return P.b*sinf(r*6.2831853f); } // ribbing / folds
  }
  return 0;
}
static inline float dot(const float*a,const float*b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2];}
static inline void norm(float*a){float l=1/sqrtf(dot(a,a)+1e-12f);a[0]*=l;a[1]*=l;a[2]*=l;}
struct Ctx{ const Light*L;int nl;const Tex*T;const float*amb; };
static void shade(const Ctx&C,const Act&A,const float*p,const float*n0,const float*rd,const float*sh,float ao,float*out,float*idout){
  Surf S; if(!mapmat(A,p[0],p[1],p[2],S)){out[0]=out[1]=out[2]=0;return;}
  const Prim&P=*S.P; int m=(int)P.mat; float n[3]={n0[0],n0[1],n0[2]};
  float cav=1;
  if(m==1||m==2||m==3||m==7||m==8){ float e=(m==2||m==7)?.012f:.02f; float h0=height(P,p); float g[3]; for(int i=0;i<3;i++){float q[3]={p[0],p[1],p[2]};q[i]+=e; g[i]=(height(P,q)-h0)/e;}
    float gn=dot(g,n); for(int i=0;i<3;i++) n[i]-=(g[i]-gn*n[i]); norm(n);
    if(m==2) cav=.62f+.55f*h0/(P.b+1e-6f); if(m==3) cav=.45f+.6f*sm(0,.8f,h0/(P.b+1e-6f)); }
  float l[3]; local(P,p,l);
  float col[3]={S.col[0],S.col[1],S.col[2]}; float rough=S.rough,spec=S.spec,emi=S.emi,sheen=S.sheen;
  if(P.tex>=0){ float u,v,t[4]; texuv(P,l,u,v); texs(C.T[(int)P.tex],u,v,P.pad[0]>0,t); float a=t[3]*(P.pad[1]>0?P.pad[1]:1); for(int i=0;i<3;i++) col[i]+=(t[i]-col[i])*a; if(m==6) for(int i=0;i<3;i++) col[i]=t[i]*S.col[i]; }
  float cat=0;
  if(m==4){ // eye: +z is gaze
    float r=len3(l[0],l[1],l[2]); float a=acosf(fminf(1,fmaxf(-1,l[2]/r))); float ir=P.a,pu=P.b; float an=atan2f(l[1],l[0]);
    float fib=.75f+.5f*vnoise(an*9+20,a*14,3); float iris[3]={P.pad[2],P.pad[3],P.pad[4]}; float shade_=sm(ir,.0f,a);
    float wi=1-sm(ir-.035f,ir+.025f,a); float limb=1-.75f*sm(ir*.72f,ir,a); for(int i=0;i<3;i++){ float c=iris[i]*fib*limb*(1.f+.9f*sm(.2f,-1.f,l[1]/(r*sinf(ir)))); col[i]=col[i]*(1-wi)+c*wi; }
    (void)shade_; float wp=1-sm(pu-.03f,pu+.03f,a); for(int i=0;i<3;i++) col[i]*=1-.97f*wp;
    float cx=l[0]/r-P.c, cy=l[1]/r-.17f; cat=(1-sm(.075f,.115f,sqrtf(cx*cx+cy*cy)))*(l[2]>0); cx=l[0]/r+P.c*.8f; cy=l[1]/r+.16f; cat+=.25f*(1-sm(.03f,.09f,sqrtf(cx*cx+cy*cy)))*(l[2]>0); }
  if(m==6){ for(int i=0;i<3;i++) out[i]=col[i]*emi; return; }
  if(m==1){ float f=fbm(p[0]*2.3f,p[1]*2.3f,p[2]*2.3f,3); col[0]*=.97f+.06f*f; col[1]*=.94f+.12f*f; col[2]*=.92f+.14f*f; }
  if(m==9){ float f=fbm((p[0]-P.a)*2.4f+3.f,(p[1]-P.b)*2.4f+9.f,(p[2]-P.c)*2.4f+5.f,4); float w=.74f*sm(.37f,.55f,f); col[0]*=1-w; col[1]*=1-w*.96f; col[2]*=1-w*.90f; }  // skin smudged with soot; a,b,c = origin of the pattern
  if(m==10){ float q[3]={(p[0]-P.a),(p[1]-P.b),(p[2]-P.c)}; float f=fbm(q[0]*3.3f+3.f,q[1]*3.3f+9.f,q[2]*3.3f+5.f,4),g=fbm(q[0]*13.f,q[1]*13.f,q[2]*13.f+2.f,3); float w=(.955f+.035f*sm(.30f,.52f,f+.25f*(g-.5f)))*sm(.10f,.36f,len3(q[0],q[1],q[2])+.25f*(f-.45f)); float c=.014f+.022f*g; for(int i=0;i<3;i++) col[i]=col[i]*(1-w)+c*w; S.sss*=1-w; rough=rough*(1-w)+.80f*w; }  // hands covered with soot: matt charcoal, skin shows through in places
  if(m==2) for(int i=0;i<3;i++) col[i]*=cav; if(m==3) for(int i=0;i<3;i++) col[i]*=cav;
  float v[3]={-rd[0],-rd[1],-rd[2]}; float nv=fmaxf(0,dot(n,v)); float fr=powf(1-nv,4);
  float D[3]={0,0,0},Sp[3]={0,0,0};
  for(int i=0;i<C.nl;i++){ const Light&Li=C.L[i]; float ld[3],att=1; if(Li.type==1){ld[0]=Li.pos[0];ld[1]=Li.pos[1];ld[2]=Li.pos[2];norm(ld);} else { for(int j=0;j<3;j++)ld[j]=Li.pos[j]-p[j]; float d2=dot(ld,ld); att=Li.ref*Li.ref/(d2+.15f*Li.ref*Li.ref); norm(ld);} 
    float nl=dot(n,ld), s=sh[i]; float wr[3];
    for(int j=0;j<3;j++){ float w=S.sss*(j==0?.55f:j==1?.26f:.18f); float d=(nl+w)/(1+w); d=d<0?0:d; float ss=s; if(S.sss>0){ ss=powf(s,j==0?.6f:1.f);} wr[j]=d*ss; }
    float h[3]={ld[0]+v[0],ld[1]+v[1],ld[2]+v[2]}; norm(h); float nh=fmaxf(0,dot(n,h)); float a=rough*rough; float a2=a*a; float dd=nh*nh*(a2-1)+1; float ggx=a2/(3.14159f*dd*dd); float vh=fmaxf(0,dot(v,h)); float F=spec*(1+ (1-vh)*(1-vh)*(1-vh)*3);
    float sp=fminf(ggx*F*.25f*fmaxf(nl,0)*s*Li.spec,6.f);
    if(m==2) sp+=spec*.25f*powf(fmaxf(0,1-fabsf(nl-nv*.4f-.25f)),8)*s;
    float she=sheen*powf(1-nv,3)*fmaxf(0,nl*.6f+.4f)*s;
    for(int j=0;j<3;j++){ D[j]+=Li.col[j]*att*wr[j]; Sp[j]+=Li.col[j]*att*(sp+she*(.35f+col[j])); } }
  float up=n[1]*.5f+.5f; float r[3]; float dn=dot(rd,n); for(int j=0;j<3;j++) r[j]=rd[j]-2*dn*n[j]; float ru=r[1]*.5f+.5f;
  for(int j=0;j<3;j++){ float am=(C.amb[3+j]*(1-up)+C.amb[j]*up); float env=C.amb[3+j]*(1-ru)+C.amb[j]*ru; float aoc=powf(ao,1.f-.35f*(j==0)*(S.sss>0));
    out[j]=col[j]*(D[j]+am*aoc)+Sp[j]+env*ao*(spec*(1-rough)*(.35f+5*fr)+sheen*.8f*fr)+col[j]*emi+cat*1.1f*fminf(1.f,(D[1]+.25f)); }
}
struct Cam{ float o[3],r[3],u[3],f[3],F,cx,cy; };
static void cullCone(const std::vector<const Prim*>&src,Act&A,const Cam&c,float x0,float y0,float x1,float y1,float&tn,float&tf){
  A.v.clear(); tn=1e9;tf=0; float mx=.5f*(x0+x1),my=.5f*(y0+y1); float d[3],e[3]; 
  for(int i=0;i<3;i++){ d[i]=c.f[i]+c.r[i]*(mx-c.cx)/c.F-c.u[i]*(my-c.cy)/c.F; e[i]=c.f[i]+c.r[i]*(x0-c.cx)/c.F-c.u[i]*(y0-c.cy)/c.F; } norm(d);norm(e);
  float ca=fminf(1,dot(d,e)); float sa=sqrtf(1-ca*ca);
  for(auto*P:src){ float q[3]={P->bc[0]-c.o[0],P->bc[1]-c.o[1],P->bc[2]-c.o[2]}; float t=dot(q,d); float perp=sqrtf(fmaxf(0,dot(q,q)-t*t)); float R=P->br+P->k; if(t<-R)continue; if(perp*ca-fmaxf(t,0)*sa>R) continue; A.v.push_back(P); if(P->op==0){tn=fminf(tn,t-R);tf=fmaxf(tf,t+R);} }
  tn=fmaxf(tn,.05f);
}
static void cullSphere(const std::vector<const Prim*>&src,Act&A,const float*c,float r){ A.v.clear(); for(auto*P:src){ float q[3]={P->bc[0]-c[0],P->bc[1]-c[1],P->bc[2]-c[2]}; float R=P->br+P->k+r; if(dot(q,q)<R*R) A.v.push_back(P);} }
static void cullSeg(const std::vector<const Prim*>&src,Act&A,const float*c,float r,const float*dir,float len,float ks){ A.v.clear(); for(auto*P:src){ if(P->noshadow>0)continue; float q[3]={P->bc[0]-c[0],P->bc[1]-c[1],P->bc[2]-c[2]}; float t=dot(q,dir); t=t<0?0:t>len?len:t; float s[3]={q[0]-dir[0]*t,q[1]-dir[1]*t,q[2]-dir[2]*t}; float R=P->br+P->k+r+t/ks; if(dot(s,s)<R*R)A.v.push_back(P);} }

struct Pk{ float x[W],y[W]; int n; };
// trace n<=16 samples; outputs rgba + depth + gid
static void traceN(const Ctx&C,const Cam&c,const std::vector<const Prim*>&vis,const std::vector<const Prim*>&all,const Act&A,float tn,float tf,Pk*pk,int npk,float(*rgb)[W][4],float(*dep)[W],float(*gid)[W]){
  std::vector<vf> T(npk),DX(npk),DY(npk),DZ(npk); std::vector<vi> H(npk);
  float bmin[3]={1e9,1e9,1e9},bmax[3]={-1e9,-1e9,-1e9}; bool hitany=false; float eps=.45f/c.F;
  for(int k=0;k<npk;k++){ vf X,Y; memcpy(&X,pk[k].x,64);memcpy(&Y,pk[k].y,64); X=(X-c.cx)/c.F; Y=(Y-c.cy)/c.F; vf dx=c.f[0]+c.r[0]*X-c.u[0]*Y,dy=c.f[1]+c.r[1]*X-c.u[1]*Y,dz=c.f[2]+c.r[2]*X-c.u[2]*Y; vf il=1.f/len3(dx,dy,dz); dx*=il;dy*=il;dz*=il;
    vf t=tn-(vf){}; vi act=(vi){}==0, hit=(vi){}; for(int i=pk[k].n;i<W;i++)act[i]=0;
    if(!A.v.empty()) for(int s=0;s<200;s++){ vf d=map_<vf>(A,c.o[0]+dx*t,c.o[1]+dy*t,c.o[2]+dz*t); vi h=(d<eps*t)&act; hit|=h; act&=~h; t=act? t+vmax(d*.93f,eps*t*.6f):t; act&=(t<tf); if(!anyv(act))break; }
    T[k]=t;DX[k]=dx;DY[k]=dy;DZ[k]=dz;H[k]=hit; 
    for(int i=0;i<pk[k].n;i++) if(hit[i]){hitany=true; float p[3]={c.o[0]+dx[i]*t[i],c.o[1]+dy[i]*t[i],c.o[2]+dz[i]*t[i]}; for(int j=0;j<3;j++){bmin[j]=fminf(bmin[j],p[j]);bmax[j]=fmaxf(bmax[j],p[j]);} } }
  if(!hitany){ for(int k=0;k<npk;k++)for(int i=0;i<W;i++){rgb[k][i][0]=rgb[k][i][1]=rgb[k][i][2]=rgb[k][i][3]=0;dep[k][i]=1e6;gid[k][i]=-1;} return; }
  float bc[3],br=0; for(int j=0;j<3;j++){bc[j]=.5f*(bmin[j]+bmax[j]); br+=(bmax[j]-bmin[j])*(bmax[j]-bmin[j])*.25f;} br=sqrtf(br);
  static thread_local Act N,O; static thread_local std::vector<Act> SA; SA.resize(C.nl);
  cullSphere(vis,N,bc,br+.12f); cullSphere(all,O,bc,br+.52f);
  { Act tmp; tmp.v.clear(); for(auto*P:O.v) if(P->noshadow<2) tmp.v.push_back(P); O.v.swap(tmp.v);} 
  for(int i=0;i<C.nl;i++) if(C.L[i].shadow>0){ const Light&L=C.L[i]; float d[3],len=14; if(L.type==1){memcpy(d,L.pos,12);} else {for(int j=0;j<3;j++)d[j]=L.pos[j]-bc[j]; len=sqrtf(dot(d,d));} norm(d); cullSeg(all,SA[i],bc,br*1.3f,d,len,L.ks); }
  for(int k=0;k<npk;k++){ vi hit=H[k]; if(!anyv(hit)){for(int i=0;i<W;i++){rgb[k][i][0]=rgb[k][i][1]=rgb[k][i][2]=rgb[k][i][3]=0;dep[k][i]=1e6;gid[k][i]=-1;}continue;}
    vf px=c.o[0]+DX[k]*T[k],py=c.o[1]+DY[k]*T[k],pz=c.o[2]+DZ[k]*T[k]; const float e=.004f;
    vf a=map_<vf>(N,px+e,py-e,pz-e),b=map_<vf>(N,px-e,py-e,pz+e),cc=map_<vf>(N,px-e,py+e,pz-e),d=map_<vf>(N,px+e,py+e,pz+e);
    vf nx=a-b-cc+d,ny=-a-b+cc+d,nz=-a+b-cc+d; vf il=1.f/(len3(nx,ny,nz)+1e-9f); nx*=il;ny*=il;nz*=il;
    vf ao=(vf){}; const float hs[4]={.05f,.14f,.29f,.5f},ws[4]={2.2f,1.3f,.85f,.55f}; for(int s=0;s<4;s++){ vf q=map_<vf>(O,px+nx*hs[s],py+ny*hs[s],pz+nz*hs[s]); ao+=vmax(hs[s]-q,0.f)*ws[s]; } ao=vmax(1.f-ao*.85f,.06f);
    vf shd[16];
    for(int li=0;li<C.nl;li++){ const Light&L=C.L[li]; vf res=1.f-(vf){}; if(L.shadow>0&&!SA[li].v.empty()){ vf lx,ly,lz,mt; if(L.type==1){ float q[3]={L.pos[0],L.pos[1],L.pos[2]}; norm(q); lx=q[0]-(vf){};ly=q[1]-(vf){};lz=q[2]-(vf){}; mt=14.f-(vf){}; } else { lx=L.pos[0]-px;ly=L.pos[1]-py;lz=L.pos[2]-pz; mt=len3(lx,ly,lz); vf q=1.f/mt; lx*=q;ly*=q;lz*=q; mt=mt*.93f; }
        vf nl=nx*lx+ny*ly+nz*lz; vi act=hit&(nl>-.08f); vf t=.02f-(vf){}; vf ox=px+nx*.03f,oy=py+ny*.03f,oz=pz+nz*.03f;
        for(int s=0;s<48&&anyv(act);s++){ vf q=map_<vf>(SA[li],ox+lx*t,oy+ly*t,oz+lz*t); vf rr=vmin(res,.5f+.5f*q*L.ks/t); res=act?rr:res; t+=vmin(vmax(q*.8f,.012f+t*.02f),.9f); act&=(t<mt)&(res>.01f); }
        res=vmax(res,0.f); res=res*res*(3.f-2.f*res); }
      shd[li]=res; }
    for(int i=0;i<W;i++){ if(!hit[i]){rgb[k][i][0]=rgb[k][i][1]=rgb[k][i][2]=rgb[k][i][3]=0;dep[k][i]=1e6;gid[k][i]=-1;continue;} float p[3]={px[i],py[i],pz[i]},n[3]={nx[i],ny[i],nz[i]},rd[3]={DX[k][i],DY[k][i],DZ[k][i]},sh[16]; for(int l=0;l<C.nl;l++)sh[l]=shd[l][i];
      shade(C,N,p,n,rd,sh,ao[i],rgb[k][i],0); rgb[k][i][3]=1; dep[k][i]=T[k][i]*(rd[0]*c.f[0]+rd[1]*c.f[1]+rd[2]*c.f[2]); gid[k][i]=0; } }
}
extern "C" void render(const float*prims,int np,const float*lights,int nl,const float*amb,const float**tex,const int*tw,const int*th,int nt,const float*cam,int w,int h,int aa,float*out,float*depth){
  std::vector<const Prim*> vis,all; const Prim*P=(const Prim*)prims; for(int i=0;i<np;i++){ all.push_back(P+i); if(P[i].noshadow>-0.5f) vis.push_back(P+i); }
  std::vector<Tex> T; for(int i=0;i<nt;i++)T.push_back({tex[i],tw[i],th[i]});
  Ctx C{(const Light*)lights,nl,T.data(),amb}; Cam c; memcpy(&c,cam,sizeof(Cam));
  const int TS=16; Act A; static thread_local Pk pk[64]; static thread_local float rgb[64][W][4],dep[64][W],gid[64][W];
  memset(out,0,(size_t)w*h*16); for(size_t i=0;i<(size_t)w*h;i++)depth[i]=1e6;
  for(int ty=0;ty<h;ty+=TS)for(int tx=0;tx<w;tx+=TS){ float tn,tf; cullCone(vis,A,c,tx-1,ty-1,tx+TS+1,ty+TS+1,tn,tf); if(tf<=0)continue; int n=0;
    for(int y=0;y<TS;y+=4)for(int x=0;x<TS;x+=4){ Pk&q=pk[n++]; q.n=W; for(int i=0;i<W;i++){q.x[i]=tx+x+(i&3)+.5f;q.y[i]=ty+y+(i>>2)+.5f;} }
    traceN(C,c,vis,all,A,tn,tf,pk,n,rgb,dep,gid);
    for(int k=0;k<n;k++)for(int i=0;i<W;i++){ int x=(int)pk[k].x[i],y=(int)pk[k].y[i]; if(x>=w||y>=h)continue; memcpy(out+4*((size_t)y*w+x),rgb[k][i],16); depth[(size_t)y*w+x]=dep[k][i]; } }
  if(!aa)return;
  std::vector<unsigned char> fl((size_t)w*h,0);
  auto lum=[&](const float*p){ float l=.3f*p[0]+.6f*p[1]+.1f*p[2]; return l/(l+.35f); };
  for(int y=0;y<h-1;y++)for(int x=0;x<w-1;x++){ size_t i=(size_t)y*w+x; for(int q=0;q<2;q++){ size_t j=q?i+w:i+1; bool e=false; if(out[4*i+3]!=out[4*j+3])e=true; else if(out[4*i+3]>0){ float a=depth[i],b=depth[j]; if(fabsf(a-b)>.02f*fminf(a,b))e=true; else if(fabsf(lum(out+4*i)-lum(out+4*j))>.08f)e=true; } if(e){fl[i]=1;fl[j]=1;} } }
  static const float ox[4]={-.125f,.375f,-.375f,.125f},oy[4]={-.375f,-.125f,.125f,.375f}; std::vector<int> idx;
  for(int ty=0;ty<h;ty+=TS)for(int tx=0;tx<w;tx+=TS){ idx.clear(); for(int y=ty;y<std::min(h,ty+TS);y++)for(int x=tx;x<std::min(w,tx+TS);x++) if(fl[(size_t)y*w+x]) idx.push_back(y*w+x); if(idx.empty())continue;
    float tn,tf; cullCone(vis,A,c,tx-1,ty-1,tx+TS+1,ty+TS+1,tn,tf); if(tf<=0)continue;
    for(size_t s=0;s<idx.size();s+=256){ int m=std::min<size_t>(256,idx.size()-s); int n=(m+3)/4; for(int k=0;k<n;k++){pk[k].n=0; for(int i=0;i<W;i++){ int q=k*4+i/4; if(q<m){ int id=idx[s+q]; pk[k].x[i]=id%w+.5f+ox[i&3]; pk[k].y[i]=id/w+.5f+oy[i&3]; pk[k].n=i+1;} else {pk[k].x[i]=pk[k].x[0];pk[k].y[i]=pk[k].y[0];} } }
      traceN(C,c,vis,all,A,tn,tf,pk,n,rgb,dep,gid);
      for(int q=0;q<m;q++){ int id=idx[s+q]; float a[4]={0,0,0,0}; float z=1e6; for(int i=0;i<4;i++){ float*r=rgb[q/4][(q%4)*4+i]; float lw=1; for(int j=0;j<4;j++)a[j]+=fminf(r[j],j<3?4.f:1.f)*lw; z=fminf(z,dep[q/4][(q%4)*4+i]);} for(int j=0;j<4;j++)out[4*(size_t)id+j]=a[j]*.25f; depth[id]=z; } } }
}
// curling wisps of steam / vapour. out: w*h density. x in [-1,1], y 0(bottom)..1(top)
extern "C" void steam(float*out,int w,int h,float t,float seed,float curl,float width,float rise){
  for(int j=0;j<h;j++){ float y=1-(j+.5f)/h; for(int i=0;i<w;i++){ float x=((i+.5f)/w*2-1); float s=0;
      for(int k=0;k<3;k++){ float sd=seed+k*13.7f; float ph=y*3.f*curl-t*rise; float cx=(fbm(sd,ph*.8f,t*.13f+sd,2)-.38f)*1.9f*(.12f+y*1.1f)+(k-1)*.10f*(1+y*1.5f);
        float wx=x-cx; wx+= .35f*y*(fbm(x*2.2f+sd,y*4.2f-t*rise*1.2f,t*.25f+k,3)-.44f); float wd=width*(.35f+y*1.15f); float q=wx/wd; float env=expf(-q*q);
        float n=fbm(x*3.2f+sd*2,y*5.f-t*rise*1.7f,t*.3f+k*4,4); float ridge=1-fabsf(2*n-.95f)*2.4f; ridge=ridge<0?0:ridge; float edge=expf(-(fabsf(q)-.75f)*(fabsf(q)-.75f)*9)*.55f; s+=env*(ridge*ridge*1.1f+.18f)+edge*env*ridge; }
      float f=sm(0,.07f,y)*(1-sm(.35f,1.f,y))*(1-sm(.75f,1.f,fabsf(x))); out[j*w+i]=s*f*.55f; } } }
extern "C" void fbm2(float*out,int w,int h,float sx,float sy,float ox,float oy,float z,int oct){ for(int j=0;j<h;j++)for(int i=0;i<w;i++) out[j*w+i]=fbm(i*sx+ox,j*sy+oy,z,oct); }
