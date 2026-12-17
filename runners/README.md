# Runners for other checkers

Each runner scores one open-source checker on this suite under the
contract in [docs/method.md](../docs/method.md#writing-a-runner). It
runs the checker on every case, maps the checker's findings to the
suite's rule numbering and locators, and writes a results file in the
shape `run.py --results` writes. The scoring itself is shared, in
`common.py`, so every checker meets the same matcher `run.py` uses.

A runner's module docstring is its rule mapping and supported scope:
which checker rule becomes which suite rule, on which endpoint, and
which findings stay unmapped and why. Read it before reading a score.

## Results

Scored at suite commit `25b6682` (228 cases). Per-case results are in
[`results/`](../results/), one file per checker and mode.

| checker | version | rules mapped | strict | `--ignore-notes` |
|---|---|---|---|---|
| [rtl-buddy-cdc](https://pypi.org/project/rtl-buddy-cdc/) | 0.7.3 | 30 | 142 / 228 | 163 / 228 |
| [Open Formal CDC](https://github.com/shchuchkin-pkims/open-formal-cdc) | `55b4ad9` | 8 | 91 / 228 | 99 / 228 |
| [clockcross](https://pypi.org/project/clockcross/) | 0.1.0 | 11 | 89 / 228 | 98 / 228 |
| [MetaGuard](https://github.com/Haseeb-maverick/metaguard-cdc) | 0.2.0 (`9ce5b8f`) | 11 | 83 / 228 | 90 / 228 |
| [OpenCDC](https://github.com/Ayoubbelguellaoui/CDC) | v1.0.0 (`2dd20e2`) | 5 | 53 / 228 | 60 / 228 |
| [cdc-auto-tool](https://pypi.org/project/cdc-auto-tool/) | 5.0.3 | 2 | 42 / 228 | 48 / 228 |
| [OpenCDC prototype](https://github.com/aashishniranjanb/OpenCDC) | `6666dac` | 1 | 24 / 228 | 30 / 228 |

Most cases a checker does not pass are unsupported, not failed: they
expect a rule the checker has no counterpart for, rest on a waiver
attribute it does not read, or ask for a synchronizer depth it cannot
be set to. The results files give the reason for each. Among the cases
each checker does claim, the share it gets right is the fairer
comparison: in `--ignore-notes` mode, rtl-buddy-cdc passes 163 of 192,
Open Formal CDC 99 of 99, clockcross 98 of 112, MetaGuard 90 of 112,
OpenCDC 60 of 82, cdc-auto-tool 48 of 73. The OpenCDC prototype
stops with an exception on every design where it finds a crossing, so
35 of the 68 cases it claims end in error.

## A defect a checker found

Open Formal CDC proved a counterexample to data stability in
`fx_cdc012_good_handshake`, which the suite called safe. A second
`src_req` while the returning acknowledgement was still high re-raised
the request without loading a payload; the acknowledgement cleared it
again, and the short request it left was still in the destination
synchronizer when the next request loaded a new payload. Under
[unconstrained traffic](../docs/assumptions.md#traffic) the destination
could capture a changing bus. Commit `25b6682` fixes the design, and the
same checker proves all three of its crossings safe.

## Disagreements worth a second look

A failure is evidence about the checker or about the case. These are
the ones where the case deserves the scrutiny.

- **`fx_cdc012_good_ormux_union`.** Five checkers report a bare bus
  into the OR-muxed clock. The suite reports a crossing into a muxed
  receiver only as the CDC-026 leg-pair record, by its contract; the
  checkers report the unsafe leg directly. A difference of contract,
  not of fact.
- **`cdc001_boundary_fire`.** Only Open Formal CDC reports a flop
  leaving through an output port typed to a foreign virtual clock.
- **`cdc004_gray_chain_silent`.** MetaGuard's formal check fails on
  the first change after reset release, which the suite's
  [startup assumption](../docs/assumptions.md#startup) excludes.
- **`fx_cdc017_good_same_domain_latch`.** clockcross and MetaGuard
  treat the latch enable as a clock domain of its own; the suite types
  it to `clk`, so the latch path is in-domain.

## Running them

The shared netlist is elaborated with the Yosys first on `PATH`; these
results used Yosys 0.70+16 from the OSS CAD Suite of 2026-10-14. Each
checker is installed in its own environment and put on `PATH`:

```sh
pip install rtl-buddy-cdc==0.7.3      # rtl-buddy-cdc
pip install clockcross==0.1.0         # clockcross
pip install ./metaguard-cdc           # MetaGuard, from a checkout
pip install cdc-auto-tool==5.0.3      # cdc-auto-tool
# OpenCDC: cmake build of the checkout; the binary is build/src/opencdc
# OpenCDC prototype: pip install -r requirements.txt in its checkout
```

Then, from this directory's parent:

```sh
python3 runners/rtl_buddy_cdc.py --checker rtl-buddy-cdc --results results/rtl-buddy-cdc.strict.json
python3 runners/clockcross.py    --checker clockcross    --results results/clockcross.strict.json
python3 runners/metaguard.py     --checker metaguard     --results results/metaguard.strict.json
python3 runners/opencdc.py       --checker opencdc       --results results/opencdc.strict.json
python3 runners/cdc_auto_tool.py --checker cdc-auto-tool --results results/cdc-auto-tool.strict.json
python3 runners/opencdc_prototype.py --source <checkout> --checker python \
    --results results/opencdc-prototype.strict.json
```

Add `--ignore-notes` for the other mode, and `--case <id>` to run one
case. Open Formal CDC carries its own harness for this suite, pinned
to v0.1.0; it is scored from that harness's export, run at the commit
under test with only the pin moved:

```sh
python3 -c 'import sys; sys.path.insert(0, "tests/external"); import crt; \
  crt.COMMIT = "<suite commit>"; sys.argv[1:] = ["--formal", "--export-dir", "<dir>"]; \
  sys.exit(crt.main())'                    # in the open-formal-cdc checkout
python3 runners/open_formal_cdc.py --checker <dir>/cases.jsonl \
    --results results/open-formal-cdc.strict.json
```

## Writing another

A runner defines `NAME`, `MAPPED` (suite rules it can report),
`HONORS` (attribute families it takes at face value), optionally
`PARAMS` (manifest settings it can pass on), `version(cmd)`, and
`run(case, cmd)`, which returns a list of `common.Finding` or an error
string. A finding whose rule is `None` is the checker's own and stays
out of the comparison; it is kept in the results file as unmapped.
Where a checker names an endpoint without the line the suite pins,
`Case` resolves it in the shared netlist: `line_of`, `capture_line`,
`port_capture_line` and `chain_source_line`.
