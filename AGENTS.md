# AGENTS.md — Zil Basma (No: 14) İnteraktif Video PWA

## 1. Proje Özeti ve Sürüm 1 Kısıtları
- **Amaç:** 2 çocuğun fotoğrafıyla nostaljik Türk apartmanı (No: 14) yılbaşı gecesi "zil çalıp kaçma" CCTV/POV videosu üreten mobil öncelikli PWA.
- **Kişi Sayısı:** Sürüm 1'de sabit **2 çocuk** (Erkek/Kız seçimi) + **1 erkek ev sahibi** (kadın ev sahibi Sürüm 1 dışı).
- **0-Kota Önizleme:** Modal.com T4 GPU'da Face Swap yalnızca 1 kez yapılır. "Sesi Değiştir" özelliği tarayıcıda (`<video>` + `<audio>`) `assets/audio_pool/` MP3'lerini GPU'ya gitmeden çalar. Son indirmede CPU konteynerinde FFmpeg ile ses + CCTV HUD gömülür.

## 2. Teknik Standartlar ve Kilitli Sabitler
- **Video Formatı:** `720x1280` (9:16), `30 fps`, `libx264`, `-pix_fmt yuv420p`, `-movflags +faststart`, `aac 128k`.
- **Master Şablon Süresi (`template_master.mp4`):** `10.230` sn (`Sahne 1`: `0.000` → `3.514` sn, `Sahne 2`: `3.514` → `10.230` sn).
- **Sahne Geçişi ve HUD Kapanışı:** `00:03.514` sn (`CAM-01 [DURBUN]` CCTV HUD yalnızca `t < 3.514` aralığında aktif; Sahne 2 kapı açılışı POV'da HUD tamamen kapalı).
- **Orijinal Ses Kısılma Anı:** `00:03.300` sn (`100 ms` yumuşak geçişle `0.85` → `0.08`).
- **Diyalog Zamanlaması (Doğrulandı):**
  - Ev sahibi sesi (`ev_erkek_01.mp3`): `3300 ms` (`03.300` sn)
  - Çocuk sesi (`kiz_01..03.mp3` / `erkek_01..03.mp3`): `6800 ms` (`06.800` sn)
- **Ses Filtresi:** `scripts/process_audio_pool.py` ile havuz dosyalarına tek seferlik Bandpass (`highpass=f=300, lowpass=f=3400`) + `acompressor` + `loudnorm=I=-16:TP=-1.5:LRA=11` uygulandı (sunucu miksajında çift filtre uygulanmaz, yalnızca `amix` + son `loudnorm` yapılır).
- **Canlı Backend URL (Modal.com):** `https://sinangemini--zil-bas-backend-web-app.us-east.modal.run`
- **Canlı Frontend URL (Vercel):** `https://zil-bas-pwa.vercel.app/`
- **Modal Volume (`zil-bas-vol`):** `/assets/template_master.mp4`, `/assets/audio_pool/`, `/models/inswapper_128.onnx`, `/models/models/buffalo_l/`.

## 3. Klasör Haritası
- `assets/raw/` — Ham sahneler (`sahne1_durbun.mp4`, `sahne2_kapi_pov.mp4`) (Git dışı)
- `assets/templates/` — `template_master.mp4` ve yerel test çıktıları (Git dışı)
- `assets/audio_pool/` — İşlenmiş rastgele ses havuzu: `cocuk_erkek/` (3), `cocuk_kiz/` (3), `ev_sahibi/` (1) — toplam 7 MP3 (Git dışı)
- `assets/audio_pool_raw_backup/` — Ham ses yedekleri (Git dışı)
- `scripts/` — `process_audio_pool.py` (toplu CCTV ses filtresi), `merge_template.py` (yerel referans), `extract_veo_audio.py`, `split_diyalog.py`
- `backend_modal/` — `app.py` (T4 `/swap` + CPU FastAPI `/health`, `/audio-list`, `/audio`, `/preview`, `/render`, `/auth/login`, `/admin/users`), `auth_store.py`, `face_swapper.py`, `video_mixer.py`, `requirements.txt`
- `frontend/` — Vercel üzerinde çalışacak Vanilla JS PWA (`index.html`, `admin.html`, `manifest.json`, `sw.js`, `icon.svg`, `css/style.css`, `js/config.js`, `js/api.js`, `js/sync-player.js`, `js/app.js`, `js/admin.js`; Yılbaşı temalı saf CSS arayüz, Akım Modu ve yönetici istatistik şeridi)

## 4. Denenen Yöntemler ve Alınan Dersler (Tekrarlama!)
- **Gemini Native TTS (`gemini-2.5-flash-preview-tts`):** Yetişkin formant yapısı nedeniyle çocuk sesleri yapay kaldı (FFmpeg pitch shift de doğal sonuç vermedi). **Elendi.**
- **ElevenLabs:** Doğal Türkçe çocuk sesi bulunamadı. **Elendi.**
- **Eski Veo Referans Kesimleri:** Tam kesilmediği için iptal edildi (`assets/audio_diyalog/` devre dışı). Yerine yılbaşı temalı sadeleştirilmiş **7 dosyalık ses havuzu** (`3 kız / 3 erkek / 1 erkek ev sahibi`) hazırlanıp `scripts/process_audio_pool.py` ile işlendi.
- **FFmpeg Kesim Sapması:** MP3/MP4 kesimlerinde zaman sapmasını önlemek için `trim`/`atrim` + `setpts`/`asetpts=PTS-STARTPTS` kullanılmalı.
- **Sahne 2 Yan Profil / Sırtı Dönük Sorunu:** Eski merdiven CCTV açısında `inswapper_128` yan profil ve arkası dönük karelerde yüz atladı. Sahne 2, kapı açılışı + üstten ev sahibi POV açısına (`sahne2_kapi_pov.mp4`) geçirildi; ev sahibi kadraj dışında kaldığı için yanlış yüz eşleşmesi sıfırlandı (`309` karede `201` sol / `198` sağ yüz eşleşmesi doğrulandı).
- **Modal.com Build ve GPU Notları:** `add_python="3.11"` imajında `insightface` derlemesi `clang++` aradığı için `.apt_install(..., "g++")` + `.env({"CC": "gcc", "CXX": "g++"})` ile çözüldü (`34.68 sn` build). `inswapper_128.onnx` otomatik inmediği için Modal Volume `/models/` altına yüklendi. T4 GPU için ödeme yöntemi + `$0.02` Spend Limit tanımlandı.

## 5. Zorunlu Çalışma ve Git Kuralları
1. Her görev başında `git pull` çek; bitiminde `AGENTS.md` ilerleme kaydını güncelleyip `git push` yap.
2. Her ajan görevi tek seferde en fazla 2-3 dosyaya dokunur (Atomik Mikro İşlem).
3. Aynı dosya üzerinde eşzamanlı iki ajan çalıştırma.
4. Bir ajan hatayı 2 denemede çözemezse durdur ve hatayı sohbete getir.

## 6. Yapılanlar ve İlerleme Kaydı
- [x] Kök dosyalar (`.gitignore`, `.antigravityignore`, `AGENTS.md`, `GEMINI.md`) ve GitHub reposu kuruldu.
- [x] Yeni `template_master.mp4` (`720x1280`, `30fps`, `10.230 sn`, Sahne 1 Dürbün + Sahne 2 Kapı Açılışı POV, `00:03.514` geçişli) oluşturuldu.
- [x] 7 dosyalık ses havuzu (`3 kız`, `3 erkek`, `1 erkek ev sahibi`) `scripts/process_audio_pool.py` ile CCTV filtresinden geçirildi ve `3300 ms` / `6800 ms` zamanlaması çevrimdışı doğrulandı.
- [x] `backend_modal/` (Modal Volume `zil-bas-vol`, T4 GPU `face_swapper.py`, CPU FFmpeg `video_mixer.py`, FastAPI `app.py`) canlıya alındı (`/health` ve `/audio-list` doğrulandı).

- [x] Adım 2 tamamlandı: `frontend/js/api.js`, `frontend/js/sync-player.js` ve `frontend/js/app.js` (0-kota senkron önizleme ve MP4 indirme akışı) oluşturuldu.
- [x] Frontend 2 ayrı adım kartı (fotoğraf / ses seçimi) + sonuç modalı (#result-section, ESC/kapat/sıfırla) ve kullanıcı dostu ses etiketi eklendi.
- [x] PWA kurulumu tamamlandı (`frontend/icon.svg`, `frontend/manifest.json`, `frontend/sw.js`).
- [x] Frontend kullanıcı giriş kapısı (`#auth-gate`), URL/localStorage oturum doğrulama ve kota göstergesi (`#user-bar` / `#quota-badge`) eklendi (`frontend/js/api.js`, `frontend/index.html`, `frontend/js/app.js`).
- [x] Auth, kota yönetimi ve yönetici paneli (`frontend/admin.html`, `frontend/js/admin.js`) tamamlandı; canlı Vercel yayını (`https://zil-bas-pwa.vercel.app/`) aktif.
- [x] Ön uç Akım Modu (template_id, raw_swap orijinal sesli önizleme + doğrudan MP4 indirme, mod/kalıp seçici) eklendi.
- [x] Yılbaşı temalı saf CSS görsel makyaj (`.site-signature` dahil), Akım Modu pill kontrolleri ve yönetici paneli video/kullanıcı istatistik şeridi (`#admin-stats-grid`) tamamlandı.
- [x] `backend_modal/face_swapper.py` güncellendi: çok-kareli referans (ilk 150 karede en iyi 8 kare ortalaması), `det_thresh=0.28`, `sim_threshold=0.18`, 10 karelik konum fallback, ROI flicker kurtarma ve teşhis sayaçları (`frames_with_2_faces`, `roi_recovered_left`, `roi_recovered_right`) eklendi.
- [x] Frontend tek mod (`akim_ee` / `raw_swap`) olarak sadeleştirildi; mod/alt-şablon/ses seçicileri gizlendi, saf CSS çok katmanlı kar yağışı + inline SVG yılbaşı arka plan silüetleri ve ~2 dakikalık animasyonlu bekleme ekranı (ilerleme çubuğu, sayaç, dönen mesajlar, ekran kilitleme uyarısı) eklendi.
 [x] template_akim_ek.mp4 şablonlu içeriklerde ön yüzdeki erkek modele saç geldiğinde yüzün tanınmasını engellediği için standart template_akim_cocuk.mp4 şablonu kullanılacak şekilde akım bölümü güncellendi tek seçeneğe indirildi.
  [x] arayüzde görsel iyileştirmelerle kar efekti ayarlandı bekleem satırı güncellendi.
  - [x] `backend_modal/face_swapper.py` güncellendi: çok-kareli referans (ilk 150 karede en iyi 8 kare ortalaması), `det_thresh=0.28`, `sim_threshold=0.18`, 10 karelik konum fallback, ROI flicker kurtarma ve teşhis sayaçları eklendi.
- [x] Frontend tek mod (`akim_ee` / `raw_swap`) olarak sadeleştirildi; "Videoyu Oluştur" tetikleme hatası giderildi, fotoğraf etiketleri ("Öndeki Kişi" / "Arkadaki Kişi") temizlendi, üst başlık parlak pill stiline alındı ve ~2 dakikalık animasyonlu yılbaşı bekleme ekranı eklendi.
- [x] `admin.html` / `admin.js` 3'lü toplu istatistik şeridi (`#admin-stats-grid`) tüm kullanıcı işlemlerinde anlık güncellenecek şekilde düzeltildi.