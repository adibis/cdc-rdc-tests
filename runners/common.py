"""Score a checker other than the reference one, the same way for all.

A runner module describes one checker:

    NAME      the checker's name
    MAPPED    the suite rules it reports, as docs/method.md's rule
              mapping states them
    HONORS    the waiver-attribute families it takes at face value
    PARAMS    the manifest params it can set (optional; none by default)
    version(cmd)     the checker's version string, or None
    run(case, cmd)   its findings on one case, or a string saying why
                     it could not be run

Everything else happens here: reading each manifest, deciding whether
the case is in the runner's scope, comparing with run.py's matcher,
and writing the results file docs/method.md asks for. A runner only
translates; it never decides a verdict.
"""
import json
import re
import shlex
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

SUITE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SUITE))
import run  # noqa: E402  (the reference runner's manifest checks and matcher)

# The attribute families docs/attributes.md documents, each with the
# spellings that select it. A case rests on a family when its design
# carries one of them.
FAMILIES = {
    "cdc_sync": ("cdc_sync", "synchronizer", "async_reg"),
    "cdc_static": ("cdc_static", "quasi_static"),
    "cdc_handshake": ("cdc_handshake", "req_ack_handshake"),
    "cdc_gray": ("cdc_gray", "gray_code"),
    "reset_polarity": ("reset_polarity",),
    "reset_sync": ("reset_sync", "reset_synchronizer"),
    "glitchless_clock_mux": ("glitchless_clock_mux", "glitchless_mux",
                             "glitchfree_clock_mux"),
    "scan_en": ("scan_en",),
}
ATTRIBUTE = re.compile(r"\(\*\s*(\w+)")
SRC_LINE = re.compile(r":(\d+)\.")
TIMEOUT = 300


@dataclass
class Finding:
    """One finding, in the checker's terms and in the suite's.

    rule is the suite rule it maps to, or None when the runner maps it
    to none; such findings are listed in the results but never
    compared.
    """
    rule: str | None
    tool_rule: str
    line: int | None
    name: str = ""
    kind: str = ""
    severity: str = "error"


