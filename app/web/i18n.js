"use strict";

const UI_TEXT = {
  tr: {
    app_title: "DB Günlük Kontroller",
    tab_panel: "Panel", tab_servers: "Sunucular", tab_jobs: "Jobs", tab_history: "Geçmiş",
    run_selected: "Seçilileri çalıştır", run_all: "Tümünü çalıştır",
    running: "Çalışıyor…", last_run: "Son çalıştırma: {t}",
    col_server: "Sunucu", no_servers: "Sunucu yok. 'Sunucular' sekmesinden ekleyin.",
    cell_off: "Kapalı", cell_hint: "Detay için tıklayın, seçmek için Ctrl+tıklayın",
    server_hint: "Tüm sonuçları görmek için tıklayın",
    close: "Kapat", no_rows: "Satır yok", raw_output: "Ham çıktı", empty: "(boş)",
    no_result: "Bu çalıştırmada sonuç yok", no_checks_on: "Bu sunucuda açık kontrol yok.",
    ssh_password: "SSH şifresi:", cred_placeholder: "Tüm sunucular için ortak şifre",
    cred_set: "Kayıtlı ✅", cred_unset: "Kayıtlı değil", cred_note: "İşletim sisteminin kimlik deposunda saklanır; yalnızca onayladığın sunuculara gönderilir.",
    cred_unavailable: "Kimlik deposu kullanılamıyor (keyring backend yok). Şifre kaydedilemez; SSH key kullan.",
    pw_allow_ph: "SSH şifren", pw_allow_btn: "Bu sunucu için onayla", pw_allowed: "Onaylandı. Yeniden test et.",
    jobs_banner: "jobs.json okunamadı, job'lar çalışmayacak: {e}", missing_job: "{id} (tanımsız)",
    cred_confirm: "Kayıtlı SSH şifresi silinsin mi?",
    save: "Kaydet", delete: "Sil", add_server: "Sunucu ekle", export: "Dışa aktar", import: "İçe aktar",
    col_name: "Ad", col_conn: "Bağlantı", col_tags: "Etiketler", col_enabled: "Açık kontroller",
    f_name: "Ad", f_host: "Host", f_port: "Port", f_user: "SSH kullanıcısı", f_key: "SSH key yolu",
    f_key_ph: "Boş = kayıtlı SSH şifresi", f_tags: "Etiketler", f_tags_ph: "prod, db1",
    builtin_checks: "Kontroller", jobs: "Jobs", suggestions: "Önerilen job'lar",
    no_jobs_hint: "Henüz job yok. Jobs sekmesinden öneri ekleyebilir ya da jobs.json dosyasına kendi job'larını yazabilirsin.",
    add_and_enable: "Ekle", new_server: "Yeni sunucu", test_conn: "Bağlantıyı test et",
    connecting: "Bağlanılıyor…", conn_ok: "Bağlantı başarılı ✅", unknown_key: "Bilinmeyen host key",
    hostkey_missing: "Bu sunucunun host key'i known_hosts içinde yok. Fingerprint:",
    hostkey_verify: "Fingerprint'i sistem yöneticinizden doğruladıysanız onaylayın.",
    trust: "Güven ve ekle", trusted: "Host key known_hosts'a eklendi. Yeniden test edin.",
    saved: "Kaydedildi.", delete_confirm: "{name} silinsin mi? Geçmiş sonuçları da silinir.",
    imported: "{n} sunucu içe aktarıldı.", import_failed: "İçe aktarma başarısız: {e}",
    unauthorized: "Yetkisiz. Uygulamayı run.py ile yeniden açın.",
    h_started: "Başlangıç", h_finished: "Bitiş",
    jobs_intro: "Job'lar aşağıdaki dosyada tanımlanır. Güvenlik gereği komutlar arayüzden yazılamaz; dosyayı bir metin editörüyle düzenleyip 'Yeniden yükle'ye bas.",
    jobs_file: "Dosya:", reload: "Yeniden yükle", jobs_example: "Örnek format için repodaki jobs.example.json dosyasına bak.",
    jobs_empty: "jobs.json'da job yok.", j_command: "Komut", j_rules: "Kurallar", j_timeout: "Timeout",
    sugg_intro: "Hazır job'lar. 'Ekle' dersen jobs.json'a kopyalanır; sonra Sunucular sekmesinden istediğin sunucuda açabilirsin.",
    sugg_toggle: "Önerileri sunucu düzenleme ekranında göster", added: "Eklendi ✓", add: "Ekle",
    language: "Dil",
  },
  en: {
    app_title: "DB Daily Checks",
    tab_panel: "Dashboard", tab_servers: "Servers", tab_jobs: "Jobs", tab_history: "History",
    run_selected: "Run selected", run_all: "Run all",
    running: "Running…", last_run: "Last run: {t}",
    col_server: "Server", no_servers: "No servers yet. Add one in the 'Servers' tab.",
    cell_off: "Off", cell_hint: "Click for details, Ctrl+click to select",
    server_hint: "Click to see all results",
    close: "Close", no_rows: "No rows", raw_output: "Raw output", empty: "(empty)",
    no_result: "No result in this run", no_checks_on: "No checks enabled on this server.",
    ssh_password: "SSH password:", cred_placeholder: "Shared password for all servers",
    cred_set: "Saved ✅", cred_unset: "Not saved", cred_note: "Stored in the OS credential store; only sent to servers you approved.",
    cred_unavailable: "Credential store unavailable (no keyring backend). The password cannot be saved; use SSH keys.",
    pw_allow_ph: "Your SSH password", pw_allow_btn: "Approve for this server", pw_allowed: "Approved. Test again.",
    jobs_banner: "jobs.json could not be read, jobs will not run: {e}", missing_job: "{id} (undefined)",
    cred_confirm: "Delete the saved SSH password?",
    save: "Save", delete: "Delete", add_server: "Add server", export: "Export", import: "Import",
    col_name: "Name", col_conn: "Connection", col_tags: "Tags", col_enabled: "Enabled checks",
    f_name: "Name", f_host: "Host", f_port: "Port", f_user: "SSH user", f_key: "SSH key path",
    f_key_ph: "Empty = saved SSH password", f_tags: "Tags", f_tags_ph: "prod, db1",
    builtin_checks: "Checks", jobs: "Jobs", suggestions: "Suggested jobs",
    no_jobs_hint: "No jobs yet. Add a suggestion from the Jobs tab or write your own jobs into jobs.json.",
    add_and_enable: "Add", new_server: "New server", test_conn: "Test connection",
    connecting: "Connecting…", conn_ok: "Connection successful ✅", unknown_key: "Unknown host key",
    hostkey_missing: "This server's host key is not in known_hosts. Fingerprint:",
    hostkey_verify: "Confirm only after verifying the fingerprint with your system administrator.",
    trust: "Trust and add", trusted: "Host key added to known_hosts. Test again.",
    saved: "Saved.", delete_confirm: "Delete {name}? Its past results are deleted too.",
    imported: "{n} server(s) imported.", import_failed: "Import failed: {e}",
    unauthorized: "Unauthorized. Restart the app with run.py.",
    h_started: "Started", h_finished: "Finished",
    jobs_intro: "Jobs are defined in the file below. For security, commands cannot be written from the UI; edit the file with a text editor and click 'Reload'.",
    jobs_file: "File:", reload: "Reload", jobs_example: "See jobs.example.json in the repository for the format.",
    jobs_empty: "No jobs in jobs.json.", j_command: "Command", j_rules: "Rules", j_timeout: "Timeout",
    sugg_intro: "Ready-made jobs. 'Add' copies one into jobs.json; then enable it on any server in the Servers tab.",
    sugg_toggle: "Show suggestions on the server edit screen", added: "Added ✓", add: "Add",
    language: "Language",
  },
};

let LANG = "tr";

function T(key, vars = {}) {
  const s = (UI_TEXT[LANG] && UI_TEXT[LANG][key]) ?? UI_TEXT.en[key] ?? key;
  return s.replace(/\{(\w+)\}/g, (_, k) => (k in vars ? vars[k] : `{${k}}`));
}

function applyStaticText() {
  document.documentElement.lang = LANG;
  document.title = T("app_title");
  document.querySelectorAll("[data-i18n]").forEach((n) => { n.textContent = T(n.dataset.i18n); });
  document.querySelectorAll("[data-i18n-ph]").forEach((n) => { n.placeholder = T(n.dataset.i18nPh); });
  document.querySelectorAll("[data-i18n-title]").forEach((n) => { n.title = T(n.dataset.i18nTitle); });
}
