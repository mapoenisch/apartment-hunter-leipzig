/* ApartmentHunter Cockpit – Frontend (Vanilla JS, keine Abhängigkeiten) */
"use strict";

const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const STATUS = {
  neu: { label: "neu", chip: "neu", farbe: "var(--accent-2)" },
  beworben: { label: "angefragt", chip: "info", farbe: "var(--info)" },
  besichtigung: { label: "Besichtigung", chip: "warn", farbe: "var(--warn)" },
  zugesagt: { label: "zugesagt", chip: "ok", farbe: "var(--ok)" },
  abgesagt: { label: "abgesagt", chip: "bad", farbe: "var(--bad)" },
  aussortiert: { label: "aussortiert", chip: "", farbe: "var(--line-strong)" },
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
  check: '<svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
  x: '<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>',
  stop: '<svg viewBox="0 0 24 24"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>',
  frage: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M9.6 9.3a2.5 2.5 0 0 1 4.8.9c0 1.7-2.4 2.1-2.4 3.6M12 17.2v.1"/></svg>',
  alert: '<svg viewBox="0 0 24 24"><path d="M12 3l9.5 17h-19z"/><path d="M12 10v4.5M12 17.5v.1"/></svg>',
};

const state = { lauf: null, listings: [], filter: { q: "", status: "aktiv", quelle: "" }, sort: { feld: "score", ab: true }, pollTimer: null, auswahl: new Set() };

/* ---------- API ---------- */
async function api(pfad, daten) {
  const opt = daten === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-ApartmentHunter": "1" },
    body: JSON.stringify(daten),
  };
  let res;
  try { res = await fetch(pfad, opt); }
  catch { throw new Error("Das Cockpit antwortet nicht. Läuft die App „ApartmentHunter“? Danach erneut versuchen."); }
  const json = await res.json().catch(() => ({}));
  if (!res.ok || json.ok === false) throw new Error(json.fehler || `Der Server meldet Fehler ${res.status}. Bitte erneut versuchen.`);
  return json;
}
/* Toast: kurze Rückmeldung. Fehler bleiben länger stehen, lassen sich schließen und werden
   zusätzlich als Alert vorgelesen. Optional mit Aktion (z. B. „Rückgängig“). */
function toast(text, fehler = false, aktion = null) {
  const el = document.createElement("div");
  el.className = "toast" + (fehler ? " fehler" : "");
  el.innerHTML = `<span class="toast-text"></span>${aktion ? `<button type="button" data-toast-aktion>${esc(aktion.label)}</button>` : ""}<button type="button" class="toast-x" aria-label="Meldung schließen">${ICON.x}</button>`;
  el.querySelector(".toast-text").textContent = text;
  const sichtbar = () => (document.hidden ? pause() : start());
  const weg = () => {
    if (el.classList.contains("weg")) return;
    clearTimeout(timer); document.removeEventListener("visibilitychange", sichtbar);
    el.classList.add("weg"); setTimeout(() => el.remove(), 160);
  };
  el.querySelector(".toast-x").addEventListener("click", weg);
  if (aktion) el.querySelector("[data-toast-aktion]").addEventListener("click", () => { weg(); aktion.fn(); });
  $("#toasts").append(el);
  if (fehler) { const a = $("#ansage-fehler"); a.textContent = ""; requestAnimationFrame(() => (a.textContent = text)); }
  // Timer pausiert, solange die Maus auf der Meldung liegt oder der Tab im Hintergrund ist.
  let rest = fehler ? 10000 : aktion ? 7000 : 3500, t0, timer;
  const start = () => { t0 = Date.now(); timer = setTimeout(weg, rest); };
  const pause = () => { clearTimeout(timer); rest -= Date.now() - t0; };
  el.addEventListener("pointerenter", pause); el.addEventListener("pointerleave", start);
  el.addEventListener("focusin", pause); el.addEventListener("focusout", start);
  document.addEventListener("visibilitychange", sichtbar);
  start();
}
async function sicher(fn, erfolg) {
  try { const r = await fn(); if (erfolg) toast(erfolg); return r; }
  catch (e) { toast(e.message, true); return null; }
}
/* Eigene Rückfrage statt window.confirm() – passt zur Welt, fokussiert den ersten, sicheren Knopf.
   knoepfe: [[antwort, beschriftung, klasse?]]. Schließen per Escape zählt als erste Antwort. */
function fragen(titel, text, knoepfe) {
  const d = $("#bestaetigen");
  d.innerHTML = `<div class="dialog-body"><h2 id="bestaetigen-titel">${esc(titel)}</h2><p class="muted" style="margin:0">${esc(text)}</p></div>
    <div class="dialog-foot">${knoepfe.map(([wert, label, klasse = ""]) => `<button class="btn ${klasse}" data-antwort="${wert}">${esc(label)}</button>`).join("")}</div>`;
  return new Promise((ok) => {
    let antwort = knoepfe[0][0];
    $$("[data-antwort]", d).forEach((b) => b.addEventListener("click", () => { antwort = b.dataset.antwort; d.close(); }));
    d.addEventListener("close", () => ok(antwort), { once: true });
    d.showModal();
    $("[data-antwort]", d).focus();
  });
}
const bestaetigen = async (titel, text, { ja = "Bestätigen", gefahr = false } = {}) =>
  (await fragen(titel, text, [["nein", "Abbrechen"], ["ja", ja, gefahr ? "btn-gefahr" : "btn-primary"]])) === "ja";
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
function dialog(html, init, { schmal = false } = {}) {
  const d = $("#dialog");
  d.innerHTML = html;
  d.classList.toggle("schmal", schmal);
  $("h2", d)?.setAttribute("id", "dialog-titel");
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
  $$("[data-abbrechen]").forEach((b) => (b.hidden = !state.lauf.laeuft));
  $$(".sidebar-foot [data-suchlauf]").forEach((b) => (b.hidden = state.lauf.laeuft));
}
async function ladeBadges() {
  const u = await api("/api/uebersicht");
  $("#badge-neu").textContent = u.status.neu || "";
  $("#badge-termine").textContent = u.termine_kommend.length || "";
  return u;
}
/* Ein Name für dieselbe Aktion überall: „Suchlauf starten“. Hat die Ansicht „Wohnungen finden“
   ungespeicherte Änderungen, werden sie vorher gespeichert – sonst liefe die Suche mit alten Werten. */
async function starteSuchlauf() {
  if (state.suchForm?.geaendert()) {
    if (!(await sicher(() => state.suchForm.speichern(), "Geänderte Sucheinstellungen gespeichert"))) return;
  }
  const r = await sicher(() => api("/api/suchlauf", {}), "Suchlauf gestartet – das dauert ein paar Minuten. Du kannst ihn in der Seitenleiste abbrechen.");
  if (r) beobachteLauf();
}
async function stoppeSuchlauf() {
  if (!(await bestaetigen("Suchlauf abbrechen?", "Bereits gefundene Wohnungen bleiben gespeichert. Der Rest dieses Laufs wird übersprungen.", { ja: "Abbrechen", gefahr: true }))) return;
  await sicher(() => api("/api/suchlauf/abbrechen", {}));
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
      if (state.lauf.exitcode === 0 && l?.abgebrochen) {
        toast(`Suchlauf abgebrochen – ${l.neue_treffer ?? 0} neue Wohnungen wurden gespeichert`);
      } else if (state.lauf.exitcode === 0 && l) {
        toast(`Suchlauf fertig: ${l.neue_treffer} neue Wohnungen` + (l.fehler.length ? ` · ${l.fehler.length} Fehler` : "") + (l.hinweise?.length ? ` · ${l.hinweise.join(" · ")}` : ""), l.fehler.length > 0);
      } else {
        toast("Suchlauf beendet, ohne fertig zu werden. Was passiert ist, steht im Protokoll unter „Wohnungen finden“.", true,
          { label: "Protokoll", fn: () => { location.hash = "#finden"; } });
      }
      await ladeBadges();
      route();
    }
  }, 2000);
}

