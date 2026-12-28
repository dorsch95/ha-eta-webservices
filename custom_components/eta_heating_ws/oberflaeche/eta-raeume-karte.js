/**
 * ETA Räume - Dashboard-Karte der Integration ETA Web-Services.
 *
 * Für Heizungen mit Einzelraumregelung: eine Tabelle mit einer Zeile je
 * Raum, seiner Temperatur, seinem Sollwert und ob sein Ventil offen ist.
 * Darüber steht der gemeinsame Heizkreis. Ein Tipp auf einen Raum öffnet
 * den Verlauf seiner Temperatur. Wo die Heizung es zulässt, stellt man den
 * Sollwert mit zwei Tasten. Welche Räume es gibt, sagt die Integration,
 * siehe raeume.py. Home Assistant lädt die Karte in jedem Dashboard von
 * selbst.
 */

const KARTE = "eta-raeume-karte";
const NEU_FRAGEN_NACH = 300000;
const SENDEN_NACH = 900;
const WUNSCH_GILT = 30000;
const ZU_KALT_AB = 1;

const TEXTE = {
  de: {
    titel: "Räume",
    laden: "Räume werden geladen …",
    keine: "Diese Heizung regelt keine einzelnen Räume.",
    nicht_geladen: "Die Räume ließen sich nicht laden. Die Karte versucht es weiter.",
    getrennt: "Keine Verbindung zur Heizung. Die Werte sind nicht aktuell.",
    heizt: (n, alle) => `${n} von ${alle} ${alle === 1 ? "Raum" : "Räumen"} ${n === 1 ? "heizt" : "heizen"}`,
    vorlauf: "Vorlauf",
    pumpe: "Pumpe",
    raum: "Raum",
    ist: "Ist",
    soll: "Soll",
    ventil: "Ventil",
    auf: "Auf",
    zu: "Zu",
    ein: "Ein",
    aus: "Aus",
    unbekannt: "–",
    kaelter: "kälter",
    waermer: "wärmer",
    zu_kalt: "unter dem Sollwert",
    abgelehnt: "Die Heizung hat den Sollwert nicht übernommen.",
    karte_beschreibung: "Alle Räume einer Einzelraumregelung in einer Tabelle.",
    feld_titel: "Titel",
    feld_nur_ansehen: "Nur ansehen",
  },
  en: {
    titel: "Rooms",
    laden: "Loading rooms …",
    keine: "This heating system does not control individual rooms.",
    nicht_geladen: "The rooms could not be loaded. The card keeps trying.",
    getrennt: "No connection to the heating system. The values are not up to date.",
    heizt: (n, alle) => `${n} of ${alle} ${alle === 1 ? "room" : "rooms"} heating`,
    vorlauf: "Flow",
    pumpe: "Pump",
    raum: "Room",
    ist: "Actual",
    soll: "Target",
    ventil: "Valve",
    auf: "Open",
    zu: "Closed",
    ein: "On",
    aus: "Off",
    unbekannt: "–",
    kaelter: "cooler",
    waermer: "warmer",
    zu_kalt: "below the target",
    abgelehnt: "The heating system did not accept the target temperature.",
    karte_beschreibung: "All rooms of an individual room control in one table.",
    feld_titel: "Title",
    feld_nur_ansehen: "View only",
  },
};

