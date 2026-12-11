"""
mutation_smoke.py
-----------------
Hand-written mutation tests for the two safety gates: shared/agent/healing_policy.py
(stops self-healing from turning a real bug green) and shared/guardrails/data_guard.py
(stops bad analyst data from reaching the tests).

Coverage says a line ran. Mutation testing says whether the tests would
notice if that line were wrong. Each mutant below plants one small bug; the
policy's tests must fail ("kill" it). A surviving mutant is a test gap.

First run (December 8, 2026): 12 of 15 killed. The 3 survivors were real gaps
(keyword arguments ignored, status_in not watched, any .raises() counted);
three tests were added and the score is now 15 of 15.

DataGuard (December 11, 2026): 17 of 18 killed on the first run. The survivor
was an equivalent mutant (removing the bool shortcut in parse_bool changes no
behaviour, since str(True) is "True"), so it is left out of the list below.

Runs in a temporary copy of the committed code; your working tree is never
changed. Usage:  python scripts/mutation_smoke.py     (exit 1 if any mutant survives)

Full mutation testing with mutmut across shared/ is planned for Phase D.
"""

from __future__ import annotations

import pathlib
import subprocess
import sys
import tarfile
import tempfile


HEALING_POLICY_MUTANTS = [
 ("assertion failures no longer refused",      'return "assertion" if _ASSERTION_FAILURE.search', 'return "other" if _ASSERTION_FAILURE.search'),
 ("'expected ... got' pattern dropped",        r'AssertionError|\bexpected\b.*\bgot\b', r'AssertionError'),
 ("asserts not counted as expectations",       'found[f"assert {ast.unparse(node.test)}"] += 1', 'pass'),
 ("validator calls not counted",               'found[_call_signature(node)] += 1', 'pass'),
 ("pytest.raises not counted",                 'found[f"pytest.{_call_signature(node)}"] += 1', 'pass'),
 ("call arguments ignored",                    "args = [ast.unparse(a) for a in node.args]", "args = []"),
 ("keyword arguments ignored",                 'args += [f"{k.arg}={ast.unparse(k.value)}" for k in node.keywords]', 'pass'),
 ("set instead of multiset (duplicates lost)", "missing = before - after", "missing = Counter(set(before) - set(after))"),
 ("verdict inverted",                          "return PolicyVerdict(not violations, violations)", "return PolicyVerdict(bool(violations), violations)"),
 ("verdict always allows",                     "return PolicyVerdict(not violations, violations)", "return PolicyVerdict(True, violations)"),
 ("syntax errors in the fix allowed",          'return PolicyVerdict(False, [f"generated fix is not valid Python', 'return PolicyVerdict(True, [f"generated fix is not valid Python'),
 ("markdown fences not unwrapped",             'return match.group(1) if match else (text or "")', 'return text or ""'),
 ("status_in dropped from validator list",     '"status", "status_code", "status_in",', '"status", "status_code",'),
 ("field_equals dropped from validator list",  '"has_field", "field_equals",', '"has_field",'),
 ("pytest.raises check accepts any receiver",  'and ast.unparse(node.func.value) == "pytest":', 'and True:'),
]

DATA_GUARD_MUTANTS = [
 ("required columns never reported missing",  'if col.name not in present and col.required:', 'if False:'),
 ("unexpected columns allowed",               'if name not in known:', 'if False:'),
 ("empty required cell allowed",              'return f"is empty but required.{hint}" if col.required else None', 'return None'),
 ("minimum not enforced",                     'if col.minimum is not None and number < col.minimum:', 'if False:'),
 ("maximum not enforced",                     'if col.maximum is not None and number > col.maximum:', 'if False:'),
 ("minimum off by one (<= instead of <)",     'number < col.minimum:', 'number <= col.minimum:'),
 ("whole-number check removed",               'if col.kind == "int" and number != number.to_integral_value():', 'if False:'),
 ("pattern not enforced",                     'if col.pattern and not re.fullmatch(col.pattern, text):', 'if False:'),
 ("pattern matches a prefix only",            're.fullmatch(col.pattern, text)', 're.match(col.pattern, text)'),
 ("enum not enforced",                        'if col.kind == "enum" and text not in col.choices:', 'if False:'),
 ("bad yes/no accepted",                      'if parse_bool(value) is None:', 'if False:'),
 ("bad date accepted",                        'return f"\'{value}\' is not a date like 2026-11-16.{hint}"', 'return None'),
 ("personal data not flagged",                'if found:', 'if False:'),
 ("duplicate ids allowed",                    'if sid in seen:', 'if False:'),
 ("row rules never run",                      'msg = rule(row)', 'msg = None'),
 ("approval check hidden by cell errors",     'if (cell_errors or missing) and not getattr(rule, "always_run", False):', 'if cell_errors or missing:'),
 ("Excel row number off by one",              'excel_row = index + 2', 'excel_row = index + 1'),
]

SUITES = [
    ("shared/agent/healing_policy.py", ["tests/unit/test_healing_policy.py"], HEALING_POLICY_MUTANTS),
    ("shared/guardrails/data_guard.py",
     ["tests/unit/test_data_guard.py", "tests/unit/test_test_data_agent.py", "tests/unit/test_claude_proposer.py"],
     DATA_GUARD_MUTANTS),
]


def _pytest(root: pathlib.Path, tests, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "pytest", *tests, "-q", "-p", "no:cacheprovider", *extra],
                          cwd=root, capture_output=True, text=True)


def main() -> int:
    failed = False
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        archive = root / "repo.tar"
        subprocess.run(["git", "archive", "HEAD", "-o", str(archive)], check=True)
        with tarfile.open(archive) as tar:
            tar.extractall(root)
        for target_path, tests, mutants in SUITES:
            target = root / target_path
            orig = target.read_text()
            if _pytest(root, tests).returncode != 0:
                print(f"{target_path}: baseline tests fail before any mutation; fix them first.")
                failed = True
                continue
            killed, survived, invalid = [], [], []
            for name, old, new in mutants:
                if orig.count(old) != 1:
                    invalid.append(name)
                    continue
                target.write_text(orig.replace(old, new, 1))
                (killed if _pytest(root, tests, "-x").returncode != 0 else survived).append(name)
            target.write_text(orig)
            print(f"Mutation score for {target_path}: {len(killed)} of {len(mutants) - len(invalid)} killed")
            for s in survived:
                print(f"  SURVIVED: {s}")
            for i in invalid:
                print(f"  did not apply (code changed?): {i}")
            failed = failed or bool(survived or invalid)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
