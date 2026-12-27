import { API_BASE_URL } from "./config.js";

async function extractErrorMessage(res, fallbackMsg) {
  try {
    const data = await res.json();
    if (data && typeof data.detail === "string") {
      return data.detail;
    }
    if (data && Array.isArray(data.detail)) {
      return data.detail.map((item) => item.msg || JSON.stringify(item)).join(", ");
    }
  } catch {
    try {
      const text = await res.text();
      if (text) return text;
    } catch {
      // ignore
    }
  }
  return `${fallbackMsg} (HTTP ${res.status})`;
}

export async function fetchAudioList() {
  const res = await fetch(`${API_BASE_URL}/audio-list`, {
    method: "GET",
  });
  if (!res.ok) {
    throw new Error(await extractErrorMessage(res, "Ses listesi alınamadı"));
  }
  return res.json();
}

export function getAudioUrl(category, filename) {
  return `${API_BASE_URL}/audio/${encodeURIComponent(category)}/${encodeURIComponent(filename)}`;
}

export function getPreviewUrl(previewPath) {
  if (/^https?:\/\//i.test(previewPath)) {
    return previewPath;
  }
  const normalizedPath = previewPath.startsWith("/") ? previewPath : `/${previewPath}`;
  return `${API_BASE_URL}${normalizedPath}`;
}

export async function requestFaceSwap(leftBlob, rightBlob) {
  const formData = new FormData();
  formData.append("left_photo", leftBlob, "left.jpg");
  formData.append("right_photo", rightBlob, "right.jpg");

  const res = await fetch(`${API_BASE_URL}/swap`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    throw new Error(await extractErrorMessage(res, "Yüz değiştirme işlemi başarısız oldu"));
  }

  return res.json();
}

export async function requestFinalRender({ jobId, childCategory, childAudio, hostAudio }) {
  const formData = new FormData();
  formData.append("job_id", jobId);
  formData.append("child_category", childCategory);
  formData.append("child_audio", childAudio);
  formData.append("host_audio", hostAudio);

  const res = await fetch(`${API_BASE_URL}/render`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    throw new Error(await extractErrorMessage(res, "Final video hazırlanamadı"));
  }

  return res.blob();
}

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("./sw.js").catch(() => {});
  });
}