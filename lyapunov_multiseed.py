#!/usr/bin/env python3
"""
Lyapunov exponents of the evolutionary game DDE (see setup.h) vs. the delay gamma,
computed REPEATEDLY with several seeds for the initial separation functions, with statistics
over the runs.

This uses lyapunov.py (same options, same model, same transient and averaging; see its
documentation) and adds:

    --lyap-seeds=M      number of runs per gamma (default 8)
    --lyap-z=Z          confidence factor for the conclusions (default 3)
    --lyap-zero-tol=E   |lambda| <= E is treated as zero (default 1e-4, original time units)

Run i (i = 0..M-1) at a given gamma uses the generator np.random.default_rng([lyap-seed, i]),
so each single run can be reproduced and does not depend on the position of gamma in the grid
(unlike in lyapunov.py, where one generator is shared by the whole grid).

Note: the runs differ not only in the initial separation functions. The separation functions
also enter the adaptive step size control, so in a chaotic regime the trajectories of (q_d, n)
also diverge from each other. The spread over the seeds therefore includes both effects.

Statistics (per gamma, over the m runs that did not fail)
------------------------------------------------------
    mean_j   mean of lambda_j over the runs
    std_j    standard deviation over the runs (ddof=1)
    se_j     standard error of mean_j: max(std_j, rms of the within-run err_j) / sqrt(m)
             (the floor avoids a zero error when all runs agree to rounding, e.g. at equilibria)
    class_j  conclusion for j = 1, 2:  +1 if mean_j >  zero_tol + z * se_j
                                       -1 if mean_j < -(zero_tol + z * se_j)
                                        0 otherwise (consistent with zero / not decided)
    npos_1, nneg_1   number of runs with lambda_1 > zero_tol, resp. < -zero_tol
    agree_1  1 if every single run, classified with its own err_1 and the same rule, gives class_1

Typical reading: class_1 = +1 -> chaos; class_1 = 0 and class_2 = -1 -> periodic orbit
(one zero exponent); class_1 = -1 -> stable equilibrium. agree_1 = 0 marks gammas where single
runs would give contradicting answers.

Output
------
<wd>/<prefix>lyap-multiseed.dat   one line per gamma with the statistics (columns in the header)
<wd>/<prefix>lyap-seeds.dat       raw results: one line per (gamma, run), columns like lyap.dat
                                  with the run index inserted as the 2nd column
"""

import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lyapunov as base  # noqa: E402  (same directory)


def build_parser():
    P = base.build_parser()
    P.description = "Lyapunov exponents of the evolutionary game DDE (setup.h) vs. the delay gamma, " \
                    "repeated with several seeds, with statistics over the runs."
    M = P.add_argument_group("multiple seeds options")
    M.add_argument("--lyap-seeds", type=int, default=8, help="number of runs (seeds) per gamma (default: 8)")
    M.add_argument("--lyap-z", type=float, default=3.0, help="confidence factor for the conclusions (default: 3)")
    M.add_argument("--lyap-zero-tol", type=float, default=1e-4,
                   help="exponents with |lambda| <= this are treated as zero (default: 1e-4)")
    return P


def parse_args(argv):
    args, unknown = build_parser().parse_known_args(base.expand_config(argv))
    ignored = sorted(set(u.split("=", 1)[0] for u in unknown))
    return args, ignored


def classify(value, err, tol, z):
    thr = tol + z * err
    return np.where(value > thr, 1, np.where(value < -thr, -1, 0))


def statistics(L, E, args):
    """L, E: (m, k) arrays of exponents and within-run errors of the m successful runs."""
    m, k = L.shape
    if m == 0:
        nan = np.full(k, np.nan)
        return dict(m=0, mean=nan, std=nan, se=nan, cls=[0, 0], npos=0, nneg=0, agree=0,
                    min1=np.nan, max1=np.nan)
    mean = L.mean(0)
    std = L.std(0, ddof=1) if m > 1 else np.full(k, np.nan)
    rms_err = np.sqrt((E ** 2).mean(0))
    se = np.fmax(np.nan_to_num(std, nan=0.0), rms_err) / math.sqrt(m)
    cls = [int(classify(mean[j], se[j], args.lyap_zero_tol, args.lyap_z)) for j in range(min(2, k))]
    cls += [0] * (2 - len(cls))
    single = classify(L[:, 0], E[:, 0], args.lyap_zero_tol, args.lyap_z)
    return dict(m=m, mean=mean, std=std, se=se, cls=cls,
                npos=int((L[:, 0] > args.lyap_zero_tol).sum()),
                nneg=int((L[:, 0] < -args.lyap_zero_tol).sum()),
                agree=int(np.all(single == cls[0])),
                min1=L[:, 0].min(), max1=L[:, 0].max())


