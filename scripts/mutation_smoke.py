"""
mutation_smoke.py
-----------------
Hand-written mutation test for shared/agent/healing_policy.py, the gate that
stops self-healing from turning a real bug green.

Coverage says a line ran. Mutation testing says whether the tests would
notice if that line were wrong. Each mutant below plants one small bug; the
policy's tests must fail ("kill" it). A surviving mutant is a test gap.

First run (December 8, 2026): 12 of 15 killed. The 3 survivors were real gaps
(keyword arguments ignored, status_in not watched, any .raises() counted);
three tests were added and the score is now 15 of 15.

Runs in a temporary copy of the committed code; your working tree is never
changed. Usage:  python scripts/mutation_smoke.py     (exit 1 if any survive)

Full mutation testing with mutmut across shared/ is planned for Phase D.
"""

from __future__ import annotations

import pathlib
import subprocess
import sys
import tarfile
import tempfile

TARGET = "shared/agent/healing_policy.py"
TESTS = "tests/unit/test_healing_policy.py"

M = [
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


def _pytest(root: pathlib.Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "pytest", TESTS, "-q", "-p", "no:cacheprovider", *extra],
                          cwd=root, capture_output=True, text=True)


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        archive = root / "repo.tar"
        subprocess.run(["git", "archive", "HEAD", "-o", str(archive)], check=True)
        with tarfile.open(archive) as tar:
            tar.extractall(root)
        target = root / TARGET
        orig = target.read_text()
        if _pytest(root).returncode != 0:
            print("Baseline tests fail before any mutation; fix them first.")
            return 2
        killed, survived, invalid = [], [], []
        for name, old, new in M:
            if orig.count(old) != 1:
                invalid.append(name)
                continue
            target.write_text(orig.replace(old, new, 1))
            (killed if _pytest(root, "-x").returncode != 0 else survived).append(name)
        target.write_text(orig)
    applied = len(M) - len(invalid)
    print(f"Mutation score for {TARGET}: {len(killed)} of {applied} killed")
    for s in survived:
        print(f"  SURVIVED: {s}")
    for i in invalid:
        print(f"  did not apply (code changed?): {i}")
    return 1 if survived or invalid else 0


if __name__ == "__main__":
    sys.exit(main())
