import hmac
import os
import uuid
from pathlib import Path
import modal

APP_NAME = "zil-bas-backend"
VOLUME_NAME = "zil-bas-vol"
VOLUME_MOUNT = "/vol"
ALLOWED_ORIGINS = [
    "https://zil-bas-pwa.vercel.app",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
]

app = modal.App(APP_NAME)
vol = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)
admin_secret = modal.Secret.from_name("zil-bas-admin-secret")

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
    .add_local_file("backend_modal/auth_store.py", "/root/auth_store.py")
    .add_local_file("backend_modal/templates_config.py", "/root/templates_config.py")
)


@app.function(
    image=gpu_image,
    gpu="T4",
    timeout=300,
    volumes={VOLUME_MOUNT: vol},
)
def run_face_swap_job(
    job_id: str,
    left_img_bytes: bytes,
    right_img_bytes: bytes,
    template_filename: str = "template_master.mp4",
) -> dict:
    from face_swapper import ChildFaceSwapper

    vol.reload()
    template_path = Path(VOLUME_MOUNT) / "assets" / Path(template_filename).name
    if not template_path.exists():
        raise FileNotFoundError(f"Sablon bulunamadi: {template_path.name}")

    job_dir = Path(VOLUME_MOUNT) / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    out_path = job_dir / "swapped.mp4"

    swapper = ChildFaceSwapper(models_dir=f"{VOLUME_MOUNT}/models")
    stats = swapper.swap_video(
        template_path=str(template_path),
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
    secrets=[admin_secret],
)
@modal.asgi_app()
def web_app():
    from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import FileResponse
    from pydantic import BaseModel
    from auth_store import (
        consume_quota,
        create_user,
        delete_user,
        list_users,
        update_user,
        verify_user,
    )
    from templates_config import get_template, list_public_templates
    from video_mixer import mix_final_video

    api = FastAPI(title="Zil Bas PWA Backend")
    api.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    pool_dir = Path(VOLUME_MOUNT) / "assets" / "audio_pool"

    def require_admin(x_admin_key: str | None) -> None:
        expected = os.environ.get("ADMIN_KEY", "")
        if not expected or not x_admin_key or not hmac.compare_digest(x_admin_key, expected):
            raise HTTPException(401, "Yonetici sifresi hatali.")

    def require_user(x_username: str | None, x_password: str | None) -> dict:
        if not x_username or not x_password:
            raise HTTPException(401, "Giris yapmaniz gerekiyor.")
        vol.reload()
        user = verify_user(x_username, x_password)
        if not user:
            raise HTTPException(401, "Kullanici adi veya sifre hatali.")
        return user

    class CreateUserReq(BaseModel):
        quota: int = 3
        note: str = ""

    class UpdateUserReq(BaseModel):
        quota: int | None = None
        active: bool | None = None
        note: str | None = None

    @api.get("/health")
    def health():
        return {"status": "ok"}

    @api.get("/templates")
    def templates_list():
        return {"templates": list_public_templates()}

    @api.post("/auth/login")
    def auth_login(
        x_username: str | None = Header(default=None),
        x_password: str | None = Header(default=None),
    ):
        user = require_user(x_username, x_password)
        remaining = max(0, int(user["quota"]) - int(user["used"]))
        return {
            "username": user["username"],
            "quota": user["quota"],
            "used": user["used"],
            "remaining": remaining,
            "note": user.get("note", ""),
        }

    @api.get("/admin/users")
    def admin_list_users(x_admin_key: str | None = Header(default=None)):
        require_admin(x_admin_key)
        vol.reload()
        return {"users": list_users()}

    @api.post("/admin/users")
    def admin_create_user(
        payload: CreateUserReq,
        x_admin_key: str | None = Header(default=None),
    ):
        require_admin(x_admin_key)
        vol.reload()
        user = create_user(quota=payload.quota, note=payload.note)
        vol.commit()
        return {"user": user}

    @api.patch("/admin/users/{username}")
    def admin_update_user(
        username: str,
        payload: UpdateUserReq,
        x_admin_key: str | None = Header(default=None),
    ):
        require_admin(x_admin_key)
        vol.reload()
        user = update_user(
            username,
            quota=payload.quota,
            active=payload.active,
            note=payload.note,
        )
        if not user:
            raise HTTPException(404, "Kullanici bulunamadi.")
        vol.commit()
        return {"user": user}

    @api.delete("/admin/users/{username}")
    def admin_delete_user(
        username: str,
        x_admin_key: str | None = Header(default=None),
    ):
        require_admin(x_admin_key)
        vol.reload()
        ok = delete_user(username)
        if not ok:
            raise HTTPException(404, "Kullanici bulunamadi.")
        vol.commit()
        return {"deleted": username}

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
        template_id: str = Form("klasik_no14"),
        x_username: str | None = Header(default=None),
        x_password: str | None = Header(default=None),
    ):
        user = require_user(x_username, x_password)
        if int(user["used"]) >= int(user["quota"]):
            raise HTTPException(403, "Video uretim hakkiniz doldu.")

        tpl = get_template(template_id)
        if not tpl:
            raise HTTPException(400, "Gecersiz sablon secimi.")

        left_bytes = await left_photo.read()
        right_bytes = await right_photo.read()
        if not left_bytes or not right_bytes:
            raise HTTPException(400, "Iki fotograf da zorunludur.")

        job_id = uuid.uuid4().hex[:12]
        try:
            stats = run_face_swap_job.remote(
                job_id,
                left_bytes,
                right_bytes,
                tpl["file"],
            )
        except Exception as exc:
            raise HTTPException(422, f"Face Swap hatasi: {exc}")

        vol.reload()
        updated = consume_quota(user["username"])
        vol.commit()
        remaining = max(0, int(updated["quota"]) - int(updated["used"]))

        return {
            "job_id": job_id,
            "template_id": tpl["id"],
            "mode": tpl["mode"],
            "preview_url": f"/preview/{job_id}",
            "download_url": f"/preview/{job_id}?download=1" if tpl["mode"] == "raw_swap" else None,
            "stats": stats,
            "quota": updated["quota"],
            "used": updated["used"],
            "remaining": remaining,
        }

    @api.get("/preview/{job_id}")
    def preview_video(job_id: str, download: bool = False):
        vol.reload()
        video_path = Path(VOLUME_MOUNT) / "jobs" / Path(job_id).name / "swapped.mp4"
        if not video_path.exists():
            raise HTTPException(404, "Onizleme videosu bulunamadi.")
        if download:
            return FileResponse(
                video_path,
                media_type="video/mp4",
                filename="zil_bas_akim.mp4",
            )
        return FileResponse(video_path, media_type="video/mp4")

    @api.post("/render")
    def render_final(
        job_id: str = Form(...),
        child_category: str = Form(...),
        child_audio: str = Form(...),
        host_audio: str = Form("ev_erkek_01.mp3"),
        x_username: str | None = Header(default=None),
        x_password: str | None = Header(default=None),
    ):
        require_user(x_username, x_password)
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