def main(argv):
    if any(h in argv for h in ("-h", "--help")):
        build_parser().print_help()
        return 0
    args, ignored = parse_args(argv)
    if args.verbose and ignored:
        print("# ignored options (not used by this program):", " ".join(ignored), file=sys.stderr)
    M = max(1, args.lyap_seeds)

    wd = "" if args.wd in ("", ".") else args.wd
    if wd:
        os.makedirs(wd, exist_ok=True)
    out_path = os.path.join(wd, args.prefix + "lyap-multiseed.dat")
    raw_path = os.path.join(wd, args.prefix + "lyap-seeds.dat")

    t_start = time.time()
    comp = base.LyapunovComputer(args)
    k = comp.k
    lam_names = lambda name, first: ["%s_%d:%d" % (name, i + 1, first + i) for i in range(k)]
    raw_cols = ["gamma:1", "run:2", "status:3"] + lam_names("lambda", 4) + lam_names("err", 4 + k) \
        + ["q_d:%d" % (4 + 2 * k), "n:%d" % (5 + 2 * k), "x:%d" % (6 + 2 * k)]
    c = 3 + 3 * k
    cols = ["gamma:1", "runs_ok:2"] + lam_names("mean", 3) + lam_names("se", 3 + k) + lam_names("std", 3 + 2 * k) \
        + ["min_1:%d" % c, "max_1:%d" % (c + 1), "npos_1:%d" % (c + 2), "nneg_1:%d" % (c + 3),
           "class_1:%d" % (c + 4), "class_2:%d" % (c + 5), "agree_1:%d" % (c + 6)]

    def header(of, what, columns):
        of.write("# Lyapunov exponents of the evolutionary game DDE, computed with JiTCDDE (jitcdde_lyap), "
                 "%d runs per gamma with different seeds.\n" % M)
        of.write("# %s\n" % what)
        of.write("# command: %s\n" % " ".join(["lyapunov_multiseed.py"] + argv))
        of.write("# options: %s\n" % " ".join("%s=%s" % kv for kv in sorted(vars(args).items())))
        of.write("# system dimension: %d (%s)\n" % (comp.dim, "q_d, n, x" if comp.with_x else
                                                    "q_d, n; x is trivially constant and was removed"))
        of.write("# run i uses np.random.default_rng([lyap_seed, i]); exponents are in the original time units\n")
        of.write("# " + " ".join(columns) + "\n")
        of.flush()

    with open(out_path, "w") as of, open(raw_path, "w") as rf:
        header(of, "statistics over the runs: se = max(std, rms err)/sqrt(runs_ok); class: +1 if mean > tol + z*se, "
                   "-1 if mean < -(tol + z*se), else 0; z=%g tol=%g; agree_1=1 if every run alone gives class_1"
                   % (args.lyap_z, args.lyap_zero_tol), cols)
        header(rf, "raw results of every run (status=0: the run failed, values are nan)", raw_cols)
        for g in base.gamma_grid(args):
            t0 = time.time()
            Ls, Es = [], []
            for i in range(M):
                comp.rng = np.random.default_rng([args.lyap_seed, i])
                try:
                    lam, err, state = comp.compute(g)
                    status = 1
                    Ls.append(lam)
                    Es.append(err)
                except Exception as ex:  # noqa: BLE001 - continue with the next run
                    print("gamma=%g run=%d FAILED: %s" % (g, i, ex), file=sys.stderr)
                    lam, err, state, status = [np.nan] * k, [np.nan] * k, [np.nan] * 3, 0
                rf.write(" ".join("%.10g" % v for v in [g, i, status] + list(lam) + list(err) + list(state)) + "\n")
                rf.flush()
            S = statistics(np.array(Ls).reshape(-1, k), np.array(Es).reshape(-1, k), args)
            vals = [g, S["m"]] + list(S["mean"]) + list(S["se"]) + list(S["std"]) \
                + [S["min1"], S["max1"], S["npos"], S["nneg"]] + S["cls"] + [S["agree"]]
            of.write(" ".join("%.10g" % v for v in vals) + "\n")
            of.flush()
            if args.verbose:
                print("gamma=%g runs=%d mean=%s se_1=%.2g class=%s agree_1=%d (%.1fs)" % (
                    g, S["m"], np.array2string(np.asarray(S["mean"]), precision=5), S["se"][0],
                    S["cls"], S["agree"], time.time() - t0), file=sys.stderr)
    if args.verbose:
        print("# done: %s (%.1fs)" % (out_path, time.time() - t_start), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
