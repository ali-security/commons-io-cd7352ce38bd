# Prints a compact Surefire result summary after the Maven run: one line per
# skip reason naming every skipped test, then the total pass/fail/skip count.
# Python 2/3 compatible (Travis images may default `python` to 2.7).
from __future__ import print_function

import glob
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict

GENERIC = "Assumption failed: assumption is not true"
ASSUME = re.compile(r"\bassume(True|False)\s*\((.*)\);")


def unmet_assumption(classname, method):
    """JUnit prints no reason for a message-less assumeTrue/assumeFalse, so
    quote the message-less assume* calls from the test method's source."""
    src = os.path.join("src", "test", "java", *classname.split(".")) + ".java"
    if not os.path.exists(src):
        return None
    with open(src) as handle:
        lines = handle.read().splitlines()
    found = []
    inside = False
    for line in lines:
        if re.search(r"\bvoid\s+%s\s*\(" % re.escape(method), line):
            inside = True
            continue
        if inside and re.search(r"\bvoid\s+\w+\s*\(", line):
            break
        match = ASSUME.search(line) if inside else None
        if match and not re.search(r',\s*"[^"]*"\s*$', match.group(2)):
            found.append("assume%s(%s)" % (match.group(1), match.group(2).strip()))
    return "; ".join(found) if found else None


total = failures = errors = skipped = 0
reasons = defaultdict(list)
files = sorted(glob.glob("target/surefire-reports/TEST-*.xml"))
for path in files:
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
    for suite in suites:
        total += int(suite.get("tests", 0))
        failures += int(suite.get("failures", 0))
        errors += int(suite.get("errors", 0))
        skipped += int(suite.get("skipped", 0))
        for case in suite.iter("testcase"):
            skip = case.find("skipped")
            if skip is not None:
                msg = (skip.get("message") or skip.text or "no reason given").strip()
                msg = " ".join(msg.split())[:200]
                if msg == GENERIC:
                    cond = unmet_assumption(case.get("classname", ""), case.get("name", ""))
                    if cond:
                        msg = "environment precondition not met on this JVM/OS: %s" % cond
                reasons[msg].append("%s.%s" % (case.get("classname", ""), case.get("name", "")))

print("==== Surefire skipped tests (one line per reason) ====")
for msg in sorted(reasons):
    tests = reasons[msg]
    print("SKIPPED %d test(s), reason: %s :: %s" % (len(tests), msg, ", ".join(tests)))
print(
    "==== Surefire summary: %d report files, tests run=%d, passed=%d, failures=%d, errors=%d, skipped=%d ===="
    % (len(files), total, total - failures - errors - skipped, failures, errors, skipped)
)
if not files or total == 0:
    print("ERROR: no Surefire test results found")
    sys.exit(1)
