import { TIMING } from "./config.js";

const BASE_TIMESTAMP_UTC_MS = Date.UTC(2026, 11, 31, 23, 59, 48);

function formatHudClock(elapsedSeconds) {
  const secOffset = Math.max(0, Math.floor(elapsedSeconds));
  const currentUtc = new Date(BASE_TIMESTAMP_UTC_MS + secOffset * 1000);
  return currentUtc.toISOString().slice(0, 19).replace("T", " ");
}

export class SyncPlayer {
  constructor() {
    this.videoEl = document.getElementById("preview-video");
    this.hudEl = document.getElementById("cctv-hud");
    this.clockEl = document.getElementById("hud-clock");

    this.hostAudio = new Audio();
    this.hostAudio.preload = "auto";

    this.childAudio = new Audio();
    this.childAudio.preload = "auto";

    this.unlocked = false;
    this.hostPlayed = false;
    this.childPlayed = false;
    this.rafId = null;

    this._tick = this._tick.bind(this);
    this._onEnded = this._onEnded.bind(this);

    if (this.videoEl) {
      this.videoEl.addEventListener("ended", this._onEnded);
    }
  }

  loadVideo(url) {
    this.stop();
    this.videoEl.src = url;
    this.videoEl.load();
  }

  setTracks(hostUrl, childUrl) {
    this.hostAudio.pause();
    this.hostAudio.currentTime = 0;
    if (hostUrl && this.hostAudio.src !== hostUrl) {
      this.hostAudio.src = hostUrl;
      this.hostAudio.load();
    }

    this.childAudio.pause();
    this.childAudio.currentTime = 0;
    if (childUrl && this.childAudio.src !== childUrl) {
      this.childAudio.src = childUrl;
      this.childAudio.load();
    }
  }

  async unlockAudio() {
    if (this.unlocked) return;

    const unlockSingle = async (audio) => {
      const prevMuted = audio.muted;
      audio.muted = true;
      try {
        await audio.play();
      } catch {
        // Tarayıcı henüz kaynak yüklemediyse sessizce geç
      }
      audio.pause();
      audio.currentTime = 0;
      audio.muted = prevMuted;
    };

    await Promise.all([unlockSingle(this.hostAudio), unlockSingle(this.childAudio)]);
    this.unlocked = true;
  }

  async playFromStart() {
    this._cancelLoop();

    this.hostAudio.pause();
    this.hostAudio.currentTime = 0;
    this.childAudio.pause();
    this.childAudio.currentTime = 0;

    if (!this.unlocked) {
      await this.unlockAudio();
    }

    this.hostPlayed = false;
    this.childPlayed = false;

    this.videoEl.pause();
    this.videoEl.currentTime = 0;
    this.videoEl.muted = false;
    this.videoEl.volume = TIMING.BG_VOL_NORMAL;

    this._syncFrame(0);

    await this.videoEl.play();
    this.rafId = requestAnimationFrame(this._tick);
  }

  pause() {
    this._cancelLoop();
    this.videoEl.pause();
    this.hostAudio.pause();
    this.childAudio.pause();
  }

  stop() {
    this.pause();
    if (this.videoEl.readyState > 0) {
      this.videoEl.currentTime = 0;
    }
    this.hostAudio.currentTime = 0;
    this.childAudio.currentTime = 0;
    this.hostPlayed = false;
    this.childPlayed = false;
    this.hudEl.classList.add("hidden");
  }

  _onEnded() {
    this._cancelLoop();
    this.hostAudio.pause();
    this.hostAudio.currentTime = 0;
    this.childAudio.pause();
    this.childAudio.currentTime = 0;
    this.hostPlayed = false;
    this.childPlayed = false;
    this.hudEl.classList.add("hidden");
  }

  _cancelLoop() {
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
  }

  _syncFrame(t) {
    if (t < TIMING.SCENE_CUT_SEC) {
      this.hudEl.classList.remove("hidden");
      const formatted = formatHudClock(t);
      if (this.clockEl.textContent !== formatted) {
        this.clockEl.textContent = formatted;
      }
    } else {
      this.hudEl.classList.add("hidden");
    }

    const targetVolume = t < TIMING.EV_START_SEC ? TIMING.BG_VOL_NORMAL : TIMING.BG_VOL_AFTER;
    if (this.videoEl.volume !== targetVolume) {
      this.videoEl.volume = targetVolume;
    }

    if (t >= TIMING.EV_START_SEC && !this.hostPlayed) {
      this.hostPlayed = true;
      this.hostAudio.currentTime = 0;
      this.hostAudio.play().catch(() => {});
    }

    if (t >= TIMING.CHILD_START_SEC && !this.childPlayed) {
      this.childPlayed = true;
      this.childAudio.currentTime = 0;
      this.childAudio.play().catch(() => {});
    }
  }

  _tick() {
    if (this.videoEl.paused || this.videoEl.ended) {
      this.rafId = null;
      return;
    }

    this._syncFrame(this.videoEl.currentTime);
    this.rafId = requestAnimationFrame(this._tick);
  }
}
