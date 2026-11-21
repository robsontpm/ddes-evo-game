#!/usr/bin/env python3
"""
Lyapunov exponents of the evolutionary game DDE (see setup.h) as a function of the delay gamma.

VARIANT of lyapunov.py that uses the DEFAULT JiTCDDE initialisation of the separation functions.
It is identical to lyapunov.py except for how the initial past is set (see
LyapunovComputer._set_default_past): only the dim-dimensional state of the system is given to
JiTCDDE (constant_past, or two anchors for a non-zero --ivp-slope), and JiTCDDE fills the
separation functions itself (jitcdde/past.py: random_direction, a random unit vector for the
value and for the derivative of every separation function at every anchor). That random
generator is NOT seeded (np.random.default_rng()), so --lyap-seed is ignored and two runs
give slightly different results. Output goes to <wd>/<prefix>lyap-default.dat.

The program understands the same `--key=value` options and `--config=file` files as the
C++ programs (biffdiag, plotter), so the run configurations from ../run-configs can be
reused as they are. Options given on the command line override the ones from the config.
Options that only make sense for the C++ programs (e.g. --solver-n, --Psteps) are accepted
and ignored. Run with --help to see all options.

Method
------
The computation uses JiTCDDE (jitcdde_lyap). To compile the model only once per run, the
time is rescaled so that the delay is always 1:

    s = t / gamma,   X(s) = x(gamma s),   X'(s) = gamma * f( X(s), X(s-1), gamma s ),

so gamma enters only as a (control) parameter of the right-hand side. The exponents of the
rescaled system are divided by gamma, so the reported values are in the ORIGINAL time units.
For each gamma the integration starts from the constant initial function --ivp (as in
biffdiag), skips a transient (by default the same one as biffdiag, see --lyap-S), and then
averages the local exponents over --lyap-T time units.

If the predator variable x is trivially constant (p = b_p = d_p = 0, as in the 'vanilla'
configurations), it is removed from the system: it does not influence (q_d, n) and would
only add an artificial exponent equal to exactly 0. Use --lyap-full-system to keep it.

Output
------
<wd>/<prefix>lyap.dat with columns (also described in the header of the file):

    1: gamma   2: status (1 = ok, 0 = failed)
    3 .. 2+k: lambda_1 >= ... >= lambda_k
    3+k .. 2+2k: standard error of each lambda (from block averages)
    then: q_d, n, x at the end of the integration (x = nan if removed)
"""

import math
import os
import re
import sys
import time
import argparse
import warnings

import numpy as np

try:
    import symengine as se
    from jitcdde import jitcdde_lyap, y, t
except ImportError as ex:  # pragma: no cover
    sys.stderr.write(
        "ERROR: %s\nInstall the requirements first: python3 -m pip install -r requirements.txt\n" % ex)
    sys.exit(2)


# ----------------------------------------------------------------------------------------
# command line / config handling (compatible with capd::ddeshelper::ArgumentParser)
# ----------------------------------------------------------------------------------------

def read_config_tokens(path):
    """Reads a config file in the format used in ../run-configs: one --key=value per line,
    everything after '#' is a comment."""
    tokens = []
    with open(path) as fh:
        for line in fh:
            line = line.split("#", 1)[0].strip()
            if line:
                tokens.extend(line.split())
    return tokens


def expand_config(argv):
    """Puts the content of --config=... files before the remaining arguments, so that the
    command line overrides the config file (argparse keeps the last occurrence)."""
    cfg, rest = [], []
    for a in argv:
        if a.startswith("--config="):
            cfg.extend(read_config_tokens(a[len("--config="):]))
        else:
            rest.append(a)
    return cfg + rest


def parse_vector(s):
    return [float(v) for v in s.strip().strip("{}[]()").replace(";", ",").split(",") if v.strip()]


