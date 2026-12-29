# API — Endpoint Taslağı (v1)

Base: `/api/v1`. JSON. Auth: `Authorization: Bearer <access_token>`. OpenAPI: `/docs`.
Hata formatı: `{"error": {"code": "INVALID_TRANSITION", "message": "...", "details": {}}}`.
Yetki: giriş yok/geçersiz → `401 UNAUTHORIZED`; rol bu endpoint'e erişemez → `403 FORBIDDEN`;
ID ile istenen kaynağa erişim yok → `404 NOT_FOUND` (kaynağın varlığı sızdırılmaz).
Listeler: `?page=1&page_size=20` → `{"items": [], "total": 0, "page": 1}`; sıralama listeye göre `order=newest|oldest`.
Sıkıştırma: istek `Accept-Encoding: gzip` taşıyorsa 1000 bayttan büyük cevaplar gzip ile gelir.

> **Uygulama durumu:** Sözleşme önce ilerlenir ([PROJECT_PLAN.md](PROJECT_PLAN.md) §1). Şeması yayınlanıp iş mantığı
> henüz yazılmamış endpoint'ler `501 NOT_IMPLEMENTED` döner; girdi doğrulaması (422) şimdiden çalışır.
> Güncel liste: `backend/tests/unit/test_api_contract.py` → `CONTRACT_STUBS`. Frontend bu endpoint'ler için
> sahte veri (MSW) kullanır. Kesin şemalar için `http://localhost:8000/docs`.

## Auth — ✅ uygulandı
Yanıt: `TokenRead {access_token, token_type: "bearer", expires_in}` (access token 30 dk).
- Refresh token **yalnız cookie'de**: `cf_refresh`, `HttpOnly`, `SameSite=Strict`, `Path=/api/v1/auth`,
  local dışında `Secure`. Veritabanında yalnız sha256 hash'i tutulur (`refresh_tokens`).
- **Rotasyon:** her `/auth/refresh` eski token'ı iptal edip yenisini verir. İptal edilmiş bir token tekrar
  gelirse (çalınma belirtisi) **o oturum** kapatılır: aynı girişten doğan zincirin (`family_id`) bütün
  kayıtları. Kullanıcının diğer cihazlardaki oturumları açık kalır; yavaş ağda kaybolan bir yenileme
  cevabı her yerden çıkış yaptırmaz. İstisna: az önce rotasyonla
  yenilenmiş token **10 sn** içinde tekrar gelirse (iki sekme aynı anda yeniledi) yalnız `401` döner,
  oturumlar kapatılmaz (`REFRESH_REUSE_GRACE_SECONDS`).
- Yanlış e-posta, yanlış parola ve pasif kullanıcı aynı `401 UNAUTHORIZED` + aynı mesajı alır.
- Korumalı endpoint'ler `Authorization: Bearer <access_token>` ister; yoksa/geçersizse `401`.
- **Hız sınırı:** 15 dk içinde e-posta başına 5, IP başına 20 hatalı deneme → `429 TOO_MANY_REQUESTS` +
  `Retry-After` başlığı; engelliyken doğru parola da `429` alır. Kayıtlı olmayan e-postalar da aynı kurala
  tabidir. Başarılı giriş o e-postanın sayacını sıfırlar. Sayaçlar bellekte (tek instance varsayımı).

| Method | Path | Rol | Açıklama |
|---|---|---|---|
| POST | `/auth/login` | public | email+parola → access token + refresh cookie |
| POST | `/auth/demo` | public | Afişteki QR: şifresiz, ziyaretçiye özel geçici genel hesap (`reporter_kind=VISITOR`) → access token + refresh cookie. `DEMO_LOGIN_ENABLED` kapalıyken `404`; günde 300 hesap (`429 DEMO_LIMIT`), hesap başına 10 bildirim (`429 DEMO_CASE_LIMIT`) |
| POST | `/auth/refresh` | cookie | yeni access token |
| POST | `/auth/logout` | auth | |
| GET | `/auth/me` | auth | profil + rol; `must_change_password: true` ise istemci önce yeni parola ister |
| POST | `/auth/password` | auth | kendi parolasını değiştirir (`current_password`, `new_password`); diğer cihazlar çıkar, bu cihaz yeni token + cookie alır. Yanlış mevcut parola → `422 WRONG_PASSWORD` (401 değil: oturum kapanmaz), aynı parola → `422 SAME_PASSWORD`; tahmin girişteki sınırla `429` |

## Lokasyon seçici — ✅ uygulandı
`GET /locations`: tüm roller; yalnız kendi kurumunun **aktif** lokasyonları, ağaç sırasında (`path`).
Yanıt `Page[LocationOption]` (`id, parent_id, kind, code, name, path, aliases`); önem ağırlığı gibi yönetim
alanları dönmez. Bildirim formu bunu kullanır; yönetim `/admin/locations`'tadır.
`?q=`: ad, kod ve takma adlarda arama (Türkçe normalize: "kutuphane" → "Kütüphane"; büyük/küçük harf fark etmez);
`total` filtrelenmiş sayıdır. Kampüs ölçeğinde (yüzlerce konum) bellekte filtrelenir.
`GET /locations/{id}`: aynı alanlarla tek konum; QR'dan açılan form (`/report?location=<id>`) konumu bununla
alır. Başka kurumun ya da pasif konum → `404`.

