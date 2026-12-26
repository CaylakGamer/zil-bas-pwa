import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
TEST_OUT_DIR = ROOT_DIR / "assets" / "audio_test" / "clean_diyalog"
PROD_OUT_DIR = ROOT_DIR / "assets" / "audio_diyalog"

# (dosya_adı, başlangıç_sn, bitiş_sn) -> Bitiş None ise dosya sonuna kadar alır
CUTS = [
    ("ev_sahibi_01.mp3", 0.00, 3.91),
    ("erkek_cevap_01.mp3", 3.91, 7.30),
    ("kiz_cevap_01.mp3", 7.40, None),
]


def get_duration(file_path: Path) -> float:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(file_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(res.stdout.strip())


def scan_micro_pauses(input_path: Path, noise_db: float = -26.0, min_dur: float = 0.08) -> None:
    """Kısa nefes/cümle arası boşlukları milisaniye hassasiyetinde listeler."""
    total = get_duration(input_path)
    print(f"=== MİKRO DURAKLAMA TARAMASI ({input_path.name} | Toplam: {total:.3f} sn) ===")
    cmd = [
        "ffmpeg", "-i", str(input_path),
        "-vn", "-af", f"silencedetect=noise={noise_db}dB:d={min_dur}",
        "-f", "null", "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    starts = [float(m) for m in re.findall(r"silence_start:\s*([0-9.]+)", res.stderr)]
    ends = [float(m) for m in re.findall(r"silence_end:\s*([0-9.]+)", res.stderr)]

    if not starts:
        print("  Duraklama bulunamadı. --noise -22 ile tekrar dene.")
        return

    for i, s in enumerate(starts):
        e = ends[i] if i < len(ends) else total
        mid = (s + e) / 2
        print(f"  Boşluk {i+1:02d}: {s:6.3f}s -> {e:6.3f}s  (orta nokta: {mid:6.3f}s)")


def split_audio(input_path: Path, apply_to_prod: bool) -> None:
    out_dir = PROD_OUT_DIR if apply_to_prod else TEST_OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    total = get_duration(input_path)

    print(f"\n=== ÖRNEK BAZLI KESİM BAŞLIYOR ({input_path.name} -> {out_dir}) ===")
    for filename, start, end in CUTS:
        actual_end = total if end is None else min(end, total)
        out_path = out_dir / filename

        # Sesi 0'dan çözüp örnek bazlı (sample-accurate) keser, ardından filtreleri uygular
        af_chain = (
            f"atrim=start={start:.3f}:end={actual_end:.3f},"
            f"asetpts=PTS-STARTPTS,"
            f"highpass=f=80,"
            f"loudnorm=I=-16:TP=-1.5:LRA=11"
        )

        cmd = [
            "ffmpeg", "-y",
            "-i", str(input_path),
            "-vn",
            "-af", af_chain,
            "-ar", "44100", "-ac", "1",
            "-c:a", "libmp3lame", "-b:a", "128k",
            str(out_path),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"  [OK] {filename:<20} | {start:5.2f}s -> {actual_end:5.2f}s ({actual_end - start:.2f}s)")


def main() -> None:
    parser = argparse.ArgumentParser(description="MP3/MP4 tam kayıttan 3 ana diyalogu hassas süreyle keser")
    parser.add_argument("input_file", help="Kaynak .mp3 veya .mp4 dosya yolu")
    parser.add_argument("--scan", action="store_true", help="Kesim yapmadan mikro duraklama saniyelerini yazdır")
    parser.add_argument("--noise", type=float, default=-26.0, help="Tarama eşiği dB (varsayılan: -26)")
    parser.add_argument("--apply", action="store_true", help="Doğrudan assets/audio_diyalog/ üzerine yaz")
    args = parser.parse_args()

    src = Path(args.input_file)
    if not src.exists():
        print(f"[HATA] Dosya bulunamadı: {src}")
        sys.exit(1)

    if args.scan:
        scan_micro_pauses(src, noise_db=args.noise)
    else:
        split_audio(src, apply_to_prod=args.apply)


if __name__ == "__main__":
    main()