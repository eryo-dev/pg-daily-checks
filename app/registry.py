from app.checks import REGISTRY
from app.checks.base import Check
from app.jobs import JobCheck, load_jobs


def all_checks() -> dict[str, Check]:
    checks: dict[str, Check] = dict(REGISTRY)
    try:
        for job in load_jobs():
            check = JobCheck(job)
            checks[check.id] = check
    except ValueError:
        pass
    return checks
