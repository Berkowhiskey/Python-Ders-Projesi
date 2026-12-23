# PyDB Browser — 5 Dakikalık Demo Senaryosu

Amaç: Önce DB4S'in temel işlevlerini kısaca gösterip, sonra rakipte olmayacak özelliklere (ER diyagramı, otomatik tamamlama, sorgu planı, arka planda sorgu + iptal, grafik, test verisi, koşullu biçim) zaman ayırmak. Süreler yaklaşık; toplam **5:00**.

> Bir kişi bilgisayarı kullanır, bir kişi anlatır. Anlatılacak cümleler *italik*.

---

## Sunumdan önce hazırlık (5 dakika, sunum süresine dahil değil)

1. Temiz demo veritabanı üretin ve uygulamayı açın:
   ```powershell
   .venv\Scripts\activate
   python sample_data\create_sample_db.py
   python main.py sample_data\demo.db
   ```
2. **Grafik panelini bir kez açıp kapatın** (*Görünüm > Grafik*). matplotlib ilk açılışta yazı tipi önbelleği oluşturur ve birkaç saniye sürebilir; sunumda beklememek için.
3. *Düzen > Tercihler…* → **Arayüz yazı boyutu: 12–13 pt**, **SQL editörü: 14 pt** (projeksiyonda okunur olsun).
4. Pencereyi tam ekran yapın; *Görünüm > Tema > Açık* seçili olsun; açık fazla Gözat paneli varsa kapatın.
5. Aşağıdaki SQL'leri bir metin dosyasında hazır tutun (yazarken hata riskine karşı kopyala-yapıştır için).
6. Sunum makinesinde testleri bir kez çalıştırın. Hoca sorarsa kanıt olsun: `python -m pytest -q` → 215 passed.

---

## Senaryo

### 1. Açılış ve yapı — 0:00–0:30
- **Veritabanı Yapısı** sekmesinde ağacı açın: 7 tablo, 1 görünüm, 1 indeks, 1 tetikleyici.
- `urunler` tablosuna **sağ tık > CREATE ifadesini kopyala** deyin.
- *"DB Browser for SQLite'ın dört ana sekmesi burada: Yapı, Veriyi Gözat, Pragma ve SQL. Beşinci sekme bizim eklememiz: ER Diyagramı."*

### 2. ER Diyagramı — 0:30–1:15  ⭐
- **ER Diyagramı** sekmesine geçin (`Ctrl+5`).
- Tablolar kutu, yabancı anahtarlar **ok** olarak görünür. `çalışanlar` tablosunun kendine referansı döngü olarak çizilir.
- `siparisler` kutusuna tıklayın: ilişkileri **vurgulanır**.
- Bir kutuyu **sürükleyin**: oklar takip eder. `Ctrl+tekerlek` ile yakınlaştırın.
- *"Yerleşim otomatik: referans verilen tablolar solda. Kutuların yeri veritabanı başına hatırlanıyor. PNG veya SVG olarak kaydedilebiliyor."*
- `urunler` kutusuna **çift tıklayın** → Veriyi Gözat'ta açılır.

### 3. Veriyi Gözat, filtre ve koşullu biçim — 1:15–2:00  ⭐
- `fiyat` sütununun filtre kutusuna `>1000` yazın → 5 ürün kalır. *"Filtre ve sıralama SQL tarafında yapılıyor, büyük tablolar 1000'lik parçalarla yükleniyor."* Filtreyi temizleyin.
- **Koşullu biçim…** → kural 1: Sütun `fiyat`, Koşul `>1000`, arka plan pembe, **Kalın**. **Kural ekle** → `stok` `<100` (sarı) → OK.
- `gorsel` sütunundan bir hücre seçin → sağdaki **Hücre Düzenle** paneli resmi gösterir.
- Bir ürün adını çift tıklayıp değiştirin → başlıkta `*` belirir. *"Her değişiklik transaction içinde; Ctrl+S yazar, Geri Al hepsini geri alır."* **Değişiklikleri Geri Al** → Evet.

### 4. Test verisi üretici — 2:00–2:30  ⭐
- *Araçlar > Test Verisi Üret…* → Tablo: `musteriler`, Satır: `500`.
- Önizlemede gerçekçi Türkçe ad, soyad, şehir, e-posta (aynı satırdaki addan), telefon ve tarih görünür.
- **Üret** → Gözat 700 satıra çıkar.
- *"Yabancı anahtarlar üst tablodaki gerçek değerlerden seçiliyor; UNIQUE ve CHECK kısıtlarını bozan satırlar atlanıyor. Hepsi geri alınabilir."*

### 5. SQL: otomatik tamamlama, biçimlendirme, sorgu planı — 2:30–3:30  ⭐
- **SQL Çalıştır** (`Ctrl+4`). Yazarken gösterin:
  - `sel` yazınca `select` önerisi gelir (`Enter`).
  - `FROM musteriler m JOIN siparisler s ON s.` yazınca **yalnızca `siparisler` sütunları** önerilir, çünkü takma ad çözülüyor.
- Hazır sorguyu yapıştırın:
  ```sql
  select m.ad, m.soyad, count(*) as siparis, round(sum(s.toplam), 2) as ciro from musteriler m join siparisler s on s.musteri_id = m.id where m.sehir = 'İzmir' group by m.id order by ciro desc limit 10;
  ```
