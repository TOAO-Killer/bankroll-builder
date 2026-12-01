"""Import hook: load package modules from .pyc when .py sources are missing."""

from __future__ import annotations

import marshal
import sys
from importlib.abc import Loader, MetaPathFinder
from importlib.machinery import ModuleSpec
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKGS = frozenset({"grokfreakit", "bankroll", "capital_engine", "core", "finder", "loanfinder"})


class PycLoader(Loader):
    def __init__(self, name: str, pyc: str, is_pkg: bool) -> None:
        self.name = name
        self.pyc = pyc
        self.is_pkg = is_pkg

    def create_module(self, spec: ModuleSpec):
        return None

    def exec_module(self, module) -> None:
        data = Path(self.pyc).read_bytes()
        code = marshal.loads(data[16:])
        if self.is_pkg:
            module.__file__ = str(Path(self.pyc).parents[1] / "__init__.py")
            module.__path__ = [str(Path(self.pyc).parents[1])]
        else:
            module.__file__ = str(
                Path(self.pyc).parents[1] / (self.name.rsplit(".", 1)[-1] + ".py")
            )
        module.__cached__ = self.pyc
        module.__package__ = self.name if self.is_pkg else self.name.rpartition(".")[0]
        exec(code, module.__dict__)


class PycFinder(MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        top = fullname.split(".", 1)[0]
        if top not in PKGS:
            return None
        parts = fullname.split(".")
        base = ROOT.joinpath(*parts)
        # Prefer real sources when present so recovered/edited .py files win over stale .pyc.
        if (base / "__init__.py").is_file() or base.with_suffix(".py").is_file():
            return None
        init_pyc = base / "__pycache__" / "__init__.cpython-312.pyc"
        mod_pyc = base.parent / "__pycache__" / f"{parts[-1]}.cpython-312.pyc"
        if init_pyc.is_file():
            return ModuleSpec(fullname, PycLoader(fullname, str(init_pyc), True), is_package=True)
        if mod_pyc.is_file():
            return ModuleSpec(fullname, PycLoader(fullname, str(mod_pyc), False), is_package=False)
        return None


def install() -> None:
    if not any(isinstance(f, PycFinder) for f in sys.meta_path):
        sys.meta_path.insert(0, PycFinder())


install()
