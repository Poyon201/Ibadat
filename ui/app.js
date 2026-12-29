/* =========================================================
   Ibadat (ইবাদত) — Frontend Application Controller
   ========================================================= */

(() => {
  "use strict";

  const BN_DIGITS = ["০", "১", "২", "৩", "৪", "৫", "৬", "৭", "৮", "৯"];
  const BN_WEEKDAYS_SHORT = ["সোম", "মঙ্গল", "বুধ", "বৃহ", "শুক্র", "শনি", "রবি"];
  const PRAYER_NAMES_BN = {
    Fajr: "ফজর",
    Sunrise: "সূর্যোদয়",
    Dhuhr: "যোহর",
    Asr: "আসর",
    Maghrib: "মাগরিব",
    Isha: "এশা",
  };
  const OBLIGATORY = ["Fajr", "Dhuhr", "Asr", "Maghrib", "Isha"];

  const toBn = (val) => String(val).replace(/\d/g, (d) => BN_DIGITS[Number(d)]);
  const esc = (s) =>
    String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  const formatMmSs = (sec) => {
    const s = Math.max(0, Math.floor(sec || 0));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return toBn(`${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`);
  };

  /* ---------------- Python RPC Bridge ---------------- */
  let rpcSeq = 1;
  const pending = new Map();

  const call = (action, payload = {}) =>
    new Promise((resolve, reject) => {
      const id = rpcSeq++;
      pending.set(id, { resolve, reject });
      try {
        window.webkit.messageHandlers.ibadat.postMessage(
          JSON.stringify({ id, action, payload })
        );
      } catch (err) {
        pending.delete(id);
        reject(err);
      }
    });

  window.__ibadatResolve = (id, ok, data) => {
    const entry = pending.get(id);
    if (!entry) return;
    pending.delete(id);
    if (ok) entry.resolve(data);
    else entry.reject(new Error(String(data || "Unknown error")));
  };

  window.__ibadatEvent = (eventName, data) => {
    if (eventName === "prayer_tick") {
      applyLiveTick(data);
    } else if (eventName === "audio_state") {
      applyAudioState(data);
    } else if (eventName === "navigate") {
      switchView(data.view);
    } else if (eventName === "toast") {
      showToast(data.message);
    } else if (eventName === "adhan_downloaded") {
      showToast(data.message);
      refreshAudioStatus();
    } else if (eventName === "prayer_day_updated") {
      state.todayPrayer = data;
      renderDashboard();
      if (state.prayerDayOffset === 0) {
        state.viewedPrayer = data;
        renderPrayersView();
      }
    }
  };

  /* ---------------- App State ---------------- */
  const state = {
    view: "dashboard",
    config: null,
    districts: [],
    surahs: [],
    reciters: [],
    translations: [],
    duas: [],
    hadiths: [],
    favorites: { dua: [], hadith: [], surah: [] },
    tasbih: [],
    activeTasbihId: "subhanallah",
    todayPrayer: null,
    viewedPrayer: null,
    prayerDayOffset: 0,
    trackerSummary: null,
    trackerDate: new Date(),
    trackerDayData: {},
    quranFilter: "all",
    quranSearch: "",
    currentSurahData: null,
    playingAyah: null,
    contentMode: "dua",
    contentCategory: "সব",
    contentSearch: "",
    audioState: { mode: "idle", playing: false, position: 0, duration: 0, volume: 0.85, meta: {} },
    isSeeking: false,
  };

  /* ---------------- Toast ---------------- */
  let toastTimer = null;
  function showToast(msg) {
    const el = document.getElementById("toast");
    el.textContent = msg;
    el.classList.add("show");
    if (document.getElementById("audioBar").classList.contains("visible")) {
      el.classList.add("with-player");
    } else {
      el.classList.remove("with-player");
    }
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 2700);
  }

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    showToast("কপি করা হয়েছে ✓");
  }

  /* ---------------- Navigation ---------------- */
  function switchView(viewName) {
    state.view = viewName;
    document.querySelectorAll(".nav-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.view === viewName);
    });
    document.querySelectorAll(".view").forEach((v) => {
      v.classList.toggle("active", v.id === `view-${viewName}`);
    });
    document.getElementById("mainArea").scrollTop = 0;

    if (viewName === "tracker") loadTracker();
    if (viewName === "settings") renderSettings();
    if (viewName === "prayers") renderPrayersView();
  }

  function applyTypography() {
    if (!state.config) return;
    document.documentElement.style.setProperty("--arabic-size", `${state.config.arabic_font_size || 30}px`);
    document.documentElement.style.setProperty("--bangla-size", `${state.config.bangla_font_size || 15}px`);
  }

  /* ---------------- Live Countdown Tick ---------------- */
  function applyLiveTick(live) {
    if (!live) return;
    document.getElementById("sidebarNextName").textContent = `${live.next_bn} (${live.next_time_bn})`;
    document.getElementById("sidebarCountdown").textContent = live.countdown_bn;

    document.getElementById("heroCurrentBadge").textContent = `চলমান: ${live.current_bn}`;
    document.getElementById("heroNextBn").textContent = live.next_bn;
    document.getElementById("heroNextAr").textContent = live.next_ar || "";
    document.getElementById("heroNextTime").textContent = live.next_time_bn;
    document.getElementById("heroCountdown").textContent = live.countdown_bn;
    document.getElementById("heroProgressFill").style.width = `${Math.round((live.progress || 0) * 100)}%`;

    document.getElementById("tileFastingLabel").textContent = live.fasting_label_bn || "";
    document.getElementById("tileFastingCountdown").textContent = live.fasting_countdown_bn ? `বাকি: ${live.fasting_countdown_bn}` : "";

    const banner = document.getElementById("dashProhibitedBanner");
    if (live.in_prohibited_bn) {
      banner.classList.add("visible");
      document.getElementById("dashProhibitedText").textContent = live.in_prohibited_bn;
    } else {
      banner.classList.remove("visible");
    }

    // Highlight next prayer row in dashboard
    document.querySelectorAll("#dashPrayerList .prayer-row").forEach((row) => {
      row.classList.toggle("is-next", row.dataset.prayer === live.next_id);
    });
  }

  /* ---------------- Dashboard ---------------- */
  function renderDashboard() {
    const p = state.todayPrayer;
    if (!p) return;

    document.getElementById("dashDateLine").textContent = `${p.date_bn} • ${p.hijri_bn}`;
    document.getElementById("dashDistrictName").textContent = p.district.bn;
    document.getElementById("sidebarDistrict").textContent = p.district.bn;
    document.getElementById("heroDistrict").textContent = p.district.bn;
    document.getElementById("heroHijri").textContent = p.hijri_bn;

    const sp = document.getElementById("dashSourcePill");
    sp.classList.toggle("online", p.source === "aladhan");
    sp.classList.toggle("offline", p.source !== "aladhan");
    document.getElementById("dashSourceText").textContent = p.source_bn;

    document.getElementById("tileSehri").textContent = p.special.sehri_bn;
    document.getElementById("tileIftar").textContent = p.special.iftar_bn;
    document.getElementById("tileSunrise").textContent = p.special.sunrise_bn;
    document.getElementById("tileIshraq").textContent = p.special.ishraq_bn;
    document.getElementById("tileTahajjud").textContent = p.special.tahajjud_bn;
    document.getElementById("tileMidnight").textContent = p.special.midnight_bn;

    // Qibla mini
    document.getElementById("dashQiblaNeedle").setAttribute("transform", `rotate(${p.qibla.bearing} 60 60)`);
    document.getElementById("dashQiblaDeg").textContent = p.qibla.bearing_bn;
    document.getElementById("dashQiblaDir").textContent = p.qibla.direction_bn;
    document.getElementById("dashQiblaDist").textContent = `${p.qibla.distance_km_bn} কি.মি.`;

    // Today's 5 prayers with quick tracker check
    const todayStatus = (state.trackerSummary && state.trackerSummary.today) || {};
    const listEl = document.getElementById("dashPrayerList");
    listEl.innerHTML = p.prayers
      .map((pr) => {
        const st = todayStatus[pr.id] || "pending";
        const isNext = p.live && p.live.next_id === pr.id;
        const symbol = st === "jamaah" ? "★" : st === "done" ? "✓" : st === "qaza" ? "!" : "";
        const title = st === "jamaah" ? "জামাতে আদায়" : st === "done" ? "আদায় হয়েছে" : st === "qaza" ? "কাযা" : "আদায় হলে ক্লিক করুন";
        return `
          <div class="prayer-row ${isNext ? "is-next" : ""}" data-prayer="${pr.id}">
            <div>
              <div class="p-name-bn">${esc(pr.name_bn)}</div>
              <div class="p-end">${esc(pr.rakat)}</div>
            </div>
            <div class="p-name-ar">${esc(pr.name_ar)}</div>
            <div>
              <div class="p-time">${esc(pr.start_bn)}</div>
              <div class="p-end">শেষ: ${esc(pr.end_bn)}</div>
            </div>
            <button class="check-circle ${st !== "pending" ? st : ""}" data-quick-track="${pr.id}" title="${title}">${symbol}</button>
          </div>
        `;
      })
      .join("");

    listEl.querySelectorAll("[data-quick-track]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const pid = btn.dataset.quickTrack;
        const cur = ((state.trackerSummary && state.trackerSummary.today) || {})[pid] || "pending";
        const next = cur === "pending" ? "done" : cur === "done" ? "jamaah" : "pending";
        const todayIso = isoLocalDate(new Date());
        state.trackerSummary = await call("set_tracker_status", { date: todayIso, prayer: pid, status: next });
        renderDashboard();
        showToast(next === "pending" ? `${PRAYER_NAMES_BN[pid]}: বাকি` : `${PRAYER_NAMES_BN[pid]}: ${next === "jamaah" ? "জামাতে আদায়" : "আদায় হয়েছে"}`);
      });
    });

    // Daily Hadith (rotates by day of year)
    if (state.hadiths.length) {
      const now = new Date();
      const start = new Date(now.getFullYear(), 0, 0);
      const doy = Math.floor((now - start) / 86400000);
      const h = state.hadiths[doy % state.hadiths.length];
      document.getElementById("dashDailyHadithText").textContent = `“${h.text_bn}”`;
      document.getElementById("dashDailyHadithRef").textContent = `${h.narrator_bn} • ${h.reference_bn}`;
    }

    applyLiveTick(p.live);
  }

  /* ---------------- Prayer Times View ---------------- */
  function isoLocalDate(d) {
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  async function loadPrayerForOffset(offset, forceOnline = false) {
    state.prayerDayOffset = offset;
    const d = new Date();
    d.setDate(d.getDate() + offset);
    const data = await call("get_prayer_day", { date: isoLocalDate(d), force_online: forceOnline });
    state.viewedPrayer = data;
    if (offset === 0) {
      state.todayPrayer = data;
      renderDashboard();
    }
    renderPrayersView();
  }

  function renderPrayersView() {
    const p = state.viewedPrayer || state.todayPrayer;
    if (!p) return;
    const methodLabel =
      p.method === 1 ? "করাচি পদ্ধতি" : p.method === 3 ? "MWL পদ্ধতি" : p.method === 4 ? "উম্মুল কুরা" : "মিশরীয় পদ্ধতি";
    const schoolLabel = p.school === 1 ? "হানাফি মাযহাব" : "শাফি মাযহাব";
    document.getElementById("prayersSubtitle").textContent = `${p.district.bn} জেলা • ${schoolLabel} • ${methodLabel} • ${p.source_bn}`;
    document.getElementById("prayerTableDateTitle").textContent = p.date_bn;
    document.getElementById("prayerHijriBadge").textContent = p.hijri_bn;

    document.getElementById("pTileSehri").textContent = p.special.sehri_bn;
    document.getElementById("pTileIftar").textContent = p.special.iftar_bn;
    document.getElementById("pTileIshraq").textContent = p.special.ishraq_bn;
    document.getElementById("pTileTahajjud").textContent = p.special.tahajjud_bn;
    document.getElementById("pTileMidnight").textContent = p.special.midnight_bn;

    document.getElementById("fullQiblaNeedle").setAttribute("transform", `rotate(${p.qibla.bearing} 60 60)`);
    document.getElementById("fullQiblaDeg").textContent = p.qibla.bearing_bn;
    document.getElementById("fullQiblaDir").textContent = p.qibla.direction_bn;
    document.getElementById("fullQiblaDist").textContent = p.qibla.distance_km_bn;

    const alerts = (state.config && state.config.prayer_alerts) || {};
    const listEl = document.getElementById("fullPrayerList");
    listEl.innerHTML = `<div class="prayer-row-list">${p.prayers
      .map((pr) => {
        const isNext = state.prayerDayOffset === 0 && p.live && p.live.next_id === pr.id;
        const adhanOn = !(alerts[pr.id] && alerts[pr.id].adhan === false);
        return `
          <div class="prayer-row ${isNext ? "is-next" : ""}">
            <div>
              <div class="p-name-bn">${esc(pr.name_bn)}</div>
              <div class="p-end">${esc(pr.rakat)}</div>
            </div>
            <div class="p-name-ar">${esc(pr.name_ar)}</div>
            <div>
              <div class="p-time">${esc(pr.start_bn)}</div>
              <div class="p-end">শেষ: ${esc(pr.end_bn)}</div>
            </div>
            <button class="btn btn-sm ${adhanOn ? "btn-gold" : ""}" data-toggle-adhan="${pr.id}" title="এই ওয়াক্তে আজান">
              ${adhanOn ? "🔔 চালু" : "🔕 বন্ধ"}
            </button>
          </div>
        `;
      })
      .join("")}</div>`;

    listEl.querySelectorAll("[data-toggle-adhan]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const pid = btn.dataset.toggleAdhan;
        const cur = !(alerts[pid] && alerts[pid].adhan === false);
        const partial = { prayer_alerts: { [pid]: { adhan: !cur } } };
        state.config = await call("update_config", partial);
        renderPrayersView();
        showToast(`${PRAYER_NAMES_BN[pid]} আজান ${!cur ? "চালু" : "বন্ধ"} করা হয়েছে`);
      });
    });

    document.getElementById("prohibitedGrid").innerHTML = p.prohibited
      .map(
        (ph) => `
        <div class="prohibited-card">
          <h4>⛔ ${esc(ph.title_bn)}</h4>
          <div class="p-range">${esc(ph.start_bn)} — ${esc(ph.end_bn)}</div>
          <p>${esc(ph.desc_bn)}</p>
        </div>
      `
      )
      .join("");
  }

  /* ---------------- Al-Quran ---------------- */
  function renderSurahGrid() {
    const q = state.quranSearch.trim().toLowerCase();
    const favs = new Set(state.favorites.surah || []);
    const filtered = state.surahs.filter((s) => {
      if (state.quranFilter === "মক্কী" && s.type_bn !== "মক্কী") return false;
      if (state.quranFilter === "মাদানী" && s.type_bn !== "মাদানী") return false;
      if (state.quranFilter === "fav" && !favs.has(String(s.number))) return false;
      if (!q) return true;
      return (
        String(s.number).includes(q) ||
        toBn(s.number).includes(q) ||
        s.name_bn.toLowerCase().includes(q) ||
        s.name_en.toLowerCase().includes(q) ||
        s.name_ar.includes(q) ||
        s.meaning_bn.toLowerCase().includes(q)
      );
    });

    const grid = document.getElementById("surahGrid");
    if (!filtered.length) {
      grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1;">কোনো সূরা পাওয়া যায়নি।</div>`;
      return;
    }

    grid.innerHTML = filtered
      .map((s) => {
        const isFav = favs.has(String(s.number));
        return `
          <div class="surah-card" data-open-surah="${s.number}">
            <div class="surah-num-badge">${toBn(s.number)}</div>
            <div class="surah-info">
              <div class="name-bn">${esc(s.name_bn)} ${isFav ? "★" : ""}</div>
              <div class="meta">${esc(s.meaning_bn)} • ${esc(s.type_bn)} • ${toBn(s.ayahs)} আয়াত</div>
            </div>
            <div class="surah-ar">${esc(s.name_ar)}</div>
          </div>
        `;
      })
      .join("");

    grid.querySelectorAll("[data-open-surah]").forEach((el) => {
      el.addEventListener("click", () => openSurah(Number(el.dataset.openSurah)));
    });
  }

  async function openSurah(number) {
    const num = Math.max(1, Math.min(114, number));
    document.getElementById("quranListPane").style.display = "none";
    document.getElementById("quranReaderPane").style.display = "block";
    document.getElementById("mainArea").scrollTop = 0;

    const meta = state.surahs.find((s) => s.number === num) || state.surahs[0];
    document.getElementById("readerTitleBn").textContent = `${toBn(meta.number)}. ${meta.name_bn}`;
    document.getElementById("readerTitleAr").textContent = meta.name_ar;
    document.getElementById("readerMetaLine").textContent = `${meta.meaning_bn} • ${meta.type_bn} • ${toBn(meta.ayahs)} আয়াত`;
    document.getElementById("readerBody").innerHTML = `<div class="empty-state"><div class="spinner"></div>সূরা লোড হচ্ছে...</div>`;

    document.getElementById("readerPrevSurah").disabled = num <= 1;
    document.getElementById("readerNextSurah").disabled = num >= 114;

    try {
      const data = await call("get_surah", {
        number: num,
        translation: state.config.quran_translation,
        reciter: state.config.quran_reciter,
      });
      state.currentSurahData = data;
      renderSurahReader();
      // Save as last read
      state.config = await call("update_config", {
        last_read: { surah: num, ayah: 1, name_bn: meta.name_bn },
      });
    } catch {
      document.getElementById("readerBody").innerHTML = `<div class="empty-state">সূরা লোড করতে সমস্যা হয়েছে।</div>`;
    }
  }

  function renderSurahReader() {
    const d = state.currentSurahData;
    if (!d) return;
    const body = document.getElementById("readerBody");
    if (!d.ayahs || !d.ayahs.length) {
      body.innerHTML = `<div class="empty-state">${esc(d.error_bn || "আয়াত পাওয়া যায়নি।")}</div>`;
      return;
    }

    const srcNote =
      d.source === "online"
        ? "অনলাইন থেকে লোড ও সংরক্ষিত"
        : d.source === "cache"
        ? "অফলাইন ক্যাশ"
        : "সংরক্ষিত সংস্করণ";
    document.getElementById("readerMetaLine").textContent =
      `${d.meta.meaning_bn} • ${d.meta.type_bn} • ${toBn(d.meta.ayahs)} আয়াত • ${srcNote}`;

    const isFav = (state.favorites.surah || []).includes(String(d.meta.number));
    let html = "";
    if (d.meta.number !== 1 && d.meta.number !== 9) {
      html += `<div class="bismillah-banner">بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ</div>`;
    }

    html += d.ayahs
      .map(
        (a) => `
        <div class="ayah-card ${state.playingAyah === `${d.meta.number}:${a.numberInSurah}` ? "playing" : ""}" id="ayah-${a.numberInSurah}">
          <div class="ayah-top">
            <span class="ayah-badge">আয়াত ${toBn(a.numberInSurah)}</span>
            <div class="ayah-actions">
              <button class="btn btn-sm" data-play-ayah="${a.numberInSurah}">▶ শুনুন</button>
              <button class="btn btn-sm" data-copy-ayah="${a.numberInSurah}">কপি</button>
              <button class="btn btn-sm" data-mark-ayah="${a.numberInSurah}">চিহ্নিত</button>
            </div>
          </div>
          <div class="ayah-arabic">${esc(a.ar)}</div>
          <div class="ayah-bangla">${esc(a.bn)}</div>
        </div>
      `
      )
      .join("");

    // Favorite toggle button at top meta? Put a neat footer action too
    html += `<div style="text-align:center;margin:16px 0;">
      <button class="btn btn-sm ${isFav ? "btn-gold" : ""}" id="readerFavSurahBtn">${isFav ? "★ প্রিয় সূরায় আছে" : "☆ প্রিয় সূরায় যোগ করুন"}</button>
    </div>`;

    body.innerHTML = html;

    body.querySelectorAll("[data-play-ayah]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const num = Number(btn.dataset.playAyah);
        const ayah = d.ayahs.find((x) => x.numberInSurah === num);
        if (!ayah) return;
        state.playingAyah = `${d.meta.number}:${num}`;
        call("play_quran", {
          url: ayah.audio_url,
          title: `${d.meta.name_bn} — আয়াত ${toBn(num)}`,
          subtitle: getReciterName(state.config.quran_reciter),
        });
        renderSurahReader();
      });
    });

    body.querySelectorAll("[data-copy-ayah]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const num = Number(btn.dataset.copyAyah);
        const ayah = d.ayahs.find((x) => x.numberInSurah === num);
        if (!ayah) return;
        copyText(`${ayah.ar}\n\n${ayah.bn}\n— সূরা ${d.meta.name_bn}, আয়াত ${toBn(num)}`);
      });
    });

    body.querySelectorAll("[data-mark-ayah]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const num = Number(btn.dataset.markAyah);
        state.config = await call("update_config", {
          last_read: { surah: d.meta.number, ayah: num, name_bn: d.meta.name_bn },
        });
        showToast(`সর্বশেষ পঠিত সংরক্ষিত: ${d.meta.name_bn}, আয়াত ${toBn(num)}`);
      });
    });

    const favBtn = document.getElementById("readerFavSurahBtn");
    if (favBtn) {
      favBtn.addEventListener("click", async () => {
        state.favorites = await call("toggle_favorite", { kind: "surah", item_id: String(d.meta.number) });
        renderSurahReader();
        renderSurahGrid();
      });
    }
  }

  function getReciterName(id) {
    const r = state.reciters.find((x) => x.id === id);
    return r ? r.name_bn : "মিশারি রশিদ আল-আফাসি";
  }

  /* ---------------- Duas & Hadith ---------------- */
  function renderContentView() {
    const isDua = state.contentMode === "dua";
    const items = isDua ? state.duas : state.hadiths;
    const favs = new Set(state.favorites[state.contentMode] || []);

    const cats = ["সব", "প্রিয়", ...new Set(items.map((x) => x.category))];
    const catEl = document.getElementById("contentCatChips");
    catEl.innerHTML = cats
      .map(
        (c) =>
          `<button class="chip ${state.contentCategory === c ? "active" : ""}" data-ccat="${esc(c)}">${esc(c)}</button>`
      )
      .join("");
    catEl.querySelectorAll("[data-ccat]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.contentCategory = btn.dataset.ccat;
        renderContentView();
      });
    });

    const q = state.contentSearch.trim().toLowerCase();
    const filtered = items.filter((item) => {
      if (state.contentCategory === "প্রিয়" && !favs.has(item.id)) return false;
      if (state.contentCategory !== "সব" && state.contentCategory !== "প্রিয়" && item.category !== state.contentCategory)
        return false;
      if (!q) return true;
      const hay = JSON.stringify(item).toLowerCase();
      return hay.includes(q);
    });

    const grid = document.getElementById("contentGrid");
    if (!filtered.length) {
      grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1;">কোনো তথ্য পাওয়া যায়নি।</div>`;
      return;
    }

    if (isDua) {
      grid.innerHTML = filtered
        .map((d) => {
          const isFav = favs.has(d.id);
          return `
            <div class="content-card">
              <div class="content-card-head">
                <div>
                  <h4>${esc(d.title_bn)}</h4>
                  <span class="cat-badge">${esc(d.category)}</span>
                </div>
                <button class="btn btn-sm ${isFav ? "btn-gold" : ""}" data-fav-kind="dua" data-fav-id="${d.id}">${isFav ? "★" : "☆"}</button>
              </div>
              <div class="dua-arabic">${esc(d.arabic)}</div>
              <div class="dua-pron"><strong>উচ্চারণ:</strong> ${esc(d.pronunciation_bn)}</div>
              <div class="dua-meaning"><strong>অর্থ:</strong> ${esc(d.meaning_bn)}</div>
              <div class="content-card-foot">
                <span>${esc(d.reference_bn)}</span>
                <button class="btn btn-sm" data-copy-dua="${d.id}">কপি</button>
              </div>
            </div>
          `;
        })
        .join("");
    } else {
      grid.innerHTML = filtered
        .map((h) => {
          const isFav = favs.has(h.id);
          return `
            <div class="content-card">
              <div class="content-card-head">
                <div>
                  <h4>${esc(h.narrator_bn)}</h4>
                  <span class="cat-badge">${esc(h.category)}</span>
                </div>
                <button class="btn btn-sm ${isFav ? "btn-gold" : ""}" data-fav-kind="hadith" data-fav-id="${h.id}">${isFav ? "★" : "☆"}</button>
              </div>
              <div class="dua-meaning" style="font-size:15.5px;line-height:1.9;">“${esc(h.text_bn)}”</div>
              <div class="content-card-foot">
                <span>${esc(h.reference_bn)}</span>
                <button class="btn btn-sm" data-copy-hadith="${h.id}">কপি</button>
              </div>
            </div>
          `;
        })
        .join("");
    }

    grid.querySelectorAll("[data-fav-id]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        state.favorites = await call("toggle_favorite", {
          kind: btn.dataset.favKind,
          item_id: btn.dataset.favId,
        });
        renderContentView();
      });
    });

    grid.querySelectorAll("[data-copy-dua]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const d = state.duas.find((x) => x.id === btn.dataset.copyDua);
        if (d) copyText(`${d.title_bn}\n${d.arabic}\nউচ্চারণ: ${d.pronunciation_bn}\nঅর্থ: ${d.meaning_bn}\n(${d.reference_bn})`);
      });
    });

    grid.querySelectorAll("[data-copy-hadith]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const h = state.hadiths.find((x) => x.id === btn.dataset.copyHadith);
        if (h) copyText(`“${h.text_bn}”\n— ${h.narrator_bn} (${h.reference_bn})`);
      });
    });
  }

  /* ---------------- Digital Tasbih ---------------- */
  function getActiveTasbih() {
    return state.tasbih.find((t) => t.id === state.activeTasbihId) || state.tasbih[0];
  }

  function renderTasbih() {
    const item = getActiveTasbih();
    if (!item) return;
    state.activeTasbihId = item.id;

    document.getElementById("tasbihAr").textContent = item.arabic || "سُبْحَانَ اللَّهِ";
    document.getElementById("tasbihBn").textContent = item.label_bn;
    document.getElementById("tasbihCount").textContent = toBn(item.count);
    document.getElementById("tasbihItemTotal").textContent = toBn(item.total);
    document.getElementById("tasbihTargetLabel").textContent =
      item.target > 0 ? `লক্ষ্য: ${toBn(item.target)}` : "অসীম গণনা";

    const grand = state.tasbih.reduce((acc, x) => acc + (x.total || 0), 0);
    document.getElementById("tasbihGrandTotal").textContent = toBn(grand);

    const circumference = 2 * Math.PI * 114;
    const pct = item.target > 0 ? Math.min(1, item.count / item.target) : (item.count % 100) / 100;
    document.getElementById("tasbihProgressArc").style.strokeDashoffset = String(circumference * (1 - pct));

    document.querySelectorAll("#tasbihTargetChips .chip").forEach((c) => {
      c.classList.toggle("active", Number(c.dataset.target) === Number(item.target));
    });

    const soundOn = state.config ? state.config.tasbih_sound !== false : true;
    document.getElementById("tasbihSoundBtn").textContent = soundOn ? "🔊 শব্দ: চালু" : "🔇 শব্দ: বন্ধ";

    const listEl = document.getElementById("tasbihList");
    listEl.innerHTML = state.tasbih
      .map(
        (t) => `
        <div class="tasbih-item ${t.id === item.id ? "active" : ""}" data-select-tasbih="${esc(t.id)}">
          <div>
            <div style="font-size:14.5px;font-weight:600;color:${t.id === item.id ? "var(--gold-bright)" : "var(--text-primary)"};">${esc(t.label_bn)}</div>
            <div style="font-size:12px;color:var(--text-muted);">মোট: ${toBn(t.total)} • লক্ষ্য: ${t.target > 0 ? toBn(t.target) : "অসীম"}</div>
          </div>
          <div style="display:flex;align-items:center;gap:8px;">
            <span style="font-size:17px;font-weight:700;color:var(--gold);">${toBn(t.count)}</span>
            ${t.is_custom ? `<button class="btn btn-danger btn-sm" data-del-tasbih="${esc(t.id)}" style="padding:2px 7px;">×</button>` : ""}
          </div>
        </div>
      `
      )
      .join("");

    listEl.querySelectorAll("[data-select-tasbih]").forEach((el) => {
      el.addEventListener("click", (e) => {
        if (e.target.dataset.delTasbih) return;
        state.activeTasbihId = el.dataset.selectTasbih;
        renderTasbih();
      });
    });

    listEl.querySelectorAll("[data-del-tasbih]").forEach((btn) => {
      btn.addEventListener("click", async (e) => {
        e.stopPropagation();
        state.tasbih = await call("delete_tasbih_item", { id: btn.dataset.delTasbih });
        renderTasbih();
      });
    });
  }

  async function incrementTasbih() {
    const item = getActiveTasbih();
    if (!item) return;
    item.count += 1;
    item.total += 1;

    const dial = document.getElementById("tasbihDial");
    dial.classList.remove("pulse");
    void dial.offsetWidth;
    dial.classList.add("pulse");
    setTimeout(() => dial.classList.remove("pulse"), 220);

    if (item.target > 0 && item.count === item.target) {
      showToast(`মাশাআল্লাহ! ${item.label_bn} — ${toBn(item.target)} বার পূর্ণ হয়েছে ✓`);
    }

    renderTasbih();
    state.tasbih = await call("update_tasbih", {
      id: item.id,
      count: item.count,
      total: item.total,
      target: item.target,
      play_click: true,
    });
  }

  /* ---------------- Prayer Tracker ---------------- */
  async function loadTracker() {
    const summary = await call("get_tracker_summary");
    state.trackerSummary = summary;
    const ds = isoLocalDate(state.trackerDate);
    state.trackerDayData = summary.month_map[ds] || {};
    renderTracker();
    renderDashboard();
  }

  function renderTracker() {
    const s = state.trackerSummary;
    if (!s) return;

    const ds = isoLocalDate(state.trackerDate);
    const todayIso = isoLocalDate(new Date());
    const dateLabel =
      ds === todayIso
        ? "আজ"
        : toBn(
            state.trackerDate.toLocaleDateString("bn-BD", {
              day: "numeric",
              month: "short",
              year: "numeric",
            })
          );
    document.getElementById("trackerDatePill").textContent = dateLabel;
    document.getElementById("trackerDayTitle").textContent =
      ds === todayIso ? "আজকের ৫ ওয়াক্ত নামাজ" : `${dateLabel}-এর নামাজ`;

    document.getElementById("trStreak").textContent = `${toBn(s.streak)} দিন`;
    const pct = Math.round((s.week_completed / s.week_total) * 100);
    document.getElementById("trWeek").textContent = `${toBn(pct)}%`;
    document.getElementById("trWeekCount").textContent = `${toBn(s.week_completed)} / ${toBn(s.week_total)} ওয়াক্ত`;
    document.getElementById("trJamaah").textContent = toBn(s.jamaah_count);
    document.getElementById("trQaza").textContent = toBn(s.qaza_count);
    document.getElementById("trMonthTotal").textContent = `${toBn(s.month_completed)} / ${toBn(s.month_total)}`;

    const dayMap = state.trackerDayData || {};
    const rowsEl = document.getElementById("trackerPrayerRows");
    rowsEl.innerHTML = OBLIGATORY.map((pid) => {
      const cur = dayMap[pid] || "pending";
      const statuses = [
        ["pending", "বাকি"],
        ["done", "আদায়"],
        ["jamaah", "জামাতে"],
        ["qaza", "কাযা"],
      ];
      return `
        <div class="tracker-row">
          <div style="font-size:15.5px;font-weight:600;color:var(--text-primary);">${PRAYER_NAMES_BN[pid]}</div>
          <div class="tracker-status-group">
            ${statuses
              .map(
                ([st, label]) =>
                  `<button class="status-btn ${cur === st ? `active-${st}` : ""}" data-tr-p="${pid}" data-tr-s="${st}">${label}</button>`
              )
              .join("")}
          </div>
        </div>
      `;
    }).join("");

    rowsEl.querySelectorAll("[data-tr-p]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const pid = btn.dataset.trP;
        const st = btn.dataset.trS;
        state.trackerSummary = await call("set_tracker_status", {
          date: isoLocalDate(state.trackerDate),
          prayer: pid,
          status: st,
        });
        state.trackerDayData = state.trackerSummary.month_map[isoLocalDate(state.trackerDate)] || {};
        renderTracker();
        renderDashboard();
      });
    });

    // Weekly bar chart
    document.getElementById("trackerWeekBars").innerHTML = s.daily_bars
      .map(
        (b) => `
        <div class="week-bar-col">
          <span style="font-size:11.5px;color:var(--gold);font-weight:600;">${toBn(b.done)}</span>
          <div class="week-bar-track">
            <div class="week-bar-fill" style="height:${(b.done / 5) * 100}%"></div>
          </div>
          <span style="font-size:11px;color:var(--text-secondary);">${BN_WEEKDAYS_SHORT[b.weekday]}</span>
        </div>
      `
      )
      .join("");

    // 30-day heatmap
    const heatCells = [];
    const today = new Date();
    for (let i = 29; i >= 0; i--) {
      const d = new Date(today);
      d.setDate(today.getDate() - i);
      const dm = s.month_map[isoLocalDate(d)] || {};
      const cnt = OBLIGATORY.filter((p) => dm[p] === "done" || dm[p] === "jamaah").length;
      heatCells.push(`<div class="heat-cell lvl-${cnt}" title="${isoLocalDate(d)}: ${toBn(cnt)}/৫">${toBn(d.getDate())}</div>`);
    }
    document.getElementById("trackerHeatmap").innerHTML = heatCells.join("");
  }

  /* ---------------- Settings ---------------- */
  function populateStaticDropdowns() {
    // All 64 districts grouped by division
    const grouped = {};
    state.districts.forEach((d) => {
      grouped[d.division] = grouped[d.division] || [];
      grouped[d.division].push(d);
    });
    const distSel = document.getElementById("setDistrict");
    distSel.innerHTML = Object.entries(grouped)
      .map(
        ([div, list]) =>
          `<optgroup label="${esc(div)} বিভাগ">${list
            .map((d) => `<option value="${esc(d.id)}">${esc(d.bn)} (${esc(d.en)})</option>`)
            .join("")}</optgroup>`
      )
      .join("");

    const transOpts = state.translations
      .map((t) => `<option value="${esc(t.id)}">${esc(t.name_bn)}</option>`)
      .join("");
    document.getElementById("setQuranTrans").innerHTML = transOpts;
    document.getElementById("readerTransSelect").innerHTML = transOpts;

    const recOpts = state.reciters
      .map((r) => `<option value="${esc(r.id)}">${esc(r.name_bn)}</option>`)
      .join("");
    document.getElementById("setQuranReciter").innerHTML = recOpts;
    document.getElementById("readerReciterSelect").innerHTML = recOpts;
  }

  async function refreshAudioStatus() {
    const a = await call("get_audio_state");
    if (a && a.adhan) {
      document.getElementById("setAdhanStatusText").textContent = a.adhan.label_bn;
    }
  }

  async function renderSettings() {
    const c = state.config;
    if (!c) return;
    document.getElementById("setDistrict").value = c.district_id;
    document.getElementById("setMethod").value = String(c.method);
    document.getElementById("setSchool").value = String(c.school);
    document.getElementById("setHijriOffset").value = String(c.hijri_offset || 0);
    document.getElementById("setNotifyEnabled").checked = !!c.notifications_enabled;
    document.getElementById("setAdhanEnabled").checked = !!c.adhan_enabled;
    document.getElementById("setPreReminder").value = String(c.pre_reminder_minutes ?? 10);
    document.getElementById("setVolume").value = String(c.volume ?? 0.85);
    document.getElementById("setVolLabel").textContent = `${toBn(Math.round((c.volume ?? 0.85) * 100))}%`;
    document.getElementById("setAutostart").checked = !!c.autostart;
    document.getElementById("setTrayCountdown").checked = !!c.show_tray_countdown;
    document.getElementById("setMinimizeToTray").checked = !!c.minimize_to_tray;
    document.getElementById("setQuranTrans").value = c.quran_translation || "bn.bengali";
    document.getElementById("setQuranReciter").value = c.quran_reciter || "ar.alafasy";
    document.getElementById("readerTransSelect").value = c.quran_translation || "bn.bengali";
    document.getElementById("readerReciterSelect").value = c.quran_reciter || "ar.alafasy";
    document.getElementById("setArSize").value = String(c.arabic_font_size || 30);
    document.getElementById("setArSizeLabel").textContent = `${toBn(c.arabic_font_size || 30)}px`;

    // Offsets grid
    const offGrid = document.getElementById("setOffsetsGrid");
    offGrid.innerHTML = ["Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"]
      .map(
        (k) => `
        <div class="offset-box">
          <label>${PRAYER_NAMES_BN[k]}</label>
          <input class="input" type="number" min="-30" max="30" data-offset-key="${k}" value="${(c.offsets && c.offsets[k]) || 0}" />
        </div>
      `
      )
      .join("");
    offGrid.querySelectorAll("[data-offset-key]").forEach((inp) => {
      inp.addEventListener("change", async () => {
        const k = inp.dataset.offsetKey;
        state.config = await call("update_config", { offsets: { [k]: Number(inp.value || 0) } });
        await loadPrayerForOffset(0);
        showToast("সময় সমন্বয় সংরক্ষিত");
      });
    });

    // Per-prayer alerts
    const alerts = c.prayer_alerts || {};
    const paEl = document.getElementById("setPerPrayerAlerts");
    paEl.innerHTML = OBLIGATORY.map((k) => {
      const nOn = !(alerts[k] && alerts[k].notify === false);
      const aOn = !(alerts[k] && alerts[k].adhan === false);
      return `
        <div style="display:flex;justify-content:space-between;align-items:center;padding:7px 10px;border-radius:9px;background:rgba(255,255,255,0.025);font-size:13px;">
          <span>${PRAYER_NAMES_BN[k]}</span>
          <div style="display:flex;gap:14px;">
            <label style="cursor:pointer;display:flex;align-items:center;gap:5px;"><input type="checkbox" data-pa-n="${k}" ${nOn ? "checked" : ""} /> নোটিফিকেশন</label>
            <label style="cursor:pointer;display:flex;align-items:center;gap:5px;"><input type="checkbox" data-pa-a="${k}" ${aOn ? "checked" : ""} /> আজান</label>
          </div>
        </div>
      `;
    }).join("");
    paEl.querySelectorAll("[data-pa-n]").forEach((cb) => {
      cb.addEventListener("change", async () => {
        state.config = await call("update_config", { prayer_alerts: { [cb.dataset.paN]: { notify: cb.checked } } });
      });
    });
    paEl.querySelectorAll("[data-pa-a]").forEach((cb) => {
      cb.addEventListener("change", async () => {
        state.config = await call("update_config", { prayer_alerts: { [cb.dataset.paA]: { adhan: cb.checked } } });
      });
    });

    refreshAudioStatus();
    const cs = await call("get_cache_stats");
    document.getElementById("setCacheStats").textContent =
      `সংরক্ষিত: ${toBn(cs.prayer_days)} দিনের সময়সূচি, ${toBn(cs.quran_surahs)}টি সূরা`;
  }

  /* ---------------- Audio Player Bar ---------------- */
  function applyAudioState(a) {
    state.audioState = a;
    const bar = document.getElementById("audioBar");
    if (a.mode === "idle") {
      bar.classList.remove("visible");
      state.playingAyah = null;
      return;
    }
    bar.classList.add("visible");
    document.getElementById("audioPlayPauseBtn").textContent = a.playing ? "❚❚" : "▶";
    document.getElementById("audioTitle").textContent =
      (a.meta && a.meta.title) || (a.mode === "adhan" ? "আজান" : "কুরআন তেলাওয়াত");
    document.getElementById("audioSubtitle").textContent =
      (a.meta && a.meta.error) ? "অডিও লোড করা যায়নি (ইন্টারনেট পরীক্ষা করুন)" : (a.meta && a.meta.subtitle) || (a.mode === "adhan" ? "ইবাদত আজান প্লেয়ার" : "");
    document.getElementById("audioPos").textContent = formatMmSs(a.position);
    document.getElementById("audioDur").textContent = formatMmSs(a.duration);
    document.getElementById("audioVol").value = String(a.volume ?? 0.85);
    if (!state.isSeeking && a.duration > 0) {
      const seek = document.getElementById("audioSeek");
      seek.max = String(Math.floor(a.duration));
      seek.value = String(Math.floor(a.position));
    }
  }

  /* ---------------- Bind Events ---------------- */
  function bindEvents() {
    document.querySelectorAll(".nav-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });
    document.querySelectorAll("[data-goto]").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.goto));
    });

    document.getElementById("sidebarMiniPrayer").addEventListener("click", () => switchView("prayers"));
    document.getElementById("dashDistrictPill").addEventListener("click", () => switchView("settings"));
    document.getElementById("sidebarTestAdhan").addEventListener("click", () => call("test_adhan"));
    document.getElementById("sidebarStopAudio").addEventListener("click", () => call("stop_audio"));
    document.getElementById("prayerTestAdhanBtn").addEventListener("click", () => call("test_adhan"));
    document.getElementById("prayerStopAdhanBtn").addEventListener("click", () => call("stop_audio"));

    // Prayer date nav
    document.getElementById("prayerPrevDay").addEventListener("click", () => loadPrayerForOffset(state.prayerDayOffset - 1));
    document.getElementById("prayerTodayBtn").addEventListener("click", () => loadPrayerForOffset(0));
    document.getElementById("prayerNextDay").addEventListener("click", () => loadPrayerForOffset(state.prayerDayOffset + 1));
    document.getElementById("prayerRefreshBtn").addEventListener("click", async () => {
      await loadPrayerForOffset(state.prayerDayOffset, true);
      showToast("সময়সূচি আপডেট করা হয়েছে");
    });

    // Quran
    document.getElementById("quranSearch").addEventListener("input", (e) => {
      state.quranSearch = e.target.value;
      renderSurahGrid();
    });
    document.querySelectorAll("#quranFilterChips .chip").forEach((c) => {
      c.addEventListener("click", () => {
        document.querySelectorAll("#quranFilterChips .chip").forEach((x) => x.classList.remove("active"));
        c.classList.add("active");
        state.quranFilter = c.dataset.qfilter;
        renderSurahGrid();
      });
    });
    document.getElementById("quranBackBtn").addEventListener("click", () => {
      document.getElementById("quranReaderPane").style.display = "none";
      document.getElementById("quranListPane").style.display = "block";
    });
    document.getElementById("quranLastReadBtn").addEventListener("click", () => {
      const lr = state.config && state.config.last_read;
      openSurah((lr && lr.surah) || 1);
    });
    document.getElementById("readerPrevSurah").addEventListener("click", () => {
      if (state.currentSurahData) openSurah(state.currentSurahData.meta.number - 1);
    });
    document.getElementById("readerNextSurah").addEventListener("click", () => {
      if (state.currentSurahData) openSurah(state.currentSurahData.meta.number + 1);
    });
    document.getElementById("readerPlaySurahBtn").addEventListener("click", () => {
      const d = state.currentSurahData;
      if (!d) return;
      state.playingAyah = null;
      call("play_quran", {
        url: d.audio_url,
        title: `সূরা ${d.meta.name_bn}`,
        subtitle: getReciterName(state.config.quran_reciter),
      });
    });
    document.getElementById("readerTransSelect").addEventListener("change", async (e) => {
      state.config = await call("update_config", { quran_translation: e.target.value });
      if (state.currentSurahData) openSurah(state.currentSurahData.meta.number);
    });
    document.getElementById("readerReciterSelect").addEventListener("change", async (e) => {
      state.config = await call("update_config", { quran_reciter: e.target.value });
      if (state.currentSurahData) openSurah(state.currentSurahData.meta.number);
    });
    document.getElementById("readerFontMinus").addEventListener("click", async () => {
      const sz = Math.max(20, (state.config.arabic_font_size || 30) - 2);
      state.config = await call("update_config", { arabic_font_size: sz });
      applyTypography();
    });
    document.getElementById("readerFontPlus").addEventListener("click", async () => {
      const sz = Math.min(48, (state.config.arabic_font_size || 30) + 2);
      state.config = await call("update_config", { arabic_font_size: sz });
      applyTypography();
    });

    // Duas & Hadith
    document.querySelectorAll("#contentModeChips .chip").forEach((c) => {
      c.addEventListener("click", () => {
        document.querySelectorAll("#contentModeChips .chip").forEach((x) => x.classList.remove("active"));
        c.classList.add("active");
        state.contentMode = c.dataset.cmode;
        state.contentCategory = "সব";
        renderContentView();
      });
    });
    document.getElementById("contentSearch").addEventListener("input", (e) => {
      state.contentSearch = e.target.value;
      renderContentView();
    });

    // Tasbih
    document.getElementById("tasbihDial").addEventListener("click", incrementTasbih);
    document.addEventListener("keydown", (e) => {
      if (state.view === "tasbih" && e.code === "Space" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
        e.preventDefault();
        incrementTasbih();
      }
    });
    document.querySelectorAll("#tasbihTargetChips .chip").forEach((c) => {
      c.addEventListener("click", async () => {
        const item = getActiveTasbih();
        if (!item) return;
        item.target = Number(c.dataset.target);
        state.tasbih = await call("update_tasbih", { id: item.id, count: item.count, total: item.total, target: item.target, play_click: false });
        renderTasbih();
      });
    });
    document.getElementById("tasbihResetBtn").addEventListener("click", async () => {
      const item = getActiveTasbih();
      if (!item) return;
      item.count = 0;
      state.tasbih = await call("update_tasbih", { id: item.id, count: 0, total: item.total, target: item.target, play_click: false });
      renderTasbih();
      showToast("তাসবীহ শূন্য করা হয়েছে");
    });
    document.getElementById("tasbihSoundBtn").addEventListener("click", async () => {
      const next = !(state.config.tasbih_sound !== false);
      state.config = await call("update_config", { tasbih_sound: next });
      renderTasbih();
    });
    document.getElementById("toggleCustomDhikrBtn").addEventListener("click", () => {
      const f = document.getElementById("customDhikrForm");
      f.style.display = f.style.display === "none" ? "block" : "none";
    });
    document.getElementById("saveCustomDhikrBtn").addEventListener("click", async () => {
      const bn = document.getElementById("customDhikrBn").value.trim();
      const ar = document.getElementById("customDhikrAr").value.trim();
      const target = Number(document.getElementById("customDhikrTarget").value || 33);
      if (!bn) return showToast("অনুগ্রহ করে বাংলা নাম লিখুন");
      state.tasbih = await call("add_tasbih_item", { label_bn: bn, arabic: ar, target });
      document.getElementById("customDhikrBn").value = "";
      document.getElementById("customDhikrAr").value = "";
      document.getElementById("customDhikrForm").style.display = "none";
      renderTasbih();
      showToast("নতুন জিকির যোগ হয়েছে");
    });

    // Tracker date nav
    document.getElementById("trackerPrevDay").addEventListener("click", () => {
      state.trackerDate.setDate(state.trackerDate.getDate() - 1);
      loadTracker();
    });
    document.getElementById("trackerNextDay").addEventListener("click", () => {
      const next = new Date(state.trackerDate);
      next.setDate(next.getDate() + 1);
      if (next <= new Date()) {
        state.trackerDate = next;
        loadTracker();
      }
    });

    // Settings
    document.getElementById("setDistrict").addEventListener("change", async (e) => {
      state.config = await call("update_config", { district_id: e.target.value });
      await loadPrayerForOffset(0, true);
      showToast("জেলা পরিবর্তন হয়েছে");
    });
    document.getElementById("setMethod").addEventListener("change", async (e) => {
      state.config = await call("update_config", { method: Number(e.target.value) });
      await loadPrayerForOffset(0, true);
      showToast("হিসাব পদ্ধতি সংরক্ষিত");
    });
    document.getElementById("setSchool").addEventListener("change", async (e) => {
      state.config = await call("update_config", { school: Number(e.target.value) });
      await loadPrayerForOffset(0, true);
      showToast("মাযহাব পরিবর্তন হয়েছে");
    });
    document.getElementById("setHijriOffset").addEventListener("change", async (e) => {
      state.config = await call("update_config", { hijri_offset: Number(e.target.value || 0) });
      await loadPrayerForOffset(0);
    });
    document.getElementById("setNotifyEnabled").addEventListener("change", async (e) => {
      state.config = await call("update_config", { notifications_enabled: e.target.checked });
    });
    document.getElementById("setAdhanEnabled").addEventListener("change", async (e) => {
      state.config = await call("update_config", { adhan_enabled: e.target.checked });
    });
    document.getElementById("setPreReminder").addEventListener("change", async (e) => {
      state.config = await call("update_config", { pre_reminder_minutes: Math.max(0, Number(e.target.value || 0)) });
      showToast("পূর্ব-সতর্কতা সংরক্ষিত");
    });
    document.getElementById("setVolume").addEventListener("input", (e) => {
      const v = Number(e.target.value);
      document.getElementById("setVolLabel").textContent = `${toBn(Math.round(v * 100))}%`;
      call("set_volume", { volume: v });
    });
    document.getElementById("setDownloadAdhanBtn").addEventListener("click", () => {
      showToast("আজান ডাউনলোড শুরু হয়েছে...");
      call("download_adhan");
    });
    document.getElementById("setChooseAdhanBtn").addEventListener("click", async () => {
      const res = await call("choose_custom_adhan");
      if (res && res.ok) {
        state.config = res.config;
        refreshAudioStatus();
        showToast("কাস্টম আজান নির্বাচিত হয়েছে");
      }
    });
    document.getElementById("setTestAdhanBtn").addEventListener("click", () => call("test_adhan"));
    document.getElementById("setStopAdhanBtn").addEventListener("click", () => call("stop_audio"));
    document.getElementById("setAutostart").addEventListener("change", async (e) => {
      state.config = await call("update_config", { autostart: e.target.checked });
      showToast(e.target.checked ? "অটো-স্টার্ট চালু হয়েছে ✓" : "অটো-স্টার্ট বন্ধ হয়েছে");
    });
    document.getElementById("setTrayCountdown").addEventListener("change", async (e) => {
      state.config = await call("update_config", { show_tray_countdown: e.target.checked });
    });
    document.getElementById("setMinimizeToTray").addEventListener("change", async (e) => {
      state.config = await call("update_config", { minimize_to_tray: e.target.checked });
    });
    document.getElementById("setQuranTrans").addEventListener("change", async (e) => {
      state.config = await call("update_config", { quran_translation: e.target.value });
      showToast("অনুবাদক সংরক্ষিত");
    });
    document.getElementById("setQuranReciter").addEventListener("change", async (e) => {
      state.config = await call("update_config", { quran_reciter: e.target.value });
      showToast("ক্বারি সংরক্ষিত");
    });
    document.getElementById("setArSize").addEventListener("input", async (e) => {
      const sz = Number(e.target.value);
      document.getElementById("setArSizeLabel").textContent = `${toBn(sz)}px`;
      state.config = await call("update_config", { arabic_font_size: sz });
      applyTypography();
    });
    document.getElementById("setClearCacheBtn").addEventListener("click", async () => {
      await call("clear_cache");
      renderSettings();
      showToast("অফলাইন ক্যাশ পরিষ্কার করা হয়েছে");
    });

    // Audio bar controls
    document.getElementById("audioPlayPauseBtn").addEventListener("click", () => call("toggle_pause"));
    document.getElementById("audioStopBtn").addEventListener("click", () => call("stop_audio"));
    const seek = document.getElementById("audioSeek");
    seek.addEventListener("input", () => (state.isSeeking = true));
    seek.addEventListener("change", () => {
      state.isSeeking = false;
      call("seek_audio", { seconds: Number(seek.value) });
    });
    document.getElementById("audioVol").addEventListener("input", (e) => {
      call("set_volume", { volume: Number(e.target.value) });
    });
  }

  /* ---------------- Init ---------------- */
  async function init() {
    bindEvents();
    const boot = await call("bootstrap");
    state.config = boot.config;
    state.districts = boot.districts;
    state.surahs = boot.surahs;
    state.reciters = boot.reciters;
    state.translations = boot.translations;
    state.duas = boot.duas;
    state.hadiths = boot.hadiths;
    state.favorites = boot.favorites;
    state.tasbih = boot.tasbih;
    state.todayPrayer = boot.prayer_today;
    state.viewedPrayer = boot.prayer_today;
    state.trackerSummary = boot.tracker_summary;
    state.trackerDayData = boot.tracker_summary.today || {};

    applyTypography();
    populateStaticDropdowns();
    renderDashboard();
    renderPrayersView();
    renderSurahGrid();
    renderContentView();
    renderTasbih();
    renderSettings();
    applyAudioState(boot.audio_state);
  }

  window.addEventListener("DOMContentLoaded", init);
})();
