# LYAP_LOG - Lyapunov exponents: what was done, what is left, lessons learned

Branch: `claude_fearun_lyapunov_exponents_20261109` (nothing of the work below is committed yet).
Sessions: 2026-11-21 .. 2026-11-22 (the original `lyapunov.py` work is from 2026-11-09, see LOG.md).

## 1. What has been done

### 1.1 Review of `lyapunov.py` (no changes to the file)
- Checked against `biffdiag.cpp` and `setup.h`:
  - right-hand side, D variants a/b/c, guards on A/B/C, default parameters, option names: identical;
    the forcing term uses `G*t` = original time, correct;
  - initial function `ivp + slope*t` on [-gamma, 0] = `ivp + slope*gamma*s` on [-1, 0]: identical;
  - transient (`biffdiag_transient`): identical (`Ssteps` fixed from the config `--gamma`/`--solver-p`,
    step `a/int(10a)` inside the loop).
- **`gamma_grid` is NOT identical to biffdiag** (the "HUMAN CHECKED: same as biffdiag" claim is not literally true):
  biffdiag does `for (a = start; a < end; a += step)` and accumulates rounding errors:
  - biffdiag computes one EXTRA gamma at the range end (e.g. 9.99999999999983 in 1..10, 14.9999999999999 in
    10.01..15, and the end of every 40.01..41 ... 49.01..50 chunk); Python excludes it;
  - `int(10a)` is 1 smaller in biffdiag at ~10% of the points (e.g. a = 2.0999999999999988), so the
    transient length differs slightly there.
  - Practical impact: negligible, but the docstrings should be corrected (TODO).
- The docstring of `LyapunovComputer` ("same as in def. of biffdiag") overstates: only the model, the initial
  function and the transient are shared; the method (JiTCDDE + orthonormalisation vs CAPD Poincare map) differs.
- `x_is_trivial`: `p == 0` alone decouples x from (q_d, n); `b_p = d_p = 0` additionally makes x constant
  (otherwise x adds its own exponent `b_p n - d_p`). Current condition is correct for its purpose.
- Other notes: `D=c` with the default `u=0` fails (`log(0)`); the transient is rounded to a multiple of `dt`;
  unknown options (typos!) are silently ignored unless `--verbose`; the single RNG is shared over the gamma
  grid, so a gamma's result depends on its position in the grid (still bit-reproducible for the same task).

### 1.2 How `_set_initial_function` works (explained, verified in the JiTCDDE source)
- `jitcdde_lyap` integrates the extended state `[basic (dim) | sep_1 (dim) | ... | sep_k (dim)]`,
  total `n = dim*(k+1)`; `k = --lyap-n` really is the number of exponents (`n_lyap`).
- The function sets two Hermite anchors (s = -1, 0): basic part = the (linear) initial function, separation
  parts = seeded random values and derivatives (random cubics on [-1, 0]).
- Local variable `n` in that function clashes with the model variable n (readability TODO).

### 1.3 JiTCDDE documentation check (`AGENT_TMP/jitcdde_lyapunov.html`)
- Documented: "The separation functions are initialised with random data"; weighted averaging of local
  exponents; `adjust_diff` / initial discontinuities.
- NOT documented (only in the code, jitcdde 1.8.3):
  - the layout of the extended state;
  - that anchors with only the basic dimension are accepted and the separation parts are filled by
    `random_direction` (unit vectors, `jitcdde/past.py:40-47`) from an UNSEEDED `np.random.default_rng()`;
  - the `max_step` guard in `set_integration_parameters` when `n_lyap/n > 2` (only a warning).
- Own reasoning (not tested): with only 2 initial anchors the separation functions span at most `4*dim`
  dimensions, so `--lyap-n > 4*dim` would start with linearly dependent separation functions.

### 1.4 `lyapunov_default.py` (new file)
- Copy of `lyapunov.py` where the initial past is given only for the basic components
  (`constant_past(ivp)`, as in the JiTCDDE example; 2 basic anchors for a non-zero slope) and JiTCDDE fills
  the separation functions itself (unseeded -> not reproducible, `--lyap-seed` ignored).
  Output: `<prefix>lyap-default.dat`.
- Differences to the JiTCDDE example kept on purpose: `purge_past()` (one compiled DDE is reused for all
  gammas) and `adjust_diff()` instead of `step_on_discontinuities()`.