## Cases
✅ **Uygulandı (E3-1):** `POST /cases`, `GET /cases`, `GET /cases/mine`, `GET /cases/{id}`,
`GET /cases/{id}/events`.
- `GET /cases` süzgeçleri (hepsi VE ile birleşir; `total` süzülmüş sayıdır, liste en yeni önce):
  - `status` tekrarlanabilir (`status=REJECTED&status=MERGED`)
  - `priority` tekrarlanabilir (`priority=LOW&priority=HIGH`): `LOW | MEDIUM | HIGH | CRITICAL`
  - `order=newest|oldest`: açılış zamanına göre (varsayılan `newest`); başka değer → `422`
  - `sla_status=BREACHED`: listede `sla_status` rozeti `BREACHED` olanlar (çözülmüşse çözüm anına, açıksa
    şimdiki zamana göre). `AT_RISK`/`ON_TRACK` süzgeci yok → `422`.
  - `q` (en çok 100 karakter): bildirim numarası, başlık ya da konum adında geçen parça. Büyük/küçük harf ve
    Türkçe harf duyarsız (`kutuphane` = `Kütüphane`, `ışık` = `IŞIK`); `%` ve `_` düz metin sayılır.
  - `department_id`: o birime yönlendirilenler.
  - `category` tekrarlanabilir (`category=IT&category=CLEANING`).
  - `location_id`: lokasyon ve alt ağacı (bina seçilirse kat ve odaları da); başka kurumun lokasyonu → `404`.
  - `from`, `to` (`YYYY-MM-DD`, iki uç dahil): açılış günü, Türkiye saatiyle. `from` > `to` → `422 INVALID_DATE_RANGE`.
- Yeni bildirim `NEW` olarak kaydedilir ve aynı istekte `ANALYZING`'e geçer; zaman çizelgesinde `CASE_CREATED` +
  `ANALYSIS_STARTED`. Agent hattı (FAZ 5) gelene kadar `ANALYZING`'de bekler.
