/* SPDX-License-Identifier: AGPL-3.0-or-later
   Q2 (the second JFET gain stage) as a circuit, sample by sample (tools/q2stage.py drives it).

   KCL at the drain d2:  (VJ - d2) / Rd = I(g2 - o, d2 - o) + ib
     I(g, v)  the stage's drain current, an ngspice 2-D DC sweep of JQ2 with RS2A and RS2B's idle DC (VSB = vsb0), bicubic
              (monotone Hermite) in both axes. The stage depends only on voltages relative to s2b, so with s2b at vsb0 + o the current
              is the table's at (g2 - o, d2 - o).
     ib       the current in the drain's load: CST (C) in series with RSTT + RSTB (Rl) to ground, CST by the trapezoidal
              companion (conductance Gb = 1 / (Rl + dt / 2C) and its history).
   s2b (RS2B || CS2B) steps semi-implicitly one sample behind the drain: its time constant (~33 ms) is ~1600 samples.
   The drain is solved per sample by safeguarded Newton on [0, vmax] (KCL is monotone in d2; bisection whenever Newton leaves
   the bracket). Returns the number of samples whose solve did not converge. */
#include <math.h>

/* monotone cubic Hermite between p1 and p2 (Fritsch-Butland: harmonic-mean slopes, zero at a local extremum of the data), so the
   interpolant never turns back where the table is monotone (Catmull-Rom overshot at the pinch-off knee) */
static double hm(double a, double b) { return (a * b <= 0) ? 0.0 : 2 * a * b / (a + b); }
static double cr(double p0, double p1, double p2, double p3, double t) {
    double d0 = p1 - p0, d1 = p2 - p1, d2 = p3 - p2, m1 = hm(d0, d1), m2 = hm(d1, d2);
    double t2 = t * t, t3 = t2 * t;
    return (2 * t3 - 3 * t2 + 1) * p1 + (t3 - 2 * t2 + t) * m1 + (-2 * t3 + 3 * t2) * p2 + (t3 - t2) * m2;
}

/* bicubic monotone Hermite on the regular grid T[ng][nv] (g rows, v columns); a cell index clamped to the table (the inputs are
   clipped to it), and at the edges a ghost point continues the end secant, so the edge cells are cubic too and stay monotone */
static double at(const double *row, int n, int j) {
    if (j < 0) return 2 * row[0] - row[1];
    if (j >= n) return 2 * row[n - 1] - row[n - 2];
    return row[j];
}
static double tab(const double *T, int ng, int nv, double g0, double dg, double v0, double dv, double g, double v) {
    double x = (g - g0) / dg, y = (v - v0) / dv;
    if (x < 0) x = 0; if (x > ng - 1) x = ng - 1; if (y < 0) y = 0; if (y > nv - 1) y = nv - 1;
    int i = (int)floor(x), j = (int)floor(y);
    if (i > ng - 2) i = ng - 2; if (j > nv - 2) j = nv - 2;
    double tx = x - i, ty = y - j, r[4];
    for (int a = 0; a < 4; a++) {
        int ii = i - 1 + a; double ghost[2];
        const double *row;
        if (ii < 0 || ii >= ng) {   /* a ghost row: the end secant continued, point by point */
            const double *r0 = T + (long)(ii < 0 ? 0 : ng - 1) * nv, *r1 = T + (long)(ii < 0 ? 1 : ng - 2) * nv;
            double q[4];
            for (int b = 0; b < 4; b++) q[b] = 2 * at(r0, nv, j - 1 + b) - at(r1, nv, j - 1 + b);
            r[a] = cr(q[0], q[1], q[2], q[3], ty); (void)ghost; continue;
        }
        row = T + (long)ii * nv;
        r[a] = cr(at(row, nv, j - 1), at(row, nv, j), at(row, nv, j + 1), at(row, nv, j + 2), ty);
    }
    return cr(r[0], r[1], r[2], r[3], tx);
}

int q2run(int n, const double *g2, double *d2out, double *sbout, const double *T, int ng, int nv, double g0, double dg,
          double v0, double dv, double Rd, double Rl, double C, double dt, double vj, double d20, double Rsb, double Csb,
          double vsb0) {
    double Gb = 1.0 / (Rl + dt / (2 * C)), vc = d20, ib = 0.0, d = d20, vmax = v0 + dv * (nv - 1), sb = vsb0;
    int bad = 0;
    for (int k = 0; k < n; k++) {
        double o = sb - vsb0, H = vc + dt / (2 * C) * ib, g = g2[k] - o, lo = 0.0, hi = vmax, x = d;
        int ok = 0;
        for (int it = 0; it < 60; it++) {
            double f = (vj - x) / Rd - Gb * (x - H) - tab(T, ng, nv, g0, dg, v0, dv, g, x - o);
            if (f > 0) lo = x; else hi = x;
            double h = 1e-4;
            double fp = ((vj - x - h) / Rd - Gb * (x + h - H) - tab(T, ng, nv, g0, dg, v0, dv, g, x + h - o) - f) / h;
            double xn = (fp < 0) ? x - f / fp : 0.5 * (lo + hi);
            if (xn <= lo || xn >= hi) xn = 0.5 * (lo + hi);
            if (fabs(xn - x) < 1e-9) { x = xn; ok = 1; break; }
            x = xn;
        }
        if (!ok) bad++;
        d = x;
        double id = tab(T, ng, nv, g0, dg, v0, dv, g, d - o);
        if (Csb > 0) sb = (sb + dt / Csb * id) / (1 + dt / (Csb * Rsb));
        double ibn = Gb * (d - H);
        vc += dt / (2 * C) * (ib + ibn); ib = ibn;
        d2out[k] = d; if (sbout) sbout[k] = sb;
    }
    return bad;
}

/* the interpolant alone, for tests (work/clipprop/test_interp.py: monotone wherever the table is) */
void q2eval(int n, const double *g, const double *v, double *out, const double *T, int ng, int nv, double g0, double dg,
            double v0, double dv) {
    for (int k = 0; k < n; k++) out[k] = tab(T, ng, nv, g0, dg, v0, dv, g[k], v[k]);
}
