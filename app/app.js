/* ApartmentHunter Cockpit – Frontend (Vanilla JS, keine Abhängigkeiten) */
"use strict";

const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const STATUS = {
  neu: { label: "neu", chip: "neu", farbe: "#0f8a7e" },
  beworben: { label: "angefragt", chip: "info", farbe: "#2b7fff" },
  besichtigung: { label: "Besichtigung", chip: "warn", farbe: "#d98a00" },
  zugesagt: { label: "zugesagt", chip: "ok", farbe: "#12a26b" },
  abgesagt: { label: "abgesagt", chip: "bad", farbe: "#e0445a" },
  aussortiert: { label: "aussortiert", chip: "", farbe: "#a3a7bd" },
};
const QUELLE_LABEL = { vlw_eg: "VLW eG", bgl: "BGL", lwb: "LWB", immowelt: "Immowelt", kleinanzeigen: "Kleinanzeigen" };
const ICON = {
  mail: '<svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/></svg>',
  ext: '<svg viewBox="0 0 24 24"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>',
  refresh: '<svg viewBox="0 0 24 24"><path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/></svg>',
  plus: '<svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg>',
  upload: '<svg viewBox="0 0 24 24"><path d="M12 16V4M7 9l5-5 5 5M4 20h16"/></svg>',
  trash: '<svg viewBox="0 0 24 24"><path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14"/></svg>',
  doc: '<svg viewBox="0 0 24 24"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/></svg>',
  home: '<svg viewBox="0 0 24 24"><path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/></svg>',
  send: '<svg viewBox="0 0 24 24"><path d="M22 2L11 13M22 2l-7 20-4-9-9-4z"/></svg>',
  cal: '<svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>',
  search: '<svg viewBox="0 0 24 24"><circle cx="10.5" cy="10.5" r="6"/><path d="M15 15l5 5"/></svg>',
  save: '<svg viewBox="0 0 24 24"><path d="M5 3h11l3 3v15H5z"/><path d="M8 3v6h8M8 21v-7h8v7"/></svg>',
};

const state = { lauf: null, listings: [], filter: { q: "", status: "aktiv", quelle: "" }, sort: { feld: "score", ab: true }, pollTimer: null };

/* ---------- API ---------- */
async function api(pfad, daten) {
  const opt = daten === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-ApartmentHunter": "1" },
    body: JSON.stringify(daten),
  };
  const res = await fetch(pfad, opt);
  const json = await res.json().catch(() => ({}));
  if (!res.ok || json.ok === false) throw new Error(json.fehler || `Fehler ${res.status}`);
  return json;
}
function toast(text, fehler = false) {
  const el = document.createElement("div");
  el.className = "toast" + (fehler ? " fehler" : "");
  el.textContent = text;
  $("#toasts").append(el);
  setTimeout(() => el.remove(), fehler ? 7000 : 3500);
}
async function sicher(fn, erfolg) {
  try { const r = await fn(); if (erfolg) toast(erfolg); return r; }
  catch (e) { toast(e.message, true); return null; }
}
function dateiLesen(datei) {
  return new Promise((ok, fehler) => {
    const r = new FileReader();
    r.onload = () => ok(r.result);
    r.onerror = () => fehler(new Error("Datei konnte nicht gelesen werden"));
    r.readAsDataURL(datei);
  });
}

/* ---------- Hilfen ---------- */
const euro = (n) => n == null ? "–" : `${Math.round(n).toLocaleString("de-DE")} €`;
function fmtDatum(iso, mitZeit = true) {
  if (!iso) return "–";
  const d = new Date(iso);
  if (isNaN(d)) return esc(iso);
  return d.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric" }) +
    (mitZeit && String(iso).length > 10 ? ", " + d.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }) + " Uhr" : "");
}
const safeUrl = (u) => /^https?:\/\//i.test(u || "") ? esc(u) : "#";
const scoreKlasse = (n) => n >= 70 ? "hoch" : n >= 50 ? "mittel" : "niedrig";
const chipStatus = (s) => `<span class="chip ${STATUS[s]?.chip ?? ""}">${esc(STATUS[s]?.label ?? s)}</span>`;
function setHeader(titel, sub, aktionen = "") {
  $("#view-title").textContent = titel;
  $("#view-sub").textContent = sub;
  $("#topbar-actions").innerHTML = aktionen;
}
function datumBox(iso, kal = false) {
  const d = new Date(iso);
  return `<div class="datum-box${kal ? " kal" : ""}"><b>${d.getDate()}</b><span>${d.toLocaleDateString("de-DE", { month: "short" })}</span></div>`;
}
function dialog(html, init) {
  const d = $("#dialog");
  d.innerHTML = html;
  $$("[data-schliessen]", d).forEach((b) => b.addEventListener("click", () => d.close()));
  init?.(d);
  d.showModal();
}

/* ---------- Suchlauf & Sidebar ---------- */
async function ladeStatus() {
  state.lauf = await api("/api/status");
  const dot = $("#lauf-dot");
  dot.className = "dot " + (state.lauf.laeuft ? "run" : "ok");
  $("#lauf-text").textContent = state.lauf.laeuft ? "Suche läuft …"
    : `Letzter Lauf: ${state.lauf.letzter ? fmtDatum(state.lauf.letzter.zeit) : "–"}`;
  $$("[data-suchlauf]").forEach((b) => (b.disabled = state.lauf.laeuft));
}
async function ladeBadges() {
  const u = await api("/api/uebersicht");
  $("#badge-neu").textContent = u.status.neu || "";
  $("#badge-termine").textContent = u.termine_kommend.length || "";
  return u;
}
async function starteSuchlauf() {
  const r = await sicher(() => api("/api/suchlauf", {}), "Suchlauf gestartet – das dauert ein paar Minuten");
  if (r) beobachteLauf();
}
function beobachteLauf() {
  clearInterval(state.pollTimer);
  ladeStatus();
  state.pollTimer = setInterval(async () => {
    await ladeStatus();
    const log = $("#lauf-log");
    if (log) { log.textContent = state.lauf.log || "…"; log.scrollTop = log.scrollHeight; }
    if (!state.lauf.laeuft) {
      clearInterval(state.pollTimer);
      const l = state.lauf.letzter;
      if (state.lauf.exitcode === 0 && l) {
        toast(`Suchlauf fertig: ${l.neue_treffer} neue Wohnungen` + (l.fehler.length ? ` · ${l.fehler.length} Fehler` : ""), l.fehler.length > 0);
      } else {
        toast("Suchlauf abgebrochen – Details im Protokoll unter „Wohnungen finden“", true);
      }
      await ladeBadges();
      route();
    }
  }, 2000);
}

/* ---------- Router ---------- */
const VIEWS = { dashboard: renderDashboard, finden: renderFinden, ergebnisse: renderErgebnisse, followup: renderFollowup, verlauf: renderVerlauf, profil: renderProfil };
function route() {
  const name = (location.hash || "#dashboard").slice(1).split("?")[0];
  const view = VIEWS[name] ? name : "dashboard";
  $$("#nav a").forEach((a) => a.classList.toggle("active", a.dataset.view === view));
  $("#sidebar").classList.remove("offen");
  VIEWS[view]();
}

