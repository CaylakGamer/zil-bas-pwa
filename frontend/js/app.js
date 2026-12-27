import { DEFAULT_HOST_AUDIO, MAX_IMAGE_MB } from "./config.js";
import {
  fetchAudioList,
  getAudioUrl,
  getDirectDownloadUrl,
  getPreviewUrl,
  loginUser,
  requestFaceSwap,
  requestFinalRender,
} from "./api.js";
import { SyncPlayer } from "./sync-player.js";

const AUTH_STORAGE_KEY = "zil_bas_auth";

const userBar = document.getElementById("user-bar");
const quotaBadge = document.getElementById("quota-badge");
const btnLogout = document.getElementById("btn-logout");
const authGate = document.getElementById("auth-gate");
const inputUsername = document.getElementById("input-username");
const inputPassword = document.getElementById("input-password");
const authError = document.getElementById("auth-error");
const btnLogin = document.getElementById("btn-login");

const modeButtons = document.querySelectorAll("#mode-switcher [data-mode]");
const akimTemplateCard = document.getElementById("akim-template-card");
const stepAudioCard = document.getElementById("step-audio-card");
const akimTemplateRadios = document.querySelectorAll('input[name="akim-template"]');
const labelLeft = document.getElementById("label-left");
const labelRight = document.getElementById("label-right");
const uploadLabelHints = document.querySelectorAll(".upload-label small");
const previewVideo = document.getElementById("preview-video");
const cctvHud = document.getElementById("cctv-hud");
const activeAudioRow = document.getElementById("active-audio-row");

const inputLeft = document.getElementById("input-left");
const inputRight = document.getElementById("input-right");
const previewLeft = document.getElementById("preview-left");
const previewRight = document.getElementById("preview-right");
const btnGenerate = document.getElementById("btn-generate");
const statusBox = document.getElementById("status-box");
const resultSection = document.getElementById("result-section");
const btnPlay = document.getElementById("btn-play");
const btnShuffleAudio = document.getElementById("btn-shuffle-audio");
const activeAudioLabel = document.getElementById("active-audio-label");
const btnDownload = document.getElementById("btn-download");
const btnReset = document.getElementById("btn-reset");
const btnCloseModal = document.getElementById("btn-close-modal");
const categoryRadios = document.querySelectorAll('input[name="child-category"]');

const syncPlayer = new SyncPlayer();

const TEMPLATE_LABELS = {
  klasik_no14: ["Sol Çocuk", "Sağ Çocuk"],
  akim_ee: ["Öndeki Kişi (Erkek)", "Arkadaki Kişi (Erkek)"],
  akim_ek: ["Öndeki Kişi (Erkek)", "Arkadaki Kişi (Kız)"],
  akim_kk: ["Öndeki Kişi (Kız)", "Arkadaki Kişi (Kız)"],
};

const state = {
  auth: null,
  quota: 0,
  remaining: 0,
  audioPool: {
    ev_sahibi: [DEFAULT_HOST_AUDIO],
    cocuk_erkek: [],
    cocuk_kiz: [],
  },
  leftFile: null,
  rightFile: null,
  leftPreviewUrl: null,
  rightPreviewUrl: null,
  jobId: null,
  previewUrl: null,
  mode: "akim",
  templateId: "akim_ee",
  resultMode: null,
  downloadUrl: null,
  childCategory: "cocuk_erkek",
  audioIndex: 0,
  hostAudio: DEFAULT_HOST_AUDIO,
};

function syncBodyModalClass() {
  const anyOpen =
    !authGate.classList.contains("hidden") ||
    !resultSection.classList.contains("hidden");
  document.body.classList.toggle("modal-open", anyOpen);
}

