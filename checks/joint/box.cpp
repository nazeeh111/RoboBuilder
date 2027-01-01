// Independent physical checks. Builds against unmodified Box2D 2.4.1.
// No forward dynamics, controller search code or model tables from the planner.
#include <box2d/box2d.h>
#include <cmath>
#include <algorithm>
#include <cstdint>
#include <vector>

using std::clamp;
namespace {
constexpr float M = 10.f;  // ten solver units / m, preserving masses and time

b2RevoluteJoint *pin(b2World &world, b2Body *a,b2Body *b, b2Vec2 where){
    b2RevoluteJointDef d;
    d.Initialize(a,b,where);
    d.enableMotor=true;d.motorSpeed=0;
    return static_cast<b2RevoluteJoint*>(world.CreateJoint(&d));
}

b2Body* body(b2World &w,float angle, b2Vec2 at, float mass,b2Vec2 com,float inertia){
    b2BodyDef d;d.type=b2_dynamicBody;d.angle=angle;d.position=at;d.allowSleep=false;
    b2Body *p=w.CreateBody(&d);
    b2MassData data; data.mass=mass; data.center=com;data.I=inertia;
    p->SetMassData(&data);
    return p;
}

void roller(b2Body *b, float r, float at, float mu, float rebound){
    b2CircleShape shape;shape.m_radius=M*r;shape.m_p.Set(0,-at*M);
    b2FixtureDef f;f.shape=&shape; f.friction=mu; f.restitution=rebound;
    b->CreateFixture(&f);
}

struct Events : public b2ContactListener {
    bool touched=false;
    float impulse=0.;
    void BeginContact(b2Contact*) override { touched=true; }
    void PostSolve(b2Contact*,const b2ContactImpulse *report) override {
        for(int i=0;i<report->count;++i)impulse+=report->normalImpulses[i]/M;
    }
};
}

