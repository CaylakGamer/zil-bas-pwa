import { DEFAULT_HOST_AUDIO, MAX_IMAGE_MB } from "./config.js";
import {
  fetchAudioList,
  getAudioUrl,
  getPreviewUrl,
  requestFaceSwap,
  requestFinalRender,
} from "./api.js";
import { SyncPlayer } from "./sync-player.js";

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

const state = {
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
  childCategory: "cocuk_erkek",
  audioIndex: 0,
  hostAudio: DEFAULT_HOST_AUDIO,
};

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

btnGenerate.addEventListener("click", async () => {
  if (!state.leftFile || !state.rightFile) {
    setStatus("Lütfen sol ve sağ çocuk için birer fotoğraf seçin.");
    return;
  }

  syncPlayer.stop();
  btnGenerate.disabled = true;
  setStatus("Fotoğraflar işleniyor... İlk çalıştırmada 20-40 saniye sürebilir.");

  try {
    const [leftBlob, rightBlob] = await Promise.all([
      compressImageIfNeeded(state.leftFile),
      compressImageIfNeeded(state.rightFile),
    ]);

    const data = await requestFaceSwap(leftBlob, rightBlob);
    state.jobId = data.job_id;
    state.previewUrl = data.preview_url;
    state.childCategory = getSelectedCategory();

    const list = getCategoryList(state.childCategory);
    state.audioIndex = list.length ? Math.floor(Math.random() * list.length) : 0;

    syncPlayer.loadVideo(getPreviewUrl(state.previewUrl));
    applyCurrentTracks();

    openModal();
    setStatus("Önizleme hazır! Videoyu oynatabilir veya 0 kotayla sesi değiştirebilirsiniz.");
  } catch (err) {
    setStatus(err.message || "Video oluşturulurken bir hata oluştu.");
  } finally {
    btnGenerate.disabled = false;
  }
});

btnPlay.addEventListener("click", async () => {
  if (!state.jobId) return;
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
  document.body.classList.add("modal-open");
}

function closeModal() {
  syncPlayer.stop();
  resultSection.classList.add("hidden");
  document.body.classList.remove("modal-open");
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
  state.leftFile = null;
  state.rightFile = null;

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
  setStatus("");
});

initAudioPool();
