"""Check the static import graph without importing optional provider packages."""

import ast
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "backend_failure_atlas"
PACKAGE = SRC.name


def dependencies(source: str, names: set[str]) -> set[str]:
    result = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            result.update(
                alias.name.split(".")[1]
                for alias in node.names
                if alias.name.startswith(PACKAGE + ".")
            )
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level == 1:
                result.update(
                    [module.split(".")[0]]
                    if module
                    else (alias.name for alias in node.names)
                )
            elif node.level == 0 and module == PACKAGE:
                result.update(alias.name for alias in node.names)
            elif node.level == 0 and module.startswith(PACKAGE + "."):
                result.add(module.split(".")[1])
    return result & names


def test_source_modules_remain_acyclic():
    modules = {path.stem: path for path in SRC.glob("*.py") if path.stem != "__init__"}
    graph = {
        name: dependencies(path.read_text(encoding="utf-8"), set(modules))
        for name, path in modules.items()
    }
    try:
        order = set(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        pytest.fail(f"Internal import cycle: {exc.args[1]}")
    assert order == set(modules)
    assert graph["pairs"] == {"contracts"}
    assert {"pairs", "labs", "contracts"} <= graph["cli"]


def test_graph_reader_detects_relative_and_absolute_project_imports():
    source = (
        "from . import first\nfrom .second import symbol\n"
        "from backend_failure_atlas import third\n"
        "import backend_failure_atlas.fourth\nimport os\n"
    )
    assert dependencies(source, {"first", "second", "third", "fourth", "unused"}) == {
        "first",
        "second",
        "third",
        "fourth",
    }
