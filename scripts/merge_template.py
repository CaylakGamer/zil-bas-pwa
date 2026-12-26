import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# --- PROJE YOLLARI ---
ROOT_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_VIDEO = ROOT_DIR / "assets" / "templates" / "template_master.mp4"
AUDIO_DIR = ROOT_DIR / "assets" / "audio_diyalog"
OUTPUT_VIDEO = ROOT_DIR / "assets" / "templates" / "test_output_cctv.mp4"

AUDIO_EV_SAHIBI = AUDIO_DIR / "ev_sahibi_01.mp3"
AUDIO_COCUK_1 = AUDIO_DIR / "erkek_cevap_01.mp3"
AUDIO_COCUK_2 = AUDIO_DIR / "kiz_cevap_01.mp3"

# --- ZAMANLAMA VE SES AYARLARI ---
SCENE_CUT_SEC = 3.514          # CAM-01 -> CAM-02 geçiş saniyesi
MUTE_ORIG_FROM_SEC = 4.346     # Orijinal video sesinin kısılacağı tam an

BG_VOLUME_NORMAL = 0.85        # 00:00.000 - 00:04.346 arası orijinal ses
BG_VOLUME_AFTER_CUT = 0.0      # 00:04.346 sonrası orijinal ses (ölçüm için 0.0; hafif ortam için 0.08 yapılabilir)

# Diyalog başlangıcı ve klipler arası boşluk (ms)
T_EV_SAHIBI_MS = 4346          # Ev sahibi konuşma başlangıcı
GAP_AFTER_HOST_MS = 200        # Ev sahibi bitince 1. çocuk başlamadan önceki boşluk
GAP_BETWEEN_KIDS_MS = 150      # 1. çocuk bitince 2. çocuk başlamadan önceki boşluk

# Yılbaşı gecesi canlı sayaç başlangıç zamanı
START_EPOCH = int(datetime(2026, 12, 31, 23, 59, 48, tzinfo=timezone.utc).timestamp())


