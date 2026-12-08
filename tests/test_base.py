import pytest

from app.checks.base import CheckResult, Table, resolve_params, worst


def test_worst():
    assert worst(["OK", "FAIL", "WARN"]) == "FAIL"


def test_worst_error_highest():
    assert worst(["FAIL", "ERROR"]) == "ERROR"


def test_worst_empty():
    assert worst([]) == "OK"


class _Fake:
    id = "fake"
    title = "Fake"
    params_schema = {
        "user": {"type": "str", "default": "postgres", "label": "U", "validate": "ident"},
        "kind": {"type": "str", "default": "full", "label": "K", "choices": ["full", "incr"]},
        "hours": {"type": "int", "default": 24, "label": "H", "min": 1, "max": 720},
        "stanza": {"type": "str", "default": "", "label": "S", "validate": "ident", "optional": True},
        "words": {"type": "list", "default": ["ERROR"], "label": "W"},
    }


def test_resolve_params_fills_defaults():
    assert resolve_params(_Fake(), {}) == {
        "user": "postgres", "kind": "full", "hours": 24, "stanza": "", "words": ["ERROR"],
    }


@pytest.mark.parametrize("params", [
    {"user": "x;y"}, {"kind": "weekly"}, {"hours": 0}, {"hours": "abc"}, {"stanza": "a b"},
])
def test_resolve_params_rejects(params):
    with pytest.raises(ValueError):
        resolve_params(_Fake(), params)


def test_result_to_dict_includes_tables():
    r = CheckResult("OK", "s", "d", [Table("T", ["a"], [["1"]])])
    assert r.to_dict() == {
        "status": "OK", "summary": "s", "details": "d",
        "tables": [{"title": "T", "columns": ["a"], "rows": [["1"]]}],
    }
