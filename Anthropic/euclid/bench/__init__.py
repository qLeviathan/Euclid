"""euclid.bench — the parts every measurement harness kept rewriting.

Four things recurred in every harness in this lab: measuring peak resident
memory, reporting a percentile rather than a mean, running a ladder of rungs
in separate processes so each one's memory is its own, and appending a row to
a results file without losing the rows already there. They are here once.

The chart emitters live beside them because a measurement that cannot be
drawn tends not to get read.
"""
from .harness import rss_mb, pctl, fmt_count, Ladder, load, save_rows, guard_holdout
from .charts import line, bars, shell_ruler, TIP_SCRIPT

__all__ = ["rss_mb", "pctl", "fmt_count", "Ladder", "load", "save_rows",
           "guard_holdout", "line", "bars", "shell_ruler", "TIP_SCRIPT"]