- Comparison (5 tasks x 10 gammas: D1 10-10.9, D2 20-20.9, D3 10-10.9, 40-40.9, 43-43.9;
  data in `AGENT_TMP/lyap_default_cmp/`):
  - rerun of `lyapunov.py` reproduces `bin/` bit-identically;
  - original vs default differ as much as default vs default -> the initialisation method does not matter,
    only the randomness does; spread ~1e-5 (equilibria) up to ~2e-3 (chaos, D3 43-43.9);
  - only gamma = 43.2 changed the sign class of lambda_1.
- Conclusion: keep the own seeded initialisation (same result, reproducible).

### 1.5 `lyapunov_multiseed.py` (new file)
- Imports `lyapunov.py` (unchanged), repeats each gamma `--lyap-seeds` times (default 8); run i uses
  `default_rng([lyap_seed, i])` (independent of the gamma grid, each run reproducible).
- Statistics: mean, std, `se = max(std, rms err)/sqrt(m)`; class of lambda_1, lambda_2:
  +1 if `mean > tol + z*se`, -1 if `mean < -(tol + z*se)`, else 0 (`--lyap-z=3`, `--lyap-zero-tol=1e-4`);
  `npos_1`, `nneg_1`, `agree_1` (1 if every single run alone gives the same class).
- Output: `<prefix>lyap-multiseed.dat` (statistics), `<prefix>lyap-seeds.dat` (every run).

### 1.6 Multi-seed pipeline (new files, README section added)
- `run-tasks/make-lyapunov-multiseed-tasks.sh` -> `run-tasks/lyapunov-multiseed-tasks.sh` (294 tasks,
  CHUNK=5; same 1470 gammas/configs/--S as `lyapunov-tasks.sh`, verified by checksum).
- `scripts/run-lyapunov-multiseed.sh` (logs `bin/lyap-multiseed-logs/`, skips finished tasks, `FORCE=1`).
- `scripts/collect-lyapunov-multiseed.sh` -> `bin/<wd>/all-lyap-multiseed-<case>/` (merged data, raw runs,
  `-summary.txt`, plots: means, `-zoom`, `-lambda1` (single runs + mean +- z se + disagreements), `-spread`).
- `gnuplot/lyap-multiseed-plot.gp` (new); `gnuplot/lyap-style.gp`: added line styles 101, 102 (shared style).
- The file names do not interfere with the normal run (`collect-lyapunov.sh` reads only `*lyap.dat`);
  verified: the normal collect still gives 490 gammas per case.
- Smoke-tested in a copy of the repo (`AGENT_TMP/ms_smoke`), then the FULL run into `bin/`:
  1470 gammas x 8 seeds, 0 failures, 16 cores, 42.8 CPU hours (~2.7 h; the logs show more because the
  machine was suspended during the run, see 3. Timing).

### 1.7 Results of the full multi-seed run (compared with the single-run `bin/` data)
- D1, D2: stable equilibrium for all 490 gammas (1 .. 49.9); same conclusion as the single run.
- D3 (see `bin/case2-3-const-ivp-vanilla/all-lyap-multiseed-D3/all-D3-lyap-multiseed-summary.txt`):
  equilibrium up to 2.5; periodic 2.6-39.4; chaos 39.5-40.1; mostly periodic 40.2-42.9 (chaos at 41.2);
  chaos 43-44.2; mixed 44.3-45.7; chaos 45.8-49.6; periodic 49.7-49.9.
- Conclusion differs from the single run at 7/490 gammas:
  - 40.6, 41.3, 45.0: single run undecided (lambda_2 ~ -3e-4 not resolved) -> periodic;
  - 43.2, 45.1: single run undecided -> chaos (8/8 seeds lambda_1 > 0);
  - 41.1: periodic, but 1/8 seeds lambda_1 ~ 1.6e-3 (disagree);
  - 44.3: single run chaos -> undecided (5/8 seeds chaotic, 3/8 lambda_1 ~ 0).
- Disagreeing gammas (agree_1 = 0): 41.1, 41.2, 43.2, 44.1, 44.3, 45.1.
- "lambda_1 = lambda_2 = 0" gammas (41.4-41.7, 42.5, 44.7-44.8, 45.2-45.3, 45.5): mostly periodic orbits
  with weakly negative lambda_2 (~ -1e-4, inside the zero tolerance) -> near bifurcations;
  only 41.4 and 41.6 have lambda_2 really ~ 0 (torus or bifurcation point?).

## 2. What still needs to be done
- [ ] Commit the work (new: `lyapunov_default.py`, `lyapunov_multiseed.py`, multi-seed scripts, gnuplot
      file, README section, this file) - ask the user which branch (AGENTS.md: new branch per task).
