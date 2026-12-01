# R. Szczelina, "Bifurcation diagram for evolutionary game system"

This repository contains codes needed to redo the computation of the bifurcation disgrams 
in a work "TODO: put work info here". 

### Requirements:

The program is written in C++ and has been tested under Linux Ubuntu 20.04 with gcc (Ubuntu 9.4.0-1ubuntu1~20.04.2) compiler. 
The program uses the [capdDDEs](https://github.com/robsontpm/capdDDEs) library, which in turn is based on [CAPD](http://capd.ii.uj.edu.pl/),
and all their requirements must be satisfied. The required libraries will be installed when following the intallation instruction.

### Instalation instruction:

- Follow the initalation instructions on the page of [capdDDEs](https://github.com/robsontpm/capdDDEs).
- When the library and its dependencies are installed, please navigate to the directory ``program/results``: ``cd program/results``.
- In this diectory clone the repository: ``git clone https://github.com/robsontpm/capdDDEs.git``.
- enter the directory ``ddes-evo-game``: ``cd ddes-evo-game``.
- compile necessary files: ``make all``.
- after compilation finishes the programs will be in ``bin``.

### Running programs:

You can run programs yourself. The programs has ``--help`` option to show the possible options to modify the run parameters. 

For the convenience of the rreader setup files to generate diagrams from the papaer are stored in ``run-configs/``, the
list of runs to be executed in ``run-configs/``, and utilitary scripts in ``scripts/``. 

In principle it is enough to run two scripts from ``scripts/``:

- ```bash run-biffdiag.sh```
- ```bash run-periodic.sh```

Then two scripts:

- ```bash collect-biffdiag.sh```
- ```bash collect-periodic.sh```

Can be used to aggregate the data into a single image. 

### Output:

All output will be stored inside ``./bin`` directory. 


### Lyapunov exponents (Python + JiTCDDE), requested by reviewers

The Lyapunov exponents along the bifurcation diagrams (the same configurations and γ ranges as in
``run-tasks/biffdiag-tasks.sh``) are computed by ``lyapunov.py`` with the
[JiTCDDE](https://github.com/neurophysik/jitcdde) library, and plotted with gnuplot.

Requirements: python3 (>= 3.9), a C compiler and the python headers (e.g. ``python3-dev``), and
``python3 -m pip install -r requirements.txt`` (preferably in a virtual environment: ``sudo apt-get install virtualenv``,
then in the main directory ``virtualenv venv`` then ``source venv/bin/activate`` then proceed to installing requirements
and running the scripts; your terminal should say ``(venv)`` before the prompt (``(venv) user@computer: ``).

Running (all from ``scripts/``):

- ``bash run-lyapunov.sh`` - computes everything (``NPROC=16`` to set the number of parallel jobs,
  ``PYTHON=path/to/venv/bin/python`` to choose the interpreter, ``FILTER=case2-3`` to run a subset).
  Results: ``bin/<wd>/<case>_a_<range>--lyap.dat``, logs in ``bin/lyap-logs``.
- ``bash collect-lyapunov.sh`` - merges the data into ``bin/<wd>/all-lyap-<case>/all-<case>-lyap.dat``
  and plots ``all-<case>-lyap.png`` (λ_1..λ_n vs γ), ``-zoom.png`` (around 0) and ``-lambda1.png``
  (λ_1 with its error estimate).

The list of computations ``run-tasks/lyapunov-tasks.sh`` is generated from ``biffdiag-tasks.sh`` by
``run-tasks/make-lyapunov-tasks.sh``. By default it uses the step 0.1 in γ (the bifurcation diagrams
use much finer steps); e.g. ``STEP=0.02 bash make-lyapunov-tasks.sh`` gives a finer grid,
``STEP=orig`` the same grid as the bifurcation diagram, and ``EXTRA="--lyap-n=3"`` adds options to all tasks.
A quick smoke test: ``STEP=5 OUT=lyapunov-smoke-tasks.sh bash make-lyapunov-tasks.sh``, then
``TASKS=../run-tasks/lyapunov-smoke-tasks.sh bash run-lyapunov.sh`` (about a minute).

Plot style: edit ``gnuplot/lyap-style.gp`` (terminal, fonts, colours, labels), ``gnuplot/lyap-plot.gp``
(what is plotted) and ``gnuplot/lyap-<case>.gp`` (per case: number of exponents, y-ranges, marked
regions), then rerun ``collect-lyapunov.sh`` (no recomputation needed).

Notes on the method (see also ``python3 lyapunov.py --help``):

- the time is rescaled so that the delay is 1 (γ becomes a parameter and the model is compiled
  only once); the exponents are reported in the original time units,
- for each γ the integration starts from the constant initial function ``--ivp`` (as in ``biffdiag``),
  the transient is the same as in ``biffdiag`` (``--S``), and the exponents are averaged over
  ``max(--lyap-T, --lyap-T-delays * γ)`` time units (default ``max(20000, 2000 γ)``),
- in the configurations without predators the variable x is constant and does not influence
  (q_d, n), so it is removed (it would only add an artificial exponent 0),
- the error ``err_i`` is the standard error of block averages; a periodic orbit should give
  λ_1 ≈ 0 (within the error), a chaotic attractor λ_1 > 0 and λ_2 ≈ 0,
- list options in braces must be quoted in bash, e.g. ``"--lyap-gammas={2,15,30}"``.

#### Lyapunov exponents with several seeds (``lyapunov_multiseed.py``)

The exponents depend slightly on the random initial separation functions (and, in chaotic regimes,
on the trajectory, which the separation functions influence through the adaptive step size).
``lyapunov_multiseed.py`` (same options as ``lyapunov.py``, plus ``--lyap-seeds`` (default 8),
``--lyap-z`` (default 3) and ``--lyap-zero-tol`` (default 1e-4)) repeats the computation for every γ
with different seeds and draws conclusions from the statistics over the runs: the sign of λ_1 and λ_2
is decided from ``mean ± z·se``; ``agree_1 = 0`` marks γ where single runs would contradict the
conclusion. See ``python3 lyapunov_multiseed.py --help`` and its documentation.

Running (all from ``scripts/``; it takes ~8 times longer than the normal run, about 3 hours on 16 cores):

- ``bash ../run-tasks/make-lyapunov-multiseed-tasks.sh`` - generates ``run-tasks/lyapunov-multiseed-tasks.sh``
  (the same γ grid and transients as ``lyapunov-tasks.sh``; ``SEEDS=16``, ``STEP``, ``CHUNK``, ``EXTRA`` as above).
- ``bash run-lyapunov-multiseed.sh`` - computes everything (``NPROC``, ``PYTHON``, ``FILTER`` as above;
  finished tasks are skipped, so an interrupted run can be restarted, ``FORCE=1`` recomputes).
  Results: ``bin/<wd>/<case>_a_<range>--lyap-multiseed.dat`` (statistics) and ``--lyap-seeds.dat``
  (every single run), logs in ``bin/lyap-multiseed-logs``. These names do not interfere with the
  normal run (``collect-lyapunov.sh`` only reads ``*lyap.dat``).
- ``bash collect-lyapunov-multiseed.sh`` - writes to a separate folder ``bin/<wd>/all-lyap-multiseed-<case>/``:
  the merged data ``all-<case>-lyap-multiseed.dat`` and ``all-<case>-lyap-seeds.dat``, a summary
  ``all-<case>-lyap-multiseed-summary.txt`` (γ intervals by conclusion, γ with disagreeing runs) and the plots
  ``all-<case>-lyap-multiseed.png`` (means), ``-zoom.png``, ``-lambda1.png`` (single runs, mean ± z·se,
  disagreements marked) and ``-spread.png`` (standard deviation over the seeds).
  The style is shared with the normal plots (``gnuplot/lyap-style.gp``, ``gnuplot/lyap-<case>.gp``);
  what is plotted is in ``gnuplot/lyap-multiseed-plot.gp``.

# LLM usage declaration

Lyapunov exponents computation file ``lyapunov.py`` was created with the help of Claude Opus 5.5.
Then the quality of this script was assessed by the authors to be correct. Authors take responsibility
of the output from this script and it's critical evaluation. All other program files (the C++ programs)
were created by hand by the authors. 
