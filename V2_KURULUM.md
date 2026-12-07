# OPUS Football Engine V2.0 — Kurulum ve bakım

**7 Aralık 2026 | V1.9 kaynak paketi üzerine tek güncelleme**

Bu ZIP mevcut GitHub deposuna uygulanacak bir **kaynak kodu güncellemesidir**; sıfırdan kurulacak bağımsız depo değildir. `data/` ve `raw/` bilerek pakete alınmadı. Böylece 7 Aralık'taki ZIP'ten sonra GitHub'da oluşmuş daha yeni kayıtlar da korunur. Kaynak dosyaları tam dosyalardır; satır yaması uygulanması gerekmez. ZIP içindeki `app/`, `tests/`, `.github/` dizinleri aynı adlı mevcut dizinlerle birleştirilmeli, dizinlerin tamamı silinmemelidir.

## GitHub'a uygulama (önerilen)

1. GitHub deposundaki en güncel `main` dalını alın. GitHub Desktop kullanıyorsanız **Fetch origin / Pull origin** yapın. Mevcut deponun kopyasını veya bir yedek dalını oluşturun.
2. ZIP'i ayrı bir klasöre açın. İçeriğini mevcut depo köküne kopyalayın, aynı adlı dosyaların değiştirilmesini onaylayın. `data/`, `raw/` ve `.git/` klasörlerini silmeyin veya yeniden yüklemeyin. Gizli `.github/workflows/update.yml` dosyasını da kopyalayın.
3. GitHub Desktop'ta değişiklikleri kontrol edin. Bu ilk commit içinde hiçbir `data/` veya `raw/` değişikliği olmamalı. Önerilen commit adı: `OPUS V2.0 final source update`. Commit ve Push origin ile gönderin.
4. GitHub Actions → **OPUS automatic data update** iş akışını kontrol edin. Kaynak değişikliği zaten tetikler; gerekirse **Run workflow** → `main` seçip elle başlatın. Eski workflow hâlâ çalışıyorsa bitmesini bekleyin; başka bir manuel veri güncellemesini eşzamanlı başlatmayın.
5. İş akışı başarılı olduğunda oluşan otomatik veri commit'inde `data/selection-ledger.json`, `data/adaptive-model.json` ve `data/dashboard.json` dosyalarını kontrol edin. Dashboard'da `version` ve `interfaceVersion` = `2.0` olmalı. GitHub Pages yayınını kontrol edin; gerekirse tarayıcıda Ctrl+F5 ile yeniden yükleyin.

Komut satırı seçeneği (mevcut depo kökünde; önce ZIP içeriği kopyalanmış olmalı):

```bash
git status
git add app/adaptive.py app/forecast_audit.py app/update.py app/server.py index.html dashboard.js quality-ui.js monitoring-ui.js performance-v19.js performance-v2.js tests/test_adaptive.py tests/test_integration_v2.py tests/test_performance_v2.js tests/smoke_snapshot.py tests/smoke_browser.py .github/workflows/update.yml README.md V2_KURULUM.md V2_TEST_RAPORU.md
git diff --cached --stat
git commit -m "OPUS V2.0 final source update"
git push origin main
```

Daha önce GitHub Actions'ın ürettiği yeni bir commit varsa push reddedilebilir. **Force push kullanmayın**; yeni main'i alın, yalnız kaynak kodu değişikliklerinizi yeniden birleştirip gönderin. `data/` çakışmalarında eski ZIP'teki verilerle üzerine yazmayın.

## Yerel çalışma / doğrulama

Mevcut depo ve veri klasörleri içinde Python 3.12 veya uyumlu Python sürümü ve Node.js kullanın.

```bash
python -m pip install -r requirements.txt
python tests/test_engine.py
python tests/test_ledger.py
python tests/test_update.py
python -m unittest discover -s tests -p "test_*.py" -v
node tests/test_performance.js
node tests/test_performance_v2.js
python app/update.py
python app/server.py
```

Windows'ta `START_OPUS.bat` ve `UPDATE_ONLY.bat` korunmuştur. `python app/update.py` gerçek veri kaynaklarını kullanır ve kayıtları günceller; yalnız test amaçlı çalıştıracaksanız önce depo kopyası alın. Tarayıcı: `http://127.0.0.1:8765/index.html`. Yerel sunucudan aynı anda iki güncelleme isteği başlatılması engellenir; ayrı komut satırı süreçlerini aynı anda çalıştırmayın.

## İlk açılışta beklenenler

- İlk başarılı V2 veri güncellemesine kadar yeni dashboard eski veri dosyasını okuyabilir; V2 seçim alanı güncelleme beklediğini belirtir. Eski tahminler V2 başarısı olarak sayılmaz.
- `selection-ledger.json` ilk kez oluşturulur. V2 Sistem ve OPUS Öneriyor ayrı seçim kayıtlarıyla başlar. Eski onaylı karar defteri, tüm olasılık arşivi ve bağlam arşivi tutulmaya devam eder. İlk V2 seçimleri oluşmadan başarı `—`, son 10 sonucu `0/0` gösterilir.
- İlk V2 adaptif model kontrolünde yeterli kronolojik doğrulama ve test örneği yoksa temel V1.7 kalibrasyonu + bağımsız Poisson modeli çalışır. Yeni bir modelin seçilmemesi arıza değildir. 30 sonuçtan küçük gruplarda en iyi kartı oluşturulmaz; eski V1.7 kartları ayrı arşivden incelenebilir.
- Kaynak verisi güncel değilse yeni seçim üretilmez; eski / başlamış maçlar izleme havuzunda görünmez. Sonucu gelmeyen seçim beklemede kalır.