/* ================================================================
   DASHBOARD
   ================================================================ */
async function renderDashboard() {
  const u = await ladeBadges();
  const name = u.profil.vorname;
  const stunde = new Date().getHours();
  const gruss = stunde < 11 ? "Guten Morgen" : stunde < 18 ? "Hallo" : "Guten Abend";
  const l = u.lauf.letzter;
  setHeader("Dashboard", l ? `Stand des letzten Suchlaufs: ${fmtDatum(l.zeit)}` : "Noch kein Suchlauf im Cockpit gestartet");

  const statusSumme = Object.values(u.status).reduce((a, b) => a + b, 0) || 1;
  const balken = Object.entries(STATUS).map(([k, s]) =>
    u.status[k] ? `<span style="width:${(u.status[k] / statusSumme) * 100}%;background:${s.farbe}" title="${esc(s.label)}"></span>` : "").join("");
  const legende = Object.entries(STATUS).map(([k, s]) =>
    `<div><span class="dot" style="background:${s.farbe}"></span>${esc(s.label)}<b>${u.status[k] || 0}</b></div>`).join("");

  const termine = [
    ...u.termine_kommend.map((t) => ({ start: t.start, titel: t.titel, ort: t.adresse, kal: false })),
    ...u.kalender_kommend.filter((e) => !u.termine_kommend.some((t) => t.titel === e.titel && t.start === e.start))
      .map((e) => ({ start: e.start, titel: e.titel, ort: e.ort, kal: true })),
  ].sort((a, b) => a.start.localeCompare(b.start)).slice(0, 6);

  $("#view").innerHTML = `
    <div class="card hero">
      <div>
        <h2>${gruss}${name ? ", " + esc(name) : ""}!</h2>
        <p>${u.status.neu ? `${u.status.neu} neue Wohnungen warten auf dich.` : "Aktuell keine neuen Wohnungen – starte einen Suchlauf."}${name ? "" : " Trag deinen Vornamen unter „Profil & Unterlagen“ ein."}</p>
      </div>
      <div class="hero-actions">
        <button class="btn" data-suchlauf ${u.lauf.laeuft ? "disabled" : ""}>${ICON.refresh}${u.lauf.laeuft ? "Suche läuft …" : "Wohnungssuche starten"}</button>
        <a class="btn btn-ghost-light" href="#ergebnisse">${ICON.home}Ergebnisse ansehen</a>
      </div>
    </div>
    <div class="kpis">
      <div class="card kpi"><div class="kpi-icon">${ICON.home}</div><div><div class="kpi-zahl">${u.status.neu || 0}</div><div class="kpi-label">neue Wohnungen</div></div></div>
      <div class="card kpi"><div class="kpi-icon info">${ICON.send}</div><div><div class="kpi-zahl">${u.anfragen}</div><div class="kpi-label">abgeschickte Anfragen</div></div></div>
      <div class="card kpi"><div class="kpi-icon warn">${ICON.cal}</div><div><div class="kpi-zahl">${u.besichtigungen_kommend}</div><div class="kpi-label">bevorstehende Besichtigungen</div></div></div>
    </div>
    <div class="grid grid-2">
      <div class="card">
        <div class="card-head"><h2>Top neue Wohnungen</h2><span class="spacer"></span><a href="#ergebnisse" class="small">Alle ansehen</a></div>
        <div class="liste">${u.top.length ? u.top.map(zeileWohnung).join("") : '<div class="leer">Keine neuen Wohnungen.</div>'}</div>
      </div>
      <div class="grid">
        <div class="card">
          <div class="card-head"><h2>Übersicht nach Status</h2></div>
          <div class="balken">${balken}</div>
          <div class="legende">${legende}</div>
        </div>
        <div class="card">
          <div class="card-head"><h2>Nächste Termine</h2><span class="spacer"></span><a href="#followup" class="small">Follow-up</a></div>
          <div class="liste">${termine.length ? termine.map((t) => `
            <div class="termin">${datumBox(t.start, t.kal)}<div class="zeile-main"><div class="zeile-titel">${esc(t.titel)}</div>
            <div class="zeile-meta">${fmtDatum(t.start)}${t.ort ? " · " + esc(t.ort) : ""}${t.kal ? ' · <span class="chip info">Kalender</span>' : ""}</div></div></div>`).join("")
            : '<div class="leer">Keine anstehenden Termine.</div>'}</div>
        </div>
      </div>
    </div>`;
}
function zeileWohnung(w) {
  return `<div class="zeile">
    <span class="score-mini ${scoreKlasse(w.score ?? 0)}">${w.score != null ? Math.round(w.score) : "–"}</span>
    <div class="zeile-main"><div class="zeile-titel">${esc(w.title)}</div>
    <div class="zeile-meta">${esc(w.stadtteil || "–")} · ${euro(w.warmmiete)} warm${w.zimmer ? ` · ${String(w.zimmer).replace(".", ",")} Zi.` : ""}${w.groesse_m2 ? ` · ${Math.round(w.groesse_m2)} m²` : ""} · ${esc(QUELLE_LABEL[w.source] || w.source)}</div></div>
    <button class="btn btn-sm" data-mail="${w.id}" title="Anfrage in Apple Mail">${ICON.mail}Anfrage</button>
    <a class="icon-btn" href="${safeUrl(w.link)}" target="_blank" rel="noopener" title="Inserat öffnen">${ICON.ext}</a>
  </div>`;
}

/* ================================================================
   WOHNUNGEN FINDEN
   ================================================================ */
