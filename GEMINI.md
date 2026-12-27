# GEMINI.md — Kota, Model Yönlendirme ve Görev Günlüğü

## Kota ve Araç Öncelik Sırası
1. **VS Code Manuel (0 Kota):** Tek dosya, parametre, CSS/metin düzenlemeleri.
2. **VS Code + Kilo Code (Alibaba Cloud Singapur API):** Öncelikli otonom motor (`Architect` → `Code`).
   - Ağır mimari/bug: `qwen4-max`
   - Standart kodlama: `glm-5.4` / `kimi-k3.1-pro` / `deepseek-v4.1-flash`
   - Hafif iş / `AGENTS.md`: `qwen4-35b-a3b`
3. **Antigravity (AG) Model Matrisi:**
   - Düşük kota / rutin: `Gemini 4 Hydrogen`
   - Orta kota / 1-2 dosya: `Gemini 4 Carbon`
   - Temiz UI / refactor: `Claude Sonnet 5.5`
   - Derin mantık: `Gemini 4 Neon` | Zorlu bug (2 deneme sonrası): `Claude Opus 5.5`

## Sıkı Kurallar
- Medya klasörleri (`.antigravityignore`) bağlama dahil edilmez.
- 3-4 turda bir temiz sohbet/görev açılır.
- 2 başarısız denemede 3. deneme yapılmaz, hata logu sohbete taşınır.

## Görev Günlüğü
- **Görev 1 (Tamamlandı):** `scripts/merge_template.py` CCTV HUD ve `00:04.346` ses kesimi doğrulandı.
- **Görev 2 (Aktif):** Kök MD/ignore dosyaları, ilk `git push` ve `scripts/generate_voices.py` ile gerçekçi çocuk/ev sahibi ses üretimi.
- **PWA Kurulumu (Tamamlandı):** `frontend/icon.svg`, `frontend/manifest.json` ve `frontend/sw.js` (Network-First) oluşturuldu.