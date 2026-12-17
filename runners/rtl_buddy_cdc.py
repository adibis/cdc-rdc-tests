#!/usr/bin/env python3
"""Runner for rtl-buddy-cdc.

rtl-buddy-cdc numbers its rules the way this suite does and documents
each with the same title, so every rule it implements maps to the
suite rule of the same id. It has no CDC-024 to CDC-026 and no RDC-009
to RDC-011. It reads every attribute family the suite uses
(USER_*_ATTRS in its rules.py).

It checks the flattened netlist run.py elaborates, with the case's SDC.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

NAME = "rtl-buddy-cdc"
MAPPED = {f"CDC-{n:03d}" for n in range(1, 24) if n != 7} | \
         {f"RDC-{n:03d}" for n in range(1, 9)}
HONORS = set(common.FAMILIES)
PARAMS = {"sync_depth"}
SEVERITY = {"error": "error", "warning": "warning", "info": "note",
            "note": "note"}


def version(cmd):
    r = common.subprocess_run(cmd + ["version"])
    return r.stdout.split("\n")[0].strip() if r and r.returncode == 0 else None


def settings(case):
    depth = case.params.get("sync_depth")
    return ["--sync-depth", str(depth)] if depth else []


def run(case, cmd):
    r = common.subprocess_run(cmd + ["analyze", "--netlist", str(case.netlist_path()),
                                     "--sdc", str(case.sdc), "--format", "json"]
                             + settings(case))
    if r is None:
        return "timed out"
    try:
        doc = json.loads(r.stdout)
    except json.JSONDecodeError:
        return f"exit {r.returncode}, no JSON: {r.stderr.strip()[-200:]}"
    out = []
    for v in doc.get("violations", []):
        loc = v.get("location") or {}
        rule = v["rule_id"]
        name = v.get("cell_name") or ""
        kind = "port" if name in case.netlist()["modules"][case.top]["ports"] else ""
        out.append(common.Finding(rule if rule in MAPPED else None, rule,
                                  loc.get("start_line"), name, kind,
                                  SEVERITY.get(v.get("severity"), "error")))
    return out


if __name__ == "__main__":
    common.main(sys.modules[__name__])
