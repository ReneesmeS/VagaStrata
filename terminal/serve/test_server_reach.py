"""The server uses only a few files of upstream's Control code (docs/DECISIONS.md D-027 and D-028). An upstream commit that brings an import of another one back fails
here: also when the import stands inside a function, and also when its file is not in this tree.

    python -m unittest serve.test_server_reach
"""
import ast
import sys
import tempfile
import unittest
from pathlib import Path

TERMINAL = Path(__file__).resolve().parents[1]
#: The files of terminal/strata_control that the server may reach. The others belong to the installer and the launcher, and we removed them.
USED = {"__init__", "atomic", "childenv", "draft_layer", "gpu_fit", "gpu_roles", "mac_fit", "offline", "paths", "private_files", "procs", "reader_room",
        "replica_profile", "retired", "speed_switches", "sysinfo", "tls", "user_args", "vision_reader", "vram_fit", "winproc"}
#: The packages that the server and these files import: those of terminal/requirements.txt, and jsonschema with referencing, which the server can do without.
PACKAGES = {"PIL", "certifi", "jinja2", "jsonschema", "numpy", "psutil", "referencing", "regex", "truststore"}


def find(name: str) -> Path | None:
    """The file of a module in terminal/ or terminal/tools/."""
    places = [folder / (name.replace(".", "/") + end) for folder in (TERMINAL, TERMINAL / "tools") for end in (".py", "/__init__.py")]
    return next((p for p in places if p.is_file()), None)


def defines(package: Path) -> set[str]:
    """The names that the __init__.py of a package has without a file of their own."""
    names = set()
    for node in ast.walk(ast.parse(package.read_text(encoding="utf-8"))):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.add(node.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names |= {(a.asname or a.name).split(".")[0] for a in node.names}
    return names


def imports(path: Path) -> tuple[set[Path], set[str]]:
    """What a file imports, at any place in it: (the files of terminal/ and terminal/tools/, the modules that are not here, not in Python and not in PACKAGES)."""
    files, missing = set(), set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            wanted = [(a.name, []) for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            package = path.relative_to(TERMINAL).parts[:-node.level] if node.level else ()
            wanted = [(".".join((*package, *([node.module] if node.module else []))), [a.name for a in node.names])]
        else:
            continue
        for module, names in wanted:
            file = find(module)
            if file is None:
                if module.split(".")[0] not in sys.stdlib_module_names | PACKAGES:
                    missing.add(module)
                continue
            files.add(file)
            for name in names:
                part = find(f"{module}.{name}")
                if part:
                    files.add(part)
                elif file.name == "__init__.py" and name != "*" and name not in defines(file):
                    missing.add(f"{module}.{name}")
    return files, missing


class ServerReach(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        todo = [(p, "the server") for p in (TERMINAL / "serve").rglob("*.py") if not p.name.startswith("test_") and "fixtures" not in p.parts]
        cls.reached, cls.missing = {}, {}
        while todo:
            path, who = todo.pop()
            if path not in cls.reached:
                cls.reached[path] = who
                me = path.relative_to(TERMINAL).as_posix()
                files, missing = imports(path)
                todo += [(p, me) for p in files]
                cls.missing.update({name: me for name in missing})

    def test_each_import_is_here(self):
        self.assertEqual(self.missing, {}, "a module that is not in this tree, and what imports it (docs/UPSTREAM.md)")

    def test_the_server_reaches_only_the_files_that_it_needs(self):
        reached = {p.relative_to(TERMINAL): who for p, who in self.reached.items()}
        self.assertEqual({p.as_posix(): who for p, who in reached.items() if p.parts[0] == "strata_cli" or p.name == "setup.py"}, {}, "the launcher and the installer")
        control = {p.stem: who for p, who in reached.items() if p.parts[0] == "strata_control"}
        self.assertEqual({name: who for name, who in control.items() if name not in USED}, {}, "a new file of the Control code, and what imports it")
        self.assertEqual(USED - set(control), set(), "not used any more: take it out of this list")

    def test_an_import_of_a_removed_file_is_seen(self):
        """The check itself: the removed files are not in the tree, so a search for files alone does not see their names."""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "ported.py"
            path.write_text("import json, numpy, strata_control.drafting\nfrom strata_control import paths, engine_component\n"
                            "def later():\n    import setup, calibrate\n    from strata_cli.launch import runner\n    from strata_control.presets import load\n", encoding="utf-8")
            files, missing = imports(path)
        self.assertEqual(missing, {"strata_control.drafting", "strata_control.engine_component", "setup", "calibrate", "strata_cli.launch", "strata_control.presets"})
        self.assertEqual({p.name for p in files}, {"__init__.py", "paths.py"})

    def test_nothing_is_imported_by_a_text_name(self):
        """importlib with a name in a text would go past the tests above."""
        for path in (TERMINAL / "serve").rglob("*.py"):
            if not path.name.startswith("test_") and "fixtures" not in path.parts:
                text = path.read_text(encoding="utf-8")
                self.assertNotRegex(text, r"(import_module|__import__)\(\s*f?[\"'](strata_c|setup|tools)", path.name)


if __name__ == "__main__":
    unittest.main()