- `Ctrl+Shift+F` → sorgu **biçimlenir** (büyük harf anahtar kelimeler, satır satır).
- `F5` → sonuç ızgarası ve mesaj panelinde satır sayısı ile süre (ms).
- `Ctrl+E` → **Sorgu Planı** sekmesi: `SCAN m` ⚠ *tam tablo taraması*, `SEARCH s USING INDEX` ✓ *indeks kullanılıyor*.
- *"Planı ağaç olarak gösteriyoruz ve hangi adımın indeks kullandığını işaretliyoruz."*

### 6. Grafik — 3:30–4:00  ⭐
- Şu sorguyu çalıştırın:
  ```sql
  SELECT substr(tarih, 1, 7) AS ay, COUNT(*) AS siparis, ROUND(SUM(toplam), 2) AS ciro FROM siparisler GROUP BY ay ORDER BY ay;
  ```
- *Görünüm > Grafik* → Kaynak: SQL sonucu, X: `ay`, Y: `ciro`, Tür: **Çubuk**.
- *"24 aylık ciro. Grafik Gözat ızgarasından da çizilebiliyor ve PNG olarak kaydedilebiliyor."*

### 7. Arka planda sorgu + İptal — 4:00–4:30  ⭐
- Sonsuz bir sorgu yapıştırıp `F5`'e basın:
  ```sql
  WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT COUNT(*) FROM c;
  ```
- Süre sayacı akarken editörde yazı yazın ve pencereyi oynatın: **arayüz donmuyor**.
- `Esc` → *"Sorgu kullanıcı tarafından iptal edildi."*
- *"Sorgu ayrı bir thread'de çalışıyor; iptal SQLite'ın interrupt fonksiyonunu çağırıyor. Bu sırada veritabanına dokunan diğer işlemler kilitleniyor."*

### 8. Final: tema, yan yana paneller, kısayollar — 4:30–5:00
- *Görünüm > Tema > Koyu* → editör, ER ve grafik renkleri anında değişir.
- **Veriyi Gözat** → ilk panelde `musteriler`, **+ Yeni panel** → yeni panelde `siparisler`: iki tablo yan yana (tıklanan panel mavi çerçeveyle etkin olur).
- `F1` → aranabilir kısayol listesi.
- Bitirirken **Değişiklikleri Geri Al** ile demo verisini temizleyin.
- *"Toplam 31 özellik; 215 otomatik test ve her sürümde çalışan bir smoke test var. Çekirdek katman Qt'den bağımsız ve GUI açmadan test ediliyor. Teşekkürler!"*

---

## Zaman kalırsa (soru-cevap sırasında gösterilebilir)

- **TR / EN:** *Görünüm > Dil / Language > English* → uygulama İngilizce yeniden açılır.
- **Sorgu Geçmişi:** çalıştırılan sorgular kalıcı; ★ favori; çift tık ile editöre gelir.
- **Bul/Değiştir** (`Ctrl+H`), **yorum satırı** (`Ctrl+/`).
- **İstatistikler:** *Araçlar > Veritabanı İstatistikleri* (tablo başına satır ve pay çubukları).
- **Dışa aktarma:** sonuç ızgarası → *Sonucu dışa aktar ▾ > HTML olarak* → tarayıcıda açın. Izgarada sağ tık → *INSERT ifadesi olarak kopyala*.
- **Tabloyu değiştir:** sütun tipi değiştirme, SQLite'ın "yeni tablo → kopyala → yeniden adlandır" yöntemiyle yapılır; indeks ve tetikleyiciler korunur.

## Olası sorular

| Soru | Kısa cevap |
|---|---|
| Değişiklikler nasıl geri alınıyor? | Bağlantı `isolation_level=None` ile açılıyor. İlk değişiklikten önce `BEGIN`; Yaz = `COMMIT`, Geri Al = `ROLLBACK`. Kaydedilmemiş değişiklik bilgisinin tek kaynağı `conn.in_transaction`. |
| SQL injection? | Değerler her zaman parametreyle (`?`) gönderiliyor. Tablo ve sütun adları `quote_identifier` ile tırnaklanıyor. Boşluklu, Türkçe ve `"` içeren adlar test ediliyor. |
| Büyük tablolar? | `canFetchMore/fetchMore` ile 1000'lik parçalar (Tercihler'den değiştirilebilir); filtre ve sıralama SQL'de. |
| Neden `executescript` yok? | Önce otomatik `COMMIT` yapıyor ve Geri Al'ı bozuyor. İfadeler kendi ayırıcımızla tek tek çalıştırılıyor ve hata satırı bildiriliyor. |
| Nasıl test ettiniz? | Qt'den bağımsız core katmanı için pytest; arayüz için offscreen GUI testleri; `--smoke-test` bayrağı. Toplam 215 test. |

## Bir şey ters giderse

- Uygulama yanıt vermiyorsa: `Esc` (çalışan sorguyu iptal eder). Gerekirse kapatıp `python main.py sample_data\demo.db` ile yeniden açın.
- Veriler bozulduysa: **Değişiklikleri Geri Al**, ya da `python sample_data\create_sample_db.py` ile veritabanını yeniden üretin (birkaç saniye sürer).
- Beklenmeyen bir hata olursa uygulama çökmez; diyalog gösterir ve ayrıntıyı `~/.pydbbrowser/pydbbrowser.log` dosyasına yazar.