async function renderFinden() {
  setHeader("Wohnungen finden", "Datenquellen, Sucheinstellungen und Suchlauf");
  const [s] = await Promise.all([api("/api/suche"), ladeStatus()]);
  const e = s.einstellungen;
  const v = (x) => x == null ? "" : String(x).replace(".", ",");
  const quellenHinweis = { kleinanzeigen: "Funktioniert momentan noch nicht (Mail-Format unbestätigt)", immowelt: "Nur Trefferliste – Detailseiten gesperrt" };
  $("#view").innerHTML = `
    <div class="einst-grid">
      <div class="einst-spalte">
        <div class="card">
          <div class="card-head"><h2>Sucheinstellungen</h2></div>
          <form id="such-form" class="form-grid">
            <label class="feld">Stadt <span class="small muted">(nur Leipzig)</span><input name="stadt" value="${esc(e.stadt)}" readonly title="Die Suche ist aktuell auf Leipzig beschränkt"></label>
            <label class="feld">PLZ (mehrere mit Komma)<input name="plz" value="${esc(e.plz.join(", "))}" placeholder="z. B. 04277, 04229"></label>
            <div class="feld voll">Anzahl Zimmer<div class="von-bis"><input name="zimmer_min" inputmode="decimal" placeholder="von" value="${v(e.zimmer_min)}"><span>–</span><input name="zimmer_max" inputmode="decimal" placeholder="bis" value="${v(e.zimmer_max)}"></div></div>
            <div class="feld">Kaltmiete (€)<div class="von-bis"><input name="kalt_min" inputmode="decimal" placeholder="von" value="${v(e.kalt_min)}"><span>–</span><input name="kalt_max" inputmode="decimal" placeholder="bis" value="${v(e.kalt_max)}"></div></div>
            <div class="feld">Warmmiete (€)<div class="von-bis"><input name="warm_min" inputmode="decimal" placeholder="von" value="${v(e.warm_min)}"><span>–</span><input name="warm_max" inputmode="decimal" placeholder="bis" value="${v(e.warm_max)}"></div></div>
            <label class="feld">Verfügbar spätestens ab<input type="date" name="verfuegbar_ab" value="${esc(e.verfuegbar_ab)}"></label>
            <label class="feld">WBS erforderlich
              <select name="wbs">
                <option value="egal" ${e.wbs === "egal" ? "selected" : ""}>egal – alle Wohnungen</option>
                <option value="ja" ${e.wbs === "ja" ? "selected" : ""}>ja – nur WBS-Wohnungen</option>
                <option value="nein" ${e.wbs === "nein" ? "selected" : ""}>nein – keine WBS-Wohnungen</option>
              </select></label>
            <div class="feld voll">Ortsteile <span class="small">(keine Auswahl = alle)</span>
              <div class="filterbar" style="margin:4px 0 0"><input type="search" id="ot-suche" placeholder="Ortsteil filtern …"><button type="button" class="btn btn-sm" id="ot-keine">Auswahl leeren</button></div>
              <div class="ortsteile" id="ortsteile">${s.ortsteile.map((o) => `<label><input type="checkbox" name="ortsteil" value="${esc(o)}" ${e.ortsteile.includes(o) ? "checked" : ""}>${esc(o)}</label>`).join("")}</div>
            </div>
          </form>
          <p class="small muted">Die Verfügbarkeit liefern die Quellen bisher nicht mit – der Filter greift nur bei Inseraten mit Datum. Inserate ohne Angabe (z. B. ohne Zimmerzahl) werden nie aussortiert.</p>
        </div>
      </div>
      <div class="einst-spalte sticky">
        <div class="card">
          <div class="card-head"><h2>Datenquellen</h2></div>
          <div class="quellen">${Object.entries(s.quellen).map(([k, label]) => `
            <div class="schalter-zeile"><div class="zeile-main"><b>${esc(label)}</b><span class="small muted">${esc(quellenHinweis[k] || "aktiv durchsucht")}</span></div>
            <label class="schalter"><input type="checkbox" form="such-form" name="quelle" value="${k}" ${e.quellen[k] ? "checked" : ""}><span></span></label></div>`).join("")}</div>
        </div>
        <div class="card">
          <div class="card-head"><h2>Suchlauf</h2><span class="spacer"></span><span class="lauf-info"><span class="dot ${state.lauf.laeuft ? "run" : "ok"}"></span>${state.lauf.laeuft ? "läuft" : "bereit"}</span></div>
          <div class="knopf-reihe" style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn btn-primary" id="speichern-starten" ${state.lauf.laeuft ? "disabled" : ""}>${ICON.search}Speichern &amp; suchen</button>
            <button class="btn" id="nur-speichern">${ICON.save}Nur speichern</button>
          </div>
          <p class="small muted">Gespeicherte Einstellungen gelten ab dem nächsten Suchlauf und sortieren unpassende Inserate aus.</p>
          <div class="log" id="lauf-log">${esc(state.lauf.log || "Noch kein Protokoll.")}</div>
        </div>
      </div>
    </div>`;
  $("#lauf-log").scrollTop = 1e9;
  $("#ot-suche").addEventListener("input", (ev) => {
    const q = ev.target.value.toLowerCase();
    $$("#ortsteile label").forEach((l) => (l.style.display = l.textContent.toLowerCase().includes(q) ? "" : "none"));
  });
  $("#ot-keine").addEventListener("click", () => $$("#ortsteile input").forEach((i) => (i.checked = false)));
  const sammeln = () => {
    const f = $("#such-form");
    const zahl = (n) => f.elements[n].value.trim().replace(",", ".");
    return {
      stadt: f.elements.stadt.value, plz: f.elements.plz.value,
      zimmer_min: zahl("zimmer_min"), zimmer_max: zahl("zimmer_max"), kalt_min: zahl("kalt_min"), kalt_max: zahl("kalt_max"),
      warm_min: zahl("warm_min"), warm_max: zahl("warm_max"), verfuegbar_ab: f.elements.verfuegbar_ab.value, wbs: f.elements.wbs.value,
      ortsteile: $$("#ortsteile input:checked").map((i) => i.value),
      quellen: Object.fromEntries($$('input[name="quelle"]').map((i) => [i.value, i.checked])),
    };
  };
  $("#nur-speichern").addEventListener("click", () => sicher(() => api("/api/suche", sammeln()), "Sucheinstellungen gespeichert"));
  $("#speichern-starten").addEventListener("click", async () => {
    if (await sicher(() => api("/api/suche", sammeln()))) await starteSuchlauf();
  });
  if (state.lauf.laeuft) beobachteLauf();
}

/* ================================================================
   SUCHERGEBNISSE
   ================================================================ */
