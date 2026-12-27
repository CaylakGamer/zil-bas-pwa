import shutil
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
POOL_DIR = ROOT_DIR / "assets" / "audio_pool"
BACKUP_DIR = ROOT_DIR / "assets" / "audio_pool_raw_backup"

AUDIO_FILTER = (
    "highpass=f=300,"
    "lowpass=f=3400,"
    "acompressor,"
    "loudnorm=I=-16:TP=-1.5:LRA=11"
)


def main() -> None:
    if not shutil.which("ffmpeg"):
        print("HATA: 'ffmpeg' PATH icinde bulunamadi.")
        sys.exit(1)

    mp3_files = sorted(POOL_DIR.rglob("*.mp3"))
    if not mp3_files:
        print(f"HATA: {POOL_DIR} altinda islenecek .mp3 dosyasi bulunamadi.")
        sys.exit(1)

    print(f"Toplam {len(mp3_files)} dosya bulundu. CCTV filtresi uygulanıyor...\n")

    for target_file in mp3_files:
        rel_path = target_file.relative_to(POOL_DIR)
        backup_file = BACKUP_DIR / rel_path
        backup_file.parent.mkdir(parents=True, exist_ok=True)

        # Ilk calistirmada ham sesi yedekle (idempotent guvenlik)
        if not backup_file.exists():
            shutil.copy2(target_file, backup_file)

        tmp_file = target_file.with_suffix(".tmp.mp3")
        cmd = [
            "ffmpeg",
            "-y",
            "-v", "error",
            "-i", str(backup_file),
            "-af", AUDIO_FILTER,
            "-ac", "1",
            "-ar", "44100",
            "-c:a", "libmp3lame",
            "-b:a", "128k",
            str(tmp_file),
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            if tmp_file.exists():
                tmp_file.unlink()
            print(f"[HATA] {rel_path}: {result.stderr.strip()}")
            sys.exit(1)

        tmp_file.replace(target_file)
        print(f"[TAMAM] {rel_path}")

    print(f"\nIslem tamamlandi. Ham yedekler: {BACKUP_DIR}")


if __name__ == "__main__":
    main()