# LOG (append only)

## 2026-11-09 - Task "Lyapunov exponents" (TODO.md) - DONE
Branch: claude_fearun_lyapunov_exponents_20261109
- Added lyapunov.py (python3 + JiTCDDE jitcdde_lyap): reads the same --key=value options / --config files
  as the C++ programs; time rescaled so the delay is 1 (gamma = control parameter, compile once);
  same constant ivp and transient (--S) as biffdiag; x removed when trivially constant (vanilla configs).
- run-tasks/make-lyapunov-tasks.sh generates run-tasks/lyapunov-tasks.sh from biffdiag-tasks.sh
  (default step 0.1, STEP=orig for the biffdiag grid); scripts/run-lyapunov.sh, scripts/collect-lyapunov.sh;
  gnuplot/lyap-style.gp, lyap-plot.gp, lyap-D{1,2,3}.gp (style editable without recomputing); README section.
- Validation: at the stable equilibrium of case 2-1 the exponents agree to 4-5 digits with the roots of the
  characteristic equation (gamma = 2, 15, 30.3, 45). Full run (3 x 490 gammas, 1..49.9) took 28 min on 14 cores,
  0 failures. D3: Hopf ~2.4, lambda_1~0 on the periodic branch, chaos (lambda_1>0, lambda_2~0) from ~39.3,
  window ~42, chaos >43 -- consistent with the marked regions. D1, D2: all exponents < 0 (stable equilibria).
Problems / to address:
- JiTCDDE pitfall: passing delays=[1.0] explicitly while f uses t-1 silently zeroes the tangent equations
  (all exponents 0). Fixed by letting JiTCDDE detect the delay (comment in the code).
- The sandbox lacked numpy/jitcdde/pip/gnuplot/python headers/fonts; used a local venv and extracted .debs
  in AGENT_TMP (not part of the repo). On a normal machine: pip install -r requirements.txt + python3-dev + gnuplot.
- D1/D2 never leave the equilibrium in [1, 50] according to the exponents; worth cross-checking with the
  biffdiag output (could not compile the C++ here: no CAPD/capdDDEs in the sandbox).
- The exponents near 0 have errors ~1e-5..1e-4 (err columns); use larger --lyap-T for finer statements.