def build_parser():
    """HUMAN CHECKED: everything is ok."""
    P = argparse.ArgumentParser(
        description="Lyapunov exponents of the evolutionary game DDE (setup.h) vs. the delay gamma.",
        epilog="Use --config=path/to/file.conf to load options from a run config "
               "(command line options override the config).",
        prefix_chars="-", allow_abbrev=False)
    a = P.add_argument
    # model (same names and defaults as in setup.h)
    a("--gamma", type=float, default=15.0, help="the delay of the reference config (used only to compute the transient length as in biffdiag)")
    a("--ivp", type=parse_vector, default=[0.8, 100.0, 2.0], help="constant initial function {q_d, n, x}")
    a("--ivp-slope", type=parse_vector, default=[0.0, 0.0, 0.0], help="initial function is ivp + ivp-slope * t on [-gamma, 0]")
    a("--D", choices=["a", "b", "c"], default="a", help="version of D")
    for name, val in [("K", 30000.0), ("u", 0.0), ("z", 1.0), ("F", 0.9), ("Phi", 0.5), ("Psi", 0.2),
                      ("Omega", 0.0001), ("d", 1.0), ("b_p", 0.0), ("d_p", 0.0), ("p", 0.0),
                      ("alpha", 0.0), ("theta", 1.0)]:
        a("--" + name, type=float, default=val, help="model parameter (see setup.h)")
    # range
    a("--biff-start", type=float, default=10.0, help="first gamma")
    a("--biff-end", type=float, default=20.0, help="gamma range end (exclusive, as in biffdiag)")
    a("--biff-step", type=float, default=0.1, help="step in gamma")
    # transient like in biffdiag
    a("--solver-p", type=int, default=128, help="used only to reproduce the biffdiag transient length")
    a("--Ssteps", type=int, default=100 * 128, help="used only to reproduce the biffdiag transient length")
    a("--S", type=float, default=None, help="transient as given to biffdiag (see --lyap-S)")
    # files
    a("--prefix", default="", help="prefix of the output file name")
    a("--wd", default="./evo", help="working directory (output files go here)")
    # Lyapunov specific
    L = P.add_argument_group("Lyapunov exponents options")
    L.add_argument("--lyap-n", type=int, default=5, help="number of exponents to compute (default: 5)")
    L.add_argument("--lyap-S", type=float, default=None,
                   help="transient time (original time units). Default: the same transient as biffdiag "
                        "would use with the given --S/--Ssteps/--gamma/--solver-p")
    L.add_argument("--lyap-T", type=float, default=20000.0,
                   help="averaging time (original time units, default: 20000)")
    L.add_argument("--lyap-T-delays", type=float, default=2000.0,
                   help="minimal averaging time measured in delays, i.e. T = max(lyap-T, lyap-T-delays * gamma) (default: 2000)")
    L.add_argument("--lyap-dt", type=float, default=0.5,
                   help="time between orthonormalisations, in units of the delay (default: 0.5), "
                        "but at least --lyap-dt-min")
    L.add_argument("--lyap-dt-min", type=float, default=5.0,
                   help="minimal time between orthonormalisations, original time units (default: 5.0)")
    L.add_argument("--lyap-max-step", type=float, default=0.5,
                   help="maximal integration step in original time units (default: 0.5; it is also never larger than 0.1 delay)")
    L.add_argument("--lyap-rtol", type=float, default=1e-6, help="relative tolerance (default: 1e-6)")
    L.add_argument("--lyap-atol", type=float, default=1e-9, help="absolute tolerance (default: 1e-9)")
    L.add_argument("--lyap-blocks", type=int, default=10, help="number of blocks for the error estimate (default: 10)")
    L.add_argument("--lyap-seed", type=int, default=12345,
                   help="IGNORED in this variant (JiTCDDE uses an unseeded generator), kept for compatibility")
    L.add_argument("--lyap-full-system", action="store_true",
                   help="never remove the trivially constant variable x")
    L.add_argument("--lyap-gammas", type=parse_vector, default=None,
                   help="explicit list of gammas {g1,g2,...}; overrides --biff-start/end/step")
    L.add_argument("--verbose", action="store_true", help="print progress information")
    return P


def parse_args(argv):
    P = build_parser()
    args, unknown = P.parse_known_args(expand_config(argv))
    ignored = sorted(set(u.split("=", 1)[0] for u in unknown))
    return args, ignored


# ----------------------------------------------------------------------------------------
# the model
# ----------------------------------------------------------------------------------------

def x_is_trivial(args):
    # this checks if the predator component is affecting the equations.
    return args.p == 0.0 and args.b_p == 0.0 and args.d_p == 0.0