async function renderErgebnisse() {
  setHeader("Suchergebnisse", "Alle gefundenen Wohnungen – Klick auf „Anfrage“ öffnet Apple Mail",
    `<button class="btn" data-suchlauf>${ICON.refresh}Neu suchen</button>`);
  const d = await api("/api/listings");
  state.listings = d.listings;
  const f = state.filter;
  $("#view").innerHTML = `
    <div class="filterbar">
      <input type="search" id="q" placeholder="Titel, Adresse oder Stadtteil …" value="${esc(f.q)}">
      <select id="f-status">
        <option value="aktiv">alle aktiven</option>
        ${Object.entries(STATUS).map(([k, s]) => `<option value="${k}" ${f.status === k ? "selected" : ""}>${esc(s.label)}</option>`).join("")}
        <option value="alle" ${f.status === "alle" ? "selected" : ""}>alle inkl. aussortiert</option>
      </select>
      <select id="f-quelle"><option value="">alle Quellen</option>${Object.entries(QUELLE_LABEL).map(([k, l]) => `<option value="${k}" ${f.quelle === k ? "selected" : ""}>${l}</option>`).join("")}</select>
      <span class="muted small" id="anzahl"></span>
    </div>
    <div class="tabelle-wrap"><table class="tabelle"><thead><tr>
      <th data-sort="id">Nr.</th><th data-sort="score">Score</th><th data-sort="title">Wohnung</th><th data-sort="stadtteil">Stadtteil</th>
      <th data-sort="warmmiete" class="zahl">Warm</th><th data-sort="kaltmiete" class="zahl">Kalt</th><th data-sort="zimmer" class="zahl">Zi.</th><th data-sort="groesse_m2" class="zahl">m²</th>
      <th data-sort="wbs_pflicht">WBS</th><th data-sort="source">Quelle</th><th data-sort="status">Status</th><th></th>
    </tr></thead><tbody id="tbody"></tbody></table></div>`;
  $("#q").addEventListener("input", (e) => { f.q = e.target.value; zeichneTabelle(); });
  $("#f-status").value = f.status;
  $("#f-status").addEventListener("change", (e) => { f.status = e.target.value; zeichneTabelle(); });
  $("#f-quelle").addEventListener("change", (e) => { f.quelle = e.target.value; zeichneTabelle(); });
  $$("th[data-sort]").forEach((th) => th.addEventListener("click", () => {
    const s = state.sort;
    s.ab = s.feld === th.dataset.sort ? !s.ab : th.dataset.sort === "score";
    s.feld = th.dataset.sort;
    zeichneTabelle();
  }));
  zeichneTabelle();
}
function zeichneTabelle() {
  const f = state.filter, s = state.sort;
  const q = f.q.toLowerCase();
  let rows = state.listings.filter((w) =>
    (f.status === "alle" || (f.status === "aktiv" ? w.status !== "aussortiert" : w.status === f.status)) &&
    (!f.quelle || w.source === f.quelle) &&
    (!q || `${w.title} ${w.address} ${w.stadtteil}`.toLowerCase().includes(q)));
  rows.sort((a, b) => {
    const x = a[s.feld], y = b[s.feld];
    const r = x == null ? 1 : y == null ? -1 : typeof x === "number" ? x - y : String(x).localeCompare(String(y), "de");
    return s.ab ? -r : r;
  });
  $("#anzahl").textContent = `${rows.length} Wohnungen`;
  $("#tbody").innerHTML = rows.length ? rows.map((w) => `
    <tr class="${w.status === "aussortiert" ? "aus" : ""}" title="${esc(w.score_details?.ausschlussgrund || "")}">
      <td>${w.id}</td>
      <td><span class="score-mini ${scoreKlasse(w.score ?? 0)}">${w.score != null ? Math.round(w.score) : "–"}</span></td>
      <td class="titel"><a href="${safeUrl(w.link)}" target="_blank" rel="noopener">${esc(w.title)}</a><div class="small muted">${esc(w.address || "")}</div></td>
      <td>${esc(w.stadtteil || "–")}</td>
      <td class="zahl">${euro(w.warmmiete)}</td><td class="zahl">${euro(w.kaltmiete)}</td>
      <td class="zahl">${w.zimmer ? String(w.zimmer).replace(".", ",") : "–"}</td><td class="zahl">${w.groesse_m2 ? Math.round(w.groesse_m2) : "–"}</td>
      <td>${w.wbs_pflicht ? '<span class="chip warn">WBS</span>' : "–"}</td>
      <td>${esc(QUELLE_LABEL[w.source] || w.source)}</td>
      <td><select data-status="${w.id}">${Object.entries(STATUS).map(([k, st]) => `<option value="${k}" ${w.status === k ? "selected" : ""}>${esc(st.label)}</option>`).join("")}</select></td>
      <td style="white-space:nowrap"><button class="btn btn-sm" data-mail="${w.id}">${ICON.mail}Anfrage</button>
        <button class="icon-btn" data-termin-fuer="${w.id}" title="Termin anlegen" style="display:inline-grid;width:30px;height:30px">${ICON.cal}</button></td>
    </tr>`).join("") : '<tr><td colspan="12" class="leer">Keine Wohnungen für diesen Filter.</td></tr>';
}
function mailDialog(id) {
  const w = state.listings.find((x) => x.id === id) || { id };
  dialog(`
    <div class="dialog-body">
      <h2>Anfrage per Apple Mail</h2>
      <p class="muted" style="margin:0">${esc(w.title || "")}</p>
      <label class="feld">Empfänger (optional – die Quellen liefern keine Mailadresse)<input id="m-an" type="email" placeholder="vermietung@…"></label>
      <label class="toggle"><input type="checkbox" id="m-beworben" checked>Status danach auf „angefragt“ setzen</label>
      <p class="small muted" style="margin:0">Der Text kommt aus deiner Mail-Vorlage im Profil. Apple Mail öffnet einen Entwurf – abschicken tust du selbst.</p>
    </div>
    <div class="dialog-foot"><button class="btn" data-schliessen>Abbrechen</button><button class="btn btn-primary" id="m-los">${ICON.mail}Apple Mail öffnen</button></div>`, (d) => {
    $("#m-los", d).addEventListener("click", async () => {
      const r = await sicher(() => api("/api/mail", { id, empfaenger: $("#m-an", d).value, als_beworben: $("#m-beworben", d).checked }), "Entwurf in Apple Mail geöffnet");
      if (r) { d.close(); route(); }
    });
  });
}

/* ================================================================
   FOLLOW-UP
   ================================================================ */
