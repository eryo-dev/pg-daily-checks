TEMPLATES: list[dict] = [
    {
        "id": "disk_usage",
        "name": {"tr": "Disk doluluğu (%90)", "en": "Disk usage (90%)"},
        "description": {"tr": "Doluluğu %90 ve üzeri olan dosya sistemlerini bulur (/boot hariç).",
                        "en": "Finds file systems that are 90% full or more (except /boot)."},
        "command": "df -P -x tmpfs -x devtmpfs | awk 'NR>1 && $6 != \"/boot\" && $6 !~ /^\\/boot\\// "
                   "{u=$5; sub(/%/,\"\",u); "
                   "print (u+0 >= 90 ? \"DISK_FULL\" : \"ok\"), $6, $5}'",
        "fail_if": ["DISK_FULL"],
    },
    {
        "id": "pg_isready",
        "name": {"tr": "PostgreSQL bağlantı kabul ediyor mu", "en": "PostgreSQL accepting connections"},
        "description": {"tr": "pg_isready ile sunucunun bağlantı kabul ettiğini doğrular.",
                        "en": "Checks with pg_isready that the server accepts connections."},
        "command": "pg_isready",
        "ok_if": ["accepting connections"],
    },
    {
        "id": "failed_services",
        "name": {"tr": "Başarısız systemd servisleri", "en": "Failed systemd services"},
        "description": {"tr": "Failed durumundaki systemd servislerini listeler.",
                        "en": "Lists systemd units in failed state."},
        "command": "systemctl --failed --no-legend --plain",
        "fail_if": ["re:\\S"],
    },
    {
        "id": "long_queries",
        "name": {"tr": "5 dakikadan uzun süren sorgular", "en": "Queries running longer than 5 minutes"},
        "description": {"tr": "pg_stat_activity'de 5 dakikadan uzun süren aktif sorguları gösterir.",
                        "en": "Shows active queries in pg_stat_activity running longer than 5 minutes."},
        "command": "psql -X -A -t -c \"select pid, usename, now() - query_start as duration, left(query, 80) "
                   "from pg_stat_activity where state <> 'idle' and pid <> pg_backend_pid() "
                   "and now() - query_start > interval '5 minutes'\"",
        "warn_if": ["re:\\S"],
    },
    {
        "id": "todays_dump",
        "name": {"tr": "Bugünkü dump dosyası", "en": "Today's dump file"},
        "description": {"tr": "Komuttaki yolu kendi dump dizinine göre düzenle. {YYYYMMDD} sunucu tarihiyle dolar.",
                        "en": "Adjust the path to your dump directory. {YYYYMMDD} is filled with the server date."},
        "command": "ls -l /backup/dump/*{YYYYMMDD}*",
    },
    {
        "id": "inactive_slots",
        "name": {"tr": "İnaktif replication slot'ları", "en": "Inactive replication slots"},
        "description": {"tr": "Aktif olmayan slot'lar WAL birikmesine yol açar.",
                        "en": "Inactive slots make WAL pile up."},
        "command": "psql -X -A -t -c \"select slot_name from pg_replication_slots where not active\"",
        "warn_if": ["re:\\S"],
    },
]

BY_ID = {t["id"]: t for t in TEMPLATES}