/* ---------- Router ---------- */
const VIEWS = { dashboard: renderDashboard, finden: renderFinden, ergebnisse: renderErgebnisse, followup: renderFollowup, verlauf: renderVerlauf, profil: renderProfil };
/* Ungespeicherte Eingaben im Profil: vor dem Wechsel nachfragen. Solange die Frage offen ist,
   zeigt die Adresse weiter auf das Profil – „Hier bleiben“ lässt damit alles, wie es war. */
async function darfWechseln() {
  const ziel = location.href;
  history.replaceState(null, "", "#profil");
  if (state.frageOffen) return false;
  state.frageOffen = true;
  const antwort = await fragen("Änderungen im Profil speichern?", "Du hast Eingaben, die noch nicht gespeichert sind.",
    [["bleiben", "Hier bleiben"], ["verwerfen", "Verwerfen"], ["speichern", "Speichern", "btn-primary"]]);
  state.frageOffen = false;
  if (antwort === "bleiben" || (antwort === "speichern" && !(await state.profilSpeichern()))) return false;
  state.ungespeichert = null;
  history.replaceState(null, "", ziel);
  return true;
}
window.addEventListener("beforeunload", (e) => { if (state.ungespeichert?.()) e.preventDefault(); });
async function route({ fokus = false } = {}) {
  const name = (location.hash || "#dashboard").slice(1).split("?")[0];
  const view = VIEWS[name] ? name : "dashboard";
  if (state.ungespeichert?.()) {
    if (view === "profil") return; // z. B. nach einem Suchlauf: neu zeichnen würde die Eingaben verwerfen
    if (!(await darfWechseln())) return;
  }
  if (view !== "profil") state.ungespeichert = null;
  if (view !== "finden") state.suchForm = null;
  $$("#nav a").forEach((a) => (a.dataset.view === view ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
  sidebarZu();
  try {
    await VIEWS[view]();
  } catch (e) {
    $("#view").innerHTML = `<div class="card leer" role="alert"><b>Diese Ansicht konnte nicht geladen werden</b>${esc(e.message)}<br>
      <button class="btn" data-neu-laden>${ICON.refresh}Erneut versuchen</button></div>`;
    $("[data-neu-laden]").addEventListener("click", () => route({ fokus: true }));
  }
  // Nach einem Wechsel per Navigation landet der Fokus auf der neuen Überschrift (Screenreader, Tastatur).
  if (fokus) $("#view-title").focus({ preventScroll: true });
}

/* ---------- Mobile Seitenleiste ---------- */
function sidebarAuf() {
  $("#sidebar").classList.add("offen");
  $("#menu-btn").setAttribute("aria-expanded", "true");
  $("#menu-btn").setAttribute("aria-label", "Menü schließen");
  $("#nav a")?.focus();
}
function sidebarZu() {
  const war = $("#sidebar").classList.contains("offen");
  $("#sidebar").classList.remove("offen");
  $("#menu-btn").setAttribute("aria-expanded", "false");
  $("#menu-btn").setAttribute("aria-label", "Menü öffnen");
  return war;
}

/* ================================================================
   DASHBOARD
   ================================================================ */
async function renderDashboard() {
  const [u, such] = await Promise.all([ladeBadges(), api("/api/suche").catch(() => null)]);
  const name = u.profil.vorname;
  const gesamt = Object.values(u.status).reduce((a, b) => a + b, u.nicht_mehr_online || 0);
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

  // Erster Start: statt einer Wand aus Nullen ein Weg in drei Schritten.
  const e = such?.einstellungen || {};
  const kriterienGesetzt = !!(e.warm_max || e.kalt_max || e.zimmer_min || e.ortsteile?.length || e.plz?.length);
  const schritte = [
    [!!name, `<a href="#profil">Profil ausfüllen</a> – Name, Kontakt, Unterlagen`],
    [kriterienGesetzt, `<a href="#finden">Suchkriterien festlegen</a> – Miete, Zimmer, Ortsteile`],
    [!!l, "Ersten Suchlauf starten – dauert ein paar Minuten"],
  ];
  const ersterStart = gesamt === 0;
  const heroText = ersterStart ? "So kommst du zu deinen ersten Treffern:"
    : u.status.neu ? `${u.status.neu} neue Wohnung${u.status.neu === 1 ? " wartet" : "en warten"} auf dich.` : "Gerade nichts Neues. Ein Suchlauf holt die aktuellen Inserate.";

  $("#view").innerHTML = `
    <div class="card hero">
      <div>
        <h2>${gruss}${name ? ", " + esc(name) : ""}!</h2>
        <p>${heroText}</p>
        ${ersterStart ? `<ol class="start-schritte">${schritte.map(([ok, t], i) =>
          `<li class="${ok ? "erledigt" : ""}"><span class="schritt-marke">${ok ? ICON.check : i + 1}</span><span class="schritt-text">${t}</span></li>`).join("")}</ol>` : ""}
      </div>
      <div class="hero-actions">
        <button class="btn" data-suchlauf ${u.lauf.laeuft ? "disabled" : ""}>${ICON.refresh}${u.lauf.laeuft ? "Suchlauf läuft …" : "Suchlauf starten"}</button>
        ${ersterStart ? "" : `<a class="btn btn-ghost-light" href="#ergebnisse">${ICON.home}Ergebnisse ansehen</a>`}
      </div>
    </div>
    <p class="small muted automatik">${ICON.refresh}${!u.automatik ? "Das Cockpit läuft noch mit einem alten Stand. Bitte neu starten." : u.automatik.uhrzeit ? `Automatische Suche: täglich ${esc(u.automatik.uhrzeit)}`
      : `Automatische Suche: aus. Zum Einschalten im Terminal ausführen: <code>${esc(u.automatik.befehl)}</code><button type="button" class="btn btn-sm" id="automatik-kopieren">Befehl kopieren</button>`}</p>
    <div class="card kpi-leiste">
      <a class="kpi" href="#ergebnisse"><div class="kpi-icon">${ICON.home}</div><div><div class="kpi-zahl">${u.status.neu || 0}</div><div class="kpi-label">neue Wohnungen</div></div></a>
      <div class="kpi"><div class="kpi-icon info">${ICON.send}</div><div><div class="kpi-zahl">${u.anfragen}</div><div class="kpi-label">Anfragen verschickt</div></div></div>
      <a class="kpi" href="#followup"><div class="kpi-icon warn">${ICON.cal}</div><div><div class="kpi-zahl">${u.besichtigungen_kommend}</div><div class="kpi-label">Besichtigungen geplant</div></div></a>
    </div>
    <div class="grid grid-2">
      <div class="card">
        <div class="card-head"><h2>Top neue Wohnungen</h2><span class="spacer"></span><a href="#ergebnisse" class="small">Alle ansehen</a></div>
        <div class="liste">${u.top.length ? u.top.map(zeileWohnung).join("")
          : `<div class="leer">${ersterStart ? "Hier erscheinen die besten Treffer, sobald der erste Suchlauf durch ist." : "Keine neuen Wohnungen seit dem letzten Lauf."}</div>`}</div>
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
  $("#automatik-kopieren")?.addEventListener("click", () => sicher(() => navigator.clipboard.writeText(u.automatik.befehl), "Befehl kopiert"));
}
function zeileWohnung(w) {
  return `<div class="zeile">
    <span class="score-mini ${scoreKlasse(w.score ?? 0)}">${w.score != null ? Math.round(w.score) : "–"}</span>
    <div class="zeile-main"><div class="zeile-titel">${esc(w.title)}</div>
    <div class="zeile-meta">${esc(w.stadtteil || "–")} · ${euro(w.warmmiete)} warm${w.zimmer ? ` · ${String(w.zimmer).replace(".", ",")} Zi.` : ""}${w.groesse_m2 ? ` · ${Math.round(w.groesse_m2)} m²` : ""} · ${esc(QUELLE_LABEL[w.source] || w.source)}</div></div>
    <button class="btn btn-sm" data-mail="${w.id}" title="Anfrage in Apple Mail">${ICON.mail}Anfrage</button>
    <a class="icon-btn" href="${safeUrl(w.link)}" target="_blank" rel="noopener" aria-label="Inserat öffnen (neuer Tab)" title="Inserat öffnen">${ICON.ext}</a>
  </div>`;
}

/* ================================================================
   WOHNUNGEN FINDEN
   ================================================================ */
async function renderFinden() {
  setHeader("Wohnungen finden", "Datenquellen, Suchkriterien und Suchlauf");
  const [s, p] = await Promise.all([api("/api/suche"), api("/api/profil").catch(() => null), ladeStatus()]);
  const e = s.einstellungen;
  const kdu = Number(String(p?.profil?.kdu_warm || "").replace(",", ".")) || null;
  const v = (x) => x == null ? "" : String(x).replace(".", ",");
  const quellenHinweis = {
    kleinanzeigen: ["warn", "Funktioniert momentan noch nicht – das Mail-Format des Suchauftrags ist unbestätigt"],
    immowelt: ["", "Nur Trefferliste – Detailseiten sind gesperrt"],
  };
  const vonBis = (name, titel, einheit, voll = false) => `
    <fieldset class="feld ${voll ? "voll" : ""}"><legend>${titel}</legend><div class="von-bis">
      <input name="${name}_min" inputmode="decimal" placeholder="von" aria-label="${titel} von${einheit}" value="${v(e[name + "_min"])}"><span aria-hidden="true">–</span>
      <input name="${name}_max" inputmode="decimal" placeholder="bis" aria-label="${titel} bis${einheit}" value="${v(e[name + "_max"])}"></div></fieldset>`;
  const bezirke = s.bezirke || { "Alle Ortsteile": s.ortsteile };
  $("#view").innerHTML = `
    <div class="einst-grid">
      <div class="einst-spalte">
        <div class="card">
          <div class="card-head"><h2>Suchkriterien</h2><span class="spacer"></span><span class="ungespeichert" id="ungespeichert" hidden>${ICON.alert}Nicht gespeichert</span></div>
          <form id="such-form" class="form-grid">
            <label class="feld">Stadt<input name="stadt" value="${esc(e.stadt)}" readonly aria-describedby="stadt-hinweis"><span class="small muted feld-hinweis" id="stadt-hinweis">Die Suche ist auf Leipzig beschränkt.</span></label>
            <label class="feld">PLZ<input name="plz" value="${esc(e.plz.join(", "))}" placeholder="z. B. 04277, 04229" aria-describedby="plz-hinweis"><span class="small muted feld-hinweis" id="plz-hinweis">Mehrere mit Komma trennen.</span></label>
            ${vonBis("zimmer", "Anzahl Zimmer", "", true)}
            ${vonBis("kalt", "Kaltmiete in €", " (Euro)")}
            <div>${vonBis("warm", "Warmmiete in €", " (Euro)")}
              ${kdu ? `<p class="small muted" style="margin:6px 0 0">Jobcenter-Grenze laut Profil: <b>${euro(kdu)}</b> warm ${Number(e.warm_max) === kdu ? "– übernommen" : `<button type="button" class="btn btn-sm" id="kdu-uebernehmen">als Obergrenze übernehmen</button>`}</p>` : ""}</div>
            <label class="feld">Verfügbar spätestens ab<input type="date" name="verfuegbar_ab" value="${esc(e.verfuegbar_ab)}"></label>
            <label class="feld">WBS erforderlich
              <select name="wbs">
                <option value="egal" ${e.wbs === "egal" ? "selected" : ""}>egal – alle Wohnungen</option>
                <option value="ja" ${e.wbs === "ja" ? "selected" : ""}>ja – nur WBS-Wohnungen</option>
                <option value="nein" ${e.wbs === "nein" ? "selected" : ""}>nein – keine WBS-Wohnungen</option>
              </select></label>
            <fieldset class="feld voll"><legend>Ortsteile <span class="feld-hinweis">– keine Auswahl heißt: alle</span> <span class="small feld-hinweis" id="ot-anzahl"></span></legend>
              <div class="filterbar" style="margin:0"><input type="search" id="ot-suche" placeholder="Ortsteil filtern …" aria-label="Ortsteile filtern"><button type="button" class="btn btn-sm" id="ot-keine">Auswahl leeren</button></div>
              <div class="ortsteile" id="ortsteile">${Object.entries(bezirke).map(([bz, liste]) => `
                <div class="bezirk" data-bezirk="${esc(bz)}">
                  <label class="bezirk-kopf"><input type="checkbox" data-bezirk-alle>${esc(bz)} <span class="small">· ${liste.length} Ortsteile</span></label>
                  <div class="bezirk-liste">${liste.map((o) => `<label><input type="checkbox" name="ortsteil" value="${esc(o)}" ${e.ortsteile.includes(o) ? "checked" : ""}>${esc(o)}</label>`).join("")}</div>
                </div>`).join("")}</div>
            </fieldset>
          </form>
          <p class="small muted">BGL, VLW und LWB nennen ein Einzugsdatum. Wohnungen ohne Angabe bleiben in der Liste.</p>
        </div>
      </div>
      <div class="einst-spalte sticky">
        <div class="card">
          <div class="card-head"><h2>Datenquellen</h2></div>
          <div class="quellen">${Object.entries(s.quellen).map(([k, label]) => {
            const [art, text] = quellenHinweis[k] || ["", "wird durchsucht"];
            return `<div class="schalter-zeile"><div class="zeile-main"><b id="q-${k}">${esc(label)}</b><span class="small ${art === "warn" ? "warn-text" : "muted"}">${esc(text)}</span></div>
            <label class="schalter"><input type="checkbox" form="such-form" name="quelle" value="${k}" aria-labelledby="q-${k}" ${e.quellen[k] ? "checked" : ""}><span></span></label></div>`;
          }).join("")}</div>
        </div>
        <div class="card">
          <div class="card-head"><h2>Suchlauf</h2><span class="spacer"></span><span class="lauf-info"><span class="dot ${state.lauf.laeuft ? "run" : "ok"}"></span>${state.lauf.laeuft ? "läuft" : "bereit"}</span></div>
          <div class="knopf-reihe">
            <button class="btn btn-primary" data-suchlauf ${state.lauf.laeuft ? "disabled" : ""}>${ICON.search}Suchlauf starten</button>
            <button class="btn" id="nur-speichern">${ICON.save}Nur speichern</button>
            <button class="btn" data-abbrechen ${state.lauf.laeuft ? "" : "hidden"}>${ICON.stop}Abbrechen</button>
          </div>
          <p class="small muted">„Suchlauf starten“ speichert deine Kriterien vorher. Sie sortieren unpassende Inserate aus.</p>
          <pre class="log" id="lauf-log" tabindex="0" aria-label="Protokoll des Suchlaufs">${esc(state.lauf.log || "Noch kein Protokoll.")}</pre>
        </div>
      </div>
    </div>`;
  $("#lauf-log").scrollTop = 1e9;

  const form = $("#such-form");
  const sammeln = () => {
    const zahl = (n) => form.elements[n].value.trim().replace(",", ".");
    return {
      stadt: form.elements.stadt.value, plz: form.elements.plz.value,
      zimmer_min: zahl("zimmer_min"), zimmer_max: zahl("zimmer_max"), kalt_min: zahl("kalt_min"), kalt_max: zahl("kalt_max"),
      warm_min: zahl("warm_min"), warm_max: zahl("warm_max"), verfuegbar_ab: form.elements.verfuegbar_ab.value, wbs: form.elements.wbs.value,
      ortsteile: $$("#ortsteile input[name=ortsteil]:checked").map((i) => i.value),
      quellen: Object.fromEntries($$('input[name="quelle"]').map((i) => [i.value, i.checked])),
    };
  };
  let stand = JSON.stringify(sammeln());
  const geaendert = () => JSON.stringify(sammeln()) !== stand;
  const markieren = () => { $("#ungespeichert").hidden = !geaendert(); };
  state.suchForm = {
    geaendert,
    speichern: async () => { const r = await api("/api/suche", sammeln()); stand = JSON.stringify(sammeln()); markieren(); return r; },
  };

  // Bezirks-Häkchen: an = ganzer Bezirk, halb = Teilauswahl
  const bezirkAktualisieren = () => {
    $$(".bezirk").forEach((b) => {
      const alle = $$("input[name=ortsteil]", b), an = alle.filter((i) => i.checked).length;
      const k = $("[data-bezirk-alle]", b);
      k.checked = an === alle.length; k.indeterminate = an > 0 && an < alle.length;
    });
    const n = $$("#ortsteile input[name=ortsteil]:checked").length;
    $("#ot-anzahl").textContent = n ? `· ${n} gewählt` : "";
  };
  $("#ortsteile").addEventListener("change", (ev) => {
    if (ev.target.matches("[data-bezirk-alle]")) {
      $$("input[name=ortsteil]", ev.target.closest(".bezirk")).forEach((i) => (i.checked = ev.target.checked));
    }
    bezirkAktualisieren();
  });
  bezirkAktualisieren();
  form.addEventListener("input", markieren);
  form.addEventListener("change", markieren);
  $$('input[name="quelle"]').forEach((i) => i.addEventListener("change", markieren));

  $("#ot-suche").addEventListener("input", (ev) => {
    const q = ev.target.value.toLowerCase();
    $$(".bezirk").forEach((b) => {
      let treffer = 0;
      $$(".bezirk-liste label", b).forEach((l) => { const ja = l.textContent.toLowerCase().includes(q); l.hidden = !ja; treffer += ja; });
      b.hidden = !treffer && !b.dataset.bezirk.toLowerCase().includes(q);
    });
  });
  $("#ot-keine").addEventListener("click", () => { $$("#ortsteile input").forEach((i) => { i.checked = false; i.indeterminate = false; }); bezirkAktualisieren(); markieren(); });
  $("#kdu-uebernehmen")?.addEventListener("click", (ev) => {
    form.elements.warm_max.value = String(kdu).replace(".", ",");
    ev.target.replaceWith("– eingetragen, noch speichern");
    markieren();
  });
  $("#nur-speichern").addEventListener("click", () => sicher(() => state.suchForm.speichern(), "Suchkriterien gespeichert"));
  if (state.lauf.laeuft) beobachteLauf();
}

/* ================================================================
   SUCHERGEBNISSE
   ================================================================ */
async function renderErgebnisse() {
  setHeader("Suchergebnisse", "Score 0–100: wie gut eine Wohnung zu deinen Kriterien passt. Klick auf die Zahl zeigt, woraus er sich zusammensetzt.",
    `<button class="btn" data-suchlauf ${state.lauf?.laeuft ? "disabled" : ""}>${ICON.refresh}Suchlauf starten</button>`);
  const d = await api("/api/listings");
  state.listings = d.listings;
  state.scoreMax = d.score_max || {};
  state.profilKurz = d.profil || {};
  state.auswahl = new Set([...state.auswahl].filter((id) => d.listings.some((w) => w.id === id)));
  const f = state.filter;
  const spalten = [["id", "Nr."], ["score", "Score"], ["title", "Wohnung"], ["stadtteil", "Stadtteil"], ["warmmiete", "Warm", "zahl"], ["kaltmiete", "Kalt", "zahl"],
    ["zimmer", "Zi.", "zahl", "Zimmer"], ["groesse_m2", "m²", "zahl", "Wohnfläche"], ["wbs_pflicht", "WBS"], ["source", "Quelle"], ["status", "Status"]];
  $("#view").innerHTML = `
    <div class="filterbar">
      <input type="search" id="q" placeholder="Titel, Adresse oder Stadtteil …" aria-label="Wohnungen durchsuchen" aria-keyshortcuts="/" value="${esc(f.q)}">
      <select id="f-status" aria-label="Nach Status filtern">
        <option value="aktiv">alle aktiven</option>
        ${Object.entries(STATUS).map(([k, s]) => `<option value="${k}" ${f.status === k ? "selected" : ""}>${esc(s.label)}</option>`).join("")}
        <option value="alle" ${f.status === "alle" ? "selected" : ""}>alle inkl. aussortiert</option>
      </select>
      <select id="f-quelle" aria-label="Nach Quelle filtern"><option value="">alle Quellen</option>${Object.entries(QUELLE_LABEL).map(([k, l]) => `<option value="${k}" ${f.quelle === k ? "selected" : ""}>${l}</option>`).join("")}</select>
      <span class="muted small" id="anzahl" aria-live="polite"></span>
    </div>
    <div class="tabelle-wrap"><table class="tabelle"><caption class="nur-sr">Suchergebnisse, sortierbar über die Spaltenköpfe</caption><thead><tr>
      <th class="check-spalte"><span><input type="checkbox" class="zeile-check" id="alle-waehlen" aria-label="Alle sichtbaren Wohnungen auswählen"></span></th>
      ${spalten.map(([k, l, cls, lang]) => `<th data-sort="${k}" class="${cls || ""}"><button type="button" class="sort-btn"${lang ? ` aria-label="${lang}"` : ""}>${l}</button></th>`).join("")}
      <th><span class="nur-sr">Aktionen</span></th>
    </tr></thead><tbody id="tbody"></tbody></table></div>
    <div id="auswahl-platz"></div>`;
  $("#q").addEventListener("input", (e) => { f.q = e.target.value; zeichneTabelle(); });
  $("#f-status").value = f.status;
  $("#f-status").addEventListener("change", (e) => { f.status = e.target.value; zeichneTabelle(); });
  $("#f-quelle").addEventListener("change", (e) => { f.quelle = e.target.value; zeichneTabelle(); });
  $$("th[data-sort] .sort-btn").forEach((btn) => btn.addEventListener("click", () => {
    const feld = btn.closest("th").dataset.sort, s = state.sort;
    s.ab = s.feld === feld ? !s.ab : ["score", "groesse_m2", "zimmer"].includes(feld);
    s.feld = feld;
    zeichneTabelle();
  }));
  $("#alle-waehlen").addEventListener("change", (e) => {
    $$("#tbody [data-waehlen]").forEach((c) => { c.checked = e.target.checked; state.auswahl[c.checked ? "add" : "delete"](+c.dataset.waehlen); });
    zeichneTabelle();
  });
  $("#tbody").addEventListener("change", (e) => {
    const c = e.target.closest("[data-waehlen]");
    if (!c) return;
    state.auswahl[c.checked ? "add" : "delete"](+c.dataset.waehlen);
    c.closest("tr").classList.toggle("gewaehlt", c.checked);
    zeichneAuswahl();
  });
  zeichneTabelle();
}
const kduGrenze = () => Number(String(state.profilKurz?.kdu_warm || "").replace(",", ".")) || null;
function zeichneTabelle() {
  const f = state.filter, s = state.sort;
  const q = f.q.toLowerCase();
  const kdu = kduGrenze();
  // Neue Wohnungen, die nicht mehr online sind, stehen nur unter „alle inkl. aussortiert“.
  let rows = state.listings.filter((w) =>
    (f.status === "alle" || !(w.status === "neu" && w.nicht_mehr_online)) &&
    (f.status === "alle" || (f.status === "aktiv" ? w.status !== "aussortiert" : w.status === f.status)) &&
    (!f.quelle || w.source === f.quelle) &&
    (!q || `${w.title} ${w.address} ${w.stadtteil}`.toLowerCase().includes(q)));
  rows.sort((a, b) => {
    const x = a[s.feld], y = b[s.feld];
    const r = x == null ? 1 : y == null ? -1 : typeof x === "number" ? x - y : String(x).localeCompare(String(y), "de");
    return s.ab ? -r : r;
  });
  $$("th[data-sort]").forEach((th) => (th.dataset.sort === s.feld ? th.setAttribute("aria-sort", s.ab ? "descending" : "ascending") : th.removeAttribute("aria-sort")));
  $("#anzahl").textContent = `${rows.length} von ${state.listings.length} Wohnungen`;
  const leer = !state.listings.length
    ? `<b>Noch keine Wohnungen gefunden</b>Starte den ersten Suchlauf – die Treffer erscheinen dann hier.<br><button class="btn btn-primary" data-suchlauf ${state.lauf?.laeuft ? "disabled" : ""}>${ICON.search}Suchlauf starten</button>`
    : `<b>Kein Treffer für diesen Filter</b>${state.listings.length} Wohnungen sind gespeichert, aber keine passt zu Suche, Status und Quelle.<br><button class="btn" data-filter-weg>Filter zurücksetzen</button>`;
  $("#tbody").innerHTML = rows.length ? rows.map((w) => {
    const ueberKdu = kdu && w.warmmiete != null && w.warmmiete > kdu;
    const gewaehlt = state.auswahl.has(w.id);
    return `
    <tr class="${w.status === "aussortiert" ? "aus" : ""} ${gewaehlt ? "gewaehlt" : ""}">
      <td class="check-spalte"><input type="checkbox" class="zeile-check" data-waehlen="${w.id}" ${gewaehlt ? "checked" : ""} aria-label="${esc(w.title)} auswählen"></td>
      <td>${w.id}</td>
      <td><button type="button" class="score-btn" data-score="${w.id}" aria-label="Score ${w.score != null ? Math.round(w.score) : "unbekannt"} – Aufschlüsselung anzeigen"><span class="score-mini ${scoreKlasse(w.score ?? 0)}">${w.score != null ? Math.round(w.score) : "–"}</span>${ICON.frage.replace("<svg", '<svg class="frage"')}</button></td>
      <td class="titel"><a href="${safeUrl(w.link)}" target="_blank" rel="noopener">${esc(w.title)}</a><div class="small muted">${esc([w.address, w.verfuegbar_ab && `frei ab ${fmtDatum(w.verfuegbar_ab, false)}`].filter(Boolean).join(" · "))}</div>
        ${w.nicht_mehr_online ? `<div class="small muted"><span class="chip warn">nicht mehr online</span>${w.zuletzt_gesehen ? ` zuletzt gesehen am ${fmtDatum(w.zuletzt_gesehen, false)}` : ""}</div>` : ""}
        ${w.status === "aussortiert" && w.score_details?.ausschlussgrund ? `<div class="small warn-text">${esc(w.score_details.ausschlussgrund)}</div>` : ""}
        ${w.status !== "aussortiert" && w.score_details?.hinweis ? `<div class="small warn-text">Passt nicht mehr zu deinen Filtern: ${esc(w.score_details.hinweis.replace(/^Sucheinstellung: /, ""))}</div>` : ""}</td>
      <td>${esc(w.stadtteil || "–")}</td>
      <td class="zahl">${euro(w.warmmiete)}${ueberKdu ? `<span class="chip bad miete-grenze" title="Über der Jobcenter-Grenze von ${euro(kdu)} warm">+${euro(w.warmmiete - kdu)} über KdU</span>` : ""}</td>
      <td class="zahl">${euro(w.kaltmiete)}</td>
      <td class="zahl">${w.zimmer ? String(w.zimmer).replace(".", ",") : "–"}</td><td class="zahl">${w.groesse_m2 ? Math.round(w.groesse_m2) : "–"}</td>
      <td>${w.wbs_pflicht ? '<span class="chip warn">WBS</span>' : "–"}</td>
      <td>${esc(QUELLE_LABEL[w.source] || w.source)}</td>
      <td><select data-status="${w.id}" data-vorher="${w.status}" aria-label="Status von ${esc(w.title)}">${Object.entries(STATUS).map(([k, st]) => `<option value="${k}" ${w.status === k ? "selected" : ""}>${esc(st.label)}</option>`).join("")}</select></td>
      <td class="aktionen"><button class="btn btn-sm" data-mail="${w.id}">${ICON.mail}Anfrage</button>
        <button class="icon-btn klein" data-termin-fuer="${w.id}" aria-label="Termin für ${esc(w.title)} anlegen" title="Termin anlegen">${ICON.cal}</button></td>
    </tr>`;
  }).join("") : `<tr><td colspan="13" class="leer">${leer}</td></tr>`;
  $("[data-filter-weg]")?.addEventListener("click", () => {
    Object.assign(state.filter, { q: "", status: "aktiv", quelle: "" });
    $("#q").value = ""; $("#f-status").value = "aktiv"; $("#f-quelle").value = "";
    zeichneTabelle();
  });
  const sichtbar = $$("#tbody [data-waehlen]");
  const an = sichtbar.filter((c) => c.checked).length;
  $("#alle-waehlen").checked = sichtbar.length > 0 && an === sichtbar.length;
  $("#alle-waehlen").indeterminate = an > 0 && an < sichtbar.length;
  zeichneAuswahl();
}
/* Sammelaktion: Status für mehrere Wohnungen auf einmal setzen – mit Rückgängig. */
function zeichneAuswahl() {
  const platz = $("#auswahl-platz");
  if (!platz) return;
  const n = state.auswahl.size;
  if (!n) { platz.innerHTML = ""; return; }
  if (!$(".auswahl-bar", platz)) {
    platz.innerHTML = `<div class="auswahl-bar" role="region" aria-label="Auswahl">
      <b id="auswahl-zahl"></b><span class="spacer"></span>
      <select id="sammel-status" aria-label="Neuer Status für die Auswahl">${Object.entries(STATUS).map(([k, s]) => `<option value="${k}">${esc(s.label)}</option>`).join("")}</select>
      <button class="btn btn-primary btn-sm" id="sammel-los">Status setzen</button>
      <button class="btn btn-sm" id="sammel-weg">Auswahl aufheben</button></div>`;
    $("#sammel-weg").addEventListener("click", () => { state.auswahl.clear(); zeichneTabelle(); });
    $("#sammel-los").addEventListener("click", async () => {
      const neu = $("#sammel-status").value;
      /* Status und Herkunft sichern, damit Rückgängig auto/manuell unterscheiden kann. */
      const vorher = [...state.auswahl]
        .map((id) => state.listings.find((w) => w.id === id))
        .filter((w) => w && w.status !== neu)
        .map((w) => ({ id: w.id, status: w.status, quelle: w.status_quelle ?? null }));
      if (!vorher.length) return toast("Alle ausgewählten Wohnungen haben diesen Status schon.");
      if (!(await sicher(() => Promise.all(vorher.map((v) => api("/api/status", { id: v.id, status: neu })))))) return;
      vorher.forEach((v) => { const w = state.listings.find((x) => x.id === v.id); if (w) { w.status = neu; w.status_quelle = "manuell"; } });
      state.auswahl.clear(); zeichneTabelle(); ladeBadges();
      toast(`${vorher.length} Wohnung${vorher.length === 1 ? "" : "en"} auf „${STATUS[neu].label}“ gesetzt`, false, {
        label: "Rückgängig", fn: async () => {
          if (await sicher(() => Promise.all(vorher.map((v) => api("/api/status", { id: v.id, status: v.status, quelle: v.quelle }))), "Rückgängig gemacht")) {
            vorher.forEach((v) => { const w = state.listings.find((x) => x.id === v.id); if (w) { w.status = v.status; w.status_quelle = v.quelle; } });
            zeichneTabelle(); ladeBadges();
          }
        },
      });
    });
  }
  $("#auswahl-zahl").textContent = `${n} ausgewählt`;
}
/* Score-Erklärung: Bausteine mit erreichten und möglichen Punkten aus der Scoring-Engine. */
const SCORE_TEILE = {
  groesse_zimmer: ["Größe & Zimmer", "Nähe zu deiner Wunschgröße und Zimmerzahl"],
  inserat_frische: ["Frische des Inserats", "Neue Inserate haben bessere Chancen"],
  nebenkosten: ["Nebenkosten", "Niedrige Nebenkosten geben mehr Punkte"],
  ausstattung: ["Ausstattung", "Balkon, Aufzug, Einbauküche und Ähnliches"],
  genossenschaftsanteil: ["Genossenschaftsanteil", "Je niedriger der Anteil, desto besser"],
  wbs_bonus: ["WBS-Bonus", "WBS-Wohnung und du hast einen WBS"],
  privater_vermieter_bonus: ["Private Vermietung", "Bonus bei privaten Vermieter:innen"],
};
function scoreDialog(id) {
  const w = state.listings.find((x) => x.id === id);
  if (!w) return;
  const det = w.score_details || {}, max = state.scoreMax || {};
  const zahl = (n) => (Math.round(n * 10) / 10).toLocaleString("de-DE");
  const teile = Object.entries(SCORE_TEILE).filter(([k]) => k in det || k in max);
  const summe = teile.reduce((a, [k]) => a + (Number(det[k]) || 0), 0);
  const maxSumme = teile.reduce((a, [k]) => a + (Number(max[k]) || 0), 0);
  const mod = Number(det.stadtteil_modifier) || 0;
  const zeile = (titel, info, wert, moeglich) => {
    const anteil = moeglich ? Math.max(0, Math.min(1, wert / moeglich)) : 0;
    return `<div class="se-zeile ${wert ? "" : "null"}"><dt>${esc(titel)}<span>${esc(info)}</span></dt>
      <div class="se-balken" aria-hidden="true"><span style="transform:scaleX(${anteil})"></span></div>
      <dd><b>${zahl(wert)}</b>${moeglich ? ` / ${zahl(moeglich)}` : ""}</dd></div>`;
  };
  const inhalt = det.ausschlussgrund
    ? `<div class="hinweis bad" style="margin:0">${ICON.alert}<div><b>Aussortiert:</b> ${esc(det.ausschlussgrund)}. Deshalb steht der Score auf 0.</div></div>`
    : teile.length && maxSumme ? `
      <dl class="se-liste">${teile.map(([k, [t, i]]) => zeile(t, i, Number(det[k]) || 0, Number(max[k]) || 0)).join("")}</dl>
      <p class="small muted se-summe">${zahl(summe)} von ${zahl(maxSumme)} Punkten = ${zahl(maxSumme ? summe / maxSumme * 100 : 0)} %${mod ? `, dazu ${mod > 0 ? "+" : ""}${zahl(mod)} für den Stadtteil ${esc(w.stadtteil || "")}` : ""}. Ergebnis gedeckelt auf 0–100.</p>`
    : `<p class="muted" style="margin:0">Für diese Wohnung liegt noch keine Aufschlüsselung vor. Sie entsteht beim nächsten Suchlauf.</p>`;
  dialog(`
    <div class="dialog-body">
      <div class="se-kopf"><span class="score-mini ${scoreKlasse(w.score ?? 0)}">${w.score != null ? Math.round(w.score) : "–"}</span>
        <div><h2>Warum dieser Score?</h2><p class="small muted" style="margin:2px 0 0">${esc(w.title)}${det.tier ? ` · Einstufung „${esc(det.tier)}“` : ""}</p></div></div>
      ${inhalt}
      <p class="small muted" style="margin:0">Ab 70 gilt eine Wohnung als gut passend, ab 50 als mittel. Wohnungen über deiner Warmmiete-Obergrenze werden aussortiert.</p>
    </div>
    <div class="dialog-foot"><button class="btn" data-schliessen>Schließen</button><button class="btn btn-primary" data-mail="${w.id}" data-schliessen>${ICON.mail}Anfrage schreiben</button></div>`);
}
function mailDialog(id) {
  const w = state.listings.find((x) => x.id === id) || { id };
  const jobcenterVorschlag = state.profilKurz?.mietuebernahme === "ja";
  dialog(`
    <div class="dialog-body">
      <h2>Anfrage per Apple Mail</h2>
      <p class="muted" style="margin:0">${esc(w.title || "")}</p>
      <label class="feld">Empfänger <span class="feld-hinweis">${w.kontakt_email ? "(aus dem Inserat, änderbar)" : "(optional)"}</span><input id="m-an" type="email" placeholder="vermietung@…" autocomplete="off" value="${esc(w.kontakt_email || "")}"></label>
      ${w.kontakt_email ? "" : `<div class="hinweis info" style="margin:0">${ICON.alert}<div>Diese Quelle nennt keine Mailadresse. Nutze das Kontaktformular im Inserat.
        <div style="margin-top:8px"><a class="btn btn-sm" href="${safeUrl(w.link)}" target="_blank" rel="noopener">${ICON.ext}Inserat öffnen</a></div></div></div>`}
      <label class="toggle"><input type="checkbox" id="m-beworben" checked>Status danach auf „angefragt“ setzen</label>
      <label class="toggle"><input type="checkbox" id="m-jobcenter" ${jobcenterVorschlag ? "checked" : ""}>Satz zur Mietübernahme durch das Jobcenter anfügen</label>
      <p class="small muted" style="margin:0">Der Text kommt aus deiner Mail-Vorlage im Profil. Apple Mail öffnet einen Entwurf – abschicken tust du selbst.</p>
    </div>
    <div class="dialog-foot"><button class="btn" data-schliessen>Abbrechen</button><button class="btn btn-primary" id="m-los">${ICON.mail}Apple Mail öffnen</button></div>`, (d) => {
    $("#m-los", d).addEventListener("click", async () => {
      const r = await sicher(() => api("/api/mail", { id, empfaenger: $("#m-an", d).value, als_beworben: $("#m-beworben", d).checked, jobcenter_hinweis: $("#m-jobcenter", d).checked }), "Entwurf in Apple Mail geöffnet");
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
      ${t.quelle_datei ? `<button class="icon-btn klein" data-oeffnen="${esc(t.quelle_datei)}" aria-label="Importierte Datei öffnen" title="Importierte Datei öffnen">${ICON.doc}</button>` : ""}
      <button class="btn btn-sm" data-erledigt="${t.id}" data-wert="${t.erledigt ? 0 : 1}">${t.erledigt ? "Wieder öffnen" : `${ICON.check}Erledigt`}</button>
      <button class="icon-btn klein gefahr" data-termin-loeschen="${t.id}" aria-label="Termin „${esc(t.titel)}“ aus der Liste entfernen" title="Aus der Liste entfernen (Kalender bleibt unverändert)">${ICON.trash}</button>
    </div>`;
  $("#view").innerHTML = `
    <div class="grid grid-2">
      <div class="grid">
        <div class="card">
          <div class="card-head"><h2>Mail oder Exposé importieren</h2></div>
          <label class="dropzone" id="drop">${ICON.upload}<span>PDF, PNG, JPG oder .eml hier ablegen oder klicken<br><span class="small">Adresse, Datum, Kontakt, Telefon und Wohnungsdetails werden ausgelesen</span></span>
            <input type="file" id="imp-datei" class="nur-sr" accept=".pdf,.png,.jpg,.jpeg,.heic,.eml,.txt"></label>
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
    drop.querySelector("span").innerHTML = `<span class="spinner"></span> ${esc(datei.name)} wird ausgelesen …`;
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
  if (sc.laeuft) return `<span class="spinner"></span> ${esc(sc.schritt || "läuft …")}`;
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
    `<select id="scan-tage" aria-label="Zeitraum des Scans"><option value="7">letzte 7 Tage</option><option value="14">letzte 14 Tage</option><option value="30">letzte 30 Tage</option></select>
     <button class="btn btn-primary" data-scan>${ICON.search}Postfach &amp; Ordner durchsuchen</button>`);
  const d = await api("/api/historie");
  state.verlauf = d.vorgaenge;
  const f = state.vFilter ??= { q: "", stand: "", allgemein: false };
  $("#view").innerHTML = `
    <div class="card"><div id="scan-status" class="small">${scanText(d.scan)}</div>
      <p class="small muted" style="margin:8px 0 0">Durchsucht Gmail (Eingang &amp; Ausgang, nur lesend) und neue PDFs, Word-Dokumente, RTF und Bilder im Ordner „Wohnungssuche 2026“.
      Zukünftige Besichtigungen und Fristen landen automatisch im Follow-up.</p></div>
    <div class="filterbar">
      <input type="search" id="v-q" placeholder="Adresse, Vermietung, Absagegrund …" aria-label="Verlauf durchsuchen" aria-keyshortcuts="/" value="${esc(f.q)}">
      <select id="v-stand" aria-label="Nach Stand filtern"><option value="">alle Stände</option>${Object.entries(PHASE).map(([k, p]) => `<option value="${k}" ${f.stand === k ? "selected" : ""}>${esc(p.label)}</option>`).join("")}</select>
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
      <td class="titel"><button type="button" class="zeile-btn" data-v-oeffnen="${i}">${esc(v.adresse || "Adresse unbekannt")}</button><div class="small muted">${v.ereignisse.length} Fundstelle${v.ereignisse.length === 1 ? "" : "n"} · zuletzt ${fmtDatum(v.letzte_aktivitaet, false)}</div></td>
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
/* Felder: [schlüssel, label, art?, hinweis?]. Art "janein" = Auswahl statt Freitext.
   Einkommen ist bewusst neutral formuliert: Gehalt, Bürgergeld, Förderung – alles ist legitim. */
const PROFIL_FELDER = [
  ["Persönliches", [["vorname", "Vorname"], ["nachname", "Nachname"], ["geburtsdatum", "Geburtsdatum"], ["familienstand", "Familienstand"]]],
  ["Kontakt", [["strasse", "Straße & Nr."], ["plz", "PLZ"], ["ort", "Ort"], ["telefon", "Telefon", "tel"], ["email", "E-Mail", "email"]]],
  ["Einkommen & Tätigkeit", [["beruf", "Tätigkeit", "", "z. B. Weiterbildung zum Digital Sales Manager"], ["einkommensart", "Einkommensart", "", "z. B. Gehalt, Bürgergeld, Weiterbildungsförderung"],
    ["arbeitgeber", "Arbeitgeber oder Träger", "", "optional"], ["beschaeftigt_seit", "Seit", "", "optional"], ["netto_einkommen", "Monatliches Einkommen netto (€)", "", "optional"]]],
  ["Haushalt & Wunsch", [["personen", "Personen im Haushalt"], ["haustiere", "Haustiere", "janein"], ["raucher", "Raucher", "janein"], ["einzug_ab", "Einzug ab"], ["aktueller_vermieter", "Aktueller Vermieter"]]],
  ["WBS", [["wbs_vorhanden", "WBS vorhanden", "janein"], ["wbs_gueltig_bis", "WBS gültig bis"], ["wbs_raeume", "WBS-Räume"]]],
  ["Jobcenter", [["kdu_warm", "Mietobergrenze warm (€)", "", "angemessene Kosten der Unterkunft laut Bescheid"],
    ["mietuebernahme", "Jobcenter übernimmt die Miete", "janein", "steuert den Satz zur Mietübernahme in Anfragen"]],
    "Optional. Mit der Obergrenze markiert die Ergebnistabelle Wohnungen, die darüber liegen."],
];
const PLATZHALTER = ["titel", "adresse", "link", "vorname", "nachname", "telefon", "email", "ueber_mich", "personen", "einzug_ab", "beruf", "jobcenter_satz"];
function profilFeld([k, l, art, hinweis], p) {
  const wert = p[k] ?? "";
  const hid = hinweis ? ` aria-describedby="h-${k}"` : "";
  const h = hinweis ? `<span class="small muted feld-hinweis" id="h-${k}">${esc(hinweis)}</span>` : "";
  if (art === "janein") {
    const opts = ["nein", "ja", ...(wert && !["ja", "nein"].includes(wert) ? [wert] : [])];
    return `<label class="feld">${l}<select name="${k}"${hid}>${opts.map((o) => `<option ${o === wert ? "selected" : ""}>${esc(o)}</option>`).join("")}</select>${h}</label>`;
  }
  return `<label class="feld">${l}<input name="${k}" type="${art || "text"}" value="${esc(wert)}"${hid}>${h}</label>`;
}
function unterlagenHtml(kategorien, abgewaehlt = new Set()) {
  return kategorien.map((k) => `<div class="unt-kat">
    <div class="unt-kopf"><b>${esc(k.label)}</b><label class="btn btn-sm">${ICON.upload}Hochladen<input type="file" class="nur-sr" data-upload="${k.kategorie}" accept=".pdf,.png,.jpg,.jpeg" multiple aria-label="${esc(k.label)} hochladen"></label></div>
    ${k.dateien.map((f) => `<div class="unt-datei"><input type="checkbox" data-mappe="${esc(f.pfad)}" ${abgewaehlt.has(f.pfad) ? "" : "checked"} aria-label="${esc(f.name)} in die Bewerbungsmappe"><span class="name" title="${esc(f.name)}">${esc(f.name)}</span>
      <button class="icon-btn klein" data-oeffnen="${esc(f.pfad)}" aria-label="${esc(f.name)} öffnen" title="Öffnen">${ICON.ext}</button>
      <button class="icon-btn klein gefahr" data-unt-loeschen="${esc(f.pfad)}" aria-label="${esc(f.name)} in den Papierkorb" title="In den Papierkorb">${ICON.trash}</button></div>`).join("") || '<span class="small muted">noch keine Datei</span>'}
  </div>`).join("");
}
function mappenHtml(mappen) {
  return mappen.length ? `<div class="liste">${mappen.slice(0, 5).map((m) => `<div class="unt-datei"><span class="name">${esc(m.split("/").pop())}</span><button class="icon-btn klein" data-oeffnen="${esc(m)}" aria-label="Mappe ${esc(m.split("/").pop())} öffnen" title="Öffnen">${ICON.ext}</button></div>`).join("")}</div>` : "";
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
          ${PROFIL_FELDER.map(([titel, felder, info]) => `<div class="card"><div class="card-head"><h2>${titel}</h2></div>${info ? `<p class="small muted" style="margin:-4px 0 12px">${esc(info)}</p>` : ""}<div class="form-grid">
            ${felder.map((f) => profilFeld(f, p)).join("")}</div></div>`).join("")}
          <div class="card"><div class="card-head"><h2>Texte</h2></div><div class="form-grid">
            <label class="feld voll">Über mich (für Mail und Deckblatt)<textarea name="ueber_mich" rows="4">${esc(p.ueber_mich)}</textarea></label>
            <label class="feld voll">Mail-Vorlage für Anfragen<textarea name="mail_vorlage" rows="12" aria-describedby="platzhalter">${esc(p.mail_vorlage)}</textarea>
              <span class="platzhalter" id="platzhalter">Platzhalter: ${PLATZHALTER.map((x) => `<code>{${x}}</code>`).join("")}</span>
              <span class="small muted feld-hinweis">{jobcenter_satz} bleibt leer, außer du hakst den Satz beim Anfragen an. Ohne Platzhalter steht er vor der Grußformel.</span></label>
          </div></div>
          <div class="speichern-fuss"><span class="ungespeichert" id="p-ungespeichert" hidden>${ICON.alert}Nicht gespeichert</span><button type="submit" class="btn btn-primary">${ICON.save}Profil speichern</button></div>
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
  const pForm = $("#p-form");
  let pStand = JSON.stringify(Object.fromEntries(new FormData(pForm)));
  const pMarkieren = () => { $("#p-ungespeichert").hidden = !state.ungespeichert(); };
  state.ungespeichert = () => JSON.stringify(Object.fromEntries(new FormData(pForm))) !== pStand;
  pForm.addEventListener("input", pMarkieren);
  pForm.addEventListener("change", pMarkieren);
  const pSpeichern = async (ev) => {
    ev?.preventDefault();
    const daten = Object.fromEntries(new FormData(pForm));
    if (!(await sicher(() => api("/api/profil", daten), "Profil gespeichert"))) return false;
    pStand = JSON.stringify(daten); pMarkieren(); ladeBadges();
    return true;
  };
  state.profilSpeichern = () => pSpeichern();
  $("#p-speichern").addEventListener("click", pSpeichern);
  pForm.addEventListener("submit", pSpeichern);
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
  const el = e.target.closest("[data-suchlauf],[data-abbrechen],[data-mail],[data-score],[data-oeffnen],[data-termin-fuer],[data-erledigt],[data-termin-loeschen],[data-unt-loeschen]");
  if (!el) return;
  const ds = el.dataset;
  if (ds.suchlauf !== undefined) starteSuchlauf();
  else if (ds.abbrechen !== undefined) stoppeSuchlauf();
  else if (ds.score) scoreDialog(+ds.score);
  else if (ds.mail) {
    if (!state.listings.length || !state.profilKurz) {
      const d = await sicher(() => api("/api/listings"));
      if (!d) return;
      state.listings = d.listings; state.profilKurz = d.profil || {}; state.scoreMax = d.score_max || {};
    }
    mailDialog(+ds.mail);
  } else if (ds.oeffnen) await sicher(() => api("/api/oeffnen", { pfad: ds.oeffnen }));
  else if (ds.terminFuer) terminDialog({ listing_id: +ds.terminFuer });
  else if (ds.erledigt) { await sicher(() => api("/api/termin/aendern", { id: +ds.erledigt, erledigt: ds.wert === "1" })); renderFollowup(); }
  else if (ds.terminLoeschen) {
    if (await bestaetigen("Termin entfernen?", "Der Termin verschwindet aus dieser Liste. Ein Eintrag im Apple-Kalender bleibt bestehen.", { ja: "Entfernen", gefahr: true })) {
      await sicher(() => api("/api/termin/aendern", { id: +ds.terminLoeschen, loeschen: true }), "Termin entfernt");
      renderFollowup();
    }
  } else if (ds.untLoeschen) {
    if (await bestaetigen("Datei in den Papierkorb legen?", "Du kannst sie im Finder aus dem Papierkorb zurückholen.", { ja: "In den Papierkorb", gefahr: true })) {
      await sicher(() => api("/api/unterlagen/loeschen", { pfad: ds.untLoeschen }), "In den Papierkorb gelegt");
      await refreshUnterlagen();
    }
  }
});
document.addEventListener("change", async (e) => {
  const sel = e.target.closest("[data-status]");
  if (!sel) return;
  const id = +sel.dataset.status, vorher = sel.dataset.vorher, neu = sel.value;
  const setzen = (wert, quelle) => {
    const w = state.listings.find((x) => x.id === id);
    if (w) { w.status = wert; w.status_quelle = quelle ?? null; }
    sel.value = wert; sel.dataset.vorher = wert;
    sel.closest("tr")?.classList.toggle("aus", wert === "aussortiert");
    ladeBadges();
  };
  const r = await sicher(() => api("/api/status", { id, status: neu }));
  if (r) {
    setzen(neu, "manuell");
    /* Rückgängig stellt auch die Herkunft wieder her (auto/manuell) – sonst
       würde ein automatischer Ausschluss dauerhaft zu einem manuellen. */
    const alt = r.vorher || { status: vorher, status_quelle: null };
    toast(`Status: ${STATUS[neu]?.label ?? neu}`, false, vorher ? {
      label: "Rückgängig", fn: async () => { if (await sicher(() => api("/api/status", { id, status: alt.status, quelle: alt.status_quelle }), "Rückgängig gemacht")) setzen(alt.status, alt.status_quelle); },
    } : null);
  } else sel.value = vorher;
});

/* ---------- Seitenleiste, Tastenkürzel ---------- */
$("#menu-btn").addEventListener("click", () => ($("#sidebar").classList.contains("offen") ? sidebarZu() : sidebarAuf()));
$("#sidebar-schleier").addEventListener("click", () => { sidebarZu(); $("#menu-btn").focus(); });
window.addEventListener("hashchange", () => route({ fokus: true }));

const KUERZEL_VIEWS = ["dashboard", "finden", "ergebnisse", "followup", "verlauf", "profil"];
function kuerzelDialog() {
  dialog(`<div class="dialog-body"><h2>Tastenkürzel</h2><dl class="kuerzel">
      <dt><kbd>1</kbd> … <kbd>6</kbd></dt><dd>Bereich wechseln (Dashboard, Finden, Ergebnisse, Follow-up, Verlauf, Profil)</dd>
      <dt><kbd>/</kbd></dt><dd>Suchfeld der Ansicht fokussieren</dd>
      <dt><kbd>s</kbd></dt><dd>Suchlauf starten</dd>
      <dt><kbd>Esc</kbd></dt><dd>Dialog oder Menü schließen</dd>
      <dt><kbd>?</kbd></dt><dd>Diese Übersicht</dd></dl></div>
    <div class="dialog-foot"><button class="btn" data-schliessen>Schließen</button></div>`, null, { schmal: true });
}
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && sidebarZu()) { $("#menu-btn").focus(); return; }
  const ziel = e.target;
  if (e.metaKey || e.ctrlKey || e.altKey || ziel.closest("input, textarea, select, [contenteditable]") || $("dialog[open]")) return;
  if (e.key === "/") {
    const feld = $("#view input[type=search]");
    if (feld) { e.preventDefault(); feld.focus(); feld.select(); }
  } else if (e.key === "?") {
    e.preventDefault(); kuerzelDialog();
  } else if (e.key === "s" && !state.lauf?.laeuft) {
    e.preventDefault(); starteSuchlauf();
  } else if (/^[1-6]$/.test(e.key)) {
    location.hash = "#" + KUERZEL_VIEWS[+e.key - 1];
  }
});
$("#kuerzel-btn")?.addEventListener("click", kuerzelDialog);

(async function start() {
  try {
    await ladeStatus();
    route();
    if (state.lauf.laeuft) beobachteLauf();
  } catch (e) {
    $("#view").innerHTML = `<div class="card leer">Server nicht erreichbar: ${esc(e.message)}<br>Starte die App „ApartmentHunter“ auf dem Schreibtisch.</div>`;
  }
})();
