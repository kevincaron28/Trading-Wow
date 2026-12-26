"""Every test in studio3d/ and media/ is really run by goldcandle-checks (it runs each file as `python <file>`).

Found Dec 26: fourteen tests in six files sat below the `if __name__ == "__main__":` block, so they never ran, and two of them
failed; one file had no such block at all, and one plain function sat in a unittest file, which only runs classes."""
import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def is_main(node):
    return (isinstance(node, ast.If) and isinstance(node.test, ast.Compare) and isinstance(node.test.left, ast.Name)
            and node.test.left.id == "__name__")


def problems(source):
    """What would keep a test in this file from running."""
    body = ast.parse(source).body
    mains = [i for i, n in enumerate(body) if is_main(n)]
    tests = [n for n in body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
    cases = [n for n in body if isinstance(n, ast.ClassDef) and any(isinstance(f, ast.FunctionDef) and f.name.startswith("test_") for f in n.body)]
    if not tests and not cases: return []   # a file of plain asserts runs as it is read
    if not mains: return ["no __main__ block, so nothing runs"]
    out = [f"{n.name} is below the __main__ block" for n in body[mains[-1] + 1:] if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    calls = {n.attr for n in ast.walk(body[mains[-1]]) if isinstance(n, ast.Attribute)}
    names = {n.id for n in ast.walk(body[mains[-1]]) if isinstance(n, ast.Name)}
    if tests and "main" in calls and "globals" not in names:
        out += [f"{n.name} is a plain function and unittest.main() runs classes only" for n in tests
                if n.name not in names]
    if cases and "main" not in calls and "TextTestRunner" not in calls: out += [f"{n.name} is never run" for n in cases if n.name not in names]
    return out


class EveryTestRuns(unittest.TestCase):
    def test_no_test_is_left_out(self):
        found = {}
        for folder in ("studio3d", "media"):
            for f in sorted((ROOT / folder).glob("test_*.py")):
                p = problems(f.read_text(encoding="utf-8"))
                if p: found[f"{folder}/{f.name}"] = p
        self.assertEqual(found, {})

    def test_it_sees_each_way_a_test_is_left_out(self):
        main = 'if __name__ == "__main__":\n    unittest.main()\n'
        self.assertEqual(problems("def test_a(): pass\n"), ["no __main__ block, so nothing runs"])
        self.assertTrue(problems("class A(unittest.TestCase):\n    def test_a(self): pass\n" + main + "class B: pass\n"))
        self.assertTrue(problems("def test_a(): pass\n" + main))
        self.assertEqual(problems("class A(unittest.TestCase):\n    def test_a(self): pass\n" + main), [])
        self.assertEqual(problems("assert 1 + 1 == 2\n"), [])


if __name__ == "__main__":
    unittest.main()
