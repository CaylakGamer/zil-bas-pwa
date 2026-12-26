# AGENTS.md — Zil Basma (No: 14) İnteraktif Video PWA

## 1. Proje Özeti ve Sürüm 1 Kısıtları
- **Amaç:** 2 çocuğun fotoğrafıyla nostaljik Türk apartmanı (No: 14) yılbaşı gecesi "zil çalıp kaçma" CCTV videosu üreten mobil öncelikli PWA.
- **Kişi Sayısı:** Sürüm 1'de sabit **2 çocuk** (Erkek/Kız seçimi) + **1 erkek ev sahibi** (kadın ev sahibi Sürüm 1 dışı).
- **0-Kota Önizleme:** Modal.com T4 GPU'da Face Swap yalnızca 1 kez yapılır. "Sesi Değiştir" özelliği tarayıcıda (`<video>` + `<audio>`) `assets/audio_pool/` MP3'lerini GPU'ya gitmeden çalar. Son indirmede FFmpeg ile ses + CCTV HUD gömülür.

## 2. Teknik Standartlar ve Kilitli Sabitler
- **Video Formatı:** `720x1280` (9:16), `30 fps`, `libx264`, `-pix_fmt yuv420p`, `-movflags +faststart`, `aac 128k`.
- **Sahne Geçişi (`CAM-01` → `CAM-02`):** `00:03.514` sn.
- **Orijinal Ses Kesim Anı:** `00:04.346` sn (100 ms yumuşak geçişle `0.0`).
- **Ses Filtresi:** Bandpass (`highpass=f=300, lowpass=f=3400`) + `acompressor` + `loudnorm=I=-16:TP=-1.5:LRA=11`.
- **Veo Referans Kesim Süreleri (`scripts/split_diyalog.py`):**
  - `ev_sahibi_01.mp3`: `0.00` → `3.91` sn
  - `erkek_cevap_01.mp3`: `3.91` → `7.30` sn
  - `kiz_cevap_01.mp3`: `7.40` → son (`atrim` + `asetpts=PTS-STARTPTS` ile örnek bazlı kesildi)

## 3. Klasör Haritası
- `assets/raw/` — Ham sahneler (Git dışı)
- `assets/templates/` — `template_master.mp4` ve yerel test çıktıları (Git dışı)
- `assets/audio_diyalog/` — Varsayılan 3 doğal diyalog MP3'ü / klonlama referansları (Git dışı)
- `assets/audio_pool/` — Rastgele ses havuzu: `cocuk_erkek/` (8), `cocuk_kiz/` (8), `ev_sahibi/` (4) (Git dışı)
- `scripts/` — `merge_template.py` (CCTV + ses miksaj), `extract_veo_audio.py`, `split_diyalog.py` (örnek bazlı kesici)
- `backend_modal/` — Modal.com T4 GPU Face Swap & FFmpeg mixer (Sıradaki)
- `frontend/` — Vercel üzerinde çalışacak Vanilla JS PWA (Sıradaki)

## 4. Denenen Yöntemler ve Alınan Dersler (Tekrarlama!)
- **Gemini Native TTS (`gemini-2.5-flash-preview-tts`):** `v1beta` ile test edildi; yetişkin formant yapısı nedeniyle çocuk sesleri yapay kaldı (FFmpeg `asetrate` pitch shift de doğal sonuç vermedi). **Elendi.**
- **ElevenLabs:** Doğal Türkçe çocuk sesi bulunamadı. **Elendi.**
- **Veo Audio Harvesting:** Ses doğallığı çok yüksek, ancak günlük kota/limit 23 klip için yetersiz. Sadece **3 ana referans diyalog** elde edilmek için kullanıldı ve başarıyla ayrıştırıldı.
- **FFmpeg Kesim Sapması:** MP3'te `-ss`/`-to` + `loudnorm` birlikte kullanıldığında zaman sapması oluyor; kesim mutlaka `atrim` + `asetpts=PTS-STARTPTS` filtresiyle `loudnorm` öncesinde yapılmalı.
- **Kesinleşen Ses Stratejisi:** Kalan 20 havuz klibi, `assets/audio_diyalog/` içindeki 3 doğal Veo referans sesi kullanılarak **`fish.audio` (Voice Cloning)** üzerinden üretilecek.

## 5. Zorunlu Çalışma ve Git Kuralları
1. Her görev başında `git pull` çek; bitiminde `AGENTS.md` ilerleme kaydını güncelleyip `git push` yap.
2. Her ajan görevi tek seferde en fazla 2-3 dosyaya dokunur (Atomik Mikro İşlem).
3. Aynı dosya üzerinde eşzamanlı iki ajan çalıştırma.
4. Bir ajan hatayı 2 denemede çözemezse durdur ve hatayı sohbete getir.

## 6. Yapılanlar ve İlerleme Kaydı
- [x] `template_master.mp4` (720x1280, 30fps, `00:03.514` kesimli) oluşturuldu.
- [x] `scripts/merge_template.py` ile CCTV HUD (`CAM-01/02`, yanıp sönen `REC`, canlı sayaç) ve `00:04.346` ses kesimli miksaj doğrulandı.
- [x] Kök dosyalar (`.gitignore`, `.antigravityignore`, `AGENTS.md`, `GEMINI.md`) ve GitHub reposu kuruldu.
- [x] Veo pilot kaydından 3 doğal referans diyalog (`ev_sahibi_01.mp3`, `erkek_cevap_01.mp3`, `kiz_cevap_01.mp3`) `scripts/split_diyalog.py` (`atrim`) ile hatasız ayrıldı.
- [ ] **YARINKİ 1. ADIM:** `fish.audio` üzerinden 3 referans sesi klonlayıp 20 havuz klibini (`8 kız`, `8 erkek`, `4 erkek ev sahibi`) `assets/audio_pool/` altına kaydetmek.
- [ ] **YARINKİ 2. ADIM:** `backend_modal/` (Modal.com T4 GPU Face Swap + FFmpeg mixer) kurulumu.
- [ ] **YARINKİ 3. ADIM:** `frontend/` (Vercel PWA + 0-kota ses önizleme) kurulumu.