## Karar ve eğitim kuralları (V2.0)

- Sistem: geçmiş 90 günde `p >= %55` olan temel model gözlemleri kullanılır. Lig+pazar örneklemi 30'a ulaşırsa yerel, aksi halde pazar geneli kullanılır. Olasılık–gerçekleşme farkı 30 örnek ağırlıklı sıfıra doğru daraltılır. Eşik `%55–70` sınırları içinde yalnız gerektiğinde yükselir. Sonuç sayısı yetersizse `%55` korunur. Takım başına ağırlıklı örnek en az 8. Mevcut onay kapısı ve referans oran koşulları korunur. Alternatif model seçilirse eski modelin onay kapısını devralmaz; yalnız gözlemde kullanılır. Uygun onaylı aday yoksa en yüksek olasılıklı İZLEME, Sistem'in ilk seçim kaydı olur; uygun pazar yoksa PAS kayıt defterine seçim olarak yazılmaz.
- OPUS: Sistem'in ADAY/PAS kararından ve pozitif referans değer koşulundan bağımsız, ham Poisson veya kontrollü doğrulamada seçilen raw-only ridge ile çalışır. Ham model için aynı geçmiş kalibrasyon yaklaşımı kullanılır; alt eşik `%60`. Bir maç için en yüksek uygun olasılık seçilir. Oran yoksa bu seçim için teorik getiri ölçülmez. Bu mekanizma öğrenilmiş bir kupon veya üretken yapay zekâ servisi değildir; matematiksel, açıklanabilir, bağımsız gözlem politikasıdır.
- Eğitim: V1.7 ve V2.0'ın gerçek, zaman doğrulanmış ilk tahminleri kullanılır. V2.0'da temel model ve ham model ayrıca saklanır. İlk tahmin maçtan önce, sonuç kaydı eğitim zamanı öncesinde olmalıdır; aynı maç tek örnektir. Eğitim ve doğrulama aralarında, o ana kadar sonuçlanmamış maçlar çıkarılır. En az 100 eğitim, 50 doğrulama ve 50 bağımsız test kaydı gerekir. İlk bölümleme, tahmin kayıt zamanlarının %50 ve %80 noktalarında yapılır. İlk değerlendirmeden sonra yeni bağımsız test dönemi önceki eğitim zamanından sonraki tahminlerle başlar. En erken 7 günde bir değerlendirme; veri yetersizse önceki model korunur. Log loss ve Brier temel sisteme göre kötüleşirse alternatif model devreye girmez; OPUS seçiminde doğrulama doğruluğu ve bağımsız testte Poisson karşılaştırması kullanılır. Test etiketi katsayı eğitiminde veya yöntem sıralamasında kullanılmaz, yalnız güvenlik veto kararı verir.
- Performans: maç başına, mekanizma başına ilk seçim; sonradan güncellenen tahmin eski seçimi değiştirmez. Son 10, her mekanizmanın en yeni 10 benzersiz, doğrulanmış ve sonuçlanmış maçıdır. 30/60/90 gün ve tüm dönem, maçın başlangıç zamanına göre hesaplanır. En iyi gruplar, en az 30 sonuç üzerinden Wilson alt sınırına göre sıralanır; lig, takım, tahmin türü, olasılık bandı ve lig+pazar kombinasyonu incelenebilir. Başarı doğruluk olarak; kayıtlı referans oranla eşit birim teorik getiri ayrı hesaplanır. Eksik oranlar getiriye katılmaz ve kapsam sayısı gösterilir. Geçmiş getiri gerçek kazanç değildir.
- Kapsam: mevcut yedi pazar ve 16 lig korunmuştur. Yeni veri sağlayıcısı, oyuncu etkisi, korner/kart/ilk yarı pazarı, gerçek bahis veya kupon gönderimi eklenmemiştir.

## Bakım ve geri alma

- GitHub Actions çalışma durumu, kaynak tazeliği, seçim defteri, bağımsız test örnek sayısı ve model değişimlerini periyodik olarak izleyin. Geliştirme sürümü tamamlanmış olsa da ileriye dönük isabet/kârlılık iddiası yalnız gerçek sonuçlarla yapılabilir.
- Eski `forecast-ledger.json` büyümeye devam eder; GitHub dosya boyutu sınırlarına yaklaşmadan arşivleme veya depolama taşıması planlanmalıdır. Geçmiş kayıtları silerek çözmeyin.
- Geri alma gerekirse yalnız V2 kaynak commit'ini geri alın; V2 ileriye dönük kayıtlarını ayrı yedek olarak saklayın. `data/` veya `raw/` geçmişini eski sürümle değiştirmeyin.
- Bu paket GitHub'a doğrudan yüklenmedi. Canlı kaynaklara erişim ve GitHub Actions / Pages ilk çalışması kullanıcı tarafından yukarıdaki adımlarla doğrulanmalıdır.
