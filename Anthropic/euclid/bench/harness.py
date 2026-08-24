"""euclid.bench.harness — running a ladder honestly."""
import json, os, resource, subprocess, sys, time
import numpy as np


def rss_mb() -> int:
    """Peak resident set of THIS process, in MiB. Meaningful only because
    Ladder gives every rung its own process."""
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024


def pctl(xs, p) -> float:
    """The p-th percentile. Harnesses report p50 and p99 rather than a mean
    because the mean of a backoff ladder hides the backoff."""
    a = np.sort(np.asarray(xs, dtype=np.float64))
    if not len(a):
        return float("nan")
    return float(a[min(len(a) - 1, int(round(p / 100.0 * (len(a) - 1))))])


def fmt_count(n) -> str:
    """Three significant figures with a magnitude suffix."""
    n = float(n)
    for div, suf in ((1e18, "E"), (1e15, "P"), (1e12, "T"),
                     (1e9, "B"), (1e6, "M"), (1e3, "k")):
        if abs(n) >= div:
            v = n / div
            s = f"{v:.0f}" if v >= 100 else (f"{v:.1f}" if v >= 10 else f"{v:.2f}")
            if "." in s:
                s = s.rstrip("0").rstrip(".")
            return s + suf
    return f"{n:g}"


def guard_holdout(n_train: int, n_total: int, n_held: int):
    """The one assertion that must run on every rung of every ladder.

    A held-out window is only held out if training stops before it. One rung
    in this lab reached its own evaluation text and scored 67.9% top-1 where
    its neighbours scored 19.9%; the number was the giveaway, but the guard is
    what makes the mistake impossible rather than merely visible."""
    if n_train + n_held > n_total:
        raise AssertionError(
            f"held-out overlap: training {n_train:,} + held {n_held:,} "
            f"exceeds corpus {n_total:,}")


def load(path, default=None):
    try:
        return json.load(open(path))
    except Exception:
        return default if default is not None else {}


def save_rows(path, rows, **meta):
    """Write rows plus metadata, keeping the file valid after every rung so an
    interrupted ladder still yields everything it finished."""
    tmp = path + ".part"
    json.dump(dict(rows=rows, **meta), open(tmp, "w"), indent=1)
    os.replace(tmp, path)


class Ladder:
    """Run rungs as separate processes; collect one JSON line from each.

    The worker is the same file, invoked with its arguments — so a harness is
    one file that is both driver and worker, and a rung's peak memory is not
    contaminated by the rungs before it."""

    def __init__(self, script, out_path, key="N", timeout=14400, meta=None):
        self.script, self.out, self.key = script, out_path, key
        self.timeout, self.meta = timeout, meta or {}
        self.rows = load(out_path, {}).get("rows", [])

    def done(self, value):
        return any(r.get(self.key) == value for r in self.rows)

    def run(self, values, on_row=None):
        for v in values:
            if self.done(v):
                continue
            t0 = time.time()
            p = subprocess.run([sys.executable, self.script, str(v)],
                               capture_output=True, text=True, timeout=self.timeout)
            line = [l for l in p.stdout.splitlines() if l.startswith("@@")]
            if not line:
                print(f"rung {v} did not report: {p.stderr.strip()[-400:]}", flush=True)
                break
            row = json.loads(line[0][2:])
            row["wall_s"] = round(time.time() - t0, 1)
            self.rows.append(row)
            save_rows(self.out, self.rows, **self.meta)
            print(json.dumps({k: x for k, x in row.items()
                              if not isinstance(x, dict)}), flush=True)
            if on_row:
                on_row(row)
        return self.rows
