/** SkyPass PWA — offline-first 3G mobile pass predictor. */

import { SATELLITES, type SatelliteSpec } from "./lib/catalog";
import { CITIES, resolveCity, type City } from "./lib/cities";
import { PassPredictor, type PassRecord } from "./lib/predictor";
import { getTLE, tleAgeLabel } from "./lib/tle";
import { exportPassesIcs, downloadIcs } from "./lib/ics";
import { fetchCloudCover } from "./lib/weather";

interface Observer {
  lat: number;
  lon: number;
  tz: string;
  label: string;
}

const DEFAULT_OBSERVER: Observer = {
  lat: 6.5244,
  lon: 3.3792,
  tz: "Africa/Lagos",
  label: "Lagos, Nigeria",
};

const state: { observer: Observer; satQuery: string; days: number; showAll: boolean } = {
  observer: { ...DEFAULT_OBSERVER },
  satQuery: "all",
  days: 7,
  showAll: false,
};

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const resultsEl = $<HTMLElement>("results");
const cityInput = $<HTMLInputElement>("city-input");
const cityList = $<HTMLDataListElement>("city-list");
const gpsBtn = $<HTMLButtonElement>("gps-btn");
const satSelect = $<HTMLSelectElement>("sat-select");
const daysSelect = $<HTMLSelectElement>("days-select");
const showAllBox = $<HTMLInputElement>("show-all");
const tleStatus = $<HTMLSpanElement>("tle-status");
const refreshBtn = $<HTMLButtonElement>("refresh-tle");

// ---- Init ----
function init() {
  for (const c of CITIES) {
    const opt = document.createElement("option");
    opt.value = `${c.name}, ${c.country}`;
    cityList.appendChild(opt);
  }
  cityInput.value = "Lagos, Nigeria";

  const allOpt = document.createElement("option");
  allOpt.value = "all";
  allOpt.textContent = "All Bright";
  satSelect.appendChild(allOpt);
  for (const s of SATELLITES) {
    const opt = document.createElement("option");
    opt.value = s.key;
    opt.textContent = s.name;
    satSelect.appendChild(opt);
  }
  satSelect.value = "all";

  restoreState();
  wireEvents();
  wireChrome();
  updateStatusPill();
  void computeAndRender();

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("./sw.js").catch(() => {});
  }
  window.addEventListener("online", () => updateStatusPill());
  window.addEventListener("offline", () => updateStatusPill());
}

const SUN_SVG = '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';
const MOON_SVG = '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>';

function wireChrome() {
  const themeBtn = document.getElementById("theme-btn") as HTMLButtonElement;
  const menu = document.getElementById("universe-menu") as HTMLElement;
  const menuBtn = document.getElementById("universe-btn") as HTMLButtonElement;

  const paintTheme = () => {
    themeBtn.innerHTML = document.documentElement.dataset.theme === "light" ? MOON_SVG : SUN_SVG;
  };
  paintTheme();
  themeBtn.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("cg-theme", next); } catch { /* ignore */ }
    paintTheme();
  });

  menuBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    menu.classList.toggle("open");
    menuBtn.setAttribute("aria-expanded", String(menu.classList.contains("open")));
  });
  document.addEventListener("click", (e) => {
    if (!menu.contains(e.target as Node)) menu.classList.remove("open");
  });
}

function restoreState() {
  try {
    const raw = localStorage.getItem("skypass_state");
    if (!raw) return;
    const saved = JSON.parse(raw);
    if (saved.observer) {
      state.observer = saved.observer;
      cityInput.value = saved.observer.label;
    }
    if (saved.satQuery) { state.satQuery = saved.satQuery; satSelect.value = saved.satQuery; }
    if (saved.days) { state.days = saved.days; daysSelect.value = String(saved.days); }
    if (saved.showAll) { state.showAll = true; showAllBox.checked = true; }
  } catch { /* ignore */ }
}

function persistState() {
  try {
    localStorage.setItem("skypass_state", JSON.stringify(state));
  } catch { /* ignore */ }
}

