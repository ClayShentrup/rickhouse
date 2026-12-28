// Rickhouse: the amp's circuit in real time. SPDX-License-Identifier: AGPL-3.0-or-later
//
// A simulation of the netlist in hardware/spice (netlist.py), stage by stage, from the jack to the speaker, with typical parts. Every value comes from
// RickhouseValues.h, which tools/gen_engine_values.py writes from the netlist; element names below are the netlist's.
//
// The whole signal path runs at one inner rate (8 x 44.1 or 48 kHz), up once and down once. Each linear network is solved by the trapezoidal rule
// (kit::Net), each J201 stage and pair by Newton from an extrapolated start, gate currents included. The op-amps are ideal within their output
// range, except where their bandwidth is audible or measurable: Clip's share stage, the reverb's recovery and the LM3886.
// Two loops close through slow states, one inner sample late: Shade's side chain (2.2 ms) and Sag's current (79 ms). The supply runs once per host sample.
#pragma once
#include "CircuitKit.h"
#include "Tank.h"
#include "../../extern/rootstock/include/rootstock/dsp/guards.h"
#include "Converters.h"

namespace rickhouse {
namespace v = values;
using namespace kit;
namespace rs = rootstock::dsp;

struct Params {
    double gain = v::defaults::gain, treble = v::defaults::treble, bass = v::defaults::bass, shade = v::defaults::shade, clip = v::defaults::clip, sag = v::defaults::sag, reverb = v::defaults::reverb,
           master = v::defaults::master;
};

// where the tests tap the engine (tools/rickhouse_cli tap=NAME); the netlist's node names
struct Taps { double g1, d1, b1, tw, g2f, d2, cp, gao, gja, s3, jo2, S1ai, S1o, S1c, cw, vdj, vg, vc, env, so, mx, mko, g4a, s4, d4b, pinp, po, spj, sk, dps, vps, vns, icoil, rdo, rro; };

class Circuit {
public:
    int solves = 0;   // Newton steps since reset (tests)
    void limitSteps(int n) { most_ = jq1.most = jq2.most = jq3.most = jq4.most = n; }   // tests: what happens when a solve does run out
    int unsolved() const { return missed_ + jq1.unsolved + jq2.unsolved + jq3.unsolved + jq4.unsolved; }   // solves that ran out of steps: none, ever
    Taps t{}; bool lateLoops = false, evenStrings = false;   // tests; evenStrings: both of Clip's strings one LED
    unsigned wetLate = 0;   // inner samples the converters around the tank make the wet late: the dry is held back as long ahead of the mixer, so that the two meet as in the circuit
    void prepare(double T, double hostT) {
        T_ = T; hT_ = hostT; constants(); sagRectifier(); dryAt_ = 0;
        for (int pass = 0; pass < 2; ++pass) {   // the resting point first (a step so long that every capacitor is open), then the networks at the real step
            const double s = pass ? T : kDcStep; buildFixed(s); for (int k = 0; k < kKnobs; ++k) buildKnob(k, s);
            if (!pass) { resting_ = true; rest(); resting_ = false; strH_ = 2 / T * (stringF_ * strV_ - q_->ledsQ(-strV_)); ledH_ = 2 / T * q_->ledsQ(strV_ - siV_); siH_ = 2 / T * q_->siliconQ(siV_); }   // (at rest no current goes into the strings' charge)
        }
        supplyRest();
    }
    // the knobs, 0 .. 10 (Clip: the switch's place, which may stand between two positions while it moves)
    enum Knob { Gain, Treble, Bass, Shade, Clip, Sag, Reverb, Master, kKnobs };
    double k[kKnobs] = {5, 6, 4, 5, 0, 2, 0, 6};
    void turn(int i, double value) { if (k[i] == value) return; k[i] = value; buildKnob(i, T_); }

    // one inner sample: volts at the jack in, the speaker's volts out. tank: the spring tank's output (volts)
    inline double tick(double jack, double tank) noexcept {
        const double g1 = front(jack);
        const double b1 = q1(g1), tw = *stack.step(&b1);
        t.tw = tw; const double g2f = *gain1.step(&tw);
        const double cp = q2(g2f), gao = *gain2.step(&cp);
        const double jo2 = clipPair(gao), cw = share(jo2);
        const double so = shade(cw);
        const double rro = reverb(so, tank);
        dry_[dryAt_ & kDryMask] = so; const double dry = dry_[(dryAt_++ - wetLate) & kDryMask];   // (the dry waits for the wet's converters)
        const double m[2] = {dry, rro}, mx = within(*mixer.step(m), v::OPA2134);
        t.mx = mx; t.rro = rro;
        const double pinp = driver(mx);
        return power(pinp);
    }
    // once per host sample, after its inner samples
    inline void hostTick(int n) noexcept { supply(iPos_ / n, iNeg_ / n); iPos_ = iNeg_ = 0; }
    double coil() const { return t.icoil; }
    double largestState() { double m = std::max({std::abs(strH_), std::abs(ledH_), std::abs(siH_)}); eachNet([&](auto& n) { for (double v : n.x) m = std::max(m, std::abs(v)); }); return m; }   // tests
    bool finite() const { return rs::isFinite(pa.x[0] + pa.x[6] + s4net.x[0] + pad.x[0] + env_ + dps_ + vp_ + vn_ + q2s.x[0] + q1s.x[0]); }

private:
    static constexpr unsigned kDryMask = 1023; double dry_[kDryMask + 1] = {}; unsigned dryAt_ = 0;
    double T_ = 1, hT_ = 1; int missed_ = 0, most_ = 60; bool resting_ = false;
    static double pot(double x, double total) { return std::max(x * total, v::kPotEnd); }
    static double taper(double x) { return x <= 0.5 ? v::kTaperMid * 2 * x : v::kTaperMid + (1 - v::kTaperMid) * 2 * (x - 0.5); }

    // ---------------------------------------------------------------- the networks
    Net<3, 2, 2, 0, 1> in;            // jack (known: jk, VJ) -> Q1's gate
    Net<2, 0, 1, 1, 1> q1s;           // Q1's source leg
    Net<2, 1, 1, 1, 2> q1d;           // Q1's drain, into the follower
    Net<6, 1, 3, 0, 1> stack;
    Net<3, 1, 2, 0, 1> gain1;
    Net<5, 3, 3, 1, 2> q2s;           // Q2's source leg with its trimmer; the 1N4148 of q2k as its tangent (known: VN15, VP15, the tangent's volts)
    Net<2, 1, 1, 1, 2> q2d;           // Q2's drain and the stagger
    Net<2, 1, 1, 0, 1> gain2;
    Net<3, 1, 1, 1, 1> pad;
    Net<2, 1, 1, 1, 1> s3net;
    Net<3, 1, 1, 1, 2> d3net;
    Net<3, 1, 2, 0, 1> driveNet;
    Net<4, 1, 3, 1, 2> shareNet;
    Net<3, 1, 1, 1, 2> dividerNet;
    Net<8, 2, 5, 2, 2> shadeNet;
    Net<1, 1, 1, 0, 1> keyNet;
    Net<6, 1, 3, 0, 1> sendNet;       // the send's high-pass and lift
    Net<2, 1, 1, 0, 1> coilNet;       // the tank's input coil
    Net<5, 1, 4, 0, 1> recoverNet;
    Net<7, 2, 3, 0, 1> mixer;
    Net<2, 1, 1, 0, 1> master1;       // the Master's first gang, into the stage that gives the mixer's 4.8 dB back
    Net<3, 1, 2, 1, 1> masterNet;     // its second, into the driver's gate
    Net<2, 2, 1, 1, 1> s4net;
    Net<7, 1, 4, 1, 2> d4net;
    Net<10, 0, 7, 1, 4> pa;           // the LM3886's load and feedback; its output, ahead of ro, as a current into po
    JfetStage jq1, jq2; JfetPair jq3, jq4;
    double q2kV_ = -0.6, q2kR_ = 50;

