# pg-daily-checks

[English](README.md)

PostgreSQL sunucularına SSH ile bağlanıp günlük DBA kontrollerini senin yerine yapan ve sonuçları tek ekranda gösteren küçük bir lokal web uygulaması.

| Yerleşik kontrol | Ne yapar |
|---|---|
| Replication | `pg_stat_replication` (client_addr, reply_time, state) ve `pg_stat_archiver`'ın tüm sütunları |
| Cron logları | `crontab -l` içinde çıktısını log dosyasına yönlendiren job'ları bulur, logun beklenen saatte (cron zamanlamasına göre) yazılıp yazılmadığını kontrol eder ve hata kelimelerini tarar |
| Dump | Bugünün dump dosyasının var olup olmadığını kontrol eder, örn. `/backup/dump/db_20261021.sql.gz` |
| pgBackRest | `pgbackrest info`: beklenen tipte (varsayılan `full`) bir backup'ın son N saat içinde bitmiş olup olmadığına bakar, `pgbackrest.log` içinde hata tarar |

Bunlara ek olarak `jobs.json` dosyasında kendi **job'larını** tanımlayabilirsin. Bir job, herhangi bir shell komutu ve onun OK/WARN/FAIL kurallarından oluşur. Hazır önerilerden birini tek tıkla da ekleyebilirsin.

Sonuçlar her sunucu ve kontrol için ✅ ⚠️ ❌ ⛔ olarak gösterilir. Bir sunucuya tıklayınca bütün sonuçları tablolar ve ham çıktıyla birlikte bölüm bölüm görürsün. Her bağlantı hatası, kısa bir "ne demek / ne yapmalı" açıklamasıyla birlikte gelir. Arayüz Türkçe ve İngilizce olarak kullanılabilir.

## Gereksinimler

- Python 3.11+ (3.13 ve Windows 11 üzerinde test edildi)
- Sunuculara SSH erişimi (şifre veya key). Bilgisayarında admin yetkisi gerekmez, sunuculara da hiçbir şey kurulmaz.

## Kurulum

```bash
python -m venv .venv
# Windows
.venv\Scripts\pip install -r requirements.txt
# macOS / Linux
.venv/bin/pip install -r requirements.txt
```

## Çalıştırma

```bash
.venv\Scripts\python run.py        # Windows
.venv/bin/python run.py            # macOS / Linux
```

Tarayıcı `http://127.0.0.1:8765/?t=<token>` adresiyle kendiliğinden açılır. Token oturuma özeldir ve uygulama her açıldığında yenisi üretilir.

## Kullanım

1. **Sunucular** sekmesinin en üstüne SSH şifresini bir kez gir ve **Kaydet**'e bas. Şifre tüm sunucularda ortak kullanılır. Key kullanıyorsan şifre alanını boş bırak, her sunucu için **SSH key yolu** alanını doldur.
2. **Sunucu ekle**'ye bas: ad, host, port, SSH kullanıcısı ve etiketleri (örn. `prod, db1`) gir.
3. Bu sunucuda istediğin kontrolleri ve job'ları aç, parametreleri ayarla ve **Kaydet**'e bas.
4. **Bağlantıyı test et**'e bas. Sunucu `known_hosts` dosyanda yoksa fingerprint'i gösterilir. Fingerprint'i doğrulayıp **Güven ve ekle**'ye bas.
5. **Panel** sekmesinde **Tümünü çalıştır**'a bas. İstersen satırları checkbox ile, hücreleri Ctrl+tık ile seçip **Seçilileri çalıştır**'a basabilirsin. Bir sunucuya tıklayınca o sunucunun bütün sonuçları açılır.

Etiket filtresiyle sadece belirli sunucuları gösterebilirsin. **Dışa aktar / İçe aktar** ile sunucu listeni JSON olarak yedekleyip geri yükleyebilirsin. Şifreler bu dosyaya hiçbir zaman yazılmaz.

## Job'lar (kendi komutların)

Job'lar `run.py` ile aynı klasördeki `jobs.json` dosyasında durur. İstersen dosyanın yerini `DBCHECKS_JOBS` ortam değişkeniyle değiştirebilirsin. Bu dosya git'e eklenmez. Başlamak için `jobs.example.json` dosyasını kopyala:

```json
{
  "jobs": [
    {
      "id": "nightly_backup_log",
      "name": {"tr": "Gece backup logu", "en": "Nightly backup log"},
      "description": "Logda hata kelimesi varsa ya da 'completed' yoksa FAIL.",
      "command": "tail -n 200 /var/log/backup.log",
      "timeout": 30,
      "fail_if": ["ERROR", "FATAL"],
      "warn_if": [],
      "ok_if": ["completed"]
    }
  ]
}
```

