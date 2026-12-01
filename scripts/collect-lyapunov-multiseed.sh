#!/bin/bash
# Collects the MULTI-SEED Lyapunov exponents computed by run-lyapunov-multiseed.sh into one data
# file per case, writes a summary of the conclusions and plots them with gnuplot.
# Output (a separate folder, it does not touch the results of collect-lyapunov.sh):
#   ../bin/<wd>/all-lyap-multiseed-<case>/
#       all-<case>-lyap-multiseed.dat          statistics over the seeds, all gammas (sorted)
#       all-<case>-lyap-seeds.dat              every single run, all gammas (sorted)
#       all-<case>-lyap-multiseed-summary.txt  gamma intervals by conclusion + gammas where the
#                                              single runs disagree (agree_1 = 0)
#       all-<case>-lyap-multiseed*.png         the plots (see below)
#
# The plots share the style with the normal run (the committed files in ../gnuplot):
#   lyap-style.gp            - common style (terminal, fonts, colours, labels)
#   lyap-<case>.gp           - per-case settings (number of exponents, y-ranges, ...)
#   lyap-multiseed-plot.gp   - what is plotted for the multi-seed data
# Edit them and simply rerun this script (no recomputation needed). You can also rerun
# gnuplot by hand in the output directory: gnuplot all-<case>-lyap-multiseed.gp
#
# Environment variables:
#   GNUPLOT - gnuplot executable (default: gnuplot)
#   CASES   - which cases to collect (default: "D1 D2 D3")
export LC_ALL=C
cd "$(dirname "$0")"
ROOT="$(cd .. && pwd)"
GNUPLOT=${GNUPLOT:-gnuplot}
CASES=${CASES:-"D1 D2 D3"}

BARS="$(bash gen-bars.sh)"