async function renderFollowup() {
  setHeader("Follow-up", "Termine, Kalender „Wohnungssuche“ und Import gesendeter Mails/Exposés",
    `<button class="btn" data-scan>${ICON.search}Postfach &amp; Ordner scannen</button><button class="btn" id="kal-sync">${ICON.refresh}Kalender aktualisieren</button><button class="btn btn-primary" id="neu-termin">${ICON.plus}Termin anlegen</button>`);
  const d = await api("/api/followup");
  state.followup = d;
  const n = new Date(), jetzt = new Date(n - n.getTimezoneOffset() * 6e4).toISOString().slice(0, 16);
  // Fristen ohne Uhrzeit (ganztags) sind bis zum Tagesende fällig, nicht nur bis 09:00.
  const istKommend = (t) => !t.erledigt && (t.start >= jetzt || (t.ganztags && t.start.slice(0, 10) === jetzt.slice(0, 10)));
  const kommend = d.termine.filter(istKommend);
  const vergangen = d.termine.filter((t) => !istKommend(t)).reverse();
  const k = d.kalender;
  const terminZeile = (t) => `
    <div class="termin ${t.erledigt ? "erledigt" : ""}">${datumBox(t.start)}
      <div class="zeile-main"><div class="zeile-titel">${esc(t.titel)}</div>
      <div class="zeile-meta">${fmtDatum(t.start, !t.ganztags)}${t.ganztags ? " (ganztags)" : ""} · <span class="chip">${esc(t.art)}</span>${t.adresse ? " · " + esc(t.adresse) : ""}${t.kontakt ? " · " + esc(t.kontakt) : ""}${t.telefon ? " · " + esc(t.telefon) : ""}${t.email ? ` · <a href="mailto:${esc(t.email)}">${esc(t.email)}</a>` : ""}${t.im_kalender ? ' · <span class="chip info">im Kalender</span>' : ""}${t.quelle_ref ? ' · <span class="chip">aus Scan</span>' : ""}</div>${t.notizen && t.quelle_ref ? `<div class="small muted">${esc(t.notizen.slice(0, 220))}</div>` : ""}</div>
      ${t.quelle_datei ? `<button class="icon-btn" data-oeffnen="${esc(t.quelle_datei)}" title="Importierte Datei öffnen">${ICON.doc}</button>` : ""}
      <button class="btn btn-sm" data-erledigt="${t.id}" data-wert="${t.erledigt ? 0 : 1}">${t.erledigt ? "wieder offen" : "erledigt"}</button>
      <button class="icon-btn" data-termin-loeschen="${t.id}" title="Aus der Liste entfernen (Kalender bleibt unverändert)">${ICON.trash}</button>
    </div>`;
  $("#view").innerHTML = `
    <div class="grid grid-2">
      <div class="grid">
        <div class="card">
          <div class="card-head"><h2>Mail oder Exposé importieren</h2></div>
          <label class="dropzone" id="drop">${ICON.upload}<span>PDF, PNG, JPG oder .eml hier ablegen oder klicken<br><span class="small">Adresse, Datum, Kontakt, Telefon und Wohnungsdetails werden ausgelesen</span></span>
            <input type="file" id="imp-datei" accept=".pdf,.png,.jpg,.jpeg,.heic,.eml,.txt" hidden></label>
        </div>
        <div class="card">
          <div class="card-head"><h2>Anstehende Termine</h2><span class="spacer"></span><span class="chip">${kommend.length}</span></div>
          <div class="liste">${kommend.length ? kommend.map(terminZeile).join("") : '<div class="leer">Keine anstehenden Termine.</div>'}</div>
        </div>
        ${vergangen.length ? `<div class="card"><div class="card-head"><h2>Vergangen / erledigt</h2></div><div class="liste">${vergangen.map(terminZeile).join("")}</div></div>` : ""}
      </div>
      <div class="card">
        <div class="card-head"><h2>Apple-Kalender „${esc(k.kalender)}“</h2></div>
        <p class="small muted" style="margin-top:-6px">${k.stand ? `Kopie vom ${fmtDatum(k.stand)} · 30 Tage zurück bis 4 Monate voraus` : "Noch nicht geladen – „Kalender aktualisieren“ klicken."}</p>
        ${k.vorhanden === false ? '<div class="hinweis info">Den Kalender gibt es noch nicht – er wird beim ersten Termin automatisch angelegt.</div>' : ""}
        <div class="liste">${k.events.length ? k.events.map((e) => `
          <div class="termin">${datumBox(e.start, true)}<div class="zeile-main"><div class="zeile-titel">${esc(e.titel)}</div>
          <div class="zeile-meta">${fmtDatum(e.start)}${e.ort ? " · " + esc(e.ort) : ""}</div>
          ${e.notizen ? `<div class="small muted" style="white-space:pre-line">${esc(e.notizen.slice(0, 240))}</div>` : ""}</div></div>`).join("")
          : k.stand ? '<div class="leer">Keine Termine im Zeitraum.</div>' : ""}</div>
      </div>
    </div>`;
  $$("[data-scan]").forEach((b) => b.addEventListener("click", () => starteScan(7)));
  $("#kal-sync").addEventListener("click", async (ev) => {
    ev.target.disabled = true;
    if (await sicher(() => api("/api/kalender/aktualisieren", {}), "Kalender-Kopie aktualisiert")) renderFollowup();
    else ev.target.disabled = false;
  });
  $("#neu-termin").addEventListener("click", () => terminDialog({}));
  const drop = $("#drop");
  const importieren = async (datei) => {
    if (!datei) return;
    drop.classList.add("aktiv");
    drop.querySelector("span").innerHTML = `<span class="spinner" style="display:inline-block;vertical-align:middle"></span> ${esc(datei.name)} wird ausgelesen …`;
    const r = await sicher(async () => api("/api/import", { name: datei.name, inhalt: await dateiLesen(datei) }));
    if (r) terminDialog(r); else renderFollowup();
  };
  $("#imp-datei").addEventListener("change", (e) => importieren(e.target.files[0]));
  drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("aktiv"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("aktiv"));
  drop.addEventListener("drop", (e) => { e.preventDefault(); importieren(e.dataTransfer.files[0]); });
}

async function terminDialog(imp) {
  if (!state.followup) state.followup = await api("/api/followup");
  const fu = state.followup;
  const f = imp.felder || {};
  const det = f.details || { Zimmer: "", "Wohnfläche m²": "", "Kaltmiete €": "", "Warmmiete €": "", "Kaution €": "" };
  const listingId = imp.listing?.id ?? imp.listing_id ?? "";
  const w = fu.wohnungen.find((x) => x.id === +listingId);
  const titelVorschlag = f.betreff || (w ? `Besichtigung: ${w.title}` : f.adresse ? `Besichtigung: ${f.adresse}` : "");
  const feld = (name, label, wert, typ = "text", voll = false) =>
    `<label class="feld ${voll ? "voll" : ""} ${wert ? "" : "feld-fehlt"}">${label}<input name="${name}" type="${typ}" value="${esc(wert || "")}"></label>`;
  dialog(`
    <div class="dialog-body">
      <h2>${imp.datei ? "Ausgelesene Angaben prüfen" : "Termin anlegen"}</h2>
      ${imp.datei ? '<p class="small muted" style="margin:0">Gelb markierte Felder wurden nicht gefunden – bitte nachtragen.</p>' : ""}
      <form id="t-form" class="form-grid">
        ${feld("titel", "Titel", titelVorschlag, "text", true)}
        ${feld("datum", "Datum", f.datum, "date")}
        ${feld("uhrzeit", "Uhrzeit", f.uhrzeit, "time")}
        <label class="feld">Art<select name="art">${fu.arten.map((a) => `<option ${a === "besichtigung" ? "selected" : ""}>${a}</option>`).join("")}</select></label>
        <label class="feld">Dauer (Min.)<input name="dauer_min" type="number" min="15" step="15" value="60"></label>
        ${feld("adresse", "Adresse", f.adresse || w?.address, "text", true)}
        ${feld("kontakt", "Ansprechpartner", f.kontakt)}
        ${feld("telefon", "Telefon", (f.telefone || [])[0])}
        ${feld("email", "E-Mail", (f.emails || [])[0], "email", true)}
        ${Object.entries(det).map(([k, v]) => feld("d_" + k, k, v)).join("")}
        <label class="feld voll">Wohnung zuordnen<select name="listing_id"><option value="">– keine –</option>${fu.wohnungen.map((x) => `<option value="${x.id}" ${x.id === +listingId ? "selected" : ""}>${x.id} · ${esc(x.title.slice(0, 70))}</option>`).join("")}</select></label>
        <label class="feld voll">Notizen<textarea name="notizen"></textarea></label>
        <label class="toggle voll"><input type="checkbox" name="kalender" checked>Auch im Apple-Kalender „Wohnungssuche“ eintragen</label>
      </form>
      ${imp.text ? `<details><summary class="small muted">Ausgelesener Text</summary><div class="extrakt-text">${esc(imp.text)}</div></details>` : ""}
    </div>
    <div class="dialog-foot"><button class="btn" data-schliessen>Abbrechen</button><button class="btn btn-primary" id="t-los">${ICON.cal}Termin speichern</button></div>`, (d) => {
    $$("input", d).forEach((i) => i.addEventListener("input", () => i.closest(".feld")?.classList.toggle("feld-fehlt", !i.value)));
    d.addEventListener("close", () => { if (location.hash === "#followup") renderFollowup(); }, { once: true });
    $("#t-los", d).addEventListener("click", async () => {
      const fm = $("#t-form", d).elements;
      if (!fm.datum.value || !fm.uhrzeit.value) return toast("Datum und Uhrzeit ausfüllen", true);
      const details = Object.fromEntries(Object.keys(det).map((k) => [k, fm["d_" + k].value]));
      const r = await sicher(() => api("/api/termin", {
        titel: fm.titel.value, start: `${fm.datum.value}T${fm.uhrzeit.value}`, art: fm.art.value, dauer_min: fm.dauer_min.value,
        adresse: fm.adresse.value, kontakt: fm.kontakt.value, telefon: fm.telefon.value, email: fm.email.value,
        details, notizen: fm.notizen.value, listing_id: fm.listing_id.value || null, kalender: fm.kalender.checked,
        quelle_datei: imp.datei || "",
      }), fm.kalender.checked ? "Termin gespeichert und im Kalender eingetragen" : "Termin gespeichert");
      if (r) { state.followup = null; d.close(); ladeBadges(); }
    });
  });
}