function wireEvents() {
  cityInput.addEventListener("change", () => {
    try {
      const city: City = resolveCity(cityInput.value.split(",")[0]);
      state.observer = { lat: city.lat, lon: city.lon, tz: city.tz, label: `${city.name}, ${city.country}` };
    } catch {
      const exact = CITIES.find(
        (c) => `${c.name}, ${c.country}`.toLowerCase() === cityInput.value.trim().toLowerCase()
      );
      if (exact) {
        state.observer = { lat: exact.lat, lon: exact.lon, tz: exact.tz, label: `${exact.name}, ${exact.country}` };
      } else {
        cityInput.value = state.observer.label;
        return;
      }
    }
    persistState();
    void computeAndRender();
  });

  gpsBtn.addEventListener("click", () => {
    if (!navigator.geolocation) return;
    gpsBtn.textContent = "Locating...";
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        state.observer = {
          lat: pos.coords.latitude,
          lon: pos.coords.longitude,
          tz: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
          label: `${pos.coords.latitude.toFixed(3)}, ${pos.coords.longitude.toFixed(3)}`,
        };
        cityInput.value = state.observer.label;
        gpsBtn.textContent = "Use GPS";
        persistState();
        void computeAndRender();
      },
      () => { gpsBtn.textContent = "Use GPS"; },
      { timeout: 10000, maximumAge: 60000 }
    );
  });

  satSelect.addEventListener("change", () => { state.satQuery = satSelect.value; persistState(); void computeAndRender(); });
  daysSelect.addEventListener("change", () => { state.days = parseInt(daysSelect.value, 10); persistState(); void computeAndRender(); });
  showAllBox.addEventListener("change", () => { state.showAll = showAllBox.checked; persistState(); void computeAndRender(); });
  refreshBtn.addEventListener("click", () => void computeAndRender(true));
}

function updateStatusPill(age?: string) {
  const online = navigator.onLine !== false;
  tleStatus.className = `pill ${online ? "online" : "offline"}`;
  tleStatus.textContent = `${online ? "Online" : "Offline"} · ${age ?? "TLE"}`;
}

// ---- Compute ----
let computing = false;
async function computeAndRender(forceRefresh = false) {
  if (computing) return;
  computing = true;
  resultsEl.innerHTML = `<p class="loading">Propagating orbits...</p>`;

  const specs: SatelliteSpec[] =
    state.satQuery === "all"
      ? SATELLITES
      : SATELLITES.filter((s) => s.key === state.satQuery);

  const passes: PassRecord[] = [];
  let worstSource = "network";
  let oldestFetch = Date.now();
  try {
    const statuses = await Promise.all(
      specs.map((s) => getTLE(s.noradId, s.url, forceRefresh))
    );
    livePredictors.clear();
    statuses.forEach((st) => {
      if (st.source === "bundled") worstSource = "bundled";
      else if (st.source === "cache" && worstSource !== "bundled") worstSource = "cache";
      if (st.fetchedAt && st.fetchedAt < oldestFetch) oldestFetch = st.fetchedAt;
      const predictor = new PassPredictor(st.tle.line1, st.tle.line2, st.tle.name);
      livePredictors.set(st.tle.name, predictor);
      passes.push(
        ...predictor.computePasses({
          lat: state.observer.lat,
          lon: state.observer.lon,
          days: state.days,
          filterVisibleOnly: !state.showAll,
        })
      );
    });
  } catch (err) {
    resultsEl.innerHTML = `<p class="empty">Could not load orbital data: ${err}</p>`;
    computing = false;
    return;
  }

  updateStatusPill(tleAgeLabel(oldestFetch === Date.now() ? 0 : oldestFetch, worstSource));
  passes.sort((a, b) => a.riseTime.getTime() - b.riseTime.getTime());
  renderPasses(passes);

  // Optional weather annotation (only for visible passes, only when online)
  if (navigator.onLine !== false) {
    const visible = passes.filter((p) => p.isVisible);
    const cover = await fetchCloudCover(
      state.observer.lat,
      state.observer.lon,
      visible.map((p) => p.culminateTime)
    );
    if (cover.size) {
      for (const p of visible) {
        const v = cover.get(p.culminateTime.getTime());
        const el = document.querySelector(`[data-cloud="${p.riseTime.getTime()}"]`);
        if (el && v != null) {
          el.textContent = `Cloud ${v}%`;
          el.classList.remove("dim");
        }
      }
    }
  }
  computing = false;
}

