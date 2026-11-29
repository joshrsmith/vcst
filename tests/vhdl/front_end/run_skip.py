# Adds a cocotb module with tests marked skip=True, in the default configuration and in another one
import os
from pathlib import Path

from vcst import VCST

root = Path(os.path.abspath(Path(__file__).parent)) / "skip"

ui = VCST.from_argv(compile_builtins=False)
lib = ui.add_library("lib")
lib.add_source_files(root / "*.vhd", vhdl_standard="2008")
test_bench = ui.add_cocotb_testbench(root / "test_skip")
test_bench.add_config(name="other")
ui.main()