def build_rhs(args, with_x=True):
    """The right-hand side of setup.h in the rescaled time s = t / gamma (delay == 1).
    Returns (f, gamma_symbol)."""
    G = se.Symbol("gamma")
    qd, n = y(0), y(1)
    qd_g, n_g = y(0, t - 1), y(1, t - 1)
    x = y(2) if with_x else 0

    if args.D == "b":
        Dn = 1 - n / args.K
    elif args.D == "c":
        Dn = se.exp(math.log(args.u) * n_g / args.z)
    else:
        Dn = 1
    # the same guards as in setup.h (terms vanish for zero parameters)
    A = args.alpha * (1 + se.sin(2 * se.pi / args.theta * G * t)) if args.alpha != 0 else 0
    B = args.p * x if args.p != 0 else 0
    C = args.Omega * n if args.Omega != 0 else 0

    F, Phi, Psi, d = args.F, args.Phi, args.Psi, args.d
    f = [
        (n_g / n) * (qd_g * qd_g - qd) * 0.5 * F * Dn
        + (n_g / n) * (qd_g - qd) * Phi * Dn
        + qd * (1 - qd) * (1 - qd) * 0.5 * d,
        n_g * (0.5 * F + Phi) * Dn - n * ((1 - qd) * (1 - qd) * 0.5 * d + Psi + A + B + C),
    ]
    if with_x:
        f.append(x * args.b_p * n - x * args.d_p)
    return [G * e for e in f], G


def biffdiag_transient(args, gamma):
    """Transient length (original time) used by biffdiag for this gamma.
    biffdiag computes Ssteps once (from the config --gamma and --solver-p) and then uses
    the step h = gamma / int(10 gamma) inside the loop over gammas.
    HUMAN CHECKED: this is the same as in def. of biffdiag.
    """
    if args.lyap_S is not None:
        return abs(args.lyap_S)
    if args.S is not None:
        Ssteps = int(abs(args.S) / args.gamma * args.solver_p)
    else:
        Ssteps = args.Ssteps if args.Ssteps >= 0 else -args.Ssteps * args.solver_p
    return Ssteps * gamma / int(gamma * 10)


def gamma_grid(args):
    """HUMAN CHECKED: this is the same as in def. of biffdiag."""
    if args.lyap_gammas:
        return list(args.lyap_gammas)
    # integer indexing, to avoid accumulation of rounding errors; end is exclusive like biffdiag
    N = int(math.ceil((args.biff_end - args.biff_start) / args.biff_step - 1e-9))
    return [round(args.biff_start + i * args.biff_step, 10) for i in range(max(N, 0))]


class LyapunovComputer:
    """HUMAN CHECKED: this is the same as in def. of biffdiag."""
    def __init__(self, args):
        self.args = args
        # this checks if the predator component is affecting the equations.
        self.with_x = args.lyap_full_system or not x_is_trivial(args)
        self.dim = 3 if self.with_x else 2
        self.k = args.lyap_n
        f, G = build_rhs(args, self.with_x)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            # NOTE: do NOT pass delays=[...] explicitly: if the numbers do not match the
            # symbolic delays in f *exactly*, the tangent equations silently become 0.
            # it seems this is some kind of a problem with jitcdde code Claude found.
            self.DDE = jitcdde_lyap(f, n_lyap=self.k, control_pars=[G], max_delay=1.0, verbose=False)
            from jitcxde_common import DEFAULT_COMPILE_ARGS
            # discard compile warinings with -w.
            self.DDE.compile_C(verbose=False, extra_compile_args=DEFAULT_COMPILE_ARGS + ["-w"])

    def _set_default_past(self):
        """constant (or linear) initial function on [-1, 0] in the rescaled time, given ONLY for
        the dim basic components; JiTCDDE initialises the separation functions itself (random,
        unseeded). For a zero slope this is the documented constant_past (anchors at s=-1, 0
        with zero derivative), i.e. the same past of (q_d, n, x) as in lyapunov.py.
        """
        a, dim = self.args, self.dim
        ivp = np.array(a.ivp[:dim], dtype=float)
        slope = np.array((a.ivp_slope + [0.0] * 3)[:dim], dtype=float) * self.gamma  # d/ds = gamma d/dt
        self.DDE.purge_past()
        if not np.any(slope):
            self.DDE.constant_past(ivp, time=0.0)
        else:
            self.DDE.add_past_points([(s, ivp + slope * s, slope) for s in (-1.0, 0.0)])

    def compute(self, gamma):
        a = self.args
        self.gamma = gamma
        DDE = self.DDE
        self._set_default_past()
        DDE.set_parameters(gamma)
        max_step = min(0.1, a.lyap_max_step / gamma)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            DDE.set_integration_parameters(max_step=max_step, first_step=min(0.01, max_step),
                                           rtol=a.lyap_rtol, atol=a.lyap_atol)
            DDE.adjust_diff()
        dt = max(a.lyap_dt, a.lyap_dt_min / gamma)
        S = biffdiag_transient(a, gamma) / gamma
        T = max(a.lyap_T, a.lyap_T_delays * gamma) / gamma
        # transient (separation functions are orthonormalised, but exponents are dropped)
        for target in np.arange(dt, S + 0.5 * dt, dt):
            state, _, _ = DDE.integrate(target)
        t0 = DDE.t
        lyaps, weights = [], []
        for target in t0 + np.arange(dt, T + 0.5 * dt, dt):
            state, l, w = DDE.integrate(target)
            lyaps.append(l)
            weights.append(w)
            if not np.all(np.isfinite(state)):
                raise FloatingPointError("solution is not finite at s=%g: %s" % (DDE.t, state))
        L = np.array(lyaps) / gamma  # back to the original time
        W = np.array(weights)
        lam = (L * W[:, None]).sum(0) / W.sum()
        # error estimate from block averages
        nb = max(2, min(a.lyap_blocks, len(W)))
        blocks = [((L[b] * W[b, None]).sum(0) / W[b].sum()) for b in np.array_split(np.arange(len(W)), nb)]
        err = np.std(blocks, axis=0, ddof=1) / math.sqrt(nb)
        state = np.array(state, dtype=float)
        if not self.with_x:
            state = np.append(state, np.nan)
        return lam, err, state


