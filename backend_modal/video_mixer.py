import subprocess
from datetime import datetime, timezone
from pathlib import Path

SCENE_CUT_SEC = 3.514
MUTE_ORIG_FROM_SEC = 3.300
BG_VOLUME_NORMAL = 0.85
BG_VOLUME_AFTER_CUT = 0.08  # Kapı açılışı ve ayak sesleri hafif kalsın

T_EV_SAHIBI_MS = 3300
T_KACIS_MS = 6800
GAP_AFTER_HOST_MS = 150

START_EPOCH = int(datetime(2026, 12, 31, 23, 59, 48, tzinfo=timezone.utc).timestamp())
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"


def get_duration(file_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(file_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(res.stdout.strip())


def mix_final_video(
    swapped_video: Path,
    host_audio: Path,
    child_audio: Path,
    output_path: Path,
) -> dict:
    for p in (swapped_video, host_audio, child_audio):
        if not p.exists():
            raise FileNotFoundError(f"Eksik dosya: {p}")

    dur_video = get_duration(swapped_video)
    dur_ev = get_duration(host_audio)
    dur_child = get_duration(child_audio)

    t_ev_start = T_EV_SAHIBI_MS
    t_child_start = T_KACIS_MS

    # Sadece Sahne 1 (t < 3.514) icin CCTV HUD
    hud_en = f"lt(t,{SCENE_CUT_SEC})"
    rec_en = f"lt(t,{SCENE_CUT_SEC})*lt(mod(t,1),0.5)"

    video_filter = (
        f"[0:v]"
        f"drawbox=x=0:y=0:w=iw:h=72:color=black@0.45:t=fill:enable='{hud_en}',"
        f"drawbox=x=0:y=ih-72:w=iw:h=72:color=black@0.45:t=fill:enable='{hud_en}',"
        f"drawtext=fontfile='{FONT_PATH}':text='CAM-01 [DURBUN]':x=24:y=24:"
        f"fontsize=26:fontcolor=white:enable='{hud_en}',"
        f"drawbox=x=iw-118:y=29:w=16:h=16:color=red:t=fill:enable='{rec_en}',"
        f"drawtext=fontfile='{FONT_PATH}':text='REC':x=w-92:y=24:"
        f"fontsize=26:fontcolor=red:enable='{rec_en}',"
        f"drawtext=fontfile='{FONT_PATH}':text='KAT 3 - NO 14':x=24:y=h-48:"
        f"fontsize=24:fontcolor=white@0.9:enable='{hud_en}',"
        f"drawtext=fontfile='{FONT_PATH}':text='%{{pts\\:gmtime\\:{START_EPOCH}}}':"
        f"x=w-tw-24:y=h-48:fontsize=24:fontcolor=white@0.9:enable='{hud_en}'"
        f"[vout]"
    )

    fade_dur = 0.100
    vol_diff = BG_VOLUME_NORMAL - BG_VOLUME_AFTER_CUT
    bg_vol_expr = (
        f"if(lt(t,{MUTE_ORIG_FROM_SEC}),{BG_VOLUME_NORMAL},"
        f"if(lt(t,{MUTE_ORIG_FROM_SEC + fade_dur:.3f}),"
        f"{BG_VOLUME_NORMAL}-(t-{MUTE_ORIG_FROM_SEC})*({vol_diff / fade_dur:.3f}),"
        f"{BG_VOLUME_AFTER_CUT}))"
    )

    audio_filter = (
        f"[0:a]volume='{bg_vol_expr}':eval=frame[bg];"
        f"[1:a]volume=1.35,adelay={t_ev_start}|{t_ev_start}[a1];"
        f"[2:a]volume=1.25,adelay={t_child_start}|{t_child_start}[a2];"
        f"[bg][a1][a2]amix=inputs=3:duration=first:dropout_transition=2:normalize=0,"
        f"loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
    )

    cmd = [
        "ffmpeg",
        "-y",
        "-v", "error",
        "-i", str(swapped_video),
        "-i", str(host_audio),
        "-i", str(child_audio),
        "-filter_complex", f"{video_filter};{audio_filter}",
        "-map", "[vout]",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "22",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        str(output_path),
    ]

    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg miksaj hatasi: {res.stderr.strip()}")

    return {
        "video_sec": round(dur_video, 3),
        "host_start_ms": t_ev_start,
        "child_start_ms": t_child_start,
        "child_dur_sec": round(dur_child, 2),
    }