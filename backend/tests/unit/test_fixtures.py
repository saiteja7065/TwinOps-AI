"""C-F1-01: a fixture that a test module imports is registered, and set up, once more."""

import ast

from tests.conftest import BACKEND

TESTS = BACKEND / "tests"


def fixtures_in(tree):
    return {
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        and any("fixture" in ast.unparse(decorator) for decorator in node.decorator_list)
    }


def imported_fixtures(sources):
    """(module, name) for each fixture that one file takes from another."""
    trees = {module: ast.parse(source) for module, source in sources.items()}
    fixtures = {module: fixtures_in(tree) for module, tree in trees.items()}
    return {
        (module, alias.name)
        for module, tree in trees.items()
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
        if alias.name == "*" or alias.name in fixtures.get(node.module, ())
    }


def test_shared_fixtures_live_in_conftest():
    sources = {
        ".".join(path.relative_to(BACKEND).with_suffix("").parts): path.read_text(encoding="utf-8")
        for path in TESTS.rglob("*.py")
    }
    assert "restored" in fixtures_in(ast.parse(sources["tests.integration.conftest"]))
    assert imported_fixtures(sources) == set()


def test_an_imported_fixture_is_noticed():
    """The defect as it was: two modules, one session fixture, one database name."""
    sources = {
        "tests.a": "@pytest.fixture(scope='session')\ndef restored(): ...\ndef helper(): ...",
        "tests.b": "from tests.a import helper, restored",
        "tests.c": "from tests.a import helper",
    }
    assert imported_fixtures(sources) == {("tests.b", "restored")}
