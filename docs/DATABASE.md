# DATABASE — CampusFlow AI

PostgreSQL 16. Şema yalnızca **Alembic migration** ile değişir. Tüm PK'lar `BIGINT IDENTITY`
(dışarıya açılan referanslar için `case_number`). Zaman damgaları `TIMESTAMPTZ` (UTC saklanır,
UI'da Europe/Istanbul gösterilir). Çok kiracılığa hazırlık için ana tablolarda `organization_id` bulunur.

## 1. ER Diyagramı

```mermaid
erDiagram
    organizations ||--o{ departments : has
    organizations ||--o{ locations : has
    organizations ||--o{ users : has
    organizations ||--o{ case_types : has
    locations ||--o{ locations : parent
    departments ||--o{ users : employs
    departments ||--o{ case_types : "default owner"
    case_types ||--o{ sla_rules : "SLA per priority"
    users ||--o{ cases : reports
    case_types ||--o{ cases : classifies
    locations ||--o{ cases : "occurs at"
    departments ||--o{ cases : "routed to"
    cases ||--o{ cases : "parent (merge)"
    cases ||--o{ case_events : logs
    cases ||--o{ tasks : "resolved by"
    cases ||--o{ agent_decisions : "decided by"
    agent_decisions ||--o{ decision_feedback : "overridden by"
    cases ||--o{ comments : has
    cases ||--o{ attachments : has
    tasks ||--o{ attachments : evidence
    users ||--o{ tasks : assigned
    users ||--o{ notifications : receives
    users ||--o{ audit_logs : performs
    agent_policies }o--|| organizations : configures
    ml_models }o--|| organizations : serves
```

## 2. Enum'lar

| Enum | Değerler |
|---|---|
| `user_role` | REPORTER, STAFF, MANAGER, ADMIN |
| `reporter_kind` | STUDENT, ACADEMIC, PERSONNEL, VISITOR (afişteki QR ile giren genel ziyaretçi) |
| `location_kind` | CAMPUS, BUILDING, FLOOR, ROOM, WC, CORRIDOR, OUTDOOR, OTHER |
| `case_category` | CLEANING, CONSUMABLE, TECHNICAL, IT, INFRASTRUCTURE, SECURITY, FOOD_SERVICE, OTHER |
| `priority` | LOW, MEDIUM, HIGH, CRITICAL |
| `case_status` | NEW, ANALYZING, NEEDS_INFO, CLASSIFIED, ASSIGNED, ACCEPTED, IN_PROGRESS, RESOLVED, VERIFICATION, CLOSED, REOPENED, ESCALATED, REJECTED, MERGED |
| `task_status` | PENDING, ACCEPTED, IN_PROGRESS, COMPLETED, DECLINED, CANCELLED |
| `actor_type` | USER, AGENT, SYSTEM |
| `autonomy_level` | L1_AUTONOMOUS, L2_NOTIFY, L3_ESCALATE |

> `NEEDS_INFO` ve `MERGED` prompt'taki listeye **eklenmiştir**: Supervisor'ın `REQUEST_MORE_INFO` ve
> `MERGE_WITH_EXISTING_CASE` kararlarının karşılığı olan durumlar gerekiyordu (bkz. WORKFLOW.md).

## 3. Tablolar

### organizations
| Kolon | Tip | Not |
|---|---|---|
| id | bigint PK | |
| name | varchar(200) | |
| template_code | varchar(30) | `campus` |
| timezone | varchar(50) | `Europe/Istanbul` |
| created_at | timestamptz | |

### departments
id, organization_id FK, code (uniq/org, ör. `SUPPORT_SERVICES`), name, is_active, created_at.
Kampüs şablonunda şube müdürlüğü düzeyindedir: [DEPARTMENTS.md](DEPARTMENTS.md) bölüm 2.

### locations
| Kolon | Tip | Not |
|---|---|---|
| id | bigint PK | |
| organization_id | FK | |
| parent_id | FK locations NULL | hiyerarşi: Kampüs → Bina → Kat → Alan |
| kind | location_kind | |
| code | varchar(50) | `B-2-WCM` (org içinde unique) |
| name | varchar(200) | "B Blok 2. Kat Erkek WC" |
| path | varchar(500) | materialized path `KMP/B/B-2/B-2-WCM` (bina/kat analizi için `LIKE 'KMP/B/%'`) |
| importance_weight | smallint | 0–100, Priority Agent sinyali (amfi, laboratuvar > depo) |
| aliases | jsonb | Intake eşleştirmesi: `["b blok erkek tuvalet", "b2 wc"]` |
| is_active | bool | |

### users
id, organization_id, email (uniq), password_hash, full_name, role `user_role`, reporter_kind NULL,
department_id NULL (STAFF/MANAGER için), is_active, must_change_password (admin'in verdiği parolayla girende
true; kullanıcı kendi parolasını belirleyince false), last_login_at, created_at

### case_types
| Kolon | Tip | Not |
|---|---|---|
| id, organization_id | | |
| code | varchar(50) | SOAP_EMPTY … OUT_OF_SCOPE (19 tip, [DEPARTMENTS.md](DEPARTMENTS.md)) |
| name | varchar(100) | "Sabun Bitti" |
| category | case_category | |
| default_department_id | FK NULL | Routing Agent — birincil birim (görevi alır); OUT_OF_SCOPE/OTHER için NULL |
| secondary_department_id | FK NULL | Yalnız bilgilendirilen birim (ör. su taşkını → Destek Hizmetleri) |
| base_priority | priority | Priority Agent başlangıç sinyali |
| base_severity | smallint | 0–100 |
| is_safety_related | bool | L3 escalation tetikleyicisi |
| keywords | jsonb | Kural tabanlı sınıflandırma sözlüğü |
| is_active | bool | |

### sla_rules
id, organization_id, case_type_id NULL (NULL = kategori/default kural), priority,
response_minutes (kabul hedefi), resolution_minutes, warning_threshold_pct (ör. 75), is_active.
Unique: (organization_id, case_type_id, priority), `NULLS NOT DISTINCT` (bir öncelik için tek varsayılan kural).
Eşleşme sırası: tam eşleşme → case_type NULL + priority. Kampüs değerleri: `backend/seeds/templates/campus/sla_rules.yaml`.

### cases
| Kolon | Tip | Not |
|---|---|---|
| id | bigint PK | |
| organization_id | FK | |
| case_number | varchar(20) uniq | `CASE-000124` (sequence) |
| title | varchar(200) | Kullanıcı girer ya da Intake üretir |
| description | text | |
| reporter_id | FK users | |
| case_type_id | FK NULL | analiz sonrası dolar; manager düzeltebilir |
| category | case_category NULL | case type'tan snapshot (OTHER tipinde kategori ayrı tahmin edilebildiği için tutulur) |
| location_id | FK | |
| department_id | FK NULL | routing sonrası |
| priority | priority NULL | |
| impact_score | smallint NULL | 0–100 (Priority Agent) |
| confidence_score | numeric(4,3) NULL | Classification güveni |
| verification_score | numeric(4,3) NULL | |
| status | case_status | |
| assigned_staff_id | FK users NULL | aktif task'ın atanan kişisi (denormalize) |
| sla_rule_id | FK NULL | İlk atamada eşleşen SLA kuralı (E4-2) |
| parent_case_id | FK cases NULL | MERGED ise ana case |
| duplicate_count | int default 0 | ana case'e bağlanan bildirim sayısı |
| needs_human_review | bool | Manager inceleme kuyruğu |
| escalation_level | smallint default 0 | SLA escalation seviyesi (status'tan bağımsız) |
| created_at, classified_at, assigned_at, accepted_at, started_at, resolved_at, verified_at, closed_at | timestamptz | |
| due_at | timestamptz NULL | SLA çözüm hedefi |
| response_due_at | timestamptz NULL | SLA kabul hedefi |
| reopened_count | int default 0 | |
| satisfaction_rating | smallint NULL | 1–5, reporter geri bildirimi |
| satisfaction_comment | text NULL | |
| info_request | text NULL | NEEDS_INFO iken reporter'a sorulan soru; yanıtlanınca boşalır (geçmişi `case_events`'te) |
| is_seed | bool default false | demo verisini ayırt etmek için |

Index'ler: `(organization_id, status)`, `(location_id, case_type_id, created_at)` (recurring + duplicate),
`(department_id, status)`, `(reporter_id, created_at desc)`, `(due_at) WHERE status NOT IN (terminal)`.

### case_events (append-only)
id, case_id, event_type varchar(50), actor_type, actor_id NULL, agent_name NULL,
from_status NULL, to_status NULL, occurred_at, metadata_json jsonb.
Index: `(case_id, occurred_at)`, `(event_type, occurred_at)`. UPDATE/DELETE uygulama katmanında yasak.

### tasks
id, case_id, department_id, assigned_user_id NULL, title, status `task_status`, created_at,
accepted_at, started_at, completed_at, completion_note, declined_reason NULL.
MVP kuralı: bir case'in aynı anda en fazla **1 aktif** task'ı olur (partial unique index).

### agent_decisions
| Kolon | Not |
|---|---|
| id, case_id, run_id (uuid) | aynı pipeline koşusunun kararları gruplanır |
| agent_name | `classification`, `priority`… |
| decision | kısa karar kodu: `SOAP_EMPTY`, `AUTO_ASSIGN`… |
| confidence | numeric(4,3) NULL |
| reason_json | jsonb — yapılandırılmış gerekçe (sinyaller, katkılar, eşleşen kurallar) |
| input_snapshot | jsonb — agent'a verilen girdi (tekrar üretilebilirlik) |
| output_json | jsonb — tam Pydantic çıktısı |
| model | `tfidf-logreg@2026.10.1`, `rules@1.0`, `ollama:qwen2.5:3b` |
| latency_ms | int |
| created_at | |

✅ E5-8a: tablo ve `repositories/agent_decision_repository.py` (`record`, `list_for_case`). Kayıt append-only;
`created_at` uygulama saatinden (Clock) yazılır.

### decision_feedback
id, decision_id FK, case_id, user_id (manager), field (`case_type`, `priority`, `department`, `duplicate`),
original_value, corrected_value, reason, created_at.
✅ E5-9: değerler kod olarak saklanır (`SOAP_EMPTY`, `HIGH`, `SUPPORT_SERVICES`); `decision_id` agent hattı kapalıyken
yapılan düzeltmede boştur. ✅ E5-6: `duplicate` = manager birleştirmesi; değerler bildirim numarası (agent'ın önerdiği ana bildirim → manager'ın seçtiği), Duplicate Agent kararına bağlı. ✅ E5-11: `resolution` = manager doğrulayıp kapattı (`NEEDS_MORE_EVIDENCE`/`REOPEN` → `RESOLVED`).
→ *Decision override rate* ve modelin yeniden eğitimi için **etiketli veri kaynağı**.

### agent_policies
id, organization_id, scope (`CATEGORY`/`CASE_TYPE`), category NULL, case_type_id NULL,
autonomy_level, min_confidence_auto numeric (ör. 0.70), is_active. (`notify_manager` 25 Ekim'de kaldırıldı: müdüre haber
L2_NOTIFY seviyesinin kendisi.)
✅ E5-8a: kapsam ile hedef tutarlılığı CHECK ile (CASE_TYPE → case_type_id, CATEGORY → category), aynı kapsam
için tek satır (NULL'lar eşit sayılır). Kampüs seed'i tür başına bir CASE_TYPE satırı yazar.

### ml_models
id, organization_id, name (`classifier`), version, algorithm, metrics_json (accuracy, macro_f1,
confusion matrix), trained_at, dataset_hash, artifact_path, is_active.

### refresh_tokens
id, user_id FK users, token_hash char(64) **unique** (sha256; ham token saklanmaz), family_id uuid (aynı girişten
rotasyonla doğan kayıtlar = bir oturum; indeksli), created_at, expires_at,
revoked_at NULL, replaced_by_id FK refresh_tokens NULL (rotasyonla iptal edildiyse yerine gelen kayıt;
çıkış/toplu iptalde NULL — eşzamanlı istek toleransı bunu kullanır). Rotasyonda eski kayıt `revoked_at` alır, yenisi eklenir; iptal edilmiş kayıt tekrar
kullanılırsa o oturumun (`family_id`) açık kayıtları iptal edilir, diğer cihazlar etkilenmez (bkz. API.md "Auth"). Süresi dolan kayıtların
temizliği Monitoring turunda yapılır: süresi dolduktan 7 gün sonra silinir (docs/DEPLOYMENT.md "Veri saklama").

### stored_files
Dosya deposuna (bucket) ulaşılamadığı anda yüklenen dosyanın yedeği; depo çalışırken boş kalır.

| Alan | Tip | Not |
|---|---|---|
| key | varchar(255) PK | `attachments.storage_key` ile aynı anahtar |
| data | bytea | en fazla 10 MB |
| created_at | timestamptz | |

### notifications
id, user_id FK users, case_id FK cases (indeksli), event_type varchar(50), case_title varchar(200) (üretim anındaki
başlık), message varchar(300), read_at NULL, emailed_at NULL (bildirim e-postası gönderildi; DEPLOYMENT.md
"E-posta"), created_at. İndeksler: `(user_id, created_at DESC)` liste, kısmi
`(user_id) WHERE read_at IS NULL` okunmamış sayısı. Kurallar: docs/API.md "Notifications".

### comments
id, case_id, author_id, body, is_internal (staff/manager notu, reporter görmez), created_at

### attachments
id, case_id, task_id NULL, uploaded_by, kind (`REPORT`/`EVIDENCE`), storage_key, original_name,
mime_type, size_bytes, sha256, created_at

### audit_logs
id, organization_id, user_id, action (`USER_CREATED`, `SLA_RULE_UPDATED`…), entity_type, entity_id,
before_json, after_json, ip_address, created_at
✅ E2-5: yalnız ekleme. Admin tanımları (kullanıcı, birim, lokasyon, bildirim türü, SLA kuralı, agent
politikası) değişince aynı transaction'da yazılır; güncellemede before/after yalnız değişen alanlar.
İndeksler: (organization_id, created_at), (organization_id, entity_type, entity_id).

## 4. Veri Bütünlüğü Kuralları

- `case_events` ve `agent_decisions` append-only.
- Status değişikliği yalnızca `WorkflowService.transition()` üzerinden; aynı transaction'da event yazılır.
- Migration'lar geri alınabilir (`downgrade`) yazılır; veri silen migration kullanıcı onayı olmadan çalıştırılmaz.
- Seed idempotent: doğal anahtarlarla (`code`, `email`) upsert; demo case'leri `is_seed=true` ile işaretli
  ve sabit random seed ile üretilir.
