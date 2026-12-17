#!/usr/bin/env python3
"""Runner for Open Formal CDC (github.com/shchuchkin-pkims/open-formal-cdc).

Open Formal CDC carries its own harness for this suite,
tests/external/crt.py, pinned to v0.1.0. That harness owns the rule
mapping and the environment it gives the tool: it builds each netlist
with yosys-slang, takes clocks and typed inputs from the case's SDC,
treats input ports named like a reset (or driving a reset pin) as
resets held only at start, and with --formal proves the bus and
mux-enable crossings it selects. Its mapping, in its own words:

  CDC-001  single-bit crossing without a synchronizer
  CDC-004  multi-bit crossing without coherence
  CDC-003  logic before a synchronizer, flop sources
  CDC-006  logic before a synchronizer, port sources
  CDC-012  gated bus whose data is not held stable (needs --formal)
  CDC-024  one source feeding several synchronizers
  CDC-005  synchronizers of one source reconverging
  CDC-017  transparent latch on a crossing path

Its own score ignores the rules it leaves unmapped. This runner scores
the same observations under this suite's contract instead, where a case
that expects an unmapped rule is unsupported and every case counts.
The checker command is the harness's export: the cases.jsonl written by

  python tests/external/crt.py --formal --export-dir DIR

Each line's "observed" list (rule, line, name) is that case's findings,
a name of the form "source->destination";
the harness gives no severity, so each is an error, the severity every
mapped rule carries in this suite. No attribute family is honored.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

NAME = "Open Formal CDC"
MAPPED = {"CDC-001", "CDC-003", "CDC-004", "CDC-005", "CDC-006", "CDC-012",
          "CDC-017", "CDC-024"}
HONORS = set()
_EXPORT = {}


def load(path):
    if not _EXPORT:
        for line in Path(path).read_text().splitlines():
            if line.strip():
                rec = json.loads(line)
                _EXPORT[rec["case_id"]] = rec
    return _EXPORT


def version(cmd):
    """The commit of the checkout that wrote the export, found from the
    Yosys log path each record carries (<checkout>/build/crt/<id>/)."""
    rec = next(iter(load(cmd[0]).values()), {})
    log = (rec.get("build") or {}).get("yosys_log")
    if not log:
        return None
    r = common.subprocess_run(["git", "-C", str(Path(log).parents[3]), "log",
                               "-1", "--format=%h %cs"])
    return f"open-formal-cdc {r.stdout.strip()}" if r and r.returncode == 0 else None


def run(case, cmd):
    rec = load(cmd[0]).get(case.id)
    if rec is None:
        return "not in the export"
    build = rec.get("build") or {}
    if build.get("returncode") != 0 or not build.get("netlist_exists"):
        return f"netlist build failed (exit {build.get('returncode')})"
    if (rec.get("formal") or {}).get("error"):
        return f"formal run failed: {rec['formal']['error'][:200]}"
    ports = set(case.netlist()["modules"][case.top]["ports"])
    out = []
    for o in rec.get("observed", []):
        # A crossing is named "source->destination"; a destination that
        # is a top-level port is the boundary crossing the suite pins by
        # port name.
        name = o.get("name") or ""
        kind = "port" if name.split("->")[-1] in ports else ""
        out.append(common.Finding(o["rule"], o["rule"], o["line"], name, kind,
                                  "error"))
    return out


if __name__ == "__main__":
    common.main(sys.modules[__name__])
