from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Iterable, Literal, Protocol

from app.i18n import t
from app import validation

Status = Literal["OK", "WARN", "FAIL", "ERROR"]
_RANK = {"OK": 0, "WARN": 1, "FAIL": 2, "ERROR": 3}


@dataclass
class Table:
    title: str
    columns: list[str]
    rows: list[list[str]]


@dataclass
class CheckResult:
    status: Status
    summary: str
    details: str = ""
    tables: list[Table] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class SSHRunner(Protocol):
    async def run(self, cmd: str, timeout: int | None = None) -> tuple[str, str, int]: ...


class Check(Protocol):
    id: str
    title: str
    params_schema: dict[str, dict]

    async def run(self, ssh: SSHRunner, params: dict, now: datetime) -> CheckResult: ...


def worst(statuses: Iterable[Status]) -> Status:
    return max(statuses, key=_RANK.__getitem__, default="OK")


_VALIDATORS = {
    "ident": validation.ident,
    "path": validation.remote_path,
    "pattern": validation.dump_pattern,
}


def resolve_params(check: Check, params: dict) -> dict:
    out = {}
    for name, spec in check.params_schema.items():
        value = params.get(name, spec["default"])
        kind = spec["type"]
        if kind == "int":
            try:
                value = int(value)
            except (TypeError, ValueError):
                raise ValueError(t("v.int", name=name))
            if "min" in spec and value < spec["min"] or "max" in spec and value > spec["max"]:
                raise ValueError(t("v.range", name=name, min=spec.get("min"), max=spec.get("max")))
        elif kind == "list":
            if isinstance(value, str):
                value = [p.strip() for p in value.split(",") if p.strip()]
            if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
                raise ValueError(t("v.list", name=name))
        else:
            if not isinstance(value, str):
                raise ValueError(t("v.str", name=name))
            value = value.strip()
            if "choices" in spec and value not in spec["choices"]:
                raise ValueError(t("v.choices", name=name, choices=", ".join(spec["choices"])))
            validator = _VALIDATORS.get(spec.get("validate"))
            if validator and not (spec.get("optional") and value == ""):
                validator(value)
        out[name] = value
    return out
