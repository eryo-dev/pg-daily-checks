from app.checks.base import Check
from app.checks.cron_logs import CronLogsCheck
from app.checks.dump import DumpCheck
from app.checks.pgbackrest import PgBackRestCheck
from app.checks.replication import ReplicationCheck

REGISTRY: dict[str, Check] = {
    c.id: c for c in [ReplicationCheck(), CronLogsCheck(), DumpCheck(), PgBackRestCheck()]
}
