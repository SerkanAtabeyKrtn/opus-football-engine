# OPUS V2.0 — Test ve teslim raporu

**Tarih:** 7 Aralık 2026. Temel kaynak: kullanıcının V1.9 ZIP'i, GitHub commit `813f3eea3d266c4dd15609147aa30945f64bcce4`.

## Sonuç özeti

| Kontrol | Sonuç |
|---|---|
| Python unittest | 42/42 başarılı (9 yeni adaptif test, 1 yeni bütünleşik test dahil) |
| Mevcut Python betikleri | test_engine.py, test_ledger.py, test_update.py başarılı |
| Node.js | 8 mevcut + 5 yeni performans testi: 13/13 başarılı |
| Kaynak sözdizimi | Python ve JS kontrolü başarılı |
| Gerçek dosyalarla çevrimdışı çalışma | 164 fikstür satırı, 137 tanınan, 9 analiz, 128 elenen; 5 test seçimi; 71 eski karar korunarak başarıyla işlendi |
| Model giriş doğrulaması | Arşivdeki V1.7 model fingerprint'i, gerçek önbellekli CSV+xG girişleriyle eşleşti |
| Chromium arayüz | 1440px masaüstü, 390px ve 360px görünüm; 3 ekran, yatay sayfa taşması yok; kart, filtre, son 10 ve model durumu doğrulandı |
| Veri bütünlüğü | Orijinal `data/` ve `raw/` altındaki 600 dosya SHA-256 / bayt karşılaştırmasında değişmemiş; ZIP'e bu dosyalar eklenmedi |
| Canlı GitHub Actions ve dış kaynaklar | Bu ortamda doğrulanmadı; yayın sonrası ilk kontrol gerekli |

Bütünleşik test, geçici dosya dizininde eski kaynak → yeni seçim yapılmaması; güncel kaynak → Sistem ve OPUS ayrı kayıt; yinelenen fikstür → tek kayıt; tekrar güncelleme → ilk değerler değişmiyor; sonuç geldiğinde her iki seçim ve olasılık kaydı sonuçlanıyor; biten maç tekrar aday olmuyor akışını doğruladı. Test saatini taklit eden yardımcı sınıf ve eksik sentetik xG alanı ilk çalışmada hata verdi; düzeltildikten sonra son tam test çalışması geçti.

Çevrimdışı gerçek veri testi gerçek CSV, arşiv modeli ve önbellekli ek veriyle yapıldı; sağlayıcı tazeliği simüle edildi. 5 seçim gerçek canlı öneri sayılmaz ve hiçbir kayıt üretim paketine taşınmadı. Chromium testi gerçek HTML ve JS'yi yükledi; ağ istekleri yerine geçici dashboard/forecast JSON kullanıldı ve kartların etkileşimini ölçmek için yapay sonuçlar yalnız test belleğinde oluşturuldu. Bunların hiçbiri performans verisi değildir. Fiziksel telefon, Safari/Firefox ve canlı GitHub Pages doğrulanmadı.

## Adaptif öğrenme: veri yeterliliği

- Orijinal `forecast-ledger.json`: 1.686 kayıt (V1.5: 105; V1.6: 1.134; V1.7: 447). Eski karar defteri: 71 kayıt. Eski sürüm sonuçları V2 başarı hesabına taşınmadı.
- V1.7 arşivinden eğitim için uygun, benzersiz ve sonuç zamanı doğrulanmış 308 maç bulundu.
- Zaman sıralı bölünme ve sonuçların gerçekten kayıtlı olma zamanı uygulandığında: eğitim 136, doğrulama 10, bağımsız test 68. Geciken sonuçların bir kısmı bölümler arasındaki güvenlik aralığında dışarıda kaldı.
- Minimumlar 100 / 50 / 50. Doğrulama 10 < 50 olduğundan **yeni model terfisi yapılmadı**. Sistem V1.7 kalibre modelini, OPUS ham Poisson'u kullanır. Olasılık eşiklerinin gözlem tabanlı güvenlik katmanı çalışır. Dört alternatif yöntemin seçim/holdout kodu 300 sentetik zaman sıralı örnekte sınandı; bu sentetik sonuçlar üretim performansı değildir.
- Her yöntem için n, doğruluk, log loss ve Brier ekranda gösterilir. Yetersiz örnekte yalnız Poisson, temel model ve karışımın betimsel kıyası gösterilir; bağımsız test veya iyileşme diye sunulmaz. Başarı artışı veya kârlılık henüz kanıtlanmamıştır.

