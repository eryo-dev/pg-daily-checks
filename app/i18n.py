LANGUAGES = ("tr", "en")
_lang = "tr"


def set_language(lang: str) -> None:
    global _lang
    if lang not in LANGUAGES:
        raise ValueError(f"language: {', '.join(LANGUAGES)}")
    _lang = lang


def get_language() -> str:
    return _lang


def t(key: str, **kw) -> str:
    entry = MESSAGES[key]
    return entry.get(_lang, entry["en"]).format(**kw)


MESSAGES: dict[str, dict[str, str]] = {
    "check.replication": {"tr": "Replication", "en": "Replication"},
    "check.cron_logs": {"tr": "Cron logları", "en": "Cron logs"},
    "check.dump": {"tr": "Dump", "en": "Dump"},
    "check.pgbackrest": {"tr": "pgBackRest", "en": "pgBackRest"},

    "param.psql_user": {"tr": "psql kullanıcı adı", "en": "psql user name"},
    "param.database": {"tr": "Veritabanı", "en": "Database"},
    "param.error_keywords": {"tr": "Hata kelimeleri", "en": "Error keywords"},
    "param.exclude_jobs": {"tr": "Hariç tutulacak job'lar (komutta geçen metin)",
                           "en": "Jobs to exclude (text contained in the command)"},
    "param.directory": {"tr": "Dizin", "en": "Directory"},
    "param.pattern": {"tr": "Dosya kalıbı", "en": "File pattern"},
    "param.stanza": {"tr": "Stanza (boş = tümü)", "en": "Stanza (empty = all)"},
    "param.expected_type": {"tr": "Beklenen backup tipi", "en": "Expected backup type"},
    "param.max_age_hours": {"tr": "En fazla yaş (saat)", "en": "Maximum age (hours)"},
    "param.log_path": {"tr": "Log yolu", "en": "Log path"},

    "v.ident": {"tr": "Geçersiz ad: {v!r}", "en": "Invalid name: {v!r}"},
    "v.path": {"tr": "Geçersiz yol: {v!r}", "en": "Invalid path: {v!r}"},
    "v.pattern": {"tr": "Geçersiz kalıp: {v!r}", "en": "Invalid pattern: {v!r}"},
    "v.placeholder": {"tr": "Geçersiz yer tutucu: {ph}", "en": "Invalid placeholder: {ph}"},
    "v.int": {"tr": "{name}: sayı olmalı", "en": "{name}: must be a number"},
    "v.range": {"tr": "{name}: {min}-{max} aralığında olmalı", "en": "{name}: must be between {min} and {max}"},
    "v.list": {"tr": "{name}: metin listesi olmalı", "en": "{name}: must be a list of strings"},
    "v.str": {"tr": "{name}: metin olmalı", "en": "{name}: must be text"},
    "v.choices": {"tr": "{name}: {choices} değerlerinden biri olmalı", "en": "{name}: must be one of {choices}"},
    "v.server_name": {"tr": "Sunucu adı boş olamaz", "en": "Server name cannot be empty"},
    "v.host": {"tr": "Geçersiz host: {host!r}", "en": "Invalid host: {host!r}"},
    "v.port_int": {"tr": "Port sayı olmalı", "en": "Port must be a number"},
    "v.port_range": {"tr": "Port 1-65535 aralığında olmalı", "en": "Port must be between 1 and 65535"},
    "v.server_dup": {"tr": "'{name}' adında sunucu zaten var", "en": "A server named '{name}' already exists"},
    "v.config": {"tr": "Geçersiz ayar dosyası", "en": "Invalid settings file"},
    "v.password": {"tr": "Şifre boş olamaz", "en": "Password cannot be empty"},
    "cred.unavailable": {"tr": "İşletim sisteminin kimlik deposuna erişilemiyor: {e}",
                         "en": "The OS credential store is not available: {e}"},
    "cred.not_set": {"tr": "Kayıtlı SSH şifresi yok", "en": "No SSH password saved"},
    "cred.mismatch": {"tr": "Şifre kayıtlı şifreyle eşleşmiyor", "en": "Password does not match the saved one"},
    "ssh.pw_not_allowed": {"tr": "Kayıtlı şifre bu sunucu için onaylanmamış", "en": "Saved password is not approved for this server"},
    "hint.pw_not_allowed": {
        "tr": "Ne demek: Güvenlik gereği ortak SSH şifresi sadece onayladığın sunuculara gönderilir. Bu sunucu "
              "şifre kaydedildikten sonra eklendi ya da host/port'u değişti.\nNe yapmalı: Sunucular sekmesinde "
              "sunucuyu aç, 'Bağlantıyı test et'e bas ve çıkan alana SSH şifreni bir kez yazıp onayla.",
        "en": "Meaning: For security, the shared SSH password is only sent to servers you approved. This server "
              "was added (or its host/port changed) after the password was saved.\nWhat to do: Open the server "
              "in the Servers tab, click 'Test connection' and type your SSH password once to approve it."},
    "job.no_longer": {"tr": "Job tanımlı değil (jobs.json'dan silinmiş ya da dosya geçersiz)",
                      "en": "Job is not defined (removed from jobs.json or the file is invalid)"},
    "job.write_failed": {"tr": "jobs.json yazılamadı: {e}", "en": "Could not write jobs.json: {e}"},

    "api.server_404": {"tr": "Sunucu bulunamadı", "en": "Server not found"},
    "api.run_404": {"tr": "Çalıştırma bulunamadı", "en": "Run not found"},
    "api.check_404": {"tr": "Bilinmeyen kontrol", "en": "Unknown check"},
    "api.template_404": {"tr": "Bilinmeyen öneri", "en": "Unknown suggestion"},
    "api.unexpected": {"tr": "Beklenmeyen cevap", "en": "Unexpected response"},

    "run.unknown_check": {"tr": "Bilinmeyen kontrol", "en": "Unknown check"},
    "run.bad_params": {"tr": "Geçersiz parametre: {e}", "en": "Invalid parameter: {e}"},
    "run.check_error": {"tr": "Kontrol hatası: {e}", "en": "Check error: {e}"},

    "remote.date_failed": {"tr": "date komutu başarısız", "en": "date command failed"},
    "remote.date_bad": {"tr": "Beklenmeyen date çıktısı: {out!r}", "en": "Unexpected date output: {out!r}"},
    "remote.no_permission": {"tr": "Okuma yetkisi yok: {err}", "en": "No read permission: {err}"},
    "remote.unreadable": {"tr": "{path} okunamadı", "en": "Could not read {path}"},
    "cmd.failed": {"tr": "{cmd} başarısız", "en": "{cmd} failed"},
    "cmd.exit": {"tr": "Çıkış kodu {code}", "en": "Exit code {code}"},

    "repl.title_replicas": {"tr": "Replikalar", "en": "Replicas"},
    "repl.none": {"tr": "Replica bağlı değil", "en": "No replica connected"},
    "repl.not_streaming": {"tr": "Streaming olmayan: {names}", "en": "Not streaming: {names}"},
    "repl.count": {"tr": "{n} replica: {addrs}", "en": "{n} replica(s): {addrs}"},
    "repl.archive_failed": {"tr": "Son archive başarısız ({wal})", "en": "Last archive failed ({wal})"},
    "repl.archive_old_failures": {"tr": "Geçmişte {n} archive hatası", "en": "{n} archive failure(s) in the past"},

    "cron.col.schedule": {"tr": "Zamanlama", "en": "Schedule"},
    "cron.col.log": {"tr": "Log", "en": "Log"},
    "cron.col.expected": {"tr": "Beklenen son çalışma", "en": "Expected last run"},
    "cron.col.mtime": {"tr": "Son değişiklik", "en": "Last modified"},
    "cron.col.status": {"tr": "Durum", "en": "Status"},
    "cron.col.note": {"tr": "Not", "en": "Note"},
    "cron.table": {"tr": "Job'lar", "en": "Jobs"},
    "cron.empty": {"tr": "Crontab boş", "en": "Crontab is empty"},
    "cron.no_redirect": {"tr": "Log yönlendirmesi yok", "en": "No log redirect"},
    "cron.bad_schedule": {"tr": "Geçersiz zamanlama", "en": "Invalid schedule"},
    "cron.bad_path": {"tr": "Geçersiz log yolu", "en": "Invalid log path"},
    "cron.no_log": {"tr": "Log dosyası yok", "en": "Log file missing"},
    "cron.not_run": {"tr": "Job beklenen saatte çalışmamış", "en": "Job did not run at the expected time"},
    "cron.error_lines": {"tr": "{n} hata satırı", "en": "{n} error line(s)"},
    "cron.summary": {"tr": "{n} job: {counts}", "en": "{n} job(s): {counts}"},
    "cron.no_jobs": {"tr": "Log yazan job yok", "en": "No job writes a log"},

    "dump.exists": {"tr": "{name} mevcut", "en": "{name} exists"},
    "dump.missing": {"tr": "{name} yok", "en": "{name} is missing"},

    "pgbr.bad_json": {"tr": "pgbackrest info çıktısı okunamadı", "en": "Could not parse pgbackrest info output"},
    "pgbr.no_stanza": {"tr": "Stanza bulunamadı", "en": "No stanza found"},
    "pgbr.backup_any": {"tr": "backup", "en": "backup"},
    "pgbr.backup_kind": {"tr": "{kind} backup", "en": "{kind} backup"},
    "pgbr.none_recent": {"tr": "Son {hours} saatte {label} yok", "en": "No {label} in the last {hours} hours"},
    "pgbr.error": {"tr": "hata", "en": "error"},
    "pgbr.log_missing": {"tr": "{name} yok", "en": "{name} is missing"},
    "pgbr.log_errors": {"tr": "Logda {n} hata satırı", "en": "{n} error line(s) in log"},
    "pgbr.table": {"tr": "Stanza'lar", "en": "Stanzas"},
    "pgbr.col.stanza": {"tr": "Stanza", "en": "Stanza"},
    "pgbr.col.status": {"tr": "Durum", "en": "Status"},
    "pgbr.col.last": {"tr": "Son {label}", "en": "Last {label}"},
    "pgbr.col.stop": {"tr": "Bitiş", "en": "Finished"},
    "pgbr.col.size": {"tr": "Boyut", "en": "Size"},
    "pgbr.col.note": {"tr": "Not", "en": "Note"},

    "job.exit": {"tr": "Komut {code} çıkış koduyla bitti", "en": "Command exited with code {code}"},
    "job.fail_if": {"tr": "Hata kuralı eşleşti: {m}", "en": "Failure rule matched: {m}"},
    "job.warn_if": {"tr": "Uyarı kuralı eşleşti: {m}", "en": "Warning rule matched: {m}"},
    "job.ok_missing": {"tr": "Beklenen çıktı yok: {m}", "en": "Expected output not found: {m}"},
    "job.ok": {"tr": "Komut başarılı", "en": "Command succeeded"},
    "job.file_invalid": {"tr": "jobs.json geçersiz: {e}", "en": "jobs.json is invalid: {e}"},
    "job.dup_id": {"tr": "Tekrarlanan job id: {id}", "en": "Duplicate job id: {id}"},
    "job.field": {"tr": "Job '{id}': {field} geçersiz", "en": "Job '{id}': invalid {field}"},

    "ssh.unknown_key": {"tr": "Bilinmeyen host key: {fp}", "en": "Unknown host key: {fp}"},
    "ssh.key_changed": {"tr": "Host key değişti (olası MITM), bağlanılmadı. Yeni fingerprint: {fp}",
                        "en": "Host key changed (possible MITM), not connected. New fingerprint: {fp}"},
    "ssh.cmd_timeout": {"tr": "Komut zaman aşımı ({s} sn)", "en": "Command timed out ({s} s)"},
    "ssh.conn_timeout": {"tr": "Bağlantı zaman aşımı", "en": "Connection timed out"},
    "ssh.auth": {"tr": "SSH kimlik doğrulama başarısız (şifre/key)", "en": "SSH authentication failed (password/key)"},
    "ssh.error": {"tr": "SSH hatası: {reason}", "en": "SSH error: {reason}"},
    "ssh.unreachable": {"tr": "Sunucuya ulaşılamadı: {msg}", "en": "Server unreachable: {msg}"},
    "ssh.no_host_key": {"tr": "Host key alınamadı", "en": "Could not fetch host key"},
    "ssh.trust_existing": {"tr": "Host key değişti: known_hosts'taki kayıt elle incelenmeli",
                           "en": "Host key changed: review the known_hosts entry manually"},
    "ssh.trust_mismatch": {"tr": "Host key değişti, yeniden doğrulayın", "en": "Host key changed, verify again"},

    "hint.unknown_key": {
        "tr": "Ne demek: Bu sunucu bilgisayarındaki known_hosts dosyasında kayıtlı değil. Uygulama, kimliğini "
              "doğrulamadığı sunucuya bilerek bağlanmaz.\nNe yapmalı: Sunucular sekmesinde sunucuyu aç, "
              "'Bağlantıyı test et'e bas, gösterilen fingerprint'i sistem yöneticisinden doğrula ve 'Güven ve "
              "ekle'ye bas. Sunucuya daha önce hostname ile bağlandıysan ve burada IP yazdıysan (ya da tersi) "
              "de bu hata çıkar.",
        "en": "Meaning: This server is not in your known_hosts file. The app deliberately does not connect to a "
              "server whose identity it cannot verify.\nWhat to do: Open the server in the Servers tab, click "
              "'Test connection', verify the fingerprint with your system administrator and click 'Trust and "
              "add'. This also happens if you connected before by hostname and entered the IP here (or vice "
              "versa)."},
    "hint.key_changed": {
        "tr": "Ne demek: known_hosts'ta bu sunucu için kayıtlı key ile sunucunun şu an gösterdiği key farklı. "
              "Sunucu yeniden kurulmuş olabilir ya da araya biri girmiş olabilir (MITM).\nNe yapmalı: "
              "Bağlanma. Sistem yöneticisine sunucunun key'inin değişip değişmediğini sor. Değiştiyse "
              "known_hosts'taki eski satırı sil (ssh-keygen -R <host>) ve yeniden test et.",
        "en": "Meaning: The key stored in known_hosts for this server differs from the key it presents now. The "
              "server may have been reinstalled, or someone may be intercepting the connection (MITM).\nWhat to "
              "do: Do not connect. Ask your system administrator whether the key changed. If it did, remove the "
              "old entry (ssh-keygen -R <host>) and test again."},
    "hint.cmd_timeout": {
        "tr": "Ne demek: Bağlantı kuruldu ama komut süre sınırı içinde bitmedi.\nNe yapmalı: Sunucu yük altında "
              "olabilir ya da komut (örn. pgbackrest info) yavaş çalışıyor olabilir. Komutu sunucuda elle "
              "çalıştırıp süresine bak.",
        "en": "Meaning: The connection worked, but the command did not finish within the time limit.\nWhat to "
              "do: The server may be under load or the command (e.g. pgbackrest info) may be slow. Run it "
              "manually on the server and check how long it takes."},
    "hint.conn_timeout": {
        "tr": "Ne demek: Sunucuya belirlenen sürede bağlanılamadı.\nNe yapmalı: Host ve port'u kontrol et. VPN'e "
              "bağlı olduğundan, firewall'un 22 portuna izin verdiğinden ve sunucunun açık olduğundan emin ol.",
        "en": "Meaning: Could not connect to the server in time.\nWhat to do: Check host and port. Make sure you "
              "are on the VPN, the firewall allows the SSH port and the server is up."},
    "hint.auth": {
        "tr": "Ne demek: Sunucu kullanıcı adı/şifreyi (veya key'i) kabul etmedi.\nNe yapmalı: Sunucular "
              "sekmesindeki SSH kullanıcısını ve en üstteki kayıtlı SSH şifresini kontrol et. 'SSH key yolu' "
              "alanına şifre yazılmamalı; key kullanmıyorsan bu alan boş kalmalı. Şifren yakın zamanda "
              "değiştiyse yenisini kaydet.",
        "en": "Meaning: The server rejected the user name/password (or key).\nWhat to do: Check the SSH user and "
              "the saved SSH password at the top of the Servers tab. Do not put the password into the 'SSH key "
              "path' field; leave it empty if you do not use a key. If your password changed recently, save the "
              "new one."},
    "hint.unreachable": {
        "tr": "Ne demek: Sunucuya ağ seviyesinde ulaşılamadı (DNS çözülemedi, bağlantı reddedildi veya rota "
              "yok).\nNe yapmalı: Host adını/IP'yi ve port'u kontrol et, VPN bağlantını ve sunucunun açık "
              "olduğunu doğrula.",
        "en": "Meaning: The server could not be reached on the network (DNS failure, connection refused or no "
              "route).\nWhat to do: Check host name/IP and port, your VPN connection and that the server is up."},
    "hint.ssh_error": {
        "tr": "Ne demek: SSH protokol seviyesinde bir hata oluştu.\nNe yapmalı: Sunucuya terminalden "
              "'ssh -v kullanıcı@host' ile bağlanıp ayrıntılı çıktıya bak.",
        "en": "Meaning: An SSH protocol-level error occurred.\nWhat to do: Connect from a terminal with "
              "'ssh -v user@host' and inspect the verbose output."},
}
