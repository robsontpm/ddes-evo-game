#!/bin/bash
# Runs all the Lyapunov exponent computations from ../run-tasks/lyapunov-tasks.sh
# in parallel (from ../bin, like run-biffdiag.sh). Results go to ../bin/<wd>/*lyap.dat
#
# Environment variables:
#   NPROC  - number of parallel jobs (default: 10)
#   PYTHON - python interpreter with the requirements installed (default: python3)
#   TASKS  - task file (default: ../run-tasks/lyapunov-tasks.sh); generate other lists with
#            ../run-tasks/make-lyapunov-tasks.sh (e.g. a finer grid, or a quick smoke test)
#   FILTER - only run the tasks that match this grep pattern, e.g. FILTER=D3_a_4
#
# Examples:
#   bash run-lyapunov.sh
#   NPROC=16 FILTER=case2-3 bash run-lyapunov.sh
# TASKS is relative to the directory you call this script from
[ -n "$TASKS" ] && TASKS=$(realpath "$TASKS")
cd "$(dirname "$0")"
NPROC=${NPROC:-10}
PYTHON=${PYTHON:-python3}
TASKS=${TASKS:-$(realpath ../run-tasks/lyapunov-tasks.sh)}
[ -f "$TASKS" ] || { echo "ERROR: no task file $TASKS" >&2; exit 1; }
FILTER=${FILTER:-.}

if ! "$PYTHON" -c "import jitcdde, symengine, numpy" 2>/dev/null; then
    echo "ERROR: '$PYTHON' cannot import jitcdde. Install with: $PYTHON -m pip install -r ../requirements.txt" >&2
    exit 1
fi

mkdir -p ../bin && cd ../bin
mkdir -p lyap-logs
echo "Running $(grep '^python3 ../lyapunov.py' "$TASKS" | grep -c -- "$FILTER") tasks from $TASKS with $NPROC jobs (logs in bin/lyap-logs)" >&2
grep "^python3 ../lyapunov.py" "$TASKS" | grep -- "$FILTER" | sed -e "s#^python3 #$PYTHON #" -e "s#\$# --verbose#" \
    | xargs -d '\n' -I{} -P "$NPROC" bash -c '
        cmd="$1"; name=$(echo "$cmd" | grep -o -- "--prefix=[^ ]*" | cut -d= -f2)
        if $cmd > "lyap-logs/${name}log.txt" 2>&1; then echo "done   $name"; else echo "FAILED $name (see bin/lyap-logs/${name}log.txt)"; fi
    ' _ {}
