import uuid
from pathlib import Path
import modal

APP_NAME = "zil-bas-backend"
VOLUME_NAME = "zil-bas-vol"
VOLUME_MOUNT = "/vol"

app = modal.App(APP_NAME)
vol = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)

gpu_image = (
    modal.Image.from_registry(
        "nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04",
        add_python="3.11",
    )
    .apt_install("ffmpeg", "libgl1", "libglib2.0-0", "g++")
    .env({"CC": "gcc", "CXX": "g++"})
    .pip_install(
        "insightface==0.7.3",
        "onnxruntime-gpu==1.19.2",
        "opencv-python-headless==4.10.0.84",
        "numpy<2",
    )
    .add_local_file("backend_modal/face_swapper.py", "/root/face_swapper.py")
)

cpu_image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg", "fonts-dejavu-core")
    .pip_install("fastapi[standard]", "python-multipart")
    .add_local_file("backend_modal/video_mixer.py", "/root/video_mixer.py")
)


@app.function(
    image=gpu_image,
    gpu="T4",
    timeout=300,
    volumes={VOLUME_MOUNT: vol},
)
def run_face_swap_job(job_id: str, left_img_bytes: bytes, right_img_bytes: bytes) -> dict:
    from face_swapper import ChildFaceSwapper

    template_path = f"{VOLUME_MOUNT}/assets/template_master.mp4"
    job_dir = Path(VOLUME_MOUNT) / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    out_path = job_dir / "swapped.mp4"

    swapper = ChildFaceSwapper(models_dir=f"{VOLUME_MOUNT}/models")
    stats = swapper.swap_video(
        template_path=template_path,
        left_img_bytes=left_img_bytes,
        right_img_bytes=right_img_bytes,
        output_path=str(out_path),
    )
    vol.commit()
    return stats


@app.function(
    image=cpu_image,
    cpu=2,
    timeout=180,
    volumes={VOLUME_MOUNT: vol},
)
@modal.asgi_app()
def web_app():
    from fastapi import FastAPI, File, Form, HTTPException, UploadFile
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import FileResponse
    from video_mixer import mix_final_video

    api = FastAPI(title="Zil Bas PWA Backend")
    api.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    pool_dir = Path(VOLUME_MOUNT) / "assets" / "audio_pool"

    @api.get("/health")
    def health():
        return {"status": "ok"}

    @api.get("/audio-list")
    def audio_list():
        vol.reload()
        return {
            "ev_sahibi": sorted(p.name for p in (pool_dir / "ev_sahibi").glob("*.mp3")),
            "cocuk_erkek": sorted(p.name for p in (pool_dir / "cocuk_erkek").glob("*.mp3")),
            "cocuk_kiz": sorted(p.name for p in (pool_dir / "cocuk_kiz").glob("*.mp3")),
        }

    @api.get("/audio/{category}/{filename}")
    def get_audio(category: str, filename: str):
        if category not in {"ev_sahibi", "cocuk_erkek", "cocuk_kiz"}:
            raise HTTPException(400, "Gecersiz ses kategorisi.")
        target = (pool_dir / category / Path(filename).name).resolve()
        if not target.exists():
            raise HTTPException(404, "Ses dosyasi bulunamadi.")
        return FileResponse(target, media_type="audio/mpeg")

    @api.post("/swap")
    async def swap_endpoint(
        left_photo: UploadFile = File(...),
        right_photo: UploadFile = File(...),
    ):
        left_bytes = await left_photo.read()
        right_bytes = await right_photo.read()
        if not left_bytes or not right_bytes:
            raise HTTPException(400, "Iki cocuk fotografi da zorunludur.")

        job_id = uuid.uuid4().hex[:12]
        try:
            stats = run_face_swap_job.remote(job_id, left_bytes, right_bytes)
        except Exception as exc:
            raise HTTPException(422, f"Face Swap hatasi: {exc}")

        return {"job_id": job_id, "preview_url": f"/preview/{job_id}", "stats": stats}

    @api.get("/preview/{job_id}")
    def preview_video(job_id: str):
        vol.reload()
        video_path = Path(VOLUME_MOUNT) / "jobs" / Path(job_id).name / "swapped.mp4"
        if not video_path.exists():
            raise HTTPException(404, "Onizleme videosu bulunamadi.")
        return FileResponse(video_path, media_type="video/mp4")

    @api.post("/render")
    def render_final(
        job_id: str = Form(...),
        child_category: str = Form(...),
        child_audio: str = Form(...),
        host_audio: str = Form("ev_erkek_01.mp3"),
    ):
        if child_category not in {"cocuk_erkek", "cocuk_kiz"}:
            raise HTTPException(400, "Gecersiz cocuk ses kategorisi.")

        vol.reload()
        job_dir = Path(VOLUME_MOUNT) / "jobs" / Path(job_id).name
        swapped_path = job_dir / "swapped.mp4"
        if not swapped_path.exists():
            raise HTTPException(404, "Job bulunamadi.")

        host_path = pool_dir / "ev_sahibi" / Path(host_audio).name
        child_path = pool_dir / child_category / Path(child_audio).name
        final_path = job_dir / f"final_{Path(child_audio).stem}.mp4"

        mix_final_video(swapped_path, host_path, child_path, final_path)
        vol.commit()

        return FileResponse(
            final_path,
            media_type="video/mp4",
            filename="zil_bas_no14.mp4",
        )

    return api