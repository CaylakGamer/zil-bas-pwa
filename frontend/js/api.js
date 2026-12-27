import { API_BASE_URL } from "./config.js";

async function extractErrorMessage(res, fallbackMsg) {
  try {
    const raw = await res.text();
    if (raw) {
      try {
        const data = JSON.parse(raw);
        if (data && typeof data.detail === "string") {
          return data.detail;
        }
        if (data && Array.isArray(data.detail)) {
          return data.detail.map((item) => item.msg || JSON.stringify(item)).join(", ");
        }
      } catch {
        return raw;
      }
    }
  } catch {
    // ignore
  }
  return `${fallbackMsg} (HTTP ${res.status})`;
}

function buildAuthHeaders(auth) {
  if (!auth) return {};
  const username = String(auth.username ?? "");
  const password = String(auth.password ?? "");
  if (/[^\x00-\xFF]/.test(username) || /[^\x00-\xFF]/.test(password)) {
    throw new Error("Kullanıcı adı veya şifre hatalı.");
  }
  return {
    "X-Username": username,
    "X-Password": password,
  };
}

export async function loginUser(username, password) {
  const headers = buildAuthHeaders({ username, password });
  const res = await fetch(`${API_BASE_URL}/auth/login`, {
    method: "POST",
    headers,
  });
  if (!res.ok) {
    throw new Error(await extractErrorMessage(res, "Giriş başarısız oldu"));
  }
  return res.json();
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

export function getDirectDownloadUrl(downloadPath) {
  if (/^https?:\/\//i.test(downloadPath)) {
    return downloadPath;
  }
  const normalizedPath = downloadPath.startsWith("/") ? downloadPath : `/${downloadPath}`;
  return `${API_BASE_URL}${normalizedPath}`;
}

export async function requestFaceSwap(leftBlob, rightBlob, auth, templateId = "klasik_no14") {
  const formData = new FormData();
  formData.append("left_photo", leftBlob, "left.jpg");
  formData.append("right_photo", rightBlob, "right.jpg");
  formData.append("template_id", templateId);

  const res = await fetch(`${API_BASE_URL}/swap`, {
    method: "POST",
    headers: buildAuthHeaders(auth),
    body: formData,
  });

  if (!res.ok) {
    throw new Error(await extractErrorMessage(res, "Yüz değiştirme işlemi başarısız oldu"));
  }

  return res.json();
}

export async function requestFinalRender({ jobId, childCategory, childAudio, hostAudio, auth }) {
  const formData = new FormData();
  formData.append("job_id", jobId);
  formData.append("child_category", childCategory);
  formData.append("child_audio", childAudio);
  formData.append("host_audio", hostAudio);

  const res = await fetch(`${API_BASE_URL}/render`, {
    method: "POST",
    headers: buildAuthHeaders(auth),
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