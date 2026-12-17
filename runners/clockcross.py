#!/usr/bin/env python3
"""Runner for clockcross.

clockcross elaborates the sources itself and reads the case's SDC. Its
rules map as follows; each finding names a source ("from") and a
destination ("to"), and the suite's locator (docs/locators.md) picks
which one's line is compared.

  CDC-UNSYNC  a crossing with no synchronizer, or one shorter than
              --min-stages; the message reads the same for both. A case
              that raises the depth policy is therefore run twice: a
              finding that appears only under the case's depth is
              CDC-002, on the first stage. Any other is CDC-001 for a
              1-bit crossing and CDC-004 for a wider one (the width is
              the crossing's own "bits"), on the destination.
  CDC-GLITCH  CDC-006 when every source is a top-level port, CDC-003
              otherwise, on the first synchronizer stage. One finding
              names every source; the suite counts CDC-003 once per
              source path, so it is scored once per named source.
  CDC-BUS     separate synchronizers whose outputs are used together.
              On a 1-bit source that is one bit reconverging, CDC-005
              on the source; on a wider source it is an incoherent bus,
              CDC-004 on the destination.
  CDC-RECONV  CDC-005, on the source.
  CDC-FANOUT  CDC-024, on the source.
  CDC-PORT    CDC-011. clockcross names the port, not the capture
              cell the suite pins, so the line is that of the cell
              docs/locators.md names (Case.port_capture_line).
  RDC-CROSS, RDC-NORESET   RDC-009, on the consumer.
  RST-CROSS   RDC-001, on the consumer.
  RST-GLITCH  RDC-004 when a flop feeds the logic, on the reset net.
              Logic of ports alone is RDC-005 or RDC-006 in the suite,
              and clockcross does not say which, so that is unmapped.
  CLK-MUX, CLK-GATE   unmapped: they record that a clock is muxed or
              gated, not that its control can cut a runt pulse (CDC-010)
              or that declared clocks combine (CDC-023).
  CDC-QUALIFIED, RST-UNSYNC   informational; unmapped.

No attribute family is documented as honored.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

NAME = "clockcross"
MAPPED = {"CDC-001", "CDC-002", "CDC-003", "CDC-004", "CDC-005", "CDC-006",
          "CDC-011", "CDC-024", "RDC-001", "RDC-004", "RDC-009"}
HONORS = set()
PARAMS = {"sync_depth"}
SEVERITY = {"error": "error", "warning": "warning", "info": "note"}
LINE = re.compile(r":(\d+)$")


def version(cmd):
    r = common.subprocess_run(cmd + ["--version"])
    return r.stdout.strip() if r and r.returncode == 0 else None


def line(loc):
    m = LINE.search(loc or "")
    return int(m.group(1)) if m else None


def names(field):
    return [n.strip() for n in (field or "").split(",") if n.strip()]


def width(case, name):
    net = case.netlist()["modules"][case.top]["netnames"].get(name)
    return len(net["bits"]) if net else 1


def suite_rule(case, f, bits, ports, policy_only):
    rule = f["rule"]
    src, dst = line(f["from_location"]), line(f["to_location"])
    if rule == "CDC-UNSYNC":
        if f["id"] in policy_only:
            return "CDC-002", dst
        return ("CDC-004" if bits > 1 else "CDC-001"), dst
    if rule == "CDC-GLITCH":
        srcs = names(f["from"])
        if srcs and all(s in ports for s in srcs):
            return [("CDC-006", dst)]
        return [("CDC-003", dst)] * max(len(srcs), 1)
    if rule == "CDC-BUS":
        return ("CDC-004", dst) if width(case, f["from"]) > 1 else ("CDC-005", src)
    if rule == "CDC-RECONV":
        return "CDC-005", src
    if rule == "CDC-FANOUT":
        return "CDC-024", src
    if rule == "CDC-PORT":
        return "CDC-011", case.port_capture_line(f["from"])
    if rule in ("RDC-CROSS", "RDC-NORESET"):
        return "RDC-009", dst
    if rule == "RST-CROSS":
        return "RDC-001", dst
    if rule == "RST-GLITCH":
        srcs = names(f["from"])
        if any(s not in ports for s in srcs):
            return "RDC-004", dst
    return None, dst


def check(case, cmd, depth):
    r = common.subprocess_run(cmd + [str(case.design), "--top", case.top,
                                     "--sdc", str(case.sdc), "-f", "json",
                                     "--min-stages", str(depth)])
    if r is None:
        return "timed out"
    if r.returncode not in (0, 1):
        return f"exit {r.returncode}: {r.stderr.strip()[-200:]}"
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError as e:
        return f"bad JSON: {e}"


def run(case, cmd):
    depth = case.params.get("sync_depth", 2)
    doc = check(case, cmd, depth)
    if isinstance(doc, str):
        return doc
    policy_only = set()
    if depth > 2:
        base = check(case, cmd, 2)
        if isinstance(base, str):
            return base
        policy_only = ({f["id"] for f in doc.get("findings", [])}
                       - {f["id"] for f in base.get("findings", [])})
    ports = set(case.netlist()["modules"][case.top]["ports"])
    bits = {(c["from"], c["to"]): c.get("bits", 1) for c in doc.get("crossings", [])}
    out = []
    for f in doc.get("findings", []):
        got = suite_rule(case, f, bits.get((f["from"], f["to"]), 1), ports,
                         policy_only)
        kind = "port" if f["to"] in ports else ""
        for rule, ln in got if isinstance(got, list) else [got]:
            out.append(common.Finding(rule, f["rule"], ln, f["to"] or "", kind,
                                      SEVERITY.get(f["severity"], "error")))
    return out


if __name__ == "__main__":
    common.main(sys.modules[__name__])
