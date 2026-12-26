import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

from google import genai
from google.genai import types

ROOT_DIR = Path(__file__).resolve().parent.parent
MODEL_ID = "gemini-2.5-flash-preview-tts"

# Sürüm 1'de sadece erkek ev sahibi kullanılıyor (gerekirse True yapılabilir)
INCLUDE_FEMALE_HOST = False

# Ücretsiz katman hız sınırına takılmamak için istekler arası bekleme (saniye)
DELAY_BETWEEN_CALLS_SEC = 4.5

# Çocuk sesleri yeterince ince gelmezse 1.06 - 1.12 arasına çekilebilir (1.0 = saf Gemini TTS)
CHILD_PITCH_BOOST = 1.0

# Rol bazlı ses seçimi ve oyunculuk yönergeleri
ROLE_CONFIG = {
    "cocuk_kiz": {
        "voice": "Leda",
        "style": (
            "7-8 yaşlarında yaramaz, çok neşeli bir Türk kız çocuğu sesiyle; "
            "zile basıp merdivenden kaçarken kıkırdayarak, heyecanlı ve hafif nefes nefese hızlıca söyle:"
        ),
    },
    "cocuk_erkek": {
        "voice": "Puck",
        "style": (
            "7-8 yaşlarında afacan, enerjik bir Türk erkek çocuğu sesiyle; "
            "zile basıp kaçarken gülerek, muzip ve canlı bir tonda hızlıca söyle:"
        ),
    },
    "ev_erkek": {
        "voice": "Charon",
        "style": (
            "45-50 yaşlarında tok sesli, hafif huysuz ama içten içe gülümseyen bir Türk apartman sakini "
            "erkek sesiyle; gece yarısı kapıyı açıp koridora doğru şaşkın ve hafif kızgın seslenerek söyle:"
        ),
    },
    "ev_kadin": {
        "voice": "Aoede",
        "style": (
            "45 yaşlarında bir Türk apartman sakini kadın sesiyle; "
            "gece yarısı kapıyı açıp koridora doğru şaşkın ve hafif sitemkar seslenerek söyle:"
        ),
    },
}

# (rol, göreli_dosya_yolu, metin)
VOICE_LIST = [
    # --- VARSAYILAN DİYALOG SETİ ---
    ("ev_erkek", "assets/audio_diyalog/ev_sahibi_01.mp3", "Kim o?! Hey! Yine mi sizsiniz, bu saatte zil mi çalınır?!"),
    ("cocuk_erkek", "assets/audio_diyalog/erkek_cevap_01.mp3", "İyi seneler! Hahaha, yakalayamazsın ki, kaç kaç kaç!"),
    ("cocuk_kiz", "assets/audio_diyalog/kiz_cevap_01.mp3", "Mutlu yıllar! Ay çok korktum, koşun geliyor!"),

    # --- HAVUZ: KIZ ÇOCUK (01-08) ---
    ("cocuk_kiz", "assets/audio_pool/cocuk_kiz/kiz_01.mp3", "Eyvah, ışık yandı! Kaç kaç kaç!"),
    ("cocuk_kiz", "assets/audio_pool/cocuk_kiz/kiz_02.mp3", "Bastım bastım, koşun yakalanacağız!"),
    ("cocuk_kiz", "assets/audio_pool/cocuk_kiz/kiz_03.mp3", "Hahahaha! Koşsana ya, kapı açılıyor!"),
    ("cocuk_kiz", "assets/audio_pool/cocuk_kiz/kiz_04.mp3", "Yakaladılar bizi arkadaş! Hadi topuk, iyi seneler!"),
    ("cocuk_kiz", "assets/audio_pool/cocuk_kiz/kiz_05.mp3", "Zil çaldı! Durma koş, arkana bakma!"),
    ("cocuk_kiz", "assets/audio_pool/cocuk_kiz/kiz_06.mp3", "Abi vallahi geliyor! Kaçın, mutlu yıllar!"),
    ("cocuk_kiz", "assets/audio_pool/cocuk_kiz/kiz_07.mp3", "Ay çok korktum, koş koş köşeyi dönelim!"),
    ("cocuk_kiz", "assets/audio_pool/cocuk_kiz/kiz_08.mp3", "Yılbaşı şakası tamam! Hadi kaçalım!"),

    # --- HAVUZ: ERKEK ÇOCUK (01-08) ---
    ("cocuk_erkek", "assets/audio_pool/cocuk_erkek/erkek_01.mp3", "Eyvah, ışık yandı! Kaç kaç kaç!"),
    ("cocuk_erkek", "assets/audio_pool/cocuk_erkek/erkek_02.mp3", "Bastım bastım, koşun yakalanacağız!"),
    ("cocuk_erkek", "assets/audio_pool/cocuk_erkek/erkek_03.mp3", "Hahahaha! Koşsana ya, kapı açılıyor!"),
    ("cocuk_erkek", "assets/audio_pool/cocuk_erkek/erkek_04.mp3", "Yakaladılar bizi arkadaş! Hadi topuk, iyi seneler!"),
    ("cocuk_erkek", "assets/audio_pool/cocuk_erkek/erkek_05.mp3", "Zil çaldı! Durma koş, arkana bakma!"),
    ("cocuk_erkek", "assets/audio_pool/cocuk_erkek/erkek_06.mp3", "Abi vallahi geliyor! Kaçın, mutlu yıllar!"),
    ("cocuk_erkek", "assets/audio_pool/cocuk_erkek/erkek_07.mp3", "Ay çok korktum, koş koş köşeyi dönelim!"),
    ("cocuk_erkek", "assets/audio_pool/cocuk_erkek/erkek_08.mp3", "Yılbaşı şakası tamam! Hadi kaçalım!"),

    # --- HAVUZ: ERKEK EV SAHİBİ (01-04) ---
    ("ev_erkek", "assets/audio_pool/ev_sahibi/ev_erkek_01.mp3", "Gece yarısı kapı mı çalınır? Sizi gidi yaramazlar!"),
    ("ev_erkek", "assets/audio_pool/ev_sahibi/ev_erkek_02.mp3", "Hey! Kameradan gördüm sizi, boşuna saklanmayın!"),
    ("ev_erkek", "assets/audio_pool/ev_sahibi/ev_erkek_03.mp3", "Aman Allah'ım, yine basıp kaçmışlar! Neyse, mutlu yıllar çocuklar!"),
    ("ev_erkek", "assets/audio_pool/ev_sahibi/ev_erkek_04.mp3", "Kim basıyor bu zile ya?! Kaçın bakalım, yılbaşı hatırına affettim!"),

    # --- HAVUZ: KADIN EV SAHİBİ (Sürüm 1 dışı, INCLUDE_FEMALE_HOST=True ise üretilir) ---
    ("ev_kadin", "assets/audio_pool/ev_sahibi/ev_kadin_01.mp3", "Yine mi siz?! Bu saatte zil mi çalınır, kaçın bakayım!"),
    ("ev_kadin", "assets/audio_pool/ev_sahibi/ev_kadin_02.mp3", "Kim o? Hey! Yine mi zili çalıp kaçtınız, haylazlar!"),
    ("ev_kadin", "assets/audio_pool/ev_sahibi/ev_kadin_03.mp3", "Aa, kimse yok! Kesin bizim mahallenin afacanları, iyi seneler bari!"),
    ("ev_kadin", "assets/audio_pool/ev_sahibi/ev_kadin_04.mp3", "Durun bakalım nereye kaçıyorsunuz! Yakalarsam görürsünüz!"),
]