function updateQuotaDisplay(username, remaining, quota, updateStatusOnZero = false) {
  state.remaining = remaining;
  state.quota = quota;
  quotaBadge.textContent = `${username} • Kalan Hak: ${remaining} / ${quota}`;
  if (remaining <= 0) {
    btnGenerate.disabled = true;
    if (updateStatusOnZero) {
      setStatus("Video üretim hakkınız doldu.");
    }
  } else {
    btnGenerate.disabled = false;
    if (statusBox.textContent === "Video üretim hakkınız doldu.") {
      setStatus("");
    }
  }
}

async function authenticateAndUnlock(username, password) {
  const info = await loginUser(username, password);
  const resolvedUser = info.username || username;
  state.auth = { username: resolvedUser, password };
  localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(state.auth));

  authError.textContent = "";
  authGate.classList.add("hidden");
  userBar.classList.remove("hidden");
  syncBodyModalClass();

  updateQuotaDisplay(resolvedUser, info.remaining, info.quota, true);
}

function lockAuthGate(errorMessage = "") {
  localStorage.removeItem(AUTH_STORAGE_KEY);
  state.auth = null;
  state.quota = 0;
  state.remaining = 0;
  userBar.classList.add("hidden");
  authGate.classList.remove("hidden");
  authError.textContent = errorMessage;
  syncBodyModalClass();
}

async function initAuth() {
  syncBodyModalClass();
  const params = new URLSearchParams(window.location.search);
  const urlUser = (params.get("u") || "").trim();
  const urlPass = (params.get("p") || "").trim();

  if (params.has("u") || params.has("p")) {
    window.history.replaceState({}, "", window.location.pathname);
  }

  if (urlUser && urlPass) {
    try {
      await authenticateAndUnlock(urlUser, urlPass);
    } catch (err) {
      lockAuthGate(err.message || "Giriş doğrulanamadı.");
    }
    return;
  }

  const rawSaved = localStorage.getItem(AUTH_STORAGE_KEY);
  if (!rawSaved) {
    lockAuthGate("");
    return;
  }

  try {
    const parsed = JSON.parse(rawSaved);
    if (!parsed || !parsed.username || !parsed.password) {
      lockAuthGate("Oturum bilgisi geçersiz. Lütfen tekrar giriş yapın.");
      return;
    }
    await authenticateAndUnlock(String(parsed.username).trim(), String(parsed.password).trim());
  } catch (err) {
    lockAuthGate(err.message || "Oturum doğrulanamadı. Lütfen tekrar giriş yapın.");
  }
}

async function handleManualLogin() {
  const username = inputUsername.value.trim();
  const password = inputPassword.value.trim();
  if (!username || !password) {
    authError.textContent = "Lütfen kullanıcı adı ve şifre girin.";
    return;
  }

  btnLogin.disabled = true;
  authError.textContent = "";

  try {
    await authenticateAndUnlock(username, password);
    inputPassword.value = "";
  } catch (err) {
    lockAuthGate(err.message || "Kullanıcı adı veya şifre hatalı.");
  } finally {
    btnLogin.disabled = false;
  }
}

function setStatus(message) {
  statusBox.textContent = message;
}

function getSelectedCategory() {
  const checked = document.querySelector('input[name="child-category"]:checked');
  return checked ? checked.value : "cocuk_erkek";
}

function getCategoryList(category) {
  const list = state.audioPool[category];
  return Array.isArray(list) ? list : [];
}

function getCurrentChildAudio() {
  const list = getCategoryList(state.childCategory);
  if (!list.length) return "";
  const safeIdx = ((state.audioIndex % list.length) + list.length) % list.length;
  return list[safeIdx];
}

function getSelectedAkimTemplate() {
  const checked = document.querySelector('input[name="akim-template"]:checked');
  return checked ? checked.value : "akim_ee";
}

function hideEl(el) {
  if (!el) return;
  el.classList.add("hidden");
  el.style.display = "none";
}