def get_duration(file_path: Path) -> float:
    """ffprobe ile medya dosyasının süresini saniye cinsinden döndürür."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(file_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(res.stdout.strip())


def build_and_run() -> None:
    required_files = [TEMPLATE_VIDEO, AUDIO_EV_SAHIBI, AUDIO_COCUK_1, AUDIO_COCUK_2]
    for f in required_files:
        if not f.exists():
            print(f"[HATA] Eksik dosya: {f}")
            sys.exit(1)

    dur_video = get_duration(TEMPLATE_VIDEO)
    dur_ev = get_duration(AUDIO_EV_SAHIBI)
    dur_c1 = get_duration(AUDIO_COCUK_1)
    dur_c2 = get_duration(AUDIO_COCUK_2)

    # Üst üste binmeyi önleyen ardışık zamanlama hesabı (ms)
    t_ev_start = T_EV_SAHIBI_MS
    t_ev_end = int(t_ev_start + dur_ev * 1000)

    t_c1_start = t_ev_end + GAP_AFTER_HOST_MS
    t_c1_end = int(t_c1_start + dur_c1 * 1000)

    t_c2_start = t_c1_end + GAP_BETWEEN_KIDS_MS
    t_c2_end = int(t_c2_start + dur_c2 * 1000)

    print("=== ÖLÇÜM VE ZAMANLAMA TABLOSU ===")
    print(f"  Video Toplam Süre   : {dur_video:.3f} sn ({int(dur_video * 1000)} ms)")
    print(f"  Orijinal Ses Kesimi : {MUTE_ORIG_FROM_SEC:.3f} sn -> ses={BG_VOLUME_AFTER_CUT}")
    print(f"  Ev Sahibi ({dur_ev:.2f}s)  : {t_ev_start} ms -> {t_ev_end} ms")
    print(f"  1. Çocuk  ({dur_c1:.2f}s)  : {t_c1_start} ms -> {t_c1_end} ms")
    print(f"  2. Çocuk  ({dur_c2:.2f}s)  : {t_c2_start} ms -> {t_c2_end} ms")

    if t_c2_end > int(dur_video * 1000):
        print(f"  [UYARI] Son diyalog video süresini {(t_c2_end - int(dur_video * 1000))} ms aşıyor!")

    font_path = r"C\:/Windows/Fonts/consola.ttf"

    # --- VİDEO FİLTRESİ (CCTV HUD) ---
    video_filter = (
        f"[0:v]"
        f"drawbox=x=0:y=0:w=iw:h=72:color=black@0.45:t=fill,"
        f"drawbox=x=0:y=ih-72:w=iw:h=72:color=black@0.45:t=fill,"
        f"drawtext=fontfile='{font_path}':text='CAM-01 [DURBUN]':x=24:y=24:"
        f"fontsize=26:fontcolor=white:enable='lt(t,{SCENE_CUT_SEC})',"
        f"drawtext=fontfile='{font_path}':text='CAM-02 [KORIDOR]':x=24:y=24:"
        f"fontsize=26:fontcolor=white:enable='gte(t,{SCENE_CUT_SEC})',"
        f"drawbox=x=iw-118:y=29:w=16:h=16:color=red:t=fill:enable='lt(mod(t,1),0.5)',"
        f"drawtext=fontfile='{font_path}':text='REC':x=w-92:y=24:"
        f"fontsize=26:fontcolor=red:enable='lt(mod(t,1),0.5)',"
        f"drawtext=fontfile='{font_path}':text='KAT 3 - NO 14':x=24:y=h-48:"
        f"fontsize=24:fontcolor=white@0.9,"
        f"drawtext=fontfile='{font_path}':text='%{{pts\\:gmtime\\:{START_EPOCH}}}':"
        f"x=w-tw-24:y=h-48:fontsize=24:fontcolor=white@0.9"
        f"[vout]"
    )

    # --- SES FİLTRESİ (00:04.346'da 100ms yumuşak kısma + Bandpass + Loudnorm) ---
    # 4.346s -> 4.446s arasında tıkırtı yapmadan BG_VOLUME_AFTER_CUT seviyesine iner
    fade_dur = 0.100
    vol_diff = BG_VOLUME_NORMAL - BG_VOLUME_AFTER_CUT
    bg_vol_expr = (
        f"if(lt(t,{MUTE_ORIG_FROM_SEC}),{BG_VOLUME_NORMAL},"
        f"if(lt(t,{MUTE_ORIG_FROM_SEC + fade_dur:.3f}),"
        f"{BG_VOLUME_NORMAL}-(t-{MUTE_ORIG_FROM_SEC})*({vol_diff / fade_dur:.3f}),"
        f"{BG_VOLUME_AFTER_CUT}))"
    )

    mic_fx = "highpass=f=300,lowpass=f=3400,acompressor=threshold=-18dB:ratio=3:attack=5:release=50"
    audio_filter = (
        f"[0:a]volume='{bg_vol_expr}':eval=frame[bg];"
        f"[1:a]{mic_fx},volume=1.35,adelay={t_ev_start}|{t_ev_start}[a1];"
        f"[2:a]{mic_fx},volume=1.25,adelay={t_c1_start}|{t_c1_start}[a2];"
        f"[3:a]{mic_fx},volume=1.25,adelay={t_c2_start}|{t_c2_start}[a3];"
        f"[bg][a1][a2][a3]amix=inputs=4:duration=first:dropout_transition=2:normalize=0,"
        f"loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
    )

    filter_complex = f"{video_filter};{audio_filter}"

    cmd = [
        "ffmpeg", "-y",
        "-i", str(TEMPLATE_VIDEO),
        "-i", str(AUDIO_EV_SAHIBI),
        "-i", str(AUDIO_COCUK_1),
        "-i", str(AUDIO_COCUK_2),
        "-filter_complex", filter_complex,
        "-map", "[vout]",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "22",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        str(OUTPUT_VIDEO),
    ]

    print("\n=== FFmpeg ÇALIŞTIRILIYOR ===")
    subprocess.run(cmd, check=True)
    print(f"\n[OK] Test çıktısı üretildi: {OUTPUT_VIDEO}")


if __name__ == "__main__":
    build_and_run()