import { API_BASE_URL } from "./config.js";

const ADMIN_KEY_STORAGE = "zil_bas_admin_key";

const btnAdminLogout = document.getElementById("btn-admin-logout");
const loginCard = document.getElementById("admin-login-card");
const inputAdminKey = document.getElementById("input-admin-key");
const btnAdminLogin = document.getElementById("btn-admin-login");
const loginError = document.getElementById("admin-login-error");

const adminPanel = document.getElementById("admin-panel");
const inputNote = document.getElementById("input-note");
const inputQuota = document.getElementById("input-quota");
const btnCreateUser = document.getElementById("btn-create-user");
const createdBox = document.getElementById("created-box");
const createdUsername = document.getElementById("created-username");
const createdPassword = document.getElementById("created-password");
const createdLink = document.getElementById("created-link");
const btnCopyCreated = document.getElementById("btn-copy-created");

const adminSummary = document.getElementById("admin-summary");
const statTotalVideos = document.getElementById("stat-total-videos");
const statTotalUsers = document.getElementById("stat-total-users");
const statTotalRemaining = document.getElementById("stat-total-remaining");
const btnRefresh = document.getElementById("btn-refresh");
const usersList = document.getElementById("users-list");
const adminToast = document.getElementById("admin-toast");

let activeAdminKey = "";
let lastCreatedUser = null;
let toastTimer = null;

function showToast(message, durationMs = 2500) {
  if (toastTimer) {
    clearTimeout(toastTimer);
  }
  adminToast.textContent = message;
  adminToast.classList.remove("hidden");
  toastTimer = setTimeout(() => {
    adminToast.classList.add("hidden");
    adminToast.textContent = "";
    toastTimer = null;
  }, durationMs);
}

function buildInviteLink(username, password) {
  return `${window.location.origin}/?u=${username}&p=${password}`;
}

function buildInviteMessage(username, password) {
  return `Zil Bas — No: 14 yılbaşı videonu hazırlamak için link:\n${window.location.origin}/?u=${username}&p=${password}\n(Kullanıcı: ${username} | Şifre: ${password})`;
}

async function copyInvite(username, password) {
  const text = buildInviteMessage(username, password);
  try {
    await navigator.clipboard.writeText(text);
    showToast("Davet mesajı kopyalandı.", 2500);
  } catch {
    showToast("Panoya kopyalanamadı. Tarayıcı iznini kontrol edin.", 2500);
  }
}

async function extractError(res, fallback) {
  try {
    const raw = await res.text();
    if (raw) {
      try {
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed.detail === "string") {
          return parsed.detail;
        }
        if (parsed && Array.isArray(parsed.detail)) {
          return parsed.detail.map((d) => d.msg || JSON.stringify(d)).join(", ");
        }
      } catch {
        return raw;
      }
    }
  } catch {
    // ignore
  }
  return `${fallback} (HTTP ${res.status})`;
}

function resetToLogin(errorMessage = "") {
  sessionStorage.removeItem(ADMIN_KEY_STORAGE);
  activeAdminKey = "";
  lastCreatedUser = null;
  adminPanel.classList.add("hidden");
  btnAdminLogout.classList.add("hidden");
  createdBox.classList.add("hidden");
  usersList.textContent = "";
  if (statTotalVideos) statTotalVideos.textContent = "0";
  if (statTotalUsers) statTotalUsers.textContent = "0";
  if (statTotalRemaining) statTotalRemaining.textContent = "0";
  loginCard.classList.remove("hidden");
  loginError.textContent = errorMessage;
}

async function adminRequest(path, { method = "GET", body, keyOverride } = {}) {
  const key = keyOverride !== undefined ? keyOverride : activeAdminKey;
  if (!key || /[^\x00-\xFF]/.test(key)) {
    throw new Error("Yönetici anahtarı geçersiz.");
  }

  const headers = {
    "X-Admin-Key": key,
  };
  const options = { method, headers };

  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }

  const res = await fetch(`${API_BASE_URL}${path}`, options);
  if (res.status === 401) {
    const msg = await extractError(res, "Yönetici anahtarı hatalı");
    resetToLogin(msg);
    throw new Error(msg);
  }
  if (!res.ok) {
    throw new Error(await extractError(res, "İşlem başarısız oldu"));
  }
  if (res.status === 204) {
    return null;
  }
  return res.json();
}