function applyMode() {
  state.mode = "akim";
  state.templateId = "akim_ee";

  const modeSwitcher = document.getElementById("mode-switcher");
  hideEl(modeSwitcher);
  modeButtons.forEach(hideEl);
  hideEl(akimTemplateCard);
  hideEl(stepAudioCard);
  uploadLabelHints.forEach(hideEl);

  const labels = TEMPLATE_LABELS.akim_ee;
  if (labelLeft) labelLeft.textContent = labels[0];
  if (labelRight) labelRight.textContent = labels[1];
}

const LOADING_MESSAGES = [
  "Fotoğraflar hazırlanıyor...",
  "Yüzler yılbaşı gecesine uyarlanıyor...",
  "Kapı zili çalınıyor...",
  "Video birleştiriliyor, neredeyse hazır...",
];
const PROGRESS_TARGET = 92;
const PROGRESS_DURATION_SEC = 110;
const MESSAGE_INTERVAL_SEC = 16;

const loadingTimer = { id: null, start: 0 };

function pickEl(...ids) {
  for (const id of ids) {
    const el = document.getElementById(id);
    if (el) return el;
  }
  return null;
}

function setProgressUI(pct, elapsedSec, messageIdx) {
  const bar = pickEl("progress-bar", "progress-fill", "loading-progress-bar", "loading-bar");
  const timeEl = pickEl("loading-timer", "loading-time", "progress-timer", "elapsed-timer");
  const msgEl = pickEl("loading-message", "loading-status", "progress-message");
  const pctEl = pickEl("progress-percent", "loading-percent");

  if (bar) {
    if (bar.tagName === "PROGRESS") bar.value = pct;
    else bar.style.width = `${pct}%`;
  }
  if (pctEl) pctEl.textContent = `%${Math.round(pct)}`;
  if (timeEl) {
    const mm = String(Math.floor(elapsedSec / 60)).padStart(2, "0");
    const ss = String(Math.floor(elapsedSec % 60)).padStart(2, "0");
    timeEl.textContent = `${mm}:${ss} / ~02:00`;
  }
  if (msgEl && messageIdx !== null) msgEl.textContent = LOADING_MESSAGES[messageIdx];
}

function stopLoadingProgress() {
  if (loadingTimer.id) {
    clearInterval(loadingTimer.id);
    loadingTimer.id = null;
  }
}

function startLoadingProgress() {
  stopLoadingProgress();
  loadingTimer.start = Date.now();
  setProgressUI(0, 0, 0);
  loadingTimer.id = setInterval(() => {
    const elapsed = (Date.now() - loadingTimer.start) / 1000;
    const ratio = Math.min(elapsed / PROGRESS_DURATION_SEC, 1);
    const pct = PROGRESS_TARGET * (1 - Math.pow(1 - ratio, 2));
    const msgIdx = Math.min(Math.floor(elapsed / MESSAGE_INTERVAL_SEC), LOADING_MESSAGES.length - 1);
    setProgressUI(pct, elapsed, msgIdx);
  }, 500);
}

function finishLoadingProgress() {
  stopLoadingProgress();
  const elapsed = (Date.now() - loadingTimer.start) / 1000;
  setProgressUI(100, elapsed, LOADING_MESSAGES.length - 1);
  setTimeout(() => setProgressUI(0, 0, 0), 600);
}

function resetLoadingProgress() {
  stopLoadingProgress();
  setProgressUI(0, 0, 0);
}

function applyResultMode(mode) {
  const isRaw = mode === "raw_swap";
  cctvHud.classList.toggle("hidden", isRaw);
  btnShuffleAudio.classList.toggle("hidden", isRaw);
  activeAudioRow.classList.toggle("hidden", isRaw);
  previewVideo.controls = isRaw;
}

