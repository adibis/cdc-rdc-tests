#!/usr/bin/env python3
"""Runner for MetaGuard.

MetaGuard elaborates the sources itself and reads the case's SDC. It
runs with --formal, the mode its documentation gives for clearing a
bit-by-bit synchronized bus that a proof shows to be gray coded. Each
finding group names a destination with its line and the sources by
name. Its rules map as follows:

  NO_SYNC            CDC-001 for one bit, CDC-004 for a wider group, on
                     the destination.
  SYNC_STAGES        CDC-002, on the first stage (min_sync_stages is set
                     from the case's sync_depth).
  COMB_BEFORE_SYNC   CDC-006 when every source is a top-level port,
                     CDC-003 otherwise, on the first stage. One group
                     names every source; the suite counts CDC-003 once
                     per source path, so it is scored once per source.
  MULTIBIT_SYNC, GRAY_VIOLATION   CDC-004, on the destination.
  SYNC_DIVERGENCE    CDC-024, on the source (its line is that of the
                     storage cell driving the named source in the
                     netlist every runner shares).
  RECONVERGENCE      CDC-005. MetaGuard names the synchronizer outputs
                     that recombine; the line is that of the flop
                     feeding their chains when they share one
                     (Case.chain_source_line), and none otherwise.
  UNCONSTRAINED_INPUT  CDC-011 at MetaGuard's own severity (info). It
                     names the port; the line is that of the capture
                     cell docs/locators.md names (Case.port_capture_line).
  RESET_DOMAIN_MISMATCH  RDC-001, on the consumer.
  RDC_CROSSING       RDC-009, on the consumer.
  RESET_COMB         RDC-004 when a flop is among its roots, on the
                     consumer. Roots of ports alone are RDC-005 or
                     RDC-006 in the suite, which MetaGuard does not tell
                     apart, so that is unmapped.
  CLOCK_MUX          unmapped: it records flops on a muxed clock, not
                     that the select can cut a runt pulse (CDC-010).
  ASYNC_RESET_UNSYNC unmapped: it fires on any reset port without a
                     synchronizer, while RDC-008 asks for a port that is
                     synchronized in one domain and raw in another.
  SYNC_FANOUT, FIFO_UNSYNC, and the info records   unmapped.

No attribute family is documented as honored.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

NAME = "MetaGuard"
MAPPED = {"CDC-001", "CDC-002", "CDC-003", "CDC-004", "CDC-005", "CDC-006",
          "CDC-011", "CDC-024", "RDC-001", "RDC-004", "RDC-009"}
HONORS = set()
PARAMS = {"sync_depth"}
SEVERITY = {"ERROR": "error", "WARNING": "warning", "INFO": "note"}


def version(cmd):
    r = common.subprocess_run(cmd + ["--version"])
    return r.stdout.strip() if r and r.returncode == 0 else None


def roots(group):
    return [r for m in group.get("members", [])
            for r in (m.get("extra") or {}).get("roots", [])]


def suite_rule(case, g, ports):
    rule, dst, srcs = g["rule"], g.get("line"), g.get("srcs") or []
    if rule == "NO_SYNC":
        return ("CDC-004" if g.get("bits", 1) > 1 else "CDC-001"), dst
    if rule == "SYNC_STAGES":
        return "CDC-002", dst
    if rule == "COMB_BEFORE_SYNC":
        if srcs and all(s in ports for s in srcs):
            return [("CDC-006", dst)]
        return [("CDC-003", dst)] * max(len(srcs), 1)
    if rule in ("MULTIBIT_SYNC", "GRAY_VIOLATION"):
        return "CDC-004", dst
    if rule == "SYNC_DIVERGENCE":
        return "CDC-024", case.line_of(srcs[0]) if srcs else None
    if rule == "RECONVERGENCE":
        heads = {case.chain_source_line(s) for s in srcs}
        return "CDC-005", heads.pop() if len(heads) == 1 else None
    if rule == "UNCONSTRAINED_INPUT":
        return "CDC-011", case.port_capture_line(srcs[0]) if srcs else None
    if rule == "RESET_DOMAIN_MISMATCH":
        return "RDC-001", dst
    if rule == "RDC_CROSSING":
        return "RDC-009", dst
    if rule == "RESET_COMB" and any(r.startswith("flop:") for r in roots(g)):
        return "RDC-004", dst
    return None, dst


def run(case, cmd):
    out_dir = case.work / "metaguard"
    args = [str(case.design), "-t", case.top, "--sdc", str(case.sdc),
            "-o", str(out_dir), "--formal", "--fail-on", "never", "--show-info"]
    if case.params.get("sync_depth"):
        cfg = case.work / "metaguard.yaml"
        cfg.write_text(f"min_sync_stages: {case.params['sync_depth']}\n")
        args += ["-c", str(cfg)]
    r = common.subprocess_run(cmd + ["analyze"] + args)
    if r is None:
        return "timed out"
    report = out_dir / "report.json"
    if r.returncode != 0 or not report.exists():
        return f"exit {r.returncode}: {(r.stderr or r.stdout).strip()[-200:]}"
    doc = json.loads(report.read_text())
    ports = set(case.netlist()["modules"][case.top]["ports"])
    out = []
    for g in doc.get("groups", []):
        if g.get("waived"):
            continue
        got = suite_rule(case, g, ports)
        for rule, ln in got if isinstance(got, list) else [got]:
            out.append(common.Finding(rule, g["rule"], ln, g.get("dst") or "", "",
                                      SEVERITY.get(g["severity"], "error")))
    return out


if __name__ == "__main__":
    common.main(sys.modules[__name__])