    void buildFixed(double T) {
        { auto& n = in; n.begin(T); n.R(3, 0, v::RJS); n.C(0, 0, 1, v::CC1); n.R(1, 2, v::RB1); n.R(2, 4, v::RREF1); n.R(2, kGround, v::RREF2); n.C(1, 2, kGround, v::CREF); n.out(0, 1); n.end(); }
        { auto& n = q1s; n.begin(T); n.R(0, 1, v::RS1A); n.R(1, kGround, v::RS1B); n.C(0, 1, kGround, v::CS1B); n.port(0, 0); n.out(0, 0); n.end(); }
        { auto& n = q1d; n.begin(T); n.R(2, 0, v::RD1); n.C(0, 0, 1, v::CB1); n.R(1, kGround, v::RB1I); n.port(0, 0); n.out(0, 0); n.out(1, 1); n.end(); }
        buildQ2s(T);
        { auto& n = q2d; n.begin(T); n.R(2, 0, v::RD2); n.C(0, 0, 1, v::CST); n.R(1, kGround, v::RSTT + v::RSTB); n.port(0, 0); n.out(0, 0); n.out(1, 1); n.end(); }
        { auto& n = s3net; n.begin(T); n.R(0, 1, v::RT3A); n.R(1, 2, v::RT3B); n.C(0, 1, kGround, v::CT3); n.port(0, 0); n.out(0, 0); n.end(); }
        { auto& n = d3net; n.begin(T); n.R(3, 0, v::RD3A); n.C(0, 0, 1, v::CJO); n.R(1, 2, v::RJT); n.R(2, kGround, v::RJB); n.port(0, 0); n.out(0, 0); n.out(1, 2); n.end(); }
        { auto& n = keyNet; n.begin(T); n.C(0, 1, 0, v::CHP); n.R(0, kGround, v::RHP); n.R(0, kGround, v::RFW1); n.R(0, kGround, v::RFW3); n.out(0, 0); n.end(); }
        { auto& n = sendNet; n.begin(T);   // 0 rdi 1 rdh 2 rdp 3 rdo 4 rdn 5 rdg
          n.R(6, 0, v::RDV1); n.R(0, kGround, v::RDV2); n.C(0, 0, 1, v::CSD1); n.C(1, 1, 2, v::CSD2); n.R(1, 4, v::RSD1); n.R(2, kGround, v::RSD2);
          n.R(3, 4, v::RSDF); n.R(4, 5, v::RSDG); n.C(2, 5, kGround, v::CSDG); n.opamp(3, 2, 4); n.out(0, 3); n.end(); }
        { auto& n = coilNet; n.begin(T); n.R(2, 0, v::RRDS); n.L(0, 0, 1, v::LTKI); n.R(1, kGround, v::RTKI); n.out(0, 1); n.end(); }
        { auto& n = recoverNet; n.begin(T);   // 0 tk1 1 tko 2 rrn 3 rro 4 rrl
          n.L(0, 5, 0, v::LTKO); n.R(0, 1, v::RTKO); n.R(1, kGround, v::RRLD); n.R(2, kGround, v::RRG); n.R(2, 4, v::RRF); n.C(1, 2, 4, v::CRF); n.R(4, 3, v::RRL); n.C(3, 4, 3, v::CRL); n.opamp(2, 3, 1, 2, v::OPA1655.gbw); n.out(0, 3); n.end(); }
        { auto& n = d4net; n.begin(T);   // 0 d4b 1 phx 2 pin 3 pho 4 phn 5 phg 6 pinp
          n.R(7, 0, v::RD4B); n.C(0, 0, 1, v::CO4); n.C(1, 1, 2, v::CPH2); n.R(2, kGround, v::RIN4); n.R(1, 3, v::RPH1); n.R(3, 4, v::RPHF); n.R(4, 5, v::RPHG); n.C(2, 5, kGround, v::CPHG);
          n.R(3, 6, v::RPAI); n.C(3, 6, kGround, v::CPAI); n.opamp(3, 2, 4); n.port(0, 0); n.out(0, 0); n.out(1, 6); n.end(); }
        { auto& n = pa; n.begin(T);   // 0 po 1 pn 2 pg 3 zb 4 slx 5 spj 6 spb 7 spc 8 spd 9 sk
          n.R(0, kGround, v::LM3886.ro); n.port(0, 0); n.R(0, 1, v::RPF); n.R(1, 2, v::RPG); n.C(0, 2, 9, v::CPG); n.R(2, kGround, v::RNUW + v::RNUA * v::RNUB / (v::RNUA + v::RNUB)); n.R(0, 3, v::RZ); n.C(1, 3, kGround, v::CZ);
          n.L(2, 0, 4, v::LOUT); n.R(4, 5, v::RLDC); n.R(0, 5, v::ROUT); n.R(5, 6, v::RSRE); n.L(3, 6, 7, v::LSL1); n.L(4, 7, 8, v::LSL2); n.R(7, 8, v::RSL2);
          n.R(8, 9, v::RSES); n.L(5, 8, 9, v::LSES); n.C(6, 8, 9, v::CSES); n.R(9, kGround, v::RSNS); n.out(0, 1); n.out(1, 0); n.out(2, 9); n.out(3, 5); n.end(); }
        paK_ = 2 * kPi * v::LM3886.gbw * T;
    }
    void buildQ2s(double T) {   // 0 s2 1 s2b 2 q2k 3 wtr 4 wtm; known 5 VN15 6 VP15 7 the diode's tangent
        auto& n = q2s; n.begin(T); n.R(0, 1, v::RS2A); n.R(1, 2, v::RS2B); n.C(0, 1, kGround, v::CS2B); n.R(7, 2, q2kR_); n.R(2, 5, v::RQ2K); n.C(1, 2, kGround, v::CQ2K);
        n.R(5, 3, v::RTQ2A); n.R(3, 6, v::RTQ2B); n.R(3, 4, v::RTQ2W); n.R(4, 1, v::RTQ2V); n.C(2, 4, kGround, v::CTQ2); n.port(0, 0); n.out(0, 0); n.out(1, 2); n.end();
    }
    void buildKnob(int i, double T) {
        const double x = std::clamp(k[i] / 10, 0.0, 1.0);
        switch (i) {
        case Treble: case Bass: {   // 0 st 1 tt 2 tw 3 tb 4 sj1 5 mt
            const double tr = std::clamp(k[Treble] / 10, 0.0, 1.0), ba = std::clamp(k[Bass] / 10, 0.0, 1.0); auto& n = stack; n.begin(T);
            n.R(6, 0, v::RSRC); n.C(0, 0, 1, v::CTR); n.R(0, 4, v::RSLP); n.C(1, 4, 3, v::CBS); n.C(2, 4, 5, v::CMD); n.R(5, kGround, v::RMID);
            n.R(1, 2, pot(1 - tr, v::kPotTreble)); n.R(2, 3, pot(tr, v::kPotTreble)); n.R(3, 5, pot(taper(ba), v::kPotBass)); n.out(0, 2); n.end(); break; }
        case Gain: {
            { auto& n = gain1; n.begin(T); n.C(0, 3, 0, v::CGTOP); n.R(0, 1, pot(1 - x, v::kPotGain)); n.R(1, kGround, pot(x, v::kPotGain)); n.R(1, kGround, v::RGAINL1); n.C(1, 1, 2, v::CC2); n.R(2, kGround, v::RL2); n.out(0, 2); n.end(); }
            { auto& n = gain2; n.begin(T); n.C(0, 2, 0, v::CGA); n.R(0, 1, pot(1 - x, v::kPotGain)); n.R(1, kGround, pot(x, v::kPotGain)); n.out(0, 1); n.end(); }
            break; }
        case Clip: {   // between two positions the pad and the share stage move together, so clean signals stay at unity
            const double q = std::clamp(k[Clip], 0.0, 10.0); const int a = std::min((int)q, 9); const double f = q - a;
            auto geo = [&](const double* r, double base) { return base * std::pow((base + r[a]) / base, 1 - f) * std::pow((base + r[a + 1]) / base, f) - base; };
            auto lin = [&](const double* r) { return r[a] + f * (r[a + 1] - r[a]); };
            { auto& n = pad; n.begin(T); n.R(3, 0, geo(v::RPDX, v::RPD0)); n.R(0, 1, v::RPD0); n.C(0, 1, kGround, v::CPD0); n.R(0, 2, v::RGJ); n.port(0, 2); n.out(0, 2); n.end(); }
            { auto& n = driveNet; n.begin(T); n.R(0, 1, v::RS1AG); n.C(0, 1, kGround, v::CS1AGC); n.R(0, 2, lin(v::RS1AF)); n.C(1, 2, 0, v::CS1AC); n.opamp(2, 3, 0); n.out(0, 2); n.end(); }
            { auto& n = shareNet; n.begin(T); n.R(0, 1, v::RS1G); n.C(0, 1, kGround, v::CS1GC); n.R(0, 2, geo(v::RS1X, v::RS1G)); stringF_ = lin(v::CS1F); n.R(4, 3, 220.0); n.C(2, 3, 0, 3.3e-9); n.opamp(1, 2, 4, 0, v::OPA2134.gbw);   // CS1F lies across the strings: it is solved with their charge, as one capacitor (two in parallel would ring against each other for ever)
             
              n.port(0, 2, 0); n.out(0, 2, 0); n.out(1, 2); n.end(); }
            { auto& n = dividerNet; n.begin(T);   // 0 S1dv 1 S1dbc 2 S1c; known 3 S1o
              n.R(3, 2, v::RS1C); n.R(2, 0, lin(v::RS1DT)); n.R(0, 1, v::RS1DB); n.C(0, 1, kGround, v::CS1DBC); n.port(0, 2); n.out(0, 2); n.out(1, 0); n.end(); }
            break; }
        case Shade: {   // 0 bpa 1 bpn 2 bp 3 bpt 4 shw 5 vd 6 vdj 7 vg; known 8 cw 9 vc; the source is at the summer's virtual ground
            auto& n = shadeNet; n.begin(T); n.R(8, 0, v::RBP1); n.R(0, kGround, v::RBP2); n.C(0, 0, 1, v::CBP1); n.C(1, 0, 2, v::CBP2); n.R(1, 2, v::RBP3); n.opamp(2, kGround, 1); n.C(2, 2, 3, v::CBPT);
            n.R(3, 4, pot(1 - x, v::kPotShade)); n.R(4, kGround, pot(x, v::kPotShade)); n.R(3, 4, v::RSHL); n.R(4, 5, v::RVT); n.R(5, kGround, v::RVB); n.R(5, 6, v::RVS);
            n.R(6, 7, v::RVG1); n.R(9, 7, v::RVG2); n.C(3, 6, 7, gateC(v::J201.cgd)); n.C(4, 7, kGround, gateC(v::J201.cgs)); n.port(0, 6); n.port(1, 7); n.out(0, 6); n.out(1, 7); n.end(); break; }
        case Reverb: {   // 0 rvs 1 rvt 2 rvw 3 mxdc 4 mxrc 5 mxn 6 mx; known 7 so 8 rro
            auto& n = mixer; n.begin(T); n.C(0, 8, 0, v::CRV); n.R(0, 1, v::RREVS); n.R(1, kGround, pot(x, v::kPotReverb));   // the second gang, a rheostat to ground
            n.R(1, 2, pot(1 - x, v::kPotReverb)); n.R(2, kGround, pot(x, v::kPotReverb)); n.R(2, kGround, v::RREVP); n.C(1, 7, 3, v::CMXD); n.R(3, 5, v::RMXD); n.C(2, 2, 4, v::CMXR); n.R(4, 5, v::RMXR);
            n.R(5, 6, v::RMXF); n.opamp(6, kGround, 5); n.out(0, 6); n.end(); break; }
        case Master: {
            { auto& n = master1; n.begin(T); n.C(0, 2, 0, v::CMTOP); n.R(0, 1, pot(1 - x, v::kPotMaster) + 511.0); n.R(1, kGround, pot(x, v::kPotMaster)); n.R(1, kGround, v::RMSTL1); n.out(0, 1); n.end(); }
            auto& n = masterNet; n.begin(T);   // 0 mst2 1 mw 2 g4a
            n.C(0, 3, 0, v::CMKO); n.R(0, 1, pot(1 - x, v::kPotMaster) + 511.0); n.R(1, kGround, pot(x, v::kPotMaster)); n.R(1, kGround, v::RMSTL2); n.C(1, 1, 2, v::CC4); n.R(2, kGround, v::RL4); n.port(0, 2); n.out(0, 2); n.end(); break; }
        case Sag: {   // 0 s4 1 t4m; known 2 VN15 3 dpw
            const double a = std::max(x * v::kPotSag, 1.0), b = std::max((1 - x) * v::kPotSag, 1.0);
            sagGain_ = a * v::RDPX / (a + v::RDPX) / v::RDP6; auto& n = s4net; n.begin(T);
            n.R(0, 1, v::RT4A); n.R(1, 2, v::RT4B); n.C(0, 1, kGround, v::CT4); n.R(3, 0, v::RDPK + b * v::RDPL / (b + v::RDPL)); n.port(0, 0); n.out(0, 0); n.end(); break; }
        }
    }
    // a junction's depletion capacitance where Shade's JFET works, half a volt under its source (picofarads at a megohm: a small part of the stage)
    static double gateC(double c0) { return c0 * std::pow(1 + 0.4 / v::J201.vj, -v::J201.m); }