/* ================================================================
   VERLAUF (Gmail- und Ordner-Scan, Historie je Wohnung)
   ================================================================ */
const PHASE = {
  inserat: { label: "Inserat", chip: "" }, anfrage: { label: "Anfrage", chip: "info" },
  besichtigung: { label: "Besichtigung", chip: "warn" }, unterlagen: { label: "Unterlagen", chip: "neu" },
  absage: { label: "Absage", chip: "bad" }, sonstiges: { label: "Sonstiges", chip: "" },
};
const PHASEN_ABLAUF = ["inserat", "anfrage", "besichtigung", "unterlagen", "absage"];
const RICHTUNG = { eingang: "↓ Eingang", ausgang: "↑ Ausgang", datei: "Datei" };
const chipPhase = (p) => `<span class="chip ${PHASE[p]?.chip ?? ""}">${esc(PHASE[p]?.label ?? p)}</span>`;
const kurzDatum = (iso) => { const d = new Date(iso); return isNaN(d) ? "" : d.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit" }); };
const mieteText = (m) => !m ? "–" : /kalt/.test(m) ? `${esc(m.replace(/\s*\(kalt\)/, ""))} € kalt` : `${esc(m)} €`;

async function starteScan(tage = 7) {
  const r = await sicher(() => api("/api/historie/scan", { tage }), `Scan gestartet – Gmail und Ordner der letzten ${tage} Tage werden durchsucht`);
  if (r) beobachteScan();
}
function scanText(sc) {
  if (sc.laeuft) return `<span class="spinner" style="display:inline-block;vertical-align:middle"></span> ${esc(sc.schritt || "läuft …")}`;
  if (sc.fehler) return `<span class="chip bad">Fehler</span> ${esc(sc.fehler)}`;
  if (sc.ergebnis) {
    const e = sc.ergebnis;
    return `Letzter Scan ${fmtDatum(sc.ende)}: ${e.ereignisse} Fundstellen, ${e.neue_termine} neue Termine/Fristen im Follow-up` +
      (e.fehler.length ? `<div class="hinweis warn" style="margin-top:8px">${e.fehler.map(esc).join("<br>")}</div>` : "");
  }
  return "Noch kein Scan in dieser Sitzung – die gespeicherte Historie wird unten angezeigt.";
}
function beobachteScan() {
  clearInterval(state.scanTimer);
  const tick = async () => {
    const d = await api("/api/historie").catch(() => null);
    if (!d) return;
    const el = $("#scan-status");
    if (el) el.innerHTML = scanText(d.scan);
    $$("[data-scan]").forEach((b) => (b.disabled = d.scan.laeuft));
    if (!d.scan.laeuft) {
      clearInterval(state.scanTimer);
      if (d.scan.fehler) toast(d.scan.fehler, true);
      else if (d.scan.ergebnis) toast(`Scan fertig: ${d.scan.ergebnis.ereignisse} Fundstellen, ${d.scan.ergebnis.neue_termine} neue Termine`, d.scan.ergebnis.fehler.length > 0);
      await ladeBadges();
      if (["#verlauf", "#followup"].includes(location.hash)) route();
    }
  };
  tick();
  state.scanTimer = setInterval(tick, 2500);
}

async function renderVerlauf() {
  setHeader("Verlauf", "Gmail und Ordner „Wohnungssuche 2026“ – von der Anfrage bis zur Absage",
    `<select id="scan-tage" title="Zeitraum"><option value="7">letzte 7 Tage</option><option value="14">letzte 14 Tage</option><option value="30">letzte 30 Tage</option></select>
     <button class="btn btn-primary" data-scan>${ICON.search}Postfach &amp; Ordner durchsuchen</button>`);
  const d = await api("/api/historie");
  state.verlauf = d.vorgaenge;
  const f = state.vFilter ??= { q: "", stand: "", allgemein: false };
  $("#view").innerHTML = `
    <div class="card"><div id="scan-status" class="small">${scanText(d.scan)}</div>
      <p class="small muted" style="margin:8px 0 0">Durchsucht Gmail (Eingang &amp; Ausgang, nur lesend) und neue PDFs, Word-Dokumente, RTF und Bilder im Ordner „Wohnungssuche 2026“.
      Zukünftige Besichtigungen und Fristen landen automatisch im Follow-up.</p></div>
    <div class="filterbar">
      <input type="search" id="v-q" placeholder="Adresse, Vermietung, Absagegrund …" value="${esc(f.q)}">
      <select id="v-stand"><option value="">alle Stände</option>${Object.entries(PHASE).map(([k, p]) => `<option value="${k}" ${f.stand === k ? "selected" : ""}>${esc(p.label)}</option>`).join("")}</select>
      <label class="toggle"><input type="checkbox" id="v-allg" ${f.allgemein ? "checked" : ""}>auch allgemeine Unterlagen</label>
      <span class="muted small" id="v-anzahl"></span>
    </div>
    <div class="tabelle-wrap"><table class="tabelle verlauf"><thead><tr>
      <th>Stand</th><th>Wohnung</th><th class="zahl">Miete</th><th>WBS</th><th class="zahl">Zi.</th><th class="zahl">m²</th>
      <th>Vermietung</th><th>Verlauf</th><th>Absagegrund</th><th>Sonstiges</th></tr></thead><tbody id="v-body"></tbody></table></div>`;
  $("#scan-tage").addEventListener("change", (e) => { state.scanTage = +e.target.value; });
  $("#scan-tage").value = state.scanTage || 7;
  $$("[data-scan]").forEach((b) => { b.disabled = d.scan.laeuft; b.addEventListener("click", () => starteScan(+$("#scan-tage").value)); });
  $("#v-q").addEventListener("input", (e) => { f.q = e.target.value; zeichneVerlauf(); });
  $("#v-stand").addEventListener("change", (e) => { f.stand = e.target.value; zeichneVerlauf(); });
  $("#v-allg").addEventListener("change", (e) => { f.allgemein = e.target.checked; zeichneVerlauf(); });
  $("#v-body").addEventListener("click", (e) => { const tr = e.target.closest("tr[data-v]"); if (tr) verlaufDialog(+tr.dataset.v); });
  zeichneVerlauf();
  if (d.scan.laeuft) beobachteScan();
}
function verlaufSchritte(v) {
  const erste = {};
  for (const e of v.ereignisse) if (!erste[e.phase]) erste[e.phase] = e.datum;
  const teile = PHASEN_ABLAUF.filter((p) => erste[p]).map((p) => `<span class="chip ${PHASE[p].chip}" title="${esc(PHASE[p].label)}">${esc(PHASE[p].label)} ${kurzDatum(erste[p])}</span>`);
  return teile.join('<span class="pfeil">›</span>') || chipPhase("sonstiges");
}
function zeichneVerlauf() {
  const f = state.vFilter, q = f.q.toLowerCase();
  const rows = state.verlauf.map((v, i) => [v, i]).filter(([v]) =>
    (f.allgemein || !v.allgemein) && (!f.stand || v.stand === f.stand) &&
    (!q || `${v.adresse} ${v.vermieter} ${v.absagegrund} ${v.sonstiges.join(" ")}`.toLowerCase().includes(q)));
  $("#v-anzahl").textContent = `${rows.length} Vorgänge`;
  $("#v-body").innerHTML = rows.length ? rows.map(([v, i]) => `
    <tr data-v="${i}" class="klick ${v.allgemein ? "aus" : ""}">
      <td>${chipPhase(v.stand)}</td>
      <td class="titel">${esc(v.adresse || "Adresse unbekannt")}<div class="small muted">${v.ereignisse.length} Fundstelle${v.ereignisse.length === 1 ? "" : "n"} · zuletzt ${fmtDatum(v.letzte_aktivitaet, false)}</div></td>
      <td class="zahl">${mieteText(v.miete)}</td>
      <td>${v.wbs === "ja" ? '<span class="chip warn">WBS</span>' : v.wbs === "nein" ? "nein" : "–"}</td>
      <td class="zahl">${esc(v.zimmer || "–")}</td><td class="zahl">${esc(v.flaeche || "–")}</td>
      <td>${esc(v.vermieter || "–")}</td>
      <td class="schritte">${verlaufSchritte(v)}</td>
      <td class="small">${esc(v.absagegrund || "–")}</td>
      <td class="small">${v.sonstiges.length ? v.sonstiges.map(esc).join("<br>") : "–"}</td>
    </tr>`).join("") : '<tr><td colspan="10" class="leer">Noch nichts gefunden – „Postfach &amp; Ordner durchsuchen“ klicken.</td></tr>';
}
function verlaufDialog(i) {
  const v = state.verlauf[i];
  dialog(`
    <div class="dialog-body">
      <h2>${esc(v.adresse || "Adresse unbekannt")}</h2>
      <p class="small muted" style="margin:0">${esc(v.vermieter || "")} ${v.listing_id ? `· Suchergebnis Nr. ${v.listing_id}` : ""}</p>
      <div class="tl">${v.ereignisse.map((e) => `
        <div class="tl-eintrag">
          <div class="tl-kopf">${chipPhase(e.phase)} <b>${esc(e.betreff || "(ohne Betreff)")}</b></div>
          <div class="small muted">${fmtDatum(e.datum)} · ${RICHTUNG[e.richtung] || ""}${e.gegenueber ? " · " + esc(e.gegenueber) : ""}${e.quelle === "gmail" ? " · Gmail" : ""}</div>
          ${e.absagegrund ? `<div class="small"><b>Grund:</b> ${esc(e.absagegrund)}</div>` : ""}
          ${e.aufgabe ? `<div class="small"><b>Aufgabe:</b> ${esc(e.aufgabe)}</div>` : ""}
          ${e.anhaenge ? `<div class="small muted">Anhang: ${esc(e.anhaenge)}</div>` : ""}
          ${e.auszug ? `<div class="small muted">${esc(e.auszug)}${e.auszug.length >= 600 ? " …" : ""}</div>` : ""}
        </div>`).join("")}</div>
    </div>
    <div class="dialog-foot"><button class="btn" data-schliessen>Schließen</button></div>`);
}

/* ================================================================
   PROFIL & UNTERLAGEN
   ================================================================ */
const PROFIL_FELDER = [
  ["Persönliches", [["vorname", "Vorname"], ["nachname", "Nachname"], ["geburtsdatum", "Geburtsdatum"], ["familienstand", "Familienstand"]]],
  ["Kontakt", [["strasse", "Straße & Nr."], ["plz", "PLZ"], ["ort", "Ort"], ["telefon", "Telefon"], ["email", "E-Mail"]]],
  ["Beruf & Einkommen", [["beruf", "Beruf / Tätigkeit"], ["arbeitgeber", "Arbeitgeber"], ["beschaeftigt_seit", "Beschäftigt seit"], ["netto_einkommen", "Nettoeinkommen (€/Monat)"]]],
  ["Haushalt & Wunsch", [["personen", "Personen im Haushalt"], ["haustiere", "Haustiere"], ["raucher", "Raucher"], ["einzug_ab", "Einzug ab"], ["aktueller_vermieter", "Aktueller Vermieter"]]],
  ["WBS", [["wbs_vorhanden", "WBS vorhanden (ja/nein)"], ["wbs_gueltig_bis", "WBS gültig bis"], ["wbs_raeume", "WBS-Räume"]]],
];
function unterlagenHtml(kategorien, abgewaehlt = new Set()) {
  return kategorien.map((k) => `<div class="unt-kat">
    <div class="unt-kopf"><b>${esc(k.label)}</b><label class="btn btn-sm">${ICON.upload}Hochladen<input type="file" data-upload="${k.kategorie}" accept=".pdf,.png,.jpg,.jpeg" multiple hidden></label></div>
    ${k.dateien.map((f) => `<div class="unt-datei"><input type="checkbox" data-mappe="${esc(f.pfad)}" ${abgewaehlt.has(f.pfad) ? "" : "checked"}><span class="name" title="${esc(f.name)}">${esc(f.name)}</span>
      <button class="icon-btn" style="width:28px;height:28px" data-oeffnen="${esc(f.pfad)}" title="Öffnen">${ICON.ext}</button>
      <button class="icon-btn" style="width:28px;height:28px" data-unt-loeschen="${esc(f.pfad)}" title="In den Papierkorb">${ICON.trash}</button></div>`).join("") || '<span class="small muted">noch keine Datei</span>'}
  </div>`).join("");
}
function mappenHtml(mappen) {
  return mappen.length ? `<div class="liste">${mappen.slice(0, 5).map((m) => `<div class="unt-datei"><span class="name">${esc(m.split("/").pop())}</span><button class="icon-btn" style="width:28px;height:28px" data-oeffnen="${esc(m)}">${ICON.ext}</button></div>`).join("")}</div>` : "";
}
async function refreshUnterlagen() {
  const untEl = $("#unt-liste");
  const mapEl = $("#mappen-liste");
  if (!untEl && !mapEl) return renderProfil();
  const abgewaehlt = new Set($$("[data-mappe]:not(:checked)").map((c) => c.dataset.mappe));
  const d = await api("/api/profil");
  if (untEl) untEl.innerHTML = unterlagenHtml(d.kategorien, abgewaehlt);
  if (mapEl) mapEl.innerHTML = mappenHtml(d.mappen);
}
async function renderProfil() {
  setHeader("Profil & Unterlagen", "Zentrale Quelle für deine Daten – genutzt für Mail-Anfragen und die Bewerbungsmappe",
    `<button class="btn btn-primary" id="p-speichern">${ICON.save}Profil speichern</button>`);
  const d = await api("/api/profil");
  const p = d.profil;
  $("#view").innerHTML = `
    <div class="einst-grid">
      <div class="einst-spalte">
        <form id="p-form" class="einst-spalte">
          ${PROFIL_FELDER.map(([titel, felder]) => `<div class="card"><div class="card-head"><h2>${titel}</h2></div><div class="form-grid">
            ${felder.map(([k, l]) => `<label class="feld">${l}<input name="${k}" value="${esc(p[k])}"></label>`).join("")}</div></div>`).join("")}
          <div class="card"><div class="card-head"><h2>Texte</h2></div><div class="form-grid">
            <label class="feld voll">Über mich (für Mail und Deckblatt)<textarea name="ueber_mich" rows="4">${esc(p.ueber_mich)}</textarea></label>
            <label class="feld voll">Mail-Vorlage für Anfragen <span class="small">Platzhalter: {titel} {adresse} {link} {vorname} {nachname} {telefon} {ueber_mich} …</span><textarea name="mail_vorlage" rows="12">${esc(p.mail_vorlage)}</textarea></label>
          </div></div>
        </form>
      </div>
      <div class="einst-spalte sticky">
        <div class="card">
          <div class="card-head"><h2>Unterlagen</h2></div>
          <p class="small muted" style="margin-top:-6px">PDF, PNG oder JPG je Kategorie hochladen. Häkchen = kommt in die Bewerbungsmappe.</p>
          <div id="unt-liste">${unterlagenHtml(d.kategorien)}</div>
        </div>
        <div class="card">
          <div class="card-head"><h2>Bewerbungsmappe</h2></div>
          <label class="feld">Für Wohnung (optional, erscheint auf dem Deckblatt)<input id="mappe-wohnung" placeholder="z. B. Selliner Straße 1, Leipzig"></label>
          <button class="btn btn-primary btn-block" id="mappe-los" style="margin-top:12px">${ICON.doc}Mappe als PDF erstellen</button>
          <p class="small muted">Deckblatt mit Selbstauskunft-Kurzfassung + alle angehakten Dokumente in einem PDF.</p>
          <div id="mappen-liste">${mappenHtml(d.mappen)}</div>
        </div>
      </div>
    </div>`;
  $("#p-speichern").addEventListener("click", async () => {
    const daten = Object.fromEntries(new FormData($("#p-form")));
    if (await sicher(() => api("/api/profil", daten), "Profil gespeichert")) ladeBadges();
  });
  $("#unt-liste").addEventListener("change", async (e) => {
    const inp = e.target.closest("[data-upload]");
    if (!inp) return;
    for (const datei of inp.files) {
      await sicher(async () => api("/api/unterlagen/upload", { kategorie: inp.dataset.upload, name: datei.name, inhalt: await dateiLesen(datei) }), `${datei.name} hochgeladen`);
    }
    await refreshUnterlagen();
  });
  $("#mappe-los").addEventListener("click", async (ev) => {
    const btn = ev.currentTarget;
    const dateien = $$("[data-mappe]:checked").map((c) => c.dataset.mappe);
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Mappe wird erstellt …';
    const r = await sicher(() => api("/api/mappe", { dateien, wohnung: $("#mappe-wohnung").value }), "Bewerbungsmappe erstellt und geöffnet");
    btn.disabled = false;
    btn.innerHTML = `${ICON.doc}Mappe als PDF erstellen`;
    if (r) await refreshUnterlagen();
  });
}

/* ---------- Globale Klicks ---------- */
document.addEventListener("click", async (e) => {
  const el = e.target.closest("[data-suchlauf],[data-mail],[data-oeffnen],[data-termin-fuer],[data-erledigt],[data-termin-loeschen],[data-unt-loeschen]");
  if (!el) return;
  const ds = el.dataset;
  if (ds.suchlauf !== undefined) starteSuchlauf();
  else if (ds.mail) {
    if (!state.listings.length) state.listings = (await api("/api/listings")).listings;
    mailDialog(+ds.mail);
  } else if (ds.oeffnen) await sicher(() => api("/api/oeffnen", { pfad: ds.oeffnen }));
  else if (ds.terminFuer) terminDialog({ listing_id: +ds.terminFuer });
  else if (ds.erledigt) { await sicher(() => api("/api/termin/aendern", { id: +ds.erledigt, erledigt: ds.wert === "1" })); renderFollowup(); }
  else if (ds.terminLoeschen) {
    if (confirm("Termin aus der Liste entfernen? Ein Kalendereintrag bleibt bestehen.")) {
      await sicher(() => api("/api/termin/aendern", { id: +ds.terminLoeschen, loeschen: true }), "Termin entfernt");
      renderFollowup();
    }
  } else if (ds.untLoeschen) {
    if (confirm("Datei in den Papierkorb legen?")) {
      await sicher(() => api("/api/unterlagen/loeschen", { pfad: ds.untLoeschen }), "In den Papierkorb gelegt");
      await refreshUnterlagen();
    }
  }
});
document.addEventListener("change", async (e) => {
  const sel = e.target.closest("[data-status]");
  if (!sel) return;
  const id = +sel.dataset.status;
  if (await sicher(() => api("/api/status", { id, status: sel.value }), "Status geändert")) {
    const w = state.listings.find((x) => x.id === id);
    if (w) w.status = sel.value;
    ladeBadges();
  }
});

$("#menu-btn").addEventListener("click", () => $("#sidebar").classList.toggle("offen"));
window.addEventListener("hashchange", route);

(async function start() {
  try {
    await ladeStatus();
    route();
    if (state.lauf.laeuft) beobachteLauf();
  } catch (e) {
    $("#view").innerHTML = `<div class="card leer">Server nicht erreichbar: ${esc(e.message)}<br>Starte die App „ApartmentHunter“ auf dem Schreibtisch.</div>`;
  }
})();
