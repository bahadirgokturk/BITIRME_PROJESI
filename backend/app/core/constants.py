"""Is kurali sabitleri; her deger nedeniyle birlikte yazilir (KOD_KURALLARI kural 7)."""

# Lokasyon onemi 0-100 olcegindedir; Priority Agent bunu 0-15 katkiya olcekler (docs/AGENTS.md)
IMPORTANCE_WEIGHT_MIN = 0
IMPORTANCE_WEIGHT_MAX = 100

# Bildirim tipinin baslangic ciddiyeti 0-100; Priority Agent diger sinyallerle birlestirir
SEVERITY_MIN = 0
SEVERITY_MAX = 100

# Liste sayfalama (docs/API.md): 20 kayit mobil ekrana sigar;
# 200 ust sinir admin lokasyon agacini tek istekte getirebilsin diye
PAGE_SIZE_DEFAULT = 20
PAGE_SIZE_MAX = 200
# Bu boyutun altindaki cevaplar sikistirilmaz: kucuk JSON'da gzip kazanc saglamaz, CPU harcar
GZIP_MIN_BYTES = 1000

# Rotasyonla yenilenmis refresh token bu sure icinde tekrar gelirse ayni kullanicinin es zamanli
# istegi (iki sekme) sayilir: yalniz reddedilir, oturumlar kapatilmaz. Sonrasinda gelirse calinma
# belirtisidir ve tum oturumlar kapatilir. 10 sn: yavas mobil agda bile iki istegi kapsar,
# saldirganin firsat penceresini de dar tutar.
REFRESH_REUSE_GRACE_SECONDS = 10

# Giris hiz siniri (OWASP Authentication Cheat Sheet): 15 dk'da e-posta basina 5 hatali deneme
# unutkan kullaniciya yeter, kaba kuvvet icin cok azdir. IP basina 20: bir sinifin ayni
# kampus NAT'indan girisini engellemez, farkli e-postalarla deneme yapan saldirgani durdurur.
LOGIN_MAX_FAILURES_PER_EMAIL = 5
LOGIN_MAX_FAILURES_PER_IP = 20
LOGIN_FAILURE_WINDOW_MINUTES = 15
# Bellek korumasi: bu kadar anahtar birikince suresi dolanlar temizlenir
LOGIN_LIMITER_PRUNE_THRESHOLD = 10_000

# Sifresiz demo girisi (afisteki QR): example.com ayrilmis alan adidir, e-posta kimseye gitmez
DEMO_EMAIL_DOMAIN = "demo.example.com"
# Tek gunluk sergi icin bol (bir bolumun ogrencisi); betikle hesap yigilmasini durdurur
DEMO_MAX_VISITORS_PER_DAY = 300
# Ziyaretci birkac bildirim dener; fazlasi mudur kuyrugunu ve dosya deposunu doldurur
DEMO_MAX_CASES_PER_VISITOR = 10

# Bildirim aciklamasi: 10 karakter "sabun yok" gibi en kisa anlamli cumleyi gecer, bos/tek kelime
# bildirimleri eler; 2000 karakter uzun bir anlatima yeter, siniflandiriciya asiri metin gitmez
CASE_DESCRIPTION_MIN_LENGTH = 10
CASE_DESCRIPTION_MAX_LENGTH = 2000
CASE_TITLE_MAX_LENGTH = 200
# Bildirim turu adi ve siniflandirma anahtar kelimesi (case_types.name varchar(100))
CASE_TYPE_NAME_MAX_LENGTH = 100
CASE_TYPE_KEYWORD_MAX_LENGTH = 50
# Baslik girilmezse aciklamanin ilk 60 karakteri: liste satirina tek satirda sigar
CASE_TITLE_FROM_DESCRIPTION_LENGTH = 60
# Liste aramasi (GET /cases?q=): numara, baslik ya da konum adinin bir parcasi; uzun metin gereksiz
CASE_SEARCH_MAX_LENGTH = 100
# Idempotency-Key (POST /cases): istemcinin urettigi UUID (36 karakter) rahat sigar
IDEMPOTENCY_KEY_MAX_LENGTH = 100
# CASE-000124: 6 hane bir kampuste yillarca yeter (999.999 bildirim)
CASE_NUMBER_PREFIX = "CASE-"
CASE_NUMBER_DIGITS = 6

# Fotograf yukleme (docs/ARCHITECTURE.md bolum 9): guncel telefon fotografi 4-8 MB; 5 MB dar geldi
MAX_UPLOAD_MB_DEFAULT = 10
BYTES_PER_MB = 1024 * 1024
# Bir bildirime tur basina (bildirim fotografi / personelin kanit fotografi) en fazla 5 dosya: olayi
# gostermeye yeter, depolama kotuye kullanilamaz. Ayri sinir: bildirenin dosyalari kaniti engellemez
MAX_ATTACHMENTS_PER_CASE = 5
# Kaydedilen dosya adi (original_name) siniri; tam ad yalniz gosterim icin
ATTACHMENT_NAME_MAX_LENGTH = 255

