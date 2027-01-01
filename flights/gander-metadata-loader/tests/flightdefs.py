"""Load plain functions out of a marimo flight file without running the notebook.

A marimo cell is a `def _(deps...)` function that returns the names it defines. This executes the cells that define the
requested names, and (first) the cells they depend on, in one shared namespace, so tests can call the real code.
"""
import ast
import re
from pathlib import Path


def load(path, names, extra=None):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    cells = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_"]
    defs = {}  # name -> cell that defines it
    for c in cells:
        for n in c.body:
            if isinstance(n, ast.FunctionDef):
                defs[n.name] = c
            elif isinstance(n, ast.Assign):
                for t in n.targets:
                    for x in ast.walk(t):
                        if isinstance(x, ast.Name):
                            defs[x.id] = c
    ns = {"re": re, **(extra or {})}
    done = set()

    def run(cell):
        if id(cell) in done:
            return
        done.add(id(cell))
        for a in cell.args.args:
            if a.arg not in ns and a.arg in defs:
                run(defs[a.arg])
        body = ast.Module(body=[n for n in cell.body if not isinstance(n, ast.Return)], type_ignores=[])
        exec(compile(body, str(path), "exec"), ns)

    for name in names:
        if name not in ns:
            if name not in defs:
                raise RuntimeError(f"{name} is not defined in {path}")
            run(defs[name])
    return {n: ns[n] for n in names}