    // ---------------------------------------------------------------- curves
    struct Curves {
        Curve<768> leds, ledsQ;       // one LED, the greater part of either of Clip's feedback strings: the current, and what it holds (coulombs)
        Curve<384> silicon, siliconQ; // the two 1N4148 in series with one of them
        Curve<768> first;       // the first ceiling's current: two strings to ground, from S1c
        Curve<768> firstVolts, second;   // a ceiling's node against what drives it through its 1k: the first one's without deck D, the second one's (S1c2 against S1mo)
        Curve<512> rect;        // Shade's rectifier with its ceiling, against the root of its input
        Curve<256> envDiode;    // the current through DENV and RATT
        Curve<512> vcClamp;     // vc against vc0: 4.7k into a 1N4148
        Curve<512> bridge;      // one winding's current against its volts over the reservoir
        Curve<256> soft;        // ln(1 + e^x)
        Curves() {
            const values::Diode led = v::TLHR5400, si = v::D1N4148;
            // a resistor in series with a string is one more ohmic resistance: r goes to the string's first diode
            auto with = [](String q, double r) { q.a.rs += r / q.na; return q; };
            auto two = [](const String& pos, const String& neg, double x, double& g) { return x >= 0 ? pos.amps(x, g) : -neg.amps(-x, g); };
            // a diode's charge is its depletion region's and what its current keeps under way (as ngspice has them)
            auto held = [](const values::Diode& d, double v, double i) { constexpr double fc = 0.5; const double k = std::pow(1 - fc, -1 - d.m), o = v - fc * d.vj, q = d.cjo * d.vj / (1 - d.m);
                return d.tt * i + (o < 0 ? q * (1 - std::pow(1 - v / d.vj, 1 - d.m)) : q * (1 - std::pow(1 - fc, 1 - d.m)) + d.cjo * k * o * (1 - fc * (1 + d.m) + d.m / (2 * d.vj) * (v + fc * d.vj))); };
            auto farads = [](const values::Diode& d, double v, double y) { constexpr double fc = 0.5; return d.tt * y + d.cjo * (v < fc * d.vj ? std::pow(1 - v / d.vj, -d.m) : (1 - fc * (1 + d.m) + d.m * v / d.vj) * std::pow(1 - fc, -1 - d.m)); };
            auto pair = [&](auto& amps, auto& charge, const values::Diode& d, int n, double lo, double hi) {   // n in series; blocking, each lets its saturation current through and no more
                auto at = [&](double x, double& y) { double g; const double i = x > 0 ? String{d, n, d, 0}.amps(x, g) : d.is * std::expm1(x / (n * d.n * kVt)); y = (i + d.is) / (d.n * kVt); return i; };
                amps.build(lo, hi, [&](double x, double& g) { double y; const double i = at(x, y); g = y / (n * (1 + y * d.rs)); return i; });
                charge.build(lo, hi, [&](double x, double& c) { double y; const double i = at(x, y), v = x / n - i * d.rs; c = farads(d, v, y) / (n * (1 + y * d.rs)); return held(d, v, i); }); };
            pair(leds, ledsQ, led, 1, -6, 5); pair(silicon, siliconQ, si, 2, -1.2, 2.8);
            const String f1{led, 2, si, 1}; first.build(-6, 6, [&](double x, double& g) { return two(f1, f1, x, g); });
            auto behind = [&](auto& curve, double r, const String& up, const String& down, double top) {   // a resistor into two strings to ground
                const String u = with(up, r), d = with(down, r); curve.build(-top, top, [&](double x, double& slope) { double g; const double i = two(u, d, x, g); slope = 1 - r * g; return x - r * i; }); };
            behind(firstVolts, v::RS1C, f1, f1, 14); behind(second, v::RS1C2, {led, 2, si, 2}, {led, 3, si, 0}, 14);
            const String cl{led, 1, si, 1}; double q = std::log(1e-15);
            rect.build(0, 4, [&](double w, double& d) {   // w^2 = |hpx|; |hpx| / RFW3 = y / RFW5 + I(y), Newton on ln I from the last point's
                const double h = w * w / v::RFW3; double r = 1, y = 0;
                for (int k = 0; k < 200; ++k) { const double i = std::exp(q); y = cl.volts(i, r); const double e = y / v::RFW5 + i - h, m = std::clamp(e / (i * (r / v::RFW5 + 1)), -2.0, 2.0); q = std::max(q - m, -60.0); if (std::abs(m) < 1e-13 || (q == -60.0 && e > 0)) break; }
                if (w == 0) { d = 0; return 0.0; }
                d = 2 * w / v::RFW3 / (1 / v::RFW5 + 1 / r); return y; });
            const String den = with({si, 1, si, 0}, v::RATT), vcs = with({si, 1, si, 0}, v::RVCC);
            envDiode.build(0, 4, [&](double x, double& g) { return den.amps(x, g); });
            vcClamp.build(-2, 14, [&](double x, double& d) { if (x <= 0) { d = 1; return x; } double g; const double i = vcs.amps(x, g); d = 1 - v::RVCC * g; return x - v::RVCC * i; });
            values::Diode big = v::D1N4007; big.is *= v::kBridgeArea; big.rs /= v::kBridgeArea; const String br = with({big, 1, big, 0}, v::RWA);
            bridge.build(0, 16, [&](double x, double& g) { return br.amps(x, g); });
            soft.build(-24, 24, [](double x, double& d) { d = 1 / (1 + std::exp(-x)); return x > 0 ? x + std::log1p(std::exp(-x)) : std::log1p(std::exp(x)); });
        }
    };
    static const Curves& curves() { static const Curves c; return c; }   // built once, by the first prepare()
    const Curves* q_ = nullptr;
    void constants() {
        q_ = &curves();
        const double rTop = v::RSO1 + v::RTQ5A, rBot = v::RTQ5B + v::RSO2, th = rTop * rBot / (rTop + rBot), vth = v::VP15 * rBot / (rTop + rBot);
        vcA_ = 1 + v::RSF / (v::RSG + th); vcB_ = -vth * v::RSF / (v::RSG + th);
    }
    double vcA_ = 1, vcB_ = 0;