def main(argv):
    """HUMAN CHECKED: this is standard loop and output to a separate file with the comments like in the other scripts."""
    if any(h in argv for h in ("-h", "--help")):
        build_parser().print_help()
        return 0
    args, ignored = parse_args(argv)
    if args.verbose and ignored:
        print("# ignored options (not used by this program):", " ".join(ignored), file=sys.stderr)

    wd = "" if args.wd in ("", ".") else args.wd
    if wd:
        os.makedirs(wd, exist_ok=True)
    out_path = os.path.join(wd, args.prefix + "lyap-default.dat")

    t_start = time.time()
    comp = LyapunovComputer(args)
    k = comp.k   # number of exponents to compute
    cols = ["gamma:1", "status:2"] + ["lambda_%d:%d" % (i + 1, 3 + i) for i in range(k)] \
        + ["err_%d:%d" % (i + 1, 3 + k + i) for i in range(k)] \
        + ["q_d:%d" % (3 + 2 * k), "n:%d" % (4 + 2 * k), "x:%d" % (5 + 2 * k)]
    with open(out_path, "w") as of:
        of.write("# Lyapunov exponents of the evolutionary game DDE, computed with JiTCDDE (jitcdde_lyap).\n")
        of.write("# DEFAULT JiTCDDE initialisation of the separation functions (unseeded random, --lyap-seed ignored).\n")
        of.write("# command: %s\n" % " ".join(["lyapunov_default.py"] + argv))
        of.write("# options: %s\n" % " ".join("%s=%s" % kv for kv in sorted(vars(args).items())))
        of.write("# system dimension: %d (%s)\n" % (comp.dim, "q_d, n, x" if comp.with_x else
                                                    "q_d, n; x is trivially constant and was removed"))
        of.write("# exponents are in the original time units; err_i is the standard error from %d block averages\n" % args.lyap_blocks)
        of.write("# status=0 means that the integration failed (values are nan)\n")
        of.write("# " + " ".join(cols) + "\n")
        of.flush()
        # do different gammas in the grid, for a plot.
        for g in gamma_grid(args):
            t0 = time.time()
            try:
                lam, err, state = comp.compute(g)
                status = 1
            except Exception as ex:  # noqa: BLE001 - we want to continue with the next gamma
                print("gamma=%g FAILED: %s" % (g, ex), file=sys.stderr)
                lam, err, state, status = [np.nan] * k, [np.nan] * k, [np.nan] * 3, 0
            vals = [g, status] + list(lam) + list(err) + list(state)
            of.write(" ".join("%.10g" % v for v in vals) + "\n")
            of.flush()
            if args.verbose:
                print("gamma=%g lambda=%s (%.1fs)" % (g, np.array2string(np.asarray(lam), precision=5),
                                                       time.time() - t0), file=sys.stderr)
    if args.verbose:
        print("# done: %s (%.1fs)" % (out_path, time.time() - t_start), file=sys.stderr)
    return 0


# HUMAN CHECKED: this is standard, nothing strange here.
if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
