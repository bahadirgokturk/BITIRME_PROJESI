# EXPERIMENTS — Akademik deney sonuçları (RQ1–RQ5)

PROJECT_PLAN E7-4. Araştırma soruları ve ölçütler: [ANALYTICS.md](ANALYTICS.md) bölüm 5. Bu belge ölçülen
sayıları, nasıl ölçüldüklerini ve sınırlılıklarını bir arada tutar. Tezdeki tablolar buradan alınır.

| RQ | Soru (kısa) | Veri | Durum |
|---|---|---|---|
| RQ1 | Kendi modelimiz türü ne kadar doğru buluyor? | Sentetik (şablon bazlı CV) + gerçek test seti | ✅ (gerçek n = 122, κ = 0,84) |
| RQ2 | Kurala dayalı yönlendirme doğru birime gidiyor mu? | Gerçek test seti + demo geçmişi | ✅ |
| RQ3 | Agent'lar insan müdahalesini ne kadar azaltıyor? | Demo geçmişi | ✅ |
| RQ4 | Tekrarlayan sorunlar ve darboğazlar görünür mü? | Demo geçmişi (gömülü örüntüler) | ✅ 4/4 |
| RQ5 | Süreler ve SLA olay kaydından güvenilir ölçülebiliyor mu? | Demo geçmişi | ✅ %100 uyum |

## 0. Deney ortamı

- **Demo geçmişi:** `python -m seeds.run --demo --history` (seeds/history.py). Veri elle yazılmaz: simülasyon
  saati 60 gün geriden ilerler, bildirimler **gerçek agent hattından** geçer, personel gerçek görev servisiyle
  kabul edip tamamlar, Monitoring ve Resolution çalışır. Belirlenimci (sabit tohum).
- **Dönem:** 31.08.2026 – 30.10.2026 (61 gün). 532 bildirim kaydı; dönem filtresinde 484 bildirim,
  435 kapanan, 29 açık; 96 bildirim mükerrer olarak birleştirildi.
- **Ölçüm:** uygulamanın kendi analitik uçları (`/api/v1/analytics/*`, `/api/v1/agents/metrics`) admin
  olarak, `from=2026-08-31&to=2026-10-30` ile. RQ5 için ayrıca yalnız `case_events` tablosundan bağımsız SQL.
- **Ölçüm tarihi:** 05.12.2026, develop `3aaa973`. Gerçek veri (RQ1–RQ2): 06.12.2026.

**Geçerlilik uyarısı:** Demo geçmişi gerçek sistem davranışıdır ama senaryosu (bildirim cümleleri, birim
hızları, gömülü örüntüler) [seeds/demo/history.yaml](../backend/seeds/demo/history.yaml) dosyasında ekipçe
tasarlanmıştır. RQ3–RQ5 sonuçları "sistem bu ölçümleri doğru üretebiliyor mu?" sorusunun cevabıdır;
gerçek kampüsteki iş yükünü temsil ettiği iddia edilmez.

## RQ1 — Sınıflandırma doğruluğu

**Sentetik veride (model v1, `ai/models/classifier/v1/metrics.json`):** 19 tür × 160 = 3.040 örnek,
**şablon bazlı 5 katlı çapraz doğrulama** (model test cümlesinin şablonunu hiç görmez).

| Ölçüt | Değer |
|---|---|
| Accuracy | **0,821 ± 0,031** |
| Macro-F1 | **0,815 ± 0,033** |
| Tek tahmin gecikmesi | p50 14,8 ms, p95 23,9 ms (CPU) |
| En zayıf türler (F1) | OTHER 0,59 · ELECTRICAL_FAILURE 0,65 · SECURITY_INCIDENT 0,67 · CAFETERIA_ISSUE 0,70 · FURNITURE_DAMAGE 0,72 |

Karışanlar: güvenlik ↔ kayıp eşya, bahçe ↔ su. Karışıklık matrisi ve grafikler: `ai/models/classifier/v1/report.html`.

**Sistem içinde (iyimser):** demo geçmişinde müdürün düzeltmediği tahmin doğru sayılırsa sınıflandırma
doğruluğu **%99,1**, düzeltme oranı **%0,4**. Gerçek tür etiketi saklanmadığı için bu sayı tezde asıl
sonuç olarak kullanılmaz ([ANALYTICS.md](ANALYTICS.md) "Classification accuracy").