    // ---------------------------------------------------------------- the stages
    inline double front(double jack) noexcept { const double u[2] = {jack, v::VJ}; return t.g1 = *in.step(u); }
    inline double q1(double g) noexcept {
        const double vj = v::VJ; const double s = *q1s.open(nullptr); const double* d = q1d.open(&vj);
        jq1.solve(g, v::RIN, s, -q1s.z(0, 0), d[0], -q1d.z(0, 0)); const double js = -jq1.is; q1s.close(&js); d = q1d.close(&jq1.id); t.d1 = d[0]; return t.b1 = d[1];
    }
    inline double q2(double g) noexcept {
        t.g2f = g; const double us[3] = {v::VN15, v::VP15, q2kV_}, vj = v::VJ; const double s = *q2s.open(us); const double* d = q2d.open(&vj);
        jq2.solve(g, v::RG2, s, -q2s.z(0, 0), d[0], -q2d.z(0, 0)); const double js = -jq2.is; q2s.close(&js); d = q2d.close(&jq2.id); t.d2 = d[0];
        return t.cp = std::clamp(d[1] * (v::RSTB / (v::RSTT + v::RSTB) * (1 + v::RB3F / v::RB3G)), -15 + v::OPA2134.dlo, 15 - v::OPA2134.dhi);
    }
    inline double clipPair(double gao) noexcept {
        t.gao = gao; const double g = *pad.open(&gao), vn = v::VN15, vj = v::VJ, s = *s3net.open(&vn); const double* d = d3net.open(&vj);
        jq3.solve(g, -pad.z(0, 0), 0, 1e-2, s, -s3net.z(0, 0), d[0], -d3net.z(0, 0), v::VJ, v::RD3B);
        t.gja = *pad.close(&jq3.ig); const double js = -jq3.is; t.s3 = *s3net.close(&js); return t.jo2 = d3net.close(&jq3.id[0])[1];
    }
    // Clip's share stage: one feedback string conducts where the output swings down (an LED), the other where it swings up (an LED and two 1N4148). The two kinds of diode
    // hold very different charges, so the voltage between them is an unknown of its own; the two 1N4148 always have the same.
    double strV_ = 0, strH_ = 0, strI_ = 0, stringF_ = 0, siV_ = 0, ledH_ = 0, siH_ = 0; Past strP_{}, siP_{};
    inline double share(double jo2) noexcept {
        const double ai = *driveNet.step(&jo2); t.S1ai = ai; const double* y = shareNet.open(&ai);
        // v = y + z i; i = down(v) + up(v - u), and the two 1N4148 at u carry the same as the LED over them
        const double z = shareNet.z(0, 0), v0 = y[0], k2 = resting_ ? 0 : 2 / T_; double x = strP_.next(strV_), u = siP_.next(siV_), i, cd, cl, cs;
        for (int k = 0;; ++k) {
            const bool lost = k == most_; if (lost) { x = strP_.p; u = siP_.p; ++missed_; }   // no solution: the last sample's stands
            double gd, qd, gl, ql, gs, qs; const Curves& q = *q_;
            cd = k2 * (stringF_ * x - q.ledsQ.at(-x, qd)); const double id = cd - strH_ - q.leds.at(-x, gd); gd += k2 * (qd + stringF_);
            cl = k2 * q.ledsQ.at(x - u, ql); const double il = cl - ledH_ + q.leds.at(x - u, gl); gl += k2 * ql;
            double is; if (evenStrings) { cs = qs = 0; is = il; gs = 1e6; } else { cs = k2 * q.siliconQ.at(u, qs); is = cs - siH_ + q.silicon.at(u, gs); gs += k2 * qs; }
            i = id + il; if (lost) { i = strI_; break; }
            const double g = gl + gs, e2 = il - is, e = (x - v0 - z * i + z * gl * e2 / g) / (1 - z * (gd + gl * gs / g)), f = (gl * e - e2) / g;
            // no diode may run up its exponential in one step: the whole step is shortened (on, step: volts across the LED and across the two 1N4148, 0.1 V for e times the current or more)
            double part = 1; auto limit = [&](double v, double by, double on, double step) { const double top = std::max(v, on) + step; if (v + by > top) part = std::min(part, (top - v) / by); };
            limit(-x, e, 1.5, 0.1); limit(x - u, f - e, 1.5, 0.1); limit(u, -f, 1.0, 0.2);
            const double dx = part * e, du = part * f; x -= dx; u -= du; ++solves;
            if (part == 1 && std::abs(e) < kStepOn && std::abs(f) < kStepOn) { i -= gd * dx + gl * (dx - du); cd -= k2 * (qd + stringF_) * dx; cl -= k2 * ql * (dx - du); cs -= k2 * qs * du; break; }   // the currents follow the last step; the curvature leaves some 1e-8 V
        }
        strV_ = x; siV_ = u; strI_ = i; if (resting_) strH_ = ledH_ = siH_ = 0; else { strH_ = 2 * cd - strH_; ledH_ = 2 * cl - ledH_; siH_ = 2 * cs - siH_; }
        const double so = shareNet.close(&i)[1]; t.S1o = so; return t.cw = q_->second(firstCeiling(so) * (1 + v::RS1MF / v::RS1MG));
    }
    // the first ceiling's strings hang on S1c with deck D: from the node without deck D, which is within a few percent
    inline double firstCeiling(double so) noexcept {
        const double y = dividerNet.open(&so)[0], z = -dividerNet.z(0, 0); double c = q_->firstVolts(y), i = 0;
        for (int k = 0;; ++k) {
            if (k == most_) { ++missed_; break; }
            double g; i = q_->first.at(c, g); const double e = (c - y + z * i) / (1 + z * g); c -= e; i -= g * e; ++solves; if (std::abs(e) < kStepOn) break;
        }
        t.S1c = c; return dividerNet.close(&i)[1];
    }
    double vc_ = -1.3, env_ = 0, vcOld_ = -1.3, dpsOld_ = 0;
    // (tests) lateLoops: the two loops one inner sample later still, to tell the delay's share of a difference between rates from the rate's own
    inline double held(double& old, double now) const noexcept {
#ifdef RICKHOUSE_TAPS
        const double r = lateLoops ? old : now; old = now; return r;
#else
        (void)old; return now;
#endif
    }
    inline double shade(double cw) noexcept {
        const double u[2] = {cw, held(vcOld_, vc_)}; const double* y = shadeNet.open(u);
        // the VCR: drain at vdj, gate at vg, source at the summer's virtual ground
        const double z00 = shadeNet.z(0, 0), z01 = shadeNet.z(0, 1), z10 = shadeNet.z(1, 0), z11 = shadeNet.z(1, 1), d0 = y[0], g0 = y[1];
        double d = vdjP_.next(vdj_), g = vgP_.next(vg_); double J[2] = {0, 0}, is = 0;
        for (int k = 0;; ++k) {
            if (k == most_) { d = vdjP_.p; g = vgP_.p; J[0] = vcrJ_[0]; J[1] = vcrJ_[1]; is = J[0] + J[1]; ++missed_; break; }   // as above
            const Channel c = channelOhms(g, g - d); const Junction s = junction(g), b = junction(g - d);
            const double id = c.i - b.i, ig = s.i + b.i, idG = c.ds + c.dd - b.g, idD = -c.dd + b.g, igG = s.g + b.g, igD = -b.g;
            const double f1 = d - d0 - z00 * id - z01 * ig, f2 = g - g0 - z10 * id - z11 * ig;
            const double a11 = 1 - z00 * idD - z01 * igD, a12 = -z00 * idG - z01 * igG, a21 = -z10 * idD - z11 * igD, a22 = 1 - z10 * idG - z11 * igG, q = 1 / (a11 * a22 - a12 * a21);
            double dd = (a12 * f2 - a22 * f1) * q, dg = (a21 * f1 - a11 * f2) * q; const double lim = std::min(1.0, 0.3 / std::max(std::abs(dd), std::abs(dg) + 1e-30)); dd *= lim; dg *= lim; ++solves;
            d += dd; g += dg;
            if (const double m = std::max(std::abs(dd), std::abs(dg)); lim == 1 && (m < kStepOn || (m < kStepOff && s.g + b.g < kGateOn))) { J[0] = id + idG * dg + idD * dd; J[1] = ig + igG * dg + igD * dd; is = J[0] + J[1]; break; }
        }
        vcrJ_[0] = J[0]; vcrJ_[1] = J[1]; vdj_ = d; vg_ = g; shadeNet.close(J); t.vdj = d; t.vg = g;
        const double so = std::clamp(-v::RSHF * (cw / v::RSH1 + is), -15 + v::OPA2134.dlo, 15 - v::OPA2134.dhi);
        // the side chain, heard by the VCR at the next inner sample
        const double hp = std::abs(*keyNet.step(&so)), fwr = q_->rect(std::sqrt(hp)), over = fwr - env_, i = over > 0 ? q_->envDiode(over) : over * (v::D1N4148.is / (v::D1N4148.n * kVt)) / (1 - over * (1 / (v::D1N4148.n * kVt)));
        env_ += T_ / v::CENV * (i - env_ / v::RREL); vc_ = q_->vcClamp(vcA_ * env_ + vcB_); t.env = env_; t.vc = vc_; return t.so = so;
    }
    double vcrJ_[2] = {0, 0}, vdj_ = 0, vg_ = -0.6; Past vdjP_{}, vgP_{-0.6, -0.6};
    // an op-amp's output within what it can swing on the +-15 V rails
    static inline double within(double x, const v::OpAmp& a) noexcept { return std::clamp(x, -15 + a.dlo, 15 - a.dhi); }
    inline double reverb(double so, double tank) noexcept { const double rdo = within(*sendNet.step(&so), v::OPA2134); t.rdo = rdo; t.icoil = *coilNet.step(&rdo) * (1 / v::RTKI); return within(*recoverNet.step(&tank), v::OPA1655); }
    double sagGain_ = 1, dps_ = 0;
    inline double driver(double mx) noexcept {
        const double mko = within(*master1.step(&mx) * (1 + v::RMKF / v::RMKG), v::OPA1655); t.mko = mko;
        const double g = *masterNet.open(&mko), us[2] = {v::VN15, std::clamp(-held(dpsOld_, dps_) * sagGain_, -14.8, 14.8)}, s = *s4net.open(us), vj = v::VJ; const double* d = d4net.open(&vj);
        jq4.solve(g, -masterNet.z(0, 0), 0, v::RG4B, s, -s4net.z(0, 0), v::VJ, v::RD4A, d[0], -d4net.z(0, 0));
        t.g4a = *masterNet.close(&jq4.ig); const double js = -jq4.is; t.s4 = *s4net.close(&js); d = d4net.close(&jq4.id[1]); t.d4b = d[0]; return t.pinp = d[1];
    }
    // Sag's rectifier: at every zero crossing its op-amp swings across both BAV199s' drops with CDP1 to charge, and what goes into CDP1 never reaches the
    // smoothing capacitor (0.9 % of Sag's voltage at Sag 2 with the resistors of 2026-12-24). The op-amp's output x against w = CDP1 / T x_old - sk / RDP1, by the implicit rule:
    //   x > 0: x = V(I) + I / G, w = CDP1 / T x + I / (G RDP2), G = 1 / RDP2 + 1 / RDP4;     x < 0: -x = V(I), -w = CDP1 / T (-x) + I
    Curve<512> sagOut_; double sagC_ = 0, sagX_ = 0;
    void sagRectifier() {
        const double cT = v::CDP1 / T_, g = 1 / v::RDP2 + 1 / v::RDP4; const String d{v::BAV199, 1, v::BAV199, 0}; sagC_ = cT;
        sagOut_.build(-4e-4, 4e-4, [&](double w, double& m) {
            const double a = std::abs(w), r = w > 0 ? 1 / g : 0, k = w > 0 ? 1 / (g * v::RDP2) : 1; double q = std::log(1e-12), x = 0, z = 1;
            for (int n = 0; n < 200; ++n) { const double i = std::exp(q); x = d.volts(i, z) + i * r; const double e = cT * x + k * i - a, s = std::clamp(e / (i * (cT * (z + r) + k)), -2.0, 2.0); q = std::max(q - s, -60.0); if (std::abs(s) < 1e-13 || (q == -60.0 && e > 0)) break; }
            m = (z + r) / (cT * (z + r) + k); return w < 0 ? -x : x; });
    }
    double paK_ = 1, paX_ = 0, vp_ = 27, vn_ = -27, iPos_ = 0, iNeg_ = 0;
    // the LM3886's output stage: its internal voltage held 1.6 V under the positive rail and 2.5 V over the negative one, with a 0.15 V knee
    inline double knee(double x, double hi, double lo, double& d) const noexcept {
        constexpr double w = 0.15; if (x < hi - 24 * w && x > lo + 24 * w) { d = 1; return x; }
        double a, b; const double r = x - w * q_->soft.at((x - hi) / w, a) + w * q_->soft.at((lo - x) / w, b); d = 1 - a - b; return r;
    }
    inline double power(double in) noexcept {
        // its input stage integrates (gain-bandwidth 8 MHz): x = x_old + K (in - pn), pn = p0 + z o(x), implicit
        const double* y = pa.open(nullptr); const double p0 = y[0], z = -pa.z(0, 0) * (1 / v::LM3886.ro), q = paX_ + paK_ * (in - p0), hi = vp_ - v::LM3886.dhi, lo = vn_ + v::LM3886.dlo;
        double x = std::clamp(q / (1 + paK_ * z), vn_ - 1.16, vp_ + 1.16), d, o = knee(x, hi, lo, d);
        if (d != 1) for (int k = 0;; ++k) {
            if (k == most_) { x = paX_; o = knee(x, hi, lo, d); ++missed_; break; }   // as above
            const double e = (x + paK_ * z * o - q) / (1 + paK_ * z * d), n = std::clamp(x - std::clamp(e, -0.3, 0.3), vn_ - 1.16, vp_ + 1.16), s = n - x; x = n; o = knee(x, hi, lo, d); ++solves; if (std::abs(s) < 1e-7) break;
        }
        paX_ = x; const double J = -o * (1 / v::LM3886.ro); y = pa.close(&J); const double po = y[1], io = (o - po) * (1 / v::LM3886.ro), sk = y[2]; t.po = po; t.sk = sk; if (io > 0) iPos_ += io; else iNeg_ -= io;
        // Sag's rectifier and its 79 ms, heard by the driver at the next inner sample
        const double w = sagC_ * sagX_ - sk * (1 / v::RDP1); sagX_ = sagOut_(w); const double half = sagX_ > 0 ? (w - sagC_ * sagX_) * v::RDP2 : 0, ir = sk * (1 / v::RDP3) + half * (1 / v::RDP4);
        dps_ += T_ / (v::CDP2A + v::CDP2B) * (-ir - dps_ * (1 / v::RDP5)); t.dps = dps_; t.vps = vp_; t.vns = vn_; t.spj = y[3]; return y[3] - sk;   // the speaker's own terminals: behind the output coil, up to 0.4 dB under the chip's pin at 16 kHz
    }