function updateActiveAudioLabel() {
  const list = getCategoryList(state.childCategory);
  const current = getCurrentChildAudio();
  if (!current || !list.length) {
    activeAudioLabel.textContent = "—";
    return;
  }
  const name = state.childCategory === "cocuk_kiz" ? "Kız Çocuk" : "Erkek Çocuk";
  const idx = ((state.audioIndex % list.length) + list.length) % list.length;
  activeAudioLabel.textContent = `Seçili Ses: ${name} (${idx + 1} / ${list.length})`;
}

function applyCurrentTracks() {
  const childAudio = getCurrentChildAudio();
  if (!childAudio) return;
  const hostUrl = getAudioUrl("ev_sahibi", state.hostAudio);
  const childUrl = getAudioUrl(state.childCategory, childAudio);
  syncPlayer.setTracks(hostUrl, childUrl);
  updateActiveAudioLabel();
}

async function compressImageIfNeeded(file) {
  const maxBytes = MAX_IMAGE_MB * 1024 * 1024;
  if (file.size > maxBytes) {
    throw new Error(`Fotoğraf boyutu en fazla ${MAX_IMAGE_MB} MB olabilir.`);
  }

  const MAX_EDGE = 1280;
  const tempUrl = URL.createObjectURL(file);

  try {
    const img = await new Promise((resolve, reject) => {
      const el = new Image();
      el.onload = () => resolve(el);
      el.onerror = () => reject(new Error("Fotoğraf okunamadı."));
      el.src = tempUrl;
    });

    const { naturalWidth: width, naturalHeight: height } = img;
    const longestEdge = Math.max(width, height);

    if (longestEdge <= MAX_EDGE && file.type === "image/jpeg" && file.size <= 900 * 1024) {
      return file;
    }

    const scale = longestEdge > MAX_EDGE ? MAX_EDGE / longestEdge : 1;
    const targetW = Math.max(1, Math.round(width * scale));
    const targetH = Math.max(1, Math.round(height * scale));

    const canvas = document.createElement("canvas");
    canvas.width = targetW;
    canvas.height = targetH;

    const ctx = canvas.getContext("2d");
    ctx.drawImage(img, 0, 0, targetW, targetH);

    const blob = await new Promise((resolve) => {
      canvas.toBlob((result) => resolve(result), "image/jpeg", 0.9);
    });

    return blob || file;
  } finally {
    URL.revokeObjectURL(tempUrl);
  }
}

function handlePhotoInput(side, inputEl, previewEl) {
  const file = inputEl.files && inputEl.files[0];
  if (!file) return;

  const maxBytes = MAX_IMAGE_MB * 1024 * 1024;
  if (file.size > maxBytes) {
    inputEl.value = "";
    setStatus(`Seçilen fotoğraf çok büyük. En fazla ${MAX_IMAGE_MB} MB yükleyebilirsiniz.`);
    return;
  }

  const urlKey = side === "left" ? "leftPreviewUrl" : "rightPreviewUrl";
  const fileKey = side === "left" ? "leftFile" : "rightFile";

  if (state[urlKey]) {
    URL.revokeObjectURL(state[urlKey]);
  }

  const nextUrl = URL.createObjectURL(file);
  state[urlKey] = nextUrl;
  state[fileKey] = file;
  previewEl.src = nextUrl;
  setStatus("");
}

async function initAudioPool() {
  try {
    const pool = await fetchAudioList();
    state.audioPool = {
      ev_sahibi: Array.isArray(pool.ev_sahibi) && pool.ev_sahibi.length
        ? pool.ev_sahibi
        : [DEFAULT_HOST_AUDIO],
      cocuk_erkek: Array.isArray(pool.cocuk_erkek) ? pool.cocuk_erkek : [],
      cocuk_kiz: Array.isArray(pool.cocuk_kiz) ? pool.cocuk_kiz : [],
    };
    state.hostAudio = state.audioPool.ev_sahibi.includes(DEFAULT_HOST_AUDIO)
      ? DEFAULT_HOST_AUDIO
      : state.audioPool.ev_sahibi[0];
  } catch {
    setStatus("Ses havuzu yüklenemedi. Lütfen internet bağlantınızı kontrol edip sayfayı yenileyin.");
  }
}