**Gerçek veride (asıl sonuç).** Test seti, Google Form'la öğrencilerden toplandı: 110 yanıtta
129 cümle. Anlamsız ya da sorun içermeyen 7 cümle çıkarıldı, **n = 122** kaldı. İki etiketleyici
birbirini görmeden 19 türden birini seçti. Etiketleyici A Claude'dur (yapay zekâ asistanı), etiketleyici
B ekipten bir insandır.

- **Uyum:** 122 cümlede 105 anlaşma, **Cohen's κ = 0,84** (güçlü uyum).
- **Hakem:** 17 anlaşmazlığı Claude, katalog tanımlarına göre karara bağladı. Örnek: "telefon çekmiyor"
  OTHER sayıldı çünkü Wi-Fi değildir; "kafeler yetersiz" OUT_OF_SCOPE sayıldı çünkü bir arıza değil,
  kapasite talebidir.
- **Liste eksiği:** B'nin listesinde SOAP_EMPTY yoktu, B bunu elle yazdı. Listede olmayan serbest
  yazımlar tek kuralla koda çevrildi: çoklu etikette ilk tür alındı, yeni tesis talebi OUT_OF_SCOPE,
  katalogda karşılığı olmayan arıza OTHER sayıldı.
- **Veri gizliliği:** form verisi açık repoya girmez. Komutlar: [ai/README.md](../ai/README.md)
  "Gerçek veriyle ölçüm (RQ1)".

| Yöntem (n = 122) | Doğruluk | Macro-F1 |
|---|---|---|
| Anahtar kelime (temel) | %69,7 | %57,5 |
| **TF-IDF + LR (model v1)** | **%70,5** | %48,6 |
| Model, yalnız tesis sorunları (OTHER ve OUT_OF_SCOPE hariç, n = 98) | **%87,8** | — |

| Güven eşiği | Otomatik giden | Otomatiklerin doğruluğu | Müdüre giden |
|---|---|---|---|
| 0,50 | %85,2 | %78,8 | %14,8 |
| **0,70 (sistem)** | **%77,9** | **%81,0** | **%22,1** |
| 0,85 | %60,7 | %89,2 | %39,3 |
| 0,95 | %41,0 | %96,0 | %59,0 |

**Yorum:**

1. **Model sınıfı ağırlıklı türlerde güçlü:** tuvalet kâğıdı F1 1,00 (24 örnek), Wi-Fi 0,97 (29),
   turnike 1,00 (4), sabun 0,86 (3), alan kirli 0,73 (16).
2. **Kayıp kapsam dışı ve OTHER'da:** iki türde de F1 = 0, toplam 24 cümle. En büyük tek hata, 15 kapsam dışı
   cümlenin 10'unun **asansör arızası** sanılmasıdır. Bu cümleler "öğrencilere asansör kapalı" diyen bir
   politika şikâyetidir; formda en sık konulardan biri bu oldu. Sentetik veride böyle bir örnek yoktu.
   Bu bir **veri kayması** bulgusudur: gerçek kullanıcı arızaları değil, kuralları da bildiriyor.
3. **Macro-F1'de temel yöntem önde (%57,5 – %48,6):** OTHER'ı anahtar kelime "bulamayınca"
   yakalar (F1 0,46). Model her cümleye bir tesis türü verir.
4. **Sentetik ile fark:** sentetik CV'de %82, gerçekte %70,5. Tesis sorunlarında fark kapanır (%87,8).
5. **Sistem eşiği (0,70):** cümlelerin %77,9'u insana gitmeden %81 doğrulukla yönlenir. Kararsız
   %22,1 müdür incelemesine düşer; RQ3'teki insan incelemesi bu yüzden vardır.
6. **Sonraki sürüm (v2):** gerçek cümlelerle yeniden eğitim. Yapıldı, sonuç aşağıda.

### Gerçek cümlelerle yeniden eğitim (model v2, 13.12.2026)