- Numara `CASE-000124` (PostgreSQL sequence, id'den bağımsız). Başlık boşsa açıklamanın ilk 60 karakteri; kelime ortasından kesilmez, kısaltılınca sonuna `…` eklenir.
- Başka kurumun ya da pasif lokasyon → `404`.
- Görme kapsamı (liste ve detay aynı kural): REPORTER kendi bildirimleri; STAFF kendi bildirdiği + kendisine
  atanan + departmanına yönlendirilen; MANAGER/ADMIN kurumun tümü. Kapsam dışı kayıt → `404`.
- Zaman çizelgesi: REPORTER yalnız kamuya açık olayları görür ve `metadata` boş döner. Görünenler:
  `CASE_CREATED, ANALYSIS_STARTED, AI_CLASSIFIED ("incelendi"), ROUTED ("birime yönlendirildi"), INFO_REQUESTED,
  INFO_PROVIDED, CASE_MERGED, TASK_CREATED, WORK_STARTED, WORK_COMPLETED, CASE_CLOSED, CASE_REOPENED,
  CASE_REJECTED, FEEDBACK_SUBMITTED`. Diğer agent kararları, SLA uyarıları ve yorum olayları gizli.
- Durum değişiklikleri yalnız `WorkflowService` ile (docs/WORKFLOW.md); tablo dışı geçiş → `409 INVALID_TRANSITION`.

`POST /cases` gövdesi JSON:
`{description (10–2000 karakter), location_id, title?}`; tür, birim ve öncelik kullanıcıdan istenmez (agent'lar
belirler). Fotoğraf ayrı istekle: `POST /cases/{id}/attachments` (E3-3). Yanıt `CaseRead`: `case_number`
(`CASE-000124`), `status`, özet `location`/`case_type`/`department`, zaman damgaları.

| Method | Path | Rol | Açıklama |
|---|---|---|---|
| POST | `/cases/photo-suggest` | tümü | Fotoğraftan tür önerisi (Vision Agent, multipart `file`); fotoğraf saklanmaz. 200 `{available, suggestions:[{case_type_code, name, confidence}]}` (en fazla 3; anlaşılmazsa boş liste; model yoksa `available: false`). Fotoğraf kuralları yüklemeyle aynı: boyut 413, tür/bozuk dosya 415 |
| POST | `/cases/similar` | tümü | **Bildirmeden önce tekrar kontrolü** ✅ `{description, location_id}` (`POST /cases` ile aynı kurallar) → `{items: [{case_id, case_type_name, location_name, created_at, supporters}]}`: açıklama sınıflandırılır, Duplicate Agent aynı binada son 24 saatte açılmış açık kayıtlara karşı çalışır, eşik (0,60) üstündeki en fazla 3 kayıt en benzer önce. Başkasının metni, numarası ve kimliği dönmez. Karar kaydedilmez |
| POST | `/cases/support` | tümü | **"Ben de yaşıyorum"** ✅ `{description, location_id, case_id}` → 201 `CaseRead` (`MERGED`): kişinin kendi kaydı açılır, gösterilen kayda bağlanır (tür/birim ana kayıttan, agent hattı çalışmaz), ana kaydın `duplicate_count`'u artar; ana kayıt kapanınca bildirim alır. `case_id` yalnız aynı istekle `/cases/similar`'ın göstereceği kayıtlardan biri olabilir, değilse `404` |
| POST | `/cases` | tümü | case oluştur (JSON; foto ayrı istekle) → 201 `ANALYZING`. İsteğe bağlı `Idempotency-Key` başlığı (1–100 karakter, ör. UUID): aynı kullanıcı aynı anahtarla tekrar gönderirse yeni kayıt açılmaz, ilk bildirim 201 ve `Idempotent-Replayed: true` ile döner, agent hattı ikinci kez çalışmaz; aynı anahtarla farklı açıklama/konum → 409 `IDEMPOTENCY_KEY_REUSED` |
| GET | `/cases` | M/A (tümü), R (kendi), S (kapsam) | filtre: status, priority, sla_status (BREACHED), q, department_id, category, location_id, from, to ✅ |
| GET | `/cases/mine` | tümü | kendi bildirimlerim; `/cases` ile aynı süzgeç ve `order` seçenekleri |
| GET | `/cases/{id}` | kapsam | detay (+ SLA durumu hesaplanmış) |
| GET | `/cases/{id}/events` | kapsam | zaman çizelgesi (reporter'a filtrelenmiş) |
| GET | `/cases/{id}/decisions` | M/A | agent kararları + gerekçeler (koşu sırasıyla; `run_id`, `reasons`, `output`) ✅; Türkçe başlıklar `agent_label` ("Sınıflandırma") ve `decision_label` ("Sabun bitti", "Yöneticiye iletildi"; bilinmiyorsa `null`, kod gösterilir). Sınıflandırma gerekçeleri türün adını yazar ("Model tahmini: Sabun bitti (%94)"); kod `evidence` içinde kalır |
| POST | `/cases/{id}/info` | R (sahip) | NEEDS_INFO iken `{body}` → `ANALYZING`, yanıt herkese açık yorum olarak da eklenir ✅ |
| POST | `/cases/{id}/comments` | kapsam (ADMIN hariç) | `{body, is_internal}` ✅ |
| GET | `/cases/{id}/comments` | kapsam | yorumlar (reporter iç notları görmez) ✅ |
| POST | `/cases/{id}/attachments` | kapsam (ADMIN yalnız kendi açtığı bildirime) | fotoğraf yükleme (multipart, alan adı `file`) ✅. Bildirim fotoğrafıysa yanıttan sonra fotoğraf-metin kontrolü çalışır (Photo Check Agent, AGENTS.md 4.12) |
| GET | `/cases/{id}/attachments` | kapsam | bildirimin fotoğrafları ✅ |
| GET | `/attachments/{id}` | kapsam | fotoğrafı indirme (yetki kontrollü) ✅ |
| DELETE | `/attachments/{id}` | STAFF, yalnız kendi kanıt fotoğrafı | iş sürerken (`IN_PROGRESS`) kaldırma, `204`; iş bitince `409`, başkasının ya da bildirenin fotoğrafı `404`. Kalan son kanıt yeniden kontrol edilir (AGENTS.md 4.13) ✅ |
| POST | `/cases/{id}/feedback` | R (sahip) | `{rating 1–5, comment?}` → `CaseRead` ✅ |
| POST | `/cases/{id}/reopen` | R (sahip, 72 sa) / M | `{reason}` → `CaseRead` ✅ |

### Fotoğraf ve video — ✅ uygulandı (E3-3)
- Yetki bildirimi görme kuralıyla aynı (kapsam dışı → `404`); ADMIN yükleyemez (`403`, görev ayrılığı).
  Personelin yüklediği `EVIDENCE` (iş kanıtı), diğerleri `REPORT`.
- Tür **içerikten** anlaşılır (magic bytes), dosya adına/Content-Type'a bakılmaz: yalnız JPG, PNG, WEBP →
  aksi `415 UNSUPPORTED_MEDIA_TYPE` (video için aşağıya bakın). Boyut `MAX_UPLOAD_MB` (varsayılan 10; telefon fotoğrafı 4-8 MB) → aşılırsa `413 FILE_TOO_LARGE`. Dosya deposuna ulaşılamazsa (ör. Supabase projesi durmuş) dosya veritabanındaki yedeğe (`stored_files`) yazılır ve yükleme başarılı olur; yalnız 10 MB'tan büyük video `503 STORAGE_UNAVAILABLE` döner.
- Fotoğraf sunucuda yeniden kodlanır: telefon döndürmesi uygulanır, **EXIF (GPS konumu, cihaz) silinir**.
  Sıkıştırma bombası ve bozuk dosya `415`. Bildirim başına en fazla 5 fotoğraf (`409`).
- **Video:** MP4/MOV (telefon kaydı), en fazla **30 sn** (+0,5 sn pay) → aşılırsa `422 VIDEO_TOO_LONG`,
  en fazla `MAX_VIDEO_MB` (varsayılan 50) → `413`. Süre dosyanın `moov/mvhd` kutusundan okunur (ffmpeg yok).
  Konum/üst veri kutuları (`udta`, `meta`, `uuid`) **aynı boyutta boş `free` kutusuna** çevrilir; video yeniden
  kodlanmaz, dosya oynamaya devam eder. Oynatılabilirlik sunucuda doğrulanmaz (tür içerikten, indirme `nosniff`).
  Fotoğraf ve videolar aynı 5'lik kotayı paylaşır.
- Depoda rastgele ad (`<case_id>/<32 hex>.png`); kullanıcının dosya adı yalnız gösterimde, dizin kısımları atılmış.
- İndirme `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store` ile döner. Bearer token
  gerektirdiği için `<img src>` ile değil, `fetch` + blob URL ile gösterilir.

### Yorum, puan, yeniden açma — ✅ uygulandı (E3-5)
Önce bildirimi görme kuralı (yoksa `404`), sonra işlemin rol kuralı (yoksa `403`):
- **Yorum:** ADMIN dışında bildirimi gören herkes herkese açık yorum yazar. `is_internal: true` (iç not) yalnız
  STAFF ve MANAGER yazar ve görür; reporter listede iç notları hiç görmez. Yanıtta `author_name`, `author_role`.
  Zaman çizelgesine `COMMENT_ADDED` yazılır (metin değil, yalnız yorum id'si).
- **Puan:** yalnız bildirim yapan, `CLOSED` bildirimde, son kapanıştan **72 saat** içinde, **bir kez**
  (aksi `409`). `FEEDBACK_SUBMITTED` olayı.
- **Yeniden açma:** bildirim yapan (kapanmışsa son kapanıştan 72 saat içinde → aksi `409 REOPEN_WINDOW_CLOSED`)
  ya da MANAGER (her zaman). STAFF/ADMIN `403`. Geçiş `WorkflowService` ile (`CLOSED`/`VERIFICATION` →
  `REOPENED`, aksi `409 INVALID_TRANSITION`), `reopened_count` artar, `CASE_REOPENED` olayı (gerekçe metadata'da).

## Manager işlemleri
Sözlükler (MANAGER, ADMIN; diğer roller `403`): `GET /case-types` → aktif türler `[{id, code, name, category, default_department}]`, `GET /departments` → aktif birimler `[{id, code, name}]`. Düzeltme (`override`) kodları ve atama `department_id`'si buradan seçilir.

| Method | Path | Açıklama |
|---|---|---|
| GET | `/manager/review-queue` | `ESCALATED` + (`CLASSIFIED` ve `needs_human_review`) ✅ E5-9: en kritik ve en eski önce; satır `{case, reason_code, reason, confidence, possible_duplicate_of}` (Supervisor gerekçesi; personel reddettiyse boş). E5-6: `possible_duplicate_of` = Duplicate Agent'ın "aynı sorun olabilir" dediği bildirim `{id, case_number, title}` |
| POST | `/cases/{id}/assign` | `{department_id, user_id?}` ✅ (E4-1, ayrıntı: Tasks) |
| POST | `/cases/{id}/request-info` | `{question}` ✅: `ANALYZING` → `NEEDS_INFO`, `INFO_REQUESTED` (soru metadata'da), soru `CaseRead.info_request`'te; başka durumda `409` |
| POST | `/cases/{id}/override` | `{field, corrected_value, reason}` → `decision_feedback` + `DECISION_OVERRIDDEN` ✅ E5-9: `field` = `case_type` (tür kodu, kategori de değişir) \| `priority` \| `department` (birim kodu); bilinmeyen değer `422 INVALID_OVERRIDE_VALUE`; gerekçe zorunlu; düzeltme ilgili agent'ın son kararına bağlanır; reporter bu olayı görmez |
| POST | `/cases/{id}/merge` | `{parent_case_id, reason}` ✅ E5-6: bildirim `MERGED` olur, ana bildirimin `duplicate_count`'u artar (bağlı bildirim + ona daha önce bağlananlar), iki bildirime de `CASE_MERGED` olayı; `decision_feedback`'e `field=duplicate` (agent önerisi → manager kararı, bildirim numarasıyla). Ana bildirim kendisi ya da sorunu kapanmış/bağlanmış ise `409 INVALID_MERGE_TARGET`; atanmış bildirim `409 INVALID_TRANSITION` |
| POST | `/cases/{id}/reject` | `{reason}` ✅ E5-9: `REJECTED`, kuyruktan çıkar; atanmış bildirim `409` |
| POST | `/cases/{id}/close` | `{reason}` ✅ E5-11: tamamlanan işi doğrula (`VERIFICATION` → `CLOSED`), kuyruktan çıkar; Resolution kararı varsa `decision_feedback`'e `field=resolution` (agent kararı → `RESOLVED`); başka durumda `409`. Kuyruğa `VERIFICATION` + `needs_human_review` bildirimleri de düşer (`reason_code`: `NOTE_TOO_SHORT`, `TOO_QUICK`, `NOT_DONE`…) |
| POST | `/cases/{id}/reanalyze` | pipeline'ı tekrar çalıştır |

## Tasks (Staff)
✅ **Uygulandı (E4-1, E4-2)**.
- **SLA (E4-2):** ilk atamada kural eşleşir — önce (bildirim tipi, öncelik), yoksa (varsayılan, öncelik); öncelik
  yoksa bildirim tipinin başlangıç önceliği, o da yoksa `MEDIUM`. Hedefler **bildirimin oluşturulmasından**
  ölçülür (`response_due_at`, `due_at`); yeniden atama saati sıfırlamaz. `sla_status` **okuma anında** hesaplanır:
  süre dolmuşsa `BREACHED`, kuralın eşiği (varsayılan %75) geçmişse `AT_RISK`, değilse `ON_TRACK`; çözülmüş
  işte karar çözüm anına göre verilir ve değişmez. Kural yoksa `due_at` ve `sla_status` `null`.
- **Kim görür:** STAFF kendisine atanan görevleri + departmanının **sahipsiz kuyruğunu**; MANAGER/ADMIN kurumdaki
  tüm görevleri (detay). Kapsam dışı → `404`. İşlemleri (kabul/başlat/tamamla/reddet) yalnız STAFF yapar (`403`).
- `/tasks/mine` filtresiz çağrılınca yalnız aktif görevler (`PENDING`, `ACCEPTED`, `IN_PROGRESS`) döner.
  `priority` tekrarlanabilir; sıralama varsayılanı en acil önce (SLA hedefi en yakın), `order=newest|oldest`
  verilirse bildirimin açılış zamanına göre.
- Kuyruktaki görevi **ilk kabul eden üstlenir** (`assigned_user_id` o kişi olur).
- Yanlış sırada işlem → `409 INVALID_TRANSITION` (tablo: `workflow.py` `TASK_TRANSITIONS`).
Yanıt `TaskRead`: görev + bildirim özeti (`case_number`, `title`, `description`, `location`, `priority`) ve
`due_at` / `sla_status` (`ON_TRACK` | `AT_RISK` | `BREACHED`, kural yoksa `null`). Liste SLA'ya kalan süreye
göre sıralanır (en acil üstte). `CaseRead` de `sla_status` alanını taşır.

| Method | Path | Açıklama |
|---|---|---|
| GET | `/tasks/mine` | atanan görevlerim (`status`, `priority` tekrarlanabilir; `order=newest|oldest`) |
| GET | `/tasks/{id}` | detay (+ bildirim özeti, lokasyon) |
| POST | `/tasks/{id}/accept` | `PENDING` → `ACCEPTED` |
| POST | `/tasks/{id}/decline` | `{reason}`; `PENDING`/`ACCEPTED` → `DECLINED` |
| POST | `/tasks/{id}/start` | `ACCEPTED` → `IN_PROGRESS` |
| POST | `/tasks/{id}/complete` | `{completion_note?}`; `IN_PROGRESS` → `COMPLETED` → Resolution Agent |
| POST | `/cases/{id}/attachments` | **kanıt fotoğrafı**: personelin yüklediği `EVIDENCE` olarak işaretlenir (ayrı uç yok) |

Manager ataması: `POST /cases/{id}/assign` `{department_id, user_id?}` → görev oluşur, bildirim `ASSIGNED`.
Yalnız MANAGER (rol kontrolü doğrulamadan önce, diğerleri `403`). Departman başka kurumun ya da pasif → `404`;
seçilen kişi o departmanın aktif STAFF'ı değilse `422 INVALID_ASSIGNEE`. Aktif görev varsa `CANCELLED` olur
(`TASK_REASSIGNED`), yenisi açılır. Bildirim `ANALYZING` ise önce `CLASSIFIED` olur (`ROUTED`, elle yönlendirme).

## Notifications (her rol) — ✅ uygulandı

Kişiye özel bildirimler (zil). Olay kaydı yazılırken (`WorkflowService.record`) kurallara göre üretilir
(`services/notifications.py`); olayı yapan kişi kendine bildirim almaz. E-posta/anlık bildirim yok.

| Olay | Alıcı |
|---|---|
| `TASK_CREATED` | atanan personel; görev havuzdaysa birimin bütün aktif personeli |
| `EVIDENCE_REQUESTED` | atanan personel |
| `INFO_REQUESTED`, `WORK_STARTED`, `CASE_CLOSED`, `CASE_REJECTED` | bildirim yapan |
| `CASE_MERGED` | yalnız bağlanan bildirimin sahibi (olay ana kayda da yazılır, ana kaydın sahibine bildirim gitmez) |
| `CASE_CLOSED` (ana kayıt) | ana kayda bağlı (`MERGED`) bütün bildirimlerin sahipleri, zincir dahil; bildirim kişinin kendi kaydına bağlanır (ana kaydı göremez) |
| `SLA_WARNING` (süre dolmak üzere, bir kez) | atanan personel; havuzdaysa birimin personeli |
| `SLA_BREACHED` | birimin müdürleri ve atanan personel (havuzdaysa birimin personeli) |
| `TASK_DECLINED`, `CASE_REOPENED`, `ESCALATED` (yalnız Supervisor L3/güvenlik ya da görevden ayrılan personel) | bildirimin birimindeki müdürler (yoksa kurumun müdürleri) |
| `COMMENT_ADDED` | bildirim yapan (iç not değilse) ve atanan personel |
| `TASK_REASSIGNED` | görevi elinden alınan personel (havuz göreviyse kimse) |
| `FEEDBACK_SUBMITTED` (yalnız 1–2 puan, `LOW_RATING_MAX`) | birimin müdürleri; mesajda puan yazar |
| `INFO_PROVIDED` | ek bilgiyi isteyen müdür (Supervisor istediyse kimse; hat yeniden çalışır) |

| Method | Path | Not |
|---|---|---|
| GET | `/notifications?unread_only=&page=&page_size=` | kendi bildirimleri, yeniden eskiye (`Page`) |
| GET | `/notifications/unread-count` | `{count}`; zil rozeti için |
| POST | `/notifications/{id}/read` | `204`; başkasının bildirimi `404` |
| POST | `/notifications/read-all` | `204` |

Satır: `id, case_id, event_type, case_title, message, created_at, read_at`. Metin üretim anında yazılır.
Demo geçmişi (`seeds --history`) bildirimleri okunmuş olarak yüklenir.

## Analytics (Manager/Admin)
Ortak parametreler: `from`, `to`, `department_id?`, `building_id?`

📄 **Sözleşme yayında (FAZ 6):** tüm şemalar OpenAPI'de (`KpisRead`, `TrendRead`, `CategoriesRead`, `LocationsRead`,
`ResolutionTimesRead`, `SlaRead`, `AgingRead`, `DepartmentsRead`, `RecurringRead`, `ProcessRead`, `SummaryRead`,
`AgentMetricsRead`; `backend/app/schemas/analytics.py`). ✅ işaretliler gerçek veri döner (E6-2/E6-3/E6-5); diğerleri iş
mantığı gelene kadar `501 NOT_IMPLEMENTED` döner, frontend onlar için MSW ile çalışır. `building_id` başka kurumun
lokasyonuysa `404`. Ortak kurallar: rol (yalnız MANAGER/ADMIN, diğerleri `403`) ve
parametre doğrulaması (`from` > `to` ya da 366 günden uzun dönem → `422 INVALID_PERIOD`; bilinmeyen
`granularity`/`level` → `422`). Varsayılan dönem: bugün dahil son 7 gün (Europe/Istanbul). Süreler dakika, oranlar
yüzde (0–100); veri yoksa `null` (ekran "–" gösterir). KPI kartları `{value, previous, delta_pct}`.
| Method | Path | Açıklama |
|---|---|---|
| GET | `/analytics/kpis` | ✅ KPI kartları |
| GET | `/analytics/trend?granularity=day\|week\|month` | ✅ case trendi |
| GET | `/analytics/categories` | ✅ kategori/tip dağılımı |
| GET | `/analytics/locations` | ✅ bina/kat/alan bazlı yoğunluk |
| GET | `/analytics/resolution-times` | ✅ kategori bazında avg/median/p90 |
| GET | `/analytics/sla` | ✅ SLA uyum/ihlal |
| GET | `/analytics/aging` | ✅ açık case yaş kovaları |
| GET | `/analytics/departments` | ✅ departman performansı |
| GET | `/analytics/recurring` | ✅ tekrarlayan problemler |
| GET | `/analytics/process` | ✅ event log'dan ortalama adım süreleri (darboğaz) |
| GET | `/analytics/delay-risk` | ✅ SLA gecikme riski: açık bildirimler riske göre (`risk_pct`, `level` LOW/MEDIUM/HIGH, Türkçe `factors`), `already_late` (süresi zaten aşılmış), modelin ölçümü (`model.auc`, zaman sıralı test); yeterli geçmiş yoksa `model: null` + `message`. Birim/bina filtresi listeye uygulanır, dönem filtresi kullanılmaz |
| GET | `/analytics/weekly-report` | ✅ Haftalık yönetici raporu, **PDF** (`application/pdf`, Türkçe, A4). `week`: haftanın herhangi bir günü (pazartesi-pazar haftası); boşsa son tamamlanan hafta. İçerik: yönetim özeti, temel göstergeler ve önceki hafta, birim performansı, tekrar eden sorunlar (ilk 5), şu an yüksek gecikme riskli bildirimler (ilk 5). Dosya adı `haftalik-rapor-<pazartesi>.pdf`. PDF kütüphanesi yalnız istenince yüklenir (~50 MB) |
| GET | `/analytics/process-map` | ✅ süreç madenciliği: adımlar (`activities`), doğrudan-takip okları (`edges`: sayı + ortanca bekleme dk) ve en sık 10 yol (`variants`: pay %, ortanca toplam süre); Türkçe adlar `label`/`labels` |
| POST | `/analytics/summary` | ✅ `{period: "7d"\|"30d"}` → KPI JSON + doğal dil özeti. Kurum geneli (filtre yok); girdi dashboard uçlarıyla aynı servislerden; `LLM_PROVIDER=none` iken yalnız şablon metin |

## Agents
| Method | Path | Açıklama |
|---|---|---|
| GET | `/agents/metrics` | ✅ automation, human review, classification accuracy, dup precision; agent bazında karar sayısı, ortalama güven, override oranı (hat sırasıyla) |
| GET | `/agents/decisions` | filtre: agent_name, decision, from, to |
| GET | `/agents/models` | `ml_models` listesi ve metrikleri |

## Admin
**Erişim:** tüm `/admin/*` yalnız **ADMIN** (MANAGER dahil diğer roller `403 FORBIDDEN`, giriş yoksa `401`).
Rol kontrolü girdi doğrulamasından önce çalışır. Başka kurumun kaydı `404` döner (IDOR, `services/authorization.py`).

- **Birim pasif yapılınca** açık görevleri (havuz dahil) `CANCELLED` olur, bildirimler birimsiz `ESCALATED` (gerekçe
  `DEPARTMENT_INACTIVE`) müdür kuyruğuna döner ve kurumun müdürleri bildirim alır.
- ✅ **`/admin/departments`** ve **`/admin/locations`** uygulandı: listele (`Page`), ekle (`201`), güncelle
  (`PATCH`, yalnız gönderilen alanlar). Aynı kurumda tekrar eden kod → `409 CONFLICT`. Başka kurumun kaydı → `404`.
  Lokasyon `path`'i sunucuda hesaplanır (`KMP/B/B-2`); liste ağaç sırasında (`path`'e göre) döner. Lokasyon
  taşınınca (`parent_id`) tüm alt ağacın `path`'i güncellenir; `parent_id: null` köke taşır; kendi altına
  taşıma → `422 INVALID_PARENT`. Lokasyon kodunda `/` kullanılamaz.
  **QR:** `GET /admin/locations/{id}/qr?format=svg|png` (varsayılan SVG) kapıya asılacak kodu döner; içinde
  yalnız `<uygulama adresi>/report?location=<id>` vardır (adres `PUBLIC_APP_URL`, yoksa ilk `CORS_ORIGINS`).
  Dosya adı `qr-<kod>.svg`. Okutan kişi giriş yapar; konum ve yetki sunucuda yeniden kontrol edilir.
- ✅ **`/admin/users`** uygulandı. Liste `?q=&role=&department_id=&is_active=` ile süzülür (`q`: ad soyad ya da
  e-postada, Türkçe harf ve büyük/küçük harf duyarsız; süzgeçler birlikte uygulanır, `total` süzülmüş sayıdır).
  E-posta küçük harfe çevrilip saklanır ve tüm sistemde tekildir (tekrar →
  `409 CONFLICT`); parola en az 8 karakter, yanıtta asla dönmez. Rol kuralları (ihlal → `422 INVALID_USER_ROLE`):
  `REPORTER` → `reporter_kind` zorunlu; diğer rollerde `reporter_kind` boş; `STAFF`/`MANAGER` → `department_id`
  zorunlu ve aynı kurumdan (başka kurumun departmanı → `404`). Rol değişince eski `reporter_kind` otomatik silinir.
  `is_active: false` kullanıcının **tüm oturumlarını anında kapatır**; yeniden aktifleştirmek eski oturumu geri
  getirmez. Admin kendini pasifleştiremez veya ADMIN rolünü kaldıramaz → `409 SELF_LOCKOUT`.
  **Görevden ayrılan personel:** aktif STAFF pasif yapılır, rolü değişir ya da başka birime geçerse üzerindeki açık
  görevler (`PENDING`, `ACCEPTED`, `IN_PROGRESS`) `CANCELLED` olur, bildirim `ESCALATED` (müdür kuyruğu, olay
  metadata'sında `reason: ASSIGNEE_UNAVAILABLE`, `previous_assignee_id`) ve birimin müdürü bildirim alır. Havuz
  görevleri ve bitmiş işler etkilenmez.
  **Parola sıfırlama:** `POST /admin/users/{id}/password` (`new_password`, en az 8) unutulan parolaya geçici
  parola verir; kullanıcının açık oturumları kapanır, `must_change_password: true` olur (yeni oluşturulan
  kullanıcıda da). Kullanıcı `POST /auth/password` ile kendi parolasını belirleyince bayrak kalkar. Admin kendi
  parolasını buradan sıfırlayamaz (`409 SELF_LOCKOUT`, profilden değiştirir). Denetim izinde
  `USER_PASSWORD_RESET` / `USER_PASSWORD_CHANGED` (parola ya da hash loga girmez).
  **Toplu yükleme:** `POST /admin/users/import?dry_run=true|false` (multipart: `file` CSV, `password` ortak geçici
  parola, en az 8). Sütunlar: `email, full_name, role` zorunlu; `reporter_kind` (REPORTER için STUDENT / ACADEMIC /
  PERSONNEL), `department_code` (STAFF/MANAGER için, ör. `SUPPORT_SERVICES`). Excel'in "CSV UTF-8" (virgül) ve
  Türkçe "CSV" (Windows-1254, noktalı virgül) kayıtları okunur; sütun adlarında büyük/küçük harf önemsizdir.
  **Hepsi ya da hiçbiri:** bir satır bile hatalıysa kimse eklenmez; yanıt `{created, errors: [{row, message}],
  dry_run}` her hatalı satırı Excel satır numarasıyla verir (geçersiz e-posta/rol/tür, bilinmeyen birim kodu,
  dosyada ya da sistemde kayıtlı e-posta, rol kuralı). Önce `dry_run=true` ile denenir. Yüklenenler
  `must_change_password: true` ile gelir. Sınır 1 MB / 2.000 satır (`413`, `422 INVALID_IMPORT_FILE`).
  Örnek dosya: [templates/kullanici-yukleme-ornek.csv](templates/kullanici-yukleme-ornek.csv).
- ✅ **`/admin/case-types`**: listele, ekle, güncelle. Kod (`SOAP_EMPTY` biçimi) sonradan değişmez; tekrar → `409`.
  `default_department_id` görevi alan, `secondary_department_id` yalnız bilgilendirilen birim; ikisi de aynı
  kurumdan (yoksa `404`) ve `null` ile kaldırılabilir. Diğer alanlara `null` gönderilirse değişmez.
  `base_severity` 0–100. Yeni türe **varsayılan agent politikası** da açılır (`L2_NOTIFY`, güven eşiği 0.70,
  müdür bilgilendirilir). Pasif tür sınıflandırmada ve `GET /case-types` sözlüğünde yer almaz. Not: ML modeli
  yalnız eğitildiği türleri tanır; yeni tür, model yeniden eğitilene kadar anahtar kelime kuralıyla bulunur.
- ✅ **`/admin/sla-rules`**: listele, ekle, güncelle. `case_type_id` boş → o öncelik için varsayılan kural;
  (tür, öncelik) başına tek kural (pasif olan dahil; tekrar → `409`, eskisi yeniden aktifleştirilir).
  `resolution_minutes ≥ response_minutes` (eklerken `422`, güncellemede `422 INVALID_SLA_TARGETS`);
  `warning_threshold_pct` 1–99 (varsayılan 75). Hedef (tür, öncelik) sonradan değişmez. Yeni değerler yeni
  atamalarda kullanılır; hedefi zaten hesaplanmış bildirimler değişmez.
- ✅ **`/admin/agent-policies`**: listele ve güncelle (`autonomy_level`, `min_confidence_auto` 0–1). Müdüre haber
  ayrı bir ayar değildir: `L2_NOTIFY` uygular ve haber verir, `L1` vermez, `L3` zaten müdüre gider (#93; eski
  `notify_manager` alanı kaldırıldı). Tür başına tek politika vardır ve tür eklenirken açılır; ekleme/silme yok.

Liste yanıtı `Page[T]`, `?page=&page_size=` en fazla 200. Silme yerine `is_active=false` (soft delete).
- ✅ **`GET /admin/audit-logs`** (E2-5): yukarıdaki tanımlardaki her ekleme/güncelleme aynı işlemde kaydedilir
  (`DEPARTMENT_CREATED`, `SLA_RULE_UPDATED`…). Kayıt: `action, entity_type, entity_id, actor_id, actor_name,
  before, after, ip_address, created_at`. Eklemede `before` boş, `after` tam kayıt; güncellemede ikisi de yalnız
  değişen alanlar (gerçek değişiklik yoksa kayıt yazılmaz). Parola/hash hiçbir zaman yazılmaz. En yeni önce;
  süzgeç `?entity_type=CASE_TYPE&entity_id=12` (tek kaydın geçmişi). `entity_type`: `USER, DEPARTMENT,
  LOCATION, CASE_TYPE, SLA_RULE, AGENT_POLICY`.

## Internal / Sistem
| Method | Path | Açıklama |
|---|---|---|
| GET | `/health` | liveness + DB + model yüklü mü |
| POST | `/internal/monitoring/run` | `X-Internal-Token` ile; cron yedeği | Bir izleme turu → 200 `{ran}` (`false`: tur başka sunucudaydı). `INTERNAL_TOKEN` tanımlı değilse 404, anahtar eksik/hatalıysa 401 (sabit süreli karşılaştırma). GitHub Actions `monitoring.yml` hafta içi 08–20 arası 14 dakikada bir çağırır |
| GET | `/lookups` | aktif lokasyonlar, case type'lar (form doldurma için) |
