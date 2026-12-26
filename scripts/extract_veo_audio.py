import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_VEO_DIR = ROOT_DIR / "assets" / "raw_veo_voices"
OUT_DIR = ROOT_DIR / "assets" / "audio_test" / "veo_slices"


def get_duration(file_path: Path) -> float:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(file_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(res.stdout.strip())


def detect_speech_segments(
    video_path: Path,
    noise_db: float = -32.0,
    min_silence: float = 0.35,
    min_speech: float = 0.45,
    pad: float = 0.08,
) -> list[tuple[float, float]]:
    """FFmpeg silencedetect ile konuşma aralıklarını (start, end) saniye listesi döndürür."""
    total_dur = get_duration(video_path)
    cmd = [
        "ffmpeg", "-i", str(video_path),
        "-vn", "-af", f"silencedetect=noise={noise_db}dB:d={min_silence}",
        "-f", "null", "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    stderr = res.stderr

    starts = [float(m) for m in re.findall(r"silence_start:\s*([0-9.]+)", stderr)]
    ends = [float(m) for m in re.findall(r"silence_end:\s*([0-9.]+)", stderr)]

    # Sessizlik aralıklarını (s_start, s_end) çiftlerine çevir
    silences = []
    for i, s_start in enumerate(starts):
        s_end = ends[i] if i < len(ends) else total_dur
        silences.append((s_start, s_end))

    # Sessizliklerin tersini alarak konuşma bloklarını çıkar
    segments = []
    cursor = 0.0
    for s_start, s_end in silences:
        if s_start - cursor >= min_speech:
            seg_start = max(0.0, cursor - pad)
            seg_end = min(total_dur, s_start + pad)
            segments.append((seg_start, seg_end))
        cursor = s_end

    if total_dur - cursor >= min_speech:
        segments.append((max(0.0, cursor - pad), total_dur))

    # Hiç bölünemezse tüm sesi tek parça döndür
    return segments if segments else [(0.0, total_dur)]


def extract_video(video_path: Path, noise_db: float, min_silence: float) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stem = video_path.stem

    # 1. Önce tam ses kaydını da referans olarak çıkar
    full_mp3 = OUT_DIR / f"{stem}_FULL.mp3"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(video_path),
            "-vn", "-ar", "44100", "-ac", "1",
            "-c:a", "libmp3lame", "-b:a", "128k",
            str(full_mp3),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 2. Konuşma parçalarını otomatik tespit edip ayrı MP3'lere böl
    segments = detect_speech_segments(video_path, noise_db=noise_db, min_silence=min_silence)
    print(f"\n=== {video_path.name} ({len(segments)} parça bulundu) ===")

    for idx, (start, end) in enumerate(segments, start=1):
        part_mp3 = OUT_DIR / f"{stem}_part_{idx:02d}.mp3"
        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{start:.3f}",
            "-to", f"{end:.3f}",
            "-i", str(video_path),
            "-vn",
            "-af", "highpass=f=80,loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar", "44100", "-ac", "1",
            "-c:a", "libmp3lame", "-b:a", "128k",
            str(part_mp3),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"  [{idx:02d}] {start:6.2f}s -> {end:6.2f}s  ({end - start:.2f}s)  =>  {part_mp3.name}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Veo MP4 videolarından doğal diyalog seslerini otomatik ayıklar")
    parser.add_argument("--noise", type=float, default=-32.0, help="Sessizlik eşiği dB (varsayılan: -32)")
    parser.add_argument("--silence", type=float, default=0.35, help="Minimum sessizlik süresi sn (varsayılan: 0.35)")
    args = parser.parse_args()

    RAW_VEO_DIR.mkdir(parents=True, exist_ok=True)
    videos = sorted(RAW_VEO_DIR.glob("*.mp4"))
    if not videos:
        print(f"[BİLGİ] {RAW_VEO_DIR} klasöründe .mp4 dosyası yok. Veo çıktısını buraya koyup tekrar çalıştır.")
        sys.exit(0)

    for vid in videos:
        extract_video(vid, noise_db=args.noise, min_silence=args.silence)

    print(f"\n[TAMAMLANDI] Tüm ses parçaları burada: {OUT_DIR}")


if __name__ == "__main__":
    main()