| Alan | Anlamı |
|---|---|
| `id` | Harf, rakam, `_` ve `-` içerebilir, benzersiz olmalı |
| `name`, `description` | Düz metin ya da `{"tr": ..., "en": ...}` |
| `command` | SSH kullanıcısıyla çalışır. `{YYYYMMDD}`, `{YYYY}`, `{MM}`, `{DD}` **sunucunun** tarihiyle doldurulur |
| `timeout` | Saniye cinsinden, 1–600 arası (varsayılan 30) |
| `fail_if` / `warn_if` | Çıktının herhangi bir satırı eşleşirse sonuç FAIL / WARN olur |
| `ok_if` | Tanımlıysa ve çıktıda **bulunmuyorsa** sonuç FAIL olur |

Kurallar büyük/küçük harf duyarsız metin araması yapar. Regex kullanmak için kuralın başına `re:` ekle; örneğin `"re:\\S"` "herhangi bir çıktı" demektir. Sıfırdan farklı exit code her zaman FAIL'dir. Kurallar şu sırayla değerlendirilir: exit code → `fail_if` → `ok_if` → `warn_if` → OK.

Dosyayı düzenledikten sonra **Jobs** sekmesindeki **Yeniden yükle**'ye bas, ardından **Sunucular** sekmesinden job'ı istediğin sunucularda aç.

**Öneriler:** Jobs sekmesinde hazır job'lar listelenir: disk doluluğu, `pg_isready`, başarısız systemd servisleri, uzun süren sorgular, bugünkü dump ve inaktif replication slot'ları. **Ekle** butonu seçtiğin öneriyi `jobs.json`'a kopyalar. Önerilerin sunucu düzenleme ekranında görünüp görünmeyeceğini Jobs sekmesindeki kutucukla ayarlayabilirsin.

## Güvenlik

- Uygulama sadece `127.0.0.1` adresinde dinler.
- Her istekte oturum token'ı istenir, `Host` ve `Origin` başlıkları kontrol edilir. Bu, başka sitelerden gelen isteklere, CSRF'e ve DNS rebinding'e karşı koruma sağlar.
- **Arayüzden komut oluşturulamaz.** Yerleşik kontroller sabit komut şablonları kullanır, parametreleri doğrulanır ve shell için kaçırılır. Job'lar sadece senin elle düzenlediğin `jobs.json` dosyasından gelir. Arayüz bu dosyaya yalnızca koddaki sabit önerileri kopyalayabilir.
- Ortak SSH şifresi `keyring` aracılığıyla işletim sisteminin kimlik deposunda (Windows Kimlik Yöneticisi / macOS Keychain / Secret Service) `dbchecks` adıyla saklanır. Şifre veritabanına, loglara ya da dışa aktarılan dosyalara hiç yazılmaz ve API onu asla geri döndürmez.
- Şifre **sadece onaylanmış `host:port`'lara gönderilir**. Onaylı sunucular, şifreyi kaydettiğin anda listede bulunan sunucular ile şifreyi tekrar yazarak sonradan onayladığın sunuculardır. Onay istemi **Bağlantıyı test et**'e bastığında çıkar. Bu sayede oturum token'ını ele geçiren biri kendi sunucusunu ekleyip şifreyi oraya gönderemez.
- Yine de oturum token'ını bir kimlik bilgisi gibi koru. Token'a sahip olan biri, tanımlı kontrolleri ve job'ları senin sunucularında çalıştırabilir. Token sadece tarayıcı sekmesinin session storage'ında ve uygulama açılırken yazılan URL'de bulunur.
- Kayıtlı bir şifre varsa, SSH key yolu girilmemiş sunucularda sadece şifre kullanılır. Bu sunucularda agent ve varsayılan key'ler denenmez.
- `known_hosts` doğrulaması zorunludur. Değişmiş bir host key reddedilir, çünkü bu bir MITM işareti olabilir. Bu durum elle çözülmelidir.
- Veritabanı şifresi kullanılmaz. Sunucudaki `psql`, sunucunun kendi kimlik doğrulamasını (peer / `.pgpass`) kullanır.
- Veriler (sunucular ve sonuçlar) `%LOCALAPPDATA%\dbchecks\dbchecks.sqlite` dosyasında tutulur, diğer sistemlerde `~/dbchecks/` altında. 30 günden eski sonuçlar silinir.

## Geliştirme

```bash
.venv\Scripts\python -m pytest
```

Testler gerçek kimlik deposuna ve senin `jobs.json` dosyana hiç dokunmaz.

## Lisans

[MIT](LICENSE)
