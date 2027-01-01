// Planner extensions for slow changes of drive strength, a displaced load
// and unilateral resistance. Reuse the pinned servo's spring geometry.
#include "joint.cpp"

namespace {
constexpr double PI = 3.141592653589793;
constexpr int MODEL = 20;

// A one-tick causal integral trim. The interpolant on [i,i+1] depends only
// on measurements through i. Keep anti-windup and slew in the executed loop.
inline double trim(double state, double rate, double error, double prev, double next,
                   const double *rules, double dt) {
    constexpr double limit = PI / 12.; // 15 degrees on the output side
    const double proposed = clamp((1.-dt*.32)*state + dt*rate*error, -limit, limit);
    const double lo = max(rules[0],prev-rules[2]*dt);
    const double hi = min(rules[1],prev+rules[2]*dt);
    return clamp(next+proposed,lo,hi);
}

void motion(int m,double dt,const double* p,const double* a,const double* seq,
            const double* s,double* out,double* extra,const double* goal,
            const double* bounds,double gain,int refinement) {
    // p[13..] are effective disturbances. They are never supplied by a judge.
    const double I = p[0]+a[0]*(1.+p[19]);
    const double weight = a[1]*(1.+p[19]),kp=p[1]*a[2],kd=p[2]*a[3];
    const double motor=p[3],lag=p[6]/dt;
    const double spring=std::abs(s[3])*std::hypot(s[0],s[1])*s[4]
                       +std::abs(s[9])*std::hypot(s[6],s[7])*s[10];
    const double freq=std::sqrt((kp+weight+std::abs(p[13])+p[15]+spring)/I);
    const int count=refinement*int(clamp(std::ceil(dt*max({500.,freq*3.,(kd+p[16])/I*1.3})),1.,96.));
    const double h=dt/count,inv=h/(I+p[4]*h),filter=h/(h+p[7]),rise=h/(h+p[18]);
    const double side=p[14]>=0?1.:-1.;
    std::vector<double> u(seq,seq+m);
    double q=a[4],v=a[5],vf=v,drive=0.,duty=0.;
    for(int j=0;j<m;++j){
        out[j]=q;
        if(gain>0 && j+1<m)
            u[j+1]=trim(u[j]-seq[j],gain,goal[j]-q,u[j],seq[j+1],bounds,dt);
        for(int sub=0;sub<count;++sub) {
            const double at=max(0.,j-lag+double(sub)/count);
            const int i=min(int(at),m-2);
            const double ref=u[i]+(min(at,double(m-1))-i)*(u[i+1]-u[i]);
            const double e=ref-q-p[11];
            const double request=kp*(e-clamp(e,-p[8],p[8]))-kd*vf;
            const double cap=motor*(1.-p[17]*duty);
            const double target=clamp(request,-cap,cap);
            drive+=rise*(target-drive);
            duty+=(h/(.26+h))*(std::pow(drive/motor,2.)-duty);
            const double sn=std::sin(q),cs=std::cos(q);
            const double assist=pull(s,sn,cs)+pull(s+6,sn,cs);
            const double pen=side*(q-p[14]);
            // One-sided spring and dashpot. No contact body, impacts or true contact times.
            const double other=p[13]*cs+(pen>0?side*max(0.,p[15]*pen+p[16]*side*v):0.);
            const double net=drive-p[12]*v+assist-weight*sn+p[10]-other;
            const double drag=p[5]+p[9]*std::abs(drive);
            if(!sub&&extra) {
                extra[6*j]=v;
                extra[6*j+1]=drive;
                extra[6*j+2]=assist;
                extra[6*j+3]=request;
                extra[6*j+4]=u[j];
                extra[6*j+5]=other;
            }
            if(j+1==m)break;
            const double free=(I*v/h+net)*inv;
            v=free-clamp(free,-drag*inv,drag*inv);
            q+=h*v;
            vf+=filter*(v-vf);
            if(!std::isfinite(q)||std::abs(q)>100.||std::abs(v)>5000.) {
                std::fill(out+j+1,out+m,NAN);
                if(extra)std::fill(extra+6*(j+1),extra+6*m,NAN);
                return;
            }
        }
    }
}
}

extern "C" int rb_response(int n,int m,double dt,const double* p,const double* a,
                          const double* u,const double* s,double* out,double* extra,
                          const double* goal,const double* limits,const double* rates,
                          int workers,int refinement) {
    if(n<1 || m<2 || workers<1 || workers>16 || refinement<1 || refinement>8)return 1;
    auto batch=[&](int l,int h) {
        for(int i=l;i<h;++i) {
            size_t o=size_t(i)*m;
            motion(m,dt,p+MODEL*i,a+6*i,u+o,s+12*i,out+o,extra?extra+6*o:nullptr,
                   goal,limits,rates[i],refinement);
        }
    };
    if(workers==1||n<8){batch(0,n);return 0;}
    std::vector<std::thread> threads;
    try {
        threads.reserve(workers-1);
        for(int k=1;k<workers;++k)
            threads.emplace_back(batch,n*k/workers,n*(k+1)/workers);
        batch(0,n/workers);
    } catch(...) {
        for(auto &t:threads)t.join();
        return 2;
    }
    for(auto &t:threads)t.join();
    return 0;
}