const STIL = `
  :host { display: block; --akzent: #ff9b00; --auf-akzent: #1a1c20; --kalt: #2f7fd0; }
  :host([dunkel]) { --kalt: #7db7f0; }
  ha-card { display: block; padding: 16px; container-type: inline-size; }
  h2 { margin: 0; font-size: 18px; font-weight: 500; line-height: 1.3; color: var(--primary-text-color); }
  .lage { margin: 4px 0 0; font-size: 13px; line-height: 1.5; color: var(--secondary-text-color); }
  .lage span { white-space: nowrap; }
  .hinweis { margin: 12px 0 0; padding: 10px 12px; border-radius: 12px; font-size: 14px; line-height: 1.4;
    color: var(--primary-text-color); background: color-mix(in srgb, currentColor 8%, transparent); }
  table { width: 100%; margin-top: 10px; border-collapse: collapse; font-size: 14px; color: var(--primary-text-color); }
  th { padding: 6px 7px; font-size: 12px; font-weight: 400; text-align: right; white-space: nowrap; color: var(--secondary-text-color); }
  th:first-child, td:first-child { padding-left: 0; text-align: left; }
  th:last-child, td:last-child { padding-right: 0; text-align: center; }
  .mitte { text-align: center; }
  tr + tr td, tbody tr:first-child td { border-top: 1px solid var(--divider-color, rgba(127,127,127,.2)); }
  td { height: 46px; padding: 0 7px; text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
  td.name { width: 100%; max-width: 0; }
  td.name button { display: block; width: 100%; min-height: 44px; padding: 0; border: 0; background: none; color: inherit;
    font: inherit; font-weight: 500; text-align: left; cursor: pointer; }
  td.name span { display: -webkit-box; overflow: hidden; -webkit-box-orient: vertical; -webkit-line-clamp: 2; white-space: normal; overflow-wrap: anywhere; line-height: 1.25; }
  td.ist.kalt { color: var(--kalt); font-weight: 600; }
  .stellen { display: inline-flex; align-items: center; gap: 2px; }
  .stellen b { min-width: 34px; font-weight: 500; text-align: center; }
  .stellen button { display: grid; place-items: center; width: 36px; height: 36px; padding: 0; border: 0; border-radius: 50%;
    background: color-mix(in srgb, currentColor 9%, transparent); color: inherit; cursor: pointer; }
  .stellen button:disabled { opacity: .35; cursor: default; }
  .stellen svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 2.2; stroke-linecap: round; }
  .ventil { display: inline-block; min-width: 34px; padding: 3px 8px; border-radius: 10px; font-size: 13px; text-align: center;
    color: var(--secondary-text-color); }
  .ventil.offen { background: var(--akzent); color: var(--auf-akzent); font-weight: 500; }
  button:focus-visible { outline: 2px solid var(--akzent); outline-offset: 1px; border-radius: 8px; }
  .getrennt { opacity: .5; }
  @container (max-width: 330px) {
    .stellen button { width: 32px; height: 32px; }
    .ventil { min-width: 26px; padding: 3px 5px; }
    th, td { padding-left: 4px; padding-right: 4px; }
    table { font-size: 13px; }
  }
`;

const ICON = {
  minus: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14"/></svg>`,
  plus: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M12 5v14"/></svg>`,
};

