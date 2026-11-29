"""
Tests marked skip=True, which VCST leaves out unless they are named in full on the command line, as cocotb only runs
them when they are selected. VUnit doesn't know about the tests left out, so VCST reports them itself: in a summary
printed after VUnit's, and in VUnit's xunit report.
"""

import re
import xml.etree.ElementTree as ET
from fnmatch import fnmatch

#: The reason given for a test left out, in the summary and the xunit report
SKIP_REASON = "skip=True"


def named_in_full(name, test_patterns):
    """
    Returns whether one of the test patterns given on the command line is the full name of the test, without
    wildcards, which asks for a test marked skip=True to run. VUnit's default pattern, when none is given, is "*".
    Patterns are compared as VUnit compares them, with fnmatch.
    """
    if isinstance(test_patterns, str):
        test_patterns = [test_patterns]
    return any(
        not any(char in pattern for char in "*?[") and fnmatch(name, pattern)
        for pattern in test_patterns
    )


def print_summary(printer, statuses, skipped):
    """
    Prints the summary of the tests left out, after VUnit's summary and in its layout: a line for each test, then the
    numbers of passed, skipped and failed tests of the whole run. statuses maps the names of the tests VUnit ran to
    their status ("passed", "failed" or "skipped", as in VUnit's results), skipped lists the tests left out. printer
    is VUnit's ColorPrinter.
    """
    names = list(statuses) + list(skipped)
    width = max(len(name) for name in names)
    prefix = "==== VCST Summary "
    rule = "=" * (width + 25)
    printer.write(prefix + "=" * max(width + 25 - len(prefix), 0) + "\n")
    for name in skipped:
        printer.write("skip", fg="rgi")
        printer.write(f" {name.ljust(width)} ({SKIP_REASON})\n")
    printer.write(rule + "\n")

    total = len(names)
    n_failed = sum(status == "failed" for status in statuses.values())
    n_skipped = sum(status == "skipped" for status in statuses.values()) + len(skipped)
    printer.write("pass", fg="gi")
    printer.write(f" {total - n_failed - n_skipped} of {total}\n")
    printer.write("skip", fg="rgi")
    printer.write(f" {n_skipped} of {total}\n")
    if n_failed:
        printer.write("fail", fg="ri")
        printer.write(f" {n_failed} of {total}\n")
    printer.write(rule + "\n")


def add_to_xunit(xunit_file, skipped):
    """
    Adds the tests left out to the xunit report written by VUnit, as VUnit writes a skipped test: a testcase with a
    skipped element, named and classed as VUnit names it. Its counts of tests and skipped tests include them. The
    format of the report (--xunit-xml-format) only changes how VUnit writes failures.
    """
    tree = ET.parse(xunit_file)
    root = tree.getroot()
    for name in skipped:
        testcase = ET.SubElement(root, "testcase")
        match = re.search(r"(.+)\.([^.]+)$", name)
        if match:
            testcase.set("classname", match.group(1))
            testcase.set("name", match.group(2))
        else:
            testcase.set("name", name)
        testcase.set("time", "0.0")
        ET.SubElement(testcase, "skipped", message=SKIP_REASON)
    for count in ("tests", "skipped"):
        root.set(count, str(int(root.get(count, "0")) + len(skipped)))
    with open(xunit_file, "wb") as file:
        file.write(ET.tostring(root, encoding="unicode").encode("utf-8"))