// ---- Render ----
function fmtLocal(d: Date, tz: string): string {
  try {
    return new Intl.DateTimeFormat(undefined, {
      weekday: "short", month: "short", day: "numeric",
      hour: "2-digit", minute: "2-digit", hour12: false,
      timeZone: tz, timeZoneName: "short",
    }).format(d);
  } catch {
    return d.toISOString().slice(0, 16).replace("T", " ") + " UTC";
  }
}

function fmtClock(d: Date, tz: string): string {
  try {
    return new Intl.DateTimeFormat(undefined, {
      hour: "2-digit", minute: "2-digit", hour12: false, timeZone: tz,
    }).format(d);
  } catch {
    return d.toISOString().slice(11, 16);
  }
}

function countdown(to: Date): string {
  const ms = to.getTime() - Date.now();
  if (ms < 0) return "now";
  const h = Math.floor(ms / 3600000);
  const m = Math.floor((ms % 3600000) / 60000);
  if (h >= 24) return `in ${Math.floor(h / 24)}d ${h % 24}h`;
  if (h > 0) return `in ${h}h ${m}m`;
  return `in ${m}m`;
}

function skyArcSvg(p: PassRecord, predictor: PassPredictor, observerGd: { longitude: number; latitude: number; height: number }): string {
  const R = 50;
  const proj = (alt: number, az: number): [number, number] => {
    const r = ((90 - alt) / 90) * R;
    const a = (az * Math.PI) / 180;
    return [r * Math.sin(a), -r * Math.cos(a)];
  };

  const pts: string[] = [];
  const t0 = p.riseTime.getTime();
  const t1 = p.setTime.getTime();
  const N = 24;
  for (let i = 0; i <= N; i++) {
    const t = new Date(t0 + ((t1 - t0) * i) / N);
    const { alt, az } = predictor.altAzAt(t, observerGd);
    const [x, y] = proj(Math.max(0, alt), az);
    pts.push(`${x.toFixed(1)},${y.toFixed(1)}`);
  }
  const [rx, ry] = proj(0, p.riseAzimuth);
  const [sx, sy] = proj(0, p.setAzimuth);
  const [cx, cy] = proj(p.maxAltitude, p.culminateAzimuth);

  return `<svg viewBox="-58 -58 116 116" role="img" aria-label="Sky arc: rises ${p.riseCompass}, peaks ${p.culminateCompass} at ${Math.round(p.maxAltitude)} degrees, sets ${p.setCompass}">
  <circle cx="0" cy="0" r="${R}" fill="none" stroke="#1c2740" stroke-width="1.2"/>
  <circle cx="0" cy="0" r="${(R * 2) / 3}" fill="none" stroke="#162036" stroke-width="0.8"/>
  <circle cx="0" cy="0" r="${R / 3}" fill="none" stroke="#162036" stroke-width="0.8"/>
  <circle cx="0" cy="0" r="1.6" fill="#7c8aa5"/>
  <text x="0" y="${-R - 3}" text-anchor="middle" fill="#7c8aa5" font-size="7" font-family="monospace">N</text>
  <text x="${R + 4}" y="2.5" text-anchor="middle" fill="#7c8aa5" font-size="7" font-family="monospace">E</text>
  <text x="0" y="${R + 8}" text-anchor="middle" fill="#7c8aa5" font-size="7" font-family="monospace">S</text>
  <text x="${-R - 4}" y="2.5" text-anchor="middle" fill="#7c8aa5" font-size="7" font-family="monospace">W</text>
  <polyline points="${pts.join(" ")}" fill="none" stroke="#00d97c" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"/>
  <circle cx="${rx.toFixed(1)}" cy="${ry.toFixed(1)}" r="2.4" fill="#00d97c"/>
  <circle cx="${sx.toFixed(1)}" cy="${sy.toFixed(1)}" r="2.4" fill="#7c8aa5"/>
  <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="2.8" fill="none" stroke="#e6edf7" stroke-width="1.2"/>
</svg>`;
}