function normalizeUsers(data) {
  let raw = [];
  if (Array.isArray(data)) {
    raw = data;
  } else if (data && Array.isArray(data.users)) {
    raw = data.users;
  } else if (data && data.users && typeof data.users === "object") {
    raw = Object.entries(data.users).map(([username, info]) => ({
      username,
      ...info,
    }));
  }

  return raw.map((u) => {
    const quota = Number(u.quota ?? 0);
    const used = Number(u.used ?? 0);
    const remaining = typeof u.remaining === "number" ? u.remaining : Math.max(0, quota - used);
    return {
      username: String(u.username ?? ""),
      password: String(u.password ?? ""),
      note: String(u.note ?? ""),
      active: u.active !== false,
      quota,
      used,
      remaining,
    };
  });
}

function renderUsers(users) {
  usersList.textContent = "";

  const totalVideos = users.reduce((sum, u) => sum + (Number(u.used) || 0), 0);
  const activeCount = users.filter((u) => u.active).length;
  const totalUsers = users.length;
  const totalRemaining = users.reduce(
    (sum, u) => sum + (u.active ? Math.max(0, (Number(u.quota) || 0) - (Number(u.used) || 0)) : 0),
    0
  );

  if (statTotalVideos) statTotalVideos.textContent = String(totalVideos);
  if (statTotalUsers) statTotalUsers.textContent = `${users.length} (${activeCount} aktif)`;
  if (statTotalRemaining) statTotalRemaining.textContent = String(totalRemaining);
  adminSummary.textContent = `Toplam: ${totalUsers} kullanıcı • Toplam Kalan Hak: ${totalRemaining}`;

  if (!users.length) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = "Henüz kayıtlı kullanıcı bulunmuyor.";
    usersList.appendChild(empty);
    return;
  }

  users.forEach((user) => {
    const item = document.createElement("div");
    item.className = "user-item";

    const top = document.createElement("div");
    top.className = "user-top";

    const creds = document.createElement("div");
    creds.className = "user-creds";
    const unameSpan = document.createElement("span");
    unameSpan.textContent = user.username;
    const passSpan = document.createElement("span");
    passSpan.className = "user-pass";
    passSpan.textContent = `Şifre: ${user.password}`;
    creds.append(unameSpan, passSpan);

    const badge = document.createElement("span");
    badge.className = `badge ${user.active ? "badge-active" : "badge-passive"}`;
    badge.textContent = user.active ? "Aktif" : "Pasif";

    top.append(creds, badge);

    const meta = document.createElement("div");
    meta.className = "user-meta";

    const noteSpan = document.createElement("span");
    noteSpan.textContent = user.note ? `Not: ${user.note}` : "Not: —";

    const usageSpan = document.createElement("span");
    usageSpan.className = "user-usage";
    usageSpan.textContent = `Kullanım: ${user.used} / ${user.quota}`;

    meta.append(noteSpan, usageSpan);

    const actions = document.createElement("div");
    actions.className = "user-actions";

    const btnCopy = document.createElement("button");
    btnCopy.type = "button";
    btnCopy.className = "btn btn-gold btn-sm";
    btnCopy.textContent = "Davet Kopyala";
    btnCopy.addEventListener("click", () => copyInvite(user.username, user.password));

    const btnPlus = document.createElement("button");
    btnPlus.type = "button";
    btnPlus.className = "btn btn-secondary btn-sm";
    btnPlus.textContent = "+1 Hak";
    btnPlus.addEventListener("click", async () => {
      btnPlus.disabled = true;
      try {
        await adminRequest(`/admin/users/${encodeURIComponent(user.username)}`, {
          method: "PATCH",
          body: { quota: user.quota + 1 },
        });
        showToast(`${user.username} kotası +1 artırıldı.`);
        await loadUsers();
      } catch (err) {
        showToast(err.message || "Kota güncellenemedi.");
      } finally {
        btnPlus.disabled = false;
      }
    });

    const btnToggle = document.createElement("button");
    btnToggle.type = "button";
    btnToggle.className = "btn btn-ghost btn-sm";
    btnToggle.textContent = user.active ? "Pasif Yap" : "Aktif Yap";
    btnToggle.addEventListener("click", async () => {
      btnToggle.disabled = true;
      try {
        await adminRequest(`/admin/users/${encodeURIComponent(user.username)}`, {
          method: "PATCH",
          body: { active: !user.active },
        });
        showToast(`${user.username} durumu güncellendi.`);
        await loadUsers();
      } catch (err) {
        showToast(err.message || "Durum güncellenemedi.");
      } finally {
        btnToggle.disabled = false;
      }
    });

    const btnDelete = document.createElement("button");
    btnDelete.type = "button";
    btnDelete.className = "btn btn-danger btn-sm";
    btnDelete.textContent = "Sil";
    btnDelete.addEventListener("click", async () => {
      const ok = window.confirm(`${user.username} kullanıcısını silmek istediğinize emin misiniz?`);
      if (!ok) return;
      btnDelete.disabled = true;
      try {
        await adminRequest(`/admin/users/${encodeURIComponent(user.username)}`, {
          method: "DELETE",
        });
        showToast(`${user.username} silindi.`);
        await loadUsers();
      } catch (err) {
        showToast(err.message || "Kullanıcı silinemedi.");
      } finally {
        btnDelete.disabled = false;
      }
    });

    actions.append(btnCopy, btnPlus, btnToggle, btnDelete);
    item.append(top, meta, actions);
    usersList.appendChild(item);
  });
}

