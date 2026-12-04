# VCST-NG

VUnit and cocotb smashed together (next generation)

VCST runs [cocotb](https://www.cocotb.org) or [VUnit](https://vunit.github.io) testbenches from a
VUnit run script. This provides the flexibility to write a testbench in VHDL or Python while
utilizing the VUnit runner framework to select, run and report on tests.

A cocotb test module needs one extra line to be used with VCST, see Writing tests below; otherwise
it is a normal cocotb module. Existing VUnit VHDL/Verilog testbenches are unchanged.

This is a maintained fork of https://github.com/jwprice100/vcst, published on PyPI as `vcst-ng`. The
Python package is still imported as `vcst`, so existing run scripts work unchanged. See
[CHANGELOG.md](https://github.com/joshrsmith/vcst/blob/main/CHANGELOG.md) for documented changes.

## Installation

VCST needs Python 3.9 or later, and one of the simulators listed under Compatibility. Install it in
a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install vcst-ng
```

- You can choose cocotb and VUnit dependencies at install time if you wish. For example, to use
  another cocotb version, `pip install vcst-ng "cocotb==1.9.*"`; the cocotb test modules must be
  written for the cocotb version installed.
- If an older `vcst` installed from the GitHub repository is in the environment, uninstall it first
  (`pip uninstall vcst`): both install the `vcst` package, so they can't be installed together.
- pip installs cocotb from a prebuilt wheel on the usual platforms. If cocotb needs to be built from
  source, it needs a C++ compiler and the Python development files (e.g. `python3-devel` on RHEL or
  `python3-dev` on Debian and Ubuntu).

## Compatibility

VCST supports VUnit 4.7.1 and VUnit 5 (prerelease), and cocotb 1.8, 1.9, 2.0 and 2.1. Any of these
VUnit versions can be combined with any of these cocotb versions. However, not every combination of
Python, VUnit, cocotb, and simulator is supported. Testbench specifics required by different
versions of cocotb or VUnit must be handled by the user.

### Simulators

| Simulator       | Status         | Notes                                                                                              |
| --------------- | -------------- | -------------------------------------------------------------------------------------------------- |
| GHDL            | Tested in CI   | GHDL's VPI support is limited, so cocotb can't use everything with it                              |
| NVC             | Tested in CI   | Needs cocotb 1.9 or later                                                                          |
| Riviera-PRO     | Tested by hand | Full `tests/run_matrix.py` run with Riviera-PRO 2026.04, all passed                                |
| ModelSim/Questa | Tested by hand | Full `tests/run_matrix.py` run with Questa Altera Starter FPGA Edition 2025.2 on Linux, all passed |

- VCST doesn't support all simulators that VUnit supports, such as Active-HDL.
- VUnit doesn't support Icarus Verilog or Verilator, so VCST can't either. Contributions for more
  simulators are welcome.
- VCST loads cocotb's interface for the language of the top level: VPI for a Verilog top level, and
  for a VHDL top level VHPI (NVC, Riviera-PRO), FLI (ModelSim/Questa) or VPI (GHDL). It doesn't load
  the other language's interface, so in a mixed-language design cocotb may not reach the parts
  written in the other language.
- ModelSim/Questa was tested with that edition and version on Linux only; reports about others, and
  about Windows, are welcome.

### Known Issues

- VUnit and cocotb keep changing, and VCST relies on some of their internals. Future changes to
  VUnit or cocotb may break VCST; if VCST doesn't work with the installed versions of VUnit or
  cocotb, try installing an older one.
- With cocotb 2, Questa crashes if it quits before a test ran
  ([cocotb#5777](https://github.com/cocotb/cocotb/issues/5777)), so VCST doesn't load cocotb for
  `--elaborate`, with any version of cocotb: `--elaborate` doesn't check that cocotb loads.
- If the simulation kernel of a simulator that VUnit reuses for several tests (its default) dies,
  for example because of a crash in a library loaded into it, Questa doesn't answer VUnit any more
  and the run hangs instead of reporting a failure. If a run stops making progress, run it with
  `--unique-sim`, which starts a simulator for every test, and look at the output of the test that
  was running.
- When using the GUI, a `vunit_restart` does not work with ModelSim/Questa when using cocotb
  ([cocotb#284](https://github.com/cocotb/cocotb/issues/284)). The workaround is to close the GUI
  and run the test again instead.

## Writing Tests

A VCST run script is a VUnit run script that creates a `VCST` object instead of a `VUnit` object.
Libraries, source files, test benches and configurations are added the same way as with a `VUnit`
object.

```python
from vcst import VCST

ui = VCST.from_argv()
```

Like VUnit before version 5, VCST adds VUnit's VHDL builtins by default. Pass
`compile_builtins=False` to `from_argv` or `from_args` to leave them out, for example in order to
call `ui.add_vhdl_builtins()` with arguments of your own.

A cocotb test module tells VCST which design it tests by calling `set_top_level` from `vcst.utils`
with three arguments:

1. `top_level` - the top level entity or module that the module tests.
2. `top_level_type` - `"entity"` for VHDL, `"module"` for Verilog.
3. `top_level_library` - the name of the library the top level is compiled into.

For example:

```python
import cocotb
from vcst.utils import set_top_level
from cocotb.triggers import RisingEdge
from cocotb.clock import Clock


@cocotb.test()
async def reset_test(dut):
    Clock(dut.clock, 4, unit="ns").start()

    await RisingEdge(dut.clock)
    dut.reset.value = 1
    dut.enable.value = 0
    await RisingEdge(dut.clock)
    dut.reset.value = 0
    await RisingEdge(dut.clock)

    assert dut.counter_value.value == 0, "Counter value did not reset to 0."


set_top_level("counter", "entity", "lib")  # This is different than a normal cocotb testbench
```

Then add the cocotb module to the run script with `add_cocotb_testbench`, giving the path of the
module without `.py`. It returns a test bench, to which configurations can be added as to any VUnit
test bench:

```python
from pathlib import Path

from vcst import VCST

root = Path(__file__).parent

ui = VCST.from_argv()
lib = ui.add_library("lib")
lib.add_source_files(root / "hdl" / "*.vhd")

adder_tb = ui.add_cocotb_testbench(root / "test_adder")
adder_tb.add_config(name="data_width_8", generics={"DATA_WIDTH": 8})
adder_tb.add_config(name="data_width_16", generics={"DATA_WIDTH": 16})

ui.main()
```

## Running Tests

Run a VCST-enabled `run.py` script like any VUnit run script, e.g. `python run.py -p 4`, or
`python run.py --list` to see the tests.
[tests/vhdl/cocotb_examples](https://github.com/joshrsmith/vcst/blob/main/tests/vhdl/cocotb_examples)
is a complete example.

Each test in a cocotb module becomes a VUnit test, including tests generated by
`@cocotb.parametrize` and tests imported from other modules. Each cocotb test runs in a simulation
of its own.

**Rules**

- Test names must be unique within a module. cocotb 2 allows duplicates; VCST refuses them.
- A top level can have only one cocotb module.
- `run_all_in_same_sim` is ignored, with a warning.

**Selecting and skipping tests**

- Use `@vcst.test(attributes=[".my_attribute"])` instead of `@cocotb.test()` to give a test VUnit
  attributes, for `--with-attributes` and `--without-attributes`.
- A test marked `skip=True` only runs when named in full on the command line, e.g.
  `python run.py lib.my_dut.my_test` (plus the configuration, if any). Wildcards and `--list` leave
  it out. VCST lists the skipped tests after VUnit's summary and adds them to the `--xunit-xml`
  report.
- A test that skips itself while running (e.g. `pytest.skip()` with cocotb 2.1) counts as passed, as
  VUnit only knows passed and failed.

**Seeds (VUnit 5)**

- VUnit's seed for a test is also its cocotb random seed, so `--seed` and `--seed repeat` work.
  `COCOTB_RANDOM_SEED` (`RANDOM_SEED` with cocotb 1.x) overrides it.

**Simulator specifics**

- ModelSim/Questa and Riviera-PRO load the design with access to all its signals
  (`-voptargs=-access=rw+/.` and `+access +w -O2`), so cocotb can reach internal signals. This
  limits optimization and can slow down large designs.
- Riviera-PRO generics: those of a VHDL top level are passed as written, so write them in VHDL
  syntax (e.g. `'x"00FF"'`, `"(FOO,BAR)"`); values with spaces are quoted. Lists and tuples become
  aggregates: `["FOO", "BAR"]` becomes `(FOO,BAR)`. Strings for a Verilog top level are quoted.
- With cocotb 2, a test that ends at time zero makes cocotb quit ModelSim/Questa. Its outcome is
  still reported, and VUnit starts a new simulator for the next test.

### Running only the Tests that Changed

With VUnit 5, `--changed` runs only the tests that depend on changes since they last ran. VUnit only
considers HDL files, so VCST extends this behavior and adds the Python files of a cocotb test
including the file of its cocotb module, and the files your cocotb modules import. That includes
packages installed in editable mode (`pip install -e`). If you edit a cocotb module, only its own
tests rerun. If you edit any other Python file of your project that the run script has loaded, such
as a helper module or a model, the tests of all cocotb modules rerun, as VCST can't tell which of
them import it. Files in the standard library and in site-packages don't count, so after updating an
installed package, run the tests without `--changed`.

VCST can't see a Python file that is only imported while a test runs, or by a package that isn't
loaded when the run script runs. To have it considered, import it in the run script. Data files that
tests read aren't known either. As in VUnit, a test that failed isn't run again by `--changed`
unless something it depends on changed.

### Coverage of the Python Tests

`COCOTB_USER_COVERAGE=1` (`COVERAGE=1` with cocotb 1.x) makes cocotb measure the Python code of the
tests with [`coverage.py`](https://coverage.readthedocs.io).

Here is some guidance on getting coverage with cocotb:

- Set `parallel = True`. By default every simulator writes its data to `.coverage` in its working
  directory, which is the same for all of them, so simulations running in parallel (`-p`) overwrite
  each other's data, leaving the report incomplete. With this option each simulation writes a file
  of its own (the `data_file` name with a unique suffix), and `coverage combine` merges them into
  `data_file` afterwards.
- Use absolute paths, for `data_file` and for `COVERAGE_RCFILE`. Some simulators don't run in the
  directory you start run.py from but in VUnit's output directory, and `coverage.py` resolves
  relative paths against the working directory of the process it runs in, which with cocotb is the
  simulator.
- Riviera-PRO: Riviera-PRO loads its own, older SQLite into the simulator, and `coverage.py` (7.3.2
  and later, on Python 3.12 and later) then fails to save its data with
  `SystemError: <method 'setconfig' of 'sqlite3.Connection' objects> returned NULL without setting an exception`.
  VCST works around this.
- Run `coverage erase` before the tests. cocotb 2.1 adds to the previous run's data otherwise, and
  with Riviera-PRO it fails reading it.

Example setup:

```ini
# coverage.rc
[run]
parallel = True
data_file = /path/to/results/.coverage
```

```bash
export COVERAGE_RCFILE="$PWD/coverage.rc"
coverage erase
COCOTB_USER_COVERAGE=1 python run.py -p 4
coverage combine
coverage report
```

### The Python Debugger

`COCOTB_PDB_ON_EXCEPTION` can't be used under VUnit: VUnit gives the simulator no input, so the
debugger waits forever in the first test that raises an exception and the run hangs. VCST prints a
warning when it is set to a value with which cocotb opens the debugger (with cocotb 2.0 and earlier,
any value, even `0`). To debug a test with it, run the test with cocotb's own Makefiles or runner
instead of VUnit.

## Development

Where a cocotb test module needs different code for cocotb 1.x and 2.x, the tests in this repository
have a cocotb 1.x version (in a `cocotb1` directory) and a cocotb 2.x version (in a `cocotb2`
directory) of it, and the run scripts pick the one matching the installed cocotb, see
`vcst.utils.compat.COCOTB2`. What each suite covers, and how to run them all with every supported
combination of VUnit and cocotb, is described in
[tests/README.md](https://github.com/joshrsmith/vcst/blob/main/tests/README.md).
