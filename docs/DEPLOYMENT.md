# DEPLOYMENT — Ortamlar, Git Workflow, CI/CD

## 1. Ortamlar

| | LOCAL | STAGING | PRODUCTION |
|---|---|---|---|
| Branch | feature/* | `develop` | `main` |
| Çalıştırma | Docker Compose (frontend, backend, postgres) | Otomatik deploy (develop merge) — Vercel + Render + Neon | Deploy (main merge + manuel onay) — Vercel + Render + Neon |
| Veritabanı | Lokal container | Ayrı DB (demo/seed verisi) | Ayrı DB (seed: yalnız template, demo verisi yok ya da ayrıca kararlaştırılır) |
| AI | `AI_MODE=ml`, Ollama opsiyonel | `AI_MODE=ml`, `LLM_PROVIDER=none` | aynı |
| Dosya | `./storage` volume | S3-uyumlu (ör. Supabase Storage) bucket `staging` | ayrı bucket |

### 1.1 Barındırma kararı ve zamanlama

**Karar (FAZ 1 sonrası):** Frontend → **Vercel** (Hobby) · Backend → **Render** (ücretsiz web service, Docker) ·
PostgreSQL → **Neon** (ücretsiz). Staging ve production **ayrı Neon projesi/DB** kullanır; aynı veritabanını
paylaşmaz. Render'ın kendi ücretsiz Postgres'i süreli olduğu için veritabanı Neon'da tutulur.

**Zamanlama:** Staging, planda son haftalara bırakılmaz; **FAZ 3 ile birlikte (hafta 4–5)** kurulur (backlog E7-3a).
Gerekçe: env/CORS/migration sorunlarını erken görmek ve danışmana her an açılabilir bir demo linki sunmak.
Production (E7-3) hafta 11'de, staging birkaç hafta sorunsuz çalıştıktan sonra açılır.

| | Staging | Production |
|---|---|---|
| Tetikleyici | `develop`'a merge | `main`'e merge + GitHub Environment `production` manuel onayı |
| Frontend | Vercel projesi `campusflow-staging` (production branch: `develop`) | Ayrı Vercel projesi (production branch: `main`) |
| Backend | Render servisi `campusflow-api-staging` | Render servisi `campusflow-api` |
| Veritabanı | Neon projesi `campusflow-staging` | Neon projesi `campusflow-prod` |
| Veri | Demo seed | Yalnız template seed |

**Ücretsiz plan kısıtları ve karşılıkları** (koşullar değişebilir; kurulum günü sağlayıcıların güncel limitleri kontrol edilir):

| Kısıt | Etki | Karşılık |
|---|---|---|
| Render boştayken uyur (15 dk) | İlk istek 30–100 sn sürer (16 Ekim: 97 sn), bu sürede istek zaman aşımına düşebilir; in-process scheduler durur | SLA durumu okuma anında hesaplanır (ARCHITECTURE §6); gerekirse GitHub Actions cron `POST /internal/monitoring/run`; **sunumdan önce servis bir kez açılıp uyandırılır** |
| RAM ~512 MB | Büyük modeller sığmaz | TF-IDF + LogisticRegression yeterli; `EMBEDDINGS_ENABLED=false` |
| Yerel LLM yok | Ollama canlıda çalışmaz | `LLM_PROVIDER=none` ile tam çalışır (ADR-2) |
| Supabase 7 gün boş kalınca durur | Fotoğraf yüklenemez; yalnız proje sahibi uyandırabilir (6 ve 12 Aralık'ta yaşandı) | Yükleme veritabanındaki yedeğe yazılır (`FallbackStorage`, en fazla 10 MB); izleme turu her çağrıda depoya dokunur (`keep_alive`) |
| Kalıcı disk yok | Yüklenen fotoğraflar yeniden başlatmada kaybolur | `STORAGE_BACKEND=s3` (S3-uyumlu bucket, ör. Supabase Storage) |

**Kurulum adımları (E7-3a, 04.10.2026'da uygulandı):**

1. *(Bahadır)* Vercel, Render ve Neon hesaplarını GitHub ile açar; repoya erişim verir. Hesap açma ve giriş
   işlemleri kişinin kendisi tarafından yapılır.
2. **İmaj:** `backend/Dockerfile` tek imaj. Yerelde docker-compose kendi komutunu (`--reload`) verir; Render
   Dockerfile'daki `CMD` ile başlar: önce `alembic upgrade head` (ücretsiz planda deploy öncesi komut yok;
   migration idempotent), sonra uvicorn Render'ın `PORT` değişkeninde, `--proxy-headers` ile (https → Secure çerez).
   Ayrı `deploy-staging.yml` gerekmez: Render ve Vercel GitHub entegrasyonuyla `develop`'a her merge'de kendileri deploy eder.
3. **Neon:** proje `campusflow-staging`, bölge **AWS Europe Central 1 (Frankfurt)**. Bağlantı adresi Neon'un verdiği
   gibi (`postgresql://…?sslmode=require`) Render'a `DATABASE_URL` olarak yapıştırılır; uygulama psycopg sürücüsünü
   kendisi ekler (`core/config.py`).
4. **Render Web Service:** repo `BITIRME_PROJESI`, branch `develop`, Root Directory `backend`, Runtime **Docker**,
   Region **Frankfurt**, Instance **Free**, Health Check Path `/api/v1/health`, Auto-Deploy açık. Ad:
   `campusflow-api-staging`. Env:

   | Değişken | Değer |
   |---|---|
   | `ENVIRONMENT` | `staging` |
   | `DATABASE_URL` | Neon bağlantı adresi (secret) |
   | `JWT_SECRET` | Render'ın **Generate** düğmesiyle rastgele (secret) |
   | `CORS_ORIGINS` | Vercel staging adresi (rewrite ile gerekmez; doğrudan erişim için). Konum QR kodları da bu adrese gider (`PUBLIC_APP_URL` verilmezse ilki) |

5. **Vercel:** repo, Root Directory `frontend`, **Production Branch = `develop`** (bu proje staging'dir; production
   için ayrı Vercel projesi `main`'i izler). Env:

   | Değişken | Değer |
   |---|---|
   | `BACKEND_ORIGIN` | Render servisinin adresi, sonunda `/` olmadan: `https://campusflow-api-staging-rpwx.onrender.com` (Render ada rastgele bir ek koyar; `-rpwx` olmadan adres bize ait değildir) |
   | `NEXT_PUBLIC_API_URL` | `/api/v1` |
   | `NEXT_PUBLIC_API_MOCKING` | `disabled` |

   **Neden doğrudan Render adresi değil:** giriş çerezi `SameSite=Strict`; Vercel ve Render farklı siteler olduğu için
   tarayıcı çerezi göndermez, oturum yenilenemez. `frontend/next.config.ts` `/api/v1/*` isteklerini
   `BACKEND_ORIGIN`'e aktarır; tarayıcı tek site görür. Yerelde `next start` ile doğrulandı: giriş çerezi frontend
   adresinden geldi, `/auth/refresh` 200 döndü.
6. **Demo verisi (tek seferlik):** kendi terminalinizde, Neon adresini komuta yazarak (sohbete/repoya yapıştırmadan):

   ```bash
   docker compose run --rm -e ENVIRONMENT=staging -e DATABASE_URL="<Neon adresi>" -e JWT_SECRET="<32+ karakter rastgele>" -e SEED_DEMO_PASSWORD="<yeni parola>" backend sh -c "alembic upgrade head && python -m seeds.run --demo --history"
   ```

   ⚠️ `SEED_DEMO_PASSWORD` için `.env.example`'daki yerel değeri **kullanmayın**: o değer public repoda yazılı, staging
   ise internete açık; demo admin hesabını herkes açabilir. Staging parolası yalnız ekipte paylaşılır.
7. **Bilinen kısıt:** `STORAGE_BACKEND=local`; Render diski kalıcı değil, yüklenen fotoğraflar her deploy/yeniden
   başlatmada silinir. Staging için kabul edildi. Production `STORAGE_BACKEND=s3` ile çalışır (S3 uyumlu bucket;
   `app/storage` `S3Storage`, boto3). Önerilen: Supabase Storage (ücretsiz 1 GB, kart istemez) → bucket `campusflow-prod`
   (private) → Project Settings → Storage → S3 Connection: endpoint ve bölge, "New access key" ile anahtar çifti.
   Bu dört değer yalnız Render'ın env ayarlarına girilir (`S3_*`, bölüm 2).
8. Secret'lar yalnız sağlayıcıların env ayarlarında tutulur; repoya ve sohbete yazılmaz.

**Uyku ve izleme (`monitoring.yml`):** ücretsiz sunucu uyurken uygulama içindeki izleme döngüsü durur. GitHub Actions hafta içi 08:00–20:00 (TR) arası 14 dakikada bir `POST /api/v1/internal/monitoring/run` çağırır: SLA uyarı/aşım olayları zamanında yazılır, sunucu da uyanık kalır. İki servis için ayda ~530 saat (Render ücretsiz: 750). Kurulum:

1. Rastgele bir anahtar üretin (en az 32 karakter; ör. Render'ın Generate düğmesi) ve Render servisine `INTERNAL_TOKEN` olarak girin.
2. GitHub → Settings → Secrets and variables → Actions: **Secrets** sekmesine `STAGING_INTERNAL_TOKEN` (aynı anahtar), **Variables** sekmesine `STAGING_API_URL` = Render adresi (sonunda `/` olmadan). Production için `PRODUCTION_*`.
3. Actions → Monitoring → **Run workflow** ile bir kez elle deneyin; yanıt `{"ran":true}`.

Anahtar ya da adres tanımlı değilse o ortam atlanır; `INTERNAL_TOKEN` verilmezse uç 404 döner.

**Production ilk yönetici (E7-3):** production'a demo kullanıcı yüklenemez (`seeds.run --demo` reddedilir). Veritabanı hazırlanırken kampüs şablonu yüklenir ve ilk ADMIN `scripts.create_admin` ile açılır; parola komut satırına yazılmaz, iki kez sorulur (ya da `ADMIN_PASSWORD`). Diğer kullanıcıları bu yönetici Yönetim ekranından ekler.

```bash
docker compose run --rm -it -e ENVIRONMENT=production -e DATABASE_URL="<prod Neon adresi>" -e JWT_SECRET="<32+ karakter rastgele>" backend sh -c "alembic upgrade head && python -m seeds.run && python -m scripts.create_admin --email <e-posta> --name '<Ad Soyad>'"
```

### E-posta

Zil bildirimleri e-postayla da gider (`services/notification_mailer.py`). Render'ın ücretsiz planı SMTP portlarını
kapattığı için gönderim **HTTPS API** ile yapılır (Brevo: ücretsiz katmanda günde 300 e-posta, alan adı gerekmez).
Varsayılan **kapalı**; kapalıyken sistem zil bildirimleriyle eksiksiz çalışır.

- **Ne zaman:** izleme turunda (uygulama içinde 5 dk'da bir, uyurken GitHub Actions tetikler). Bildirim olay kaydıyla
  aynı transaction'da yazılır, e-posta oraya konmaz: sağlayıcı yavaşlarsa kullanıcının isteği beklemez.
- **Hangileri:** son 1 günün, okunmamış ve henüz gönderilmemiş bildirimleri, aktif kullanıcılara; bir turda en
  fazla 50. Kullanıcı bildirimi uygulamada okuduysa e-posta gitmez. Sağlayıcı hata verirse tur durur, kalanlar
  sonraki tura kalır.
- **İçerik:** resmi dil; role göre hitap ("Sayın Kullanıcımız / Personelimiz / Yöneticimiz"), bildirim cümlesi, bildirimin
  başlığı, kişinin rolüne göre kaydın bağlantısı (`PUBLIC_APP_URL`), "Saygılarımızla" ve kurum imzası.

**Açmak (Brevo):**
1. brevo.com'da ücretsiz hesap aç → **Senders, Domains & Dedicated IPs → Senders → Add a sender**: gönderen
   e-posta (örn. kendi Gmail adresin) → gelen doğrulama e-postasındaki bağlantıya tıkla.
2. **SMTP & API → API Keys → Generate a new API key** → anahtarı kopyala.
3. Render → servis → **Environment**: `EMAIL_PROVIDER=brevo`, `BREVO_API_KEY=<anahtar>`, `EMAIL_FROM=<doğrulanan
   adres>`, (isteğe bağlı) `EMAIL_FROM_NAME=BakırçayFlow`. `PUBLIC_APP_URL` sitenin adresi olmalı (bağlantılar).
   Kaydedince servis yeniden başlar. `EMAIL_PROVIDER=brevo` iken anahtar ya da adres eksikse uygulama açılmaz
   (yanlış ayar sessizce e-postasız çalışmasın).

### Veri saklama

İzleme turu (5 dakikada bir) yalnız artık işe yaramayan satırları siler (`services/retention.py`):
- `refresh_tokens`: süresi dolduktan 7 gün sonra (dolmuş token kullanılamaz; 7 gün, yeni dolmuş bir token tekrar
  gelirse çalınma tespitinin kaydı bulabilmesi için).
- `notifications`: okunmuş ve 90 günden eski olanlar. Okunmamış bildirim silinmez.

Bildirimler (`cases`), olaylar (`case_events`), agent kararları ve denetim izi (`audit_logs`) silinmez: tez
analizleri ve hesap verebilirlik için gerekir. Neon ücretsiz katman 0,5 GB; bu tablolar yıllarca bu sınırın
altında kalır.

## 2. Ortam Değişkenleri

`.env.example` repoda, gerçek `.env` dosyaları `.gitignore`'da. Staging/prod değerleri GitHub
Environments secrets ve hosting sağlayıcısının env ayarlarında tutulur.

```
# backend
ENVIRONMENT=local                # local|staging|production
DATABASE_URL=postgresql+psycopg://campusflow:campusflow@db:5432/campusflow
JWT_SECRET=change-me
JWT_ACCESS_TTL_MIN=30
JWT_REFRESH_TTL_DAYS=7
SEED_DEMO_PASSWORD=                # yalniz seeds.run --demo; production'da --demo reddedilir
CORS_ORIGINS=http://localhost:3000
STORAGE_BACKEND=local            # local|s3 (s3 secilince asagidaki dordu zorunlu; eksikse uygulama acilmaz)
STORAGE_LOCAL_PATH=/app/storage
S3_BUCKET=
S3_ENDPOINT_URL=                 # Supabase: https://<proje>.storage.supabase.co/storage/v1/s3 ; AWS icin bos
S3_REGION=auto                   # Supabase: projenin bolgesi (or. eu-central-1)
S3_ACCESS_KEY_ID=
S3_SECRET_ACCESS_KEY=            # secret; loglara ve ayar ciktisina yazilmaz
MAX_UPLOAD_MB=10                 # fotograf (telefon fotografi 4-8 MB)
MAX_VIDEO_MB=50                  # 30 sn video
DEMO_LOGIN_ENABLED=false         # true: afisteki QR (/demo) sifresiz ogrenci hesabi acar; sergi bitince kapat
AGENTS_ENABLED=true              # false: agent hatti kapali, bildirim manager'i bekler (acil durum anahtari)
MONITORING_ENABLED=true          # Monitoring Agent: uygulama icinde periyodik tur (SLA, takilan bildirimler)
MONITORING_INTERVAL_SECONDS=300  # tur araligi; birden fazla sunucuda turu advisory lock alan tek sunucu yapar
INTERNAL_TOKEN=                  # 32+ karakter; POST /internal/monitoring/run anahtari (bossa uc 404). Secret
AI_MODE=ml                       # rules|ml|ml_llm
CLASSIFIER_MODEL_PATH=/app/models/campus/classifier.joblib
EMBEDDINGS_ENABLED=false
LLM_PROVIDER=none                # none|ollama
OLLAMA_URL=http://host.docker.internal:11434
OLLAMA_MODEL=qwen2.5:3b
INTERNAL_API_TOKEN=change-me
N8N_WEBHOOK_URL=
SCHEDULER_ENABLED=true
# frontend
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

> Not: Prompt'taki `AI_API_KEY` ücretli API kullanılmadığı için **gerekmez**; yerine yukarıdaki yerel AI ayarları var.

## 3. Git Workflow

```mermaid
gitGraph
    commit id: "init"
    branch develop
    checkout develop
    branch feature/case-workflow
    commit id: "state machine"
    commit id: "tests"
    checkout develop
    merge feature/case-workflow tag: "staging deploy"
    checkout main
    merge develop tag: "v0.1 prod"
```

- Branch'ler: `main` (production), `develop` (staging), `feature/<kısa-ad>`, `fix/<kısa-ad>`, `chore/<kısa-ad>`.
- Branch koruması iki ruleset ile yapılır:

| | `protect-develop` (staging) | `protect-main` (production) |
|---|---|---|
| Direkt push | ❌ (PR zorunlu) | ❌ (PR zorunlu) |
| Onay | **Gerekmez** — PR sahibi CI yeşilse kendisi merge eder | **1 onay, Code Owner (@bahadirgokturk)** |
| Silme / force push | ❌ | ❌ |
| Merge yöntemi | Squash | Merge commit (develop geçmişi korunur) |
| Bypass | Yok | Repository admin — *For pull requests only* (sahip kendi release PR'ını onaylayamadığı için) |

- Gerekçe: `develop` test ortamıdır; hız önemli, güvenceyi CI sağlar. Canlıya geçiş (`develop → main`) tek
  kontrollü kapıdır ve proje sahibinin onayını ister.
- PR'lara ekip üyelerinin yorum bırakması teşvik edilir (bilgi paylaşımı), ama `develop` için zorunlu değildir.
- Akış: feature → PR `develop` → CI → staging deploy → ekip testi → PR `develop → main` → production deploy.
- Commit formatı: Conventional Commits (`feat(cases): add transition table`, `fix:`, `test:`, `docs:`, `chore:`).
- PR şablonu: amaç, değişiklik, test kanıtı, ekran görüntüsü (UI), doküman güncellendi mi, migration var mı.
- Kritik PR'lar (workflow, auth, agents, migration) merge'den önce farklı sorumluluk alanından bir ekip üyesine gösterilir.
- Sürüm etiketi: her production release `vX.Y.Z` tag.

## 4. CI/CD (GitHub Actions)

**`ci.yml` — her PR'da (develop/main hedefli):**
| Job | Adımlar |
|---|---|
| backend | `ruff check`, `ruff format --check`, `mypy app`, `pytest` (Postgres service container), `alembic upgrade head` doğrulama |
| ai | `ruff`, `pytest` (generator + agent unit testleri), küçük veriyle eğitim smoke testi |
| frontend | `npm ci`, `eslint`, `tsc --noEmit`, `vitest run`, `next build` |
| e2e | Playwright, sahte API ile ekran senaryoları (backend gerekmez) |
| e2e-real | Postgres + migration + seed + backend; Playwright ana senaryo ve alternatifler gerçek agent kararlarıyla (`docs/TESTING.md`) |

**`deploy-staging.yml`:** `develop` push → image build → migration → deploy → smoke (`/health`).
**`deploy-production.yml`:** `main` push → GitHub Environment `production` (manuel onay) → migration → deploy → smoke.

Migration kuralı: veri silen/destructive migration production'a ekip onayı olmadan çıkmaz; önce staging'de test edilir.

## 5. Yerel Geliştirme

```bash
cp .env.example .env
docker compose up --build -d
docker compose exec backend alembic upgrade head
cd frontend && npm ci && npm run dev
```

| Servis | Adres | Not |
|---|---|---|
| frontend | http://localhost:3000 | **Docker dışında** `npm run dev`. Windows/macOS bind mount'larında Turbopack dosya değişikliklerini alamıyor; Next.js dokümanı da geliştirmede Docker'sız çalışmayı öneriyor. Varsayılan env: `frontend/.env.development` |
| backend | http://localhost:8000/docs | `uvicorn --reload`; sağlık: `/api/v1/health` (DB yoksa 503) |
| db | localhost:5433 | PostgreSQL 16, `pgdata` volume. Her geliştiricinin **kendi** DB'si vardır; ortak DB yoktur. Host portu `POSTGRES_HOST_PORT` ile değişir (kurulu bir PostgreSQL 5432'yi kullandığı için 5433) |

- Backend testleri konteynerde: `docker compose exec backend pytest`. Integration testleri geliştirme
  DB'sine dokunmaz; aynı sunucuda `<db>_test` veritabanını oluşturup kullanır.
- Seed: `docker compose exec backend python -m seeds.run --demo` (kampüs şablonu + demo kullanıcıları,
  tekrar çalıştırmak güvenli). Ayrıntı ve demo hesapları: [backend/seeds/README.md](../backend/seeds/README.md).
  `--demo` production'da reddedilir; staging'de `SEED_DEMO_PASSWORD` Render panelinden verilir.
- Backend Dockerfile'ı şimdilik geliştirme imajıdır; backend ve frontend production imajları staging kurulumunda (E7-3a) yazılır.

> ⚠️ Repo **OneDrive/Dropbox** altında olmamalı: `node_modules` ve Postgres volume'ları senkronizasyonda
> ciddi yavaşlık ve dosya kilidi hatalarına yol açar. `C:\dev\campusflow` gibi bir klasör kullanın.
