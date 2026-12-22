"""Zip's standing gestures at the screen wall (stand_wall.gestures) must not rebind `last`, the quaternion sign memory
that key() reads (PR 224). `last = -9` made key() fail with "argument of type 'int' is not iterable" on the first
gesture, which stops any show with Zip at the wall. No Blender needed:
python -m unittest discover -s studio3d -p "test_wall_gestures.py" """
import ast, pathlib, unittest

HERE = pathlib.Path(__file__).resolve().parent


class WallGestures(unittest.TestCase):
    def test_sign_memory_stays_a_dict(self):
        tree = ast.parse((HERE / "stand_wall.py").read_text())
        fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "gestures")
        bound = [n for n in ast.walk(fn) if isinstance(n, ast.Assign)
                 for t in n.targets for x in ([t] + (t.elts if isinstance(t, ast.Tuple) else []))
                 if isinstance(x, ast.Name) and x.id == "last"]
        self.assertTrue(bound, "gestures() keeps its sign memory in `last`")
        for n in bound:
            self.assertIsInstance(n.value, ast.Dict, "`last` is rebound to %s on line %d" % (ast.unparse(n.value), n.lineno))


if __name__ == "__main__":
    unittest.main()