## Tamamlanan işlevler

| İstenen işlev | Kod / doğrulama |
|---|---|
| Dinamik karar, adaptif eşikler | `app/adaptive.py` / birim testleri |
| Kontrollü eğitim, yöntem kıyası, sızıntı koruması | `app/adaptive.py` / sentetik kronolojik ve gerçek arşiv yeterlilik testleri |
| Bağımsız OPUS ve ayrı ilk kayıt/sonuçlandırma | `app/adaptive.py`, `app/update.py` / bütünleşik test |
| Gerçek izleme adayları, PAS ayrımı, OPUS dashboard | `app/update.py`, `performance-v2.js`, `index.html` / bütünleşik, Chromium |
| En iyi lig/pazar/olasılık/kombinasyon, tıklanabilir kartlar | `performance-v2.js` / Node + Chromium |
| Başarı ekranı, ayrı mekanizma, son 10 ve dönemler | `performance-v2.js` / Node + Chromium |
| Lig, takım, pazar, olasılık filtreleri | `performance-v2.js` / Node + Chromium |
| Mobil görünüm | `index.html` / Chromium 360 ve 390 px |
| Mevcut altyapı, geçmiş veriler | Orijinal arşiv korunarak kaynak güncellemesi / veri karşılaştırması |
| GitHub güncelleme ve otomatik test | `.github/workflows/update.yml` / yerel test komutları çalıştırıldı; gerçek Actions koşusu henüz yok |

## Bilinen sınırlar ve alınan kararlar

- OPUS bir maçta tek, en yüksek uygun bağımsız olasılığı seçer; Sistem de maç başına tek ilk seçimi kaydeder. Mevcut tüm pazar olasılıkları ayrıca arşivlenir. Çoklu pazar kuponları üretilmez.
- Minimum eğitim/doğrulama/test sayıları ve haftalık yenileme sınırı ihtiyatlı varsayımlar olarak belirlenmiştir. Önceki modelin onay kapısı alternatif yönteme otomatik aktarılmaz. Kârlılık yalnız kayıtlı referans fiyatların teorik eşit birim getirisi olarak gösterilir; işlem veya gerçek kazanç kaydı değildir.
- Canlı fiyatların anlık doğrulanması, yeni kaynak veri kapsamları ve GitHub dağıtımı yerel testin dışında kaldı. Dış ağ erişimi bu çalışma ortamında sınırlıydı. Son 10 ve V2 başarı oranları yalnız yayın sonrasında gerçek seçimler sonuçlandıkça oluşacaktır.
- Orijinal V1.7 eğitim yöntemi değişmedi. Yeni adaptif katman, ileriye dönük kayıtlar üzerinde değerlendirilir. Alternatif yöntem gerçek veri üzerinde bağımsız örnek yeterliliğine ulaştığında otomatik test edilecektir; şu an terfi yoktur.

Tekrar test adımları: `V2_KURULUM.md`. İsteğe bağlı çevrimdışı test: `python tests/smoke_snapshot.py /tmp/opus-dashboard.json` ardından `python tests/smoke_browser.py /tmp/opus-dashboard.json` (Playwright ve Chromium gerektirir). Veriler geçici dizin/bellekte kalır; ilk komut için mevcut repo CSV'leri ve model arşivi gerekir. Fikstürler zaman içinde eskidiğinden sonraki çalıştırmalarda yeni analiz sayısı değişebilir.
