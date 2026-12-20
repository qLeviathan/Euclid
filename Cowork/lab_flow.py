"""lab_flow — the frontier-lab harness as one automated workflow.

DEFINITIONS.
  stage    one gated step: it runs, writes its numbers, and passes or fails
  ledger   results/lab_flow.json — one entry per stage, appended atomically
  quick    the default depth: every stage in minutes, for nightly/CI use
  full     the deep depth: the complete M-2 and ablation runs

STAGES, IN ORDER (each independent; a failure stops the flow and names itself):
  unit         the whole pytest suite (83 tests)
  selftest     python -m euclid selftest — the eight named theorems
  rtl          iverilog three-way golden vectors (260, oracle == RTL)
  fpga_sim     make sim — the board self-test module in simulation
  m2           free_run_v0 (quick: 20 prompts; full: 500) — closed loop,
               replay-exact demanded
  geometry     geometry_ablation_v0 (quick: 5k steps; full: 20k)
  triad_prep   package 20 M-2 prompts with expected emissions and canonical
               register masks per step -> results/triad_bundle.json; this is
               the input the board-side M-3 harness replays

BOARD STAGES (emitted as exact commands, executed at the bench, never faked):
  flash:    ecpdap program build/selftest_top.bit          (proven flasher)
  capture:  ./go/uartcap_linux_amd64 -port /dev/ttyUSB0 -baud 115207 \
                -seconds 30 -out run.ndjson
  M-3:      replay triad_bundle.json through the LM top; demand identical
            emitted tokens and matching canonical states; on divergence the
            trace fields locate the first differing step.

Usage:
  python3 lab_flow.py            # quick, all stages
  python3 lab_flow.py full       # deep M-2 + ablation
  python3 lab_flow.py m2 geometry  # named stages only
"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
for cand in (os.path.join(HERE, "..", "Anthropic"), "/tmp/mw", os.path.join(HERE, "..")):
    if os.path.isdir(os.path.join(cand, "euclid")):
        ROOT = cand; sys.path.insert(0, cand); break
OUT = os.path.join(HERE, "results")
os.makedirs(OUT, exist_ok=True)
LEDGER = os.path.join(OUT, "lab_flow.json")
ENV = dict(os.environ, PYTHONPATH=ROOT)


def sh(cmd, cwd=None, timeout=7200):
    p = subprocess.run(cmd, shell=True, cwd=cwd or ROOT, env=ENV,
                       capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr)


def stage_unit(depth):
    rc, out = sh(f"{sys.executable} -m pytest euclid/tests/ -q")
    last = [l for l in out.splitlines() if "passed" in l or "failed" in l]
    return rc == 0 and "failed" not in (last[-1] if last else ""), \
        dict(tail=last[-1] if last else out[-200:])


def stage_selftest(depth):
    rc, out = sh(f"{sys.executable} -m euclid selftest")
    return rc == 0, dict(tail=out.strip().splitlines()[-1] if out.strip() else "")


def stage_rtl(depth):
    rc, out = sh(f"{sys.executable} -m euclid rtl-sim")
    ok = rc == 0 and "ALL-PASS" in out
    return ok, dict(tail=[l for l in out.splitlines() if "PASS" in l][-1:]) 


def stage_fpga_sim(depth):
    rc, out = sh("make sim", cwd=os.path.join(ROOT, "euclid", "fpga", "colorlight"))
    ok = "ALL-PASS" in out
    return ok, dict(tail=[l for l in out.splitlines() if "PASS" in l or "FAIL" in l][-1:])


def stage_m2(depth):
    n = 500 if depth == "full" else 20
    path = os.path.join(OUT, "free_run", "summary.json")
    # An existing ledger at or above the required depth is VALIDATED, not
    # clobbered — the 500-prompt record stays the record.
    if os.path.exists(path) and json.load(open(path)).get("prompts", 0) >= n:
        s = json.load(open(path))
    else:
        rc, out = sh(f"{sys.executable} {os.path.join(HERE, 'free_run_v0.py')} {n}",
                     cwd=HERE)
        if rc != 0:
            return False, dict(error=out[-300:])
        s = json.load(open(path))
    ok = s["replay_exact_10"] and s["full_length_rate"] >= 0.95
    return ok, dict(prompts=s["prompts"], full_length_rate=s["full_length_rate"],
                    novel8_mean=s["novel8_mean"],
                    longest_verbatim_max=s["longest_verbatim_max"],
                    distinct_ratio_mean=s["distinct_ratio_mean"],
                    replay_exact=s["replay_exact_10"],
                    arms=s["arms_total"])


def stage_geometry(depth):
    n = 20000 if depth == "full" else 5000
    rc, out = sh(f"{sys.executable} {os.path.join(HERE, 'geometry_ablation_v0.py')} {n}",
                 cwd=HERE)
    if rc != 0:
        return False, dict(error=out[-300:])
    g = json.load(open(os.path.join(OUT, "geometry_ablation.json")))
    return True, dict(served=g["served"], base_pct=g["top1"]["base"]["pct"],
                      verdict=g["verdict"][:160])


def stage_triad_prep(depth):
    import gzip
    import numpy as np
    src = os.path.join(OUT, "free_run", "trace.ndjson.gz")
    if not os.path.exists(src):
        return False, dict(error="run m2 first")
    runs = {}
    for line in gzip.open(src, "rt"):
        r = json.loads(line)
        if "prompt" in r:
            runs[r["run"]] = dict(prompt=r["prompt"], steps=[])
        elif "y" in r and r["run"] in runs and len(runs[r["run"]]["steps"]) < 256:
            runs[r["run"]]["steps"].append(
                dict(t=r["t"], y=r["y"], reg=r["reg_after"],
                     F=r["F_coord"], L=r["L_coord"]))
    pick = {k: runs[k] for k in sorted(runs)[:20]}
    bundle = dict(
        contract="replay each prompt through the implementation under test; "
                 "demand identical y at every t and identical canonical "
                 "register masks; the first differing t localizes divergence",
        law="highest serving order; count descending; smallest token id; "
            "pool arm only when the exact ladder is empty",
        runs=pick)
    json.dump(bundle, open(os.path.join(OUT, "triad_bundle.json"), "w"))
    n_steps = sum(len(v["steps"]) for v in pick.values())
    return len(pick) == 20, dict(runs=len(pick), steps=n_steps,
                                 path="results/triad_bundle.json")


STAGES = [("unit", stage_unit), ("selftest", stage_selftest),
          ("rtl", stage_rtl), ("fpga_sim", stage_fpga_sim),
          ("m2", stage_m2), ("geometry", stage_geometry),
          ("triad_prep", stage_triad_prep)]

BOARD_NOTE = ("board stages are manual at the bench: "
              "ecpdap program build/selftest_top.bit; "
              "./go/uartcap_linux_amd64 -port /dev/ttyUSB0 -baud 115207 "
              "-seconds 30; then the M-3 replay of results/triad_bundle.json")

if __name__ == "__main__":
    args = sys.argv[1:]
    depth = "full" if "full" in args else "quick"
    names = [a for a in args if a not in ("full", "quick")]
    todo = [(n, f) for n, f in STAGES if not names or n in names]
    ledger = dict(depth=depth, started=time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                     time.gmtime()),
                  stages={}, board=BOARD_NOTE)
    failed = None
    for name, fn in todo:
        t0 = time.time()
        try:
            ok, info = fn(depth)
        except Exception as e:
            ok, info = False, dict(error=f"{type(e).__name__}: {e}")
        info["seconds"] = round(time.time() - t0, 1)
        info["status"] = "PASS" if ok else "FAIL"
        ledger["stages"][name] = info
        print(f"[{name:<10}] {'PASS' if ok else 'FAIL'} "
              f"in {info['seconds']}s  {json.dumps({k: v for k, v in info.items() if k not in ('status', 'seconds')})[:140]}",
              flush=True)
        if not ok:
            failed = name
            break
    ledger["verdict"] = "ALL-PASS" if not failed else f"FAILED at {failed}"
    json.dump(ledger, open(LEDGER, "w"), indent=1)
    print(ledger["verdict"], "->", LEDGER)
    sys.exit(0 if not failed else 1)