inputLeft.addEventListener("change", () => handlePhotoInput("left", inputLeft, previewLeft));
inputRight.addEventListener("change", () => handlePhotoInput("right", inputRight, previewRight));

categoryRadios.forEach((radio) => {
  radio.addEventListener("change", () => {
    state.childCategory = getSelectedCategory();
    const list = getCategoryList(state.childCategory);
    state.audioIndex = list.length ? Math.floor(Math.random() * list.length) : 0;
    if (state.jobId && list.length) {
      applyCurrentTracks();
    }
  });
});

modeButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    state.mode = btn.dataset.mode === "akim" ? "akim" : "klasik";
    applyMode();
  });
});

akimTemplateRadios.forEach((radio) => {
  radio.addEventListener("change", applyMode);
});

btnLogin.addEventListener("click", handleManualLogin);
[inputUsername, inputPassword].forEach((el) => {
  el.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      handleManualLogin();
    }
  });
});

btnLogout.addEventListener("click", () => {
  closeModal();
  setStatus("");
  lockAuthGate("");
});

btnGenerate.addEventListener("click", async () => {
  if (!state.auth) {
    lockAuthGate("Lütfen önce giriş yapın.");
    return;
  }
  if (state.remaining <= 0) {
    btnGenerate.disabled = true;
    setStatus("Video üretim hakkınız doldu.");
    return;
  }
  if (!state.leftFile || !state.rightFile) {
    setStatus("Lütfen sol ve sağ çocuk için birer fotoğraf seçin.");
    return;
  }

  syncPlayer.stop();
  btnGenerate.disabled = true;
  setStatus(LOADING_MESSAGES[0]);
  startLoadingProgress();

  try {
    const [leftBlob, rightBlob] = await Promise.all([
      compressImageIfNeeded(state.leftFile),
      compressImageIfNeeded(state.rightFile),
    ]);

    const data = await requestFaceSwap(leftBlob, rightBlob, state.auth, "akim_ee");
    finishLoadingProgress();
    state.jobId = data.job_id;
    state.previewUrl = data.preview_url;
    state.resultMode = data.mode === "raw_swap" ? "raw_swap" : "cctv_mix";
    state.downloadUrl = data.download_url || null;
    state.childCategory = getSelectedCategory();

    if (typeof data.remaining === "number" && typeof data.quota === "number") {
      updateQuotaDisplay(state.auth.username, data.remaining, data.quota, false);
    }

    applyResultMode(state.resultMode);

    if (state.resultMode === "raw_swap") {
      syncPlayer.stop();
      previewVideo.muted = false;
      previewVideo.src = getPreviewUrl(state.previewUrl);
      previewVideo.load();

      openModal();
      setStatus("Önizleme hazır! Videoyu oynatabilir veya indirebilirsiniz.");
    } else {
      const list = getCategoryList(state.childCategory);
      state.audioIndex = list.length ? Math.floor(Math.random() * list.length) : 0;

      syncPlayer.loadVideo(getPreviewUrl(state.previewUrl));
      applyCurrentTracks();

      openModal();
      setStatus("Önizleme hazır! Videoyu oynatabilir veya 0 kotayla sesi değiştirebilirsiniz.");
    }
  } catch (err) {
    resetLoadingProgress();
    setStatus(err.message || "Video oluşturulurken bir hata oluştu.");
  } finally {
    btnGenerate.disabled = !state.auth || state.remaining <= 0;
  }
});

btnPlay.addEventListener("click", async () => {
  if (!state.jobId) return;
  if (state.resultMode === "raw_swap") {
    try {
      if (previewVideo.paused || previewVideo.ended) {
        await previewVideo.play();
      } else {
        previewVideo.pause();
      }
    } catch {
      setStatus("Video oynatılamadı. Lütfen tekrar deneyin.");
    }
    return;
  }
  try {
    await syncPlayer.playFromStart();
  } catch {
    setStatus("Video oynatılamadı. Lütfen tekrar deneyin.");
  }
});