// Predictors used in the latest compute pass — reused for sky-arc rendering
const livePredictors = new Map<string, PassPredictor>();

function renderPasses(passes: PassRecord[]) {
  const tz = state.observer.tz;
  if (!passes.length) {
    resultsEl.innerHTML = `<p class="empty">No ${state.showAll ? "" : "visible "}passes in the next ${state.days} days over ${state.observer.label}. Try a longer window or another satellite.</p>`;
    return;
  }

  resultsEl.innerHTML = "";
  for (const p of passes) {
    const card = document.createElement("article");
    card.className = "card";

    const statusBadge = p.isVisible
      ? `<span class="badge ${p.quality.toLowerCase()}">${p.quality}</span>`
      : `<span class="badge dim">${p.sunAltitudeCulmination > -6 ? "Daylight" : !p.isSunlit ? "Eclipsed" : "Low"}</span>`;

    card.innerHTML = `
      <div class="card-head">
        <div>
          <div class="card-sat">${escapeHtml(p.satelliteName)}</div>
          <div class="card-time">${fmtLocal(p.culminateTime, tz)}</div>
        </div>
        <span class="card-count">${countdown(p.riseTime)}</span>
      </div>
      <div class="badges">
        ${statusBadge}
        <span class="badge">Max ${Math.round(p.maxAltitude)}°</span>
        <span class="badge dim" data-cloud="${p.riseTime.getTime()}">Cloud --</span>
      </div>
      <div class="skyrow">
        <div class="sky-arc">${skyArcSvg(p, livePredictors.get(p.satelliteName)!, {
          longitude: (state.observer.lon * Math.PI) / 180,
          latitude: (state.observer.lat * Math.PI) / 180,
          height: 0,
        })}</div>
        <div class="legs">
          <div class="leg"><span class="k">Rise ${fmtClock(p.riseTime, tz)}</span><span class="v">${p.riseCompass} ${Math.round(p.riseAzimuth)}°</span></div>
          <div class="leg"><span class="k">Peak</span><span class="v">${p.culminateCompass} ${Math.round(p.maxAltitude)}° alt</span></div>
          <div class="leg"><span class="k">Set ${fmtClock(p.setTime, tz)}</span><span class="v">${p.setCompass} ${Math.round(p.setAzimuth)}°</span></div>
          <div class="leg"><span class="k">Duration</span><span class="v">${Math.floor(p.durationSeconds / 60)}m ${String(Math.round(p.durationSeconds) % 60).padStart(2, "0")}s</span></div>
        </div>
      </div>
      <div class="card-actions">
        <button class="btn" data-ics>Add to Calendar</button>
        <button class="btn-ghost" data-share>Share</button>
      </div>`;

    card.querySelector("[data-ics]")?.addEventListener("click", async () => {
      const ics = await exportPassesIcs([p], state.observer.label, tz, 10);
      downloadIcs(ics, `skypass-${p.satelliteName.replace(/\W+/g, "-").toLowerCase()}-${p.riseTime.toISOString().slice(0, 10)}.ics`);
    });

    card.querySelector("[data-share]")?.addEventListener("click", async () => {
      const text =
        `${p.satelliteName} visible pass over ${state.observer.label}: ` +
        `${fmtLocal(p.culminateTime, tz)}, rises ${p.riseCompass}, peaks ${Math.round(p.maxAltitude)}° ${p.culminateCompass}, sets ${p.setCompass} — via SkyPass`;
      try {
        if (navigator.share) await navigator.share({ title: "SkyPass", text });
        else {
          await navigator.clipboard.writeText(text);
          const btn = card.querySelector("[data-share]") as HTMLButtonElement;
          btn.textContent = "Copied";
          setTimeout(() => (btn.textContent = "Share"), 1500);
        }
      } catch { /* user cancelled */ }
    });

    resultsEl.appendChild(card);
  }
}

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]!));
}

init();