async function loadUsers(keyToVerify) {
  const data = await adminRequest("/admin/users", {
    method: "GET",
    keyOverride: keyToVerify,
  });
  const users = normalizeUsers(data);
  renderUsers(users);
}

async function verifyAndOpenPanel(key) {
  await loadUsers(key);
  activeAdminKey = key;
  sessionStorage.setItem(ADMIN_KEY_STORAGE, key);
  loginError.textContent = "";
  inputAdminKey.value = "";
  loginCard.classList.add("hidden");
  adminPanel.classList.remove("hidden");
  btnAdminLogout.classList.remove("hidden");
}

async function handleAdminLogin() {
  const key = inputAdminKey.value.trim();
  if (!key) {
    loginError.textContent = "Lütfen yönetici anahtarını girin.";
    return;
  }

  btnAdminLogin.disabled = true;
  loginError.textContent = "";

  try {
    await verifyAndOpenPanel(key);
  } catch (err) {
    resetToLogin(err.message || "Giriş başarısız oldu.");
  } finally {
    btnAdminLogin.disabled = false;
  }
}

btnAdminLogin.addEventListener("click", handleAdminLogin);
inputAdminKey.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    e.preventDefault();
    handleAdminLogin();
  }
});

btnAdminLogout.addEventListener("click", () => {
  resetToLogin("");
});

btnCreateUser.addEventListener("click", async () => {
  const note = inputNote.value.trim();
  const parsedQuota = Number.parseInt(inputQuota.value, 10);
  const quota = Number.isFinite(parsedQuota) ? Math.min(50, Math.max(1, parsedQuota)) : 3;
  inputQuota.value = String(quota);

  btnCreateUser.disabled = true;
  try {
    const resData = await adminRequest("/admin/users", {
      method: "POST",
      body: { quota, note },
    });
    const created = resData && resData.user && typeof resData.user === "object" ? resData.user : resData;
    const username = String(created.username ?? "");
    const password = String(created.password ?? "");

    lastCreatedUser = { username, password };
    createdUsername.textContent = username;
    createdPassword.textContent = password;
    createdLink.textContent = buildInviteLink(username, password);
    createdBox.classList.remove("hidden");

    inputNote.value = "";
    showToast(`${username} oluşturuldu.`);
    await loadUsers();
  } catch (err) {
    showToast(err.message || "Kullanıcı oluşturulamadı.");
  } finally {
    btnCreateUser.disabled = false;
  }
});

btnCopyCreated.addEventListener("click", () => {
  if (!lastCreatedUser) return;
  copyInvite(lastCreatedUser.username, lastCreatedUser.password);
});

btnRefresh.addEventListener("click", async () => {
  btnRefresh.disabled = true;
  try {
    await loadUsers();
    showToast("Liste güncellendi.");
  } catch (err) {
    showToast(err.message || "Liste yenilenemedi.");
  } finally {
    btnRefresh.disabled = false;
  }
});

async function initAdmin() {
  const savedKey = (sessionStorage.getItem(ADMIN_KEY_STORAGE) || "").trim();
  if (!savedKey) {
    return;
  }
  try {
    await verifyAndOpenPanel(savedKey);
  } catch {
    // resetToLogin already handled on 401 or failure
  }
}

initAdmin();