btnShuffleAudio.addEventListener("click", async () => {
  if (!state.jobId) return;
  const list = getCategoryList(state.childCategory);
  if (!list.length) {
    setStatus("Seçili kategori için ses dosyası bulunamadı.");
    return;
  }

  state.audioIndex = (state.audioIndex + 1) % list.length;
  applyCurrentTracks();

  try {
    await syncPlayer.playFromStart();
  } catch {
    setStatus("Yeni ses yüklendi; oynatmak için Oynat butonuna dokunun.");
  }
});

btnDownload.addEventListener("click", async () => {
  if (!state.jobId) return;
  if (state.resultMode === "raw_swap") {
    if (!state.downloadUrl) {
      setStatus("İndirme bağlantısı bulunamadı.");
      return;
    }
    previewVideo.pause();
    const link = document.createElement("a");
    link.href = getDirectDownloadUrl(state.downloadUrl);
    link.download = "zil_bas_akim.mp4";
    document.body.appendChild(link);
    link.click();
    link.remove();
    setStatus("Video indirildi (zil_bas_akim.mp4).");
    return;
  }
  if (!state.auth) {
    lockAuthGate("Lütfen önce giriş yapın.");
    return;
  }
  const childAudio = getCurrentChildAudio();
  if (!childAudio) {
    setStatus("İndirme için geçerli bir çocuk sesi seçilemedi.");
    return;
  }

  syncPlayer.pause();
  btnDownload.disabled = true;
  setStatus("Final video hazırlanıyor...");

  try {
    const mp4Blob = await requestFinalRender({
      jobId: state.jobId,
      childCategory: state.childCategory,
      childAudio,
      hostAudio: state.hostAudio,
      auth: state.auth,
    });

    const blobUrl = URL.createObjectURL(mp4Blob);
    const link = document.createElement("a");
    link.href = blobUrl;
    link.download = "zil_bas_no14.mp4";
    document.body.appendChild(link);
    link.click();
    link.remove();

    setTimeout(() => URL.revokeObjectURL(blobUrl), 1500);
    setStatus("Final video indirildi (zil_bas_no14.mp4).");
  } catch (err) {
    setStatus(err.message || "Final video indirilirken hata oluştu.");
  } finally {
    btnDownload.disabled = false;
  }
});

function openModal() {
  resultSection.classList.remove("hidden");
  syncBodyModalClass();
}

function closeModal() {
  syncPlayer.stop();
  resultSection.classList.add("hidden");
  syncBodyModalClass();
}

btnCloseModal.addEventListener("click", closeModal);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !resultSection.classList.contains("hidden")) closeModal();
});

btnReset.addEventListener("click", () => {
  closeModal();
  syncPlayer.videoEl.removeAttribute("src");
  syncPlayer.videoEl.load();

  state.jobId = null;
  state.previewUrl = null;
  state.resultMode = null;
  state.downloadUrl = null;
  state.leftFile = null;
  state.rightFile = null;
  applyResultMode("cctv_mix");

  if (state.leftPreviewUrl) {
    URL.revokeObjectURL(state.leftPreviewUrl);
    state.leftPreviewUrl = null;
  }
  if (state.rightPreviewUrl) {
    URL.revokeObjectURL(state.rightPreviewUrl);
    state.rightPreviewUrl = null;
  }

  inputLeft.value = "";
  inputRight.value = "";
  previewLeft.removeAttribute("src");
  previewRight.removeAttribute("src");

  activeAudioLabel.textContent = "—";
  setStatus(state.auth && state.remaining <= 0 ? "Video üretim hakkınız doldu." : "");
});

applyMode();
initAuth();
initAudioPool();