extern "C" int check_box(const double *geometry,const double *plant,const double *eyes,
                         int count,int steps,const double *feed,const double* goal,
                         const double* law,double *samples) {
    // All body dimensions are supplied by the evaluator.
    if(count<2||steps<1||steps>50)return 1;
    const double *g=geometry,*p=plant;
    const float start=g[0],sign=g[1],bar=g[2],length=g[3],payload=g[4],mb=g[5];
    const float dt=.01/steps;
    const int kind=int(g[6]); // 0 rigid, 1 compliant wrist, 2 paddle contact, 3 eccentric load
    const float root=length*.62f;
    const float shift=kind==3 ? g[7]:0;
    const float attached=kind==1?0:payload;
    b2World world({0,-9.81f*M});
    Events events;
    world.SetContactListener(&events);
    b2BodyDef fixed;
    b2Body* base=world.CreateBody(&fixed);
    float mass=mb+attached;
    float ycom=.5f*mb*bar+attached*length;
    float inertia=mb*bar*bar/3+attached*(length*length+shift*shift)+p[0];
    if(kind!=1)inertia+=g[8];
    for(int j=0;j<2;++j){
        const double *s=eyes+6*j;
        if(s[4]>0) {
            const float moving=g[16+j];
            mass+=moving;
            ycom-=s[3]*moving;
            inertia+=s[3]*s[3]*moving;
        }
    }
    b2Body* link=body(world,start,{0,0},mass,{M*attached*shift/mass,-M*ycom/mass},inertia*M*M);
    auto* joint=pin(world,base,link,{0,0});
    b2Body* tip=nullptr;
    if(kind==1){
        const float d=length-root;
        tip=body(world,start,link->GetWorldPoint({0,-M*root}),payload,{0,-d*M},
                 (payload*d*d+g[8])*M*M);
        pin(world,link,tip,tip->GetPosition());
    }
    b2Body* gate=nullptr;
    if(kind==2){
        const float r=.79f*bar;
        gate=body(world,g[9],{0,0},.07f,{0,0},.0009f*M*M);
        roller(link,.008f,r,g[10],g[11]);
        roller(gate,.009f,r,g[10],g[11]);
        pin(world,base,gate,{0,0});
    }
    for(int j=0;j<2;++j) {
        const double *s=eyes+6*j;
        if(s[4]<=0)continue;
        b2DistanceJointDef c;
        c.bodyA=base; c.bodyB=link;
        c.localAnchorA.Set(s[0]*M,s[1]*M);
        c.localAnchorB.Set(s[2]*M,s[3]*M);
        c.length=s[5]*M;
        c.minLength=b2_linearSlop;c.maxLength=100.f;
        c.stiffness=s[4];c.damping=.03f;
        world.CreateJoint(&c);
    }
    double sensed=double(start), filtered=0, drive=0,heating=0;
    std::vector<double> control(feed,feed+count);
    const int last=(count-1)*steps;
    for(int i=0;i<=last;++i) {
        const double q=link->GetAngle(),v=link->GetAngularVelocity();
        if(!std::isfinite(q)||!std::isfinite(v)||std::abs(q)>20 || std::abs(v)>1000) return 2;
        const int tick=i/steps;
        if(law[0] && i%steps==0 && tick+1<count){
            double measured=q+law[4];
            if(law[5]>0)measured=std::nearbyint(measured/law[5])*law[5];
            const double previous=control[tick];
            const double integral=(previous-feed[tick])*.9968+.01*law[0]*(goal[tick]-measured);
            const double shift=clamp(integral,-.2617993877991494,.2617993877991494);
            const double proposed=clamp(feed[tick+1]+shift,law[1],law[2]);
            control[tick+1]=clamp(proposed,previous-.01*law[3],previous+.01*law[3]);
        }
        const double at=clamp((i*dt-p[6])*100.,0.,double(count-1));
        const int a=std::min(int(at),count-2);
        const double ref=control[a]+(at-a)*(control[a+1]-control[a]);
        sensed=clamp(sensed,q-p[13],q+p[13]); // lost motion at an encoder upstream of the link
        filtered+=(v-filtered)*dt/(dt+p[7]);
        const double error=ref-sensed-p[11];
        const double req=p[1]*(error-clamp(error,-p[8],p[8]))-p[2]*filtered;
        const double cap=p[3]*std::max(.48,1.-p[14]*heating);
        drive+=(clamp(req,-cap,cap)-drive)*dt/(dt+p[15]);
        heating+=(std::pow(drive/p[3],2.)-heating)*dt/.18;
        double resistance=(p[5]*(1.+p[16]*std::exp(-v*v/.16))+p[9]*std::abs(drive))*(v>0?1.+p[17]:1.-p[17]);
        joint->SetMaxMotorTorque(M*M*resistance);
        double tau=drive+p[10]-(p[4]+p[12])*v;
        link->ApplyTorque(tau*M*M,true);
        if(tip) {
            const double couple=(tip->GetAngle()-q)*g[12]+(tip->GetAngularVelocity()-v)*g[13];
            link->ApplyTorque(couple*M*M,true);
            tip->ApplyTorque(-couple*M*M,true);
        }
        if(gate)gate->ApplyTorque((-g[14]*(gate->GetAngle()-g[9])-g[15]*gate->GetAngularVelocity())*M*M,true);
        double *row=samples+10*i;
        row[9]=control[tick];
        row[0]=q; row[1]=v;row[2]=drive;
        row[3]=tip?tip->GetAngle():q;
        row[4]=gate?sign*(gate->GetAngle()-g[9]):0.;
        row[5]=events.touched; row[6]=events.impulse; row[7]=cap;row[8]=0;
        for(int j=0;j<2;++j){
            const double *s=eyes+6*j;
            if(s[4]<=0)continue;
            const b2Vec2 b=link->GetWorldPoint({float(s[2]*M),float(s[3]*M)});
            if(std::hypot(b.x/M-s[0],b.y/M-s[1])<s[5])row[8]=1;
        }
        if(i<last)world.Step(dt,20,8);
    }
    return 0;
}