- [ ] Update `LOG.md` (append only) and `LASTASK.md` (AGENTS.md rules).
- [ ] Correct the "HUMAN CHECKED: same as biffdiag" docstrings in `lyapunov.py` (`gamma_grid`,
      `LyapunovComputer`) - the user said they will do it themselves.
- [ ] Optionally: make `gamma_grid` reproduce the biffdiag accumulation (extra endpoint, `int(10a)`), or
      document the difference.
- [ ] Optionally: rename the local `n` in `_set_initial_function` (clash with the population n).
- [ ] Investigate the disagreeing gammas (41.1, 41.2, 43.2, 44.1, 44.3, 45.1): coexisting attractors
      (multistability) vs long intermittency. Ideas: time series per seed, longer `--lyap-T`, perturbed
      initial functions, compare with the biffdiag Poincare data around these gammas.
- [ ] Check 41.4 / 41.6 (lambda_1 = lambda_2 = 0): torus (quasi-periodic) or bifurcation point?
- [ ] Consider a smaller `--lyap-zero-tol` or longer runs near bifurcations, where lambda_2 ~ -1e-4 is not resolved.
- [ ] Optionally: test `--lyap-n > 4*dim` with only 2 initial anchors (expected degenerate start).
- [ ] Optionally: `lyapunov_default.py` literally as the JiTCDDE example (`step_on_discontinuities`,
      `past_from_function`) - offered, not requested.
- [ ] Decide what to do with `lyapunov_default.py` (keep as a documented check or remove).

## 3. Lessons learned
- JiTCDDE: do NOT pass `delays=[...]` explicitly if they do not match the symbolic delays exactly - the
  tangent equations silently become 0 (from the 2026-11-09 work).
- JiTCDDE internals that are not documented (layout, random fill, `max_step` guard) must be checked in the
  installed source (`venv/lib/python3.14/site-packages/jitcdde/_jitcdde.py`, `past.py`).
- The default JiTCDDE initialisation is unseeded -> not reproducible; give full-length anchors with own
  seeded random separation functions for reproducibility. The method of initialisation does not change
  the results, only the random draw does.
- The separation functions influence the adaptive step size control, so in chaotic regimes different
  seeds also give different trajectories (and possibly different attractors). The spread over seeds
  therefore measures more than the tangent-space randomness.
- The within-run error `err` (block averages) is fine on average (seed std / err ~ 1 in chaos, < 1
  elsewhere), but it underestimates the uncertainty at individual difficult gammas (e.g. 43.2: 3x).
  Single runs are enough for equilibria and periodic orbits; use several seeds in chaotic regions.
- Equilibria give errors ~1e-14; z-scores there are meaningless (floating point noise).
- biffdiag's floating-point loop `a += step` differs from an integer-indexed grid (extra endpoint, `int(10a)`).
- Bash: options with braces must be quoted (`"--lyap-gammas={10,40}"`), otherwise brace expansion silently
  turns them into separate options (the last one wins).
- gawk: `case` is a reserved word, do not use it as an awk variable name.
- Python's `hash()` of strings is randomised per process - compare sets via sorted dumps + md5sum.
- Smoke-test pipelines in a copy of the repo under `AGENT_TMP/` so that `bin/` is not polluted.
- Sandbox: use `source AGENT_TMP/env.sh` (python3 with jitcdde, gnuplot, headers); `venv/bin/python` is
  not executable here.
- Timing: the full single run is ~5.6 CPU hours; the 8-seed run took 42.8 CPU hours (~2.7 hours on
  16 cores), as estimated. The slowest task was ~68 min (D3 2-2.4), the slowest gamma step 1076 s, so
  CHUNK=5 balances well.
- The times in the logs are WALL-CLOCK (`time.time()`): the machine was suspended for ~6.5 hours during the
  full run, so 17 gamma steps (in 17 tasks running at that moment) show ~23000 s and the max task time
  looks like ~7 hours. Exclude such outliers when estimating run times. The suspend does not affect the results.

## 4. Where things are
- Data: `bin/<wd>/*lyap-multiseed.dat`, `*lyap-seeds.dat`; collected: `bin/<wd>/all-lyap-multiseed-<case>/`.
- Logs: `bin/lyap-multiseed-logs/`.
- Temporary comparisons (not in the repo): `AGENT_TMP/lyap_default_cmp/`, `AGENT_TMP/lyap_multiseed/`
  (`compare.py`, `compare_full.py`), smoke test `AGENT_TMP/ms_smoke/`, full run log `AGENT_TMP/multiseed-fullrun.log`.
