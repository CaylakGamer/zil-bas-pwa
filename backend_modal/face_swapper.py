import subprocess
from pathlib import Path

import cv2
import insightface
import numpy as np
from insightface.app import FaceAnalysis


def _largest_face(faces):
    if not faces:
        return None
    return max(
        faces,
        key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]),
    )


def _cosine_sim(emb1: np.ndarray, emb2: np.ndarray) -> float:
    return float(np.dot(emb1, emb2))


class ChildFaceSwapper:
    def __init__(self, models_dir: str = "/vol/models"):
        self.models_dir = Path(models_dir)
        self.models_dir.mkdir(parents=True, exist_ok=True)

        swapper_path = self.models_dir / "inswapper_128.onnx"
        if not swapper_path.exists():
            raise FileNotFoundError(
                f"Model eksik: {swapper_path}. "
                "Lutfen 'modal volume put zil-bas-vol inswapper_128.onnx /models/inswapper_128.onnx' ile yukleyin."
            )

        providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
        self.analyzer = FaceAnalysis(
            name="buffalo_l",
            root=str(self.models_dir),
            providers=providers,
        )
        self.analyzer.prepare(ctx_id=0, det_size=(640, 640), det_thresh=0.35)
        self.swapper = insightface.model_zoo.get_model(
            str(swapper_path),
            providers=providers,
        )

    def _extract_source_face(self, img_bytes: bytes, label: str):
        arr = np.frombuffer(img_bytes, np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError(f"{label} gorseli okunamadi.")
        face = _largest_face(self.analyzer.get(img))
        if face is None:
            raise ValueError(f"{label} gorselinde yuz tespit edilemedi.")
        return face

    def _find_template_refs(self, video_path: str, max_scan_frames: int = 120):
        cap = cv2.VideoCapture(video_path)
        ref_left, ref_right = None, None
        try:
            for _ in range(max_scan_frames):
                ok, frame = cap.read()
                if not ok:
                    break
                faces = self.analyzer.get(frame)
                if len(faces) >= 2:
                    top_two = sorted(
                        faces,
                        key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]),
                        reverse=True,
                    )[:2]
                    top_two.sort(key=lambda f: f.bbox[0])
                    ref_left = top_two[0].normed_embedding
                    ref_right = top_two[1].normed_embedding
                    break
        finally:
            cap.release()

        if ref_left is None or ref_right is None:
            raise RuntimeError("Sablon videonun ilk sahnesinde 2 cocuk yuzu bulunamadi.")
        return ref_left, ref_right

    def swap_video(
        self,
        template_path: str,
        left_img_bytes: bytes,
        right_img_bytes: bytes,
        output_path: str,
        sim_threshold: float = 0.25,
    ) -> dict:
        src_left = self._extract_source_face(left_img_bytes, "Sol cocuk")
        src_right = self._extract_source_face(right_img_bytes, "Sag cocuk")
        ref_left, ref_right = self._find_template_refs(template_path)

        cap = cv2.VideoCapture(template_path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        tmp_raw = str(Path(output_path).with_suffix(".raw.mp4"))
        writer = cv2.VideoWriter(
            tmp_raw,
            cv2.VideoWriter_fourcc(*"mp4v"),
            fps,
            (width, height),
        )

        total_frames = 0
        swapped_left = 0
        swapped_right = 0

        try:
            cam1_end_frame = int(3.514 * fps)
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                total_frames += 1

                faces = self.analyzer.get(frame)
                if faces:
                    candidates = []
                    for face in faces:
                        s_l = _cosine_sim(face.normed_embedding, ref_left)
                        s_r = _cosine_sim(face.normed_embedding, ref_right)
                        candidates.append((face, s_l, s_r))

                    used_left = False
                    used_right = False

                    # En yuksek benzerlikten baslayarak sol/sag eslestir
                    active_thresh = 0.14 if total_frames <= cam1_end_frame else sim_threshold

                    pairs = []
                    for idx, (_, s_l, s_r) in enumerate(candidates):
                        if s_l >= active_thresh:
                            pairs.append((s_l, idx, "L"))
                        if s_r >= active_thresh:
                            pairs.append((s_r, idx, "R"))
                    pairs.sort(key=lambda x: x[0], reverse=True)

                    assigned_faces = set()
                    for _, idx, side in pairs:
                        if idx in assigned_faces:
                            continue
                        if side == "L" and not used_left:
                            frame = self.swapper.get(
                                frame, candidates[idx][0], src_left, paste_back=True
                            )
                            used_left = True
                            assigned_faces.add(idx)
                            swapped_left += 1
                        elif side == "R" and not used_right:
                            frame = self.swapper.get(
                                frame, candidates[idx][0], src_right, paste_back=True
                            )
                            used_right = True
                            assigned_faces.add(idx)
                            swapped_right += 1
                        if used_left and used_right:
                            break

                writer.write(frame)
        finally:
            cap.release()
            writer.release()

        # H.264 (yuv420p + faststart) kodla ve sablonun orijinal sesini tasi
        cmd = [
            "ffmpeg",
            "-y",
            "-v", "error",
            "-i", tmp_raw,
            "-i", template_path,
            "-map", "0:v:0",
            "-map", "1:a?",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-c:a", "copy",
            output_path,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        Path(tmp_raw).unlink(missing_ok=True)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg hatasi: {res.stderr.strip()}")

        return {
            "total_frames": total_frames,
            "swapped_left_frames": swapped_left,
            "swapped_right_frames": swapped_right,
        }