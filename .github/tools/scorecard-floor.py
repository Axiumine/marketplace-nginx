#!/usr/bin/env python3
"""Hold the OpenSSF Scorecard floor of this repository (ADR-054). Run by the `scorecard-floor` job of gates.yml.

Usage: python3 -I .github/tools/scorecard-floor.py <scorecard JSON report> <floor file>

Exit 0: every check is at or above its floor. Exit 1: a check or the aggregate fell, or a check has no floor line.
Never lower a number to make this pass: a check that fell is a control that broke.
"""
import json
import re
import sys

report_path, floor_path = sys.argv[1], sys.argv[2]

with open(report_path, encoding="utf-8") as handle:
    report = json.load(handle)

floor = {}
floor_aggregate = None
with open(floor_path, encoding="utf-8") as handle:
    for raw_line in handle:
        line = re.sub(r"#.*$", "", raw_line).strip()
        name, _, raw_value = line.partition("=")
        name = name.strip()
        if not name or not raw_value:
            continue
        try:
            value = float(raw_value.strip())
        except ValueError:
            continue
        if name == "aggregate":
            floor_aggregate = value
        else:
            floor[name] = value

checks = report.get("checks") or []
actual = {c["name"]: c["score"] for c in checks}
reasons = {c["name"]: (c.get("reason") or "").split("\n")[0] for c in checks}

fell, rose, unfloored = [], [], []
if floor_aggregate is None:
    fell.append(("aggregate", "none", report["score"], "no aggregate= line in the floor file"))
elif report["score"] < floor_aggregate:
    fell.append(("aggregate", floor_aggregate, report["score"], "weighted score of every scored check"))

for name, want in floor.items():
    if name not in actual:
        fell.append((name, want, "absent", "the scan returned no such check — renamed upstream, or the scan was partial"))
        continue
    got = actual[name]
    # -1 means the check did not apply. Going from a real score to -1 is a regression too: the control did not
    # improve, it stopped being measurable.
    if got < want:
        fell.append((name, want, got, reasons.get(name, "")))
    elif got > want:
        rose.append((name, want, got))

for name, got in actual.items():
    if name not in floor:
        unfloored.append((name, got))

if fell:
    print("\nBelow the floor:\n\n  {:<26}{:<8}{:<8}why".format("check", "floor", "now"))
    for name, want, got, why in fell:
        print("  {:<26}{:<8}{:<8}{}".format(name, want, got, why))
if rose:
    print("\nAbove the floor — raise these in .scorecard-floor to defend the new number:\n")
    for name, want, got in rose:
        print("  {:<26}{} -> {}".format(name, want, got))
if unfloored:
    print("\nScored but not in the floor file — add a line each, or a new check could sit at 0 unnoticed:\n")
    for name, got in sorted(unfloored):
        print("  {:<26}{}".format(name, got))
if not fell:
    print("\n  aggregate {} >= floor {}".format(report["score"], floor_aggregate))
sys.exit(1 if fell or unfloored else 0)