Etiketli 122 cümle sentetik verinin yanına eklendi; her biri 2 örnek ağırlığındadır
(`REAL_REPEAT`). Ağırlık 1, 2, 3 ve 5 ile denendi: doğruluk birbirine yakın (%75–%78), ama 3 ve üstünde formda az geçen
türlerin en sade cümleleri ("tuvalette sabun bitmiş") eşiğin altına düşüp gereksiz yere müdüre gidiyor. **Ölçüm 5 katlı çapraz doğrulamadır:** her cümleyi, onu eğitimde
görmemiş bir model tahmin eder; aynı cümlenin kopyaları aynı parçadadır. Beş farklı bölmenin ortalaması yazılır.

| Aynı 122 cümle | v1 (yalnız sentetik) | v2 (sentetik + gerçek) |
|---|---|---|
| Doğruluk | %70,5 | **%76,9** (bölmelere göre %76,2–%78,7) |
| Macro-F1 | %48,6 | **%51,2** |
| Tesis sorunları (n = 98) | %87,8 | %88,0 |
| OTHER ve OUT_OF_SCOPE (n = 24) | %0 | **%31,7** |
| 0,70 eşiğinde otomatik giden | %77,9 | %66,9 |
| **Otomatik gidenlerin doğruluğu** | %81,0 | **%94,1** |

**Yorum:** v2 emin olmadığında bunu bilir. Yanlış birime kendiliğinden giden bildirim beşte birden yaklaşık yirmide
bire iner; karşılığında müdüre daha çok bildirim (%22 → %33) düşer. Eşik 0,60 yapılırsa otomatik pay %76,1, doğruluk
%92,0 olur. OTHER hâlâ zayıftır (9 örnek).

**Sınır:** ağırlık aynı cümlelerde seçildiği için sonuç biraz iyimser olabilir; çapraz doğrulama da aynı formun cümleleriyle yapıldı; yeni toplanacak cümlelerle yeniden ölçülmelidir.
**Gizlilik:** model dosyası açık repodadır ve kelime listesi içerir. Sentetik veride olmayan bir kelime ancak en az
3 farklı cümlede geçiyorsa eğitime girer (`ai/training/real_training.py`).

### Yerel dil modeliyle karşılaştırma (Ollama, 13.12.2026)

Aynı 122 cümle, dizüstü bilgisayarda (6 GB ekran kartı) çalışan iki açık dil modeliyle de sınıflandırıldı. İstemde 19 tür
ve tanımları vardı, örnek cümle yoktu; veri bilgisayardan çıkmadı.