    // ---------------------------------------------------------------- the supply, once per host sample
    double phase_ = 0;
    inline void supply(double ip, double in) noexcept {
        phase_ += v::kMainsHz * hT_; if (phase_ >= 1) phase_ -= 1;
        const double e = v::kMainsPeak * cosTurn(phase_), a = std::abs(e); const double iq = v::LM3886.iq * paIq(vp_ - vn_), c = v::CRESP + v::CLOCP;
        auto charge = [&](double over) { return over > 0 ? q_->bridge(over) : 0; };   // one winding charges the positive side, the other the negative one, then they change places
        vp_ += hT_ / c * (charge(a - vp_) - ip - iq - v::IREGP - v::IREGJ); vn_ -= hT_ / c * (charge(a + vn_) - in - iq - v::IREGN);
    }
    static double paIq(double s) noexcept { for (int k = 1; k < 7; ++k) if (s < v::kPaSpan[k]) return v::kPaIq[k - 1] + (v::kPaIq[k] - v::kPaIq[k - 1]) * (s - v::kPaSpan[k - 1]) / (v::kPaSpan[k] - v::kPaSpan[k - 1]); return v::kPaIq[6]; }
    static double cosTurn(double p) noexcept {   // cos(2 pi p), 0 <= p < 1, to 1e-9
        double q = p > 0.5 ? 1 - p : p; const bool neg = q > 0.25; if (neg) q = 0.5 - q; const double x = 2 * kPi * q, z = x * x;
        const double c = 1 + z * (-0.5 + z * (1.0 / 24 + z * (-1.0 / 720 + z * (1.0 / 40320 + z * (-1.0 / 3628800))))); return neg ? -c : c;
    }

