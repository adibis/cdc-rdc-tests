#!/usr/bin/env python3
"""Runner for cdc-auto-tool (PyPI cdc-auto-tool).

cdc-auto-tool reads one source file with its own parser and takes no
constraints, so clocks come from the always blocks alone and the SDC is
never read. Its default mode rewrites the design to insert
synchronizers; this runner passes -c (report only) and runs it on a
copy of the design all the same.

Each entry of its report's "violations" list is scored; the list
includes crossings that already pass through a synchronizer, for which
it still recommends a bridge.

  violation between two clocks   CDC-001 for one bit, CDC-004 for a
          wider signal. It names only the source signal, so the line is
          that of the first storage cell reading the source directly on
          another clock in the netlist every runner shares
          (Case.capture_line).
  output-port warning   its own "LOW confidence" warning, which
          does not say which clock reads the port: unmapped.

No attribute family is honored and no setting is taken.
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

NAME = "cdc-auto-tool"
MAPPED = {"CDC-001", "CDC-004"}
HONORS = set()


def version(cmd):
    """The tool prints no version; ask the environment it is installed in."""
    tool = shutil.which(cmd[0])
    if tool is None:
        return None
    py = Path(tool).parent / "python"
    r = common.subprocess_run([str(py), "-c", "from importlib.metadata import "
                               "version; print(version('cdc-auto-tool'))"])
    return f"cdc-auto-tool {r.stdout.strip()}" if r and r.returncode == 0 else None


def run(case, cmd):
    work = case.work / "cdc-auto-tool"
    shutil.rmtree(work, ignore_errors=True)
    (work / "html").mkdir(parents=True)
    design = work / case.design.name
    shutil.copy(case.design, design)
    # -o takes the HTML report; the structured one lands in the
    # working directory.
    r = common.subprocess_run(cmd + [design.name, "-c", "-o", "html"], cwd=work)
    if r is None:
        return "timed out"
    report = work / f"{design.stem}_cdc_report.json"
    if r.returncode != 0 or not report.exists():
        return f"exit {r.returncode}: {(r.stderr or r.stdout).strip()[-200:]}"
    doc = json.loads(report.read_text())
    out = []
    for x in doc.get("violations", []):
        if x.get("waived"):
            continue
        name = x.get("signal", "")
        rule = "CDC-004" if x.get("width", 1) > 1 else "CDC-001"
        out.append(common.Finding(rule, x.get("bridge", ""),
                                  case.capture_line(name), name, "", "error"))
    for x in doc.get("output_port_warnings", []):
        out.append(common.Finding(None, "output-port", None, x.get("signal", ""),
                                  "port", "warning"))
    return out

if __name__ == "__main__":
    common.main(sys.modules[__name__])
