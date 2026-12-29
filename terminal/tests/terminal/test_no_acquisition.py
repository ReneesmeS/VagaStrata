"""Serving never installs or downloads anything: no module of the server runs pip, git, cmake, npm or a package manager, or opens a URL, outside a short
list of uses at the time of a request, each with its reason."""

import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


#: argv words that mean "acquire": a subprocess whose literal argv contains one of these is an installer.
INSTALL_WORDS = {"pip", "pip3", "git", "cmake", "ninja", "npm", "npx", "pnpm", "yarn", "winget", "apt-get", "apt",
                 "dnf", "pacman", "brew", "curl", "wget", "choco"}

#: (file, call) -> why a network call there is not an acquisition: only at the time of a request.
NETWORK_ALLOWED = {
    ("serve/server.py", "urlopen"): "an image_url a client sends in a chat request is fetched at request time",
    ("serve/mcp.py", "urlopen"): "the MCP servers the user configured, at request time",
}

SERVING_DIRS = ("serve", "serve/server_parts", "strata_control")


def _sources():
    for d in SERVING_DIRS:
        for p in sorted((ROOT / d).glob("*.py")):
            if p.name.startswith("test_") or p.name == "__init__.py":
                continue
            yield p


class ImportGraphTests(unittest.TestCase):
    def test_no_installer_subprocess_or_network_call_on_the_serving_side(self):
        bad = []
        for p in _sources():
            rel = p.relative_to(ROOT).as_posix()
            tree = ast.parse(p.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                fn = node.func
                name = fn.attr if isinstance(fn, ast.Attribute) else fn.id if isinstance(fn, ast.Name) else ""
                if name in ("urlopen", "urlretrieve") and (rel, name) not in NETWORK_ALLOWED \
                        and (rel, "urlopen") not in NETWORK_ALLOWED:
                    bad.append(f"{rel}:{node.lineno} {name}")
                if name in ("run", "call", "Popen", "check_call", "check_output") and node.args:
                    argv = node.args[0]
                    words = []
                    if isinstance(argv, (ast.List, ast.Tuple)):
                        words = [e.value for e in argv.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
                    elif isinstance(argv, ast.Constant) and isinstance(argv.value, str):
                        words = argv.value.split()
                    hit = INSTALL_WORDS & {Path(w).stem if w.endswith(".exe") else w for w in words}
                    if hit:
                        bad.append(f"{rel}:{node.lineno} subprocess {sorted(hit)}")
        self.assertEqual(bad, [])
        for key, why in NETWORK_ALLOWED.items():
            self.assertTrue(why)


if __name__ == "__main__":
    unittest.main()
