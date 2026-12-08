import re

from app.i18n import t

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_\-]{0,62}$")
_PATH = re.compile(r"^/[A-Za-z0-9_\-./{}]+$")
_PATTERN_CHARS = re.compile(r"^[A-Za-z0-9_\-.]+$")
_PLACEHOLDER = re.compile(r"\{[^}]*\}")
PLACEHOLDERS = ("{YYYYMMDD}", "{YYYY}", "{MM}", "{DD}")


def ident(v: str) -> str:
    if not isinstance(v, str) or not _IDENT.match(v):
        raise ValueError(t("v.ident", v=v))
    return v


def remote_path(v: str) -> str:
    if not isinstance(v, str) or not _PATH.match(v) or ".." in v:
        raise ValueError(t("v.path", v=v))
    return v


def dump_pattern(v: str) -> str:
    if not isinstance(v, str) or ".." in v:
        raise ValueError(t("v.pattern", v=v))
    for ph in _PLACEHOLDER.findall(v):
        if ph not in PLACEHOLDERS:
            raise ValueError(t("v.placeholder", ph=ph))
    rest = _PLACEHOLDER.sub("", v)
    if not rest or not _PATTERN_CHARS.match(rest):
        raise ValueError(t("v.pattern", v=v))
    return v
