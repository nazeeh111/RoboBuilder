// A planar, rigid two-axle alternative to the benchmark's compliant 3-D model.
// SI units. Input is a batch of whitespace-separated records (forge/physics.py).
// Each contact solves normal nonpenetration and a bounded tangential impulse;
// wheel and plank angles have their own velocity coordinates.
#include <algorithm>
#include <array>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

using std::abs;
using std::clamp;
using std::max;
using std::min;
using std::sqrt;

struct V {
    double x=0, z=0;
    V operator+(V q) const {return {x+q.x,z+q.z};}
    V operator-(V q) const {return {x-q.x,z-q.z};}
    V operator*(double a) const {return {x*a,z*a};}
    double dot(V q) const {return x*q.x+z*q.z;}
    double cross(V q) const {return x*q.z-z*q.x;}
    V rotate(double a) const {
        const double c=std::cos(a), s=std::sin(a);
        return {x*c-z*s,x*s+z*c};
    }
};

struct Segment { V a,b; double radius,grip; int hinged; };
struct Command {double t, level;};
struct Body {
    double mass,radius,base,front_weight,height,clearance,front,back;
    double motors,driven,ratio,torque,omega,efficiency;
};
struct Course {
    double start,goal,goal_z,floor,deadline,stop_x,hinge_x,hinge_z,tilt,hinge_inertia;
    std::vector<Segment> surfaces;
};
struct Trial {
    double dt,grip,power,drag,delay,grip_body,shift,flex;
    int trace;
};
struct State {
    V pos,vel;
    double pitch=0, spin=0, plank=0, plank_v=0;
    std::array<double,2> wheel{};
};
struct Contact {
    V normal, tangent, offset, plank_arm;
    double penetration, mu, normal_impulse=0, tangent_impulse=0;
    int wheel;
    bool hinged;
};

double number() {
    double q;
    if (!(std::cin>>q) || !std::isfinite(q)) throw std::runtime_error("invalid numeric record");
    return q;
}
int count(int limit) {
    double n=number();
    if (n<0 || n>limit || n!=std::floor(n)) throw std::runtime_error("invalid count");
    return static_cast<int>(n);
}