cd ../bin
for case in $CASES; do
    case $case in
        D1) conf=case2-1--const-ivp-vanilla.conf ;;
        D2) conf=case2-2--const-ivp-vanilla.conf ;;
        D3) conf=case2-3--const-ivp-vanilla.conf ;;
        *) echo "unknown case $case" >&2; continue ;;
    esac
    # the working directory is the one from the config (as in the computations)
    wd=$(grep -E '^--wd=' "$ROOT/run-configs/$conf" | tail -1 | sed -E 's/^--wd=([^ #]*).*/\1/')
    files=$(find "$wd" -maxdepth 1 -type f -name "${case}_*lyap-multiseed.dat" 2>/dev/null | sort)
    if [ -z "$files" ]; then
        echo "$case: no multi-seed data in bin/$wd (run run-lyapunov-multiseed.sh first)" >&2
        continue
    fi
    seedfiles=$(echo "$files" | sed 's/lyap-multiseed\.dat$/lyap-seeds.dat/')
    outdir=$wd/all-lyap-multiseed-$case
    mkdir -p "$outdir"
    base=all-$case-lyap-multiseed
    sbase=all-$case-lyap-seeds
    first=$(echo "$files" | head -1)
    firstseeds=$(echo "$seedfiles" | head -1)
    # one header (from the first file) + all the data sorted by gamma
    {
        echo "# collected by collect-lyapunov-multiseed.sh from $(echo "$files" | wc -l) files in bin/$wd"
        grep '^#' "$first" | grep -v '^# command:'
        cat $files | grep -v '^#' | sort -g -k1,1
    } > "$outdir/$base.dat"
    {
        echo "# collected by collect-lyapunov-multiseed.sh from $(echo "$seedfiles" | wc -l) files in bin/$wd"
        grep '^#' "$firstseeds" | grep -v '^# command:'
        cat $seedfiles 2>/dev/null | grep -v '^#' | sort -g -k1,1 -k2,2
    } > "$outdir/$sbase.dat"

    klyap=$(grep -o 'mean_[0-9]*:' "$first" | wc -l)
    nseeds=$(grep -o "lyap_seeds=[0-9]*" "$first" | head -1 | cut -d= -f2)
    zfac=$(grep -o "lyap_z=[^ ]*" "$first" | head -1 | cut -d= -f2)
    ztol=$(grep -o "lyap_zero_tol=[^ ]*" "$first" | head -1 | cut -d= -f2)

    # ---- summary: intervals of gamma with the same conclusion, and the disagreements ----
    awk -v k="$klyap" -v cname="$case" -v nseeds="$nseeds" -v z="$zfac" -v tol="$ztol" '
    function label(ok, c1, c2) {
        if (ok == 0) return "FAILED (no successful run)";
        if (c2 == 1) return "hyperchaos (lambda_1 > 0, lambda_2 > 0)";
        if (c1 == 1) return "chaos (lambda_1 > 0)";
        if (c1 == 0 && c2 == 0) return "lambda_1 = lambda_2 = 0 (torus? / undecided)";
        if (c1 == 0) return "lambda_1 = 0, lambda_2 < 0 (periodic orbit)";
        return "all exponents < 0 (stable equilibrium)";
    }
    function flush() { if (n) printf "  [%8.4g, %8.4g]  %4d gammas  %s\n", g0, g1, n, cur; }
    /^#/ { next }
    {
        g = $1; ok = $2; c1 = $(7 + 3 * k); c2 = $(8 + 3 * k); ag = $(9 + 3 * k);
        l = label(ok, c1, c2);
        if (l != cur) { flush(); cur = l; g0 = g; n = 0 }
        g1 = g; n++;
        if (ok > 0 && ag == 0) dis = dis sprintf("  %8.4g  lambda_1 = %.3e +- %.1e (se)  runs with lambda_1>tol: %d/%d, range [%.3e, %.3e]\n",
                                                 g, $3, $(3 + k), $(5 + 3 * k), ok, $(3 + 3 * k), $(4 + 3 * k));
        if (ok > 0 && ok < nseeds) part = part sprintf("  %8.4g  only %d of %d runs succeeded\n", g, ok, nseeds);
        total++; if (ok > 0 && ag == 0) ndis++;
    }
    END {
        flush();
        printf "\n%s: %d gammas, %s seeds, conclusions with z=%s, zero tolerance=%s\n", cname, total, nseeds, z, tol;
        printf "\nGammas where single runs would DISAGREE with the conclusion (agree_1 = 0): %d\n", ndis;
        printf "%s", dis;
        if (part != "") printf "\nGammas with failed runs:\n%s", part;
    }' "$outdir/$base.dat" > "$outdir/$base-summary.tmp"
    {
        echo "# Summary of the multi-seed Lyapunov exponents, case $case (generated by collect-lyapunov-multiseed.sh)"
        echo "# Conclusions from the mean over the seeds: lambda_j > 0 if mean_j > tol + z*se_j, < 0 if mean_j < -(tol + z*se_j), else 0."
        echo
        echo "Intervals of gamma with the same conclusion (grid points, consecutive):"
        cat "$outdir/$base-summary.tmp"
    } > "$outdir/$base-summary.txt"
    rm -f "$outdir/$base-summary.tmp"

    nfail=$(grep -v '^#' "$outdir/$base.dat" | awk '$2 == 0' | wc -l)
    printf "%s\n" "$BARS" > "$outdir/bars.gp"
    rel=$(realpath --relative-to="$outdir" "$ROOT/gnuplot")
    cat > "$outdir/$base.gp" <<GP
# generated by scripts/collect-lyapunov-multiseed.sh; edit the files in gnuplot/ instead of this one.
datafile = '$base.dat'
seedsfile = '$sbase.dat'
outbase = '$base'
klyap = $klyap
nseeds = ${nseeds:-0}
zfac = ${zfac:-3}
barsfile = 'bars.gp'
load '$rel/lyap-$case.gp'
load '$rel/lyap-style.gp'
load '$rel/lyap-multiseed-plot.gp'
GP
    (cd "$outdir" && "$GNUPLOT" "$base.gp") && \
        echo "$case: $(grep -vc '^#' "$outdir/$base.dat") gammas ($nfail failed, $(grep -o 'DISAGREE.*: [0-9]*' "$outdir/$base-summary.txt" | grep -o '[0-9]*$') with disagreeing runs) -> bin/$outdir/"
done