| Yöntem | Doğruluk | Macro-F1 | Tesis sorunları (n = 98) | Bildirim başına süre |
|---|---|---|---|---|
| **Kendi modelimiz v2** | **%76,9** | %51,2 | %88,0 | **~15 ms, yalnız CPU** (v1'de ölçüldü, yöntem aynı) |
| qwen3:4b-instruct | %76,2 | %58,9 | **%92,9** | 2,7 sn, ekran kartıyla |
| qwen3:8b | %71,3 | **%66,9** | %84,7 | 3,3 sn, ekran kartıyla |

**Yorum:** genel doğruluk aynı; dil modeli az örnekli türlerde daha iyi. İkisi de asansör *kuralı* şikâyetlerinin
10'unu asansör *arızası* sandı. Kendi modelimizde kalındı: ücretsiz sunucuda çalışır, yüz kattan hızlıdır ve müdüre
neyin gideceğini belirleyen ayarlanmış güven puanını verir. **Sınır:** tek istem denendi; etiketlemede yapay zekâ da yer aldı.

## RQ2 — Yönlendirme doğruluğu

Yönlendirme kurala dayalıdır: tür → birincil birim ([DEPARTMENTS.md](DEPARTMENTS.md) matrisi). Bu yüzden
yönlendirme hatası yalnız tür hatasından doğar; tür yanlış ama birim doğruysa yönlendirme doğru sayılır.

| Ölçüt (demo geçmişi) | Değer |
|---|---|
| Routing kararı | 537 |
| Müdürün birim düzeltmesi (override) | **%0** |
| Monitoring'in "başka personele ver" önerisi | 259 olay (SLA riski nedeniyle; birim hatası değil) |

**Gerçek veride (n = 122, aynı test seti):**

| Yöntem | Doğru birim | Başka birime giden | Birimsiz kalan | Gereksiz birime giden |
|---|---|---|---|---|
| Anahtar kelime (temel) | **%74,6** | 5 | 16 | 10 |
| TF-IDF + LR (model) | %72,1 | 10 | **0** | 24 |

"Gereksiz birime giden" kapsam dışı cümlenin bir birime gitmesidir (başta asansör politikası → Bakım Onarım).
Model hiçbir bildirimi birimsiz bırakmaz. Sistemde düşük güvenli olanlar zaten müdür incelemesine düşer
(eşik tablosu, RQ1). Asıl yönlendirme hatası, yani başka birime giden, 122'de 10'dur (%8,2).

### Mükerrer tespiti (13.12.2026)

Formda konum ve zaman olmadığı için 84 çift, gerçek cümlelerden sabit tohumla kuruldu: aynı tür + aynı yer (28, aynı
sorun), aynı tür + başka yer (28) ve başka tür + aynı yer (28). Her çift gerçek Duplicate Agent'tan geçti
(`backend/scripts/eval_duplicates.py`).

| Kural | Kesinlik | Duyarlılık | F1 | TP | FP | FN | TN |
|---|---|---|---|---|---|---|---|
| Otomatik birleştirme (≥ 0,80) | **%100** | %67,9 | %80,9 | 19 | 0 | 9 | 56 |
| Müdüre soran dahil (≥ 0,60) | %89,3 | %89,3 | %89,3 | 25 | 3 | 3 | 53 |

**Yorum:** hiçbir ilgisiz çift kendiliğinden birleşmedi. **Sınır:** çiftler kurgudur ve doğru tür ajana hazır verildi; üst sınırdır.

## RQ3 — İnsan müdahalesinin azalması

| Ölçüt (demo geçmişi, 484 bildirim) | Değer |
|---|---|
| Otomasyon oranı (insan dokunmadan göreve dönüşen) | **%76,9** |
| İnsan incelemesine düşen | **%14,5** |
| Sınıflandırma düzeltme oranı | %0,4 |
| Mükerrer birleştirme kesinliği | %87,3 |
| Bildirimden göreve medyan süre | **0 dk** (otomatik atanan) |

**Elle süreçle karşılaştırma:** elle işleyen bir müdür her bildirimde en az dört karar verir (okuma/geçerlilik,
tür, öncelik, birim/personel) → 484 × 4 = 1.936 dokunuş. Sistemde müdür yalnız incelemeye düşen %14,5'e
(≈ 70 bildirim) dokunur; geri kalanlarda insan yalnız işi yapan personeldir. Bu, karar dokunuşlarında
yaklaşık **%85** azalma demektir (varsayım: elle süreçte her bildirime bir müdür dokunur).

Agent başına karar sayıları (`/api/v1/agents/metrics`): Intake, Classification, Duplicate, Verification,
Priority, Routing, Supervisor 537'şer; Resolution 467; Monitoring 392.

## RQ4 — Tekrarlayan sorunlar ve darboğazlar

**Gömülü örüntüler** (history.yaml `patterns`, analitiğin bulması gereken doğru cevap) ve tekrarlayan
sorunlar raporundaki yerleri (eşik: 30 günde 5 bildirim):

| Gömülü örüntü | Bulundu mu | Rapordaki sıra | Bildirim |
|---|---|---|---|
| B Blok zemin WC — sabun bitti | ✅ | 1 | 23 |
| Yemekhane salonu — çöp dolu | ✅ | 2 | 17 |
| A-101 — projeksiyon arızası | ✅ | 3 | 11 |
| B Blok asansör — asansör arızası | ✅ | 13 | 6 |

**Sonuç: 4/4 bulundu**, ilk üç örüntü raporun ilk üç sırasında. Rapor toplam 23 satır döndürür; 19'u
gömülü olmayan ama eşiği geçen gerçek tekrarlardır (aynı WC'de sabun, aynı amfide Wi-Fi gibi). Rapor ayrıca
tekrar aralığını ve rutin kontrol önerisini verir (B Blok WC: "1,1 günde bir; her gün rutin kontrol").

**Darboğaz:** süreç analitiği en uzun adımı **Görevden kabule** (ortalama 176,5 dk, medyan 33 dk) olarak
buldu. Senaryoda yavaş olarak gömülen Bakım Onarım birimi (kabul 90–300 dk) birim tablosunda da ayrışıyor:

| Birim | Bildirim | Medyan çözüm | SLA uyumu |
|---|---|---|---|
| Destek Hizmetleri | 247 | 50 dk | %87,8 |
| Bakım Onarım ve Peyzaj | 135 | **348 dk** | **%47,9** |
| Donanım ve Teknik Destek | 68 | 83 dk | %75,4 |
| Beslenme Hizmetleri | 17 | 107,5 dk | %75,0 |

Gecikme riski modeli (lojistik regresyon, zaman sıralı bölme: 305 eğitim / 130 test): **AUC 0,908**,
geç kalma oranı %25,3.

## RQ5 — Süre ve SLA ölçümünün güvenilirliği

Soru: uygulamanın gösterdiği süreler, yalnız olay kaydından (`case_events`) bağımsız olarak yeniden
hesaplandığında aynı çıkıyor mu?

| Kontrol | Sonuç |
|---|---|
| `cases.created_at` = ilk `CASE_CREATED` olayı | **532 / 532** |
| `cases.resolved_at` = son `RESOLVED`'a geçiş olayı | **436 / 436** |
| `cases.closed_at` = son `CASE_CLOSED` olayı | **435 / 435** |
| Medyan çözüm süresi: uygulama / olay kaydı | **74,0 / 74,0 dk** |
| Ortalama çözüm süresi: uygulama / olay kaydı | **314,3 / 314,3 dk** |
| SLA uyumu: uygulama / olay kaydı | **325/435 = %74,7 / 325/435** |

**Sonuç: %100 uyum.** Neden: her durum değişikliği `WorkflowService.transition()` ile aynı işlemde (transaction)
olay satırı yazar ([WORKFLOW.md](WORKFLOW.md)); zaman damgası alanları olay kaydından türetilmiş özetlerdir.
Yeniden açılan 30 bildirimde son kapanış kullanılır; ilk kapanış olay kaydında kalır.

Öncelik bazında SLA uyumu: Düşük %90,6 · Orta %77,6 · Yüksek %1,9 · Kritik 0/1. Yüksek öncelikte uyumun
düşük olması senaryodan gelir: yüksek öncelikli işlerin çoğu yavaş birime (Bakım Onarım) düşer ve SLA
hedefleri [DEPARTMENTS.md](DEPARTMENTS.md) bölüm 4'te **varsayım**dır.

Bağımsız SQL (tekrar üretmek için):

```sql
with ev as (
  select case_id,
    min(occurred_at) filter (where event_type = 'CASE_CREATED') as created_ev,
    max(occurred_at) filter (where to_status = 'RESOLVED')      as resolved_ev,
    max(occurred_at) filter (where event_type = 'CASE_CLOSED')  as closed_ev
  from case_events group by case_id)
select count(*),
  count(*) filter (where c.created_at = ev.created_ev),
  count(*) filter (where c.resolved_at = ev.resolved_ev),
  count(*) filter (where c.closed_at = ev.closed_ev)
from cases c join ev on ev.case_id = c.id;
```

## Ek: Fotoğraf önerisi (Vision Agent)

Bekletilmiş test seti (23.11.2026, n = 12, tarifler fotoğraflar görülmeden): katalogda karşılığı net türler
**6/6**, toplam kapsam %75, ilk öneri doğruluğu %50 (öneri verilenlerde %66,7). Ayrıntı ve hata analizi:
[AGENTS.md](AGENTS.md) 4.11. Öneri kullanıcı onayından geçer; tür kararı metin sınıflandırmasındadır.

## Sınırlılıklar

1. Gerçek test seti küçüktür (n = 122) ve tek kampüsten gelir. Bazı türlerde 0–1 örnek vardır, o türlerin F1'i
   yorumlanmaz. Etiketleyicilerden biri yapay zekâdır; bağımsız insan etiketiyle κ = 0,84 uyum bunu dengeler. Anlaşmazlıkları
   da Claude katalog tanımlarına göre çözdü; 17 kararın listesi ham veride (`label_final`) durur.
2. RQ3–RQ5 demo geçmişindedir; senaryo ekipçe tasarlandığı için oranlar (otomasyon, SLA) gerçek kampüs
   değerleri değil, sistemin bu ölçümleri tutarlı üretebildiğinin kanıtıdır.
3. SLA hedef süreleri varsayımdır; resmi süreler gelince yeniden ölçülür.
4. Fotoğraf seti küçüktür (n = 12); sonuç yönlendiricidir.