def pcm_to_mp3(pcm_bytes: bytes, output_path: Path, is_child: bool) -> None:
    """Gemini'nin 24kHz 16-bit mono PCM çıktısını 44.1kHz MP3 olarak kaydeder."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", "pipe:0"]

    if is_child and CHILD_PITCH_BOOST != 1.0:
        tempo = round(1.0 / CHILD_PITCH_BOOST, 3)
        af = f"asetrate=24000*{CHILD_PITCH_BOOST},aresample=44100,atempo={tempo}"
        cmd += ["-af", af]
    else:
        cmd += ["-ar", "44100"]

    cmd += ["-ac", "1", "-c:a", "libmp3lame", "-b:a", "128k", str(output_path)]
    subprocess.run(cmd, input=pcm_bytes, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def generate_all(only_dialog: bool, overwrite: bool) -> None:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("[HATA] GEMINI_API_KEY ortam değişkeni tanımlı değil.")
        print('PowerShell: $env:GEMINI_API_KEY="AIza..."')
        sys.exit(1)

    client = genai.Client(api_key=api_key)

    tasks = []
    for role, rel_path, text in VOICE_LIST:
        if role == "ev_kadin" and not INCLUDE_FEMALE_HOST:
            continue
        if only_dialog and not rel_path.startswith("assets/audio_diyalog/"):
            continue
        tasks.append((role, ROOT_DIR / rel_path, text))

    print(f"Toplam işlenecek klip sayısı: {len(tasks)}")
    for idx, (role, out_path, text) in enumerate(tasks, start=1):
        if out_path.exists() and not overwrite:
            print(f"[{idx}/{len(tasks)}] ATLANDI (mevcut): {out_path.name}")
            continue

        cfg = ROLE_CONFIG[role]
        prompt = f"{cfg['style']} \"{text}\""

        print(f"[{idx}/{len(tasks)}] Üretiliyor ({cfg['voice']}) -> {out_path.name} ...", end=" ", flush=True)
        response = client.models.generate_content(
            model=MODEL_ID,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(
                            voice_name=cfg["voice"]
                        )
                    )
                ),
            ),
        )

        pcm_data = response.candidates[0].content.parts[0].inline_data.data
        is_child = role.startswith("cocuk_")
        pcm_to_mp3(pcm_data, out_path, is_child=is_child)
        print("OK")

        if idx < len(tasks):
            time.sleep(DELAY_BETWEEN_CALLS_SEC)

    print("\n[TAMAMLANDI] Tüm hedeflenen sesler üretildi.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gemini Native TTS toplu ses üretici")
    parser.add_argument("--only-dialog", action="store_true", help="Önce sadece 3 ana diyalogu üretip test et")
    parser.add_argument("--overwrite", action="store_true", help="Mevcut MP3 dosyalarının üzerine yaz")
    args = parser.parse_args()
    generate_all(only_dialog=args.only_dialog, overwrite=args.overwrite)