import os
import subprocess
import sys
import time
from pathlib import Path

from google import genai
from google.genai import types

ROOT_DIR = Path(__file__).resolve().parent.parent
TEST_OUT_DIR = ROOT_DIR / "assets" / "audio_test"
MODEL_ID = "gemini-2.5-flash-preview-tts"

# Çocuk sesi yeterince ince gelmezse 1.06 - 1.12 arası dene (1.0 = saf Gemini sesi)
CHILD_PITCH_BOOST = 1.0

SAMPLES = [
    (
        "test_ev_erkek.mp3",
        "Charon",
        False,
        "45-50 yaşlarında tok sesli, hafif huysuz ama içten içe gülümseyen bir Türk apartman sakini "
        "erkek sesiyle; gece yarısı kapıyı açıp koridora doğru şaşkın ve hafif kızgın seslenerek söyle: "
        "\"Kim o?! Hey! Yine mi sizsiniz, bu saatte zil mi çalınır?!\"",
    ),
    (
        "test_cocuk_erkek.mp3",
        "Puck",
        True,
        "7-8 yaşlarında afacan, enerjik bir Türk erkek çocuğu sesiyle; "
        "zile basıp kaçarken gülerek, muzip ve canlı bir tonda hızlıca söyle: "
        "\"İyi seneler! Hahaha, yakalayamazsın ki, kaç kaç kaç!\"",
    ),
    (
        "test_cocuk_kiz.mp3",
        "Leda",
        True,
        "7-8 yaşlarında yaramaz, çok neşeli bir Türk kız çocuğu sesiyle; "
        "zile basıp merdivenden kaçarken kıkırdayarak, heyecanlı ve hafif nefes nefese hızlıca söyle: "
        "\"Mutlu yıllar! Ay çok korktum, koşun geliyor!\"",
    ),
]


def pcm_to_mp3(pcm_bytes: bytes, output_path: Path, is_child: bool) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", "pipe:0"]

    if is_child and CHILD_PITCH_BOOST != 1.0:
        tempo = round(1.0 / CHILD_PITCH_BOOST, 3)
        cmd += ["-af", f"asetrate=24000*{CHILD_PITCH_BOOST},aresample=44100,atempo={tempo}"]
    else:
        cmd += ["-ar", "44100"]

    cmd += ["-ac", "1", "-c:a", "libmp3lame", "-b:a", "128k", str(output_path)]
    subprocess.run(cmd, input=pcm_bytes, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def run_test() -> None:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print('[HATA] Önce PowerShell\'de API anahtarını gir: $env:GEMINI_API_KEY="AIza..."')
        sys.exit(1)

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(api_version="v1beta"),
    )
    TEST_OUT_DIR.mkdir(parents=True, exist_ok=True)

    for idx, (filename, voice_name, is_child, prompt) in enumerate(SAMPLES, start=1):
        out_path = TEST_OUT_DIR / filename
        print(f"[{idx}/3] Üretiliyor ({voice_name}) -> {out_path.name} ...", end=" ", flush=True)

        response = client.models.generate_content(
            model=MODEL_ID,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name)
                    )
                ),
            ),
        )

        pcm_data = response.candidates[0].content.parts[0].inline_data.data
        pcm_to_mp3(pcm_data, out_path, is_child=is_child)
        print("OK")

        if idx < len(SAMPLES):
            time.sleep(4.5)

    print(f"\n[TAMAMLANDI] 3 deneme sesi hazır: {TEST_OUT_DIR}")


if __name__ == "__main__":
    run_test()