    // ---------------------------------------------------------------- the resting point
    template <class F> void eachNet(F&& f) {
        f(in); f(q1s); f(q1d); f(stack); f(gain1); f(q2s); f(q2d); f(gain2); f(pad); f(s3net); f(d3net); f(driveNet); f(shareNet); f(dividerNet); f(shadeNet); f(keyNet); f(sendNet); f(coilNet); f(recoverNet);
        f(mixer); f(master1); f(masterNet); f(s4net); f(d4net); f(pa);
    }
    void rest() {
        jq1.reset(); jq2.reset(); jq3.reset(); jq4.reset(); strV_ = siV_ = vdj_ = 0; vg_ = -0.6; strP_ = siP_ = vdjP_ = {}; vgP_ = {vg_, vg_}; env_ = dps_ = paX_ = sagX_ = 0; vc_ = q_->vcClamp(vcB_); q2kV_ = -0.6; q2kR_ = 50;
        for (int i = 0; i < 40; ++i) {
            eachNet([](auto& n) { n.clear(); });
            const double g1 = front(0), b1 = q1(g1), tw = *stack.step(&b1), g2f = *gain1.step(&tw), cp = q2(g2f), gao = *gain2.step(&cp), so = shade(share(clipPair(gao))), rro = reverb(so, 0), m[2] = {so, rro};
            driver(*mixer.step(m)); env_ = 0; std::fill(std::begin(dry_), std::end(dry_), so);
            // q2k's 1N4148 as its tangent at the current it carries
            const double us[3] = {v::VN15, v::VP15, q2kV_}; const double q = q2s.rest(us, -jq2.is), i1 = std::max((q2kV_ - q) / q2kR_, 1e-9), nv = v::D1N4148.n * kVt;
            q2kR_ = nv / (i1 + v::D1N4148.is) + v::D1N4148.rs; q2kV_ = -(nv * std::log1p(i1 / v::D1N4148.is) + i1 * v::D1N4148.rs) + i1 * q2kR_; buildQ2s(kDcStep);
        }
        eachNet([](auto& n) { n.keepRest(); });
    }
    void supplyRest() {
        eachNet([](auto& n) { n.takeRest(); });
        vp_ = 27.2; vn_ = -27.2; iPos_ = iNeg_ = 0; const int turn = (int)std::lround(1 / (v::kMainsHz * hT_)); phase_ = 0;
        for (int i = 0; i < 40 * turn; ++i) supply(0, 0);
        phase_ = 0;
    }
};

// Mic (classic): the family's close-mic curve (tools/cab_classic.py: a high-pass, four peaks, two low-passes; PROVISIONAL for this amp), as
// bilinear sections at the inner rate, where the warp is nothing and the curve is the same at every host rate. Level 1 at 1 kHz
class Mic {
public:
    void prepare(double fs) {
        constexpr double K[18] = {140.6013, 2.0, 686.5056, 7.5798, 4.0, 567.7448, 12.1356, 0.3, 5010.5535, -9.1969, 5.0, 800.0, -11.2974, 0.7098, 3120.5197, 1.4142, 5553.0855, 2.5};
        auto set = [&](int i, double f, double n0, double n1, double n2, double d1) {   // (n0 s^2 + n1 w s + n2 w^2) / (s^2 + d1 w s + w^2)
            const double t = std::tan(kit::kPi * f / fs), t2 = t * t, a0 = 1 / (1 + d1 * t + t2); c_[i][0] = (n0 + n1 * t + n2 * t2) * a0; c_[i][1] = 2 * (n2 * t2 - n0) * a0; c_[i][2] = (n0 - n1 * t + n2 * t2) * a0; c_[i][3] = 2 * (t2 - 1) * a0; c_[i][4] = (1 - d1 * t + t2) * a0; };
        set(0, K[0], 1, 0, 0, 1 / K[1]); for (int i = 0; i < 4; ++i) { const double A = std::pow(10, K[3 + 3 * i] / 40), Q = K[4 + 3 * i]; set(1 + i, K[2 + 3 * i], 1, A / Q, 1, 1 / (A * Q)); }
        set(5, K[14], 0, 0, 1, 1 / K[15]); set(6, K[16], 0, 0, 1, 1 / K[17]);
        const double w = 2 * kit::kPi * 1000 / fs, c1 = std::cos(w), s1 = -std::sin(w), c2 = std::cos(2 * w), s2 = -std::sin(2 * w); double g = 1;
        for (auto& c : c_) g *= std::hypot(1 + c[3] * c1 + c[4] * c2, c[3] * s1 + c[4] * s2) / std::hypot(c[0] + c[1] * c1 + c[2] * c2, c[1] * s1 + c[2] * s2);
        for (int j = 0; j < 3; ++j) c_[0][j] *= g;
        reset();
    }
    void reset() { std::memset(z_, 0, sizeof z_); }
    inline double process(double x) noexcept { for (int i = 0; i < kN; ++i) { const double* c = c_[i]; double* z = z_[i]; const double y = c[0] * x + z[0]; z[0] = c[1] * x - c[3] * y + z[1]; z[1] = c[2] * x - c[4] * y; x = y; } return x; }
private:
    static constexpr int kN = 7; double c_[kN][5] = {}, z_[kN][2] = {};
};

class Engine {
public:
    static constexpr double kInputVolts = 1.6;     // the jack's volts at digital full scale (hardware: the interface's Hi-Z input)
    // The speaker's volts at digital full scale, both outputs. The speaker never passes 26 V, but Mic's curve and the output's band limit can stack a clipped
    // wave's edges to 56 V (Mic) and 51 V (Line): the most a search over all settings and full-scale picks, chords and riffs found. 64 V leaves 1.2 dB over it
    static constexpr double kFullScaleVolts = 64;
    static constexpr double kMicTrimDb = -4.9;        // Mic (classic) as loud as Line on the four DIs at the defaults
    enum Output { MicClassic = 0, Line = 1 };
    int output = MicClassic; double trimDb = 0;
    static constexpr double kInnerRate = 352800;   // the least inner rate, where the host rate allows it (at most 16 inner samples a host sample)
    Params target;
    double inputVolts = kInputVolts; bool snap = false, raw = false;   // snap: knobs jump; raw: the speaker's volts, no Mic and no scaling (tests)
    int guardTrips = 0;
    Circuit c; Taps taps[rs::kMaxOversampling];