@dataclass
class Case:
    """One case, with its netlist elaborated on first use."""
    manifest: dict
    dir: Path
    work: Path
    _netlist: dict | None = field(default=None, repr=False)

    @property
    def id(self):
        return self.manifest["id"]

    @property
    def top(self):
        return self.manifest["top"]

    @property
    def params(self):
        return self.manifest.get("params", {})

    @property
    def design(self):
        return self.dir / self.manifest["design"]

    @property
    def sdc(self):
        return self.dir / self.manifest["sdc"]

    def netlist_path(self):
        """The flattened netlist run.py checks, written once per case."""
        out = self.work / "net.json"
        if not out.exists():
            err = run.elaborate(self.design, self.top, out)
            if err:
                raise RuntimeError(err)
        return out

    def netlist(self):
        if self._netlist is None:
            self._netlist = json.loads(self.netlist_path().read_text())
        return self._netlist

    def line_of(self, name):
        """Source line of the storage cell that drives signal name.

        For checkers that name an endpoint without a line: the name is
        resolved in the same netlist every other checker is scored on.
        A bit select and a hierarchy prefix are dropped first.
        """
        mod = self.netlist()["modules"][self.top]
        bits = _bits(mod, name)
        if not bits:
            return None
        for cell in mod["cells"].values():
            if (cell["type"].startswith(STORAGE)
                    and bits & set(cell["connections"].get("Q", []))):
                return _cell_line(cell)
        return None

    def capture_line(self, name):
        """Source line of the first storage cell that reads signal name
        directly on a clock other than its driver's, for checkers that
        name only the source of a crossing. Lowest line first, so the
        choice is reproducible."""
        mod = self.netlist()["modules"][self.top]
        bits = _bits(mod, name)
        cells = [c for c in mod["cells"].values() if c["type"].startswith(STORAGE)]
        own = {tuple(c["connections"].get("CLK", c["connections"].get("EN", [])))
               for c in cells if bits & set(c["connections"].get("Q", []))}
        lines = sorted(ln for cell in cells
                       if bits & set(cell["connections"].get("D", []))
                       and tuple(cell["connections"].get(
                           "CLK", cell["connections"].get("EN", []))) not in own
                       and (ln := _cell_line(cell)) is not None)
        return lines[0] if lines else None

    def port_capture_line(self, port):
        """Source line of the name-minimum storage cell whose data or
        synchronous-reset pin input port reaches through combinational
        logic: the cell docs/locators.md pins CDC-011 to, for checkers
        that name only the port."""
        mod = self.netlist()["modules"][self.top]
        reached, todo = set(), set(_bits(mod, port))
        while todo:
            reached |= todo
            new = set()
            for c in mod["cells"].values():
                if c["type"].startswith(STORAGE):
                    continue
                ways = c.get("port_directions", {})
                ins = {b for pin, w in ways.items() if w == "input"
                       for b in c["connections"].get(pin, [])}
                if ins & todo:
                    new |= {b for pin, w in ways.items() if w == "output"
                            for b in c["connections"].get(pin, [])
                            if isinstance(b, int)}
            todo = new - reached
        readers = sorted(n for n, c in mod["cells"].items()
                         if c["type"].startswith(STORAGE)
                         and reached & set(c["connections"].get("D", [])
                                           + c["connections"].get("SRST", [])))
        return _cell_line(mod["cells"][readers[0]]) if readers else None

    def chain_source_line(self, name):
        """Source line of the flop that feeds the synchronizer chain
        ending at signal name: walk back through flops on the chain's
        clock (and buffers) to the first flop on another clock. For
        checkers that name a chain output where the suite pins the
        crossing's source. None when the walk meets logic or a port."""
        mod = self.netlist()["modules"][self.top]
        drivers = {}
        for cell in mod["cells"].values():
            for pin, way in cell.get("port_directions", {}).items():
                if way == "output":
                    for b in cell["connections"].get(pin, []):
                        drivers[b] = cell

        def storage(bits):
            seen = set()
            while bits:
                cell = drivers.get(min(bits, key=str))
                if cell is None or id(cell) in seen:
                    return None
                seen.add(id(cell))
                if cell["type"].startswith(STORAGE):
                    return cell
                if cell["type"] not in PASS:
                    return None
                bits = set(b for b in cell["connections"].get("A", [])
                           if isinstance(b, int))
            return None

        cell = storage(_bits(mod, name))
        clk = cell and cell["connections"].get("CLK")
        for _ in range(16):
            if cell is None:
                return None
            prev = storage(set(b for b in cell["connections"].get("D", [])
                               if isinstance(b, int)))
            if prev is None:
                return None
            if prev["connections"].get("CLK") != clk:
                return _cell_line(prev)
            cell = prev
        return None


PASS = ("$buf", "$pos", "$_BUF_")
STORAGE = ("$dff", "$adff", "$sdff", "$dlatch", "$aldff", "$dffe", "$adffe",
           "$sdffe", "$sdffce", "$dffsr", "$latch")


def _cell_line(cell):
    m = SRC_LINE.search(cell["attributes"].get("src", ""))
    return int(m.group(1)) if m else None


def _bits(mod, name):
    base = re.sub(r"\[\d+\]$", "", name.strip()).split(".")[-1]
    for net, info in mod["netnames"].items():
        if net == base or net.split(".")[-1] == base:
            return set(b for b in info["bits"] if isinstance(b, int))
    return set()


def attribute_families(design_text):
    words = {w.lower() for w in ATTRIBUTE.findall(design_text)}
    return {fam for fam, spellings in FAMILIES.items()
            if words & set(spellings)}