const e = (text) =>
  String(text ?? "").replace(
    /[&<>"']/g,
    (zeichen) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[zeichen]
  );

function sprache(code) {
  return String(code || "de").toLowerCase().startsWith("de") ? "de" : "en";
}

/** Der Zustand einer Entität als Zahl, oder null ohne gültigen Wert. */
function zahl(stand) {
  const wert = stand && stand.state !== "" ? Number(stand.state) : NaN;
  return Number.isFinite(wert) ? wert : null;
}

class EtaRaeumeKarte extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._anlagen = null;
    this._gefragt = 0;
    this._wunsch = {};
    this._fehler = "";
    this.shadowRoot.addEventListener("click", (ereignis) => this._klick(ereignis));
  }

  static getStubConfig() {
    return {};
  }

  static getConfigForm() {
    const t = TEXTE[sprache(document.querySelector("home-assistant")?.hass?.locale?.language || document.documentElement.lang)];
    return {
      schema: [
        { name: "titel", selector: { text: {} } },
        { name: "nur_ansehen", selector: { boolean: {} } },
      ],
      computeLabel: (feld) => t[`feld_${feld.name}`],
    };
  }

  setConfig(konfig) {
    this._konfig = konfig || {};
    this._letztes = null;
    this._zeichnen();
  }

  getCardSize() {
    return 2 + Math.ceil((this._anlagen || []).reduce((summe, anlage) => summe + anlage.raeume.length, 0) * 0.9);
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  set hass(hass) {
    this._hass = hass;
    this.toggleAttribute("dunkel", Boolean(hass?.themes?.darkMode));
    this._anmelden();
    if (Date.now() - this._gefragt > NEU_FRAGEN_NACH) this._laden();
    this._zeichnen();
  }

  get _t() {
    return TEXTE[sprache(this._hass?.locale?.language || this._hass?.language)];
  }

  connectedCallback() {
    this._anmelden();
  }

  disconnectedCallback() {
    this._abmelden?.then((fertig) => fertig?.()).catch(() => {});
    this._abmelden = null;
  }

  /** Meldet die Integration eine geänderte Einrichtung, fragt die Karte sofort neu. */
  _anmelden() {
    if (this._abmelden || !this.isConnected || !this._hass?.connection?.subscribeMessage) return;
    this._abmelden = this._hass.connection
      .subscribeMessage(() => this._laden(), { type: "eta_heating_ws/aenderungen" })
      .catch(() => null);
  }

  async _laden() {
    if (!this._hass?.callWS) return;
    this._gefragt = Date.now();
    try {
      const antwort = await this._hass.callWS({ type: "eta_heating_ws/raeume" });
      this._anlagen = antwort.anlagen;
      this._ladefehler = false;
    } catch (fehler) {
      this._ladefehler = true;
      this._gefragt = Date.now() - NEU_FRAGEN_NACH + 15000;
    }
    this._letztes = null;
    this._zeichnen();
  }

  _grad(wert) {
    if (wert === null) return this._t.unbekannt;
    return wert.toLocaleString(this._hass.locale?.language || "de", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  }

  /** Was eine Zeile zeigt. stellen: nur, wenn sich der Sollwert dieses Raums verstellen lässt. */
  _raum(raum) {
    const stand = (id) => (id ? this._hass.states[id] : undefined);
    const thermostat = stand(raum.thermostat), wunsch = this._wunsch[raum.thermostat];
    const gemeldet = thermostat ? zahl({ state: thermostat.attributes.temperature ?? "" }) : null;
    if (wunsch && !wunsch.zeitgeber && (wunsch.bis < Date.now() || Math.abs(wunsch.wert - (gemeldet ?? -99)) < 0.05)) delete this._wunsch[raum.thermostat];
    const soll = this._wunsch[raum.thermostat]?.wert ?? gemeldet ?? zahl(stand(raum.soll));
    const ist = zahl(stand(raum.temperatur)), ventil = zahl(stand(raum.ventil));
    const stellbar = thermostat && (thermostat.attributes.supported_features & 1) && soll !== null && !this._konfig.nur_ansehen;
    return {
      ...raum, ist, soll, ventil,
      offen: ventil !== null && ventil > 0,
      kalt: ist !== null && soll !== null && soll - ist >= ZU_KALT_AB,
      stellen: stellbar ? { min: thermostat.attributes.min_temp, max: thermostat.attributes.max_temp, schritt: thermostat.attributes.target_temp_step || 0.5 } : null,
      abgelehnt: thermostat?.attributes.nicht_uebernommen === true,
    };
  }

  _ventil(raum) {
    const t = this._t;
    if (raum.ventil === null) return t.unbekannt;
    return raum.ventil <= 0 ? t.zu : raum.ventil >= 100 ? t.auf : `${Math.round(raum.ventil)} %`;
  }

  _zeile(raum) {
    const t = this._t, { stellen } = raum;
    const taste = (richtung, wort, ziel, gesperrt) =>
      `<button type="button" data-aktion="soll" data-ziel="${e(raum.thermostat)}" data-wert="${ziel}" aria-label="${e(`${raum.name} ${wort}`)}" ${gesperrt ? "disabled" : ""}>${ICON[richtung]}</button>`;
    const soll = stellen
      ? `<span class="stellen" role="group" aria-label="${e(`${t.soll} ${raum.name}`)}">${taste("minus", t.kaelter, raum.soll - stellen.schritt, raum.soll - stellen.schritt < stellen.min)}<b>${this._grad(raum.soll)}</b>${taste("plus", t.waermer, raum.soll + stellen.schritt, raum.soll + stellen.schritt > stellen.max)}</span>`
      : this._grad(raum.soll);
    return `<tr data-raum="${e(raum.id)}"><td class="name"><button type="button" data-aktion="info" data-ziel="${e(raum.temperatur || raum.thermostat || "")}" title="${e(raum.name)}"><span>${e(raum.name)}</span></button></td><td class="ist ${raum.kalt ? "kalt" : ""}" ${raum.kalt ? `title="${e(t.zu_kalt)}" aria-label="${e(`${this._grad(raum.ist)}, ${t.zu_kalt}`)}"` : ""}>${this._grad(raum.ist)}</td><td class="mitte">${soll}</td><td><span class="ventil ${raum.offen ? "offen" : ""}">${e(this._ventil(raum))}</span></td></tr>`;
  }

  _anlage(anlage) {
    const t = this._t, stand = (id) => (id ? this._hass.states[id] : undefined);
    const raeume = anlage.raeume.map((raum) => this._raum(raum));
    const getrennt = stand(anlage.verbindung)?.state === "off";
    const vorlauf = zahl(stand(anlage.vorlauf)), pumpe = stand(anlage.pumpe)?.state;
    const bekannt = raeume.some((raum) => raum.ventil !== null);
    const lage = [
      bekannt ? t.heizt(raeume.filter((raum) => raum.offen).length, raeume.length) : "",
      vorlauf === null ? "" : `${t.vorlauf} ${this._grad(vorlauf)} °C`,
      pumpe === "Ein" || pumpe === "Aus" ? `${t.pumpe} ${pumpe === "Ein" ? t.ein : t.aus}` : "",
    ].filter(Boolean);
    const hinweis = getrennt ? t.getrennt : this._fehler || (raeume.some((raum) => raum.abgelehnt) ? t.abgelehnt : "");
    return `${this._anlagen.length > 1 ? `<h2>${e(anlage.titel)}</h2>` : ""}
      ${lage.length ? `<p class="lage">${lage.map((stueck) => `<span>${e(stueck)}</span>`).join(" · ")}</p>` : ""}
      ${hinweis ? `<p class="hinweis" role="status">${e(hinweis)}</p>` : ""}
      <table class="${getrennt ? "getrennt" : ""}"><thead><tr><th scope="col">${e(t.raum)}</th><th scope="col">${e(t.ist)} °C</th><th scope="col" class="mitte">${e(t.soll)} °C</th><th scope="col">${e(t.ventil)}</th></tr></thead><tbody>${raeume.map((raum) => this._zeile(raum)).join("")}</tbody></table>`;
  }

  _zeichnen() {
    if (!this._hass || !this._konfig) return;
    const t = this._t, anlagen = this._anlagen;
    const titel = this._konfig.titel ?? t.titel;
    const inhalt = anlagen === null
      ? `<p class="hinweis">${e(this._ladefehler ? t.nicht_geladen : t.laden)}</p>`
      : anlagen.length ? anlagen.map((anlage) => this._anlage(anlage)).join("") : `<p class="hinweis">${e(t.keine)}</p>`;
    const html = `<style>${STIL}</style><ha-card>${titel ? `<h2>${e(titel)}</h2>` : ""}${inhalt}</ha-card>`;
    if (html === this._letztes) return;
    const alt = this.shadowRoot.activeElement, merken = alt?.dataset?.aktion ? [alt.dataset.aktion, alt.dataset.ziel, alt.getAttribute("aria-label")] : null;
    this._letztes = html;
    this.shadowRoot.innerHTML = html;
    if (merken) [...this.shadowRoot.querySelectorAll(`[data-aktion="${merken[0]}"]`)].find((knopf) => knopf.dataset.ziel === merken[1] && knopf.getAttribute("aria-label") === merken[2])?.focus({ preventScroll: true });
  }

  _klick(ereignis) {
    const knopf = ereignis.composedPath().find((teil) => teil.dataset?.aktion);
    if (!knopf || knopf.disabled) return;
    if (knopf.dataset.aktion === "info") {
      if (knopf.dataset.ziel) this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: knopf.dataset.ziel } }));
      return;
    }
    this._stellen(knopf.dataset.ziel, Number(knopf.dataset.wert));
  }

  /** Mehrere Tipper hintereinander ergeben einen Befehl. Gezeigt wird der Wunsch sofort. */
  _stellen(id, wert) {
    clearTimeout(this._wunsch[id]?.zeitgeber);
    this._fehler = "";
    this._wunsch[id] = { wert, bis: Date.now() + WUNSCH_GILT, zeitgeber: setTimeout(() => this._senden(id, wert), SENDEN_NACH) };
    this._zeichnen();
  }

  async _senden(id, wert) {
    this._wunsch[id] = { wert, bis: Date.now() + WUNSCH_GILT, zeitgeber: null };
    try {
      await this._hass.callService("climate", "set_temperature", { entity_id: id, temperature: wert });
    } catch (fehler) {
      if (this._wunsch[id]?.wert === wert && !this._wunsch[id].zeitgeber) delete this._wunsch[id];
      this._fehler = fehler?.message || this._t.abgelehnt;
    }
    this._zeichnen();
  }
}

/**
 * Erst anmelden, wenn Home Assistant steht.
 *
 * Die Oberfläche ersetzt beim Start die Liste der Bausteine im Browser
 * (window.customElements) durch eine eigene. Was davor angemeldet wurde,
 * fände sie nicht mehr.
 */
customElements.whenDefined("home-assistant").then(() => {
  if (!customElements.get(KARTE)) customElements.define(KARTE, EtaRaeumeKarte);
});

window.customCards = window.customCards || [];
if (!window.customCards.some((karte) => karte.type === KARTE)) {
  window.customCards.push({
    type: KARTE,
    name: "ETA Räume",
    description: TEXTE[sprache(document.documentElement.lang)].karte_beschreibung,
    preview: false,
    documentationURL: "https://github.com/dorsch95/ha-eta-webservices#räume-auf-dem-dashboard",
  });
}
