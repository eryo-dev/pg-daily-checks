import pytest

from app.validation import dump_pattern, ident, remote_path


@pytest.mark.parametrize("v", ["postgres", "app_user", "main-1"])
def test_ident_ok(v):
    assert ident(v) == v


@pytest.mark.parametrize("v", ["", "1abc", "a b", "x;rm -rf /", "$(id)", "a'b"])
def test_ident_rejects(v):
    with pytest.raises(ValueError):
        ident(v)


def test_path_ok():
    assert remote_path("/var/log/app.log") == "/var/log/app.log"


@pytest.mark.parametrize("v", ["tmp/x", "/tmp/../etc/passwd", "/tmp/x;id", "/tmp/$(id)", "/tmp/a b"])
def test_path_rejects(v):
    with pytest.raises(ValueError):
        remote_path(v)


def test_pattern_ok():
    assert dump_pattern("db_{YYYYMMDD}.sql.gz") == "db_{YYYYMMDD}.sql.gz"


@pytest.mark.parametrize("v", ["db_{HOST}.gz", "../x{YYYY}", "a/b{DD}", "x;id"])
def test_pattern_rejects(v):
    with pytest.raises(ValueError):
        dump_pattern(v)
