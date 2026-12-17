#!/usr/bin/env python3
"""Runner for OpenCDC (github.com/Ayoubbelguellaoui/CDC).

OpenCDC parses the sources with slang and reads the case's SDC through
--constraints. Each finding names a source and a destination register;
its own line is the source's. Where the suite's locator
(docs/locators.md) pins the destination, the line is that of the
storage cell driving the named destination in the netlist every runner
shares. Its rules map as follows:

  CDC001  unsynchronized crossing, at error severity: CDC-001 for a
          1-bit crossing, on the destination. On a wider crossing
          OpenCDC reports the bus hazard as CDC002 as well, so its
          CDC001 there is the per-bit view and stays unmapped. At info
          severity it records a verified synchronizer: unmapped.
  CDC002  multi-bit crossing without gray code or handshake: CDC-004,
          on the destination.
  CDC003  reconvergence: CDC-005, on the source.
  CDC006  logic between synchronizer stages: CDC-014, on the
          destination.
  CDC009  register crossing asynchronous reset domains: RDC-009, on the
          destination.
  CDC004, CDC005  a register on a gated or muxed clock: unmapped, they
          do not claim the control can cut a runt pulse (CDC-010).
  CDC011, CDC012  pulse or toggle synchronizer without a 2-flop chain:
          unmapped, the suite's CDC-009 and CDC-013 are about the clock
          ratio, not the chain.
  CDC007, CDC008, CDC010, CDC013  unmapped records.

No attribute family is documented as honored (its synchronizer models
are vendor macros), and no option sets the synchronizer depth the
CDC-002 cases ask for.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

NAME = "OpenCDC"
MAPPED = {"CDC-001", "CDC-004", "CDC-005", "CDC-014", "RDC-009"}
HONORS = set()
SEVERITY = {"error": "error", "warning": "warning", "info": "note"}


def version(cmd):
    r = common.subprocess_run(cmd + ["--version"])
    return r.stdout.strip() if r and r.returncode == 0 else None


def suite_rule(case, f):
    rule, sev = f["rule_id"], f["severity"]
    dst = case.line_of(f.get("dest", ""))
    if rule == "CDC001" and sev != "info" and f.get("bus_width", 1) <= 1:
        return "CDC-001", dst
    if rule == "CDC002":
        return "CDC-004", dst
    if rule == "CDC003":
        return "CDC-005", f.get("line")
    if rule == "CDC006":
        return "CDC-014", dst
    if rule == "CDC009":
        return "RDC-009", dst
    return None, f.get("line")


def run(case, cmd):
    r = common.subprocess_run(cmd + ["check", str(case.design), "--top", case.top,
                                     "--constraints", str(case.sdc),
                                     "--format", "json"])
    if r is None:
        return "timed out"
    try:
        doc = json.loads(r.stdout)
    except json.JSONDecodeError:
        return f"exit {r.returncode}, no JSON: {r.stderr.strip()[-200:]}"
    out = []
    for f in doc.get("findings", []):
        if f.get("waived"):
            continue
        rule, ln = suite_rule(case, f)
        out.append(common.Finding(rule, f["rule_id"], ln, f.get("dest", ""), "",
                                  SEVERITY.get(f["severity"], "error")))
    return out


if __name__ == "__main__":
    common.main(sys.modules[__name__])
