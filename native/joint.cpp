// Planar output-side joint simulator. Angles CCW from hanging. SI units.
// The independent evaluator does not use this model or its integration rule.
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <thread>
#include <vector>

namespace {
using std::clamp;
using std::max;
using std::min;

// Fixed eye A and moving eye R(q)B. Unilateral linear extension spring.
inline double pull(const double *s, double sn, double cs) {
    if (s[4] == 0.) return 0.;
    const double bx = s[2] * cs - s[3] * sn;
    const double by = s[2] * sn + s[3] * cs;
    const double dx = s[0] - bx, dy = s[1] - by;
    const double length = std::sqrt(dx * dx + dy * dy);
    return length > s[5] ? s[4] * (1. - s[5] / length) * (bx * s[1] - by * s[0]) : 0.;
}

// Each row is a different calibration, mounting, program or combination.
// Commands are uniformly sampled. The integrator uses shorter steps internally.
void single(int frames, double dt, const double *p, const double *a, const double *u,
            const double *springs, double *out, double *extra, int refinement) {
    const double inertia = p[0] + a[0], weight = a[1], k = p[1] * a[2], kd = p[2] * a[3];
    const double cap = p[3], viscous = p[4], friction = p[5], delay = p[6] / dt;
    const double dead = p[8], load = p[9], bias = p[10], zero = p[11], speed_loss = p[12];
    // A conservative bound on the undamped and derivative-feedback time scales.
    const double freq = std::sqrt((k + weight) / inertia);
    const double steps = std::ceil(dt * max({500., freq * 2., kd / inertia * 1.3}));
    const int sub = refinement * int(clamp(steps, 1., 96.));
    const double h = dt / sub, inv = h / (inertia + viscous * h), filter = h / (h + p[7]);
    double q = a[4], v = a[5], vf = v;
    for (int j = 0; j < frames; ++j) {
        out[j] = q;
        for (int l = 0; l < sub; ++l) {
            const double at = max(0., j - delay + double(l) / sub);
            const int i = min(int(at), frames - 2);
            const double ref = u[i] + (min(at, double(frames - 1)) - i) * (u[i + 1] - u[i]);
            const double e = ref - q - zero;
            const double pd = k * (e - clamp(e, -dead, dead)) - kd * vf;
            const double drive = clamp(pd, -cap, cap);
            const double torque = drive - speed_loss * v;
            const double sn = std::sin(q);
            double assist = 0.;
            if (springs[4] || springs[10]) {
                const double cs = std::cos(q);
                assist = pull(springs, sn, cs) + pull(springs + 6, sn, cs);
            }
            const double gravity = weight * sn;
            const double net = torque + assist - gravity + bias;
            const double resist = friction + load * std::abs(drive);
            if (l == 0 && extra) {
                extra[4*j] = v;
                extra[4*j+1] = drive;
                extra[4*j+2] = assist;
                extra[4*j+3] = pd;
            }
            if (j + 1 == frames) break;
            // Proximal Coulomb step. Stop at zero instead of reversing due to friction.
            const double free = (inertia * v / h + net) * inv;
            v = free - clamp(free, -resist * inv, resist * inv);
            q += h * v;
            vf += filter * (v - vf);
            if (!std::isfinite(q) || std::abs(q) > 100. || std::abs(v) > 5000.) {
                std::fill(out+j+1, out+frames, NAN);
                if (extra) std::fill(extra+4*(j+1), extra+4*frames, NAN);
                return;
            }
        }
    }
}
}

extern "C" int rb_step(int n, int m, double dt, const double *p, const double *a, const double *u,
                       const double *springs, double *out, double *extra,
                       int broadcast, int workers, int refinement) {
    if (n <= 0 || m < 2 || workers < 1 || workers > 16 || refinement < 1 || refinement > 8) return 1;
    auto batch = [&](int start, int end) {
        for (int i = start; i < end; ++i) {
            const size_t o = size_t(i) * m;
            single(m, dt, p + 13*i, a + 6*i, u + (broadcast ? 0 : o), springs + 12*i,
                   out + o, extra ? extra + o*4 : nullptr, refinement);
        }
    };
    if (workers == 1 || n < 8) {
        batch(0, n);
        return 0;
    }
    std::vector<std::thread> pool;
    try {
        pool.reserve(workers - 1);
        for (int t = 1; t < workers; ++t)
            pool.emplace_back(batch, n*t/workers, n*(t+1)/workers);
        batch(0,n/workers);
    } catch (...) {
        for (auto &t : pool) t.join();
        return 2;
    }
    for (auto &t : pool) t.join();
    return 0;
}
