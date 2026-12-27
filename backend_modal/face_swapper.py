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


def _face_area(face) -> float:
    return float((face.bbox[2] - face.bbox[0]) * (face.bbox[3] - face.bbox[1]))


def _face_center(bbox):
    return (
        (float(bbox[0]) + float(bbox[2])) / 2.0,
        (float(bbox[1]) + float(bbox[3])) / 2.0,
    )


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
        self.analyzer.prepare(ctx_id=0, det_size=(640, 640), det_thresh=0.28)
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

    def _find_template_refs(self, video_path: str, max_scan_frames: int = 150):
        cap = cv2.VideoCapture(video_path)
        scored_frames = []
        try:
            for _ in range(max_scan_frames):
                ok, frame = cap.read()
                if not ok:
                    break
                faces = self.analyzer.get(frame)
                if len(faces) >= 2:
                    top_two = sorted(faces, key=_face_area, reverse=True)[:2]
                    top_two.sort(key=lambda f: f.bbox[0])
                    score = sum(float(f.det_score) * _face_area(f) for f in top_two)
                    scored_frames.append(
                        (score, top_two[0].normed_embedding, top_two[1].normed_embedding)
                    )
        finally:
            cap.release()

        if not scored_frames:
            raise RuntimeError("Sablon videonun ilk sahnesinde 2 cocuk yuzu bulunamadi.")

        scored_frames.sort(key=lambda item: item[0], reverse=True)
        best_frames = scored_frames[:8]
        ref_left = np.mean([item[1] for item in best_frames], axis=0)
        ref_right = np.mean([item[2] for item in best_frames], axis=0)
        ref_left = ref_left / np.linalg.norm(ref_left)
        ref_right = ref_right / np.linalg.norm(ref_right)
        return ref_left, ref_right

    def swap_video(
        self,
        template_path: str,
        left_img_bytes: bytes,
        right_img_bytes: bytes,
        output_path: str,
        sim_threshold: float = 0.18,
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
        frames_with_2_faces = 0
        roi_recovered_left = 0
        roi_recovered_right = 0

        last_bbox_l = None
        last_bbox_r = None
        last_seen_l = -(10**9)
        last_seen_r = -(10**9)

        try:
            cam1_end_frame = int(3.514 * fps)
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                total_frames += 1

                faces = self.analyzer.get(frame)
                if len(faces) >= 2:
                    frames_with_2_faces += 1

                candidates = []
                assigned_faces = set()
                used_left = False
                used_right = False

                if faces:
                    for face in faces:
                        s_l = _cosine_sim(face.normed_embedding, ref_left)
                        s_r = _cosine_sim(face.normed_embedding, ref_right)
                        candidates.append((face, s_l, s_r))

                    # En yuksek benzerlikten baslayarak sol/sag eslestir
                    active_thresh = 0.14 if total_frames <= cam1_end_frame else sim_threshold

                    pairs = []
                    for idx, (_, s_l, s_r) in enumerate(candidates):
                        if s_l >= active_thresh:
                            pairs.append((s_l, idx, "L"))
                        if s_r >= active_thresh:
                            pairs.append((s_r, idx, "R"))
                    pairs.sort(key=lambda x: x[0], reverse=True)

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
                            last_bbox_l = np.array(candidates[idx][0].bbox, dtype=np.float64)
                            last_seen_l = total_frames
                        elif side == "R" and not used_right:
                            frame = self.swapper.get(
                                frame, candidates[idx][0], src_right, paste_back=True
                            )
                            used_right = True
                            assigned_faces.add(idx)
                            swapped_right += 1
                            last_bbox_r = np.array(candidates[idx][0].bbox, dtype=np.float64)
                            last_seen_r = total_frames
                        if used_left and used_right:
                            break

                if not (used_left and used_right):
                    for side in ("L", "R"):
                        used = used_left if side == "L" else used_right
                        if used:
                            continue
                        last_bbox = last_bbox_l if side == "L" else last_bbox_r
                        last_seen = last_seen_l if side == "L" else last_seen_r
                        if last_bbox is None or total_frames - last_seen > 10:
                            continue
                        last_w = float(last_bbox[2] - last_bbox[0])
                        last_h = float(last_bbox[3] - last_bbox[1])
                        last_cx, last_cy = _face_center(last_bbox)
                        max_dist = 0.75 * max(last_w, last_h)
                        best_idx = None
                        best_dist = None
                        for idx, (face, _, _) in enumerate(candidates):
                            if idx in assigned_faces:
                                continue
                            fcx, fcy = _face_center(face.bbox)
                            dist = float(np.hypot(fcx - last_cx, fcy - last_cy))
                            if dist < max_dist and (best_dist is None or dist < best_dist):
                                best_idx = idx
                                best_dist = dist
                        if best_idx is None:
                            continue
                        face = candidates[best_idx][0]
                        src = src_left if side == "L" else src_right
                        frame = self.swapper.get(frame, face, src, paste_back=True)
                        assigned_faces.add(best_idx)
                        if side == "L":
                            used_left = True
                            swapped_left += 1
                            last_bbox_l = np.array(face.bbox, dtype=np.float64)
                            last_seen_l = total_frames
                        else:
                            used_right = True
                            swapped_right += 1
                            last_bbox_r = np.array(face.bbox, dtype=np.float64)
                            last_seen_r = total_frames

                if not (used_left and used_right):
                    for side in ("L", "R"):
                        used = used_left if side == "L" else used_right
                        if used:
                            continue
                        last_bbox = last_bbox_l if side == "L" else last_bbox_r
                        last_seen = last_seen_l if side == "L" else last_seen_r
                        if last_bbox is None or total_frames - last_seen > 10:
                            continue
                        other_bbox = last_bbox_r if side == "L" else last_bbox_l
                        other_used = used_right if side == "L" else used_left
                        cx0, cy0 = _face_center(last_bbox)
                        w = float(last_bbox[2] - last_bbox[0])
                        h = float(last_bbox[3] - last_bbox[1])
                        x1 = int(max(0.0, cx0 - 1.1 * w))
                        y1 = int(max(0.0, cy0 - 1.1 * h))
                        x2 = int(min(float(width), cx0 + 1.1 * w))
                        y2 = int(min(float(height), cy0 + 1.1 * h))
                        if x2 <= x1 or y2 <= y1:
                            continue
                        roi = frame[y1:y2, x1:x2].copy()
                        roi_faces = self.analyzer.get(roi)
                        if not roi_faces:
                            continue
                        ref_missing = ref_left if side == "L" else ref_right
                        roi_cx = (x2 - x1) / 2.0
                        roi_cy = (y2 - y1) / 2.0
                        best_face = None
                        best_sim = None
                        best_dist = None
                        for face in roi_faces:
                            if float(face.det_score) < 0.22:
                                continue
                            sim = _cosine_sim(face.normed_embedding, ref_missing)
                            if sim < 0.10:
                                continue
                            fcx, fcy = _face_center(face.bbox)
                            if other_used and other_bbox is not None:
                                ocx, ocy = _face_center(other_bbox)
                                ow = float(other_bbox[2] - other_bbox[0])
                                oh = float(other_bbox[3] - other_bbox[1])
                                overlap_dist = float(
                                    np.hypot(fcx + x1 - ocx, fcy + y1 - ocy)
                                )
                                if overlap_dist < 0.5 * max(ow, oh):
                                    continue
                            dist = float(np.hypot(fcx - roi_cx, fcy - roi_cy))
                            if (
                                best_sim is None
                                or sim > best_sim
                                or (sim == best_sim and dist < best_dist)
                            ):
                                best_face = face
                                best_sim = sim
                                best_dist = dist
                        if best_face is None:
                            continue
                        src_missing = src_left if side == "L" else src_right
                        roi_swapped = self.swapper.get(
                            roi, best_face, src_missing, paste_back=True
                        )
                        frame[y1:y2, x1:x2] = roi_swapped
                        new_bbox = np.array(best_face.bbox, dtype=np.float64) + np.array(
                            [x1, y1, x1, y1], dtype=np.float64
                        )
                        if side == "L":
                            used_left = True
                            swapped_left += 1
                            roi_recovered_left += 1
                            last_bbox_l = new_bbox
                            last_seen_l = total_frames
                        else:
                            used_right = True
                            swapped_right += 1
                            roi_recovered_right += 1
                            last_bbox_r = new_bbox
                            last_seen_r = total_frames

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
            "frames_with_2_faces": frames_with_2_faces,
            "roi_recovered_left": roi_recovered_left,
            "roi_recovered_right": roi_recovered_right,
        }