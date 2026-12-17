#!/usr/bin/env python3
"""Runner for the OpenCDC prototype (github.com/aashishniranjanb/OpenCDC).

The prototype reads the Yosys JSON netlist every runner shares and
prints a table of nets whose driving and sampling flops sit on
different clocks. It recognizes no synchronizer and takes no
constraints. It has no JSON output, only its exit status and a table.
On every netlist where it finds a crossing, the last published revision
(6666dac, 2026-03-19) stops with an exception while printing that
table, so the only result it completes is "no crossing". Such a case is
scored as an error carrying the exception; the tool is not repaired
here.

The checker command is the Python interpreter of an environment with
the prototype's requirements installed; --source names its checkout.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

NAME = "OpenCDC prototype"
MAPPED = {"CDC-001"}
HONORS = set()
SOURCE = None


def version(cmd):
    r = common.subprocess_run(["git", "-C", str(SOURCE), "log", "-1",
                               "--format=%h %cs"])
    return f"OpenCDC prototype {r.stdout.strip()}" if r and r.returncode == 0 else None


def run(case, cmd):
    r = common.subprocess_run(cmd + ["-m", "opencdc", str(case.netlist_path())],
                              cwd=SOURCE)
    if r is None:
        return "timed out"
    # An uncaught exception also exits 1, the status it gives a found
    # crossing, so the traceback is what tells the two apart.
    if r.returncode not in (0, 1) or "Traceback" in r.stderr:
        last = (r.stderr.strip().splitlines() or ["no output"])[-1]
        return f"exit {r.returncode}: {last[-200:]}"
    if r.returncode == 1:
        return "reported crossings, which this runner does not read"
    return []

if __name__ == "__main__":
    args = sys.argv[1:]
    if "--source" in args:
        i = args.index("--source")
        SOURCE = Path(args[i + 1]).resolve()
        del args[i:i + 2]
    if SOURCE is None:
        sys.exit("--source <checkout> is required")
    common.main(sys.modules[__name__], args)