    void prepare(double rate, int os = 0) {
        fs_ = rate; os_ = os > 0 ? rs::supportedFactor(os) : rs::supportedFactor((int)std::ceil(kInnerRate / rate - 1e-6));
        ovs_.prepare(rate, os_); wetUp_ = 1; const double fi = rate * os_; while (wetUp_ < rs::kMaxOversampling && fi / (2 * wetUp_) >= 40000) wetUp_ *= 2;
        coilDown_.prepare(wetUp_); tankUp_.prepare(wetUp_); tank_.prepare(fi / wetUp_);
        // how late they make the wet, at low frequencies: the first moment of an impulse, over every place it can have in a block (at 48 kHz 52.9 inner samples, 53.2 at 4 kHz)
        double a = 0, b = 0; for (int p = 0; p < wetUp_; ++p) { coilDown_.reset(); tankUp_.reset(); double in[rs::kMaxOversampling] = {}, out[rs::kMaxOversampling]; in[p] = 1;
            for (int n = 0; n < 512; ++n) { tankUp_.process(coilDown_.process(in), out); in[p] = 0; for (int i = 0; i < wetUp_; ++i) { a += ((n + 1) * wetUp_ + i - p) * out[i]; b += out[i]; } } }
        c.wetLate = (unsigned)std::lround(a / b);
        step_ = std::max(1, (int)std::lround(rate / 12000)); glide_ = 1 - std::exp(-step_ / (kGlide * rate)); reset();
    }
    void reset() {
        for (int i = 0; i < Circuit::kKnobs; ++i) c.k[i] = half_[i] = std::clamp(want(i), 0.0, 10.0);
        c.prepare(1 / (fs_ * os_), 1 / fs_); ovs_.reset(); mic_.prepare(fs_ * os_); micW_ = micHalf_ = output == MicClassic; gain_ = gainHalf_ = gainTo_ = wantGain(); trimWas_ = trimDb; coilDown_.reset(); tankUp_.reset(); tank_.reset(); for (double& w : wet_) w = 0; for (double& w : coil_) w = 0; wetPos_ = 0; count_ = 0; fade_ = 1;
    }
    // one sample in, one out
    inline double process(double x) noexcept {
        if (++count_ >= step_) { count_ = 0; glide(); }
        double u[rs::kMaxOversampling], y[rs::kMaxOversampling]; x = std::clamp(rs::isFinite(x) ? x * inputVolts : 0.0, -40.0, 40.0); ovs_.up(x, u);
        for (int i = 0; i < os_; ++i) {
            y[i] = c.tick(u[i], wet_[wetPos_]); if (!raw) y[i] += micW_ * (micGain_ * mic_.process(y[i]) - y[i]); coil_[wetPos_] = c.coil(); if (kTaps) taps[i] = c.t;
            if (++wetPos_ == wetUp_) { wetPos_ = 0; tankUp_.process(tank_.process(coilDown_.process(coil_)), wet_); }
        }
        c.hostTick(os_); double out = ovs_.down(y);
        if (!(std::abs(out) < 200) || !c.finite()) { ++guardTrips; reset(); fade_ = 0; return 0; }
        if (fade_ < 1) { fade_ = std::min(1.0, fade_ + 1 / (0.02 * fs_)); out *= fade_; }
        return raw ? out : out * gain_;
    }
    void process(const float* in, float* out, int n) noexcept { for (int i = 0; i < n; ++i) out[i] = (float)process(in[i]); }
    int oversampling() const { return os_; }
    int latencySamples() const { return (int)std::lround(ovs_.delay() + (double)c.wetLate / os_); }   // host samples: the converters' delay (Converters.h) and the dry's wait for the wet
    static constexpr bool kTaps =
#ifdef RICKHOUSE_TAPS
        true;
#else
        false;
#endif
private:
    static constexpr double kGlide = 0.006;   // seconds: each of the two poles a knob's move passes through, so that it starts without a corner (a corner in a loud note's level is a click)
    double want(int i) const { const double* p[] = {&target.gain, &target.treble, &target.bass, &target.shade, &target.clip, &target.sag, &target.reverb, &target.master}; return i == Circuit::Clip ? std::round(*p[i]) : *p[i]; }
    double wantGain() const { return std::pow(10, std::clamp(trimDb, -60.0, 24.0) / 20) / kFullScaleVolts; }
    inline void glide() noexcept {
        const auto move = [this](double& now, double& half, double to, double close) { half += glide_ * (to - half); now = snap || (std::abs(to - now) < close && std::abs(to - half) < close) ? half = to : now + glide_ * (half - now); };
        move(micW_, micHalf_, output == MicClassic, 1e-6);
        if (trimDb != trimWas_) { trimWas_ = trimDb; gainTo_ = wantGain(); } move(gain_, gainHalf_, gainTo_, 1e-9);
        for (int i = 0; i < Circuit::kKnobs; ++i) {
            const double w = std::clamp(want(i), 0.0, 10.0); double a = c.k[i]; if (w == a && w == half_[i]) continue;
            move(a, half_[i], w, 1e-3); c.turn(i, a);
        }
    }
    double half_[Circuit::kKnobs] = {}, micHalf_ = 1, gainHalf_ = 1 / kFullScaleVolts; double fs_ = 48000, glide_ = 1, fade_ = 1; int os_ = 8, wetUp_ = 8, wetPos_ = 0, step_ = 4, count_ = 0;
    Converters ovs_; rs::Downsampler coilDown_; rs::Upsampler tankUp_; Tank tank_; Mic mic_; double micW_ = 1, micGain_ = std::pow(10, kMicTrimDb / 20), gain_ = 1 / kFullScaleVolts, gainTo_ = 1 / kFullScaleVolts, trimWas_ = 0; double wet_[rs::kMaxOversampling] = {}, coil_[rs::kMaxOversampling] = {};
};
}  // namespace rickhouse