# Video: 30 sn bir arizayi gostermeye yeter. 1080p telefon videosu ~1-2 MB/sn -> 50 MB
MAX_VIDEO_SECONDS = 30
MAX_VIDEO_MB_DEFAULT = 50
# Telefon "30 sn" kaydini 30,0x sn olarak yazabilir; yarim saniye pay
VIDEO_DURATION_TOLERANCE_SECONDS = 0.5

# Bildirim yapan, kapanistan sonra 72 saat icinde "sorun devam ediyor" diyebilir ve puan verebilir
# (docs/WORKFLOW.md): hafta sonunu kapsar, eski isler suresiz acik kalmaz
REOPEN_WINDOW_HOURS = 72
COMMENT_MAX_LENGTH = 2000
REOPEN_REASON_MAX_LENGTH = 1000
# Memnuniyet puani 1-5 yildiz (cases.satisfaction_rating CHECK ile ayni)
RATING_MIN = 1
RATING_MAX = 5

# Gorev reddi ve tamamlama notu uzunlugu
TASK_NOTE_MAX_LENGTH = 1000

PERCENT = 100
# SLA: kalan surenin %75'i gecince "riskte" (UI_GUIDE bolum 4.1 AT_RISK). Kural kendi esigini tasir;
# bu yalniz yeni kural icin varsayilan
SLA_WARNING_PCT_DEFAULT = 75
# Oncelik henuz belirlenmemisse (Priority Agent FAZ 5) SLA icin kullanilan oncelik: orta
SLA_FALLBACK_PRIORITY = "MEDIUM"

# Agent otonomisi (docs/AGENTS.md bolum 5): siniflandirma guveni bunun altindaysa manager inceler.
# Kalibre modelde 0.70 ~ "10 tahminin 7'si dogru"; seed varsayilani, admin tip bazinda degistirir
MIN_CONFIDENCE_AUTO_DEFAULT = "0.70"

# Tekrarlayan sorun (docs/ANALYTICS.md "Recurring problems"): ayni yer + ayni tur son 30 gunde 5+.
# 30 gun: aylik yonetim toplantisi dongusu. 5: haftada birden fazla tekrar; tek tuk olaylari
# ayiklar, kalici sorunu yakalar. Olcum (04.10.2026, bos DB + seeds.run --demo --history): demo
# gecmisine gomulu 4 oruntunun 4'u de bulundu (B Blok WC sabun 26 bildirimle ilk sirada)
RECURRING_WINDOW_DAYS = 30
RECURRING_MIN_COUNT = 5
# Onleyici bakim: rutin kontrol en az gunde bir (gun icinde tekrarlayan sorun da gunluk rutin)
ROUTINE_MIN_EVERY_DAYS = 1
HOURS_PER_DAY = 24
# Surec haritasi: en sik yollardan kac tanesi gosterilir (geri kalan uzun kuyruk okunmaz)
PROCESS_VARIANT_LIMIT = 10
# SLA gecikme riski (analytics/delay_risk.py): bundan az kapanmis bildirimle model kurulmaz
DELAY_RISK_MIN_CASES = 40
# Zaman sirali olcum: en yeni %30 test (egitimde gorulmez)
DELAY_RISK_HOLDOUT_SHARE = 0.3
# Gerekce olarak gosterilen en etkili ozellik sayisi
DELAY_RISK_FACTOR_LIMIT = 3
# Egitim gecmisi: son ~6 ay (donem ve mevsim degisince eski davranis unutulur)
DELAY_RISK_HISTORY_DAYS = 180
# Risk seviyeleri (model olasiligi); ust sinir kurumun gecmisine gore ayarlanabilir
DELAY_RISK_HIGH = 0.6
DELAY_RISK_MEDIUM = 0.35
# Risk listesinde gosterilen en riskli acik bildirim sayisi
DELAY_RISK_LIST_LIMIT = 20
MINUTES_PER_HOUR = 60

# Personel ayrildigi icin (pasif, rol ya da birim degisti) mudure donen isin olay gerekcesi
# (services/task_release.py); bildirim kurali da bunu okur
ASSIGNEE_UNAVAILABLE = "ASSIGNEE_UNAVAILABLE"

# Bu puan ve alti mudure bildirilir (1-5 olcegi): "kotu" ve "cok kotu"; 3 notr sayilir
LOW_RATING_MAX = 2
# Birim pasif yapildigi icin mudure donen isin olay gerekcesi (services/task_release.py)
DEPARTMENT_INACTIVE = "DEPARTMENT_INACTIVE"
