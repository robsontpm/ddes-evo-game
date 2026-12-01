#!/bin/bash
# Runs all the MULTI-SEED Lyapunov exponent computations from
# ../run-tasks/lyapunov-multiseed-tasks.sh in parallel (from ../bin, like run-lyapunov.sh).
# Results go to ../bin/<wd>/*lyap-multiseed.dat (statistics) and *lyap-seeds.dat (every run);
# these names do not interfere with the normal run (*lyap.dat, collect-lyapunov.sh).
# Logs: ../bin/lyap-multiseed-logs. This takes ~SEEDS times longer than run-lyapunov.sh.
#
# Tasks that already finished (their log ends with '# done') are skipped, so an interrupted
# run can be simply restarted. Use FORCE=1 to recompute everything.
#
# Environment variables:
#   NPROC  - number of parallel jobs (default: 10)
#   PYTHON - python interpreter with the requirements installed (default: python3)
#   TASKS  - task file (default: ../run-tasks/lyapunov-multiseed-tasks.sh); generate it (or other
#            lists) with ../run-tasks/make-lyapunov-multiseed-tasks.sh
#   FILTER - only run the tasks that match this grep pattern, e.g. FILTER=D3_a_4
#   FORCE  - 1: recompute also the tasks that already finished
#
# Examples:
#   bash run-lyapunov-multiseed.sh
#   NPROC=16 FILTER=case2-3 bash run-lyapunov-multiseed.sh
# TASKS is relative to the directory you call this script from
[ -n "$TASKS" ] && TASKS=$(realpath "$TASKS")
cd "$(dirname "$0")"
NPROC=${NPROC:-10}
PYTHON=${PYTHON:-python3}
TASKS=${TASKS:-$(realpath ../run-tasks/lyapunov-multiseed-tasks.sh)}
[ -f "$TASKS" ] || { echo "ERROR: no task file $TASKS (run ../run-tasks/make-lyapunov-multiseed-tasks.sh)" >&2; exit 1; }
FILTER=${FILTER:-.}
FORCE=${FORCE:-0}

if ! "$PYTHON" -c "import jitcdde, symengine, numpy" 2>/dev/null; then
    echo "ERROR: '$PYTHON' cannot import jitcdde. Install with: $PYTHON -m pip install -r ../requirements.txt" >&2
    exit 1
fi

mkdir -p ../bin && cd ../bin
LOGS=lyap-multiseed-logs
mkdir -p $LOGS
echo "Running $(grep '^python3 ../lyapunov_multiseed.py' "$TASKS" | grep -c -- "$FILTER") tasks from $TASKS with $NPROC jobs (logs in bin/$LOGS)" >&2
grep "^python3 ../lyapunov_multiseed.py" "$TASKS" | grep -- "$FILTER" | sed -e "s#^python3 #$PYTHON #" -e "s#\$# --verbose#" \
    | LOGS=$LOGS FORCE=$FORCE xargs -d '\n' -I{} -P "$NPROC" bash -c '
        cmd="$1"; name=$(echo "$cmd" | grep -o -- "--prefix=[^ ]*" | cut -d= -f2)
        log="$LOGS/${name}log.txt"
        if [ "$FORCE" != 1 ] && [ -f "$log" ] && tail -1 "$log" | grep -q "^# done"; then echo "skip   $name (already done)"; exit 0; fi
        if $cmd > "$log" 2>&1; then echo "done   $name"; else echo "FAILED $name (see bin/$log)"; fi
    ' _ {}