def subprocess_run(cmd, **kw):
    """Run a checker; a hang counts as an error, never as silence."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True,
                              timeout=TIMEOUT, **kw)
    except subprocess.TimeoutExpired:
        return None


def score_case(runner, cmd, manifest_path, ignore_notes):
    m = run.read_manifest(manifest_path)
    if not isinstance(m, dict):
        return run.errored(manifest_path.parent.name, f"bad manifest: {m}")
    bad = run.validate_manifest(m)
    if bad:
        return run.errored(m.get("id", manifest_path.parent.name), bad)
    expected = run.expected_findings(m, ignore_notes)
    design = (manifest_path.parent / m["design"]).read_text()
    why = []
    unhonored = attribute_families(design) - runner.HONORS
    if unhonored:
        why.append(f"rests on attributes it does not honor: {sorted(unhonored)}")
    unmapped = sorted({e["rule"] for e in expected} - runner.MAPPED)
    if unmapped:
        why.append(f"expects rules it leaves unmapped: {unmapped}")
    unset = sorted(set(m.get("params", {})) - getattr(runner, "PARAMS", set()))
    if unset:
        why.append(f"rests on settings it cannot take: {unset}")
    if why:
        return {"id": m["id"], "state": "unsupported", "errors": why,
                "expected": expected}
    with tempfile.TemporaryDirectory() as tmp:
        case = Case(m, manifest_path.parent, Path(tmp))
        try:
            got = runner.run(case, cmd)
        except RuntimeError as e:
            got = str(e)
    if isinstance(got, str):
        return run.errored(m["id"], got)
    if ignore_notes:
        got = [f for f in got if f.severity != "note"]
    mapped = [(f.rule, f.line, f.name, f.kind, f.severity)
              for f in got if f.rule in runner.MAPPED]
    result = run.verdict(m, expected, mapped)
    result["unmapped"] = [{"tool_rule": f.tool_rule, "line": f.line,
                           "name": f.name, "severity": f.severity}
                          for f in got if f.rule not in runner.MAPPED]
    return result


def main(runner, argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=f"Score {runner.NAME} on the suite.")
    ap.add_argument("--checker", required=True,
                    help="the command that runs the checker, as one shell word list")
    ap.add_argument("--cases", default=str(SUITE / "cases"),
                    help="the cases directory to score (default: this checkout's)")
    ap.add_argument("--case", default=None)
    ap.add_argument("--ignore-notes", action="store_true")
    ap.add_argument("--results", default=None)
    args = ap.parse_args(argv)
    cmd = shlex.split(args.checker)
    manifests = sorted(Path(args.cases).rglob("manifest.json"))
    if args.case:
        manifests = [p for p in manifests if p.parent.name == args.case]
    if not manifests:
        sys.exit(f"{runner.NAME}: selection matched no cases")
    results = []
    for mf in manifests:
        r = score_case(runner, cmd, mf, args.ignore_notes)
        results.append(r)
        print(f"{r['state'].upper()} {r['id']}")
        for e in r.get("errors", []):
            print(f"    {e}")
    counts = {s: sum(r["state"] == s for r in results)
              for s in ("pass", "fail", "unsupported", "error")}
    if args.results:
        cases_dir = Path(args.cases).resolve()
        commit = subprocess.run(["git", "-C", str(cases_dir), "rev-parse", "HEAD"],
                                capture_output=True, text=True)
        # Paths local to this machine say nothing to another reader: an
        # absolute program path is kept by name, and the checkout prefix
        # Yosys bakes into cell names is dropped.
        shown = shlex.join(Path(w).name if Path(w).is_absolute() else w
                           for w in cmd)
        doc = {"checker": runner.NAME, "version": runner.version(cmd),
               "command": shown,
               "suite_commit": commit.stdout.strip() if commit.returncode == 0 else None,
               "cases_scored": len(results),
               "mode": "ignore-notes" if args.ignore_notes else "strict",
               "cases_dir": cases_dir.name,
               "scope": {"rules": sorted(runner.MAPPED),
                         "attributes": sorted(runner.HONORS),
                         "params": sorted(getattr(runner, "PARAMS", set()))},
               "counts": counts, "cases": results}
        text = json.dumps(doc, indent=1) + "\n"
        for prefix in {str(cases_dir.parent) + "/", str(SUITE) + "/"}:
            text = text.replace(prefix, "")
        Path(args.results).write_text(text)
    print(f"{counts['pass']} / {len(results)} pass; {counts['fail']} fail, "
          f"{counts['unsupported']} unsupported, {counts['error']} error",
          file=sys.stderr)
