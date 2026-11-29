"""
Tests marked skip=True: VCST finds which tests are marked, leaves them out unless a test pattern names them in full, and
reports them after VUnit's summary, with the numbers of the whole run, and in VUnit's xunit report.
"""

import importlib
import io
import shutil
import sys
import tempfile
import textwrap
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from vunit.color_printer import NO_COLOR_PRINTER

from vcst.utils.compat import COCOTB2, find_cocotb_tests
from vcst.utils.skipped import add_to_xunit, named_in_full, print_summary

MODULE = """
import cocotb

@cocotb.test()
async def runs(dut):
    pass

@cocotb.test(skip=True)
async def left_out(dut):
    pass
"""

PARAMETRIZED_MODULE = """
import cocotb

@cocotb.test(skip=True)
@cocotb.parametrize(value=[1, 2])
async def left_out(dut, value):
    pass
"""


def import_module(test_case, name, source):
    """Writes a module to a new directory and imports it, and removes both when the test is done"""
    directory = Path(tempfile.mkdtemp(prefix="vcst_unit_"))
    test_case.addCleanup(shutil.rmtree, directory, True)
    (directory / f"{name}.py").write_text(textwrap.dedent(source))
    sys.path.insert(0, str(directory))
    test_case.addCleanup(sys.path.remove, str(directory))
    test_case.addCleanup(sys.modules.pop, name, None)
    importlib.invalidate_caches()
    return importlib.import_module(name)


def skip_flags(module):
    """Returns {test name: skip} for the tests VCST finds in the module"""
    return {
        test_name.name: test_name.skip
        for _, test_names in find_cocotb_tests(module)
        for test_name in test_names
    }


class Discovery(unittest.TestCase):
    def test_tests_marked_skip_are_found(self):
        module = import_module(self, "vcst_unit_skip", MODULE)
        self.assertEqual(skip_flags(module), {"runs": False, "left_out": True})

    @unittest.skipUnless(COCOTB2, "cocotb.parametrize is new in cocotb 2")
    def test_parametrized_tests_marked_skip_are_found(self):
        module = import_module(self, "vcst_unit_skip_parametrized", PARAMETRIZED_MODULE)
        flags = skip_flags(module)
        self.assertEqual(len(flags), 2)
        self.assertTrue(all(flags.values()))


class NamedInFull(unittest.TestCase):
    NAME = "lib.tb.cfg.left_out"

    def test_the_full_name_asks_for_the_test(self):
        self.assertTrue(named_in_full(self.NAME, [self.NAME]))
        self.assertTrue(named_in_full(self.NAME, ["lib.other.*", self.NAME]))

    def test_vunits_default_pattern_doesnt(self):
        self.assertFalse(named_in_full(self.NAME, "*"))
        self.assertFalse(named_in_full(self.NAME, ["*"]))

    def test_patterns_with_wildcards_dont(self):
        for pattern in ("lib.tb.*", "lib.tb.cfg.left_ou?", "lib.tb.cfg.left_ou[t]", "*left_out"):
            with self.subTest(pattern=pattern):
                self.assertFalse(named_in_full(self.NAME, [pattern]))

    def test_other_names_dont(self):
        self.assertFalse(named_in_full(self.NAME, ["lib.tb.left_out"]))
        self.assertFalse(named_in_full(self.NAME, ["lib.tb.cfg.left"]))


class Summary(unittest.TestCase):
    def summary(self, statuses, skipped):
        output = io.StringIO()
        stdout = sys.stdout
        sys.stdout = output
        try:
            print_summary(NO_COLOR_PRINTER, statuses, skipped)
        finally:
            sys.stdout = stdout
        return output.getvalue()

    def test_the_tests_left_out_and_the_numbers_of_the_whole_run(self):
        statuses = {"lib.tb.passing": "passed", "lib.tb.failing_test": "failed"}
        self.assertEqual(
            self.summary(statuses, ["lib.tb.left_out", "lib.tb.not_ready"]),
            "==== VCST Summary ==========================\n"
            "skip lib.tb.left_out     (skip=True)\n"
            "skip lib.tb.not_ready    (skip=True)\n"
            "============================================\n"
            "pass 1 of 4\n"
            "skip 2 of 4\n"
            "fail 1 of 4\n"
            "============================================\n",
        )

    def test_tests_vunit_skipped_are_counted_as_skipped(self):
        # VUnit skips the tests left after a failure with --fail-fast
        output = self.summary(
            {"lib.tb.a": "failed", "lib.tb.b": "skipped", "lib.tb.c": "passed"}, ["lib.tb.d"]
        )
        self.assertIn("pass 1 of 4\nskip 2 of 4\nfail 1 of 4\n", output)

    def test_no_fail_line_without_failures(self):
        output = self.summary({"lib.tb.a": "passed"}, ["lib.tb.b"])
        self.assertIn("pass 1 of 2\nskip 1 of 2\n=", output)
        self.assertNotIn("fail", output)

    def test_all_tests_left_out(self):
        self.assertIn("pass 0 of 1\nskip 1 of 1\n", self.summary({}, ["lib.tb.a"]))


class Xunit(unittest.TestCase):
    # As VUnit writes it, with a test that ran and one VUnit skipped
    REPORT = (
        '<testsuite name="testsuite" errors="0" failures="0" skipped="1" tests="2" hostname="host">'
        '<testcase classname="lib.tb" name="passing" time="1.0"><system-out>output</system-out></testcase>'
        '<testcase classname="lib.tb" name="after_failure" time="0.0"><system-out />'
        '<skipped message="Skipped" /></testcase>'
        "</testsuite>"
    )

    def test_the_tests_left_out_are_added_as_skipped(self):
        directory = Path(tempfile.mkdtemp(prefix="vcst_unit_"))
        self.addCleanup(shutil.rmtree, directory, True)
        xunit = directory / "xunit.xml"
        xunit.write_text(self.REPORT)
        add_to_xunit(xunit, ["lib.tb.cfg.left_out", "lib.tb.not_ready"])

        suite = ET.parse(xunit).getroot()
        self.assertEqual((suite.get("tests"), suite.get("skipped")), ("4", "3"))
        self.assertEqual(suite.get("failures"), "0")
        testcases = suite.findall("testcase")
        self.assertEqual(
            [(case.get("classname"), case.get("name")) for case in testcases],
            [
                ("lib.tb", "passing"),
                ("lib.tb", "after_failure"),
                ("lib.tb.cfg", "left_out"),
                ("lib.tb", "not_ready"),
            ],
        )
        for case in testcases[2:]:
            self.assertEqual(case.find("skipped").get("message"), "skip=True")
            self.assertEqual(case.get("time"), "0.0")
        self.assertEqual(testcases[0].find("system-out").text, "output")


if __name__ == "__main__":
    unittest.main()