static void solve(const Body &b,const Course &c,const Trial &p,const std::vector<Command> &actions) {
    const double dt=p.dt, r=b.radius, g=9.80665;
    if (dt<0.00005 || dt>0.003 || b.mass<=0 || r<=0 || b.base<=0 || b.omega<=0 ||
        c.deadline<0 || c.deadline>100 || p.grip<0 || p.power<0 || b.ratio<=0 ||
        c.hinge_inertia<0 || b.height<=0 || b.front_weight<0 || b.front_weight>1)
        throw std::runtime_error("non-physical record");
    const double inv_m=1/b.mass;
    const double inv_I=12/(b.mass*(std::pow(b.front+b.back,2)+std::pow(1.7*b.height,2)));
    const double inv_plank=c.hinge_inertia>0 ? 1/c.hinge_inertia : 0;
    const V pivot{c.hinge_x,c.hinge_z};
    const double motor_fraction=b.motors/b.driven;
    const V mounts[2]={{-b.front_weight*b.base,r-b.height},{(1-b.front_weight)*b.base,r-b.height}};
    State s;
    s.pos={-c.start-b.front-p.shift,b.height+0.00002};
    s.plank=-c.tilt;
    const double x0=s.pos.x;
    double inv_wheel[2], transmissions[2];
    for(int i=0;i<2;++i) {
        transmissions[i]=(i==0 || b.driven==2)?motor_fraction:0;
        // Combined inertia of a pair of tyres plus reflected rotor and gearing.
        inv_wheel[i]=1/(0.065*b.mass*r*r+transmissions[i]*b.ratio*b.ratio*0.000086);
    }
    double work=0, slip=0, peak_pitch=0, deepest=0, progress=0, reach=-1, peak_load=0;
    double level=0, target_x=s.pos.x, last_progress=0;
    std::string state="timeout";
    std::size_t next=0;
    std::vector<Contact> hits;
    hits.reserve(16);
    int step=0;
    for (;step*dt<c.deadline+5.01; ++step) {
        const double t=step*dt;
        while(next<actions.size() && t+1e-10>=actions[next].t+(next?p.delay:0)) {
            level=actions[next].level;
            ++next;
        }
        if (p.trace && step%max(1,int(0.020/dt+0.5))==0)
            std::cout<<"T "<<t<<" "<<s.pos.x<<" "<<s.pos.z<<" "<<s.pitch<<" "<<s.vel.x
                     <<" "<<s.wheel[0]<<" "<<s.wheel[1]<<" "<<s.plank<<" "<<level<<"\n";
        s.vel.z-=g*dt;
        for(int i=0;i<2;++i) {
            const double speed=s.wheel[i]+s.spin;
            // Positive wheel velocity drives to +x. -8 is a shorted brake, 0 floats.
            const double command=level==-8 ? 0 : std::pow(level/7,0.88);
            const double scale=transmissions[i]*b.torque*b.ratio*b.efficiency;
            const double torque=level==0 ? 0 : scale*clamp(command*p.power-speed*b.ratio/b.omega,-1.,1.);
            const double rolling=b.mass*g*0.5*r*p.drag*std::tanh(speed*0.7);
            s.wheel[i]+=(torque-rolling)*dt*inv_wheel[i];
            s.spin+=(torque-rolling)*dt*inv_I;
            work+=max(0.,torque*speed)*dt;
        }
        if (inv_plank) s.plank_v*=std::exp(-dt*0.65);
        hits.clear();
        const V mounts_now[2]={mounts[0].rotate(s.pitch),mounts[1].rotate(s.pitch)};
        for(const auto &seg:c.surfaces) {
            const V a=seg.hinged ? pivot+seg.a.rotate(s.plank):seg.a;
            const V z=seg.hinged ? pivot+seg.b.rotate(s.plank):seg.b;
            const V ab=z-a;
            const double len=ab.dot(ab);
            for(int i=0;i<7;++i) {
                const bool tyre=i<2;
                const double rad=tyre?r:0.003;
                const V arm=tyre?mounts_now[i]:V{mounts[0].x+b.base*(i-2)/4.,
                    b.clearance-b.height+rad}.rotate(s.pitch);
                const V center=s.pos+arm;
                if(center.x<min(a.x,z.x)-rad-seg.radius || center.x>max(a.x,z.x)+rad+seg.radius) continue;
                const V line=a+ab*(len>0?clamp((center-a).dot(ab)/len,0.,1.):0.);
                const V dp=center-line;
                const double h2=dp.dot(dp), rr=rad+seg.radius;
                if(h2>=rr*rr) continue;
                const double d=sqrt(max(h2,1.e-18));
                const V n=dp*(1/d);
                const V contact=center-n*rad;
                const double mu=tyre?seg.grip*p.grip:p.grip_body;
                hits.push_back({n,{n.z,-n.x},tyre?arm:contact-s.pos,contact-pivot,
                                rr-d,mu,0,0,tyre?i:-1,seg.hinged!=0});
                deepest=max(deepest,rr-d);
            }
        }
        // Project normal and tangential velocity in alternating contact order.
        for(int it=0;it<10;++it) {
            for(std::size_t ii=0;ii<hits.size();++ii) {
                Contact &h=hits[it%2 ? hits.size()-1-ii : ii];
                for(int k=0;k<2;++k) {
                    const V dir=k?h.tangent:h.normal;
                    const double arm=h.offset.cross(dir);
                    const double lever=h.hinged?h.plank_arm.cross(dir):0;
                    const bool rolling=k && h.wheel>=0;
                    const double dv=s.vel.dot(dir)+s.spin*arm-lever*s.plank_v-
                                    (rolling?r*s.wheel[h.wheel]:0);
                    const double denom=inv_m+arm*arm*inv_I+lever*lever*inv_plank+
                                      (rolling?r*r*inv_wheel[h.wheel]:0);
                    const double bias=k?0:min(0.3,0.18*max(0.,h.penetration-0.00002)/dt);
                    const double old=k?h.tangent_impulse:h.normal_impulse;
                    const double limit=h.mu*h.normal_impulse;
                    const double now=k?clamp(old-dv/denom,-limit,limit):
                        max(0.,old+(bias-dv-p.flex*old)/ (denom+p.flex));
                    const double impulse=now-old;
                    if(k) h.tangent_impulse=now; else h.normal_impulse=now;
                    s.vel=s.vel+dir*(impulse*inv_m);
                    s.spin+=arm*impulse*inv_I;
                    if(rolling) s.wheel[h.wheel]-=r*inv_wheel[h.wheel]*impulse;
                    s.plank_v-=lever*inv_plank*impulse;
                }
            }
        }
        for(const auto &h:hits) {
            peak_load=max(peak_load,h.normal_impulse/dt);
            if(h.wheel>=0 && h.normal_impulse>0)
                slip+=abs(s.vel.dot(h.tangent)+s.spin*h.offset.cross(h.tangent)
                    -r*s.wheel[h.wheel]-(h.hinged?h.plank_arm.cross(h.tangent)*s.plank_v:0))*dt;
        }
        s.pos=s.pos+s.vel*dt;
        s.pitch+=s.spin*dt;
        s.plank+=s.plank_v*dt;
        if(abs(s.plank)>c.tilt) {s.plank=clamp(s.plank,-c.tilt,c.tilt); s.plank_v=0;}
        if(!std::isfinite(s.pos.x+s.pitch+s.vel.z+work+slip)) throw std::runtime_error("diverged");
        peak_pitch=max(peak_pitch,abs(s.pitch));
        progress=max(progress,(s.pos.x-x0)/(c.goal+b.back-x0));
        if(s.pos.x>target_x+0.003) {target_x=s.pos.x; last_progress=t;}
        if(deepest>0.005) {state="underresolved";break;}
        if(peak_pitch>1.39) {state="tip";break;}
        if(s.pos.z+min(mounts_now[0].z,mounts_now[1].z)-r<c.floor) {state="drop";break;}
        if(s.pos.x+b.front>c.stop_x) {state="overrun";break;}
        const bool at_goal=s.pos.x-b.back>=c.goal && s.pos.z-b.height>=c.goal_z-0.004;
        if(reach<0 && at_goal) reach=t;
        if(reach>=0 && !at_goal) {state="rollback";break;}
        if(reach>=0 && t-reach>=5) {state="pass";break;}
        if(reach<0 && t>=c.deadline) break;
        if(reach<0 && t-last_progress>4) {state="stall";break;}
    }
    std::cout<<"R "<<state<<" "<<progress<<" "<<reach<<" "<<work<<" "<<slip<<" "<<peak_pitch
             <<" "<<deepest<<" "<<s.pos.x-b.back-c.goal<<" "<<peak_load<<" "<<step*dt<<"\n";
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cout<<std::setprecision(10);
    std::string version;
    try {
        while(std::cin>>version) {
            if(version!="RB1") throw std::runtime_error("bad record header");
            Body b{number(),number(),number(),number(),number(),number(),number(),number(),
                   number(),number(),number(),number(),number(),number()};
            if((b.driven!=1 && b.driven!=2) || b.motors<=0) throw std::runtime_error("bad drive");
            Course c{number(),number(),number(),number(),number(),number(),number(),number(),number(),number(),{}};
            Trial p{number(),number(),number(),number(),number(),number(),number(),number(),count(1)};
            const int n=count(100);
            for(int i=0;i<n;++i) {
                Segment seg{{number(),number()},{number(),number()},number(),number(),count(1)};
                if(seg.grip<0 || seg.radius<0) throw std::runtime_error("bad segment");
                c.surfaces.push_back(seg);
            }
            const int m=count(64);
            std::vector<Command> actions;
            for(int i=0;i<m;++i) {
                Command event{number(),number()};
                if(event.t<0 || (event.level<0 && event.level!=-8) || event.level>7)
                    throw std::runtime_error("bad command");
                if(i && event.t<=actions.back().t) throw std::runtime_error("unsorted commands");
                actions.push_back(event);
            }
            solve(b,c,p,actions);
        }
    } catch(const std::exception& e) { std::cerr<<e.what()<<"\n"; return 2; }
}
