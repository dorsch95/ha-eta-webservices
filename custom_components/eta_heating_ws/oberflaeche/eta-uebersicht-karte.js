/**
 * ETA Übersicht - Dashboard-Karte der Integration ETA Web-Services.
 *
 * Zeigt die Anlage in einer von drei Ansichten: als Kacheln, als
 * Anlagenbild mit Leitungen oder kompakt als Liste. Die Zeichnungen
 * bewegen sich, solange das Teil arbeitet - die Flamme im Kessel, die
 * Strömung im Puffer, der Fluss in den Leitungen.
 *
 * Die Messwerte kommen aus den Entitäten in Home Assistant. Welche Teile
 * die Anlage hat, welche Entität wozu gehört und wer woran hängt, liefert
 * der Websocket-Befehl der Integration, siehe uebersicht.py. Home
 * Assistant lädt die Karte in jedem Dashboard von selbst.
 */

const KARTE = "eta-uebersicht-karte";
const ZEITKARTE = "eta-zeitprogramm-karte";
const SEITE = "eta-seite";
const SEITE_ANSICHT = "eta-seite-ansicht";
const ANSICHTEN = ["kacheln", "anlagenbild", "kompakt"];
const NEU_FRAGEN_NACH = 300000;
const NOCHMAL_NACH = 15000;
const LEISTUNG_AB = 0.05;
const FLUSS_AB = 0.05;
const SOLL_SENDEN_NACH = 700;
const SOLL_WARTEN = 8000;
const DOPPELTIPP = 500;
/** Wie lange nach dem Quittieren dasteht, dass die Störung an der Heizung weiter ansteht, in Millisekunden. */
const QUITTUNG_ZEIGEN = 12000;
/** Ab dieser Menge in kg fragt das Fenster "Lieferung eintragen" noch einmal nach - gegen Tippfehler wie 60000 statt 6000. */
const UNGEWOEHNLICH_VIEL = 30000;
const NACHTRAG_AB_TAGEN = 31;
/** Bereiche, deren Fenster "Mehr Infos" nichts zum Stellen hat - nur diese öffnet die Karte mit "Nur ansehen", siehe _klick. */
const NUR_LESEN = ["sensor", "binary_sensor", "weather", "sun", "camera", "image"];
/** Das Formular "Wert fehlt / meine Anlage ist anders" auf GitHub, siehe _melden. */
const MELDEN_FORMULAR = "https://github.com/dorsch95/ha-eta-webservices/issues/new";
/** Die Kesseltypen im Fenster "Anlage melden", wörtlich wie in der Meldung, dahinter der Text der Karte, falls er übersetzt wird. Dieselben wie meldung.KESSELTYPEN. */
const MELDEN_KESSEL = [["Pellets"], ["Hackgut", "hackgut"], ["Stückholz", "stueckholz"], ["SH-TWIN"], ["kein Kessel", "kein"], ["anderer", "anderer"]];

const TEXTE = {
  de: {
    karte_beschreibung: "Die Anlage als Kacheln, als Anlagenbild mit Leitungen oder kompakt als Liste.",
    feld_titel: "Titel",
    feld_ansicht: "Ansicht",
    feld_anlage: "Anlage",
    feld_reihenfolge: "Reihenfolge der Teile",
    feld_eigene_im_bild: "Eigene Werte im Anlagenbild",
    hilfe_eigene_im_bild: "Über das Zahnrad an der Karte wählst du die Werte und je Wert, ob er immer dasteht oder erst beim Antippen. Im Anlagenbild ist wenig Platz: Ohne Auswahl hier erscheinen dort alle erst beim Antippen des Teils.",
    feld_nur_ansehen: "Nur ansehen",
    hilfe_nur_ansehen: "Blendet alle Bedienelemente aus, zum Beispiel für ein Tablet im Flur oder für Gäste. Die Werte bleiben sichtbar, ein Tipp öffnet weiterhin den Verlauf.",
    eigene_werte: "Eigene Werte",
    anpassen: "Karte anpassen",
    tipp: "Tipp auf das Bild",
    tipp_sonst: "Öffnet den Messwert",
    tipp_oeffnet: "Öffnet",
    tipp_waehlen: "Ändern",
    tipp_weg: "Wieder den Messwert öffnen",
    tipp_suchen: "Kamera oder anderes suchen",
    tipp_keine_kamera: "Home Assistant kennt noch keine Kamera. Alles andere findest du über die Suche.",
    eigene_teil: "Teil der Anlage",
    eigene_dazu: "Wert hinzufügen",
    eigene_suchen: "Name suchen",
    eigene_entfernen: "Entfernen",
    eigene_leer: "Hier steht noch kein eigener Wert.",
    eigene_voll: "Mehr als drei Werte passen nicht. Entferne erst einen.",
    eigene_keine_treffer: "Nichts gefunden.",
    eigene_mehr: "Es gibt weitere Treffer. Tippe mehr vom Namen ein.",
    eigene_hinweis: "Bis zu drei Werte je Teil, zusätzlich zu den festen. Sie gelten für jede Karte dieser Heizung.",
    melden: "Anlage melden",
    melden_text: "Fehlt ein Wert oder ist deine Anlage anders? Der Knopf lädt die Diagnose-Datei herunter - die Adresse der Heizung ist darin geschwärzt - und öffnet GitHub mit einem ausgefüllten Formular. Dort ziehst du die Datei hinein. Das Issue ist öffentlich, du brauchst ein GitHub-Konto.",
    melden_titel: "Meine Anlage: ",
    melden_fehler: "Die Diagnose-Datei ließ sich nicht herunterladen",
    melden_wege: "Fehlt ein Wert oder ist deine Anlage anders? Melde sie hier, damit die Integration daran angepasst werden kann. Vor dem Senden siehst du den vollständigen Inhalt. Der Weg über GitHub ist öffentlich und braucht ein Konto.",
    melden_github: "Über GitHub",
    melden_laedt: "Die Meldung wird zusammengestellt …",
    melden_kessel: "Kesseltyp",
    melden_waehlen: "Bitte wählen",
    melden_kessel_hackgut: "Hackgut",
    melden_kessel_stueckholz: "Stückholz",
    melden_kessel_kein: "kein Kessel",
    melden_kessel_anderer: "anderer",
    melden_modell: "Modell (freiwillig)",
    melden_modell_beispiel: "z. B. ePE 20",
    melden_software: "Softwareversion der Heizung (freiwillig)",
    melden_software_hilfe: "Am Display der Heizung unter Werkzeugkasten → Software → Versionsübersicht.",
    melden_fehlt: "Was fehlt oder ist anders? (freiwillig)",
    melden_fehlt_beispiel: "z. B. Solar Leistung zeigt „-“",
    melden_inhalt: "Das wird gesendet",
    melden_inhalt_menue: "der Menübaum der Heizung mit {n} Einträgen",
    melden_inhalt_werte: "{n} Messwerte mit ihrem letzten Stand",
    melden_inhalt_alles: "alle {n} Werte und Einstellungen aus diesem Menü mit ihrer Einheit, dazu mögliche Zustände und Grenzen",
    melden_inhalt_alles_gleich: "alle Werte und Einstellungen aus diesem Menü mit ihrer Einheit, dazu mögliche Zustände und Grenzen",
    melden_inhalt_teil: "nur {n} Werte und Einstellungen aus diesem Menü mit ihrer Einheit",
    melden_liest: "Die Heizung wird vollständig ausgelesen. Du kannst das Formular inzwischen ausfüllen.",
    melden_liest_stand: "{n} von {gesamt} Werten gelesen",
    melden_liest_angaben: "Alle Werte sind gelesen. Mögliche Zustände: {n} von {gesamt}",
    melden_liest_beginn: "Das Auslesen beginnt …",
    melden_liest_wartet: "Die Heizung antwortet gerade nicht. Das Auslesen geht gleich weiter.",
    melden_liest_teil: "Die Heizung hat nicht alle Werte geliefert, gelesen sind {n} von {gesamt}. Am meisten hilft eine vollständige Meldung.",
    melden_liest_nicht: "Die Heizung hat beim Auslesen nicht geantwortet. Am meisten hilft eine vollständige Meldung.",
    melden_nochmal: "Noch einmal versuchen",
    melden_trotzdem: "Unvollständig melden",
    melden_liest_trotzdem: "Die Meldung enthält nur, was bisher gelesen wurde.",
    melden_gesperrt: "Senden ist möglich, sobald die Heizung vollständig ausgelesen ist.",
    melden_inhalt_anlage: "die eingerichteten Komponenten mit ihren Namen, ihrem Platz im Menü und dem Puffervolumen",
    melden_inhalt_nicht_verwendet: "die Werte der Temperaturfühler von Teilen, die im Menü der Heizung stehen, aber nicht eingerichtet sind",
    melden_inhalt_zeiten: "die Zeitprogramme mit ihren Uhrzeiten",
    melden_inhalt_version: "die Version der Integration und der Webservices",
    melden_inhalt_angaben: "deine Angaben oben",
    melden_inhalt_kennung: "eine zufällige Kennung, mit der sich die Meldung ersetzen und zurückziehen lässt",
    melden_vollstaendig: "Vollständigen Inhalt ansehen",
    melden_nicht: "Enthalten sind auch Namen und Zeiten, die an der Heizung eingestellt sind, zum Beispiel der Name eines Heizkreises. Nicht enthalten sind die Adresse der Heizung, die Verbrauchsprognose und alles Übrige aus Home Assistant.",
    melden_wohin: "Die Meldung geht verschlüsselt über einen Server bei Cloudflare an den Entwickler dieser Integration. Sie wird nicht veröffentlicht und dient nur dazu, die Integration anzupassen. Zurückziehen kannst du sie jederzeit über das Zahnrad der Karte.",
    melden_datenschutz: "Datenschutzhinweis",
    melden_zustimmen: "Ich stimme zu, dass dieser Inhalt gesendet wird.",
    melden_senden: "Senden",
    melden_sendet: "Wird gesendet …",
    melden_danke: "Vielen Dank, die Meldung ist angekommen.",
    melden_danke_mehr: "Zurückziehen kannst du sie jederzeit über das Zahnrad der Karte.",
    melden_hinweis: "Mit einer freiwilligen Meldung deiner Anlage hilfst du, die Integration an weitere Heizungen anzupassen - auch wenn bei dir alles passt. Vor dem Senden siehst du den vollständigen Inhalt.",
    melden_ansehen: "Ansehen",
    melden_nie: "Nicht mehr anzeigen",
    melden_zuletzt: "Gesendet am {datum}. Eine neue Meldung ersetzt die bisherige.",
    melden_offen: "Beim letzten Senden ist die Verbindung abgebrochen. Ob die Meldung angekommen ist, ist nicht bekannt.",
    melden_zurueckziehen: "Zurückziehen",
    melden_zurueckgezogen: "Die Meldung wird gelöscht.",
    melden_heizung: "Die Heizung antwortet gerade nicht. Eine Meldung ist erst möglich, wenn sie wieder erreichbar ist.",
    melden_nicht_gesendet: "Nicht gesendet",
    melden_nicht_zurueckgezogen: "Nicht zurückgezogen",
    melden_grund_zu_gross: "Die Meldung ist zu groß. Bitte melde die Anlage über GitHub.",
    melden_grund_unvollstaendig: "Die Meldung ist unvollständig. Bitte melde die Anlage über GitHub.",
    melden_grund_zu_oft: "Zu viele Versuche. Bitte versuche es morgen noch einmal.",
    melden_grund_geschlossen: "Zurzeit werden keine Meldungen angenommen. Bitte versuche es später oder melde die Anlage über GitHub.",
    melden_grund_keine_verbindung: "Home Assistant erreicht den Server nicht. Bitte prüfe die Internetverbindung.",
    melden_grund_ungewiss: "Die Verbindung ist abgebrochen. Ob die Meldung angekommen ist, ist nicht bekannt. Du kannst sie erneut senden oder zurückziehen.",
    melden_grund_ungewiss_zurueck: "Die Verbindung ist abgebrochen. Bitte versuche es noch einmal.",
    melden_grund_veraltet: "Der angezeigte Inhalt ist nicht mehr aktuell. Bitte öffne das Fenster noch einmal.",
    melden_grund_nicht_ausgelesen: "Die Heizung ist noch nicht vollständig ausgelesen. Bitte öffne das Fenster noch einmal.",
    melden_grund_zurueckgenommen: "Diese Nachricht wurde inzwischen zurückgenommen.",
    melden_grund_geschlossen_antwort: "Zurzeit werden keine Antworten angenommen. Bitte versuche es später noch einmal.",
    melden_grund_ungewiss_antwort: "Die Verbindung ist abgebrochen. Bitte versuche es noch einmal.",
    nachricht: "Antwort zu deiner Meldung",
    nachricht_mehrere: "{n} Nachrichten zu deiner Meldung",
    nachricht_lesen: "Zum Lesen antippen",
    nachricht_antwort: "Deine Antwort",
    nachricht_wohin: "Sie geht an den Entwickler dieser Integration und wird nicht veröffentlicht. Bitte nenne keine persönlichen Daten.",
    nachricht_senden: "Antwort senden",
    nachricht_ohne: "Nicht antworten",
    nachricht_gelesen: "Gelesen",
    nachricht_gesendet: "Vielen Dank, deine Antwort ist angekommen.",
    nachricht_keine: "Es gibt keine weiteren Nachrichten.",
    rueckfragen: "Rückfragen erlauben",
    rueckfragen_text: "Home Assistant sieht dann einmal am Tag nach, ob es eine Nachricht zu deiner Meldung gibt. Das kann eine Rückfrage sein oder der Hinweis, dass etwas behoben ist. Ob du antwortest, entscheidest du.",
    rueckfragen_frage: "Rückfragen zu deiner Meldung erlauben?",
    rueckfragen_ja: "Erlauben",
    rueckfragen_nein: "Nein, danke",
    rueckfragen_an: "Gespeichert. Home Assistant sieht einmal am Tag nach, ob es eine Nachricht zu deiner Meldung gibt.",
    rueckfragen_aus: "Gespeichert. Nachrichten zu deiner Meldung siehst du nur noch, wenn du dieses Fenster öffnest.",
    zurueck: "Zurück",
    eigene_hinweis_wann: "„Beim Antippen“ zeigt einen Wert erst, wenn das Teil angetippt wird - erkennbar am Pfeil. „Als Kurve“ zeigt ihn dann zusätzlich mit seinem Verlauf der letzten 24 Stunden.",
    eigene_wann: "Anzeigen",
    eigene_wann_immer: "Immer",
    eigene_wann_antippen: "Beim Antippen",
    eigene_wann_kurve: "Als Kurve",
    verlauf_24h: "Verlauf der letzten 24 Stunden",
    eigene_mehr_zeigen: "mehr",
    eigene_antippen: "Alle erst beim Antippen des Teils",
    eigene_immer: "Wie am Zahnrad gewählt",
    hilfe_reihenfolge: "Teile auswählen und in die gewünschte Reihenfolge ziehen. Was fehlt, folgt dahinter wie gewohnt. Im Anlagenbild gilt die Reihenfolge innerhalb einer Spalte.",
    ansicht_kacheln: "Kacheln",
    ansicht_anlagenbild: "Anlagenbild",
    ansicht_kompakt: "Kompakt",
    ansicht_kurz: "Bild",
    ansicht_wahl: "Ansicht",
    seitenleiste: "Seitenleiste öffnen",
    titel: "ETA Heizung",
    laedt: "Die Anlage wird gelesen …",
    keine_antwort: "Die Integration antwortet nicht. Die Karte versucht es gleich noch einmal.",
    keine_anlage: "Es ist keine ETA-Anlage eingerichtet.",
    anlage_wartet: "Keine Verbindung zur Heizung. Home Assistant versucht es weiter - die Karte erscheint, sobald sie antwortet.",
    anlage_fehlt: "Die in dieser Karte gewählte Anlage ist nicht geladen. Bitte in den Einstellungen der Karte prüfen.",
    aussentemperatur: "Außentemperatur",
    aussen: "Außen",
    stoerung: "Störung",
    keine_stoerung: "Keine Störung",
    quittieren: "Störung in Home Assistant quittieren",
    quittieren_zurueck: "Zurücknehmen",
    quittiert: "Nur in Home Assistant quittiert, an der Heizung steht sie weiter an.",
    quittiert_wo: "Zurücknehmen kannst du es in den Einstellungen hinter dem Zahnrad.",
    quittiert_kurz: "{n} quittiert",
    quittiert_titel: "Quittierte Störungen",
    quittiert_hinweis: "Sie sind nur in Home Assistant quittiert, an der Heizung stehen sie weiter an.",
    quittieren_fehler: "Das Quittieren in Home Assistant hat nicht geklappt.",
    hinweis_blockierschutz: "Die Heizung bewegt Pumpen und Mischer kurz, damit sie nicht festsitzen.",
    keine_verbindung: "Keine Verbindung zur Heizung",
    keine_verbindung_neben: "Die Werte kommen wieder, sobald sie antwortet.",
    seit: "seit",
    kessel: "Kessel",
    kesseltemperatur: "Kesseltemperatur",
    soll: "Soll",
    ruecklauf: "Rücklauf",
    druck: "Anlagendruck",
    o2: "Restsauerstoff",
    behaelter: "Tagesbehälter",
    aschebox: "Aschebox",
    aschebox_voll: "Voraussichtlich voll am {datum}",
    aschebox_voll_am: "Aschebox voll am",
    kessel_ein: "Kessel Ein",
    kessel_aus: "Kessel Aus",
    stueckholz_ein: "Stückholz Ein",
    stueckholz_aus: "Stückholz Aus",
    twin_ein: "TWIN Ein",
    twin_aus: "TWIN Aus",
    schalter_brennt: "Solange das Holz brennt, lässt sich der Stückholzkessel nicht ausschalten.",
    schalter_abgelehnt: "Die Heizung hat das Schalten nicht übernommen.",
    entaschen: "Entaschen",
    entaschen_stueckholz: "Entaschen Stückholz",
    entaschen_twin: "Entaschen TWIN",
    entaschen_vorgemerkt: "Entaschung wird nach Glutabbrand durchgeführt",
    aschebox_leeren: "Aschebox leeren",
    frage_plan: "Aschebox-Plan abbrechen?",
    plan_abbrechen: "Plan abbrechen",
    ja: "Ja",
    nein: "Nein",
    puffer: "Pufferspeicher",
    ladezustand: "Ladezustand",
    oben: "Oben",
    unten: "Unten",
    ladepumpe: "Ladepumpe",
    laden: "Laden",
    bereit: "Bereit",
    warmwasser: "Warmwasser",
    warmwasser_zustand: "Warmwasser Zustand",
    fwm: "Frischwassermodul",
    temperatur_modul: "WW-Temperatur",
    speichertemperatur: "Speichertemperatur",
    zirkulation: "Zirkulation",
    durchfluss: "Durchfluss",
    zirkulation_laeuft: "Zirkulation läuft",
    zapfung: "Zapfung läuft",
    warmwasser_im_puffer: "Warmwasser im Puffer",
    aus: "Aus",
    ein: "Ein",
    heizkreis: "Heizkreis",
    vorlauf: "Vorlauf",
    raum: "Raum",
    raum_soll: "Raum Soll",
    waermer: "wärmer",
    kaelter: "kälter",
    hoeher: "höher",
    niedriger: "niedriger",
    anforderung: "Anforderung",
    heizt: "Heizt",
    modus_automatik: "Auto",
    modus_heizen: "Heizen: Dauernd",
    modus_absenken: "Absenken: Dauernd",
    modus_aus: "Aus",
    modus_heizen_bis_absenkzeit: "Heizen: Bis zur nächsten Absenkzeit",
    modus_absenken_bis_heizzeit: "Absenken: Bis zur nächsten Heizzeit",
    taste_heizen: "Heizen",
    taste_absenken: "Absenken",
    frage_heizen: "Wie lange heizen?",
    frage_absenken: "Wie lange absenken?",
    bis_absenkzeit: "Bis zur nächsten Absenkzeit",
    bis_heizzeit: "Bis zur nächsten Heizzeit",
    dauernd: "Dauernd",
    betriebsart: "Betriebsart",
    lager: "Pelletlager",
    hackgutlager: "Hackgutlager",
    austragung: "Austragung",
    richtwert_heute: "Heute, Richtwert",
    stoker: "Stoker",
    vorrat: "Vorrat",
    von: "von",
    reicht_bis: "Reicht bis",
    warnung_ab: "Warnung ab",
    fassungsvermoegen: "Fassungsvermögen",
    solar: "Solar",
    leistung: "Leistung",
    kollektor: "Kollektor",
    kollektoren: "Kollektoren",
    ertrag_heute: "Ertrag heute",
    heute: "Heute",
    liefert: "Liefert",
    pvm: "PV-Heizmodul",
    partikelabscheider: "Partikelabscheider",
    brennwert: "Brennwert-WT",
    stueckholzbrenner: "Stückholzbrenner",
    pelletbrenner: "Pelletbrenner",
    hochspannung: "Hochspannung",
    strom: "Strom",
    netzteil: "Netzteil",
    rechts: "rechts",
    in_betrieb: "In Betrieb",
    heizstab: "Heizstab",
    speicher_oben: "Speicher oben",
    brenner: "Brenner",
    fremdwaerme: "Fremdwärme",
    fremderzeuger: "Fremderzeuger",
    gesperrt: "Gesperrt",
    gesperrt_kessel: "nur Stückholz",
    gesperrt_twin: "nur TWIN",
    frei: "Frei",
    unbekannt: "Unbekannt",
    kessel_sperre: "Kesselsperre",
    heizt_an: "Heizt an",
    schalter: "Schalter",
    sperrtemperatur: "Sperrtemperatur",
    sperrt_ab: "Sperrt ab",
    heizt_ab: "Heizt ab",
    sperrtemperatur_hinweis: "ab dieser Temperatur gilt er als heizend",
    nicht_verfuegbar: "gerade nicht verfügbar",
    speichert: "Speichert …",
    zustand: "Zustand",
    temperatur: "Temperatur",
    leistung_soll: "Leistung Soll",
    fernleitung: "Fernleitung",
    fernpumpe: "Fernpumpe",
    externe_anforderung: "Externe Anforderung",
    pumpe: "Pumpe",
    angefordert: "Angefordert",
    an_teil: "an",
    vorrat_niedrig: "Vorrat niedrig",
    vorrat_eintragen: "Bitte den Vorrat eintragen",
    bestellen_bis: "Bestellen bis",
    verbrauch_heute: "Verbrauch heute",
    schliessen: "Schließen",
    zeiten: "Zeiten einstellen",
    lieferung: "Lieferung eintragen",
    lager_einstellen: "Lager einstellen",
    heizkurve: "Heizkurve",
    kurve_minus10: "Vorlauf bei −10 °C",
    kurve_plus10: "Vorlauf bei +10 °C",
    vorlauf_absenkung: "Vorlauf Absenkung",
    vorlauf_absenkung_neben: "Differenz zur Tag-Temperatur",
    heizgrenze_heizen: "Heizgrenze Heizen",
    heizgrenze_absenken: "Heizgrenze Absenken",
    grenze_heizen: "Heizen",
    grenze_absenken: "Absenken",
    kurve_jetzt: "Bei {aussen} Außentemperatur ergibt die Heizkurve {vorlauf} Vorlauftemperatur.",
    kurve_ueber_grenze: "Die Außentemperatur von {aussen} liegt über der Heizgrenze. Im Heizbetrieb ist der Heizkreis abgeschaltet.",
    kurve_ansehen: "Nur Anzeige. Die Heizkurve lässt sich am Display der Heizung einstellen.",
    kurve_aussen: "Außentemperatur in °C",
    kurve_vorlauf: "Vorlauftemperatur in °C",
    saison: "Heizsaison",
    saison_seit: "Pelletverbrauch seit 1. Juli",
    saison_weniger: "{prozent} % weniger als letzte Saison zur gleichen Zeit",
    saison_mehr: "{prozent} % mehr als letzte Saison zur gleichen Zeit",
    saison_gleich: "Genauso viel wie letzte Saison zur gleichen Zeit",
    saison_weniger_ab: "{prozent} % weniger als letzte Saison, verglichen ab {datum}",
    saison_mehr_ab: "{prozent} % mehr als letzte Saison, verglichen ab {datum}",
    saison_gleich_ab: "Genauso viel wie letzte Saison, verglichen ab {datum}",
    saison_verbrauch: "Pellets in kg",
    saison_aussen: "Durchschnittliche Außentemperatur in °C",
    saison_bis_heute: "bis heute",
    saison_ganzer_monat: "ganzer Monat",
    saison_unvollstaendig: "nur teilweise aufgezeichnet",
    saison_vorjahr_heute: "Letzte Saison zur gleichen Zeit",
    saison_jetzt_ab: "Diese Saison ab {datum}",
    saison_vorjahr_ab: "Letzte Saison im selben Zeitraum",
    saison_vorjahr: "Letzte Saison insgesamt",
    saison_bereinigt: "Bei gleichem Wetter",
    saison_bereinigt_neben: "Differenz zum Vorjahr",
    saison_tabelle: "Als Tabelle anzeigen",
    saison_monat: "Monat",
    saison_rechnet: "Home Assistant ist gerade erst gestartet. Bitte öffne das Fenster in einigen Minuten noch einmal.",
    saison_seit_hackgut: "Hackgutverbrauch seit 1. Juli",
    saison_verbrauch_hackgut: "Hackgut in {einheit}",
    saison_richtwert: "Die Heizung wiegt das Hackgut nicht, die Mengen sind deshalb Richtwerte. Mit dem Korrekturfaktor am Gerät Kessel kannst du sie anpassen.",
    saison_richtwert_m3: "Die Kubikmeter sind aus der Laufzeit der Austragschnecke gerechnet und deshalb Richtwerte. Mit dem Korrekturfaktor am Gerät Kessel kannst du sie anpassen.",
    saison_leer: "Es ist noch kein Verbrauch aufgezeichnet. Die ersten Werte erscheinen etwa eine Stunde nach der Einrichtung.",
    saison_ab: "Home Assistant zeichnet seit dem {datum} auf. Frühere Monate bleiben leer.",
    saison_fehler: "Die Heizsaison konnte nicht geladen werden",
    datum: "Datum",
    menge: "Menge",
    preis_je_tonne: "Preis je Tonne",
    speichern: "Speichern",
    abbrechen: "Abbrechen",
    ok: "OK",
    vorrat_wird_geaendert: "Der Vorrat wird auch an der Bedieneinheit der Heizung aktualisiert",
    vorrat_bleibt: "Der Vorrat an der Heizung wird nicht geändert. Stelle ihn nach der Lieferung am Display ein.",
    an_der_heizung: "wird an der Heizung geändert",
    nur_in_ha: "nur in Home Assistant gespeichert",
    letzte_lieferung: "Zuletzt eingetragen",
    nachtragen: "Frühere Lieferung nachtragen",
    nachtrag_hinweis: "Die Lieferung erscheint nur in der Übersicht. Vorrat und Pelletpreis bleiben unverändert.",
    nachtrag_zurueck: "Vorrat und Pelletpreis bleiben unverändert.",
    lieferungen: "Pelletlieferungen",
    lieferungen_mittel: "Durchschnittspreis",
    lieferungen_gesamt: "Geliefert seit {datum}",
    lieferungen_menge: "Menge in kg",
    lieferungen_preis: "Preis in € je Tonne",
    lieferungen_guenstiger: "Letzte Lieferung {prozent} % günstiger als die vorherige",
    lieferungen_teurer: "Letzte Lieferung {prozent} % teurer als die vorherige",
    lieferungen_gleich: "Letzte Lieferung zum gleichen Preis wie die vorherige",
    lieferungen_tiefster: "Niedrigster Preis",
    lieferungen_kosten: "Kosten",
    lieferungen_zur_vorherigen: "{prozent} zur vorherigen",
    lieferungen_erste: "Ab der zweiten Lieferung erscheint hier ein Diagramm mit Menge und Preisentwicklung. Frühere Lieferungen lassen sich über das Plus am Pelletlager nachtragen.",
    lieferungen_ohne_preis: "Wird bei einer Lieferung der Preis je Tonne angegeben, erscheint hier auch die Preisentwicklung.",
    zuruecknehmen: "Zurücknehmen",
    zuruecknehmen_titel: "Lieferung zurücknehmen",
    zuruecknehmen_frage: "Diese Lieferung wird entfernt:",
    vorrat_sinkt: "Der Vorrat an der Heizung sinkt wieder um {menge}, höchstens bis 0 kg.",
    vorrat_bleibt_zurueck: "Der Vorrat an der Heizung wird nicht geändert. Stelle ihn bei Bedarf am Display richtig.",
    ungewoehnlich_viel: "{menge} sind ungewöhnlich viel. Stimmt die Menge? Zum Eintragen noch einmal auf OK tippen.",
    nicht_gespeichert: "Das hat nicht geklappt",
    zeitprogramm: "Zeitprogramm",
    weitere: "weitere",
  },
  en: {
    karte_beschreibung: "The heating system as tiles, as a system diagram with pipes or as a compact list.",
    feld_titel: "Title",
    feld_ansicht: "View",
    feld_anlage: "System",
    feld_reihenfolge: "Order of the parts",
    feld_eigene_im_bild: "Own values in the system diagram",
    hilfe_eigene_im_bild: "With the cog on the card you choose the values and, for each one, whether it is always shown or only on tap. The system diagram is tight: without a choice here, all of them appear there only when the part is tapped.",
    feld_nur_ansehen: "View only",
    hilfe_nur_ansehen: "Hides all controls, for example for a tablet in the hallway or for guests. The values stay visible, a tap still opens the history.",
    eigene_werte: "Own values",
    anpassen: "Customise the card",
    tipp: "Tap on the picture",
    tipp_sonst: "Opens the reading",
    tipp_oeffnet: "Opens",
    tipp_waehlen: "Change",
    tipp_weg: "Open the reading again",
    tipp_suchen: "Search for a camera or anything else",
    tipp_keine_kamera: "Home Assistant does not know a camera yet. Use the search to find anything else.",
    eigene_teil: "Part of the system",
    eigene_dazu: "Add a value",
    eigene_suchen: "Search by name",
    eigene_entfernen: "Remove",
    eigene_leer: "No own value here yet.",
    eigene_voll: "More than three values do not fit. Remove one first.",
    eigene_keine_treffer: "Nothing found.",
    eigene_mehr: "There are more matches. Type more of the name.",
    eigene_hinweis: "Up to three values per part, in addition to the fixed ones. They apply to every card of this heating system.",
    melden: "Report your system",
    melden_text: "Is a value missing or is your system different? The button downloads the diagnostics file - the heater's address is blanked out - and opens GitHub with a prefilled form. Drag the file in there. The issue is public, you need a GitHub account.",
    melden_titel: "My system: ",
    melden_fehler: "The diagnostics file could not be downloaded",
    melden_wege: "Is a value missing or is your system different? Report it here so the integration can be adapted to it. You see the complete content before it is sent. The way via GitHub is public and needs an account.",
    melden_github: "Via GitHub",
    melden_laedt: "Preparing the report …",
    melden_kessel: "Boiler type",
    melden_waehlen: "Please select",
    melden_kessel_hackgut: "Wood chips",
    melden_kessel_stueckholz: "Logs",
    melden_kessel_kein: "no boiler",
    melden_kessel_anderer: "other",
    melden_modell: "Model (optional)",
    melden_modell_beispiel: "e.g. ePE 20",
    melden_software: "Software version of the heater (optional)",
    melden_software_hilfe: "On the heater's display, in the German menu under Werkzeugkasten → Software → Versionsübersicht.",
    melden_fehlt: "What is missing or different? (optional)",
    melden_fehlt_beispiel: "e.g. solar power shows “-”",
    melden_inhalt: "This will be sent",
    melden_inhalt_menue: "the menu tree of the heater with {n} entries",
    melden_inhalt_werte: "{n} measured values with their latest reading",
    melden_inhalt_alles: "all {n} values and settings from this menu with their unit, plus possible states and limits",
    melden_inhalt_alles_gleich: "all values and settings from this menu with their unit, plus possible states and limits",
    melden_inhalt_teil: "only {n} values and settings from this menu with their unit",
    melden_liest: "The heating system is being read out completely. You can fill in the form in the meantime.",
    melden_liest_stand: "{n} of {gesamt} values read",
    melden_liest_angaben: "All values have been read. Possible states: {n} of {gesamt}",
    melden_liest_beginn: "Starting to read …",
    melden_liest_wartet: "The heating system is not responding at the moment. Reading will continue shortly.",
    melden_liest_teil: "The heating system did not provide all values, {n} of {gesamt} have been read. A complete report helps the most.",
    melden_liest_nicht: "The heating system did not respond while being read out. A complete report helps the most.",
    melden_nochmal: "Try again",
    melden_trotzdem: "Send incomplete report",
    melden_liest_trotzdem: "The report only contains what has been read so far.",
    melden_gesperrt: "Sending is possible once the heating system has been read out completely.",
    melden_inhalt_anlage: "the configured components with their names, their place in the menu and the buffer volume",
    melden_inhalt_nicht_verwendet: "the temperature sensor readings of parts that are listed in the heater's menu but not configured",
    melden_inhalt_zeiten: "the time programs with their times",
    melden_inhalt_version: "the version of the integration and of the web services",
    melden_inhalt_angaben: "your details above",
    melden_inhalt_kennung: "a random identifier used to replace or withdraw the report",
    melden_vollstaendig: "View the complete content",
    melden_nicht: "Names and times set on the heater are included as well, for example the name of a heating circuit. Not included are the address of the heater, the consumption forecast and everything else from Home Assistant.",
    melden_wohin: "The report is sent encrypted via a server at Cloudflare to the developer of this integration. It is not published and is only used to adapt the integration. You can withdraw it at any time via the gear icon of the card.",
    melden_datenschutz: "Privacy notice (German)",
    melden_zustimmen: "I agree that this content is sent.",
    melden_senden: "Send",
    melden_sendet: "Sending …",
    melden_danke: "Thank you, the report has arrived.",
    melden_danke_mehr: "You can withdraw it at any time via the gear icon of the card.",
    melden_hinweis: "By voluntarily reporting your system you help adapt the integration to more heaters - even if everything works for you. You see the complete content before it is sent.",
    melden_ansehen: "View",
    melden_nie: "Do not show again",
    melden_zuletzt: "Sent on {datum}. A new report replaces the previous one.",
    melden_offen: "The connection was lost during the last attempt. It is not known whether the report arrived.",
    melden_zurueckziehen: "Withdraw",
    melden_zurueckgezogen: "The report is being deleted.",
    melden_heizung: "The heater is not responding at the moment. A report is only possible once it can be reached again.",
    melden_nicht_gesendet: "Not sent",
    melden_nicht_zurueckgezogen: "Not withdrawn",
    melden_grund_zu_gross: "The report is too large. Please report the system via GitHub.",
    melden_grund_unvollstaendig: "The report is incomplete. Please report the system via GitHub.",
    melden_grund_zu_oft: "Too many attempts. Please try again tomorrow.",
    melden_grund_geschlossen: "No reports are accepted at the moment. Please try again later or report the system via GitHub.",
    melden_grund_keine_verbindung: "Home Assistant cannot reach the server. Please check the internet connection.",
    melden_grund_ungewiss: "The connection was lost. It is not known whether the report arrived. You can send it again or withdraw it.",
    melden_grund_ungewiss_zurueck: "The connection was lost. Please try again.",
    melden_grund_veraltet: "The displayed content is no longer current. Please open the window again.",
    melden_grund_nicht_ausgelesen: "The heating system has not been read out completely yet. Please open the window again.",
    melden_grund_zurueckgenommen: "This message has been withdrawn in the meantime.",
    melden_grund_geschlossen_antwort: "No replies are accepted at the moment. Please try again later.",
    melden_grund_ungewiss_antwort: "The connection was lost. Please try again.",
    nachricht: "Reply to your report",
    nachricht_mehrere: "{n} messages about your report",
    nachricht_lesen: "Tap to read",
    nachricht_antwort: "Your answer",
    nachricht_wohin: "It goes to the developer of this integration and is not published. Please do not include personal data.",
    nachricht_senden: "Send answer",
    nachricht_ohne: "Do not answer",
    nachricht_gelesen: "Mark as read",
    nachricht_gesendet: "Thank you, your answer has arrived.",
    nachricht_keine: "There are no further messages.",
    rueckfragen: "Allow questions",
    rueckfragen_text: "Home Assistant then checks once a day whether there is a message about your report. It may be a question or the note that something has been fixed. Whether you answer is up to you.",
    rueckfragen_frage: "Allow questions about your report?",
    rueckfragen_ja: "Allow",
    rueckfragen_nein: "No, thanks",
    rueckfragen_an: "Saved. Home Assistant checks once a day whether there is a message about your report.",
    rueckfragen_aus: "Saved. You will only see messages about your report when you open this window.",
    zurueck: "Back",
    eigene_hinweis_wann: "“On tap” shows a value only once the part is tapped - marked by the arrow. “As chart” then also shows its history of the last 24 hours.",
    eigene_wann: "Show",
    eigene_wann_immer: "Always",
    eigene_wann_antippen: "On tap",
    eigene_wann_kurve: "As chart",
    verlauf_24h: "History of the last 24 hours",
    eigene_mehr_zeigen: "more",
    eigene_antippen: "All only when the part is tapped",
    eigene_immer: "As chosen with the cog",
    hilfe_reihenfolge: "Pick parts and drag them into the order you want. Anything left out follows as usual. In the system diagram the order applies within a column.",
    ansicht_kacheln: "Tiles",
    ansicht_anlagenbild: "System diagram",
    ansicht_kompakt: "Compact",
    ansicht_kurz: "Diagram",
    ansicht_wahl: "View",
    seitenleiste: "Open sidebar",
    titel: "ETA Heating",
    laedt: "Reading the system …",
    keine_antwort: "The integration does not answer. The card will try again shortly.",
    keine_anlage: "No ETA system is set up.",
    anlage_wartet: "No connection to the heater. Home Assistant keeps trying - the card appears as soon as it answers.",
    anlage_fehlt: "The system chosen for this card is not loaded. Please check the card settings.",
    aussentemperatur: "Outside temperature",
    aussen: "Outside",
    stoerung: "Fault",
    keine_stoerung: "No fault",
    quittieren: "Acknowledge fault in Home Assistant",
    quittieren_zurueck: "Undo",
    quittiert: "Acknowledged in Home Assistant only, it is still active on the heater.",
    quittiert_wo: "You can undo this in the settings behind the gear.",
    quittiert_kurz: "{n} acknowledged",
    quittiert_titel: "Acknowledged faults",
    quittiert_hinweis: "They are acknowledged in Home Assistant only and are still active on the heater.",
    quittieren_fehler: "Acknowledging in Home Assistant did not work.",
    hinweis_blockierschutz: "The heater briefly moves pumps and mixers so that they do not get stuck.",
    keine_verbindung: "No connection to the heater",
    keine_verbindung_neben: "The values come back as soon as it answers.",
    seit: "since",
    kessel: "Boiler",
    kesseltemperatur: "Boiler temperature",
    soll: "Target",
    ruecklauf: "Return",
    druck: "System pressure",
    o2: "Residual oxygen",
    behaelter: "Day hopper",
    aschebox: "Ash box",
    aschebox_voll: "Expected to be full on {datum}",
    aschebox_voll_am: "Ash box full on",
    kessel_ein: "Boiler on",
    kessel_aus: "Boiler off",
    stueckholz_ein: "Log burner on",
    stueckholz_aus: "Log burner off",
    twin_ein: "TWIN on",
    twin_aus: "TWIN off",
    schalter_brennt: "The log boiler cannot be switched off while the wood is burning.",
    schalter_abgelehnt: "The heating system did not accept the switching.",
    entaschen: "De-ash",
    entaschen_stueckholz: "De-ash log burner",
    entaschen_twin: "De-ash TWIN",
    entaschen_vorgemerkt: "De-ashing follows after the next burn-down",
    aschebox_leeren: "Empty ash box",
    frage_plan: "Cancel the ash box plan?",
    plan_abbrechen: "Cancel plan",
    ja: "Yes",
    nein: "No",
    puffer: "Buffer tank",
    ladezustand: "State of charge",
    oben: "Top",
    unten: "Bottom",
    ladepumpe: "Charging pump",
    laden: "Charging",
    bereit: "Ready",
    warmwasser: "Hot water",
    warmwasser_zustand: "Hot water state",
    fwm: "Fresh water module",
    temperatur_modul: "Hot water temperature",
    speichertemperatur: "Tank temperature",
    zirkulation: "Circulation",
    durchfluss: "Flow",
    zirkulation_laeuft: "Circulation running",
    zapfung: "Hot water running",
    warmwasser_im_puffer: "Hot water in buffer",
    aus: "Off",
    ein: "On",
    heizkreis: "Heating circuit",
    vorlauf: "Flow",
    raum: "Room",
    raum_soll: "Room target",
    waermer: "warmer",
    kaelter: "cooler",
    hoeher: "higher",
    niedriger: "lower",
    anforderung: "Demand",
    heizt: "Heating",
    modus_automatik: "Auto",
    modus_heizen: "Heating: Continuous",
    modus_absenken: "Setback: Continuous",
    modus_aus: "Off",
    modus_heizen_bis_absenkzeit: "Heating: Until the next setback time",
    modus_absenken_bis_heizzeit: "Setback: Until the next heating time",
    taste_heizen: "Heating",
    taste_absenken: "Setback",
    frage_heizen: "Heat for how long?",
    frage_absenken: "Setback for how long?",
    bis_absenkzeit: "Until the next setback time",
    bis_heizzeit: "Until the next heating time",
    dauernd: "Continuous",
    betriebsart: "Operating mode",
    lager: "Pellet store",
    hackgutlager: "Wood chip store",
    austragung: "Fuel feed",
    richtwert_heute: "Today, approx.",
    stoker: "Stoker",
    vorrat: "Stock",
    von: "of",
    reicht_bis: "Lasts until",
    warnung_ab: "Warning below",
    fassungsvermoegen: "Capacity",
    solar: "Solar",
    leistung: "Power",
    kollektor: "Collector",
    kollektoren: "Collectors",
    ertrag_heute: "Yield today",
    heute: "Today",
    liefert: "Delivering",
    pvm: "PV heating module",
    partikelabscheider: "Particle separator",
    brennwert: "Condensing exchanger",
    stueckholzbrenner: "Log burner",
    pelletbrenner: "Pellet burner",
    hochspannung: "High voltage",
    strom: "Current",
    netzteil: "Power supply",
    rechts: "right",
    in_betrieb: "In operation",
    heizstab: "Heating rod",
    speicher_oben: "Tank top",
    brenner: "Burner",
    fremdwaerme: "External heat",
    fremderzeuger: "Stand-alone heat source",
    gesperrt: "Locked",
    gesperrt_kessel: "log burner only",
    gesperrt_twin: "TWIN only",
    frei: "Free",
    unbekannt: "Unknown",
    kessel_sperre: "Boiler lock",
    heizt_an: "Warming up",
    schalter: "Switch",
    sperrtemperatur: "Lock temperature",
    sperrt_ab: "Locks from",
    heizt_ab: "Heats from",
    sperrtemperatur_hinweis: "from this temperature it counts as heating",
    nicht_verfuegbar: "not available right now",
    speichert: "Saving …",
    zustand: "State",
    temperatur: "Temperature",
    leistung_soll: "Target power",
    fernleitung: "Transfer line",
    fernpumpe: "Line pump",
    externe_anforderung: "External demand",
    pumpe: "Pump",
    angefordert: "Requested",
    an_teil: "on",
    vorrat_niedrig: "Stock low",
    vorrat_eintragen: "Please enter the stock",
    bestellen_bis: "Order by",
    verbrauch_heute: "Used today",
    schliessen: "Close",
    zeiten: "Set times",
    lieferung: "Enter a delivery",
    lager_einstellen: "Store settings",
    heizkurve: "Heating curve",
    kurve_minus10: "Flow at −10 °C",
    kurve_plus10: "Flow at +10 °C",
    vorlauf_absenkung: "Flow setback",
    vorlauf_absenkung_neben: "Difference to the day temperature",
    heizgrenze_heizen: "Heating limit comfort",
    heizgrenze_absenken: "Heating limit setback",
    grenze_heizen: "Comfort",
    grenze_absenken: "Setback",
    kurve_jetzt: "At an outside temperature of {aussen}, the heating curve gives a flow temperature of {vorlauf}.",
    kurve_ueber_grenze: "The outside temperature of {aussen} is above the heating limit. In comfort mode the heating circuit is switched off.",
    kurve_ansehen: "Display only. The heating curve can be set at the heater's display.",
    kurve_aussen: "Outside temperature in °C",
    kurve_vorlauf: "Flow temperature in °C",
    saison: "Heating season",
    saison_seit: "Pellet consumption since 1 July",
    saison_weniger: "{prozent}% less than at the same time last season",
    saison_mehr: "{prozent}% more than at the same time last season",
    saison_gleich: "The same as at this time last season",
    saison_weniger_ab: "{prozent}% less than last season, compared from {datum}",
    saison_mehr_ab: "{prozent}% more than last season, compared from {datum}",
    saison_gleich_ab: "The same as last season, compared from {datum}",
    saison_verbrauch: "Pellets in kg",
    saison_aussen: "Average outside temperature in °C",
    saison_bis_heute: "to date",
    saison_ganzer_monat: "whole month",
    saison_unvollstaendig: "only partly recorded",
    saison_vorjahr_heute: "Last season at the same time",
    saison_jetzt_ab: "This season from {datum}",
    saison_vorjahr_ab: "Last season in the same period",
    saison_vorjahr: "Last season in total",
    saison_bereinigt: "With the same weather",
    saison_bereinigt_neben: "Difference from last year",
    saison_tabelle: "Show as table",
    saison_monat: "Month",
    saison_rechnet: "Home Assistant has only just started. Please open this window again in a few minutes.",
    saison_seit_hackgut: "Wood chip consumption since 1 July",
    saison_verbrauch_hackgut: "Wood chips in {einheit}",
    saison_richtwert: "The heating system does not weigh the wood chips, so the amounts are approximate values. You can adjust them with the correction factor on the boiler device.",
    saison_richtwert_m3: "The cubic metres are calculated from the running time of the discharge screw, so they are approximate values. You can adjust them with the correction factor on the boiler device.",
    saison_leer: "No consumption has been recorded yet. The first values appear about an hour after setup.",
    saison_ab: "Home Assistant has been recording since {datum}. Earlier months stay empty.",
    saison_fehler: "The heating season could not be loaded",
    datum: "Date",
    menge: "Amount",
    preis_je_tonne: "Price per tonne",
    speichern: "Save",
    abbrechen: "Cancel",
    ok: "OK",
    vorrat_wird_geaendert: "The stock is also updated at the heater's control unit",
    vorrat_bleibt: "The stock at the heater is not changed. Set it at the display after the delivery.",
    an_der_heizung: "is changed at the heater",
    nur_in_ha: "stored in Home Assistant only",
    letzte_lieferung: "Last entered",
    nachtragen: "Add an earlier delivery",
    nachtrag_hinweis: "The delivery only appears in the overview. Stock and pellet price stay unchanged.",
    nachtrag_zurueck: "Stock and pellet price stay unchanged.",
    lieferungen: "Pellet deliveries",
    lieferungen_mittel: "Average price",
    lieferungen_gesamt: "Delivered since {datum}",
    lieferungen_menge: "Amount in kg",
    lieferungen_preis: "Price in € per tonne",
    lieferungen_guenstiger: "Last delivery {prozent}% cheaper than the one before",
    lieferungen_teurer: "Last delivery {prozent}% more expensive than the one before",
    lieferungen_gleich: "Last delivery at the same price as the one before",
    lieferungen_tiefster: "Lowest price",
    lieferungen_kosten: "Cost",
    lieferungen_zur_vorherigen: "{prozent} vs. previous",
    lieferungen_erste: "From the second delivery on, a chart with amounts and prices appears here. Earlier deliveries can be added with the plus at the pellet store.",
    lieferungen_ohne_preis: "If the price per tonne is entered with a delivery, the price development appears here as well.",
    zuruecknehmen: "Take back",
    zuruecknehmen_titel: "Take back delivery",
    zuruecknehmen_frage: "This delivery will be removed:",
    vorrat_sinkt: "The stock at the heater goes down again by {menge}, at most to 0 kg.",
    vorrat_bleibt_zurueck: "The stock at the heater is not changed. Correct it at the display if needed.",
    ungewoehnlich_viel: "{menge} is unusually much. Is the amount right? Tap OK again to enter it.",
    nicht_gespeichert: "That did not work",
    zeitprogramm: "Time program",
    weitere: "more",
  },
};

/**
 * Die Texte, die ein Pelletkessel für "Kessel-Zustand detailliert" meldet,
 * und welches bewegte Bild dazu gehört - dieselben Listen wie in karte.py.
 * Ein Text, der in keiner steht - etwa von einem anderen Kesseltyp -,
 * bekommt sein Bild über ein Stichwort, siehe kesselArt.
 */
const KESSEL_BILDER = {
  flamme: [
    "Heizen", "Heizen Start", "Anheizen", "Pellet Betrieb", "Heizen, Vorbereitung auf Messung",
    "Heizen, Teillastmessung durchführen", "Heizen, Nennlastmessung durchführen",
  ],
  zuendung: ["Zünden", "Heizversuch", "Startvorgang"],
  entaschen: ["Entaschen"],
  stoerung: ["Störung", "Störung beim Entaschen", "Wartung"],
  glut: [
    "Glutabbrand", "Glutabbrand wegen Entaschung", "Glutabbrand da ausgeschaltet",
    "Glutabbrand weil Aschebox fehlt", "Glutabbrand wegen Störung", "Glutabbrand wegen Verriegelung", "Ausbrand", "Abstellen",
  ],
  aus: [
    "Ausgeschaltet", "Klappe Öffnen", "Pelletsbehälter auffüllen", "Füllen gestoppt wegen Zündung",
    "Füllen gestoppt wegen Entaschung", "Bereit", "Aschebox fehlt", "Verriegelt", "Lambdasonde kalibrieren",
    "Vorwärmen", "Stoker leeren", "Füllen", "Isoliertür geöffnet", "Verzögerungszeit abwarten", "Übertemperatur",
    "Vorbereitung", "Vorbereiten auf Entaschung", "Durchlüften", "Umschaltung auf Stückholzbetrieb",
  ],
};
const KESSEL_STICHWORTE = [["stör", "stoerung"], ["zünd", "zuendung"], ["glut", "glut"], ["ausbrand", "glut"], ["entasch", "entaschen"], ["heiz", "flamme"]];

function kesselArt(text) {
  if (!text) return "aus";
  const genau = Object.keys(KESSEL_BILDER).find((bild) => KESSEL_BILDER[bild].includes(text));
  if (genau) return genau;
  const klein = text.toLowerCase();
  return KESSEL_STICHWORTE.find(([wort]) => klein.includes(wort))?.[1] || "aus";
}
/** Was die Karte zu einer Meldung erklärt, die keine Störung ist. Welche das sind, entscheidet die Integration. */
const HINWEISE = { "blockierschutz der antriebe ist aktiv": "hinweis_blockierschutz" };
/**
 * So meldet der Kessel eines SH TWIN, dass nicht das Stückholz brennt,
 * sondern der angebaute Pelletbrenner. Der Text steht in der Liste der
 * möglichen Zustände einer echten Anlage.
 */
const PELLET_BETRIEB = "Pellet Betrieb";
const PUFFER_LAEDT = ["Anfordern", "Laden", "Restwärme", "Abschöpfen"];
/** Neuere Software sagt dazu, woher die Wärme kommt: vom Kessel oder solange ein anderer Verbraucher ohnehin läuft. */
const WARMWASSER_LAEDT = [...PUFFER_LAEDT, "Extra Laden", "Laden mit Erzeuger", "Laden mit Verbraucher"];
const OHNE_FLUSS = ["Aus", "-", "", "unavailable", "unknown"];
/**
 * So meldet die Fremdwärme, dass sie Wärme abgibt - auch zu heiß gibt sie noch ab.
 * Bei "Störung" kann die Ladepumpe trotzdem laufen: Dann bewegt sich die Leitung, ein Feuer brennt nicht.
 */
const FREMDWAERME_HEIZT = ["Heizen", "Übertemperatur"];
const FREMDWAERME_STOERUNG = "Störung";
/**
 * So nennt eine Solaranlage, dass sie Wärme liefert: "In Betrieb" und
 * "Nachlauf" führt eine echte Anlage unter ihren möglichen Zuständen,
 * "Laden" zeigt das Display einer anderen (Issue 13). Gefragt wird das
 * nur an Anlagen, die weder ihre Kollektorpumpe noch eine Leistung melden.
 */
const SOLAR_LIEFERT = ["In Betrieb", "Nachlauf", "Laden"];
const SOLAR_STOERUNG = "Störung";
/** So nennt ein Brenner an der ETA-Regelung, dass er läuft, auch bei einer Messung. */
const BRENNER_LAEUFT = ["Ein", "On", "Messung"];
/** Hier steht er, auch wenn die Regelung gerade Wärme von ihm anfordert. */
const BRENNER_STEHT = ["Aus", "Off", "Bereit", "Störung", "Warte Verzögerung", "Verriegelt", "Aus Schaltuhr", "Übertemperatur", "Aus Solltemperatur"];
/** Ein verriegelter Ausgang schaltet nicht. */
const VERRIEGELT = "Verriegelt";
/** So nennen Fernleitung und externe Anforderung ihre Störung. */
const ZUSTAND_STOERUNG = "Störung";
/** Der Kontakt einer externen Anforderung ist geschlossen, oder sie verlangt gerade Wärme. */
const JA = ["Ja", "Yes", "Ein", "On"];
const LAGER_FOERDERT = "Fördern";
/** So voll zeichnet die Karte ein Pelletlager, in dem etwas liegt, dessen Fassungsvermögen aber niemand eingetragen hat. */
const FUELLUNG_UNBEKANNT = 0.45;
const PLAN_LAEUFT = ["geplant", "glutabbrand", "entaschen", "leeren"];
const MODI = [["automatik", "uhr"], ["heizen", "flamme"], ["absenken", "blatt"], ["aus", "aus"]];

/** Heizen und Absenken nur bis zur nächsten Schaltzeit, wo die Heizung es zulässt: die Auswahl dafür und ihr Text. */
const MODI_BIS = { heizen: ["heizen_bis_absenkzeit", "bis_absenkzeit"], absenken: ["absenken_bis_heizzeit", "bis_heizzeit"] };

const STIL = `
  :host {
    display: block;
    --karte: var(--ha-card-background, var(--card-background-color, #fff));
    --rand: var(--ha-card-border-color, var(--divider-color, #dfe3e8));
    --text: var(--primary-text-color, #1a1c20);
    --text-2: var(--secondary-text-color, #59606b);
    --flaeche: rgba(127, 127, 127, .14);
    --buehne: rgba(127, 127, 127, .08);
    --rund: 12px;
    --metall: #c3c9d2; --metall-hell: #dde2e9; --metall-dunkel: #8b93a0; --kammer: #1d2025; --laibung: #343840; --laibung-hell: #4d525b;
    --blech: #a2a5a9; --blech-hell: #d3d6d8; --blech-dunkel: #85888c; --bildschirm: #2d2f33; --bildschirm-rand: #43474e; --rost: #c9651c; --kiste: #30343a; --griff: #2e3136;
    --guss: #8b8e94; --guss-dunkel: #6c747b; --motor: #b4b8bf; --gelenk: #93492f;
    --kessel-weiss: #f4f5f6; --kessel-gelb: #fbaa0c; --kessel-rand: #cc8500; --kessel-dunkel: #3f434a; --kessel-sockel: #2c2f34;
    --akzent: #ff9b00; --auf-akzent: #1a1c20;
    --heiss: #e5484d; --kalt: #3b82f6; --vorlauf: #e5484d; --pellet: #c8963e;
    --sonne: #f2a900; --kollektor: #3b4f6b; --modul: #33373d; --modul-hell: #4a4f57; --kupfer: #b8764b; --griff-rot: #b8342c;
    --beton: #b3b6b9; --beton-hell: #cfd1d3; --beton-dunkel: #969a9e; --holz: #cfa976; --holz-hell: #d8b585; --holz-dunkel: #ad8450; --daemmung: #e7d9a6;
    --erde: #a08a72; --erde-dunkel: #7d6a55; --sand: #cdb78f; --wiese: #97a880; --wiese-dunkel: #7c8d67; --brenner: #b5392f; --brenner-hell: #c65247; --brenner-dunkel: #862820;
    --stoer: #c62f35; --warn: #9a5b00; --auf-warn: #fff;
  }
  :host([vollbild]) { padding: 12px 16px 16px; box-sizing: border-box; }
  :host([dunkel]) {
    --metall: #5a606b; --metall-hell: #7a818d; --metall-dunkel: #3b4049; --kammer: #0a0b0d; --laibung: #22252b; --laibung-hell: #373b43;
    --blech: #6b7077; --blech-hell: #90959c; --blech-dunkel: #555a61; --bildschirm: #191b1e; --bildschirm-rand: #40444b; --rost: #ab581c; --kiste: #383c43; --griff: #4d525a;
    --guss: #585d66; --guss-dunkel: #4c535b; --motor: #747a85; --gelenk: #8f4b33;
    --kessel-weiss: #dcdfe3; --kessel-gelb: #eda10f; --kessel-rand: #b97908; --kessel-dunkel: #34373d; --kessel-sockel: #1f2125;
    --heiss: #f0595e; --kalt: #5b9bff; --pellet: #d1a04a;
    --sonne: #ffc02e; --kollektor: #34465f; --modul: #3a3e45; --modul-hell: #565b64; --kupfer: #a4694a; --griff-rot: #b03a32;
    --beton: #6d7177; --beton-hell: #868a90; --beton-dunkel: #53575d; --holz: #a98656; --holz-hell: #b59263; --holz-dunkel: #85633a; --daemmung: #bfae77;
    --erde: #6b5a49; --erde-dunkel: #524436; --sand: #96835f; --wiese: #64745a; --wiese-dunkel: #4f5d46; --brenner: #a4352c; --brenner-hell: #b84b40; --brenner-dunkel: #6f221b;
    --stoer: #d93a40; --warn: #f0a92a; --auf-warn: #1a1c20;
  }
  .eta { position: relative; color: var(--text); container-type: inline-size; }
  .eta-defs { position: absolute; width: 0; height: 0; overflow: hidden; }
  .eta-meldung { padding: 16px; border-radius: var(--rund); background: var(--karte); border: 1px solid var(--rand); color: var(--text-2); }
  .eta-kopf { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px 16px; margin: 2px 2px 14px; }
  .eta-titel { margin: 0; font-size: var(--ha-card-header-font-size, 1.25rem); font-weight: 500; line-height: 1.2; color: var(--ha-card-header-color, var(--text)); }
  .eta-chips { display: flex; flex-wrap: wrap; gap: 8px; }
  .eta-chip { display: inline-flex; align-items: center; gap: 7px; box-sizing: border-box; min-width: 0; max-width: 100%; min-height: 30px; padding: 2px 12px; border-radius: 15px; background: var(--karte); border: 1px solid var(--rand); color: var(--text); font: inherit; font-size: 13px; font-weight: 500; line-height: 1.25; text-align: left; overflow-wrap: anywhere; hyphens: auto; }
  button.eta-chip { cursor: pointer; }
  .eta-chip.klein { min-height: 28px; padding: 3px 10px; font-size: 12px; background: var(--flaeche); border-color: transparent; }
  .eta-chip .eta-icon { width: 16px; height: 16px; }
  .eta-chip[data-art="stoer"] { background: var(--stoer); border-color: transparent; color: #fff; }
  .eta-chip[data-art="stoer"] .eta-punkt { background: #fff; }
  .eta-chip[data-art="warn"] { background: var(--warn); border-color: transparent; color: var(--auf-warn); }
  .eta-chip[data-art="warn"] .eta-punkt { background: var(--auf-warn); }
  .eta-banner { display: flex; align-items: flex-start; gap: 10px; width: 100%; box-sizing: border-box; margin: 0 0 14px; padding: 12px 14px; border: 0; border-radius: var(--rund); background: var(--stoer); color: #fff; font: inherit; text-align: left; cursor: pointer; }
  .eta-banner ul { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 2px; min-width: 0; }
  .eta-banner b { font-weight: 500; }
  .eta-banner:focus-visible { outline: 2px solid var(--text); outline-offset: 2px; }
  .eta-kompakt .eta-banner { margin: 0; }
  .eta-banner:is([data-art="getrennt"], [data-art="nachricht"], [data-art="hinweis"]) { background: var(--flaeche); color: var(--text); }
  .eta-banner[data-art="nachricht"] { cursor: pointer; }
  .eta-banner:is([data-art="stoerung"], [data-art="quittiert"]) { cursor: auto; }
  .eta-banner:is([data-art="stoerung"], [data-art="quittiert"]) ul { flex: 1; gap: 8px; }
  .eta-banner[data-art="quittiert"] { background: var(--flaeche); color: var(--text); }
  .eta-banner[data-art="quittiert"] ul { gap: 3px; }
  .eta-banner[data-art="quittiert"] li + li { color: var(--text-2); font-size: 13px; line-height: 1.4; }
  .eta-meldetext { min-width: 0; padding: 0; border: 0; background: transparent; color: inherit; font: inherit; text-align: left; overflow-wrap: anywhere; cursor: pointer; }
  .eta-quittung { display: block; margin-top: 8px; min-height: 36px; padding: 6px 12px; border: 0; border-radius: 10px; background: rgb(255 255 255 / .2); color: #fff; font: inherit; font-size: 13px; font-weight: 500; line-height: 1.25; text-align: left; cursor: pointer; }
  :is(.eta-meldetext, .eta-quittung):focus-visible { outline: 2px solid currentColor; outline-offset: 2px; }
  .eta[data-getrennt] .eta-kachel :is(svg, .eta-tank) { filter: grayscale(1); opacity: .55; }
  .eta[data-getrennt] .eta-kachel .eta-tank svg { filter: none; opacity: 1; }
  .eta[data-getrennt] .eta-banner svg { filter: none; opacity: 1; }
  .eta-punkt { width: 8px; height: 8px; border-radius: 50%; background: var(--metall-dunkel); flex: none; }
  .eta-punkt[data-an] { background: var(--akzent); animation: eta-puls 2s ease-in-out infinite; }
  .eta-icon { width: 20px; height: 20px; flex: none; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
  .eta-dreht { animation: eta-drehen 2.4s linear infinite; }

  .eta-kachel[data-meldung]::after, .eta-station[data-meldung]::after, .eta-gruppe[data-meldung]::after { content: ""; position: absolute; inset: 0; border-radius: var(--rund); outline: 2px solid var(--stoer); outline-offset: -1px; filter: drop-shadow(0 0 5px var(--stoer)); pointer-events: none; animation: eta-mahnen 1.8s ease-in-out infinite; }
  .eta-station[data-meldung]::after { outline-offset: 6px; }
  .eta-gruppe[data-meldung]::after { outline-offset: 4px; }
  .eta-gruppe[data-meldung] { position: relative; }
  .eta-bild[data-schmal] .eta-station[data-meldung]::after { left: 14px; right: 0; }
  .eta-meldezeichen { display: inline-flex; vertical-align: -3px; margin-right: 5px; color: var(--stoer); }
  .eta-meldezeichen .eta-icon { width: 17px; height: 17px; }
  .eta-station .eta-meldezeichen, .eta-gruppe .eta-meldezeichen { position: absolute; z-index: 1; left: -14px; top: -14px; margin: 0; padding: 4px; border-radius: 50%; background: var(--stoer); color: #fff; }
  .eta-gruppe .eta-meldezeichen { left: -9px; top: -9px; padding: 3px; }
  .eta-gruppe .eta-meldezeichen .eta-icon { width: 14px; height: 14px; }
  .eta-bild[data-schmal] .eta-station .eta-meldezeichen { left: 6px; }
  .eta-teilmeldung { display: flex; align-items: flex-start; gap: 8px; margin: 0; padding: 9px 11px; border-radius: 10px; background: color-mix(in srgb, var(--stoer) 13%, transparent); font-size: 13px; line-height: 1.4; }
  .eta-teilmeldung .eta-icon { width: 18px; height: 18px; color: var(--stoer); }
  .eta-teilmeldung span { min-width: 0; overflow-wrap: anywhere; }

  .eta-raster { columns: 288px; column-gap: 16px; }
  .eta-raster > .eta-kachel { break-inside: avoid; margin: 0 0 16px; }
  .eta-kachel { position: relative; background: var(--karte); border: 1px solid var(--rand); border-radius: var(--rund); box-shadow: var(--ha-card-box-shadow, none); padding: 16px; display: flex; flex-direction: column; gap: 14px; min-width: 0; box-sizing: border-box; }
  .eta-kachelkopf { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px 10px; min-height: 26px; }
  .eta-kachelkopf h3 { margin: 0; font-size: 16px; font-weight: 500; }
  .eta-kachelkopf[data-aktion] { cursor: pointer; border-radius: 8px; }
  .eta-kachelkopf[data-aktion]:focus-visible { outline: 2px solid var(--akzent); outline-offset: 4px; }
  .eta-buehne { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 16px; padding: 14px; border-radius: 12px; background: var(--buehne); min-height: 132px; }
  [data-info] { cursor: pointer; }
  [data-info]:focus-visible, .eta-knopf:focus-visible, .eta-modus:focus-visible, button.eta-chip:focus-visible { outline: 2px solid var(--akzent); outline-offset: 2px; }
  .eta-figur { --w: var(--vorlauf); position: relative; width: min(var(--b, 110px), 46%); flex: none; }
  .eta-figur[data-info] { border-radius: 10px; }
  .eta-tippzeichen { position: absolute; right: -5px; top: -5px; display: flex; align-items: center; justify-content: center; width: 24px; height: 24px; border-radius: 50%; background: var(--karte); color: var(--text); box-shadow: 0 0 0 1px var(--rand), 0 1px 3px rgba(0, 0, 0, .18); }
  .eta-tippzeichen .eta-icon { width: 15px; height: 15px; }
  .eta-symbol .eta-tippzeichen { right: -6px; top: -6px; width: 18px; height: 18px; }
  .eta-symbol .eta-tippzeichen .eta-icon { width: 12px; height: 12px; }
  .eta-svg { display: block; width: 100%; height: auto; overflow: visible; }
  .eta-haupt { flex: 1 1 96px; display: flex; flex-direction: column; gap: 2px; min-width: 0; }
  .eta-label { font-size: 12px; color: var(--text-2); }
  .eta-zahl { font-size: 34px; font-weight: 500; line-height: 1.1; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .eta-zahl small { font-size: .5em; font-weight: 500; color: var(--text-2); margin-left: .25em; }
  .eta-zahl.wort { font-size: 22px; line-height: 1.15; white-space: normal; overflow-wrap: anywhere; }
  .eta-neben { font-size: 13px; color: var(--text-2); font-variant-numeric: tabular-nums; }
  .eta-zeilen { margin: 0; display: flex; flex-direction: column; }
  .eta-zeilen div { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; padding: 8px 0; border-top: 1px solid var(--rand); }
  .eta-zeilen div:first-child { border-top: 0; padding-top: 0; }
  .eta-zeilen dt { color: var(--text-2); }
  .eta-zeilen dd { margin: 0; font-weight: 500; font-variant-numeric: tabular-nums; text-align: right; display: inline-flex; align-items: center; justify-content: flex-end; gap: 6px; }
  .eta-zeilen dd .eta-icon { width: 16px; height: 16px; }
  .eta-zeilen div[data-kurve], .eta-unter[data-kurve] { flex-wrap: wrap; }
  .eta-kurve { flex: 1 0 100%; display: block; min-height: 34px; margin: 2px 0 0; }
  .eta-zeilen dd.eta-kurve { text-align: left; }
  .eta-verlauf { display: block; width: 100%; height: 34px; overflow: visible; }
  .eta-verlauf path { fill: none; stroke: var(--akzent); stroke-width: 1.6; stroke-linejoin: round; vector-effect: non-scaling-stroke; }
  .eta-dialog-inhalt > .eta-formular { display: grid; grid-template-columns: minmax(0, 1fr); gap: 14px; padding: 8px 16px 16px; }
  .eta-formular label { display: grid; grid-template-columns: minmax(0, 1fr); gap: 4px; font-size: 13px; color: var(--text-2); }
  .eta-eingabe { display: flex; align-items: center; gap: 8px; min-height: 48px; padding: 0 12px; border-radius: 12px; background: var(--flaeche); }
  .eta-eingabe:focus-within { outline: 2px solid var(--akzent); }
  .eta-eingabe input { flex: 1; min-width: 0; border: 0; outline: 0; background: transparent; color: var(--text); font: inherit; font-size: 17px; color-scheme: light; }
  :host([dunkel]) .eta-eingabe input { color-scheme: dark; }
  .eta-eingabe small { font-size: 13px; color: var(--text-2); }
  .eta-eingabe select { flex: 1; min-width: 0; min-height: 48px; border: 0; outline: 0; background: transparent; color: var(--text); font: inherit; font-size: 17px; }
  .eta-eingabe select option { color: var(--primary-text-color, #111); background: var(--card-background-color, #fff); }
  .eta-formular .eta-neben { font-size: 12px; }
  .eta-eingabe input:disabled, .eta-eingabe select:disabled { opacity: .5; }
  .eta-formular .eta-haken { display: flex; align-items: center; gap: 10px; min-height: 44px; font-size: 15px; color: var(--text); }
  .eta-haken input { width: 22px; height: 22px; accent-color: var(--akzent); }
  .eta-hinweis { margin: 0; padding: 10px 12px; border-radius: 12px; background: var(--flaeche); color: var(--text); font-size: 13px; line-height: 1.45; }
  .eta-hinweis b { font-weight: 600; }
  .eta-kurvenbild { min-height: 120px; }
  .eta-heizkurve { display: block; width: 100%; max-width: 420px; margin: 0 auto; height: auto; font-size: 10px; fill: var(--text-2); }
  .eta-heizkurve .gitter { stroke: var(--rand); stroke-width: 1; }
  .eta-heizkurve .grenze { stroke: var(--text-2); stroke-width: 1.2; stroke-dasharray: 3 3; }
  .eta-heizkurve .grenzwort { font-size: 9.5px; }
  .eta-heizkurve .kurve { stroke-width: 3; stroke-linecap: round; }
  .eta-heizkurve .absenken { fill: none; stroke: var(--kalt); stroke-width: 2; stroke-opacity: .45; stroke-linecap: round; stroke-linejoin: round; }
  .eta-heizkurve .maximum { stroke: var(--heiss); stroke-width: 1.2; stroke-opacity: .6; stroke-dasharray: 6 3; }
  .eta-heizkurve .ruhe { stroke: var(--text-2); stroke-width: 2; stroke-dasharray: 2 4; stroke-linecap: round; }
  .eta-heizkurve .punkt { stroke: var(--karte); stroke-width: 2; }
  .eta-saison-kopf { display: grid; gap: 2px; }
  .eta-saison-kopf .eta-zahl { font-size: 34px; }
  .eta-saison-kopf .eta-neben { font-size: 13px; }
  .eta-legende { display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: 13px; color: var(--text-2); }
  .eta-legende span, .eta-saison-monat dt { display: inline-flex; align-items: center; gap: 7px; }
  .eta-legende i, .eta-saison-monat i { width: 10px; height: 10px; flex: none; border-radius: 3px; background: var(--text-2); opacity: .5; }
  .eta-legende i[data-jetzt], .eta-saison-monat i[data-jetzt] { background: var(--akzent); opacity: 1; }
  .eta-saisonbild { display: block; width: 100%; height: auto; font-size: 10px; fill: var(--text-2); font-variant-numeric: tabular-nums; }
  .eta-saisonbild .gitter { stroke: var(--rand); stroke-width: 1; }
  .eta-saisonbild .monat { cursor: pointer; outline: none; }
  .eta-saisonbild .band { fill: transparent; }
  .eta-saisonbild .monat:hover .band { fill: rgba(127, 127, 127, .08); }
  .eta-saisonbild .monat[aria-pressed="true"] .band { fill: var(--flaeche); }
  .eta-saisonbild .monat:focus-visible .band { stroke: var(--akzent); stroke-width: 1.5; }
  .eta-saisonbild .monat[aria-pressed="true"] text { fill: var(--text); font-weight: 600; }
  .eta-saisonbild .balken { fill: var(--akzent); transform-box: fill-box; transform-origin: 50% 100%; animation: eta-wachsen .5s cubic-bezier(.2, .8, .2, 1) both; animation-delay: calc(var(--i) * 30ms); }
  .eta-saisonbild .balken[data-vorjahr] { fill: color-mix(in srgb, var(--text-2) 50%, var(--card-background-color, #fff)); }
  .eta-saisonbild .balken[data-offen] { fill: color-mix(in srgb, var(--text-2) 22%, var(--card-background-color, #fff)); }
  .eta-saisonbild .linie { fill: none; stroke: var(--akzent); stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; pointer-events: none; }
  .eta-saisonbild .linie[data-preis] { stroke: var(--text-2); }
  .eta-saisonbild .stelle[data-preis] { fill: var(--text-2); }
  .eta-saisonbild .balken[data-pellets] { fill: var(--pellet); }
  .eta-saisonbild .linie[data-vorjahr] { stroke: var(--text-2); stroke-opacity: .5; }
  .eta-saisonbild .stelle { fill: var(--akzent); stroke: var(--card-background-color, #fff); stroke-width: 1.5; pointer-events: none; }
  .eta-saison[data-ruhe] .balken { animation: none; }
  .eta-lesen { display: grid; gap: 8px; padding: 12px; border-radius: 12px; background: var(--flaeche); color: var(--text); font-size: 14px; line-height: 1.45; }
  .eta-lesen-knoepfe { display: flex; flex-wrap: wrap; gap: 8px; }
  .eta-lesen .eta-textknopf { background: var(--karte); }
  .eta-lesen progress { appearance: none; width: 100%; height: 8px; border: 0; border-radius: 4px; overflow: hidden; background: var(--rand); }
  .eta-lesen progress::-webkit-progress-bar { background: var(--rand); }
  .eta-lesen progress::-webkit-progress-value { background: var(--akzent); transition: inline-size .3s linear; }
  .eta-lesen progress::-moz-progress-bar { background: var(--akzent); }
  @media (prefers-reduced-motion: reduce) { .eta-saisonbild .balken { animation: none; } }
  @keyframes eta-wachsen { from { transform: scaleY(0); } }
  .eta-saison-monat { padding: 10px 12px; border-radius: 12px; background: var(--flaeche); font-size: 13px; }
  .eta-saison-monat header { display: flex; justify-content: space-between; gap: 12px; font-size: 14px; }
  .eta-saison-monat header b { font-weight: 600; }
  .eta-saison-monat dl { display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: start; gap: 4px 12px; margin: 6px 0 0; }
  .eta-saison-monat dt { color: var(--text-2); white-space: nowrap; }
  .eta-saison-monat dd { margin: 0; text-align: right; font-variant-numeric: tabular-nums; }
  .eta-saison-tabelle summary { min-height: 32px; display: flex; align-items: center; font-size: 13px; color: var(--text-2); cursor: pointer; }
  .eta-saison-tabelle summary:focus-visible { outline: 2px solid var(--akzent); }
  .eta-saison-tabelle table { width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }
  .eta-saison-tabelle th { font-weight: 500; color: var(--text-2); text-align: right; }
  .eta-saison-tabelle td { text-align: right; }
  .eta-saison-tabelle th, .eta-saison-tabelle td { padding: 5px 4px; border-bottom: 1px solid var(--rand); }
  .eta-saison-tabelle th:first-child { text-align: left; }
  .eta-wertzeile { display: flex; justify-content: space-between; gap: 12px; padding: 0 4px; font-size: 14px; color: var(--text-2); }
  .eta-wertzeile b { color: var(--text); font-weight: 600; }
  .eta-saison .eta-wertzeile b { text-align: right; white-space: nowrap; }
  .eta-saison .eta-wertzeile span { text-wrap: balance; }
  .eta-fehler { margin: 0; color: var(--error-color, #c62828); font-size: 13px; }
  .eta-formular label[hidden] { display: none; }
  .eta-abschnitt { margin-bottom: -6px; font-size: 13px; font-weight: 500; color: var(--text-2); }
  .eta-wahlliste { display: grid; grid-template-columns: minmax(0, 1fr); gap: 6px; }
  .eta-wahl, .eta-treffer { display: flex; align-items: center; justify-content: space-between; gap: 10px; min-height: 48px; padding: 4px 6px 4px 12px; border: 0; border-radius: 12px; background: var(--flaeche); color: var(--text); font: inherit; font-size: 14px; text-align: left; }
  .eta-treffer { width: 100%; padding-right: 12px; cursor: pointer; }
  .eta-treffer:focus-visible { outline: 2px solid var(--akzent); }
  .eta-wahl > span, .eta-treffer > span { display: grid; grid-template-columns: minmax(0, 1fr); gap: 1px; min-width: 0; }
  .eta-wahl b, .eta-treffer b { font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .eta-quittiert { display: grid; gap: 14px; padding-bottom: 14px; border-bottom: 1px solid var(--rand); }
  .eta-quittiert .eta-wahl b { white-space: normal; overflow-wrap: anywhere; }
  .eta-wahl small, .eta-treffer small { font-size: 12px; color: var(--text-2); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .eta-treffer .eta-icon { color: var(--text-2); }
  .eta-wahl { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; gap: 6px 10px; }
  .eta-wahl > .eta-wann { display: flex; gap: 2px; padding: 3px; border-radius: 10px; background: var(--karte); }
  .eta-wann button { flex: 1; min-height: 32px; padding: 0 10px; border: 0; border-radius: 8px; background: transparent; color: var(--text-2); font: inherit; font-size: 12px; font-weight: 500; white-space: nowrap; cursor: pointer; }
  .eta-wann button[aria-pressed="true"] { background: var(--akzent); color: var(--auf-akzent); }
  .eta-wann button:focus-visible { outline: 2px solid var(--akzent); outline-offset: 1px; }
  @media (max-width: 520px) {
    .eta-wahl { grid-template-columns: minmax(0, 1fr) auto; }
    .eta-wahl > .eta-wann { grid-row: 2; grid-column: 1 / -1; margin: 0 6px 4px 0; }
    .eta-wann button { min-height: 36px; }
  }
  .eta-formular-knoepfe { display: flex; justify-content: flex-end; gap: 8px; }
  .eta-formular-knoepfe button { min-height: 44px; min-width: 96px; padding: 0 16px; border: 0; border-radius: 10px; background: var(--flaeche); color: var(--text); font: inherit; font-weight: 500; cursor: pointer; }
  .eta-formular-knoepfe button:is([type="submit"], [data-antworten]) { background: var(--akzent); color: var(--auf-akzent); }
  .eta-formular-knoepfe button:disabled { opacity: .5; cursor: default; }
  .eta-letzte { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
  .eta-melden { display: flex; align-items: center; gap: 12px; padding-top: 12px; border-top: 1px solid var(--rand); }
  .eta-melden span { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1; }
  .eta-melden small { font-size: 12px; color: var(--text-2); line-height: 1.4; }
  .eta-melden .eta-textknopf { flex: none; }
  .eta-melden[data-wege] { flex-wrap: wrap; }
  .eta-melden[data-wege] > span { flex: 1 1 100%; }
  .eta-melden[data-wege] > .eta-textknopf { flex: 1 1 auto; }
  .eta-textknopf:disabled { opacity: .5; cursor: default; }
  .eta-eingabe textarea { flex: 1; min-width: 0; min-height: 72px; padding: 12px 0; border: 0; outline: 0; resize: vertical; background: transparent; color: var(--text); font: inherit; font-size: 16px; line-height: 1.4; }
  .eta-eingabe ::placeholder { color: var(--text-2); opacity: .8; }
  .eta-bericht p, .eta-bericht ul { margin: 0; }
  .eta-bericht small { font-size: 12px; color: var(--text-2); line-height: 1.4; }
  .eta-bericht-inhalt { display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; padding: 12px; border-radius: 12px; background: var(--flaeche); color: var(--text); font-size: 13px; line-height: 1.45; }
  .eta-bericht-inhalt b { font-weight: 600; font-size: 14px; }
  .eta-bericht-inhalt ul { padding-left: 18px; }
  .eta-bericht-inhalt li { margin: 2px 0; }
  .eta-bericht-inhalt summary { min-height: 40px; display: flex; align-items: center; color: var(--text); text-decoration: underline; text-underline-offset: 3px; cursor: pointer; }
  .eta-bericht-inhalt summary:focus-visible, .eta-bericht a:focus-visible { outline: 2px solid var(--akzent); }
  .eta-bericht-inhalt pre { margin: 0; max-height: 45vh; overflow: auto; padding: 10px; border-radius: 8px; background: var(--karte); font: 11px/1.45 ui-monospace, Menlo, Consolas, monospace; white-space: pre-wrap; overflow-wrap: anywhere; user-select: text; -webkit-user-select: text; }
  .eta-bericht a { color: var(--text); }
  .eta-bericht .eta-haken { grid-template-columns: none; align-items: center; }
  .eta-bericht .eta-haken input { flex: none; }
  .eta-bericht .eta-haken:has(small) { align-items: flex-start; }
  .eta-haken small { display: block; margin-top: 2px; font-size: 12px; color: var(--text-2); line-height: 1.4; }
  .eta-nachrichten, .eta-nachricht { display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; }
  .eta-nachricht { padding: 14px; border: 1px solid var(--rand); border-radius: 12px; font-size: 14px; line-height: 1.5; }
  .eta-nachricht > p[data-text] { white-space: pre-wrap; overflow-wrap: anywhere; user-select: text; -webkit-user-select: text; }
  .eta-melde-hinweis { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 12px 16px; border-radius: var(--rund); background: var(--karte); border: 1px solid var(--rand); }
  .eta-melde-hinweis > span { flex: 1 1 260px; display: flex; flex-direction: column; gap: 2px; min-width: 0; }
  .eta-melde-hinweis small { font-size: 13px; color: var(--text-2); line-height: 1.4; }
  .eta-melde-hinweis > div { display: flex; flex-wrap: wrap; gap: 8px; }
  .eta-kachel + .eta-melde-hinweis { margin-top: 16px; }
  .eta-kompakt + .eta-melde-hinweis { max-width: 480px; box-sizing: border-box; margin: 16px auto 0; }
  .eta-textknopf { min-height: 44px; padding: 0 14px; border: 0; border-radius: 10px; background: var(--flaeche); color: var(--text); font: inherit; font-size: 13px; cursor: pointer; }
  .eta-messung { display: flex; flex-direction: column; gap: 6px; }
  .eta-messung-kopf { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; }
  .eta-messung-kopf span { color: var(--text-2); }
  .eta-messung-kopf b { font-weight: 500; font-variant-numeric: tabular-nums; }
  .eta-balken { position: relative; height: 8px; border-radius: 4px; background: var(--flaeche); overflow: hidden; }
  .eta-balken i { display: block; height: 100%; border-radius: 4px; background: var(--metall-dunkel); transition: width .6s ease; }
  .eta-balken[data-art="pellet"] i { background: var(--pellet); }
  .eta-balken[data-art="warn"] i { background: var(--warn); }
  .eta-warnzeichen { display: inline-flex; color: var(--warn); }
  .eta-warnzeichen .eta-icon { width: 16px; height: 16px; }
  .eta-messung-kopf b { display: inline-flex; align-items: center; gap: 6px; }
  .eta-balken u { position: absolute; top: 0; bottom: 0; width: 2px; background: var(--text); }
  .eta-bedienung { display: flex; flex-direction: column; gap: 8px; }
  .eta-knoepfe { display: grid; grid-template-columns: repeat(auto-fit, minmax(72px, 1fr)); gap: 8px; }
  .eta-knoepfe:has(> :nth-child(4):last-child) { grid-template-columns: repeat(auto-fit, minmax(clamp(72px, (312px - 100%) * 999, 50% - 4px), 1fr)); }
  .eta-knopf { min-height: 54px; padding: 6px 4px; border: 0; border-radius: 12px; background: var(--flaeche); color: var(--text); font: inherit; font-size: 12px; font-weight: 500; line-height: 1.2; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; cursor: pointer; transition: transform .1s; }
  .eta-knopf:active { transform: scale(.97); }
  .eta-knopf[aria-pressed="true"] { background: var(--akzent); color: var(--auf-akzent); }
  .eta-knopf[data-vorgemerkt] { background: #fdd835; color: #1c1c1c; }
  .eta-frage { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 12px; padding: 10px 12px; border-radius: 12px; background: var(--flaeche); }
  .eta-frage span { flex: 1 1 160px; }
  .eta-frage div { display: flex; gap: 8px; }
  .eta-frage button { min-height: 40px; min-width: 64px; padding: 0 14px; border: 0; border-radius: 10px; background: var(--karte); color: var(--text); font: inherit; font-weight: 500; cursor: pointer; }
  .eta-dauer > div { flex: 1 1 100%; }
  .eta-dauer button { flex: 1 1 0; min-width: 0; padding: 6px 10px; line-height: 1.2; }
  .eta-frage button[data-aktion="ja"] { background: var(--akzent); color: var(--auf-akzent); }
  .eta-modi { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 2px; padding: 3px; border-radius: 12px; background: var(--flaeche); }
  .eta-modus { min-height: 48px; padding: 4px 2px; border: 0; border-radius: 9px; background: transparent; color: var(--text-2); font: inherit; font-size: 11px; font-weight: 500; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; cursor: pointer; }
  .eta-modus .eta-icon { width: 18px; height: 18px; }
  .eta-modus[aria-pressed="true"] { background: var(--akzent); color: var(--auf-akzent); }

  .eta-soll { display: flex; align-items: center; gap: 8px; padding: 4px 4px 4px 12px; border-radius: 12px; background: var(--flaeche); }
  .eta-soll span { flex: 1; min-width: 0; color: var(--text-2); }
  .eta-soll b[data-info] { align-self: stretch; display: flex; align-items: center; justify-content: center; border-radius: 8px; }
  .eta-soll b[data-info]:focus-visible { outline: 2px solid var(--akzent); outline-offset: -2px; }
  .eta-soll b { min-width: 68px; text-align: center; font-size: 17px; font-weight: 500; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .eta-rund { width: 44px; height: 44px; flex: none; border: 0; border-radius: 50%; background: var(--karte); color: var(--text); cursor: pointer; display: flex; align-items: center; justify-content: center; }
  .eta-rund:disabled { opacity: .4; cursor: default; }
  .eta-zeit { width: 32px; height: 32px; background: var(--flaeche); color: var(--text-2); }
  .eta-zeit svg { width: 18px; height: 18px; }
  .eta-kopf-rechts { display: inline-flex; align-items: center; gap: 8px; margin-left: auto; min-width: 0; max-width: 100%; }
  .eta-name .eta-zeit, .eta-label .eta-zeit { display: inline-flex; vertical-align: middle; width: 26px; height: 26px; margin: -5px 0 -3px 6px; }
  .eta-name .eta-zeit svg, .eta-label .eta-zeit svg { width: 15px; height: 15px; }
  .eta-dialog { --oben: var(--safe-area-inset-top, env(safe-area-inset-top, 0px)); --unten: var(--safe-area-inset-bottom, env(safe-area-inset-bottom, 0px)); inset: var(--oben) 0 var(--unten); margin: auto; border: 0; padding: 0; width: min(560px, calc(100vw - 24px)); max-height: calc(100% - 32px - var(--oben) - var(--unten)); border-radius: 16px; overflow: auto; background: var(--card-background-color, #fff); color: var(--text); box-shadow: 0 24px 60px -12px rgba(0, 0, 0, .45); }
  .eta-dialog::backdrop { background: rgba(0, 0, 0, .5); }
  .eta-dialog-kopf { position: sticky; top: 0; z-index: 1; display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 8px 8px 0 16px; background: var(--card-background-color, #fff); }
  .eta-dialog-kopf b { font-size: 15px; font-weight: 500; color: var(--text-2); }
  .eta-dialog-kopf .eta-rund { width: 40px; height: 40px; background: transparent; }
  .eta-dialog-inhalt { --ha-card-border-width: 0; --ha-card-box-shadow: none; --ha-card-background: transparent; }
  .eta-dialog-inhalt > * { display: block; }
  .eta-rund:focus-visible { outline: 2px solid var(--akzent); outline-offset: 2px; }

  .eta-tank { position: relative; isolation: isolate; container-type: inline-size; width: 100%; height: calc(var(--tankhoehe, 208px) + 9px); display: flex; flex-direction: column; }
  .eta-tank::before { content: ""; position: absolute; z-index: -1; left: -8%; right: -8%; bottom: -5%; bottom: -5cqw; height: calc(var(--b) * .17); height: 17cqw; background: radial-gradient(closest-side, rgba(0, 0, 0, .3), rgba(0, 0, 0, .14) 60%, transparent); }
  .eta-tank > svg { position: relative; z-index: 1; display: block; width: 100%; flex: none; }
  .eta-tank > .eta-tank-mitte { z-index: 0; flex: 1; min-height: 0; margin: -1.5px 0; }
  .eta-tank-wasser { position: absolute; left: 17%; right: 17%; top: calc(var(--b) * .2); top: 20cqw; bottom: calc(var(--b) * .2); bottom: 20cqw; overflow: hidden; background-color: var(--metall-dunkel); }
  .eta-tank-stroemung { position: absolute; inset: -18px 0 0; opacity: 0; background: repeating-linear-gradient(180deg, rgba(255, 255, 255, 0) 0 14px, rgba(255, 255, 255, .16) 14px 18px); -webkit-mask-image: linear-gradient(90deg, transparent 4%, #000 35%, #000 65%, transparent 96%); mask-image: linear-gradient(90deg, transparent 4%, #000 35%, #000 65%, transparent 96%); transition: opacity .4s; }
  .eta-tank[data-laedt] .eta-tank-stroemung { opacity: 1; animation: eta-stroemen 1.1s linear infinite; }
  .eta-tank-fuehler { position: absolute; inset: 3px 0 5px; inset: 3cqw 0 4cqw; margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; }
  .eta-tank-fuehler li { flex: 1; display: flex; align-items: center; justify-content: center; min-height: 0; }
  .eta-tank-fuehler span { padding: 1px 5px; border-radius: 10px; background: rgba(0, 0, 0, .36); color: #fff; font-size: 12.5px; line-height: 1.35; font-weight: 500; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .eta-tank-kombi { position: absolute; left: 9%; right: 9%; top: 8px; top: 7cqw; height: calc(36% - 9px); height: calc(36% - 8cqw); box-sizing: border-box; border: 2.5px solid transparent; border-radius: 9px / 6px 6px 9px 9px; background: linear-gradient(90deg, rgba(0, 0, 0, .3), rgba(255, 255, 255, .08) 36%, rgba(0, 0, 0, .3)) padding-box, linear-gradient(var(--w), var(--w)) padding-box, linear-gradient(90deg, #8a9098, #dfe3e7 36%, #9399a1) border-box; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 3px; color: #fff; font-size: 12.5px; font-weight: 500; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .eta-tank[data-kombi] .eta-tank-fuehler { top: 36%; }
  .eta-hahn { width: 24px; fill: #fff; }

  .eta-svg [class^="z-"] { display: none; }
  [data-zustand="flamme"] .z-flamme, [data-zustand="glut"] .z-glut, [data-zustand="zuendung"] .z-zuendung, [data-zustand="entaschen"] .z-entaschen, [data-zustand="stoerung"] .z-stoerung { display: inline; }
  [data-zustand="entaschen"] .k-rost { display: none; }
  .k-anzeige { fill: var(--akzent); }
  [data-zustand="aus"]:not([data-pellets]) .k-anzeige { fill: var(--metall-dunkel); }
  [data-zustand="stoerung"] .k-anzeige { fill: var(--heiss); animation: eta-blinken 1s steps(2, jump-none) infinite; }
  .k-schein { opacity: 0; }
  [data-zustand="flamme"] .k-schein { opacity: 1; animation: eta-scheinen 1.6s ease-in-out infinite; }
  [data-zustand="glut"] .k-schein { opacity: .5; animation: eta-scheinen 3s ease-in-out infinite; }
  [data-zustand="zuendung"] .k-schein { opacity: .6; animation: eta-scheinen .45s ease-in-out infinite; }
  .k-scheite { display: none; }
  [data-zustand="flamme"] .k-scheite, [data-zustand="zuendung"] .k-scheite { display: inline; }
  .t-teil { cursor: pointer; }
  .t-feuer { display: none; }
  [data-pellets] .t-feuer { display: inline; }
  .t-schein { opacity: 0; }
  [data-pellets] .t-schein { opacity: 1; animation: eta-scheinen 1.6s ease-in-out infinite; }
  .zf { fill: none; stroke: #fff3b0; stroke-width: 2.6; stroke-linecap: round; stroke-linejoin: round; filter: drop-shadow(0 0 3px #ffb020); animation: eta-zucken .8s steps(1, end) infinite; animation-delay: calc(var(--i) * -.27s); }
  .fl { transform-box: fill-box; transform-origin: 50% 100%; animation: eta-lodern 1.1s ease-in-out infinite; }
  .fl2 { animation-duration: .8s; animation-delay: -.3s; }
  .fl3 { animation-duration: .6s; animation-delay: -.15s; }
  .gl { animation: eta-glimmen 1.8s ease-in-out infinite; animation-delay: calc(var(--i) * -.37s); }
  .gluehen { animation: eta-glimmen .7s ease-in-out infinite; }
  .funke { animation: eta-funke .9s ease-out infinite; animation-delay: calc(var(--i) * -.15s); }
  .klappe { transform-box: fill-box; transform-origin: center; animation: eta-kippen 1.6s ease-in-out infinite; animation-delay: calc(var(--i) * -.18s); }
  .asche { animation: eta-fallen 1.1s ease-in infinite; animation-delay: calc(var(--i) * -.23s); }
  .blink { animation: eta-blinken 1s steps(2, jump-none) infinite; }

  .rohr { fill: none; stroke: var(--metall); stroke-linejoin: round; }
  .rohr .schatten { stroke: #000; stroke-opacity: .2; }
  .rohr .licht { stroke: #fff; stroke-opacity: .24; }
  .h-rippe { fill: transparent; }
  .h-rillen { fill: none; stroke: #000; stroke-opacity: .15; stroke-width: 1.4; stroke-linecap: round; }
  .h-rillen.hell { stroke: #fff; stroke-opacity: .24; stroke-width: 1; }
  .h-kerben { fill: none; stroke: #000; stroke-opacity: .16; stroke-width: 1; stroke-linecap: round; }
  .h-fluss, .f-fluss, .fe-fluss, .p-fluss { display: none; fill: none; stroke: #fff; stroke-opacity: .8; stroke-width: 2.2; stroke-linecap: round; stroke-dasharray: .1 10; }
  .h-schleife, .h-schleife-an, .h-schleife-ab, .h-schatten, .h-licht { fill: none; stroke-width: 4.4; stroke-linecap: round; stroke-linejoin: round; }
  .h-schleife { stroke: var(--metall); }
  .h-schleife-an { display: none; stroke: var(--w); }
  .h-schatten { stroke: #000; stroke-opacity: .18; stroke-width: 4.6; }
  .h-licht { stroke: #fff; stroke-opacity: .24; stroke-width: 1.1; }
  .h-schleife-ab, .h-abgekuehlt { display: none; }
  [data-aktiv] :is(.h-schleife-an, .h-schleife-ab, .h-abgekuehlt) { display: inline; }
  .h-wellen path { fill: none; stroke: var(--w); stroke-width: 3; stroke-linecap: round; opacity: 0; }
  [data-aktiv] .h-rippe { fill: var(--w); }
  [data-aktiv] .h-vor { stroke: var(--w); }
  [data-aktiv] .h-rueck { stroke: var(--kalt); }
  [data-aktiv] .h-fluss { display: inline; animation: eta-fluss-kurz .7s linear infinite; }
  [data-aktiv] .h-wellen path { animation: eta-aufsteigen 2.4s ease-out infinite; animation-delay: calc(var(--i) * -.8s); }

  .l-schnecke path { fill: none; stroke-linecap: round; }
  [data-foerdert] .l-schnecke { animation: eta-schnecke .6s linear infinite; }
  .g-ruehrer { fill: var(--metall-hell); stroke: var(--guss-dunkel); stroke-width: 1.6; transform-box: view-box; transform-origin: 0 0; }
  [data-foerdert] .g-ruehrer { animation: eta-drehen 7s linear infinite; }

  .s-sonne circle { fill: var(--metall-dunkel); }
  .s-strahlen { transform-origin: 21px 21px; }
  .s-strahlen line { stroke: var(--metall-dunkel); stroke-width: 3; stroke-linecap: round; }
  .s-glas { fill: var(--kollektor); }
  .s-rohre { fill: none; stroke: #fff; stroke-opacity: .13; stroke-width: .9; }
  [data-aktiv] .s-sonne circle { fill: var(--sonne); }
  [data-aktiv] .s-strahlen { animation: eta-drehen 14s linear infinite; }
  [data-aktiv] .s-strahlen line { stroke: var(--sonne); }
  [data-aktiv]:not([data-zu1]) .s-glas1, [data-aktiv]:not([data-zu2]) .s-glas2 { fill: url(#eta-kollektor); animation: eta-leuchten 3s ease-in-out infinite; animation-delay: calc(var(--i) * -.7s); }

  .f-platte { fill: var(--metall); }
  .f-strahl { display: none; fill: none; stroke: var(--kalt); stroke-opacity: .7; stroke-width: 2.8; stroke-linecap: round; }
  .f-warm { stroke: var(--guss); }
  .ww-wendel { fill: none; stroke: #fff; stroke-opacity: .28; stroke-width: 2.6; stroke-linecap: round; }
  [data-laedt] .ww-wendel { stroke-opacity: .85; }
  [data-fliesst] .f-platte { fill: var(--f); animation: eta-leuchten 1.6s ease-in-out infinite; animation-delay: calc(var(--i) * -.2s); }
  [data-fliesst] .f-vor { stroke: var(--w); }
  [data-fliesst] .f-rueck { stroke: var(--kalt); }
  [data-fliesst] .f-fluss.prim, [data-zapft] .f-fluss.sek { display: inline; animation: eta-fluss-kurz .7s linear infinite; }
  [data-zapft] .f-strahl { display: inline; }
  [data-zapft] .f-kalt { stroke: var(--kalt); }
  .f-tropfen { fill: var(--kalt); opacity: 0; }
  [data-zapft] .f-tropfen { animation: eta-tropfen 1s ease-in infinite; animation-delay: calc(var(--i) * -.5s); }

  .fe-mantel, .fe-schaum { fill: none; stroke: var(--kessel-sockel); stroke-width: 12.4; }
  .fe-schaum { stroke: var(--daemmung); stroke-width: 9.6; }
  .x-draht, .x-hebel { fill: none; stroke: var(--metall); stroke-width: 4.4; stroke-linecap: round; }
  .x-hebel { transform-origin: 20px 24px; transform: rotate(-28deg); transition: transform .5s ease; }
  .x-klemme { fill: var(--metall); }
  [data-fordert] .x-hebel { transform: none; }
  [data-fordert] :is(.x-hebel, .x-draht) { stroke: var(--akzent); }
  [data-fordert] .x-klemme { fill: var(--akzent); }
  .fe-rad { fill: none; stroke: var(--metall-dunkel); stroke-width: 2.6; stroke-linecap: round; transform-origin: 22px 26px; }
  [data-pumpt] .fe-rohr { stroke: var(--w); }
  [data-pumpt] .fe-rad { stroke: var(--w); animation: eta-drehen 1.2s linear infinite; }
  [data-pumpt] .fe-fluss { display: inline; animation: eta-fluss-kurz .7s linear infinite; }

  .p-blitz { fill: var(--metall-dunkel); }
  .p-stab, .p-innen, .p-pumpe { fill: none; stroke: var(--metall-dunkel); stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
  .p-innen { stroke-width: 3.4; stroke-linecap: butt; }
  .p-pumpe { stroke: var(--metall-hell); stroke-width: 1.8; transform-origin: 19px 52.5px; }
  .p-schein { opacity: 0; }
  [data-aktiv] .p-blitz { fill: #ffcf33; animation: eta-blitz 1.3s ease-in-out infinite; }
  [data-aktiv] .p-stab { stroke: #ff8a3a; animation: eta-gluehstab 2s ease-in-out infinite; }
  [data-aktiv] .p-schein { opacity: 1; }
  [data-aktiv] .p-pumpe { animation: eta-drehen 1.2s linear infinite; }
  [data-aktiv] :is(.p-rohr, .p-innen.warm) { stroke: var(--vorlauf); }
  [data-aktiv] :is(.p-zulauf, .p-innen:not(.warm)) { stroke: var(--kalt); }
  [data-aktiv] .p-fluss { display: inline; animation: eta-fluss-kurz .7s linear infinite; }

  .eta-figur { position: relative; }
  .w-tauscher { cursor: pointer; }
  .w-duese { fill: none; stroke: var(--metall-hell); stroke-width: 1.5; stroke-linecap: round; }
  .w-platte { fill: var(--metall-dunkel); }
  .w-tropfen, .w-kondensat { fill: var(--kalt); opacity: 0; }
  .w-warnung { fill: none; stroke: var(--heiss); stroke-width: 1.8; opacity: 0; }
  [data-tauscher="heizt"] .w-platte { fill: url(#eta-tauscher); animation: eta-leuchten 2.6s ease-in-out infinite; animation-delay: calc(var(--i) * -.2s); }
  [data-tauscher="heizt"] .w-kondensat, [data-tauscher="spuelt"] .w-kondensat { opacity: .85; }
  [data-tauscher="spuelt"] .w-platte { fill: var(--kalt); fill-opacity: .55; }
  [data-tauscher="spuelt"] .w-tropfen { animation: eta-spuelen 1.1s linear infinite; animation-delay: calc(var(--i) * -.22s); }
  [data-tauscher="stoerung"] .w-warnung { opacity: 1; animation: eta-blinken 1s steps(2, jump-none) infinite; }

  .a-isolator { fill: #f1eee6; }
  .a-ring { fill: #c9a94a; }
  .a-raendel { fill: none; stroke: #9c7d2c; stroke-width: 1.1; stroke-linecap: round; }
  .a-arm { fill: none; stroke: var(--metall-hell); stroke-width: 3; stroke-linecap: square; stroke-linejoin: miter; }
  .a-arm.duenn { stroke-width: 2; }
  .a-spitze { fill: var(--metall-hell); }
  .a-halo { fill: url(#eta-korona); opacity: 0; transform-box: fill-box; transform-origin: center; }
  .a-elektrode[data-glut] .a-arm { stroke: #e3eeff; }
  .a-elektrode[data-glut] .a-spitze { fill: #ffffff; }
  .a-elektrode[data-glut] .a-halo { opacity: calc(.45 + .55 * var(--glut)); transform: scale(calc(.5 + .7 * var(--glut))); animation: eta-korona 1.7s ease-in-out infinite; animation-delay: calc(var(--i) * -.23s); }

  .b-anzeige { fill: var(--metall-dunkel); }
  .b-flamme, .b-schein { display: none; }
  [data-aktiv] :is(.b-flamme, .b-schein) { display: inline; }
  [data-aktiv] .b-schein { animation: eta-scheinen 1.6s ease-in-out infinite; }
  [data-aktiv] .b-anzeige { fill: var(--akzent); }
  .b-wellen path { fill: none; stroke-width: 3.2; stroke-linecap: round; }
  .b-wellen .ruhe { stroke: var(--metall-dunkel); }
  .b-wellen .warm { stroke: var(--heiss); opacity: 0; }
  [data-aktiv] .b-wellen .ruhe { opacity: .35; }
  [data-aktiv] .b-wellen .warm { animation: eta-aufsteigen 2.4s ease-out infinite; animation-delay: calc(var(--i) * -.8s); }

  .eta-szene { gap: 20px; padding: 20px; }
  .eta-bild { position: relative; display: grid; grid-auto-flow: column; grid-auto-columns: max-content; justify-content: space-between; align-items: center; column-gap: 52px; padding: 8px 4px; }
  .eta-bild[data-dicht] { column-gap: 30px; }
  .eta-bild[data-dicht] .eta-station .eta-figur { width: calc(var(--b, 110px) * .78); }
  .eta-bild[data-dicht] .eta-tank { height: calc(var(--tankhoehe, 208px) * .86 + 9px); }
  .eta-bild[data-dicht] .eta-schild .eta-zahl { font-size: 20px; }
  .eta-bild[data-dicht] .eta-name { font-size: 13px; }
  .eta-bild[data-dicht] .eta-schild .eta-neben { font-size: 12px; }
  .eta-bild[data-dicht] .eta-tank-fuehler span { font-size: 11.5px; padding: 0 6px; }
  .eta-bild[data-dicht] .eta-tank-kombi { font-size: 11.5px; }
  .eta-bild[data-dicht] .eta-station.quer { gap: 10px; }
  .eta-anschluss { display: none; }
  .eta-bild[data-schmal] .eta-anschluss { display: inline; }
  .eta-leitungen { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; overflow: visible; }
  .eta-rohr { fill: none; stroke: var(--metall); stroke-width: 5.2; stroke-linecap: round; stroke-linejoin: round; }
  .eta-rohr-schatten, .eta-rohr-licht { fill: none; stroke-linecap: round; stroke-linejoin: round; }
  .eta-rohr-schatten { stroke: #000; stroke-opacity: .17; stroke-width: 1.8; transform: translate(.6px, 1.6px); }
  .eta-rohr-licht { stroke: #fff; stroke-opacity: .22; stroke-width: 1.3; transform: translate(-.6px, -1.1px); }
  .eta-rohr[data-aktiv][data-art="heiss"] { stroke: var(--vorlauf); }
  .eta-rohr[data-aktiv][data-art="pellets"] { stroke: var(--pellet); }
  .eta-rohr[data-aktiv][data-art="kalt"] { stroke: var(--kalt); }
  .eta-bild[data-dicht] .eta-rohr { stroke-width: 4.3; }
  .eta-rohr-fluss { fill: none; stroke: #fff; stroke-opacity: .9; stroke-width: 2.2; stroke-linecap: round; stroke-linejoin: round; stroke-dasharray: .1 13; animation: eta-fluss .85s linear infinite; }
  [data-zulauf] .eta-svg :is(.zu, .ab), .eta-bild:not([data-schmal]) .eta-station :is([data-abgang] .fort, [data-belegt] .ab) { display: none; }
  .eta-spalte { position: relative; display: flex; flex-direction: column; align-items: center; gap: 22px; min-width: 0; }
  .eta-verbraucher { align-items: stretch; gap: 14px; }
  .eta-station { position: relative; display: flex; flex-direction: column; align-items: center; gap: 10px; text-align: center; min-width: 0; }
  .eta-station.quer { flex-direction: row; text-align: left; gap: 14px; }
  .eta-station.quer.links { flex-direction: row-reverse; text-align: right; }
  .eta-bild:not([data-schmal]) .eta-station.oben { order: -1; }
  .eta-station .eta-figur { width: var(--b, 110px); }
  .eta-schild { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
  .eta-station:not(.quer) .eta-schild { max-width: 168px; }
  .eta-station:has(.t-teil) .eta-schild { max-width: 240px; }
  .eta-bild:not([data-schmal]) .eta-station:is([data-art="lager"], [data-art="hackgutlager"]) .eta-schild { max-width: 150px; }
  .eta-knopfreihe { white-space: nowrap; }
  .eta-bild:not([data-schmal]) .eta-station:not(.quer) .eta-knopfreihe:has(:nth-child(3)) { display: block; margin: 5px 0 3px; }
  .eta-bild:not([data-schmal]) .eta-station:not(.quer) .eta-knopfreihe:has(:nth-child(3)) .eta-zeit { margin: 0 3px; }
  .eta-name { font-size: 14px; font-weight: 500; }
  .eta-schild .eta-zahl { font-size: 24px; }
  .eta-schild .eta-zahl.wort, .eta-bild[data-dicht] .eta-schild .eta-zahl.wort { font-size: 17px; max-width: 150px; }
  .eta-schild .eta-neben { font-size: 12.5px; }
  .eta-szenenfuss { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 16px 24px; padding-top: 16px; border-top: 1px solid var(--rand); }
  .eta-kennzahlen { margin: 0; display: flex; flex-wrap: wrap; gap: 12px 28px; }
  .eta-kennzahlen div { display: flex; flex-direction: column; gap: 1px; }
  .eta-kennzahlen dt { font-size: 12px; color: var(--text-2); }
  .eta-kennzahlen dd { margin: 0; font-size: 15px; font-weight: 500; font-variant-numeric: tabular-nums; }
  .eta-szenenfuss .eta-bedienung { flex: 1 1 300px; max-width: 420px; }
  .eta-station[data-aktion] { cursor: pointer; }
  .eta-station[data-aktion]:focus-visible { outline: 2px solid var(--akzent); outline-offset: 6px; border-radius: 12px; }
  .eta-station[aria-expanded="true"] { outline: 2px solid var(--akzent); outline-offset: 6px; border-radius: 12px; }
  .eta-stellen { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; padding: 12px; border-radius: 12px; background: var(--buehne); }
  .eta-stellen > b { font-weight: 500; }
  .eta-stellen .eta-soll { flex: 1 1 240px; max-width: 320px; }
  .eta-stellen .eta-modi { flex: 1 1 260px; max-width: 360px; }
  .eta-stellen .eta-knoepfe { flex: 0 1 180px; }
  .eta-stellen .zu { margin-left: auto; background: transparent; }
  .eta-stellen .eta-eigen { flex: 1 1 auto; }
  .eta-klappe .eta-eigen { padding-bottom: 6px; }
  .eta-neben.eta-eigen b { font-weight: 500; color: var(--text); }
  .eta-eigen [data-info] { cursor: pointer; }
  .eta-klappe.eta-inline { display: none; }
  .eta-bild[data-schmal] .eta-klappe.eta-inline { display: flex; padding: 0 0 4px 22px; }
  .eta-bild[data-schmal] ~ .eta-stellen { display: none; }
  .eta-bild[data-schmal] { display: flex; flex-direction: column; align-items: stretch; gap: 18px; padding: 0; }
  .eta-bild[data-schmal] .eta-spalte { display: contents; }
  .eta-bild[data-schmal] .eta-station { flex-direction: row; align-items: center; text-align: left; gap: 14px; padding-left: 22px; }
  .eta-bild[data-schmal] .eta-station .eta-figur { --b: 88px !important; }
  .eta-bild[data-schmal] .eta-station .eta-figur:has([data-breit]) { --b: 128px !important; }
  .eta-bild[data-schmal] .eta-station .eta-figur:has([data-bauart^="epe"]) { --b: 80px !important; margin: 0 4px; }
  .eta-bild[data-schmal] [data-art="puffer"] .eta-figur { --tankhoehe: 176px !important; }
  .eta-bild[data-schmal] [data-art="puffer"][data-kombi] .eta-figur { --tankhoehe: 232px !important; }

  .eta-kompakt { max-width: 480px; margin: 0 auto; }
  .eta-kompakt-kopf { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
  .eta-kompakt-kopf h3 { flex-shrink: 100000; margin: 0; font-size: 18px; font-weight: 500; }
  .eta-kompakt .eta-buehne { justify-content: space-between; padding: 12px; min-height: 0; }
  .eta-kompakt .eta-figur { width: var(--b); }
  .eta-kompakt .eta-haupt { flex: 0 1 auto; }
  .eta-kompakt .eta-zahl { font-size: 30px; }
  .eta-kompakt .eta-neben { white-space: nowrap; }
  .eta-gruppe { display: flex; align-items: center; gap: 10px; }
  .eta-liste { display: flex; flex-direction: column; }
  .eta-reihe { display: flex; align-items: center; gap: 12px; min-height: 56px; padding: 6px 0; border-top: 1px solid var(--rand); }
  .eta-reihe:first-child { border-top: 0; }
  .eta-reihe[data-aktion] { cursor: pointer; }
  .eta-reihe[data-aktion]:focus-visible { outline: 2px solid var(--akzent); outline-offset: 2px; }
  .eta-pfeil { color: var(--text-2); transition: transform .2s; }
  [aria-expanded="true"] .eta-pfeil { transform: rotate(180deg); }
  .eta-klappe { display: flex; flex-direction: column; gap: 8px; padding: 2px 0 14px; }
  .eta-symbol { position: relative; width: 36px; height: 36px; flex: none; border-radius: 10px; background: var(--flaeche); display: flex; align-items: center; justify-content: center; color: var(--text-2); }
  .eta-symbol[data-an] { background: var(--akzent); color: var(--auf-akzent); }
  .eta-reihe[data-meldung] .eta-symbol { background: var(--stoer); animation: eta-mahnen 1.8s ease-in-out infinite; }
  .eta-symbol .eta-meldezeichen { margin: 0; color: #fff; }
  .eta-symbol .eta-meldezeichen .eta-icon { width: 20px; height: 20px; }
  .eta-reihe-text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
  .eta-reihe-text b { font-weight: 500; }
  .eta-reihe-text span { font-size: 12px; color: var(--text-2); }
  .eta-reihe-wert { font-size: 17px; font-weight: 500; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .eta-reihe-wert.wort { max-width: 52%; font-size: 15px; white-space: normal; text-align: right; }
  .eta-unter { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; padding: 0 0 10px 48px; font-size: 13px; }
  .eta-unter[data-info], .eta-unter[data-aktion] { cursor: pointer; }
  .eta-unter[data-aktion] { align-items: center; }
  .eta-unter[data-aktion]:focus-visible { outline: 2px solid var(--akzent); outline-offset: 2px; }
  .eta-unter .eta-pfeil { width: 16px; height: 16px; }
  .eta-unter span:first-child { color: var(--text-2); min-width: 0; overflow-wrap: anywhere; }
  .eta-unter span:last-child { font-weight: 500; font-variant-numeric: tabular-nums; white-space: nowrap; }

  @keyframes eta-puls { 0%, 100% { box-shadow: 0 0 0 0 rgba(255, 155, 0, .55); } 50% { box-shadow: 0 0 0 5px rgba(255, 155, 0, 0); } }
  @keyframes eta-mahnen { 0%, 100% { opacity: 1; } 50% { opacity: .45; } }
  @keyframes eta-blinken { 0% { opacity: 1; } 100% { opacity: .25; } }
  @keyframes eta-scheinen { 0%, 100% { opacity: .75; } 50% { opacity: 1; } }
  @keyframes eta-lodern { 0%, 100% { transform: scale(1, 1) skewX(0deg); } 25% { transform: scale(.93, 1.09) skewX(-4deg); } 50% { transform: scale(1.05, .93) skewX(2deg); } 75% { transform: scale(.96, 1.06) skewX(4deg); } }
  @keyframes eta-zucken { 0% { opacity: 1; } 16% { opacity: .1; } 30% { opacity: 1; } 50% { opacity: 0; } 62% { opacity: 1; } 80% { opacity: .25; } }
  @keyframes eta-blitz { 0%, 100% { filter: drop-shadow(0 0 2px rgba(255, 207, 51, .5)); opacity: .85; } 50% { filter: drop-shadow(0 0 7px rgba(255, 207, 51, .95)); opacity: 1; } }
  @keyframes eta-glimmen { 0%, 100% { opacity: .45; } 50% { opacity: 1; } }
  @keyframes eta-funke { 0% { transform: translate(0, 0); opacity: 1; } 100% { transform: translate(var(--dx), var(--dy)); opacity: 0; } }
  @keyframes eta-kippen { 0%, 35% { transform: scaleY(1); } 50% { transform: scaleY(.1); } 65%, 100% { transform: scaleY(1); } }
  @keyframes eta-fallen { 0% { transform: translateY(0); opacity: 0; } 15% { opacity: 1; } 100% { transform: translateY(19px); opacity: 0; } }
  @keyframes eta-aufsteigen { 0% { transform: translateY(5px); opacity: 0; } 30% { opacity: .85; } 100% { transform: translateY(-7px); opacity: 0; } }
  @keyframes eta-fluss-kurz { to { stroke-dashoffset: -10.1; } }
  @keyframes eta-fluss { to { stroke-dashoffset: -13.1; } }
  @keyframes eta-stroemen { to { transform: translateY(18px); } }
  @keyframes eta-tropfen { 0% { transform: translateY(0); opacity: 0; } 20% { opacity: 1; } 100% { transform: translateY(13px); opacity: 0; } }
  @keyframes eta-schnecke { to { transform: translateX(12px); } }
  @keyframes eta-gluehstab { 0%, 100% { stroke-opacity: .75; } 50% { stroke-opacity: 1; } }
  @keyframes eta-drehen { to { transform: rotate(360deg); } }
  @keyframes eta-leuchten { 0%, 100% { fill-opacity: .78; } 50% { fill-opacity: 1; } }
  @keyframes eta-spuelen { 0% { transform: translateY(0); opacity: 0; } 12% { opacity: 1; } 85% { opacity: 1; } 100% { transform: translateY(24px); opacity: 0; } }
  @keyframes eta-korona { 0%, 100% { opacity: calc(.25 + .5 * var(--glut)); } 45% { opacity: calc(.45 + .55 * var(--glut)); } 60% { opacity: calc(.3 + .5 * var(--glut)); } }

  @media (hover: hover) {
    .eta-knopf:hover, .eta-rund:hover, .eta-frage button:hover, button.eta-chip:hover { filter: brightness(.95); }
    .eta-modus:not([aria-pressed="true"]):hover { color: var(--text); }
    .eta-zeilen div[data-info]:hover dt, .eta-kennzahlen div[data-info]:hover dt { color: var(--text); }
  }
  .eta[data-ruhe] *, .eta[data-ruhe] *::before, .eta[data-ruhe] *::after { animation: none !important; }
  @media (prefers-reduced-motion: reduce) { .eta *, .eta *::before, .eta *::after { animation: none !important; transition: none !important; } }
  @container (max-width: 480px) {
    .eta-zahl { font-size: 30px; }
    .eta-szene { padding: 14px; }
  }
  @container (max-width: 400px) {
    .eta-kompakt .eta-buehne { flex-wrap: nowrap; gap: 10px 6px; padding: 12px 6px; }
    .eta-kompakt .eta-buehne .eta-gruppe { gap: 8px; }
    .eta-kompakt .eta-buehne .eta-zahl { font-size: 26px; }
    .eta-kompakt .eta-buehne .eta-neben { white-space: normal; }
    .eta-kompakt .eta-buehne .eta-haupt { position: relative; }
    .eta-kompakt .eta-buehne .eta-label .eta-zeit { position: absolute; right: 0; bottom: -3px; width: 22px; height: 22px; margin: 0; }
    .eta-kompakt .eta-buehne .eta-label .eta-zeit::after { content: ""; position: absolute; inset: -9px; }
    .eta-kompakt .eta-buehne .eta-label .eta-zeit[data-aktion="saison"] { top: -5px; bottom: auto; }
    .eta-kompakt .eta-buehne .eta-haupt:has(.eta-zeit:not([data-aktion="saison"])) > :not(.eta-label) { padding-right: 26px; }
    .eta-reihe { flex-wrap: wrap; gap: 2px 10px; }
    .eta-unter { padding-left: 46px; }
    .eta-reihe-text { display: contents; }
    .eta-reihe-text b { order: 1; flex: 1 1 0; min-width: 0; overflow-wrap: anywhere; }
    .eta-reihe-wert { order: 2; }
    .eta-reihe > button, .eta-reihe > .eta-pfeil { order: 3; }
    .eta-reihe-text > span, .eta-reihe-text > .eta-balken { order: 4; flex: 0 0 calc(100% - 46px); margin-left: 46px; }
    .eta-reihe-text > b + span, .eta-reihe-text > b + .eta-balken { margin-top: -4px; }
    .eta-gruppe[data-meldung]::after { outline-offset: 1px; }
    .eta-reihe > .eta-zeit[data-aktion="lieferungen"] { order: 5; width: 28px; height: 28px; margin-left: auto; }
    .eta-reihe:has(> [data-aktion="lieferungen"]) .eta-reihe-text > span { flex: 1 1 0; min-width: 0; align-self: center; }
  }
  @container (max-width: 340px) {
    .eta-kompakt .eta-buehne .eta-figur { width: calc(var(--b) * .86); --tankhoehe: 68px !important; }
    .eta-kompakt .eta-buehne .eta-gruppe { gap: 6px; }
    .eta-kompakt .eta-buehne .eta-zahl { font-size: 24px; }
    .eta-kompakt .eta-buehne .eta-label, .eta-kompakt .eta-buehne .eta-neben { font-size: 11.5px; }
    .eta-reihe { column-gap: 6px; }
    .eta-reihe .eta-symbol { width: 30px; height: 30px; border-radius: 9px; }
    .eta-unter { padding-left: 36px; }
    .eta-reihe-text b { font-size: 13.5px; }
    .eta-reihe-wert { font-size: 15px; }
    .eta-reihe > .eta-zeit { width: 28px; height: 28px; }
    .eta-reihe-text > span, .eta-reihe-text > .eta-balken { flex-basis: calc(100% - 36px); margin-left: 36px; }
    .eta-reihe > .eta-zeit[data-aktion="heizkurve"] { order: 5; margin-left: auto; }
    .eta-reihe:has(> [data-aktion="heizkurve"]) .eta-reihe-text > span { flex: 1 1 calc(100% - 72px); min-width: 0; align-self: center; }
  }
  @container (max-width: 280px) {
    .eta-kompakt .eta-buehne { flex-wrap: wrap; }
  }
`;

const sym = (d, klasse = "") => `<svg class="eta-icon ${klasse}" viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
const UMLAUF = '<path d="M5 12a7 7 0 0 1 12-5l2 2"/><path d="M19 5v4h-4"/><path d="M19 12a7 7 0 0 1-12 5l-2-2"/><path d="M5 19v-4h4"/>';
const ICON = {
  menue: sym('<path d="M4 7h16M4 12h16M4 17h16"/>'),
  stift: sym('<path d="M4 20l4.2-1L19 8.2 15.8 5 5 15.8z"/><path d="M13.6 7.2l3.2 3.2"/>'),
  flamme: sym('<path d="M12 3c.6 3.2 4.5 5 4.5 9.5a4.5 4.5 0 0 1-9 0c0-2 .9-3.4 2-4.5.2 1.8 1 2.7 2 3-.3-3 .1-5.6.5-8z"/>'),
  uhr: sym('<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>'),
  blatt: sym('<path d="M5 19C5 10 10 5 19 5c0 9-5 14-14 14z"/><path d="M5 19c3-5 6-8 10-10"/>'),
  aus: sym('<path d="M12 3v8"/><path d="M6.3 7.2a8 8 0 1 0 11.4 0"/>'),
  besen: sym('<path d="M14.5 3.5l6 6"/><path d="M12 6l6 6-4.5 4.5-6-6z"/><path d="M7.5 10.5L3 20.5l10-4.5"/>'),
  box: sym('<path d="M4 8h16l-1.5 11h-13z"/><path d="M9 8V5h6v3"/>'),
  thermo: sym('<path d="M10 14.5V5a2 2 0 1 1 4 0v9.5a4 4 0 1 1-4 0z"/>'),
  minus: sym('<path d="M6 12h12"/>'),
  plus: sym('<path d="M12 6v12M6 12h12"/>'),
  kurve: sym('<path d="M4 4v16h16"/><path d="M7 8c4 1 6 4 7 6s2 3 4 3"/>'),
  saison: sym('<path d="M4 20h16"/><path d="M7.5 16.5V13M12 16.5V5M16.5 16.5V9"/>'),
  zu: sym('<path d="M6 6l12 12M18 6 6 18"/>'),
  brief: sym('<rect x="3.5" y="5.5" width="17" height="13" rx="2"/><path d="M4.2 7l7.8 6 7.8-6"/>'),
  kamera: sym('<rect x="3.5" y="7" width="11.5" height="10" rx="2"/><path d="M15 11l5.5-3v8L15 13"/>'),
  oeffnen: sym('<path d="M10 5H6.5A1.5 1.5 0 0 0 5 6.5v11A1.5 1.5 0 0 0 6.5 19h11a1.5 1.5 0 0 0 1.5-1.5V14"/><path d="M14 5h5v5M19 5l-8 8"/>'),
  zahnrad: sym('<path d="M10.2 5.5L10.6 3.3L13.4 3.3L13.8 5.5L15.3 6.2L17.2 4.9L19.1 6.8L17.8 8.7L18.5 10.2L20.7 10.6L20.7 13.4L18.5 13.8L17.8 15.3L19.1 17.2L17.2 19.1L15.3 17.8L13.8 18.5L13.4 20.7L10.6 20.7L10.2 18.5L8.7 17.8L6.8 19.1L4.9 17.2L6.2 15.3L5.5 13.8L3.3 13.4L3.3 10.6L5.5 10.2L6.2 8.7L4.9 6.8L6.8 4.9L8.7 6.2z"/><circle cx="12" cy="12" r="2.8"/>'),
  pfeil: sym('<path d="M6 9l6 6 6-6"/>', "eta-pfeil"),
  haken: sym('<path d="M5 12.5l4.5 4.5L19 7.5"/>'),
  warn: sym('<path d="M12 4l9 16H3z"/><path d="M12 10v4.5M12 17.5v.01"/>'),
  info: sym('<circle cx="12" cy="12" r="8.5"/><path d="M12 11.3v5M12 7.8v.01"/>'),
  getrennt: sym('<path d="M9 17H7a5 5 0 0 1-1.6-9.7"/><path d="M15 7h2a5 5 0 0 1 3.2 8.8"/><path d="M8 12h2.5M13.5 12H16"/><path d="M4 4l16 16"/>'),
  umlauf: sym(UMLAUF),
  umlaufAn: sym(UMLAUF, "eta-dreht"),
  blitz: sym('<path d="M13 3 5 13h6l-1 8 8-10h-6z"/>'),
  rohr: sym('<path d="M3 8h5a3 3 0 0 1 3 3v2a3 3 0 0 0 3 3h7"/>'),
  kontakt: sym('<path d="M2.5 15h3.6M17.9 15h3.6M7.6 14L16.5 8"/><circle cx="7.6" cy="15" r="1.5"/><circle cx="16.4" cy="15" r="1.5"/>'),
  tropfen: sym('<path d="M12 3.5s6 6.3 6 10.7a6 6 0 0 1-12 0c0-4.4 6-10.7 6-10.7z"/>'),
  heizung: sym('<rect x="3" y="6" width="18" height="11" rx="2"/><path d="M8 6v11M12 6v11M16 6v11M6 17v3M18 17v3"/>'),
  lager: sym('<path d="M5 21V10l7-6 7 6v11z"/><path d="M5 15h14"/>'),
  sonne: sym('<circle cx="12" cy="12" r="4"/><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8"/>'),
};

/** Zeichnet etwas beim ersten Mal und behält es. */
const einmal = (zeichnen) => {
  let bild;
  return () => (bild ??= zeichnen());
};
const reihe = (anzahl, zeichnen) => Array.from({ length: anzahl }, (_, i) => zeichnen(i)).join("");

/** Das Feuer in einem Sichtfenster des Kessels: Es steht bei 80, 108 auf dem Rost. */
const FLAMME = `
    <path class="fl" fill="#ff7a1a" d="M80 66C86 78 100 84 100 96C100 104 91 108 80 108C69 108 60 104 60 96C60 88 66 84 69 76C72 81 74 83 76 82C77 76 77 71 80 66Z"/>
    <path class="fl fl2" fill="#ffb020" d="M80 78C85 86 93 90 93 98C93 104 87 108 80 108C73 108 67 104 67 98C67 93 71 90 73 85C75 88 77 89 78 88C78 84 78 81 80 78Z"/>
    <path class="fl fl3" fill="#ffe08a" d="M80 90C83 94 87 97 87 101C87 105 84 108 80 108C76 108 73 105 73 101C73 97 77 94 80 90Z"/>
  `;

/** Holzscheite unter dem Feuer eines Stückholzkessels. */
const SCHEITE = `<g class="k-scheite">${[[53, 99], [107, 99], [70, 99], [90, 99]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="9" fill="#7a4a24"/><circle cx="${x}" cy="${y}" r="7" fill="#e0ac74"/><circle cx="${x}" cy="${y}" r="3.8" fill="none" stroke="#a9713a" stroke-width="1.4"/>`).join("")}</g>`;

/** Eckpunkte aus Text: "10,20 30,20" wird zu [[10, 20], [30, 20]]. */
const ecken = (text) => text.trim().split(/\s+/).map((punkt) => punkt.split(",").map(Number));

/** Der Umriss durch diese Eckpunkte. Mit r werden die Ecken rund. */
function umriss(text, r = 0) {
  const p = ecken(text), f = ([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`;
  if (!r) return `M${p.map(f).join("L")}Z`;
  const vor = (a, b) => {
    const l = Math.hypot(b[0] - a[0], b[1] - a[1]), k = Math.min(r, l / 2) / l;
    return [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k];
  };
  return `M${p.map((ecke, i) => `${f(vor(ecke, p.at(i - 1)))}Q${f(ecke)} ${f(vor(ecke, p[(i + 1) % p.length]))}`).join("L")}Z`;
}

/**
 * Eine Fläche aus Eckpunkten in ihrer Farbe und darüber ihr Licht:
 * eta-wand für Seitenwände, eta-blech für Fronten, eta-rohr für stehende
 * und eta-walze für liegende Rohre, eta-glanz für die gelbe Front.
 */
const platte = (text, farbe, licht = "", r = 0) => `<path d="${umriss(text, r)}" fill="var(--${farbe})"/>${licht ? `<path d="${umriss(text, r)}" fill="url(#${licht})"/>` : ""}`;
/** Schatten auf einer Fläche. */
const dunkler = (text, wie, r = 0) => `<path d="${umriss(text, r)}" fill="#000" opacity="${wie}"/>`;
/** Eine Kante, Fuge oder Stange als Linie. */
const linie = (weg, farbe, breite, mehr = "") => `<path d="${weg}" fill="none" stroke="var(--${farbe})" stroke-width="${breite}" stroke-linecap="round" stroke-linejoin="round" ${mehr}/>`;
const kreis = (x, y, rx, ry, farbe) => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="var(--${farbe})"/>`;
/** Der weiche Schatten auf dem Boden. */
const boden = (x, y, rx, ry) => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="url(#eta-bodenschatten)"/>`;

/** Die Front mit ihrer dunklen Dichtung und dem Licht darauf: gelb, am ePE-BW weiß. */
const front = (text, r = 0, farbe = "kessel-gelb", licht = "eta-glanz") => `<path d="${umriss(text, r)}" fill="var(--${farbe})" stroke="var(--kessel-sockel)" stroke-width="6" stroke-linejoin="round"/><path d="${umriss(text, r)}" fill="url(#${licht})"/>`;

/**
 * Der Bildschirm. text sind seine vier Ecken, links oben beginnend. Was
 * er zeigt, liegt auf derselben schrägen Fläche: oben der gelbe Balken,
 * in der Mitte der Kessel, außen kleine Zeilen.
 */
function bildschirm(text) {
  const [a, b, c, d] = ecken(text);
  const p = (u, v) => [0, 1].map((i) => a[i] * (1 - u) * (1 - v) + b[i] * u * (1 - v) + c[i] * u * v + d[i] * (1 - u) * v).map((n) => n.toFixed(1)).join(" ");
  const feld = (u, v, u2, v2, wie) => `<path d="M${p(u, v)}L${p(u2, v)}L${p(u2, v2)}L${p(u, v2)}Z" ${wie}/>`;
  const zeile = (u, u2, v) => `M${p(u, v)}L${p(u2, v)}`;
  return `${feld(0, 0, 1, 1, 'fill="var(--bildschirm)" stroke="var(--bildschirm-rand)" stroke-width="5" stroke-linejoin="round"')}
    ${feld(0.1, 0.17, 0.92, 0.88, 'fill="var(--kammer)"')}
    ${feld(0.14, 0.25, 0.66, 0.39, 'class="k-anzeige"')}
    ${feld(0.37, 0.5, 0.52, 0.8, 'fill="var(--kessel-gelb)"')}
    <path d="${zeile(0.16, 0.29, 0.55)}${zeile(0.16, 0.25, 0.7)}${zeile(0.73, 0.86, 0.32)}${zeile(0.73, 0.86, 0.5)}${zeile(0.73, 0.83, 0.68)}" stroke="var(--metall-dunkel)" stroke-width="7" stroke-linecap="round"/>`;
}

/** Eine Form in ihrer Farbe und darüber ihr Licht - für die runden Teile der Stokereinheit. */
const mitLicht = (form, farbe, licht, staerke = 1) => `<${form} fill="var(--${farbe})"/><${form} fill="url(#${licht})"${staerke === 1 ? "" : ` opacity="${staerke}"`}/>`;
const flaeche = (weg, farbe, licht, staerke) => mitLicht(`path d="${weg}"`, farbe, licht, staerke);
const kasten = (x, y, b, h, r, farbe, licht, staerke) => mitLicht(`rect x="${x}" y="${y}" width="${b}" height="${h}" rx="${r}"`, farbe, licht, staerke);
const walze = (x, y, b, h, r, farbe) => kasten(x, y, b, h, r, farbe, "eta-walze");

/** Schleuse, Motor und Stokerrohr liegen auf derselben Achse, die zum Kessel hin um 15 Grad ansteigt. */
const STOKERACHSE = "translate(0 560) rotate(-15)";

/**
 * Die Stokereinheit am Hackgutkessel, dem echten Gerät nachgezeichnet:
 * oben der Einwurf mit dem braunen Kugelgelenk, auf dem die Austragung
 * aus dem Lager sitzt - dort kommt im Anlagenbild die Leitung an, siehe
 * ein in GEHAEUSE. Darunter lässt die Zellradschleuse das Hackgut nach
 * unten in das Stokerrohr. Davor liegen Getriebe und Motor, links der
 * Kettenkasten.
 */
const stokereinheit = (lage) => `<g transform="${lage}">
  <path d="M194 900l14 96M224 905l9 112" stroke="var(--guss)" stroke-width="10" stroke-linecap="round"/>
  <path d="M176 962l46-8 5 13-46 9zM210 984l38-6 5 13-38 8z" fill="var(--motor)"/>
  <ellipse cx="208" cy="1004" rx="20" ry="8" fill="var(--kessel-sockel)"/><ellipse cx="234" cy="1026" rx="21" ry="8.5" fill="var(--kessel-sockel)"/>
  ${flaeche("M166 615C174 640 179 664 181 702L324 664C311 644 303 624 305 602Z", "guss", "eta-rohr")}
  <g transform="rotate(-7 235 610)">
    <ellipse cx="235" cy="618" rx="71" ry="17" fill="var(--guss)"/>
    <ellipse cx="235" cy="611" rx="71" ry="17" fill="var(--metall-hell)"/>
    <ellipse cx="235" cy="611" rx="62" ry="13" fill="var(--kessel-sockel)"/>
    <ellipse class="k-gelenk" cx="235" cy="613" rx="60" ry="11" fill="var(--gelenk)"/>
    <ellipse cx="222" cy="610" rx="34" ry="5" fill="#fff" opacity=".13"/>
  </g>
  <g transform="${STOKERACHSE}">
    ${walze(294, 178, 26, 78, 9, "guss")}
    ${flaeche("M150 166L112 191V261L150 292Z", "guss", "eta-walze")}
    ${walze(44, 194, 72, 64, 3, "guss")}
    ${walze(152, 160, 142, 144, 6, "guss")}
    ${[198, 246].map((u) => `<rect x="${u + 8}" y="162" width="9" height="140" fill="#000" opacity=".2"/>${walze(u, 158, 9, 146, 3, "motor")}`).join("")}
    ${walze(145, 153, 15, 156, 5, "motor")}${walze(284, 155, 14, 152, 5, "motor")}
    ${kasten(160, 168, 126, 30, 3, "motor", "eta-walze", 0.4)}
    ${[177, 208, 239, 270].map((u) => `<circle cx="${u}" cy="183" r="7" fill="var(--metall-hell)" stroke="var(--metall-dunkel)" stroke-width="2.5"/>`).join("")}
    <path d="M64 188l12 78" stroke="var(--metall-hell)" stroke-width="9" stroke-linecap="round"/><circle cx="64" cy="188" r="10" fill="var(--motor)" stroke="var(--metall-dunkel)" stroke-width="2.5"/><circle cx="76" cy="266" r="10" fill="var(--motor)" stroke="var(--metall-dunkel)" stroke-width="2.5"/>
    ${walze(166, 326, 20, 62, 3, "motor")}
    <path d="M80 318l14-14h66l10 14z" fill="var(--metall-hell)"/>
    ${kasten(80, 317, 90, 88, 5, "motor", "eta-walze", 0.75)}
    <path d="M82 358h62v24h26" fill="none" stroke="var(--metall-dunkel)" stroke-width="3" stroke-linejoin="round"/>
    ${walze(200, 306, 92, 84, 5, "guss")}
    ${walze(182, 296, 14, 108, 5, "motor")}${walze(197, 302, 8, 94, 3, "motor")}
    ${kasten(218, 314, 68, 60, 6, "metall-hell", "eta-walze", 0.35)}<rect x="218" y="314" width="68" height="60" rx="6" fill="none" stroke="var(--metall-dunkel)" stroke-width="2.5"/>
    ${[[226, 322], [278, 322], [226, 366], [278, 366]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="3.8" fill="var(--metall-dunkel)"/>`).join("")}
    ${flaeche("M291 300h22q24 4 24 47t-24 47h-22z", "guss", "eta-walze")}
    <path d="M30 146l20 5 38 254-18 15z" fill="var(--motor)"/>
    <path d="M-22 150L25 146Q38 145 40 158L73 400Q75 415 61 419L7 433Q-7 436-10 421L-37 169Q-39 152-22 150Z" fill="var(--kessel-sockel)" stroke="var(--metall-dunkel)" stroke-width="2.5"/>
    <path d="M-25 172L2 414" stroke="#fff" stroke-width="5" stroke-linecap="round" opacity=".16"/><path d="M-20 160L28 156" stroke="#fff" stroke-width="5" stroke-linecap="round" opacity=".16"/>
    <ellipse cx="18" cy="262" rx="14" ry="11" fill="#fff" opacity=".07"/>
  </g>
</g>`;

const stueckholz = (bauart) => bauart === "sh" || bauart === "esh";

/**
 * Der Blick auf die Kessel, für alle derselbe: dreh ist der Winkel, um den
 * man links vor dem Kessel steht, in Grad. auge und fern sind Augenhöhe und
 * Abstand, gemessen in Kesselhöhen.
 */
const BLICK = { dreh: 17, auge: 1.1, fern: 3.4 };
/** Wo der Boden in der Zeichnung liegt, die 180 hoch ist. */
const BODEN = 172;

/**
 * Der Raum, in dem ein Kessel dieser Höhe steht, in Millimetern: x nach
 * rechts, y nach oben, z nach hinten. Null ist unten links an der Front.
 * Senkrechtes bleibt senkrecht. Was man eher von oben sieht, ein Lager oder
 * einen Boden, bekommt eine größere augenhoehe, siehe BLICK. vorn, seite und oben liefern die Eckpunkte
 * einer Fläche für platte und front, quader zeichnet die drei Seiten, die
 * man von einem Kasten sieht.
 */
function raum(hoehe, augenhoehe = BLICK.auge) {
  const sin = Math.sin((BLICK.dreh * Math.PI) / 180), cos = Math.cos((BLICK.dreh * Math.PI) / 180);
  const auge = hoehe * augenhoehe, fern = hoehe * BLICK.fern;
  const nah = (x, z) => fern / (fern + x * sin + z * cos);
  const punkt = (x, y, z) => [(x * cos - z * sin) * nah(x, z), -(auge + (y - auge) * nah(x, z))];
  const text = (...punkte) => punkte.map((p) => punkt(...p).map((n) => n.toFixed(1)).join(",")).join(" ");
  const vorn = (x, y, x2, y2, z) => text([x, y2, z], [x2, y2, z], [x2, y, z], [x, y, z]);
  const seite = (z, y, z2, y2, x) => text([x, y2, z2], [x, y2, z], [x, y, z], [x, y, z2]);
  const oben = (x, z, x2, z2, y) => text([x, y, z2], [x2, y, z2], [x2, y, z], [x, y, z]);
  const quader = ([x, x2], [y, y2], [z, z2], farben) =>
    (farben.oben ? platte(oben(x, z, x2, z2, y2), ...farben.oben) : "") +
    (farben.seite ? platte(seite(z, y, z2, y2, x), ...farben.seite) : "") +
    (farben.vorn ? platte(vorn(x, y, x2, y2, z), ...farben.vorn) : "");
  const rohr = (x, z, d, y, y2, farbe = "kessel-dunkel") => {
    const [mx, my] = punkt(x, y2, z), [, uy] = punkt(x, y, z), r = (d / 2) * nah(x, z), flach = r * Math.max(0.08, (auge - y2) / fern + 0.05);
    return `<g class="k-stutzen">${platte(`${mx - r},${my} ${mx + r},${my} ${mx + r},${uy} ${mx - r},${uy}`, farbe, "eta-rohr")}${kreis(mx, my, r, flach, "kessel-sockel")}</g>`;
  };
  const knopf = (z, y, r, x, farbe) => {
    const [mx, my] = punkt(x, y, z);
    return kreis(mx.toFixed(1), my.toFixed(1), (r * sin * 1.25).toFixed(1), (r * nah(x, z)).toFixed(1), farbe);
  };
  const strich = (farbe, breite, ...punkte) => linie(`M${text(...punkte).replace(/ /g, "L").replace(/,/g, " ")}`, farbe, breite);
  const schatten = (x, x2, z, staerke = 26) => {
    const [a, ay] = punkt(x, 0, z), [b, by] = punkt(x2, 0, z), m = [(a + b) / 2, (ay + by) / 2 + 8].map((n) => n.toFixed(1));
    return `<g transform="translate(${m.join(" ")}) rotate(${((Math.atan2(by - ay, b - a) * 180) / Math.PI).toFixed(2)})">${boden(0, 0, ((b - a) / 2 + 30).toFixed(1), staerke)}</g>`;
  };
  return { punkt, text, vorn, seite, oben, quader, rohr, knopf, strich, schatten };
}

/**
 * Derselbe Raum mit seiner Lage auf der Zeichenfläche. mass sagt, wie groß
 * ein Millimeter in der Zeichnung ist, x, wo die linke Kante der Front
 * steht, unten, wo der Boden liegt. stelle rechnet einen Punkt im Raum auf
 * die Zeichenfläche um und lässt stehen, was schon dort liegt, ecken
 * mehrere auf einmal für umriss und platte. setzen zeichnet etwas in
 * Millimetern.
 */
function szene(hoehe, { mass, x, unten = BODEN, augenhoehe }) {
  const r = raum(hoehe, augenhoehe), stelle = (...p) => (p.length > 2 ? r.punkt(...p) : p).map((n, i) => (i ? unten : x) + n * mass);
  return {
    ...r, stelle, ecken: (...punkte) => punkte.map((p) => stelle(...p).map((n) => n.toFixed(1)).join(",")).join(" "),
    setzen: (inhalt) => `<g transform="translate(${x} ${unten}) scale(${mass})">${inhalt}</g>`,
  };
}

/**
 * Legt eine flache Zeichnung in den Raum: Das Feld mit linker und oberer
 * Kante, Breite und Höhe füllt danach die Fläche ab x, y mit Breite b und
 * Höhe h in der Tiefe z.
 */
const auflegen = (s, [x, y, b, h, z], [links, oben, breite, hoehe]) => {
  const [ax, ay] = s.stelle(x, y + h / 2, z), [bx, by] = s.stelle(x + b, y + h / 2, z), [, oy] = s.stelle(x + b / 2, y + h, z), [, uy] = s.stelle(x + b / 2, y, z);
  const m = [(bx - ax) / breite, (by - ay) / breite, 0, (uy - oy) / hoehe], mitte = [links + breite / 2, oben + hoehe / 2];
  return `matrix(${[...m, (ax + bx) / 2 - mitte[0] * m[0], (oy + uy) / 2 - mitte[0] * m[1] - mitte[1] * m[3]].map((n) => +n.toFixed(4)).join(" ")})`;
};

/**
 * Ein Sichtfenster in einer Front: ein Rahmen und dahinter die Öffnung mit
 * ihrer Tiefe. Man sieht schräg hinein, deshalb rechts und unten die
 * Laibung. x, y, b und h sind der Rahmen in der Tiefe z, rand seine Stärke.
 * feld ist die Fläche der Zeichnung, die in der Öffnung liegt, tief ihre
 * Tiefe und rahmen seine Farbe.
 *
 * Zurück kommt, was das Fenster mit seinem Inhalt zeichnet. davor liegt
 * über dem Rahmen, schein bekommt die Öffnung als Umriss.
 */
const sichtfenster = (s, [x, y, b, h, z], rand, feld, { tief = 90, rahmen = "kessel-dunkel" } = {}) => {
  const links = x + rand, rechts = x + b - rand, unten = y + rand, oben = y + h - rand, hinten = z + tief;
  const kante = (d) => s.ecken([x + d, y + h - d, z], [x + b - d, y + h - d, z], [x + b - d, y + d, z], [x + d, y + d, z]);
  const rund = (s.stelle(x + b, y, z)[0] - s.stelle(x, y, z)[0]) * 0.09, aussen = umriss(kante(0), rund), innen = umriss(kante(rand), rund * 0.6);
  const seite = umriss(s.ecken([rechts, oben, hinten], [rechts, oben, z], [rechts, unten, z], [rechts, unten, hinten])), bank = umriss(s.ecken([links + tief * 0.32, unten, hinten], [rechts, unten, hinten], [rechts, unten, z], [links, unten, z]));
  const lage = auflegen(s, [links, unten, b - 2 * rand, h - 2 * rand, z + tief / 2], feld);
  return (inhalt, { schein = () => "", davor = () => "" } = {}) => `<path d="${aussen}" fill="var(--${rahmen})"/><path d="${innen}" fill="var(--kammer)"/><path d="${seite}" fill="var(--laibung)"/><path d="${bank}" fill="var(--laibung-hell)"/>
    ${schein(innen)}<g transform="${lage}">${inhalt}</g><path d="${aussen}${innen}" fill-rule="evenodd" fill="var(--${rahmen})"/>${davor(aussen)}`;
};

/**
 * Der Kanal, in dem die Schnecke das Hackgut in den Kessel schiebt: eckig,
 * auf derselben Achse wie die Stokereinheit davor, siehe STOKERACHSE. Er
 * endet bündig an der Seitenwand, rundherum sitzt ein Flansch. wand ist die
 * Mitte seiner vorderen Kante, f der Maßstab der Stokereinheit.
 */
const stokerkanal = (r, wand, f) => {
  const [x, y, z] = wand, hoch = 56 * f, tief = 94 * f, winkel = (15 * Math.PI) / 180;
  const ecke = (y2, z2) => r.punkt(x, y2, z2), weg = ([a, b], s) => [a - s * f * Math.cos(winkel), b + s * f * Math.sin(winkel)];
  const text = (...punkte) => punkte.map((p) => p.map((n) => n.toFixed(1)).join(",")).join(" ");
  const oben = ecke(y + hoch, z), unten = ecke(y - hoch, z), hinten = ecke(y + hoch, z + tief), mitte = oben.map((n, i) => (n + hinten[i]) / 2);
  return `${platte(r.seite(z - 16, y - hoch - 20, z + tief + 16, y + hoch + 20, x), "kessel-sockel")}
    ${platte(text(weg(hinten, 240), hinten, oben, weg(oben, 240)), "motor")}
    ${[22, 48, 74].map((s) => { const [a, b] = weg(mitte, s); return kreis(a.toFixed(1), b.toFixed(1), 5.5 * f, 3.4 * f, "metall-dunkel"); }).join("")}
    ${platte(text(weg(oben, 240), oben, unten, weg(unten, 240)), "guss", "eta-wand")}${dunkler(text(weg(oben, 240), oben, unten, weg(unten, 240)), 0.3)}
    ${linie(`M${text(weg(oben, 240), oben).replace(" ", "L")}`, "metall-hell", 4)}
    <g transform="${stokerLage(r, wand, f)}"><g transform="${STOKERACHSE}"><path d="M306 258h26v24h-26z" fill="#c8322b"/><path d="M306 282h26v9h-26z" fill="var(--kessel-sockel)"/></g></g>`;
};

/** Setzt die Stokereinheit so an, dass ihr Rohr an dieser Stelle im Kessel verschwindet. f ist ihr Maßstab. */
const stokerLage = (r, wand, f) => {
  const [x, y] = r.punkt(...wand);
  return `translate(${(x - 500 * f).toFixed(1)} ${(y - 780 * f).toFixed(1)}) scale(${f})`;
};
/** Wo dabei ihr Kugelgelenk zu liegen kommt. */
const stokerGelenk = (r, wand, f) => r.punkt(...wand).map((n, i) => n + (i ? 611 - 780 : 235 - 500) * f);

const WAND = ["blech", "eta-wand"], HELL = ["blech-hell"], DUNKEL = ["kessel-dunkel"], SOCKEL = ["kessel-sockel"], KISTE = ["kiste", "eta-blech"];

/**
 * Setzt ein Gehäuse aus seinen Maßen in Millimetern zusammen, siehe raum.
 * mass sagt, wie groß ein Millimeter in der Zeichnung ist, x, wo die linke
 * Kante der Front steht, breite, wie breit die Zeichnung wird.
 *
 * zeichnen liefert die Teile: bild ist der Kessel selbst, seite steht an der
 * Seitenwand, hebel ist der Griff am SH, pelletteil der Schrank am TWIN,
 * davor liegt über allem. fenster, tauscher und pelletfenster sind die
 * Sichtfenster mit linker und unterer Kante, Breite und Tiefe; das des
 * Brennwert-Wärmetauschers sitzt sonst über dem Brennraum. aus ist die
 * Stelle, an der die Leitung den Kessel verlässt, ein die, an der der
 * Brennstoff ankommt, im Raum oder schon auf der Zeichenfläche. Mit fall
 * kommt er von oben, so viele Pixel hoch.
 */
function gehaeuseBauen(hoehe, { mass, x, breite, fall }, zeichnen) {
  const s = szene(hoehe, { mass, x });
  const { fenster, tauscher = [fenster[0], fenster[1] + fenster[2] * 0.7 + 26, fenster[2], fenster[3]], pelletfenster, aus, ein, ...teile } = zeichnen(s);
  const oeffnung = ([fx, fy, fb, fz], hoch, rand, feld, wie) => sichtfenster(s, [fx, fy, fb, fb * hoch, fz], fb * rand, feld, wie);
  return {
    ...teile, breite, fall, setzen: s.setzen, aus: s.stelle(...aus), ein: s.stelle(...ein),
    fenster: oeffnung(fenster, 0.694, 0.061, [37, 62, 86, 56]),
    tauscher: oeffnung(tauscher, 0.7, 0.061, [30.4, 42.2, 60.2, 39.6]),
    pelletfenster: pelletfenster && oeffnung(pelletfenster, 0.935, 0.065, [3, 3, 40, 37], { rahmen: "kessel-sockel" }),
  };
}

/** Der Bildschirm seitlich an der Tür von SH und eHACK, zum Betrachter gedreht. h ist seine Oberkante. */
const seitlich = (r, h, z) => `${platte(r.text([-6, h - 8, z + 60], [52, h + 22, z + 8], [52, h - 175, z + 8], [-6, h - 150, z + 60]), "kessel-sockel")}
  ${bildschirm(r.text([-168, h, z + 128], [18, h, z - 8], [-8, h - 148, z - 26], [-196, h - 148, z + 112]))}`;

/** Der ePE, von dem es die Fassung mit Brennwert-Wärmetauscher in Weiß gibt. Der Bildschirm sitzt hinter der Tür. */
const epe = (...farben) => gehaeuseBauen(1500, { mass: 0.108, x: 24, breite: 94, fall: 14 }, (r) => ({
  bild: `${r.schatten(-40, 660, 60)}
    ${r.quader([24, 626], [0, 40], [30, 610], { seite: SOCKEL, vorn: SOCKEL })}
    ${r.quader([0, 650], [36, 1486], [541, 635], { seite: DUNKEL, oben: SOCKEL })}
    ${r.rohr(129, 592, 58, 1470, 1566)}${r.rohr(240, 592, 58, 1470, 1566)}
    ${r.quader([0, 650], [36, 1500], [24, 541], { seite: WAND, oben: HELL })}
    ${dunkler(r.seite(28, 1150, 44, 1250, 0), 0.35)}
    ${platte(r.seite(6, 44, 26, 1492, 3), "kessel-sockel")}
    ${front(r.vorn(0, 36, 650, 1500, 0), 24, ...farben)}`,
  fenster: [68, 150, 514, 0], aus: [648, 1010, 0], ein: [129, 1566, 592],
}));

/**
 * PU und PC bis 2016: rundum grau, die Front ohne dunkle Dichtung, mit einer Lade über die ganze Breite.
 * Der Bildschirm liegt oben auf einem leicht nach vorn geneigten Pult. b, h
 * und tief sind ihre Maße, lade ist die Höhe der Lade.
 */
const grau = (b, h, tief, lade, lage) => () => gehaeuseBauen(h, { ...lage, fall: 14 }, (r) => ({
  bild: `${r.schatten(-40, b + 12, 60)}
    ${r.quader([0, b], [0, h], [120, tief], { seite: ["kessel-dunkel", "eta-wand"], oben: HELL })}
    ${r.strich("kessel-sockel", 4, [0, 100, 120], [0, 100, tief])}
    ${r.rohr(44, tief - 79, 58, h - 4, h + 93)}${r.rohr(150, tief - 79, 58, h - 4, h + 93)}${r.rohr(b - 168, tief - 153, 120, h - 4, h + 53)}
    ${r.quader([0, b], [0, h], [0, 120], { seite: ["blech-hell", "eta-wand"], oben: HELL })}
    ${platte(r.vorn(0, 0, b, h, 0), "blech-hell", "eta-weissglanz", 6)}
    ${platte(r.vorn(38, lade + 2, b - 24, h - 35, 0), "blech", "eta-weissglanz")}${dunkler(r.vorn(38, h - 49, b - 24, h - 35, 0), 0.2)}${dunkler(r.vorn(38, lade + 2, 50, h - 35, 0), 0.16)}
    ${r.strich("blech-dunkel", 4, [0, lade - 4, 0], [b, lade - 4, 0])}`,
  davor: `${platte(r.text([204, h + 84, 282], [204, h + 6, 112], [204, h, 112], [204, h, 292]), "kessel-sockel")}
    ${bildschirm(r.text([204, h + 84, 282], [448, h + 84, 282], [448, h + 6, 112], [204, h + 6, 112]))}`,
  fenster: [b * 0.51, lade + 130, b * 0.42, 0], tauscher: [b * 0.07, lade + 130, b * 0.4, 0], aus: [b - 2, h * 0.67, 0], ein: [44, h + 93, tief - 79],
}));

/** PU und PC seit 2016: links dunkel, rechts gelb. Am PC steht die Aschebox davor. */
const puGelb = () => gehaeuseBauen(1067, { mass: 0.138, x: 23, breite: 154, fall: 14 }, (r) => ({
  bild: `${r.schatten(-40, 1060, 60)}
    ${r.quader([10, 1036], [0, 52], [20, 570], { seite: SOCKEL, vorn: SOCKEL })}
    ${r.rohr(44, 504, 58, 1040, 1160)}${r.rohr(150, 504, 58, 1040, 1160)}
    ${r.quader([0, 1048], [45, 1040], [16, 583], { seite: WAND })}
    ${r.knopf(180, 560, 30, 0, "kessel-dunkel")}${r.knopf(330, 600, 30, 0, "kessel-dunkel")}
    ${r.quader([-6, 1054], [1030, 1067], [10, 583], { seite: HELL, oben: HELL, vorn: ["blech"] })}
    ${r.strich("blech-dunkel", 3, [470, 1067, 10], [470, 1067, 583])}
    ${r.rohr(880, 430, 120, 1060, 1120, "metall")}
    ${platte(r.seite(0, 45, 18, 1046, 0), "kessel-sockel")}${platte(r.vorn(0, 45, 1048, 1046, 4), "kessel-sockel")}
    ${platte(r.vorn(0, 45, 456, 1046, 0), "kessel-dunkel", "eta-blech", 5)}
    ${front(r.vorn(462, 45, 1048, 1046, 0), 6)}`,
  davor: bildschirm(r.text([-22, 1196, 100], [218, 1196, 76], [242, 1040, -2], [2, 1040, 22])),
  fenster: [514, 170, 482, 0], aus: [1046, 720, 0], ein: [44, 1160, 504],
}));

const pcGelb = () => gehaeuseBauen(1297, { mass: 0.118, x: 25, breite: 157, fall: 14 }, (r) => ({
  bild: `${r.schatten(-40, 1120, 60)}
    ${r.quader([10, 1098], [0, 52], [20, 690], { seite: SOCKEL, vorn: SOCKEL })}
    ${r.rohr(44, 625, 58, 1270, 1390)}${r.rohr(150, 625, 58, 1270, 1390)}
    ${r.quader([0, 1110], [45, 1270], [16, 702], { seite: WAND })}
    ${r.knopf(200, 620, 30, 0, "kessel-dunkel")}${r.knopf(370, 670, 30, 0, "kessel-dunkel")}
    ${r.quader([-6, 1116], [1260, 1297], [10, 702], { seite: HELL, oben: HELL, vorn: ["blech"] })}
    ${r.strich("blech-dunkel", 3, [470, 1297, 10], [470, 1297, 702])}
    ${r.rohr(950, 470, 135, 1290, 1350, "metall")}
    ${platte(r.seite(0, 45, 18, 1276, 0), "kessel-sockel")}${platte(r.vorn(0, 45, 1110, 1276, 4), "kessel-sockel")}
    ${platte(r.vorn(0, 45, 456, 1276, 0), "kessel-dunkel", "eta-blech", 5)}
    ${front(r.vorn(462, 336, 1110, 1276, 0), 6)}
    ${r.quader([470, 1104], [30, 312], [-240, 10], { seite: ["kiste"], oben: ["rost"], vorn: KISTE })}
    ${dunkler(r.seite(-240, 30, 10, 312, 470), 0.3)}${r.quader([470, 500], [300, 312], [-240, 10], { oben: SOCKEL })}${r.quader([1076, 1104], [300, 312], [-240, 10], { oben: SOCKEL })}`,
  davor: bildschirm(r.text([-22, 1430, 100], [226, 1430, 76], [250, 1270, -2], [2, 1270, 22])),
  fenster: [526, 440, 520, 0], aus: [1108, 900, 0], ein: [44, 1390, 625],
}));

/** Der SH: Der Bildschirm sitzt seitlich an der Tür. hebel ist der Griff, mit dem man den Wärmetauscher reinigt; ihn hat nur ein SH ohne automatische Reinigung. */
const shKessel = (r) => `${r.schatten(-10, 660, 230, 44)}
    ${r.quader([20, 628], [0, 108], [278, 1018], { seite: SOCKEL, vorn: SOCKEL })}
    ${r.rohr(364, 1006, 150, 1490, 1560)}
    ${r.quader([0, 648], [104, 1504], [292, 1029], { seite: WAND, oben: HELL, vorn: HELL })}
    ${r.quader([58, 600], [104, 1504], [31, 292], { seite: DUNKEL, oben: SOCKEL })}
    ${platte(r.seite(8, 108, 34, 1500, 2), "kessel-sockel")}
    ${front(r.vorn(0, 104, 618, 1504, 0), 5)}`;
const SH_FENSTER = [58, 215, 502, 0];

const sh = () => gehaeuseBauen(1504, { mass: 0.108, x: 36, breite: 104 }, (r) => ({
  bild: shKessel(r),
  seite: [608, 482].map((y) => `${r.knopf(780, y + 44, 26, -4, "kessel-sockel")}${r.quader([-58, 0], [y, y + 78], [800, 905], { seite: HELL, vorn: ["blech-dunkel"], oben: ["blech"] })}${r.knopf(850, y + 38, 22, -58, "kessel-sockel")}`).join(""),
  hebel: `<g class="k-hebel">${r.strich("griff", 22, [-4, 1130, 930], [-66, 1130, 930], [-66, 1010, 850])}${r.strich("griff", 34, [-66, 1000, 845], [-66, 880, 765])}</g>`,
  davor: seitlich(r, 1392, 120),
  fenster: SH_FENSTER, aus: [616, 1010, 0], ein: [0, 260, 700],
}));

/** Der Pelletteil steht links am SH, ein Stück hinter der Tür: grau, niedriger als der Kessel, mit vorstehender Aschebox. */
const shTwin = () => gehaeuseBauen(1504, { mass: 0.105, x: 94, breite: 158, fall: 16 }, (r) => ({
  bild: shKessel(r),
  pelletteil: `${r.schatten(-680, -20, 420, 20)}
    ${r.quader([-655, -10], [0, 60], [390, 1015], { seite: SOCKEL, vorn: SOCKEL })}
    ${r.rohr(-619, 899, 58, 1230, 1350)}${r.rohr(-520, 899, 58, 1230, 1350)}
    ${r.quader([-667, 0], [56, 1253], [380, 1029], { seite: WAND, oben: HELL })}
    ${r.knopf(514, 848, 34, -667, "kessel-sockel")}${r.knopf(753, 848, 34, -667, "kessel-sockel")}
    ${platte(r.vorn(-60, 60, 0, 1250, 372), "kessel-sockel")}
    ${platte(r.vorn(-667, 268, -52, 1253, 362), "blech-dunkel", "eta-wand", 4)}${r.strich("blech-hell", 8, [-660, 280, 362], [-660, 1245, 362])}
    ${platte(r.vorn(-667, 60, 0, 268, 362), "kiste", "eta-blech")}
    ${r.quader([-284, -10], [30, 272], [156, 362], { seite: ["kiste"], oben: DUNKEL, vorn: KISTE })}${dunkler(r.seite(156, 30, 362, 272, -284), 0.35)}
    ${r.strich("metall-hell", 9, [-284, 262, 210], [-284, 200, 210])}${r.strich("metall-dunkel", 3, [-280, 262, 156], [-14, 262, 156])}`,
  davor: seitlich(r, 1392, 120),
  fenster: SH_FENSTER, pelletfenster: [-548, 540, 380, 362], aus: [616, 1010, 0], ein: [-619, 1350, 899],
}));

/** Der eSH: runde Ecken, dunkler Rücken, der Bildschirm obenauf. */
const eshKessel = (r) => `${r.schatten(-10, 600, 90, 34)}
    ${r.quader([16, 570], [0, 54], [107, 1057], { seite: SOCKEL, vorn: SOCKEL })}
    ${r.quader([0, 586], [40, 1246], [701, 1072], { seite: DUNKEL, oben: SOCKEL })}
    ${r.quader([0, 586], [40, 1250], [24, 701], { seite: ["blech-hell", "eta-wand"], oben: HELL })}
    ${linie(umriss(r.seite(166, 565, 439, 1110, 0)), "blech-dunkel", 4)}${reihe(9, (i) => r.strich("blech-dunkel", 6, [0, 760 + i * 20, 270], [0, 760 + i * 20, 335]))}
    ${platte(r.oben(40, 55, 550, 278, 1250), "kessel-sockel")}
    ${platte(r.seite(6, 44, 26, 1246, 3), "kessel-sockel")}
    ${front(r.vorn(0, 36, 586, 1250, 0), 26)}`;
const ESH_FENSTER = [56, 140, 474, 0];
const eshBildschirm = (r) => bildschirm(r.text([118, 1398, 170], [352, 1398, 148], [376, 1244, 66], [142, 1244, 88]));

const esh = () => gehaeuseBauen(1250, { mass: 0.122, x: 40, breite: 108 }, (r) => ({
  bild: eshKessel(r), davor: eshBildschirm(r), fenster: ESH_FENSTER, aus: [584, 850, 0], ein: [0, 260, 700],
}));

/** Am eSH ist der Pelletteil dunkel, gleich hoch und hat die Ascheklappe im Sockel. */
const eshTwin = () => gehaeuseBauen(1250, { mass: 0.118, x: 92, breite: 157, fall: 16 }, (r) => ({
  bild: eshKessel(r),
  pelletteil: `${r.schatten(-660, -60, 90, 20)}
    ${r.quader([-640, -84], [0, 60], [40, 440], { seite: SOCKEL, vorn: SOCKEL })}
    ${r.quader([-90, 0], [40, 1190], [60, 460], { vorn: SOCKEL, oben: SOCKEL })}
    ${r.rohr(-560, 440, 62, 1230, 1372)}${r.rohr(-392, 440, 62, 1230, 1372)}
    ${r.quader([-649, -74], [40, 1250], [24, 460], { seite: WAND, oben: HELL })}
    ${platte(r.seite(6, 44, 26, 1246, -646), "kessel-sockel")}
    ${platte(r.vorn(-649, 36, -74, 1250, 0), "kessel-sockel", "", 24)}
    ${platte(r.vorn(-649, 208, -74, 1250, 0), "kessel-dunkel", "eta-blech", 24)}
    ${linie(umriss(r.vorn(-480, 50, -240, 180, 0)), "kammer", 5)}${platte(r.vorn(-396, 118, -318, 138, 0), "metall-dunkel", "", 6)}`,
  davor: eshBildschirm(r),
  fenster: ESH_FENSTER, pelletfenster: [-532, 470, 340, 0], aus: [584, 850, 0], ein: [-560, 1372, 440],
}));

/** Der eHACK: hohe Front über der Aschebox, links die Stokereinheit. */
const ehack = () => gehaeuseBauen(1547, { mass: 0.104, x: 86, breite: 166, fall: 24 }, (r) => ({
  bild: `${r.schatten(-10, 740, -120, 30)}${r.schatten(-520, -230, 400, 24)}
    ${r.rohr(323, 1210, 150, 1530, 1612)}
    ${r.quader([10, 700], [8, 110], [40, 1285], { seite: SOCKEL, oben: SOCKEL })}
    ${r.quader([0, 710], [104, 1547], [286, 1238], { seite: WAND, oben: HELL, vorn: HELL })}
    ${r.strich("blech-dunkel", 4, [0, 822, 336], [0, 822, 1238])}${r.strich("blech-dunkel", 4, [0, 457, 336], [0, 457, 1238])}
    ${r.quader([0, 710], [104, 1547], [286, 330], { seite: HELL })}${r.strich("blech-hell", 4, [0, 108, 286], [0, 1543, 286])}
    ${stokerkanal(r, [0, 352, 348], 1.42)}
    ${stokereinheit(stokerLage(r, [0, 352, 348], 1.42))}
    ${r.quader([58, 660], [104, 1547], [30, 286], { seite: DUNKEL, oben: SOCKEL })}
    ${platte(r.vorn(0, 104, 710, 370, 40), "kessel-sockel")}
    ${platte(r.seite(8, 361, 34, 1543, 2), "kessel-sockel")}
    ${front(r.vorn(0, 357, 710, 1547, 0), 5)}
    ${r.quader([0, 710], [34, 322], [-250, 30], { seite: ["kiste"], oben: ["rost"], vorn: KISTE })}${dunkler(r.seite(-250, 34, 30, 322, 0), 0.3)}
    ${r.quader([0, 32], [310, 324], [-250, 30], { oben: SOCKEL })}${r.quader([678, 710], [310, 324], [-250, 30], { oben: SOCKEL })}
    ${platte(r.seite(-190, 230, -110, 262, 0), "kammer")}${r.strich("metall-dunkel", 13, [40, 240, -250], [58, 270, -250])}${r.strich("metall-dunkel", 3, [6, 314, -250], [704, 314, -250])}`,
  davor: seitlich(r, 1384, 110),
  fenster: [66, 470, 578, 0], aus: [708, 1060, 0], ein: stokerGelenk(r, [0, 352, 348], 1.42),
}));

/** Sein Vorgänger HACK: gelbe Seiten, oben eine dunkle Blende mit dem Bildschirm, darunter die Tür über die ganze Breite mit ihrem langen Griffrohr, die Aschebox hat Rollen. */
const hack = () => gehaeuseBauen(1468, { mass: 0.108, x: 92, breite: 168, fall: 24 }, (r) => {
  const gelb = ["kessel-gelb"], wand = ["kessel-gelb", "eta-wand"], stoker = [r, [0, 350, 440], 1.42];
  const schraege = (x, x2) => r.text([x, 1468, 70], [x2, 1468, 70], [x2, 1275, -4], [x, 1275, -4]);
  const rad = (x) => `${r.knopf(-52, 44, 44, x + 26, "kessel-sockel")}${platte(r.vorn(x, 2, x + 26, 87, -52), "kessel-sockel")}${r.knopf(-52, 44, 44, x, "kessel-dunkel")}${r.knopf(-52, 44, 15, x, "metall-dunkel")}`;
  return {
    bild: `${r.schatten(-10, 640, 20, 30)}${r.schatten(-520, -230, 490, 24)}
    ${r.quader([20, 590], [0, 112], [140, 1085], { seite: SOCKEL, oben: SOCKEL, vorn: SOCKEL })}
    ${r.rohr(345, 1060, 150, 1450, 1530)}
    ${r.quader([0, 610], [107, 1468], [130, 1100], { seite: wand, oben: gelb, vorn: gelb })}
    ${dunkler(r.oben(0, 130, 610, 1100, 1468), 0.06)}${r.strich("kessel-rand", 4, [0, 1376, 130], [0, 1376, 1100])}
    ${r.quader([-90, 0], [930, 1260], [780, 1090], { seite: wand, vorn: gelb, oben: gelb })}${dunkler(r.vorn(-90, 930, 0, 1260, 780), 0.07)}${r.strich("kessel-rand", 3, [-90, 1260, 1090], [-90, 1260, 780], [-90, 930, 780])}
    ${stokerkanal(...stoker)}
    <g style="--guss:var(--guss-dunkel)">${stokereinheit(stokerLage(...stoker))}</g>
    ${platte(r.vorn(0, 107, 610, 404, 126), "kessel-sockel")}
    ${r.quader([0, 610], [402, 1060], [12, 131], { seite: wand })}${r.strich("kessel-rand", 3, [0, 402, 131], [0, 1060, 131])}
    ${platte(r.vorn(0, 402, 610, 1060, 12), "kessel-gelb", "eta-glanz")}${r.strich("kessel-rand", 4, [0, 402, 12], [0, 1060, 12])}${r.strich("kessel-sockel", 5, [0, 402, 12], [610, 402, 12], [610, 1060, 12])}
    ${dunkler(r.vorn(66, 404, 84, 1052, 12), 0.16)}${platte(r.vorn(34, 392, 66, 1060, -16), "kessel-sockel", "eta-rohr", 7)}
    ${platte(r.text([-6, 1468, 150], [-6, 1468, 70], [-6, 1275, -4], [-6, 1046, -4], [-6, 1046, 150]), "kessel-sockel")}
    ${platte(r.oben(-6, 70, 616, 150, 1470), "kessel-dunkel")}
    ${platte(schraege(-6, 616), "kessel-dunkel")}${dunkler(schraege(-6, 616), 0.3)}${r.strich("kessel-sockel", 4, [-6, 1464, 70], [-6, 1275, -4], [-6, 1048, -4])}
    ${platte(r.vorn(-6, 1046, 616, 1275, -4), "kessel-dunkel", "eta-blende")}${r.strich("metall-dunkel", 3, [-4, 1275, -4], [614, 1275, -4])}
    ${r.quader([20, 600], [44, 363], [-73, 150], { seite: ["kiste"], oben: DUNKEL, vorn: KISTE })}${dunkler(r.seite(-73, 44, 150, 363, 20), 0.35)}${r.strich("metall-dunkel", 3, [24, 352, -73], [596, 352, -73])}
    ${[296, 232].map((y) => r.strich("metall-dunkel", 13, [300, y, -73], [300, y, -73])).join("")}${r.strich("metall-dunkel", 16, [20, 330, 20], [20, 290, 20])}
    ${r.strich("metall-dunkel", 10, [40, 34, -73], [596, 34, -73])}${rad(2)}${rad(594)}`,
    davor: `${platte(r.text([330, 1456, 66], [586, 1456, 66], [586, 1288, 2], [330, 1288, 2]), "blech-hell")}${bildschirm(r.text([376, 1428, 55], [548, 1428, 55], [548, 1310, 10], [376, 1310, 10]))}`,
    fenster: [120, 560, 434, 12], aus: [608, 1000, 0], ein: stokerGelenk(...stoker),
  };
});

/**
 * Die Gehäuse, je Bauart nach den Maßen der echten Kessel, siehe
 * gehaeuseBauen. Mit Pelletteil hat ein Stückholzkessel sein eigenes.
 */
const GEHAEUSE = {
  pu: puGelb, pc: pcGelb, pugrau: grau(1048, 1067, 583, 310, { mass: 0.138, x: 23, breite: 154 }), pcgrau: grau(1110, 1297, 702, 325, { mass: 0.118, x: 26, breite: 150 }),
  epe: () => epe(), epebw: () => epe("kessel-weiss", "eta-weissglanz"), sh, esh, shtwin: shTwin, eshtwin: eshTwin, ehack, hack,
};
const GEBAUT = {};

/** Das Gehäuse dieses Kessels. Gezeichnet wird es beim ersten Mal und dann behalten. */
const gehaeuse = (kessel) => {
  const art = stueckholz(kessel.bauart) && kessel.pelletteil ? `${kessel.bauart}twin` : kessel.bauart;
  return (GEBAUT[art] ??= GEHAEUSE[art]());
};

/** Ein Punkt der Zeichnung als Anteil ihrer Breite und Höhe, siehe EIN und AUS. stelle ist ein oder aus. */
const amKessel = (kessel, stelle) => {
  const { breite, [stelle]: [x, y] } = gehaeuse(kessel);
  return [x / breite, y / 180];
};

/**
 * Der Pelletteil eines SH TWIN mit seinem eigenen Sichtfenster, das zeigt,
 * ob Pellets brennen. Wie der Schrank aussieht, steht in GEHAEUSE.
 *
 * angaben sind die Merkmale für den Tipp darauf, titel der Text beim
 * Überfahren.
 */
const pelletbrennerBild = ({ setzen, pelletteil, pelletfenster }, angaben, titel) => `<g class="t-teil" ${angaben}>
  <title>${titel}</title>
  ${setzen(pelletteil)}
  ${pelletfenster(`<g class="t-feuer">
      ${reihe(5, (i) => `<ellipse cx="${9 + i * 7}" cy="${i % 2 ? 34 : 33.2}" rx="3.4" ry="1.9" fill="var(--pellet)"/>`)}
      <g transform="translate(23 34) scale(.68) translate(-80 -108)">${FLAMME}</g>
    </g>
    <rect x="6.5" y="34.6" width="33" height="2.4" rx="1.2" fill="#737984"/>`, { schein: (weg) => `<path class="t-schein" d="${weg}" fill="url(#eta-schein)"/>` })}
</g>`;

/**
 * Der Kessel in seinem Gehäuse, siehe GEHAEUSE. Ein Sichtfenster in der
 * Front zeigt, was im Brennraum geschieht; das gibt es am echten Kessel
 * nicht, die Karte braucht es für Flamme, Zündung, Glut und Entaschen. Im
 * Stückholzkessel liegen unter dem Feuer Scheite.
 *
 * tauscher ist das Sichtfenster des Brennwert-Wärmetauschers, wenn die
 * Anlage einen hat, siehe tauscherFenster. Es sitzt über dem Brennraum.
 * pelletbrenner ist der Pelletteil eines SH TWIN, siehe pelletbrennerBild.
 * Er verdeckt, was sonst an der Seite zu sehen ist.
 */
function kesselBild(kessel, tauscher = "", pelletbrenner = "") {
  const haus = gehaeuse(kessel), holz = stueckholz(kessel.bauart);
  const stueck = (name) => (haus[name] ? haus.setzen(haus[name]) : "");
  return `<svg class="eta-svg" data-bauart="${kessel.bauart}" ${haus.breite > 120 ? "data-breit" : ""} viewBox="0 0 ${haus.breite} 180" aria-hidden="true">
  ${stueck("bild")}${stueck("seite")}${kessel.hebel ? stueck("hebel") : ""}
  ${pelletbrenner}
  ${stueck("davor")}
  ${tauscher && tauscher(haus.tauscher)}
  ${haus.fenster(`${holz ? SCHEITE : ""}
  <g class="z-flamme">${holz ? `<g transform="translate(8 4) scale(.9)">${FLAMME}</g>` : FLAMME}</g>
  <g class="z-glut">
    ${[50, 60, 70, 80, 90, 100, 110].map((x, i) => `<ellipse cx="${x}" cy="${i % 2 ? 104 : 105.5}" rx="6" ry="3.4" fill="#8f2a10"/>`).join("")}
    ${[54, 65, 76, 87, 98, 107].map((x, i) => `<ellipse class="gl" style="--i:${i}" cx="${x}" cy="${i % 2 ? 105 : 103.5}" rx="5" ry="2.8" fill="#ff6a24"/>`).join("")}
  </g>
  <g class="z-zuendung">
    ${[60, 69, 91, 100].map((x, i) => `<ellipse cx="${x}" cy="${i % 2 ? 105 : 104}" rx="5" ry="2.7" fill="var(--pellet)"/>`).join("")}
    <ellipse class="gluehen" cx="80" cy="105" rx="10" ry="4.2" fill="#ff7a1a"/>
    <ellipse class="gluehen" cx="80" cy="105" rx="5" ry="2.1" fill="#ffe08a"/>
    <path class="zf" style="--i:0" d="M80 103 73 94 77 91 67 79"/>
    <path class="zf" style="--i:1" d="M80 103 87 93 83 90 93 77"/>
    <path class="zf" style="--i:2" d="M80 103 81 93 78 89 80 76"/>
    ${[[-14, -20], [16, -18], [-6, -27], [8, -29], [-20, -11], [22, -9]].map(([dx, dy], i) => `<circle class="funke" style="--i:${i};--dx:${dx}px;--dy:${dy}px" cx="80" cy="101" r="2" fill="#ffe08a"/>`).join("")}
  </g>
  <g class="z-entaschen">
    ${reihe(5, (i) => `<rect class="klappe" style="--i:${i}" x="${46 + i * 14}" y="88" width="12" height="6" rx="2" fill="#8a909a"/>`)}
    ${[50, 58, 66, 74, 82, 90, 98, 106].map((x, i) => `<circle class="asche" style="--i:${i}" cx="${x}" cy="97" r="1.6" fill="#a9aeb6"/>`).join("")}
    <path d="M44 118q36 -10 72 0z" fill="#8d939c"/>
  </g>
  <g class="z-stoerung blink">
    <path d="M80 72 102 108H58z" fill="#f5b301" stroke="#f5b301" stroke-width="6" stroke-linejoin="round"/>
    <rect x="77.8" y="82" width="4.4" height="14" rx="2.2" fill="#1d2025"/><circle cx="80" cy="102" r="2.7" fill="#1d2025"/>
  </g>
  <rect class="k-rost" x="45" y="108" width="70" height="3.5" rx="1.75" fill="#737984"/>`, { schein: (weg) => `<path class="k-schein" d="${weg}" fill="url(#eta-schein)"/>` })}
</svg>`;
}

/** Ein Rohr entlang eines Weges, matt: seine Farbe, unten Schatten, oben etwas Licht. klasse färbt es je nach Zustand. */
const leitung = (weg, klasse, breite = 7) => `<g class="rohr ${klasse}" stroke-width="${breite}"><path d="${weg}"/><path class="schatten" d="${weg}" stroke-width="${(breite * 0.36).toFixed(2)}" transform="translate(${(breite * 0.12).toFixed(2)} ${(breite * 0.3).toFixed(2)})"/><path class="licht" d="${weg}" stroke-width="${(breite * 0.26).toFixed(2)}" transform="translate(${(-breite * 0.12).toFixed(2)} ${(-breite * 0.2).toFixed(2)})"/></g>`;
/**
 * Ein Rohr, dessen Ende offen ist: Nach außen wird es durchsichtig, denn
 * dort geht es weiter, ohne dass die Karte zeigt, wohin. wohin nennt die
 * Seite, siehe OFFEN. Fließt etwas, wandern Punkte mit, und zwar in der
 * Richtung, in der der Weg gezeichnet ist. Im Anlagenbild führen die
 * Leitungen bis an das Gerät. Dann entfallen "zu" (der Vorlauf), "ab" (der
 * Rücklauf) und "fort" (was das Gerät weitergibt), siehe _leitungen.
 */
const offen = (wohin, weg, klasse, fluss, art = "", breite = 7) => `<g ${art ? `class="${art}"` : ""} mask="url(#eta-offen-${wohin})">${leitung(weg, klasse, breite)}<path class="${fluss}" d="${weg}"/></g>`;
/** Eine Verschraubung auf einem waagerechten Rohr, x und y sind ihre Mitte. */
const mutter = (x, y, b = 5.5, h = 10.6, farbe = "guss") => `<g>${kasten(+(x - b / 2).toFixed(1), +(y - h / 2).toFixed(1), b, h, 1.2, farbe, "eta-walze", 0.55)}</g>`;
/** Ein Kugelhahn auf einem stehenden Rohr mit seinem roten Griff. */
const kugelhahn = (x, y) => `<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)})">${kasten(-3.6, -6, 7.2, 12, 1.4, "metall", "eta-rohr", 0.6)}<path d="M-1.700-6.800h3.400l-.5 5.300a2.300 2.300 0 0 1 0 3l.5 5.300h-3.400l.5-5.300a2.300 2.300 0 0 1 0-3z" fill="var(--griff-rot)"/><circle r="1.100" fill="var(--metall-hell)"/></g>`;
/** Der Wasserhahn an Frischwassermodul und Warmwasserspeicher. x und y sind sein Anschluss links; gezapft fließt Wasser heraus. */
const wasserhahn = (x, y) => `<g transform="translate(${x} ${y.toFixed(1)})">
    <path class="f-strahl" d="M24 14V32"/>
    ${leitung("M-6 0H15a9 9 0 0 1 9 9V12.500", "f-warm")}
    ${kasten(7.8, -10, 4, 8, 0.8, "guss", "eta-rohr", 0.6)}${kasten(2.3, -13.6, 15, 4.2, 2.1, "guss", "eta-walze", 0.6)}
    ${mutter(9.8, 0, 8.4, 8.8)}${kasten(20, 11.5, 8, 3.4, 1, "guss", "eta-rohr", 0.6)}
    ${reihe(2, (i) => `<path class="f-tropfen" style="--i:${i}" d="M24 18c2.400 3.400 4 5.200 4 7.400a4 4 0 0 1-8 0c0-2.200 1.600-4 4-7.400z"/>`)}
  </g>`;
/** Wärme, die über einem Heizkreis aufsteigt. */
const WELLEN = `<g class="h-wellen">${[52, 84, 116].map((x, i) => `<path style="--i:${i}" d="M${x} 25c-5-6 5-10 0-17"/>`).join("")}</g>`;
/** Zwei Punkte im Raum als Strich eines Weges. */
const strecke = (s, a, b) => `M${s.ecken(a, b).replace(" ", "L").replace(/,/g, " ")}`;

/**
 * Ein stehender Zylinder im Blick der Kessel: Oben sieht man fast genau auf
 * seine Kante, unten wölbt sie sich nach vorn. ort sind Mitte, Halbmesser,
 * Ober- und Unterkante. fenster schneidet ein Sichtfenster hinein, dessen
 * Kanten derselben Wölbung folgen: halbe Breite, Ober- und Unterkante,
 * Stärke des Rahmens und Tiefe der Öffnung. Was man darin sieht, liegt
 * unter dem Zylinder. aussen zeichnet, was auf ihm sitzt, das Fenster liegt
 * darüber.
 */
function zylinder([mitte, r, oben, unten], farbe, [halb, von, bis, rand, tief], aussen = "", licht = "eta-mantel") {
  const flach = (y) => r * (0.05 + (0.21 * (y - oben)) / (unten - oben)), z = (...n) => n.map((k) => k.toFixed(1)).join(" ");
  const kante = (h, rund, f = 1) => {
    const hoehe = (q, y) => y + flach(y) * f * Math.sqrt(Math.max(0, 1 - (q / (r * f)) ** 2)), [o, u] = [f < 1 || rund < 4 ? von + rand : von, f < 1 || rund < 4 ? bis - rand : bis], i = h - rund;
    return `M${z(mitte - h, hoehe(h, o) + rund)}Q${z(mitte - h, hoehe(h, o), mitte - i, hoehe(i, o))}A${z(r * f, flach(o) * f)} 0 0 0 ${z(mitte + i, hoehe(i, o))}Q${z(mitte + h, hoehe(h, o), mitte + h, hoehe(h, o) + rund)}V${z(hoehe(h, u) - rund)}Q${z(mitte + h, hoehe(h, u), mitte + i, hoehe(i, u))}A${z(r * f, flach(u) * f)} 0 0 1 ${z(mitte - i, hoehe(i, u))}Q${z(mitte - h, hoehe(h, u), mitte - h, hoehe(h, u) - rund)}Z`;
  };
  const f = (r - tief) / r, rahmen = kante(halb, 5), loch = kante(halb - rand, 3), innen = kante((halb - rand) * f, 2.4, f);
  const koerper = `M${z(mitte - r, oben)}V${z(unten)}A${z(r, flach(unten))} 0 0 0 ${z(mitte + r, unten)}V${z(oben)}A${z(r, flach(oben))} 0 0 1 ${z(mitte - r, oben)}Z`;
  return `<path d="${loch}${innen}" fill-rule="evenodd" fill="var(--laibung-hell)"/>
    <path d="${koerper}${rahmen}" fill-rule="evenodd" fill="var(--${farbe})"/><path d="${koerper}${rahmen}" fill-rule="evenodd" fill="url(#${licht})"/>${aussen}
    <path d="${rahmen}${loch}" fill-rule="evenodd" fill="var(--kessel-dunkel)"/>`;
}
/** Der Deckel eines Speichers, y ist die Mitte seiner Oberseite. */
const deckel = (mitte, r, y, hoch) => `<path d="M${mitte - r} ${y}A${r} ${r * 0.075} 0 0 1 ${mitte + r} ${y}V${y + hoch}A${r} ${r * 0.075} 0 0 1 ${mitte - r} ${y + hoch}Z" fill="var(--kessel-sockel)"/><ellipse cx="${mitte}" cy="${y}" rx="${r}" ry="${r * 0.075}" fill="var(--kessel-dunkel)"/>`;

/** Der Heizkreis als Heizkörper auf Standfüßen, rechts oben sein Thermostat. Heizt er, färbt er sich: am Vorlauf stärker als am Rücklauf. */
const heizkreisBild = einmal(() => {
  const s = szene(680, { mass: 0.104, x: 36, unten: 107 }), u = 84, o = 684, [, vor] = s.stelle(0, 590, 50), [, rueck] = s.stelle(0, 180, 50), [rx, ry] = s.stelle(1000, 604, 50), [y1, y2] = [vor.toFixed(1), rueck.toFixed(1)];
  const rillen = (x) => reihe(11, (i) => strecke(s, [x + i * 91, o - 40, 0], [x + i * 91, u + 40, 0])), flaeche = umriss(s.ecken([0, o, 0], [1000, o, 0], [1000, u, 0], [0, u, 0]), 1.4);
  return `<svg class="eta-svg" viewBox="0 0 150 114" aria-hidden="true">
  ${WELLEN}${s.setzen(`${s.schatten(20, 980, 52, 30)}${[90, 850].map((x) => s.quader([x, x + 34], [8, u + 6], [36, 68], { seite: SOCKEL, vorn: SOCKEL }) + s.quader([x - 24, x + 58], [0, 10], [20, 84], { seite: SOCKEL, vorn: SOCKEL, oben: ["kessel-dunkel"] })).join("")}`)}
  ${kasten(+(rx + 0.5).toFixed(1), +(ry - 2.2).toFixed(1), 4, 4.4, 0.6, "guss", "eta-walze", 0.55)}${kasten(+(rx + 4).toFixed(1), +(ry - 4.6).toFixed(1), 9.5, 9.2, 2.2, "kessel-weiss", "eta-walze", 0.42)}<path class="h-kerben" d="${[-1.9, 0, 1.9].map((d) => `M${(rx + 6.2).toFixed(1)} ${(ry + d).toFixed(1)}h5`).join("")}"/>
  ${offen("links", `M-18 ${y1}H36`, "h-vor", "h-fluss", "zu")}${offen("links", `M36 ${y2}H-18`, "h-rueck", "h-fluss", "ab")}
  ${s.setzen(`${s.quader([0, 1000], [u, o], [0, 104], { seite: ["blech-hell", "eta-wand"], oben: ["blech-hell"] })}${[20, 48, 76].map((z) => s.strich("blech-dunkel", 5, [16, o, z], [984, o, z])).join("")}
    ${platte(s.vorn(0, u, 1000, o, 0), "blech-hell", "eta-weissglanz", 12)}`)}
  <path class="h-rippe" d="${flaeche}"/><path class="h-abgekuehlt" d="${flaeche}" fill="url(#eta-abgekuehlt)"/>
  <path class="h-rillen" d="${rillen(45)}"/><path class="h-rillen hell" d="${rillen(58)}"/>
  ${mutter(32.5, vor, 4, 9.4)}${mutter(32.5, rueck, 4, 9.4)}
</svg>`;
});

/** Der Heizkreis als Fußbodenheizung: ein Stück Boden mit Dämmung und Rohrschleife, rechts schon mit Dielen belegt. Am Vorlauf ist die Schleife warm, am Rücklauf abgekühlt. */
const fussbodenBild = einmal(() => {
  const s = szene(1500, { mass: 0.0588, x: 35, unten: 92.2, augenhoehe: 2.35 }), b = 1920, t = 1750, reihen = 6;
  const z = (i) => t - 170 - (i * (t - 340)) / (reihen - 1), k = (...p) => s.stelle(...p).map((n) => n.toFixed(1)).join(" ");
  const [x1, vor] = s.stelle(-60, 0, z(0)), [x2, rueck] = s.stelle(-60, 0, z(reihen - 1)), [y1, y2] = [vor.toFixed(1), rueck.toFixed(1)];
  let schleife = `M${k(-60, 0, z(0))}`;
  for (let i = 0; i < reihen; i += 1) {
    const x = i % 2 ? 230 : b - 210, h = i % 2 ? -150 : 150;
    schleife += i === reihen - 1 ? `L${k(-60, 0, z(i))}` : `L${k(x, 0, z(i))}C${k(x + h, 0, z(i))} ${k(x + h, 0, z(i + 1))} ${k(x, 0, z(i + 1))}`;
  }
  const diele = (i) => 1230 + i * 230;
  return `<svg class="eta-svg" viewBox="0 0 150 114" aria-hidden="true">
  ${WELLEN}
  ${s.setzen(`${s.schatten(60, b - 40, 0, 74)}${s.quader([0, b], [-150, -80], [0, t], { seite: ["beton", "eta-wand"], vorn: ["beton"] })}${s.quader([0, b], [-80, 0], [0, t], { seite: ["daemmung", "eta-wand"], vorn: ["daemmung"], oben: ["daemmung"] })}`)}
  <path class="h-schatten" d="${schleife}" transform="translate(.7 1.500)"/><path class="h-schleife" d="${schleife}"/><path class="h-schleife-an" d="${schleife}"/><path class="h-schleife-ab" stroke="url(#eta-boden)" d="${schleife}"/><path class="h-licht" d="${schleife}" transform="translate(-.4 -.9)"/>
  <path class="h-fluss" d="${schleife}"/>
  ${offen("links", `M-18 ${y1}H${(x1 + 1).toFixed(1)}`, "h-vor", "h-fluss", "zu")}${offen("links", `M${(x2 + 1).toFixed(1)} ${y2}H-18`, "h-rueck", "h-fluss", "ab")}${mutter(x1 + 1, vor)}${mutter(x2 + 1, rueck)}
  ${s.setzen(`${dunkler(s.oben(1180, 0, 1240, t, 0), 0.14)}${s.quader([1230, b], [0, 62], [0, t], { seite: ["holz-dunkel", "eta-wand"], vorn: ["holz-dunkel"], oben: ["holz"] })}
    ${platte(s.oben(diele(1), 0, diele(2), t, 62), "holz-hell")}${[1, 2].map((i) => s.strich("holz-dunkel", 8, [diele(i), 62, 0], [diele(i), 62, t])).join("")}
    ${[[0, 620], [1, 1180], [2, 800]].map(([i, q]) => s.strich("holz-dunkel", 8, [diele(i), 62, q], [i === 2 ? b : diele(i + 1), 62, q])).join("")}`)}
</svg>`;
});

/** Zufall, der immer gleich ausfällt: So liegen die Stücke auf jedem Bild an derselben Stelle. */
const zufall = (samen) => () => (samen = (samen * 16807) % 2147483647) / 2147483647;
const zwischen = (z, von, bis) => von + z() * (bis - von);

/** Ein Pellet: eine kurze Walze. Zurück kommen ihr Körper als Strich und ihre helle Bruchkante. */
const pellet = (z, x, y, schraeg = 2.6) => {
  const w = (z() - 0.5) * schraeg, l = zwischen(z, 2.9, 4.9), c = Math.cos(w), s = Math.sin(w), f = (n) => n.toFixed(1);
  return [`M${f(x - c * l)} ${f(y - s * l)}L${f(x + c * l)} ${f(y + s * l)}`, `M${f(x + c * l - s * 1.2)} ${f(y + s * l + c * 1.2)}L${f(x + c * l + s * 1.2)} ${f(y + s * l - c * 1.2)}`];
};
/** Ein Stück Hackgut: ein unregelmäßiges Plättchen. Zurück kommen sein Umriss und die Kante, auf die das Licht fällt. */
const hackspan = (z, x, y, groesse = 1) => {
  const w = z() * Math.PI, a = zwischen(z, 2.4, 5.2) * groesse, b = zwischen(z, 1.2, 2.4) * groesse;
  const ecke = (u, v) => [x + Math.cos(w) * u - Math.sin(w) * v, y + Math.sin(w) * u + Math.cos(w) * v].map((n) => n.toFixed(1)).join(" ");
  const p = [ecke(-a, -b * zwischen(z, 0.3, 1)), ecke(a * zwischen(z, 0.4, 1), -b), ecke(a, b * zwischen(z, 0.2, 1)), ecke(-a * zwischen(z, 0.5, 1), b)];
  return [`M${p.join("L")}Z`, w < Math.PI / 2 ? `M${p[0]}L${p[1]}` : `M${p[3]}L${p[0]}`];
};
/**
 * Woraus ein Stück besteht, von unten nach oben: welcher seiner beiden
 * Wege, um wie viel verschoben, Farbe, Deckkraft und Strichbreite. Ohne
 * Farbe hat es die seiner Lage, ohne Strichbreite ist es gefüllt.
 */
const AUFBAU = {
  pellets: [[0, 0.4, 0.9, "#2e1a00", 0.42, 3.9], [0, 0, 0, null, 1, 3.3], [0, 0.1, 0.95, "#2e1a00", 0.26, 1.3], [0, -0.1, -0.8, "#ffffff", 0.24, 1.1], [1, 0, 0, "#f0d3a0", 0.8, 1.1]],
  hackgut: [[0, 0.4, 0.9, "#1e1206", 0.42], [0, 0, 0, null, 1], [1, 0, 0, "#ffffff", 0.3, 0.6]],
};
/** Gestreute Stücke, Lage über Lage. Jede hat ihre Farbe, die oberste liegt im Licht. malen bekommt jeden Schritt aus AUFBAU mit seinem Weg. */
const lagenweise = (art, lagen, malen) => lagen.flatMap(([farbe, stuecke]) => AUFBAU[art].map(([weg, x, y, eigene, deckt, strich]) => malen(stuecke.map((stueck) => stueck[weg]).join(""), x, y, eigene || farbe, deckt, strich)));
const streuen = (art, lagen) => lagenweise(art, lagen, (weg, x, y, farbe, deckt, strich) => `<path d="${weg}" ${x || y ? `transform="translate(${x} ${y})"` : ""} ${strich ? `fill="none" stroke="${farbe}" stroke-opacity="${deckt}" stroke-width="${strich}"` : `fill="${farbe}" fill-opacity="${deckt}"`}/>`).join("");
/**
 * Eine Kachel voller Stücke für ein Muster: Was über ihren Rand ragt, kommt
 * auf der anderen Seite wieder herein. Sie wird einmal als Bild angelegt,
 * sonst zeichnete der Browser bei jeder Bewegung der Schnecke alle Stücke
 * neu. Manche Browser verfälschen solche Bilder zum Schutz vor
 * Wiedererkennung. Dann bleibt es bei der Zeichnung.
 */
const haufen = (art, samen, [breite, hoehe], grund, farben, anzahl) => {
  const z = zufall(samen), form = art === "pellets" ? pellet : hackspan, fein = 3;
  const lagen = farben.map((farbe) => [farbe, Array.from({ length: anzahl }, () => {
    const x = z() * breite, y = z() * hoehe, wie = samen + Math.floor(z() * 1e6), seiten = (n, weite) => [0, ...(n < 7 ? [weite] : n > weite - 7 ? [-weite] : [])];
    return seiten(x, breite).flatMap((dx) => seiten(y, hoehe).map((dy) => form(zufall(wie), x + dx, y + dy))).reduce((a, b) => [a[0] + b[0], a[1] + b[1]]);
  })]);
  let inhalt = "";
  try {
    const leinwand = document.createElement("canvas"), stift = leinwand.getContext("2d", { willReadFrequently: true });
    [leinwand.width, leinwand.height] = [breite * fein, hoehe * fein];
    stift.fillStyle = grund;
    stift.fillRect(0, 0, leinwand.width, leinwand.height);
    const echt = [...stift.getImageData(1, 1, 1, 1).data.slice(0, 3)].map((n) => n.toString(16).padStart(2, "0")).join("") === grund.slice(1);
    lagenweise(art, lagen, (weg, x, y, farbe, deckt, strich) => {
      stift.setTransform(fein, 0, 0, fein, x * fein, y * fein);
      stift.globalAlpha = deckt;
      stift.lineWidth = strich || 1;
      stift[strich ? "strokeStyle" : "fillStyle"] = farbe;
      stift[strich ? "stroke" : "fill"](new Path2D(weg));
    });
    if (echt) inhalt = `<image href="${leinwand.toDataURL()}" width="${breite}" height="${hoehe}" preserveAspectRatio="none"/>`;
  } catch {
    inhalt = "";
  }
  return `<rect width="${breite}" height="${hoehe}" fill="${grund}"/>${inhalt || streuen(art, lagen)}`;
};
const PELLETFARBEN = ["#8f6524", "#ab7c31", "#c2913f", "#d3a552", "#e0b76a"], SPANFARBEN = ["#7d5a35", "#a47c4c", "#bd9662", "#8a6238", "#d2b07e", "#e6cba0"];

/**
 * Der Lagerraum, vorn aufgeschnitten wie in einem Plan: Wände aus Beton,
 * im Boden der Kanal mit der Austragschnecke, die rechts hinausführt. In
 * Millimetern. hinten liegt hinter dem Brennstoff, vorn davor.
 */
const LAGERRAUM = { b: 2500, h: 1850, t: 1700, wand: 150, sohle: 330 };
const lagerraum = () => {
  const { b, h, t, wand, sohle } = LAGERRAUM, s = szene(h, { mass: 0.0475, x: 24, unten: 104, augenhoehe: 1.5 });
  const gaenge = Array.from({ length: 18 }, (_, i) => i * 12 - 24);
  return {
    s,
    hinten: s.setzen(`${s.schatten(-wand, b + wand, 100, 60)}${platte(s.oben(0, 0, b, t, 0), "beton-dunkel")}${platte(s.vorn(0, 0, b, h, t), "beton-dunkel", "eta-blech")}${platte(s.seite(0, 0, t, h, b), "beton", "eta-wand")}
      ${platte(s.oben(0, t, b, t + wand, h), "beton-hell")}${platte(s.oben(b, 0, b + wand, t + wand, h), "beton-hell")}`),
    vorn: `${s.setzen(`${s.quader([b + wand, b + wand + 250], [40 - sohle, -40], [0, 230], { oben: ["guss"], vorn: ["guss", "eta-walze"] })}
      ${platte(s.oben(-wand, 0, 0, t + wand, h), "beton-hell")}${platte(s.seite(0, -sohle, t + wand, h, -wand), "beton", "eta-wand")}
      ${[620, 1080].map((z) => s.quader([-wand - 70, -wand], [1430, 1610], [z - 80, z + 80], { seite: ["metall-hell", "eta-wand"], oben: ["metall"], vorn: ["metall-dunkel"] }) + s.knopf(z, 1520, 52, -wand - 70, "metall-dunkel")).join("")}
      ${platte(`${s.text([-wand, h, 0], [0, h, 0], [0, 0, 0], [b, 0, 0], [b, h, 0], [b + wand, h, 0], [b + wand, -sohle, 0], [-wand, -sohle, 0])}`, "beton-hell", "eta-blech")}`)}
      <g transform="${auflegen(s, [0, 62 - sohle, b + wand + 190, sohle - 124, 0], [0, 0, 176, 13])}"><rect width="176" height="13" rx="2" fill="var(--kammer)"/><svg width="176" height="13" viewBox="0 0 176 13"><g class="l-schnecke">
        <path d="${gaenge.map((x) => `M${x + 6} 1.500L${x + 12} 11.500`).join("")}" stroke="var(--guss-dunkel)" stroke-width="2"/><path d="M-30 6.500H210" stroke="var(--guss)" stroke-width="3.200"/>
        <path d="${gaenge.map((x) => `M${x} 11.800C${x + 2.5} 11.800 ${x + 3.5} 1.200 ${x + 6} 1.200`).join("")}" stroke="var(--metall-hell)" stroke-width="2.600"/></g></svg></g>`,
  };
};

/** Das Pelletlager: Über einen schrägen Holzboden rutschen die Pellets in den Kanal. anteil sagt, wie voll es ist, von 0 bis 1. Ohne Füllung sieht man den Holzboden. */
const lagerBild = (anteil) => {
  const { s, hinten, vorn } = lagerraum(), { b, h, t } = LAGERRAUM, brett = 1000, y = Math.max(0, Math.min(1, anteil)) * (h - 190), tief = y >= brett ? t : (t * y) / brett, z = zufall(11);
  const oben = umriss(s.ecken([0, y, tief], [b, y, tief], [b, y, 0], [0, y, 0])), front = umriss(s.ecken([0, y, 0], [b, y, 0], [b, 0, 0], [0, 0, 0]));
  const rand = (lage) => Array.from({ length: 15 }, (_, i) => pellet(z, ...s.stelle(70 + ((i + z() * 0.8) * (b - 140)) / 15, y + zwischen(z, -35, 25) - lage * 12, 0), 1.7));
  return `<svg class="eta-svg" viewBox="0 0 150 128" aria-hidden="true">
  ${hinten}${s.setzen(`${platte(s.seite(560, 330, 1240, h - 170, b - 8), "kessel-dunkel")}${platte(s.text([0, brett, t], [b, brett, t], [b, 0, 0], [0, 0, 0]), "holz", "eta-blech")}${[0.2, 0.4, 0.6, 0.8].map((f) => s.strich("holz-dunkel", 7, [b * f, brett, t], [b * f, 0, 0])).join("")}`)}
  ${y < 25 ? "" : `<path d="${oben}" fill="url(#eta-pellets-oben)"/><path d="${oben}" fill="#fff" fill-opacity=".14"/><path d="${front}" fill="url(#eta-pellets)"/><path d="${front}" fill="url(#eta-tiefe)"/>${streuen("pellets", [[PELLETFARBEN[2], rand(1)], [PELLETFARBEN[4], rand(0)]])}`}
  ${vorn}
</svg>`;
};

/**
 * Das Hackgutlager: derselbe Raum, darin der Haufen und das Rührwerk mit
 * seinen beiden Federarmen über der Austragschnecke. Wie voll es ist, misst
 * keine Heizung - der Haufen ist deshalb immer gleich hoch.
 */
const hackgutBild = einmal(() => {
  const { s, hinten, vorn } = lagerraum(), { b, t } = LAGERRAUM, z = zufall(29), k = (...p) => s.stelle(...p).map((n) => n.toFixed(1)).join(" ");
  const mitte = [1590, 0, 660], [mx, my] = s.stelle(...mitte), [ax, ay] = s.stelle(mitte[0] + 500, 0, mitte[2]), [bx, by] = s.stelle(mitte[0], 0, mitte[2] + 500);
  const aufDemBoden = `matrix(${[(ax - mx) / 50, (ay - my) / 50, (bx - mx) / 50, (by - my) / 50, mx, my].map((n) => +n.toFixed(4)).join(" ")})`;
  const kamm = [[0, 1330, 250], [0, 1450, 1050], [260, 1500, t], [760, 1390, t], [1250, 1190, t], [1720, 1000, t], [2160, 760, t], [b, 610, t]], fuss = [[b, 0, 1230], [2150, 0, 1400], [1720, 0, 1390], [1290, 0, 1180], [980, 0, 860], [860, 0, 420], [800, 0, 0]], schnitt = [[560, 330, 0], [390, 620, 0], [210, 960, 0], [0, 1290, 0]];
  const weich = (punkte) => { const q = punkte.map((p) => s.stelle(...p)); return q.slice(1).map((p, i) => { const vor = q[i], n = q[i + 2] || p, v = q[i - 1] || vor; return `C${[vor[0] + (p[0] - v[0]) / 6, vor[1] + (p[1] - v[1]) / 6, p[0] - (n[0] - vor[0]) / 6, p[1] - (n[1] - vor[1]) / 6, ...p].map((x) => x.toFixed(1)).join(" ")}`; }).join(""); };
  const berg = `M${k(...kamm[0])}${weich(kamm)}L${k(...fuss[0])}${weich(fuss)}L${k(...schnitt[0])}${weich(schnitt)}Z`, flanke = `M${k(...fuss.at(-1))}L${k(...schnitt[0])}${weich(schnitt)}L${k(0, 0, 0)}Z`;
  const saum = (linie, je, weit, groesse) => linie.slice(1).flatMap((p, i) => Array.from({ length: je }, () => { const f = z(), q = p.map((n, a) => linie[i][a] + (n - linie[i][a]) * f), [x, y] = s.stelle(...q); return hackspan(z, x + zwischen(z, -weit, weit), y + zwischen(z, -weit * 0.5, weit * 0.6), groesse); }));
  return `<svg class="eta-svg" viewBox="0 0 150 128" aria-hidden="true">
  ${hinten}
  <g transform="${aufDemBoden}"><circle r="84" fill="#000" opacity=".12"/><g class="g-ruehrer"><path d="M0-9C28-22 58-17 78 14L70 19C53-3 30-5 0 9Z"/><path d="M0 9C-28 22-58 17-78-14L-70-19C-53 3-30 5 0-9Z"/></g><circle r="27" fill="var(--guss-dunkel)"/><circle r="22" fill="var(--guss)"/><circle r="9" fill="var(--metall-hell)"/></g>
  <path d="${berg}" fill="url(#eta-hackgut)"/><path d="${berg}" fill="url(#eta-hang)"/><path d="${flanke}" fill="url(#eta-hackgut)"/><path d="${flanke}" fill="#1e1206" opacity=".34"/>
  ${streuen("hackgut", [[SPANFARBEN[0], saum(fuss, 6, 3.5, 0.8)], [SPANFARBEN[2], [...saum(kamm.slice(1), 4, 1.6, 0.75), ...saum(schnitt, 4, 1.4, 0.8)]], [SPANFARBEN[5], [...saum(fuss, 3, 4.5, 0.75), ...saum(kamm.slice(1), 2, 1.4, 0.7)]]])}
  ${vorn}
</svg>`;
});

/** Zwei Kollektoren auf ihrem Gestell, darüber die Sonne. Arbeitet die Anlage, färben sie sich vom Vorlauf oben zum Rücklauf unten. */
const solarBild = einmal(() => {
  const s = szene(1500, { mass: 0.0535, x: 45, unten: 107 }), fuss = [130, 0], kopf = [1480, 900], auf = (x, f) => [x, fuss[0] + (kopf[0] - fuss[0]) * f, fuss[1] + (kopf[1] - fuss[1]) * f];
  const feld = (x, x2, von, bis) => s.text(auf(x, bis), auf(x2, bis), auf(x2, von), auf(x, von)), glas = (x) => umriss(s.ecken(auf(x, 0.968), auf(x + 860, 0.968), auf(x + 860, 0.032), auf(x, 0.032)), 0.8);
  const strahlen = reihe(8, (k) => { const w = (k * Math.PI) / 4, c = Math.cos(w), n = Math.sin(w); return `<line x1="${(21 + 14 * c).toFixed(1)}" y1="${(21 + 14 * n).toFixed(1)}" x2="${(21 + 18.5 * c).toFixed(1)}" y2="${(21 + 18.5 * n).toFixed(1)}"/>`; });
  return `<svg class="eta-svg" viewBox="0 0 150 116" aria-hidden="true">
  <g class="s-sonne"><g class="s-strahlen">${strahlen}</g><circle cx="21" cy="21" r="9.500"/></g>
  ${boden(92, 109, 54, 4)}
  ${s.setzen(`${s.strich("guss", 30, [40, 0, 900], [40, 1400, 870])}${s.strich("guss", 30, [40, 0, 20], [40, 0, 900])}${s.strich("guss-dunkel", 30, [1880, 0, 900], [1880, 1400, 870])}
    ${platte(s.text(auf(-14, 0), auf(-14, 1), [-14, kopf[0] - 60, kopf[1] + 40], [-14, fuss[0] - 60, fuss[1] + 40]), "guss-dunkel")}
    ${[0, 980].map((x) => platte(feld(x, x + 940, 0, 1), "guss", "eta-blech", 8)).join("")}`)}
  ${[40, 1020].map((x, i) => `<path class="s-glas s-glas${i + 1}" style="--i:${i}" d="${glas(x)}"/><path d="${glas(x)}" fill="url(#eta-glasfeld)"/>`).join("")}
  <path class="s-rohre" d="${[0, 1, 2, 3, 4].flatMap((i) => [150 + i * 160, 1130 + i * 160]).map((x) => strecke(s, auf(x, 0.06), auf(x, 0.94))).join("")}"/>
</svg>`;
});

/**
 * Das PV-Heizmodul, dem echten Gerät nachgezeichnet: ein schwarzer
 * Dämmkasten an der Wand mit Kugelhähnen. Im Sichtfenster stehen rechts
 * der Heizzylinder mit seinen Stäben, links unten die Pumpe und darüber der
 * Schaltkasten. Heizt es, glühen die Stäbe, und die Pumpe läuft.
 */
const pvmBild = einmal(() => {
  const s = szene(600, { mass: 0.15, x: 14, unten: 108 }), b = 440, h = 600;
  const [ox, oy] = s.stelle(300, h, 90), [ux, uy] = s.stelle(105, 0, 90), [ax, ay] = s.stelle(300, 0, 90);
  const fenster = sichtfenster(s, [62, 66, 316, 446, 0], 20, [0, 0, 48, 70], { tief: 70, rahmen: "kessel-sockel" });
  return `<svg class="eta-svg" viewBox="0 0 94 124" aria-hidden="true">
  ${offen("rechts", `M${ox.toFixed(1)} ${(oy + 4).toFixed(1)}V14.200a7 7 0 0 1 7-7H102`, "p-rohr", "p-fluss", "fort", 6.4)}${offen("unten", `M${ux.toFixed(1)} 142V${(uy - 3).toFixed(1)}`, "p-zulauf", "p-fluss", "", 6.4)}
  ${kasten(+(ax - 1.8).toFixed(1), +(ay - 3).toFixed(1), 3.6, 14, 0.6, "kessel-weiss", "eta-rohr", 0.5)}
  ${kugelhahn(ox, oy - 6)}${kugelhahn(ux, uy + 7)}
  ${s.setzen(`${s.quader([0, b], [0, h], [0, 180], { seite: ["modul", "eta-wand"], oben: ["modul-hell"] })}${platte(s.vorn(0, 0, b, h, 0), "modul", "eta-blech", 26)}
    <path d="${MODULMUSTER.map(([x, y]) => umriss(s.vorn(x, y, x + 9, y + 9, 0))).join("")}" fill="var(--kessel-sockel)"/>`)}
  ${fenster(`<rect x="3" y="4" width="21" height="32" rx="1.500" fill="var(--motor)"/><path class="p-blitz" d="M15.500 9 8.500 21.500h4.500l-2 9.500 8-13h-4.500l2-9z"/>
    <path class="p-innen" d="M10 70V56.500a4 4 0 0 1 4-4H30"/><path class="p-innen warm" d="M37 14V3"/>
    <rect x="28" y="12" width="18" height="49" rx="3.500" fill="var(--guss-dunkel)"/><rect x="30.500" y="16" width="13" height="41" rx="2" fill="#17181b"/><rect class="p-schein" x="30.500" y="16" width="13" height="41" rx="2" fill="url(#eta-heizstab)"/>
    <path class="p-stab" d="M33 57V23a1.700 1.700 0 0 1 3.400 0V57M37.700 57V23a1.700 1.700 0 0 1 3.400 0V57"/>
    <rect x="11" y="44.500" width="16" height="16" rx="4" fill="var(--metall-dunkel)"/><circle cx="19" cy="52.500" r="6" fill="var(--guss-dunkel)"/><path class="p-pumpe" d="M19 52.500V48M19 52.500l3.900 2.250M19 52.500l-3.900 2.250"/>`)}
</svg>`;
});
/** Die kleinen Vertiefungen in der Front des PV-Heizmoduls: links dicht, nach rechts immer weniger, das Fenster bleibt frei. */
const MODULMUSTER = Array.from({ length: 17 }, (_, zeile) => Array.from({ length: 12 }, (_, spalte) => [16 + spalte * 36 + (zeile % 2) * 18, 22 + zeile * 34])).flat().filter(([x, y], i) => (y < 56 || y > 516 || x < 52 || x > 384) && x < 420 && (i * 7) % 12 >= x / 48);

const BRENNWERT_SPUELT = ["Spülen", "Spülen (Test)"];
const BRENNWERT_HEIZT = ["Heizen"];
const BRENNWERT_STOERUNG = ["Störung", "Kondensatwanne voll"];
/**
 * Was die Zustände des Brennwert-Wärmetauschers für die Zeichnung
 * heißen. Eine echte Anlage nennt als mögliche Zustände: Aus, Bereit,
 * Heizen, Spülen, Spülpause, Füllen, Störung, Verriegelt,
 * Kondensatwanne voll und Spülen (Test).
 */

const PARTIKEL_STOERUNG = "Störung";
/** So nennt eine echte Anlage die Störung des Partikelabscheiders - "Verriegelt" ist keine. */

const NETZTEILE = [["", ""], ["_2", " 2"], ["_3", " 3"], ["_4", " 4"], ["_5", " 5"], ["_6", " 6"], ["_rechts", null]];
/** Die Netzteile eines Partikelabscheiders: Anhang im Schlüssel der Entitäten und Zusatz im Namen - ohne Zusatz heißt es "rechts". */

/**
 * Der Partikelabscheider: ein schlichter Kasten im Abgasweg. Durch das
 * Sichtfenster sieht man die Elektrode, die von oben hineinhängt. Oben
 * sitzt der Isolator aus weißer Keramik mit seinem Messingring, daran
 * hängt die Elektrode. Zwei Bauformen: kurz ein eckiger Bügel aus
 * Blech, dessen Enden hochgebogen sind, mit kleinen Zacken - so an
 * Pellet- und Stückholzkesseln; lang ein hoher Stab mit Ästen nach
 * beiden Seiten wie bei einem Tannenbaum - so an Hackgutkesseln.
 *
 * Arbeitet die Elektrode, liegt um jede Zacke ein Schein, umso heller,
 * je mehr Leistung durch den Abscheider geht (glut von 0 bis 1). Ohne
 * Leistung bleibt sie dunkel - verriegelt ist ein Abscheider oft, und
 * das ist keine Störung.
 *
 * Die kurze Elektrode hängt immer allein. Lange gibt es auch als Paar:
 * Mit mehr als einem Netzteil zeichnet die Karte dann zwei, so lang wie
 * die einzelne, nur mit kürzeren Ästen.
 */
const AESTE = [48, 58, 68, 78, 88, 98];
const ELEKTRODEN = {
  kurz: () => ({
    isolator: '<rect class="a-isolator" x="53.5" y="20" width="13" height="46" rx="5"/><rect class="a-ring" x="48" y="30" width="24" height="10" rx="3"/><path class="a-raendel" d="M52 31.5v7M56 31.5v7M60 31.5v7M64 31.5v7M68 31.5v7"/>',
    arme: '<path class="a-arm" d="M60 66V84M43 66V84H77V66M43 67H38M43 75H38M77 67H82M77 75H82M49 84V91M56 84V91M64 84V91M71 84V91"/>',
    spitzen: [[38, 67], [38, 75], [82, 67], [82, 75], [49, 91], [56, 91], [64, 91], [71, 91]],
    schein: 7.5,
  }),
  /** mitte: wo der Stab hängt; ast: wie weit die Äste nach jeder Seite reichen - beim Paar kürzer, die Länge bleibt. */
  lang: (mitte, ast) => ({
    isolator: `<rect class="a-isolator" x="${mitte - 6}" y="20" width="12" height="17" rx="4"/><rect class="a-ring" x="${mitte - 11}" y="24" width="22" height="8" rx="2.5"/><path class="a-raendel" d="${[-7, -3, 0, 3, 7].map((x) => `M${mitte + x} 25.5v5`).join("")}"/>`,
    arme: `<path class="a-arm a-stamm" d="M${mitte} 37V106"/><path class="a-arm duenn" d="${AESTE.map((y) => `M${mitte - ast} ${y}H${mitte + ast}`).join("")}"/>`,
    spitzen: [...AESTE.flatMap((y) => [[mitte - ast, y], [mitte + ast, y]]), [mitte, 106]],
    schein: ast < 12 ? 6 : 7.5,
  }),
};

const abscheiderBild = (netzteile, bauform = "kurz") => {
  const lang = bauform === "lang";
  const paar = lang && netzteile.length > 1;
  const elektrode = (netzteil, form) => {
    const glut = netzteil?.glut || 0;
    return `<g class="a-elektrode" ${glut > 0 ? `data-glut style="--glut:${glut.toFixed(2)}"` : ""}>
      ${form.isolator}${form.arme}
      ${form.spitzen.map(([x, y], i) => `<circle class="a-halo" style="--i:${i}" cx="${x}" cy="${y}" r="${form.schein}"/><circle class="a-spitze" cx="${x}" cy="${y}" r="1.5"/>`).join("")}
    </g>`;
  };
  const inhalt = !lang
    ? elektrode(netzteile[0], ELEKTRODEN.kurz())
    : paar
      ? elektrode(netzteile[0], ELEKTRODEN.lang(45, 8.5)) + elektrode(netzteile[1], ELEKTRODEN.lang(75, 8.5))
      : elektrode(netzteile[0], ELEKTRODEN.lang(60, 14));
  const s = szene(740, { mass: 0.142, x: 25, unten: 122 }), b = 580, h = 740;
  return `<svg class="eta-svg" viewBox="0 0 112 136" data-bauform="${lang ? "lang" : "kurz"}" aria-hidden="true">
    ${s.setzen(`${s.rohr(290, 150, 160, -86, 10, "metall")}${(([x, y]) => mitLicht(`ellipse cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" rx="73.4" ry="19"`, "metall", "eta-rohr"))(s.punkt(290, -86, 150))}${s.rohr(290, 150, 160, h - 6, h + 84, "metall")}
      ${s.quader([0, b], [0, h], [0, 300], { seite: WAND, oben: HELL })}${platte(s.vorn(0, 0, b, h, 0), "blech-hell", "eta-weissglanz", 12)}`)}
    ${sichtfenster(s, [34, 34, 512, 672, 0], 24, [28, 23, 64, 89], { tief: 100 })(inhalt)}
  </svg>`;
};

/**
 * Der Brennwert-Wärmetauscher: ein zweites Sichtfenster in der Front des
 * Kessels, über dem Brennraum und so groß wie dieser. Er ist am echten
 * Kessel eingebaut, deshalb steht er in der Karte nicht daneben. Innen
 * stehen die Platten, über ihnen die Düsen zum Spülen, unten sammelt sich
 * das Kondensat. In Betrieb färben sich die Platten von heiß nach kalt.
 * Beim Spülen fällt Wasser aus den Düsen. Bei einer Störung blinkt der
 * Rahmen.
 *
 * zustand ist "heizt", "spuelt", "stoerung" oder "ruht". angaben sind die
 * Merkmale für den Tipp auf das Fenster, titel der Text beim Überfahren.
 */
const tauscherFenster = (zustand, angaben, titel) => (oeffnung) => `<g class="w-tauscher" data-tauscher="${zustand}" ${angaben}>
  <title>${titel}</title>
  ${oeffnung(`<path class="w-duese" d="M35 47.6H86${reihe(5, (i) => `M${40.5 + i * 10} 47.6v2.6`)}"/>
  ${reihe(8, (i) => `<rect class="w-platte" style="--i:${i}" x="${(37.4 + i * 6.2).toFixed(1)}" y="54.5" width="3.2" height="22.5" rx="1.6"/>`)}
  ${reihe(5, (i) => `<path class="w-tropfen" style="--i:${i}" d="M${40.5 + i * 10} 51c.9 1.3 1.5 2 1.5 2.9a1.5 1.5 0 0 1-3 0c0-.9.6-1.6 1.5-2.9z"/>`)}
  <rect class="w-kondensat" x="34.4" y="78.3" width="52.2" height="1.7" rx=".85"/>`, { davor: (weg) => `<path class="w-warnung" d="${weg}"/>` })}
</g>`;

/** Das Frischwassermodul: ein dunkles Gehäuse an der Wand, im Sichtfenster der Plattenwärmetauscher. Links kommt das Heizungswasser aus dem Puffer, rechts das kalte Wasser, oben rechts zapft man das warme. */
const fwmBild = einmal(() => {
  const s = szene(600, { mass: 0.152, x: 42, unten: 104 }), hoehe = (x, y, z) => s.stelle(x, y, z)[1];
  const vor = hoehe(0, 470, 80), rueck = hoehe(0, 150, 80), warm = hoehe(400, 480, 0), kalt = hoehe(400, 120, 0), [y1, y2, y3] = [vor, rueck, kalt].map((y) => y.toFixed(1));
  const fenster = sichtfenster(s, [66, 120, 268, 370, 0], 18, [0, 0, 46, 66], { tief: 70, rahmen: "kessel-sockel" });
  return `<svg class="eta-svg" viewBox="0 0 150 116" aria-hidden="true">
  ${offen("links", `M-18 ${y1}H42`, "f-vor", "f-fluss prim", "zu")}${offen("links", `M42 ${y2}H-18`, "f-rueck", "f-fluss prim", "ab")}${offen("weitrechts", `M156 ${y3}H96`, "f-kalt", "f-fluss sek")}
  ${mutter(107, kalt)}${wasserhahn(101, warm)}
  ${s.setzen(`${s.quader([0, 400], [0, 600], [0, 190], { seite: ["modul", "eta-wand"], oben: ["modul-hell"] })}${platte(s.vorn(0, 0, 400, 600, 0), "modul", "eta-blech", 16)}`)}
  ${mutter(33, vor)}${mutter(33, rueck)}
  ${fenster(reihe(6, (i) => `<rect class="f-platte" style="--f:${i % 2 ? "var(--kalt)" : "var(--w)"};--i:${i}" x="${(6 + i * 6).toFixed(1)}" y="6" width="4.400" height="54" rx="2"/>`))}
</svg>`;
});

/**
 * Die Fernleitung: Hinter der Pumpe geht sie gedämmt durch die Grasnarbe in
 * den Boden und kommt am anderen Ende wieder heraus. Vorn ist das Erdreich
 * aufgeschnitten, so sieht man sie in ihrem Sandbett liegen: außen der
 * schwarze Mantel, darin die Dämmung und das Rohr.
 */
const fernBild = einmal(() => {
  const s = szene(700, { mass: 0.108, x: 30, unten: 96, augenhoehe: 1.62 }), z = zufall(5), b = 940, h = 440, tief = 190, links = 185, rechts = 755, bogen = 7;
  const [lx, ly] = s.stelle(links, h, tief), [rx, ry] = s.stelle(rechts, h, tief), [ax, ay] = s.stelle(links, 105, tief), [bx, by] = s.stelle(rechts, 105, tief), f = (...n) => n.map((k) => k.toFixed(1)).join(" ");
  const unten = `M${f(ax, ay - 46)}V${f(ay - bogen)}Q${f(ax, ay, ax + bogen, ay)}L${f(bx - bogen, by)}Q${f(bx, by, bx, by - bogen)}V${f(by - 46)}`, hin = `M10.500 26H${f(lx - bogen)}Q${f(lx, 26, lx, 26 + bogen)}V${f(ly + 1)}`, weiter = `M${f(rx, ry - 6)}V${f(26 + bogen)}Q${f(rx, 26, rx + bogen, 26)}H156`;
  const schnitt = umriss(s.ecken([70, 320, 0], [b - 70, 320, 0], [b - 70, 70, 0], [70, 70, 0]), 5);
  const steine = Array.from({ length: 34 }, () => [zwischen(z, 25, b - 25), zwischen(z, 20, 395)]).filter(([x, y]) => y < 62 || y > 328 || x < 62 || x > b - 62).map(([x, y]) => { const [u, v] = s.stelle(x, y, 0); return `<ellipse cx="${f(u)}" cy="${f(v)}" rx="${zwischen(z, 0.7, 1.7).toFixed(1)}" ry="${zwischen(z, 0.5, 1).toFixed(1)}"/>`; }).join("");
  const eintritt = (x, y) => `<ellipse cx="${f(x)}" cy="${f(y)}" rx="8.500" ry="3" fill="var(--erde-dunkel)"/><path d="M${f(x - 5.2, y - 8)}V${f(y)}A5.200 1.800 0 0 0 ${f(x + 5.2, y)}V${f(y - 8)}Z" fill="var(--kessel-sockel)"/><path d="M${f(x - 5.2, y - 8)}V${f(y)}A5.200 1.800 0 0 0 ${f(x + 5.2, y)}V${f(y - 8)}Z" fill="url(#eta-rohr)" opacity=".6"/><ellipse cx="${f(x)}" cy="${f(y - 8)}" rx="5.200" ry="1.800" fill="var(--daemmung)"/>`;
  return `<svg class="eta-svg" viewBox="0 0 150 104" aria-hidden="true">
  <defs><clipPath id="eta-graben"><path d="${schnitt}"/></clipPath></defs>
  ${s.setzen(`${s.schatten(-20, b + 10, 40, 40)}${s.quader([0, b], [0, h], [0, 520], { seite: ["erde-dunkel", "eta-wand"], vorn: ["erde", "eta-blech"], oben: ["wiese"] })}${platte(s.vorn(0, h - 34, b, h, 0), "wiese-dunkel")}${platte(s.seite(0, h - 34, 520, h, 0), "wiese-dunkel", "eta-wand")}`)}<g fill="var(--erde-dunkel)">${steine}</g>
  <g clip-path="url(#eta-graben)"><path d="${schnitt}" fill="var(--sand)"/><path d="${unten}" class="fe-mantel"/><path d="${unten}" class="fe-schaum"/>${leitung(unten, "fe-rohr", 6)}<path class="fe-fluss" d="${unten}"/><path d="${schnitt}" fill="none" stroke="#000" stroke-opacity=".3" stroke-width="3"/></g>
  ${eintritt(rx, ry)}${leitung(`M${f(rx, ry + 1)}V${f(ry - 7)}`, "fe-rohr", 6)}${offen("weitrechts", weiter, "fe-rohr", "fe-fluss", "fort", 6)}${kasten(+(rx - 5).toFixed(1), +(ry - 7.5).toFixed(1), 10, 4, 1.2, "guss", "eta-rohr", 0.6)}
  ${eintritt(lx, ly)}${offen("links", "M-18 26H11", "fe-rohr", "fe-fluss", "zu", 6)}${leitung(hin, "fe-rohr", 6)}<path class="fe-fluss" d="${hin}"/>
  ${mutter(10.5, 26, 4.5, 10)}${mutter(33.5, 26, 4.5, 10)}${kasten(12, 16, 20, 20, 5, "guss-dunkel", "eta-blech")}<circle cx="22" cy="26" r="7.200" fill="var(--kammer)"/><g class="fe-rad"><path d="M22 26v-5.200M22 26l4.500 2.600M22 26l-4.500 2.600"/></g>
</svg>`;
});

/**
 * Ein fremdes Gerät, das Wärme anfordert. Was es ist, weiß die Heizung
 * nicht. Deshalb zeigt es nur seinen Kontakt: offen in Ruhe, geschlossen,
 * solange es etwas anfordert.
 */
const externBild = einmal(() => {
  const s = szene(400, { mass: 0.205, x: 37, unten: 100 }), [, vor] = s.stelle(0, 310, 80), [, rueck] = s.stelle(0, 75, 80), [y1, y2] = [vor.toFixed(1), rueck.toFixed(1)];
  const fenster = sichtfenster(s, [58, 80, 364, 226, 0], 18, [0, 0, 78, 45], { tief: 46 });
  return `<svg class="eta-svg" viewBox="0 0 150 110" aria-hidden="true">
  ${offen("links", `M-18 ${y1}H37`, "h-vor", "h-fluss", "zu")}${offen("links", `M37 ${y2}H-18`, "h-rueck", "h-fluss", "ab")}
  ${s.setzen(`${s.quader([0, 480], [0, 400], [0, 170], { seite: WAND, oben: HELL })}${platte(s.vorn(0, 0, 480, 400, 0), "blech-hell", "eta-weissglanz", 14)}`)}
  ${mutter(27, vor)}${mutter(27, rueck)}
  ${fenster(`<path class="x-draht" d="M7 24h13M58 24h13"/><path class="x-hebel" d="M20 24h38"/><circle class="x-klemme" cx="20" cy="24" r="4.800"/><circle class="x-klemme" cx="58" cy="24" r="4.800"/>`)}
</svg>`;
});

/** Der kleine Bildschirm eines Wärmeerzeugers: Er leuchtet im Betrieb. */
const kleinschirm = (s, wo) => `<g transform="${auflegen(s, wo, [0, 0, 22, 9])}"><rect width="22" height="9" rx="1.500" fill="var(--bildschirm)"/><rect class="b-anzeige" x="2.300" y="2.500" width="9.500" height="4" rx=".8"/><path d="M14.500 3.200h5M14.500 5.800h3.500" stroke="var(--metall-dunkel)" stroke-width="1" stroke-linecap="round"/></g>`;
const feuerschein = { schein: (weg) => `<path class="b-schein" d="${weg}" fill="url(#eta-schein)"/>` };
/** Das Feuer der Kessel, verkleinert: x und y sind sein Fuß. */
const feuer = (x, y, wie) => `<g class="b-flamme"><g transform="translate(${x} ${y}) scale(${wie}) translate(-80 -108)">${FLAMME}</g></g>`;

/** Ein Gasgerät an der Wand, unten seine Rohre, oben das Abgas. */
const brennerBild = einmal(() => {
  const s = szene(760, { mass: 0.118, x: 47, unten: 103 }), b = 480, h = 760;
  return `<svg class="eta-svg" viewBox="20 0 110 118" aria-hidden="true">
  ${[80, 175, 270, 365].map((x, i) => { const [a, y] = s.stelle(x, 0, 120); return kasten(+(a - 1.7).toFixed(1), +(y - 2).toFixed(1), 3.4, 13, 0.4, i === 1 ? "kessel-gelb" : "kupfer", "eta-rohr", 0.7); }).join("")}
  ${s.setzen(`${s.rohr(250, 170, 128, h - 6, h + 88, "kessel-weiss")}${s.quader([0, b], [0, h], [0, 330], { seite: ["blech-hell", "eta-wand"], oben: ["kessel-weiss"] })}<path d="${umriss(s.vorn(0, 0, b, h, 0), 24)}" fill="none" stroke="var(--blech)" stroke-width="7"/>${platte(s.vorn(0, 0, b, h, 0), "kessel-weiss", "eta-weissglanz", 24)}
    ${s.strich("blech-dunkel", 3, [4, 152, 0], [b - 4, 152, 0])}`)}
  ${kleinschirm(s, [150, 42, 180, 72, 0])}
  ${sichtfenster(s, [92, 262, 296, 306, 0], 22, [0, 0, 36, 37])(`<g class="b-flamme" transform="translate(18 33) scale(.76)"><path class="fl" fill="#2f6fe0" d="M0-40C5-30 15-25 15-13C15-4 9 0 0 0S-15-4-15-13C-15-21-10-24-8-30C-6-26-5-24-3-25C-3-31-3-35 0-40Z"/><path class="fl fl2" fill="#5fa0ff" d="M0-29C4-23 10-19 10-11C10-4 6 0 0 0S-10-4-10-11C-10-16-7-18-5-22C-4-19-3-18-2-19C-2-23-2-26 0-29Z"/><path class="fl fl3" fill="#cfe3ff" d="M0-17C3-13 5-11 5-7C5-3 3 0 0 0S-5-3-5-7C-5-11-3-13 0-17Z"/></g><path d="M6 34h24" stroke="#737984" stroke-width="2" stroke-linecap="round"/>`)}
</svg>`;
});

/** Ein Ölkessel mit seinem Gebläsebrenner: vorn die rote Haube mit abgeschrägten Kanten, dahinter das Gehäuse und der Flansch. Die Ölleitung kommt von links. */
const oelBild = einmal(() => {
  const s = szene(900, { mass: 0.099, x: 47, unten: 106 }), b = 600, h = 900, haube = (y, y2) => s.text([152, y2, -170], [152, y2, -290], [205, y2, -345], [395, y2, -345], [448, y2, -290], [448, y2, -170]), [ox, oy] = s.stelle(152, 150, -215);
  return `<svg class="eta-svg" viewBox="20 0 110 120" aria-hidden="true">
  ${s.setzen(`${s.schatten(-30, b + 10, 30, 44)}${s.quader([14, b - 14], [0, 60], [20, 560], { seite: SOCKEL, vorn: SOCKEL })}${s.rohr(420, 420, 130, h - 6, h + 66, "blech")}
    ${s.quader([0, b], [50, h], [0, 580], { seite: WAND, oben: HELL })}${platte(s.vorn(0, 50, b, h, 0), "blech-hell", "eta-weissglanz", 10)}${platte(s.vorn(0, 748, b, h, 0), "kessel-dunkel", "eta-blech", 10)}`)}
  ${kleinschirm(s, [64, 788, 190, 76, 0])}
  ${sichtfenster(s, [170, 446, 260, 236, 0], 20, [0, 0, 36, 33])(`${feuer(18, 29.5, 0.6)}<path d="M5 31h26" stroke="#737984" stroke-width="2" stroke-linecap="round"/>`, feuerschein)}
  ${s.setzen(`${s.quader([196, 404], [148, 372], [-22, 0], { seite: ["guss-dunkel"], oben: ["guss"], vorn: ["guss", "eta-blech"] })}${s.quader([240, 360], [200, 320], [-60, -22], { seite: ["guss-dunkel"], oben: ["guss"] })}
    ${s.quader([162, 438], [112, 400], [-170, -60], { seite: ["guss-dunkel", "eta-wand"], oben: ["guss"], vorn: ["guss-dunkel"] })}
    ${platte(haube(0, 404), "brenner-hell")}${platte(s.seite(-290, 104, -170, 404, 152), "brenner-dunkel", "eta-wand")}${platte(s.text([152, 404, -290], [205, 404, -345], [205, 104, -345], [152, 104, -290]), "brenner", "eta-blech")}${dunkler(s.text([152, 404, -290], [205, 404, -345], [205, 104, -345], [152, 104, -290]), 0.16)}
    ${platte(s.text([395, 404, -345], [448, 404, -290], [448, 104, -290], [395, 104, -345]), "brenner")}${platte(s.vorn(205, 104, 395, 404, -345), "brenner", "eta-blech")}
    ${[150, 178, 206].map((y) => s.strich("brenner-dunkel", 9, [152, y, -275], [152, y, -190])).join("")}`)}
  <circle cx="${s.stelle(300, 176, -345)[0].toFixed(1)}" cy="${s.stelle(300, 176, -345)[1].toFixed(1)}" r="2.600" fill="var(--brenner-dunkel)"/>
  <path d="M22 ${(oy + 1).toFixed(1)}H${(ox - 1).toFixed(1)}" stroke="var(--kupfer)" stroke-width="2.200" fill="none"/>
</svg>`;
});

/** Ein Kaminofen mit Sichtfenster, unten das Holzfach - für die Fremdwärme. Das Feuer zeigt er nur, solange er heizt. */
const ofenBild = einmal(() => {
  const s = szene(980, { mass: 0.09, x: 45, unten: 107 }), b = 620, h = 980;
  const scheit = (x, y, q) => `<circle cx="${x}" cy="${y}" r="${q}" fill="#7a4a24"/><circle cx="${x}" cy="${y}" r="${q * 0.8}" fill="#cf9e68"/><circle cx="${x}" cy="${y}" r="${q * 0.42}" fill="none" stroke="#a9713a" stroke-width="${q * 0.16}"/>`;
  return `<svg class="eta-svg" viewBox="20 0 110 120" aria-hidden="true">
  ${s.setzen(`${s.schatten(-30, b + 10, 30, 44)}${s.rohr(310, 260, 150, h - 4, h + 160)}${s.quader([0, b], [0, h - 40], [0, 480], { seite: ["kessel-dunkel", "eta-wand"] })}${platte(s.vorn(0, 0, b, h - 40, 0), "kessel-dunkel", "eta-blech", 6)}
    ${s.quader([-24, b + 24], [h - 40, h], [-28, 490], { seite: ["kessel-sockel"], oben: ["kessel-dunkel"], vorn: ["guss-dunkel"] })}`)}
  ${sichtfenster(s, [66, 56, 488, 196, 0], 12, [0, 0, 50, 18], { tief: 120, rahmen: "kessel-sockel" })([[7, 13.4], [18, 13.6], [29.500, 13.4], [41, 13.6], [12.500, 5.6], [24, 5.4], [35.500, 5.6]].map(([x, y]) => scheit(x, y, 4.8)).join(""))}
  ${sichtfenster(s, [50, 304, 520, 566, 0], 44, [0, 0, 48, 52], { tief: 110, rahmen: "kessel-sockel" })(`<g class="b-scheite">${[[13, 45], [24, 45.500], [35, 45]].map(([x, y]) => scheit(x, y, 4.8)).join("")}</g>${feuer(24, 47, 0.8)}<path d="M5 49h38" stroke="#737984" stroke-width="2" stroke-linecap="round"/>`, feuerschein)}
  ${s.setzen(s.strich("metall-dunkel", 20, [590, 540, -20], [590, 680, -20]))}
</svg>`;
});

/** Ein Wärmeerzeuger ohne nähere Angabe: ein schlichter Schrank mit drei Wärmewellen, die im Betrieb glühen und aufsteigen. */
const allgemeinBild = einmal(() => {
  const s = szene(900, { mass: 0.099, x: 49, unten: 106 }), b = 560, h = 900, welle = (i) => `M${7 + i * 9} 45c-4.500-5 4.500-9.500 0-15s4.500-10 0-15`;
  return `<svg class="eta-svg" viewBox="20 0 110 120" aria-hidden="true">
  ${s.setzen(`${s.schatten(-30, b + 10, 30, 44)}${s.quader([14, b - 14], [0, 50], [20, 460], { seite: SOCKEL, vorn: SOCKEL })}${s.quader([0, b], [40, h], [0, 480], { seite: ["kessel-dunkel", "eta-wand"], oben: ["guss-dunkel"] })}${platte(s.vorn(0, 40, b, h, 0), "blech-hell", "eta-weissglanz", 12)}
    ${platte(s.vorn(0, 40, 150, h, 0), "kessel-dunkel", "eta-blech", 12)}`)}
  <g transform="${auflegen(s, [44, 690, 62, 130, 0], [0, 0, 8, 16])}"><rect width="8" height="16" rx="1.500" fill="var(--bildschirm)"/><rect class="b-anzeige" x="2" y="2.500" width="4" height="6" rx=".8"/></g>
  ${sichtfenster(s, [206, 230, 300, 470, 0], 24, [0, 0, 32, 54])(`<g class="b-wellen">${reihe(3, (i) => `<path class="ruhe" d="${welle(i)}"/>`)}${reihe(3, (i) => `<path class="warm" style="--i:${i}" d="${welle(i)}"/>`)}</g>`, feuerschein)}
</svg>`;
});

/**
 * Die Bilder, zwischen denen der Nutzer für Brenner und Fremdwärme wählt:
 * die Zeichnung und wo die Leitung an ihr ansetzt. Die Auswahl steht am Gerät.
 */
const ERZEUGER_BILDER = {
  gas: { bild: brennerBild, aus: [0.712, 0.45] },
  oel: { bild: oelBild, aus: [0.734, 0.402] },
  ofen: { bild: ofenBild, aus: [0.687, 0.423] },
  allgemein: { bild: allgemeinBild, aus: [0.721, 0.45] },
};
const ERZEUGER_VORGABE = { brenner: "gas", fremdwaerme: "ofen", fremderzeuger: "ofen" };

const HAHN = `<svg class="eta-hahn" viewBox="0 0 48 36" aria-hidden="true">
  <path d="M13 6h16v4h-6v5h-4v-5h-6z"/><path d="M6 15h24a9 9 0 0 1 9 9v7h-9v-6H6z"/>
</svg>`;

const STUFEN = [[20, [47, 111, 208]], [35, [90, 107, 200]], [45, [138, 92, 180]], [55, [184, 80, 138]], [65, [217, 71, 90]], [80, [229, 65, 45]]];

/** Die Farbe einer Temperatur im Speicher: blau bei 20 °C, rot ab 80 °C. */
/**
 * Die Heizkurve als Bild: Vorlauf über der Außentemperatur von -20 bis
 * +20 °C, eine Gerade durch die Werte bei -10 und +10 °C. Über der
 * Heizgrenze Heizen läuft sie gestrichelt weiter - dort heizt der
 * Heizkreis im Heizen nicht. Mit Vorlauf Absenkung steht darunter blass
 * die Kurve fürs Absenken, um so viel tiefer und bis zur Heizgrenze
 * Absenken. Beide Heizgrenzen stehen als senkrechte Linien da, der Punkt
 * zeigt, was die Kurve bei der Außentemperatur von gerade verlangt.
 * Vorlauf Max steht als waagerechte Linie ohne Beschriftung da, darüber
 * steigt die Kurve nicht. Gefärbt wie die Leitungen, nach dem Vorlauf.
 */
function heizkurveVorlauf(k, x, absenkung = 0) {
  const gerade = k.kurve_minus10 + ((k.kurve_plus10 - k.kurve_minus10) * (x + 10)) / 20 - absenkung;
  return typeof k.vorlauf_max === "number" ? Math.min(gerade, k.vorlauf_max) : gerade;
}

function heizkurveBild(k, aussen, t) {
  const B = 300, H = 190, L = 34, R = 10, O = 22, U = 26;
  const vorlauf = (x) => heizkurveVorlauf(k, x);
  const absenkung = typeof k.vorlauf_absenkung === "number" && k.vorlauf_absenkung > 0 ? k.vorlauf_absenkung : null;
  const maximum = typeof k.vorlauf_max === "number" ? k.vorlauf_max : null;
  const werte = [vorlauf(-20), vorlauf(20), ...(absenkung === null ? [] : [heizkurveVorlauf(k, 20, absenkung)]), ...(maximum === null ? [] : [maximum])];
  const unten = Math.max(0, Math.floor((Math.min(...werte, 20) - 2) / 10) * 10);
  const oben = Math.max(unten + 20, Math.ceil((Math.max(...werte) + 2) / 10) * 10);
  const x = (grad) => L + ((Math.max(-20, Math.min(20, grad)) + 20) / 40) * (B - L - R);
  const y = (grad) => O + (1 - (Math.max(unten, Math.min(oben, grad)) - unten) / (oben - unten)) * (H - O - U);
  const zahl = (n) => String(Math.round(n)).replace("-", "−");
  const gitter = [];
  for (let g = -20; g <= 20; g += 10) gitter.push(`<line x1="${x(g)}" y1="${O}" x2="${x(g)}" y2="${H - U}" class="gitter"/><text x="${x(g)}" y="${H - U + 14}" text-anchor="middle">${zahl(g)}</text>`);
  for (let g = unten; g <= oben; g += 10) gitter.push(`<line x1="${L}" y1="${y(g)}" x2="${B - R}" y2="${y(g)}" class="gitter"/><text x="${L - 5}" y="${y(g) + 4}" text-anchor="end">${zahl(g)}</text>`);
  const grenze = (wert, wort) => {
    if (typeof wert !== "number") return "";
    const links = x(wert) > L + 60;
    return `<line x1="${x(wert)}" y1="${O}" x2="${x(wert)}" y2="${H - U}" class="grenze"/><text x="${x(wert) + (links ? -4 : 4)}" y="${H - U - 5}" text-anchor="${links ? "end" : "start"}" class="grenzwort">${e(wort)}</text>`;
  };
  const deckel = maximum === null ? "" : `<line x1="${L}" y1="${y(maximum)}" x2="${B - R}" y2="${y(maximum)}" class="maximum"/>`;
  const bis = typeof k.heizgrenze_heizen === "number" ? Math.max(-20, Math.min(20, k.heizgrenze_heizen)) : 20;
  const stuecke = [];
  for (let g = -20; g < bis; g += 2) {
    const h = Math.min(g + 2, bis);
    stuecke.push(`<line x1="${x(g)}" y1="${y(vorlauf(g))}" x2="${x(h)}" y2="${y(vorlauf(h))}" stroke="${farbe((vorlauf(g) + vorlauf(h)) / 2)}" class="kurve"/>`);
  }
  const bisAbsenken = typeof k.heizgrenze_absenken === "number" ? Math.max(-20, Math.min(20, k.heizgrenze_absenken)) : 20;
  const stellen = [];
  for (let g = -20; g < bisAbsenken; g += 1) stellen.push(g);
  stellen.push(bisAbsenken);
  const absenken = absenkung !== null && bisAbsenken > -20 ? `<polyline points="${stellen.map((g) => `${x(g)},${y(heizkurveVorlauf(k, g, absenkung))}`).join(" ")}" class="absenken"/>` : "";
  const ruhe = bis < 20 ? `<line x1="${x(bis)}" y1="${y(vorlauf(bis))}" x2="${x(20)}" y2="${y(vorlauf(20))}" class="ruhe"/>` : "";
  const punkt = typeof aussen === "number" ? `<circle cx="${x(aussen)}" cy="${y(vorlauf(aussen))}" r="5.5" class="punkt" fill="${farbe(vorlauf(aussen))}"/>` : "";
  return `<svg class="eta-heizkurve" viewBox="0 0 ${B} ${H}" role="img" aria-label="${e(t.heizkurve)}">${gitter.join("")}${deckel}${grenze(k.heizgrenze_absenken, t.grenze_absenken)}${grenze(k.heizgrenze_heizen, t.grenze_heizen)}${absenken}${stuecke.join("")}${ruhe}${punkt}<text x="${B - R}" y="${H - 2}" text-anchor="end">${e(t.kurve_aussen)}</text><text x="2" y="10">${e(t.kurve_vorlauf)}</text></svg>`;
}

/** Der Name eines Monats, 1 bis 12, in der Sprache der Karte. */
const monatsname = (nummer, sprache) => new Date(2026, nummer - 1, 1).toLocaleDateString(sprache, { month: "long" });

/**
 * Eine Menge der Heizsaison mit ihrer Einheit: Kilogramm ohne Stelle,
 * Kubikmeter mit einer. Die stehen nur am Hackgutkessel, wenn dort so
 * gewählt ist.
 */
function saisonMenge(n, einheit, sprache, mitEinheit = true) {
  const stellen = einheit === "m³" ? 1 : 0;
  const zahl = (Math.round(n * 10 ** stellen) / 10 ** stellen || 0).toLocaleString(sprache, { minimumFractionDigits: stellen, maximumFractionDigits: stellen });
  return mitEinheit ? `${zahl}\u00a0${einheit === "m³" ? "m³" : "kg"}` : zahl;
}

/** Runde Schritte für eine Achse von 0 bis hoechster, höchstens vier. */
function achsenschritt(hoechster) {
  const stufe = 10 ** Math.floor(Math.log10(Math.max(hoechster, 1) / 4));
  return [1, 2, 2.5, 5, 10].map((n) => n * stufe).find((n) => hoechster / n <= 4);
}

/** Eine Säule mit runder Oberkante, die auf fuss steht - der Weg für ein path. */
function saeule(x, breite, hoehe, fuss) {
  const k = Math.min(3, hoehe, breite / 2), y = fuss - hoehe;
  return `M${x} ${fuss}V${y + k}Q${x} ${y} ${x + k} ${y}H${x + breite - k}Q${x + breite} ${y} ${x + breite} ${y + k}V${fuss}Z`;
}

/**
 * Macht die Felder eines Bildes wählbar: mit einem Tipp, mit der Maus und
 * mit den Pfeiltasten. waehlen bekommt die Nummer des Feldes.
 */
function waehlbar(felder, waehlen) {
  const nehmen = (i) => {
    felder.forEach((f, n) => f.setAttribute("aria-pressed", String(n === i)));
    waehlen(i);
  };
  felder.forEach((f, i) => {
    f.addEventListener("click", () => nehmen(i));
    f.addEventListener("focus", () => nehmen(i));
    f.addEventListener("pointermove", (ereignis) => ereignis.pointerType === "mouse" && (ereignis.movementX || ereignis.movementY) && f.getAttribute("aria-pressed") !== "true" && nehmen(i));
    f.addEventListener("keydown", (ereignis) => {
      const ziel = { ArrowLeft: i - 1, ArrowRight: i + 1 }[ereignis.key];
      if (felder[ziel]) felder[ziel].focus();
    });
  });
  return nehmen;
}

/**
 * Die Heizsaison als Bild: je Monat von Juli bis Juni zwei Balken, grau
 * die Vorsaison, daneben in der Akzentfarbe diese. Im laufenden Monat ist
 * der graue Balken nur bis zum heutigen Tag des Vorjahres kräftig,
 * darüber blass - so steht Gleiches neben Gleichem. Fehlt die Vorsaison
 * ganz, steht je Monat ein breiterer Balken. Darunter, mit eigener Achse,
 * die mittlere Außentemperatur beider Saisons: Sie erklärt, warum ein
 * Monat mehr Pellets brauchte. Ohne Temperaturen entfällt dieser Teil.
 * Jeder Monat lässt sich antippen, siehe _saisonFenster. Am Hackgutkessel
 * stehen die Mengen nach Wahl in Kubikmetern, siehe saisonMenge.
 */
function saisonBild({ monate, vorsaison, einheit }, t, sprache) {
  const B = 360, L = 32, R = 4, O = 20, HOCH = 132, FUSS = O + HOCH;
  const feld = (B - L - R) / monate.length;
  const da = (n) => typeof n === "number";
  const vergleich = monate.some((m) => da(m.vorjahr));
  const grade = monate.flatMap((m) => [m.temperatur, m.temperatur_vorjahr]).filter(da);
  const TO = FUSS + 40, THOCH = 44;
  const H = grade.length ? TO + THOCH + 6 : FUSS + 20;
  const zahl = (n) => n.toLocaleString(sprache, { maximumFractionDigits: einheit === "m³" ? 2 : 1 }).replace("-", "−");
  const hoechster = Math.max(1, ...monate.flatMap((m) => [m.verbrauch, m.vorjahr]).filter(da));
  const schritt = achsenschritt(hoechster);
  const oben = Math.ceil(hoechster / schritt) * schritt;
  const hoehe = (kg) => (kg / oben) * HOCH;
  const teile = [`<text x="0" y="9">${e(t.saison_verbrauch)}</text>`];
  for (let g = 0; g <= oben + schritt / 2; g += schritt) teile.push(`<line x1="${L}" y1="${FUSS - hoehe(g)}" x2="${B - R}" y2="${FUSS - hoehe(g)}" class="gitter"/><text x="${L - 5}" y="${FUSS - hoehe(g) + 3.5}" text-anchor="end">${zahl(g)}</text>`);
  const balken = (x, breite, kg, i, merkmal = "") => {
    const h = da(kg) ? hoehe(kg) : 0;
    return h <= 0 ? "" : `<path class="balken" ${merkmal} style="--i:${i}" d="${saeule(x, breite, h, FUSS)}"/>`;
  };
  monate.forEach((m, i) => {
    const x = L + i * feld, mitte = x + feld / 2, breite = vergleich ? 9 : 15;
    const name = monatsname(m.monat, sprache);
    const kg = (n) => (da(n) ? saisonMenge(n, einheit, sprache) : "–");
    const alt = m.vorjahr_bis_heute;
    const grau = !vergleich ? "" : da(alt) ? balken(mitte - 10, breite, m.vorjahr, i, "data-vorjahr data-offen") + balken(mitte - 10, breite, alt, i, "data-vorjahr") : balken(mitte - 10, breite, m.vorjahr, i, "data-vorjahr");
    teile.push(`<g class="monat" data-monat="${i}" tabindex="0" role="button" aria-pressed="false" aria-label="${e(`${name}: ${kg(m.verbrauch)}${vergleich ? `, ${vorsaison} ${kg(m.vorjahr)}` : ""}`)}"><rect class="band" x="${x + 0.75}" y="${O - 4}" width="${feld - 1.5}" height="${H - O + 2}" rx="5"/>${grau}${balken(vergleich ? mitte + 1 : mitte - breite / 2, breite, m.verbrauch, i)}<text x="${mitte}" y="${FUSS + 14}" text-anchor="middle">${e(name.slice(0, 3))}</text></g>`);
  });
  if (grade.length) {
    const mitte = (Math.min(...grade) + Math.max(...grade)) / 2, halb = Math.max(6, (Math.max(...grade) - Math.min(...grade)) / 2 + 2);
    const unten = mitte - halb, hoch = mitte + halb;
    const y = (n) => TO + (1 - (n - unten) / (hoch - unten)) * THOCH;
    const x = (i) => L + (i + 0.5) * feld;
    teile.push(`<text x="0" y="${TO - 9}">${e(t.saison_aussen)}</text>`);
    for (let g = Math.ceil(unten / 10) * 10 || 0; g <= hoch; g += 10) teile.push(`<line x1="${L}" y1="${y(g)}" x2="${B - R}" y2="${y(g)}" class="gitter"/><text x="${L - 5}" y="${y(g) + 3.5}" text-anchor="end">${zahl(g)}</text>`);
    const linie = (feldname, merkmal) => {
      let weg = "", vorher = false;
      monate.forEach((m, i) => {
        if (da(m[feldname])) weg += `${vorher ? "L" : "M"}${x(i).toFixed(1)} ${y(m[feldname]).toFixed(1)}`;
        vorher = da(m[feldname]);
      });
      return weg ? `<path class="linie" ${merkmal} d="${weg}"/>` : "";
    };
    teile.push(linie("temperatur_vorjahr", "data-vorjahr"), linie("temperatur", ""));
    monate.forEach((m, i) => da(m.temperatur) && teile.push(`<circle class="stelle" cx="${x(i)}" cy="${y(m.temperatur)}" r="3.4"/>`));
  }
  return `<svg class="eta-saisonbild" viewBox="0 0 ${B} ${H}" role="group" aria-label="${e(t.saison)}">${teile.join("")}</svg>`;
}

/**
 * Die Pelletlieferungen als Bild, die älteste links: je Lieferung eine
 * Säule für die Menge, darunter mit eigener Achse der Preis je Tonne als
 * Linie. Die Preisachse beginnt nicht bei null, sonst sähe man die
 * Unterschiede kaum. Fehlt bei einer Lieferung der Preis, ist die Linie
 * dort unterbrochen; ohne jeden Preis entfällt dieser Teil. Unter den
 * Säulen steht der Monat, darunter das Jahr - bei vielen Lieferungen nur
 * das Jahr. Jede Lieferung lässt sich antippen, siehe _lieferungenFenster.
 */
function lieferungenBild(lieferungen, t, sprache) {
  const B = 360, L = 38, R = 4, O = 20, HOCH = 112, FUSS = O + HOCH;
  const feld = (B - L - R) / lieferungen.length;
  const breite = Math.min(26, feld * 0.56);
  const preise = lieferungen.map((l) => l.preis).filter(Boolean);
  const monate = feld >= 26;
  const PO = FUSS + (monate ? 56 : 44), PHOCH = 60;
  const H = preise.length ? PO + PHOCH + 8 : FUSS + (monate ? 32 : 20);
  const zahl = (n) => n.toLocaleString(sprache, { maximumFractionDigits: 1 });
  const x = (i) => L + (i + 0.5) * feld;
  const hoechste = Math.max(...lieferungen.map((l) => l.menge)), schritt = achsenschritt(hoechste);
  const oben = Math.ceil(hoechste / schritt) * schritt;
  const gitter = (y, wert) => `<line x1="${L}" y1="${y}" x2="${B - R}" y2="${y}" class="gitter"/><text x="${L - 5}" y="${y + 3.5}" text-anchor="end">${zahl(wert)}</text>`;
  const teile = [`<text x="0" y="9">${e(t.lieferungen_menge)}</text>`];
  for (let g = 0; g <= oben + schritt / 2; g += schritt) teile.push(gitter(FUSS - (g / oben) * HOCH, g));
  let jahrBis = -Infinity;
  lieferungen.forEach((l, i) => {
    const tag = new Date(`${l.datum}T12:00:00`), jahr = String(tag.getFullYear());
    const name = tag.toLocaleDateString(sprache, { day: "numeric", month: "long", year: "numeric" });
    const neu = (i === 0 || !lieferungen[i - 1].datum.startsWith(jahr)) && x(i) - jahrBis >= 26;
    if (neu) jahrBis = x(i);
    const unter = (monate ? `<text x="${x(i)}" y="${FUSS + 14}" text-anchor="middle">${e(monatsname(tag.getMonth() + 1, sprache).slice(0, 3))}</text>` : "") + (neu ? `<text x="${x(i)}" y="${FUSS + (monate ? 27 : 14)}" text-anchor="middle">${jahr}</text>` : "");
    teile.push(`<g class="monat" data-lieferung="${i}" tabindex="0" role="button" aria-pressed="false" aria-label="${e([name, `${Math.round(l.menge).toLocaleString(sprache)} kg`, l.preis ? `${zahl(l.preis)} €/t` : ""].filter(Boolean).join(", "))}"><rect class="band" x="${L + i * feld + 0.75}" y="${O - 4}" width="${feld - 1.5}" height="${H - O + 2}" rx="5"/><path class="balken" data-pellets style="--i:${i}" d="${saeule(x(i) - breite / 2, breite, (l.menge / oben) * HOCH, FUSS)}"/>${unter}</g>`);
  });
  if (preise.length) {
    const tief = Math.min(...preise), hoch = Math.max(...preise), rand = Math.max(8, (hoch - tief) * 0.15);
    const grenzen = (stufe) => [Math.max(0, Math.floor((tief - rand) / stufe) * stufe), Math.ceil((hoch + rand) / stufe) * stufe];
    const stufe = [5, 10, 20, 25, 50, 100, 200, 250, 500].find((n) => (grenzen(n)[1] - grenzen(n)[0]) / n <= 3) || 1000;
    const [unten, ende] = grenzen(stufe);
    const y = (preis) => PO + (1 - (preis - unten) / (ende - unten)) * PHOCH;
    teile.push(`<text x="0" y="${PO - 10}">${e(t.lieferungen_preis)}</text>`);
    for (let g = unten; g <= ende + stufe / 2; g += stufe) teile.push(gitter(y(g), g));
    let weg = "";
    lieferungen.forEach((l, i) => {
      if (l.preis) weg += `${lieferungen[i - 1]?.preis ? "L" : "M"}${x(i).toFixed(1)} ${y(l.preis).toFixed(1)}`;
    });
    teile.push(`<path class="linie" data-preis d="${weg}"/>`, ...lieferungen.map((l, i) => (l.preis ? `<circle class="stelle" data-preis cx="${x(i)}" cy="${y(l.preis)}" r="4"/>` : "")));
  }
  return `<svg class="eta-saisonbild" viewBox="0 0 ${B} ${H}" role="group" aria-label="${e(t.lieferungen)}">${teile.join("")}</svg>`;
}

function farbe(grad, stufen = STUFEN) {
  const rgb = (c) => `rgb(${c.join(",")})`;
  if (grad <= stufen[0][0]) return rgb(stufen[0][1]);
  for (let i = 1; i < stufen.length; i++) {
    if (grad <= stufen[i][0]) {
      const [t0, c0] = stufen[i - 1], [t1, c1] = stufen[i], f = (grad - t0) / (t1 - t0);
      return rgb(c0.map((c, k) => Math.round(c + (c1[k] - c) * f)));
    }
  }
  return rgb(stufen[stufen.length - 1][1]);
}

/**
 * Die Farbe eines Vorlaufs, der so warm ist: hell, solange er lauwarm ist,
 * kräftig rot, wenn er heiß ist. Blau wird er nie, daran erkennt man den
 * Rücklauf. Auf 5 °C gerundet, damit sie nicht bei jedem Messwert wechselt.
 * Ohne Temperatur ist es das Rot der Schiene in der Liste.
 */
const vorlauffarbe = (grad) => (typeof grad === "number" ? farbe(Math.round(grad / 5) * 5, VORLAUFSTUFEN) : "var(--vorlauf)");
const VORLAUFSTUFEN = [[25, [240, 148, 132]], [35, [235, 116, 106]], [45, [231, 91, 89]], [60, [229, 72, 77]], [80, [207, 46, 52]]];

/** Ein Messwert in °C, null, wenn er keine Temperatur ist. */
const celsius = (w) => (w && w.n !== null ? (/°F/.test(w.einheit) ? ((w.n - 32) * 5) / 9 : /°C/.test(w.einheit) ? w.n : null) : null);

/** Wie warm das Wasser ist, das ein Teil weitergibt: am Puffer sein oberster Fühler, an der Fernleitung, was bei ihr ankommt. null, wenn es niemand misst. */
const abgabe = (teil, teile) => (teil.art === "fernleitung" ? ankunft(teil, teile) : celsius({ kessel: teil.temperatur, solar: teil.kollektor, puffer: teil.fuehler?.[0], brenner: teil.temperatur, fremdwaerme: teil.temperatur, fremderzeuger: teil.temperatur }[teil.art]));

/** Wie warm es bei einem Teil ankommt: am Heizkreis sein Vorlauf, sonst das, was das Teil abgibt, an dem er hängt. */
function ankunft(teil, teile) {
  const uebrige = teile.filter((x) => x !== teil), von = uebrige.find((x) => x.id === teil.von);
  return (teil.art === "heizkreis" ? celsius(teil.vorlauf) : null) ?? (von ? abgabe(von, uebrige) : null);
}

function e(text) {
  return String(text ?? "").replace(/[&<>"']/g, (z) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[z]);
}

function sprache(code) {
  return String(code || "de").toLowerCase().startsWith("de") ? "de" : "en";
}

/**
 * Eine Maske, unter der ein Rohr von einem Punkt an durchsichtig wird: weg
 * ist es ganz verschwunden, da ganz zu sehen. bereich ist, was sie bedeckt.
 */
const ausblenden = (id, weg, da, [x, y, breite, hoehe]) => `<linearGradient id="${id}-verlauf" gradientUnits="userSpaceOnUse" x1="${weg[0]}" y1="${weg[1]}" x2="${da[0]}" y2="${da[1]}"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".42"/><stop offset="1" stop-color="#fff"/></linearGradient><mask id="${id}" maskUnits="userSpaceOnUse" x="${x}" y="${y}" width="${breite}" height="${hoehe}"><rect x="${x}" y="${y}" width="${breite}" height="${hoehe}" fill="url(#${id}-verlauf)"/></mask>`;
/** Nach welcher Seite ein offenes Rohr verschwindet, siehe offen, in den Einheiten der Zeichnungen. */
const OFFEN = { links: [[-18, 0], [24, 0]], rechts: [[102, 0], [68, 0]], weitrechts: [[156, 0], [118, 0]], unten: [[0, 140], [0, 112]] };

/** Verläufe, Muster und der Speichermantel, auf die sich die Zeichnungen beziehen. Sie stehen einmal in der Karte und werden nicht mit jedem Messwert neu gezeichnet. */
const vorrat = einmal(() => `<svg class="eta-defs" aria-hidden="true"><defs>
  <radialGradient id="eta-schein" cx=".5" cy="1" r=".95"><stop offset="0" stop-color="#ff9b00" stop-opacity=".8"/><stop offset="1" stop-color="#ff9b00" stop-opacity="0"/></radialGradient>
  ${Object.entries(OFFEN).map(([seite, wo]) => ausblenden(`eta-offen-${seite}`, ...wo, [-24, -10, 186, 160])).join("")}
  <linearGradient id="eta-boden" gradientUnits="userSpaceOnUse" x1="0" y1="46" x2="0" y2="86"><stop offset="0" style="stop-color:var(--kalt)" stop-opacity="0"/><stop offset="1" style="stop-color:var(--kalt)"/></linearGradient>
  <linearGradient id="eta-wand"><stop offset="0" stop-color="#fff" stop-opacity=".2"/><stop offset=".5" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".17"/></linearGradient>
  <linearGradient id="eta-weissglanz" x2=".35" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".16"/><stop offset=".5" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#3d4652" stop-opacity=".16"/></linearGradient>
  <linearGradient id="eta-blende"><stop offset="0" stop-color="#fff" stop-opacity=".3"/><stop offset=".55" stop-color="#fff" stop-opacity=".06"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
  <radialGradient id="eta-bodenschatten"><stop offset="0" stop-color="#000" stop-opacity=".34"/><stop offset=".6" stop-color="#000" stop-opacity=".16"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
  <linearGradient id="eta-glanz" x2=".35" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".1"/><stop offset=".5" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#b86a00" stop-opacity=".2"/></linearGradient>
  <linearGradient id="eta-blech" x2=".35" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".07"/><stop offset=".5" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".16"/></linearGradient>
  <linearGradient id="eta-rohr"><stop offset="0" stop-color="#000" stop-opacity=".3"/><stop offset=".35" stop-color="#fff" stop-opacity=".28"/><stop offset="1" stop-color="#000" stop-opacity=".34"/></linearGradient>
  <linearGradient id="eta-walze" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000" stop-opacity=".16"/><stop offset=".26" stop-color="#fff" stop-opacity=".34"/><stop offset=".55" stop-color="#000" stop-opacity=".04"/><stop offset="1" stop-color="#000" stop-opacity=".42"/></linearGradient>
  <linearGradient id="eta-tauscher" gradientUnits="userSpaceOnUse" x1="0" y1="54" x2="0" y2="78"><stop offset="0" style="stop-color:var(--heiss)"/><stop offset="1" style="stop-color:var(--kalt)"/></linearGradient>
  <radialGradient id="eta-korona"><stop offset="0" stop-color="#f2f8ff"/><stop offset=".3" stop-color="#9cc4ff" stop-opacity=".9"/><stop offset="1" stop-color="#7d5cff" stop-opacity="0"/></radialGradient>
  <linearGradient id="eta-mantel"><stop offset="0" stop-color="#000" stop-opacity=".3"/><stop offset=".16" stop-color="#000" stop-opacity=".08"/><stop offset=".36" stop-color="#fff" stop-opacity=".26"/><stop offset=".58" stop-color="#fff" stop-opacity=".02"/><stop offset=".84" stop-color="#000" stop-opacity=".1"/><stop offset="1" stop-color="#000" stop-opacity=".32"/></linearGradient>
  <linearGradient id="eta-abgekuehlt" x2="1" y2=".9"><stop offset="0" style="stop-color:var(--blech-hell)" stop-opacity=".06"/><stop offset=".55" style="stop-color:var(--blech-hell)" stop-opacity=".24"/><stop offset="1" style="stop-color:var(--blech-hell)" stop-opacity=".48"/></linearGradient>
  <linearGradient id="eta-kollektor" x2="0" y2="1"><stop offset="0" style="stop-color:var(--heiss)"/><stop offset=".5" stop-color="#8f5aa8"/><stop offset="1" style="stop-color:var(--kalt)"/></linearGradient>
  <linearGradient id="eta-glasfeld" x2=".4" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".12"/><stop offset=".5" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".22"/></linearGradient>
  <radialGradient id="eta-heizstab" r=".8"><stop offset="0" stop-color="#ff7a1a" stop-opacity=".75"/><stop offset="1" stop-color="#ff7a1a" stop-opacity=".12"/></radialGradient>
  <linearGradient id="eta-tiefe" x2="0" y2="1"><stop offset="0" stop-color="#2e1a00" stop-opacity="0"/><stop offset=".35" stop-color="#2e1a00" stop-opacity=".05"/><stop offset="1" stop-color="#2e1a00" stop-opacity=".34"/></linearGradient>
  <linearGradient id="eta-hang" x1=".1" y1="0" x2=".5" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".12"/><stop offset=".4" stop-color="#1e1206" stop-opacity=".04"/><stop offset="1" stop-color="#1e1206" stop-opacity=".5"/></linearGradient>
  <pattern id="eta-pellets" width="66" height="48" patternUnits="userSpaceOnUse">${haufen("pellets", 87, [66, 48], "#6f4d1a", PELLETFARBEN, 32)}</pattern>
  <pattern id="eta-pellets-oben" width="66" height="48" patternUnits="userSpaceOnUse" patternTransform="translate(5 3) skewX(-24) scale(1 .5)">${haufen("pellets", 7, [66, 48], "#7d581f", PELLETFARBEN.slice(1), 34)}</pattern>
  <pattern id="eta-hackgut" width="72" height="60" patternUnits="userSpaceOnUse">${haufen("hackgut", 139, [72, 60], "#6b4b2b", SPANFARBEN, 34)}</pattern>
  <linearGradient id="eta-mantel-gelb"><stop offset="0" stop-color="#8a4b00" stop-opacity=".5"/><stop offset=".16" stop-color="#a05a00" stop-opacity=".14"/><stop offset=".36" stop-color="#fff" stop-opacity=".2"/><stop offset=".58" stop-color="#fff" stop-opacity="0"/><stop offset=".84" stop-color="#a86000" stop-opacity=".16"/><stop offset="1" stop-color="#8a4b00" stop-opacity=".52"/></linearGradient>
  <g id="eta-speichermantel">${speichermantel("kessel-gelb", "eta-mantel-gelb")}</g><g id="eta-speichermantel-silber">${speichermantel("blech-hell")}</g>
</defs></svg>`);

/**
 * Der Mantel des Pufferspeichers: melonengelb oder silbern, mit schwarzem Deckel, dunkler
 * Verschlussleiste und den Muffen für die Anschlüsse. In der Karte wird er
 * verschieden hoch. Deshalb stehen sein Kopf und sein Fuß fest, nur die
 * Mitte streckt sich, siehe tank.
 */
const speichermantel = (farbe, licht) => `${zylinder([59, 59, 8, 216], farbe, [40.5, 22, 197, 3.6, 5], `<path d="M76.500 8V28H83V8ZM76.500 206V228.500L83 227.800V206Z" fill="var(--kessel-sockel)"/>${[[9, 36], [109, 36], [9, 192], [109, 192]].map(([x, y]) => `<ellipse cx="${x}" cy="${y}" rx="3.200" ry="5" fill="var(--kessel-sockel)"/><ellipse cx="${x}" cy="${y}" rx="1.500" ry="2.500" fill="var(--guss)"/>`).join("")}`, licht)}${deckel(59, 59, 5, 5)}`;
const mantelteil = (klasse, von, hoehe, silber) => `<svg class="${klasse}" viewBox="0 ${von} 118 ${hoehe}" preserveAspectRatio="none" aria-hidden="true"><use href="#eta-speichermantel${silber ? "-silber" : ""}"/></svg>`;

/**
 * Der Pufferspeicher. Im Sichtfenster steht das Wasser, gefärbt nach seinen
 * Temperaturen von oben nach unten, darin die Messwerte. Ohne Fühler mit
 * Wert bleibt es grau. kombi ist das Warmwasser im Kombispeicher: Sein
 * kleiner Speicher sitzt oben im großen, die Fühler rücken darunter.
 */
function tank(grade, texte, { laedt = false, kombi = null, silber = false } = {}) {
  const bekannt = grade.filter((g) => g !== null);
  const farben = grade.map((g) => farbe(g ?? bekannt[0] ?? 20));
  const ab = kombi === null ? 0 : 36;
  const stopps = farben.map((f, i) => `${f} ${(ab + ((i + 0.5) / farben.length) * (100 - ab)).toFixed(1)}%`);
  if (ab) stopps.unshift(`${farben[0]} 0%`);
  const verlauf = !bekannt.length ? "" : stopps.length > 1 ? `background-image: linear-gradient(180deg, ${stopps.join(", ")})` : `background-color: ${farben[0]}`;
  const bereich = kombi === null ? "" : `<div class="eta-tank-kombi" style="--w:${farbe(kombi.n ?? bekannt[0] ?? 20)}">${HAHN}<b>${e(kombi.text)}</b></div>`;
  return `<div class="eta-tank" ${laedt ? "data-laedt" : ""} ${ab ? "data-kombi" : ""}><div class="eta-tank-wasser" style="${verlauf}"><div class="eta-tank-stroemung"></div>${bereich}<ol class="eta-tank-fuehler">${texte.map((t) => `<li><span>${e(t)}</span></li>`).join("")}</ol></div>${mantelteil("eta-tank-kopf", 0, 46, silber)}${mantelteil("eta-tank-mitte", 90, 30, silber)}${mantelteil("eta-tank-fuss", 188, 46, silber)}</div>`;
}

/** Der Warmwasserspeicher: weiß, im Sichtfenster das Wasser und unten die Heizwendel, durch die das Heizungswasser fließt. Ohne Temperatur bleibt das Wasser grau. */
const speicherBild = (grad, laedt) => {
  const [oben, unten] = grad === null ? ["var(--metall-dunkel)", "var(--metall-dunkel)"] : [farbe(grad), farbe(grad - 24)], id = `eta-wasser-${grad === null ? "ohne" : Math.round(grad)}`;
  return `<svg class="eta-svg" viewBox="0 0 150 132" ${laedt ? "data-laedt" : ""} aria-hidden="true">
  <defs><linearGradient id="${id}" x2="0" y2="1"><stop offset=".12" stop-color="${oben}"/><stop offset=".88" stop-color="${unten}"/></linearGradient></defs>
  ${boden(76, 124, 50, 6)}
  ${offen("links", "M-18 72H42", "h-vor", "h-fluss", "zu")}${offen("links", "M42 101H-18", "h-rueck", "h-fluss", "ab")}
  ${wasserhahn(109, 37)}<rect x="48" y="26" width="52" height="84" fill="url(#${id})"/>
  <path class="ww-wendel" d="${reihe(5, (i) => `M50 ${70 + i * 7}q24 7 48 0`)}"/>
  ${zylinder([74, 35, 16, 114], "kessel-weiss", [25, 27, 100, 3.4, 4])}${deckel(74, 35, 12, 6)}
  ${mutter(38, 72, 5.5, 10)}${mutter(38, 101, 5.5, 10)}
</svg>`;
};

/**
 * Gleicht den gezeigten Baum an einen neu gezeichneten an, ohne ihn zu
 * ersetzen. Was gleich bleibt, behält seine laufende Animation - sonst
 * finge die Flamme bei jedem neuen Messwert von vorn an. Ein Knoten mit
 * data-fest bleibt samt Inhalt unberührt: die ausgemessenen Leitungen.
 * Ebenso die Merkmale in GEMESSEN, die erst das Ausmessen setzt - solange
 * der Knoten seine Klasse behält, also dasselbe Stück der Karte bleibt.
 */
const GEMESSEN = ["data-schmal", "data-dicht"];

function angleichen(alt, neu) {
  if (alt.nodeType !== neu.nodeType || alt.nodeName !== neu.nodeName) {
    alt.replaceWith(neu);
    return;
  }
  if (alt.nodeType === Node.TEXT_NODE) {
    if (alt.data !== neu.data) alt.data = neu.data;
    return;
  }
  if (alt.nodeType !== Node.ELEMENT_NODE) return;
  if (alt.hasAttribute("data-fest") && neu.hasAttribute("data-fest")) return;
  const gleicheRolle = alt.getAttribute("class") === neu.getAttribute("class");
  for (const merkmal of [...alt.attributes]) {
    if (!neu.hasAttribute(merkmal.name) && !(gleicheRolle && GEMESSEN.includes(merkmal.name))) alt.removeAttribute(merkmal.name);
  }
  for (const merkmal of [...neu.attributes]) {
    if (alt.getAttribute(merkmal.name) !== merkmal.value) alt.setAttribute(merkmal.name, merkmal.value);
  }
  const alte = [...alt.childNodes], neue = [...neu.childNodes];
  neue.forEach((kind, i) => (i < alte.length ? angleichen(alte[i], kind) : alt.appendChild(kind)));
  alte.slice(neue.length).forEach((kind) => kind.remove());
}

/** Ein orthogonaler Leitungsweg mit runden Ecken. */
function pfad(punkte, r = 12) {
  const p = punkte.filter((q, i) => i === 0 || Math.hypot(q[0] - punkte[i - 1][0], q[1] - punkte[i - 1][1]) > 0.5);
  const f = (q) => `${q[0].toFixed(1)} ${q[1].toFixed(1)}`;
  let d = `M${f(p[0])}`;
  for (let i = 1; i < p.length - 1; i++) {
    const a = p[i - 1], b = p[i], c = p[i + 1];
    const l1 = Math.hypot(b[0] - a[0], b[1] - a[1]), l2 = Math.hypot(c[0] - b[0], c[1] - b[1]), rr = Math.min(r, l1 / 2, l2 / 2);
    const s = [b[0] + ((a[0] - b[0]) / l1) * rr, b[1] + ((a[1] - b[1]) / l1) * rr];
    const z = [b[0] + ((c[0] - b[0]) / l2) * rr, b[1] + ((c[1] - b[1]) / l2) * rr];
    d += ` L${f(s)} Q${f(b)} ${f(z)}`;
  }
  return `${d} L${f(p[p.length - 1])}`;
}

/** Wo in der Liste die gemeinsame Leitung am linken Rand läuft. */
const SCHIENE = 6;

/** Der Abstand der wandernden Punkte in einer Leitung, siehe .eta-rohr-fluss. */
const TAKT = 13.1;

/** So weit laufen zwei Leitungen im Anlagenbild nebeneinander, wenn der Platz reicht. */
const SPURABSTAND = 14;

/**
 * Legt fest, wo die Leitungen zwischen zwei Spalten senkrecht laufen,
 * damit sie sich nicht kreuzen. Was aus derselben Quelle kommt, läuft
 * gemeinsam in einem Strang. Mehrere Stränge ordnet sie so, dass kein
 * waagerechtes Stück ein senkrechtes schneidet, und wo das nicht geht, so
 * selten wie möglich. Sie rücken nur so weit, wie es dafür nötig ist.
 *
 * Jeder Weg bringt mit: gasse, die Lücke zwischen den Spalten, p, wo er
 * beginnt, hoehe, auf der er sie verlässt, zurueck, wenn das nach links
 * geschieht, mitte, wo er am liebsten liefe, und links und rechts, wie
 * viel Platz er hat. mitte ist danach sein Platz.
 */
function spurenLegen(wege) {
  const gassen = new Map();
  for (const weg of wege) {
    if (!gassen.has(weg.gasse)) gassen.set(weg.gasse, new Map());
    const gasse = gassen.get(weg.gasse), strang = gasse.get(weg.von) || { wege: [], vonLinks: [weg.p[1]], nachRechts: [], links: -Infinity, rechts: Infinity, platz: Infinity };
    gasse.set(weg.von, strang);
    strang.wege.push(weg);
    (weg.zurueck ? strang.vonLinks : strang.nachRechts).push(weg.hoehe);
    strang.links = Math.max(strang.links, weg.links);
    strang.rechts = Math.min(strang.rechts, weg.rechts);
    strang.platz = Math.min(strang.platz, weg.mitte);
  }
  for (const gasse of gassen.values()) {
    const straenge = [...gasse.values()].sort((a, b) => a.platz - b.platz);
    for (const s of straenge) [s.oben, s.unten] = [Math.min, Math.max].map((grenze) => grenze(...s.vonLinks, ...s.nachRechts));
    const zwischen = (y, s) => y > s.oben + 2 && y < s.unten - 2;
    const kreuzt = (l, r) => r.vonLinks.filter((y) => zwischen(y, l)).length + l.nachRechts.filter((y) => zwischen(y, r)).length;
    const reihe = [];
    const einreihen = (s) => {
      const kosten = (platz) => reihe.reduce((summe, r, i) => summe + (i < platz ? kreuzt(r, s) : kreuzt(s, r)), 0);
      let bester = reihe.length;
      for (let i = reihe.length - 1; i >= 0; i -= 1) if (kosten(i) < kosten(bester)) bester = i;
      reihe.splice(bester, 0, s);
    };
    straenge.forEach(einreihen);
    for (const s of straenge) einreihen(...reihe.splice(reihe.indexOf(s), 1));
    const abstand = Math.min(SPURABSTAND, (Math.min(...reihe.map((s) => s.rechts)) - Math.max(...reihe.map((s) => s.links))) / (reihe.length + 1));
    for (let runde = 0; runde < 40; runde += 1) {
      reihe.forEach((s, i) => reihe.slice(0, i).forEach((r) => {
        const fehlt = r.platz + abstand - s.platz;
        if (fehlt <= 0 || r.unten <= s.oben + 2 || s.unten <= r.oben + 2) return;
        r.platz -= fehlt / 2;
        s.platz += fehlt / 2;
      }));
      if (reihe.length > 1) for (const s of reihe) s.platz = Math.max(s.links + abstand / 2, Math.min(s.rechts - abstand / 2, s.platz));
    }
    for (const s of reihe) for (const weg of s.wege) weg.mitte = s.platz;
  }
}

/**
 * Wo eine Leitung an der Zeichnung eines Teils ansetzt, als Anteil von
 * Breite und Höhe. An den Geräten liegt der Punkt unter der Verschraubung,
 * so reicht die Leitung bis an das Gehäuse. Eine dritte Zahl heißt, dass sie
 * nach oben beginnt und erst auf dieser Höhe zur Seite geht. Am Kessel hängt
 * es von seiner Bauart ab, siehe amKessel; hier steht der Pelletkessel.
 */
const AUS = { lager: [0.935, 0.745], hackgutlager: [0.935, 0.745], kessel: [0.985, 0.3], solar: [0.845, 0.604], pvm: [0.532, 0.14, 0.058], brenner: [0.712, 0.45], fremdwaerme: [0.687, 0.423], puffer: [1, 0.14], fernleitung: [0.611, 0.3, 0.25] };
const EIN = { puffer: [0, 0.14], fernleitung: [0.073, 0.25], heizkreis: [0.235, 0.397], fussboden: [0.083, 0.397], externe_anforderung: [0.2, 0.318], fwm: [0.24, 0.272], speicher: [0.267, 0.545], solarspeicher: [0.267, 0.765], solarpuffer: [1, 0.86] };
/** Wo der Rücklauf ein Gerät verlässt. */
const RUECKLAUF = { heizkreis: [0.235, 0.764], fussboden: [0.2, 0.759], externe_anforderung: [0.2, 0.733], fwm: [0.24, 0.676], speicher: [0.267, 0.765] };

/**
 * Wie ein Teil in der Karte heißt. Gibt es mehrere Puffer oder mehrere
 * Warmwasser, steht der Name des Funktionsblocks da - so heißen sie auch
 * am Display der Anlage. Ebenso ein Heizkreis, den jemand dort umbenannt
 * hat, und mehrere Fernleitungen: "Werkstatt" statt "Fernleitung 2".
 */
function teilName(teil, teile, t) {
  const mehrere = teile.filter((x) => x.art === teil.art).length > 1;
  if (teil.art === "puffer") return mehrere ? teil.block : t.puffer;
  if (teil.art === "warmwasser") return mehrere ? teil.block : teil.bauart === "fwm" ? t.fwm : t.warmwasser;
  if (teil.art === "heizkreis") return teil.bezeichnung || `${t.heizkreis} ${teil.nummer}`;
  if (teil.art === "fernleitung") return mehrere ? teil.bezeichnung || `${t.fernleitung} ${teil.nummer}` : t.fernleitung;
  if (teil.art === "externe_anforderung") return teil.bezeichnung || `${t.externe_anforderung}${mehrere ? ` ${teil.nummer}` : ""}`;
  if (teil.art === "fremderzeuger") return teil.bezeichnung || t.fremderzeuger;
  return t[teil.art] || teil.block || teil.id;
}

/**
 * Wie der Kessel gezeichnet wird, siehe GEHAEUSE: wie am Gerät gewählt,
 * sonst wie die Integration ihn einordnet. Eine ältere sagt dazu nichts,
 * dann ist es ein PU. Mit Pelletbrenner kommt nur ein Stückholzkessel in
 * Frage.
 */
function kesselBauart(teil, wahl) {
  const passt = (bauart) => Boolean(GEHAEUSE[bauart]) && (!teil.pelletbrenner || stueckholz(bauart));
  return [wahl, teil.bauart].find(passt) || (teil.pelletbrenner ? "sh" : "pu");
}

/** Woraus der Kessel seinen Brennstoff bekommt: Pelletlager oder Hackgutlager. */
const istLager = (teil) => teil.art === "lager" || teil.art === "hackgutlager";

const EIGENE_HOECHSTENS = 3;

/**
 * Unter diesem Namen standen die eigenen Werte eines Teils in den
 * Einstellungen der Karte: eigene_kessel, eigene_hk1. So war es in den
 * Betas zu 0.31.0. Heute wählt man sie über das Zahnrad an der Karte,
 * gespeichert in der Integration, siehe _eigeneFenster. Was eine Karte
 * von damals noch trägt, gilt weiter, bis für das Teil etwas
 * gespeichert ist, siehe _eigeneIds.
 */
const eigeneFeld = (teilId) => `eigene_${teilId}`;

const TREFFER_HOECHSTENS = 8;

/** Arten von Entitäten, die keinen Wert zeigen - Knöpfe etwa. Sie stehen im Fenster "Eigene Werte" nicht zur Wahl. */
/** Bereiche mit einem Bild. Sie stehen beim Tipp auf das Bild zuerst zur Wahl, siehe _eigeneFenster. */
const KAMERAS = ["camera", "image"];
const OHNE_WERT = ["button", "input_button", "scene", "script", "automation", "update", "event", "tts", "stt", "conversation", "notify", "zone"];

/**
 * Meldet allen Karten der Seite, dass die eigenen Werte neu gespeichert
 * sind - die übrigen fragen die Integration dann gleich noch einmal.
 */
const EIGENE_GEAENDERT = "eta-eigene-werte-geaendert";

/** So melden Sensoren ein Datum. */
const DATUM = /^\d{4}-\d\d-\d\d$/;

/**
 * Wie die Karte den Stand einer Entität zeigt: als Text mit Einheit, dazu
 * die Zahl allein und der Rohwert. null, wenn es die Entität nicht gibt
 * oder die Anlage dafür "-" meldet - dann fehlt die Zeile. Meldet die
 * Entität nichts, steht ein Strich. Ein Datum schreibt die Karte selbst
 * aus: Home Assistant zeigt es bei Sensoren als 2027-03-26.
 */
function wertVon(hass, s) {
  if (!s) return null;
  if (s.state === "-") return null;
  const fehlt = s.state === "unavailable" || s.state === "unknown";
  const einheit = fehlt ? "" : s.attributes.unit_of_measurement || "";
  const gezeigt = fehlt ? "–" : DATUM.test(s.state) ? new Date(`${s.state}T12:00:00`).toLocaleDateString(hass.locale?.language || "de", { day: "2-digit", month: "2-digit", year: "numeric" }) : hass.formatEntityState ? hass.formatEntityState(s) : `${s.state}${einheit ? ` ${einheit}` : ""}`;
  const text = einheit && gezeigt.endsWith(` ${einheit}`) ? `${gezeigt.slice(0, -einheit.length - 1)}\u00a0${einheit}` : gezeigt;
  const zahl = einheit && text.endsWith(einheit) ? text.slice(0, -einheit.length).trim() : text;
  const n = fehlt || s.state === "" || Number.isNaN(Number(s.state)) ? null : Number(s.state);
  return { id: s.entity_id, text, zahl, einheit, roh: fehlt ? "" : s.state, n };
}

/**
 * Wie eine vom Nutzer gewählte Entität bei einem Teil heißt: ihr Name
 * ohne das Gerät davor und ohne den Namen des Teils, bei dem sie ohnehin
 * steht - aus "ETA Heizung Kessel Volllaststunden" wird am Kessel
 * "Volllaststunden". Von einem Weg durch den Menübaum bleibt die letzte
 * Stufe.
 */
function eigenerName(hass, id, teil) {
  let name = hass.states[id]?.attributes.friendly_name || id;
  const geraet = hass.devices?.[hass.entities?.[id]?.device_id];
  for (const davor of [geraet?.name_by_user, geraet?.name]) {
    if (davor && name.startsWith(`${davor} `)) name = name.slice(davor.length + 1);
  }
  if (name.includes(" › ")) name = name.split(" › ").pop();
  for (const davor of [teil.name, teil.block]) {
    if (davor && name.startsWith(`${davor} `)) name = name.slice(davor.length + 1);
  }
  return name;
}

/**
 * Die Werte, die der Nutzer zu einem Teil gewählt hat - höchstens
 * EIGENE_HOECHSTENS. Je Wert der Name, der Wert, ob er erst erscheint,
 * wenn jemand das Teil antippt, und ob er dann als Kurve erscheint;
 * zurueck und kurve nennen die Entitäten, für die das gilt, siehe
 * _eigeneAntippen und _eigeneKurve. Eine Kurve gibt es nur zu einer
 * Zahl. Eine Entität, die es nicht gibt, fehlt.
 */
function eigeneWerte(hass, gewaehlt, teil, zurueck = [], kurve = []) {
  if (!Array.isArray(gewaehlt)) return [];
  return gewaehlt
    .slice(0, EIGENE_HOECHSTENS)
    .map((id) => {
      const w = wertVon(hass, hass.states[id]);
      const alsKurve = kurve.includes(id);
      return [eigenerName(hass, id, teil), w, zurueck.includes(id) || alsKurve, alsKurve && w?.n !== null];
    })
    .filter(([, w]) => w);
}

/**
 * Der Verlauf eines Werts als dünne Linie, aus den Punkten [Zeit, Zahl]
 * der letzten 24 Stunden. Klein unter dem Wert, ohne Achsen: Er zeigt,
 * wohin sich der Wert bewegt, nicht jede Zahl - die zeigt ein Tipp auf
 * den Wert im Verlauf von Home Assistant.
 */
function verlaufBild(punkte, t) {
  if (!punkte || punkte.length < 2) return "";
  const B = 240, H = 34, rand = 3;
  const jetzt = Date.now(), anfang = jetzt - VERLAUF_DAUER;
  const werte = punkte.map(([, n]) => n);
  const unten = Math.min(...werte), oben = Math.max(...werte);
  const spanne = oben - unten || 1;
  const x = (zeit) => ((Math.max(anfang, zeit) - anfang) / VERLAUF_DAUER) * B;
  const y = (n) => rand + (1 - (n - unten) / spanne) * (H - 2 * rand);
  const linie = [...punkte, [jetzt, punkte[punkte.length - 1][1]]].map(([zeit, n], i, alle) => (i ? `L${x(zeit).toFixed(1)} ${y(alle[i - 1][1]).toFixed(1)} L${x(zeit).toFixed(1)} ${y(n).toFixed(1)}` : `M${x(zeit).toFixed(1)} ${y(n).toFixed(1)}`)).join(" ");
  return `<svg class="eta-verlauf" viewBox="0 0 ${B} ${H}" preserveAspectRatio="none" role="img" aria-label="${e(t.verlauf_24h)}"><path d="${linie}"/></svg>`;
}

/** So weit reicht die Kurve eines eigenen Werts zurück. */
const VERLAUF_DAUER = 24 * 3600 * 1000;

/** So lange gilt ein geholter Verlauf, dann holt die Karte ihn beim nächsten Zeichnen neu. */
const VERLAUF_NEU_NACH = 5 * 60 * 1000;

/** Ob ein Teil eigene Werte führt, die erst beim Antippen erscheinen. */
const haeltZurueck = (teil) => teil.eigene.some(([, , spaeter]) => spaeter);

/**
 * Liest die Anlage aus den Entitäten: je Teil, was die Karte zeigt.
 *
 * Ein Wert ist null, wenn es seine Entität nicht gibt oder die Anlage
 * dafür "-" meldet, etwa bei einem Warmwasserspeicher ohne Zirkulation -
 * dann fehlt die Zeile. Meldet die Entität nichts, steht ein Strich.
 *
 * Beim Warmwasserspeicher sind Laden und Zirkulation zweierlei: laedt
 * kommt von der Ladepumpe, ohne sie vom Zustand. Das Frischwassermodul
 * erwärmt Wasser (fliesst), solange welches hindurchfließt - bei
 * laufender Zirkulation und beim Zapfen. zapft heißt deshalb: Es
 * fließt Wasser, die Zirkulation läuft nicht. Ob Wasser fließt, sagt
 * die Drehzahl der Pufferpumpe: Die Pumpe wird über sie geregelt und
 * steht in Ruhe auf 0 %. Ohne sie zählt der Durchfluss. Beide erst
 * über FLUSS_AB, denn ein Durchflusssensor fällt an einer echten Anlage
 * in Ruhe nicht genau auf null. Erst ohne
 * beide zählt die Anforderung der Pufferpumpe: Sie bleibt nach dem
 * Zapfen stehen, die Karte zeigte dann weiter "Zapfung läuft".
 * Ob ein Heizkreis als Heizkörper oder Fußbodenheizung erscheint, wählt
 * der Nutzer am Gerät. fussboden: Heizkreise, die eine Karte aus der Zeit
 * davor in ihren Einstellungen als Fußbodenheizung nennt - das gilt weiter.
 */
function anlageLesen(hass, struktur, t, fussboden) {
  const stand = (schluessel) => {
    const id = struktur.entitaeten[schluessel];
    return id ? hass.states[id] : undefined;
  };
  const wertAus = (s) => wertVon(hass, s);
  const wert = (schluessel) => wertAus(stand(schluessel));
  const an = (w) => Boolean(w) && (w.n === null ? !OHNE_FLUSS.includes(w.roh) : w.n > 0);
  /** Das gewählte Bild eines Erzeugers - ohne gültige Auswahl seine Vorgabe. */
  const erzeuger = (komponente) => ERZEUGER_BILDER[stand(`${komponente}_bild`)?.state] || ERZEUGER_BILDER[ERZEUGER_VORGABE[komponente]];
  const ueber = (w) => Boolean(w) && w.n !== null && w.n > LEISTUNG_AB;

  const lesen = {
    /**
     * brennwert: der Brennwert-Wärmetauscher, wenn die Anlage einen hat.
     * Er ist kein eigenes Teil - die Karte zeigt ihn als Fenster im Kessel
     * und nennt seinen Zustand in den Worten der Anlage. spuelt: Er
     * spült gerade, dann läuft in der Zeichnung Wasser. heizt: Er ist
     * in Betrieb. stoerung: Störung oder volle Kondensatwanne. Alles
     * andere - Bereit, Aus, Spülpause, Verriegelt - ist Ruhe.
     *
     * ascheVoll: der Tag, an dem die Aschebox nach der Verbrauchsprognose
     * voll ist. Ist das Leeren schon fällig, sagt das die Warnung.
     *
     * pellets: nur am SH TWIN - ob sein Pelletbrenner arbeitet. Das sagt
     * sein eigener Zustand. Führt die Anlage keinen, zählt, dass er
     * Pellets einschiebt oder der Kessel "Pellet Betrieb" meldet, solange
     * der Pelletbrenner nicht ausgeschaltet ist. "Pellet Betrieb" allein
     * heißt nur, dass kein Holz brennt. Dann steht beim Kessel, was der
     * Pelletbrenner gerade tut, ebenso wenn nur er etwas tut, siehe
     * gesamt. feuer ist das
     * Bild im großen Sichtfenster: bei "Pellet Betrieb" bleibt es dunkel,
     * das Feuer brennt dann nebenan. brennt: einer von beiden heizt.
     * brenner sind die zwei Zeilen dazu, das Stückholz in den Worten der
     * Anlage.
     */
    kessel(teil) {
      const tauscher = wert("brennwert_zustand"), wort = tauscher?.roh || "";
      const brennwert = tauscher ? { zustand: tauscher, spuelt: BRENNWERT_SPUELT.includes(wort), heizt: BRENNWERT_HEIZT.includes(wort), stoerung: BRENNWERT_STOERUNG.includes(wort) } : null;
      const zustand = wert("kessel_zustand");
      const bild = kesselArt(zustand?.roh);
      const mitPellets = zustand?.roh === PELLET_BETRIEB, einschub = wert("twin_einschub");
      const eigener = teil.pelletbrenner ? wert("twin_zustand") : null;
      const ausgeschaltet = stand("twin_schalter")?.state === "off";
      const pellets = Boolean(teil.pelletbrenner) && (eigener ? kesselArt(eigener.roh) === "flamme" : (mitPellets && !ausgeschaltet) || (einschub?.n ?? 0) > 0);
      const artDaneben = eigener ? kesselArt(eigener.roh) : "aus";
      const eigenerGilt = Boolean(eigener) && (mitPellets ? !pellets : bild === "aus" && artDaneben !== "aus");
      const gesamt = eigenerGilt ? { zustand: eigener, bild: artDaneben } : teil.pelletbrenner && mitPellets && !pellets ? { zustand: { ...zustand, text: t.aus }, bild: "aus" } : { zustand, bild };
      const feuer = teil.pelletbrenner && mitPellets ? "aus" : bild;
      /* Am SH TWIN hat jeder Brenner seine eigene Ein/Aus-Taste. Die am Stückholzkessel sagt, ob er starten darf. Brennt er, stellt die Heizung sie von selbst wieder auf Ein. */
      const schalter = [["kessel_schalter", "kessel", teil.pelletbrenner ? "stueckholz" : "kessel"], ["twin_schalter", "schalter", "twin"]]
        .map(([schluessel, aktion, name]) => [stand(schluessel), aktion, name])
        .filter(([taste]) => taste)
        .map(([taste, aktion, name]) => ({ id: taste.entity_id, aktion, an: taste.state === "on", name: t[`${name}_${taste.state === "on" ? "ein" : "aus"}`], abgelehnt: taste.attributes?.nicht_uebernommen === true }));
      const abgelehnt = schalter.find((taste) => taste.abgelehnt);
      const sperre = stand("kessel_sperre");
      const nurEiner = teil.pelletbrenner && sperre?.attributes?.gesperrt?.length === 1 ? sperre.attributes.gesperrt[0] : null;
      const gesperrt = sperre?.state !== "on" ? "" : nurEiner ? `${t.gesperrt}: ${t[`gesperrt_${nurEiner}`]}` : t.gesperrt;
      const plan = wert("aschebox_plan");
      /* Am SH TWIN hat jeder Brenner seine eigene Entaschentaste. */
      const geteilt = Boolean(struktur.entitaeten.kessel_entaschen_stueckholz);
      const entaschen = [["kessel_entaschen_stueckholz", t.entaschen_stueckholz], ["kessel_entaschen", geteilt ? t.entaschen_twin : t.entaschen]]
        .map(([schluessel, name]) => ({ id: struktur.entitaeten[schluessel], name, vorgemerkt: stand(schluessel)?.attributes?.vorgemerkt === true }))
        .filter((taste) => taste.id);
      const asche = wert("aschebox_verbrauch"), schwelle = wert("aschebox_schwelle");
      const ascheFaellig = stand("aschebox_faellig")?.state === "on";
      const voll = stand("aschebox_voll_am"), vollTag = DATUM.test(voll?.state || "") ? new Date(`${voll.state}T12:00:00`) : null;
      return {
        ...gesamt,
        feuer,
        pellets,
        brennt: feuer === "flamme" || pellets,
        bauart: kesselBauart(teil, stand("kessel_bild")?.state),
        pelletteil: Boolean(teil.pelletbrenner),
        hebel: teil.hebel,
        brenner: teil.pelletbrenner ? [
          [t.stueckholzbrenner, zustand ? { id: zustand.id, text: mitPellets ? t.aus : zustand.text } : null, feuer === "flamme"],
          [t.pelletbrenner, eigener || { id: (einschub || zustand)?.id, text: pellets ? t.in_betrieb : t.aus }, pellets],
        ].filter(([, w]) => w) : [],
        temperatur: wert("kessel_temperatur"),
        soll: wert("kessel_soll"),
        zeilen: [[t.kessel_sperre, gesperrt ? { id: sperre.entity_id, text: gesperrt } : null], [t.ruecklauf, wert("ruecklauf_temperatur")], [t.druck, wert("kessel_druck")], [t.o2, wert("restsauerstoff")], [t.behaelter, wert("pellet_tagesbehälter")], [t.brennwert, brennwert ? { ...tauscher, html: brennwert.stoerung ? `<span class="eta-warnzeichen">${ICON.warn}</span> ${e(tauscher.text)}` : "" } : null]].filter(([, w]) => w),
        gesperrt,
        brennwert,
        asche,
        ascheStatus: wert("aschebox_status"),
        ascheAnteil: asche && schwelle && asche.n !== null && schwelle.n ? Math.min(asche.n / schwelle.n, 1) : null,
        schalter,
        schalterHinweis: abgelehnt ? (abgelehnt.aktion === "kessel" && abgelehnt.an && ["flamme", "glut", "zuendung"].includes(feuer) && stueckholz(teil.bauart) ? t.schalter_brennt : t.schalter_abgelehnt) : "",
        entaschen,
        leeren: struktur.entitaeten.aschebox_leeren_um || null,
        abbrechen: struktur.entitaeten.aschebox_plan_abbrechen || null,
        plan: plan && PLAN_LAEUFT.includes(plan.roh) ? plan : null,
        ascheFaellig,
        ascheVoll: vollTag && !ascheFaellig ? { id: voll.entity_id, text: vollTag.toLocaleDateString(hass.locale?.language || "de", { day: "numeric", month: "long", ...(vollTag - Date.now() > 300 * 864e5 ? { year: "numeric" } : {}) }) } : null,
      };
    },
    puffer(teil) {
      const anfang = `${teil.id}_fuehler_`;
      const fuehler = Object.keys(struktur.entitaeten)
        .filter((schluessel) => schluessel.startsWith(anfang) && /^\d+$/.test(schluessel.slice(anfang.length)))
        .sort((a, b) => Number(a.slice(anfang.length)) - Number(b.slice(anfang.length)))
        .map(wert);
      const zustand = wert(`${teil.id}_zustand`);
      const kombi = wert(`${teil.id}_warmwasser`), kombiZustand = wert(`${teil.id}_warmwasser_zustand`);
      return {
        fuehler: fuehler.filter(Boolean),
        silber: stand(`${teil.id}_bild`)?.state === "silber",
        ladung: wert(`${teil.id}_ladezustand`),
        ladepumpe: wert(`${teil.id}_ladepumpe`),
        zustand,
        laedt: PUFFER_LAEDT.includes(zustand?.roh),
        kombi: kombi ? { temperatur: kombi, zustand: kombiZustand, laedt: WARMWASSER_LAEDT.includes(kombiZustand?.roh) } : null,
      };
    },
    warmwasser(teil) {
      const fwm = teil.bauart === "fwm";
      const zirkulation = wert(`${teil.id}_zirkulationspumpe`), zustand = wert(`${teil.id}_zustand`);
      const ladepumpe = wert(`${teil.id}_ladepumpe`), pufferpumpe = wert(`${teil.id}_pufferpumpe`);
      const durchfluss = wert(`${teil.id}_durchfluss`), drehzahl = wert(`${teil.id}_pufferpumpe_drehzahl`);
      const gemessen = [drehzahl, durchfluss].find((w) => w && w.n !== null);
      const zirkuliert = an(zirkulation);
      const fliesst = fwm && (gemessen ? gemessen.n > FLUSS_AB : pufferpumpe ? an(pufferpumpe) : zirkuliert);
      return {
        bauart: teil.bauart,
        temperatur: wert(`${teil.id}_warmwasser`),
        zustand,
        zirkulation,
        zirkuliert,
        ladepumpe,
        durchfluss,
        laedt: !fwm && (ladepumpe ? an(ladepumpe) : WARMWASSER_LAEDT.includes(zustand?.roh)),
        fliesst,
        zapft: Boolean(gemessen || pufferpumpe) && fliesst && !zirkuliert,
      };
    },
    heizkreis(teil) {
      const praefix = teil.nummer === 1 ? "heizkreis" : `heizkreis${teil.nummer}`;
      const anforderung = wert(`${praefix}_anforderung`);
      const modus = stand(`${praefix}_betriebsart`);
      const thermostat = stand(`${praefix}_thermostat`);
      const raumSoll = thermostat?.attributes?.temperature;
      return {
        boden: stand(`${praefix}_bild`)?.state === "fussboden" || fussboden.includes(teil.id),
        vorlauf: wert(`${praefix}_vorlauf`),
        anforderung,
        heizt: an(anforderung),
        raum: [wert(`${praefix}_raum`)].find((w) => w && w.roh !== "") || null,
        raumSoll: typeof raumSoll === "number" ? `${raumSoll.toLocaleString(hass.locale?.language || "de", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} °C` : null,
        programm: wert(`${praefix}_zeitprogramm`),
        modus: modus && modus.state !== "unavailable" && modus.state !== "unknown"
          ? { id: modus.entity_id, wert: modus.state, auswahl: Array.isArray(modus.attributes?.options) ? modus.attributes.options : null }
          : null,
        thermostat: thermostat?.entity_id || null,
        soll: typeof raumSoll === "number"
          ? { wert: raumSoll, min: thermostat.attributes.min_temp ?? 10, max: thermostat.attributes.max_temp ?? 30, schritt: thermostat.attributes.target_temp_step || 0.5 }
          : null,
      };
    },
    lager() {
      const vorrat = wert("lager_vorrat"), maximum = wert("lager_maximum"), warnung = wert("lager_warngrenze");
      const fuellstand = wert("lager_fuellstand"), zustand = wert("lager_zustand");
      const eingetragen = stand("pellet_preis")?.attributes?.lieferungen;
      /* Hat nie jemand eine Lieferung eingetragen, zählt die Heizung unter null weiter. */
      const falsch = (vorrat?.n ?? 0) < 0, niedrig = falsch || stand("lager_niedrig")?.state === "on";
      const anteil = fuellstand && fuellstand.n !== null ? fuellstand.n / 100 : vorrat && maximum && vorrat.n !== null && maximum.n ? vorrat.n / maximum.n : null;
      return {
        vorrat,
        maximum,
        warnung,
        anteil: anteil === null ? null : Math.max(0, Math.min(anteil, 1)),
        fuellung: anteil ?? (vorrat?.n > 0 ? FUELLUNG_UNBEKANNT : 0),
        warnAnteil: warnung && maximum && warnung.n !== null && maximum.n ? Math.min(warnung.n / maximum.n, 1) : null,
        zustand,
        foerdert: zustand?.roh === LAGER_FOERDERT,
        reichtBis: falsch ? null : wert("lager_reicht_bis"),
        bestellenBis: falsch ? null : wert("lager_bestellen_bis"),
        heute: wert("pellet_verbrauch_heute") || wert("hackgut_volumen_heute"),
        niedrig,
        mangel: falsch ? t.vorrat_eintragen : niedrig ? t.vorrat_niedrig : "",
        stellen: wert("lager_maximum_stellen"),
        vorratStellen: wert("lager_vorrat_stellen"),
        preis: wert("pellet_preis"),
        lieferungen: (Array.isArray(eingetragen) ? eingetragen : [])
          .filter((l) => DATUM.test(l?.datum || "") && Number(l.menge) > 0)
          .map((l) => ({ datum: l.datum, menge: Number(l.menge), preis: Number(l.preis) > 0 ? Number(l.preis) : null }))
          .reverse()
          .sort((a, b) => a.datum.localeCompare(b.datum)),
      };
    },
    /**
     * Das Hackgutlager zeigt, ob der Kessel gerade Hackgut holt, und den
     * Verbrauch von heute, einen Richtwert der Heizung. Bei der Austragung
     * steht ihre Anforderung in Prozent, sonst ihr Zustand in den Worten
     * der Heizung, ebenso beim Stoker. Beide laufen immer nur kurz,
     * deshalb kommt "in_betrieb" von der Integration. Mit "Austragung in
     * Echtzeit" bewegt sich das Bild nur, solange sie wirklich läuft.
     */
    hackgutlager() {
      const austragung = wert("hackgut_anforderung") || wert("hackgut_austragung"), stoker = wert("hackgut_stoker");
      const angaben = ["hackgut_anforderung", "hackgut_austragung", "hackgut_stoker"].map((key) => stand(key)?.attributes || {});
      const aktiv = angaben.some((a) => a.in_betrieb === true), echtzeit = angaben.some((a) => "laeuft" in a);
      return { austragung, stoker, aktiv, foerdert: echtzeit ? angaben.some((a) => a.laeuft === true) : aktiv, heute: wert("pellet_verbrauch_heute") || wert("hackgut_volumen_heute") };
    },
    /**
     * Ob die Solaranlage liefert, sagt ihre Kollektorpumpe. Ohne sie
     * zählt die Leistung, die es nur mit Wärmemengenmessung gibt, und
     * ohne beide der Zustand, siehe SOLAR_LIEFERT. haupt ist der große
     * Wert: die Leistung, ohne Wärmemengenmessung die Kollektortemperatur.
     * neben steht in Anlagenbild und Kompaktansicht darunter: mit Leistung
     * Kollektor und Ertrag wie beim PV-Heizmodul, ohne sie der Zustand in
     * den Worten der Anlage wie bei der Fremdwärme. Eine Leistung, die
     * nichts meldet, während der Kollektor einen Wert hat, zählt nicht.
     * Die Pumpe selbst hat keine Zeile in der Kachel: Wer sie sehen will,
     * wählt sie über das Zahnrad als eigenen Wert.
     */
    /**
     * Die Solaranlage. Mit zwei Kollektorfeldern nennt sie beide
     * Temperaturen. felder: welche Hälfte der Zeichnung dunkel bleibt, weil
     * das Ventil dieses Felds zu ist. Die Pumpe ist gemeinsam.
     */
    solar() {
      const pumpe = wert("solar_pumpe"), zustand = wert("solar_zustand");
      const kollektor = wert("solar_kollektor"), kollektor2 = wert("solar_kollektor_2"), heute = wert("solar_ertrag_heute");
      const stumm = (w) => !w || w.roh === "";
      const zu = (w) => !stumm(w) && (!an(w) || w.roh === VERRIEGELT);
      const erster = kollektor2 ? `${t.kollektor} 1` : t.kollektor, zweiter = `${t.kollektor} 2`;
      const leistung = [wert("solar_leistung")].find((w) => w && (!stumm(w) || stumm(kollektor))) || null;
      return {
        leistung,
        pumpe,
        zustand,
        kollektor,
        kollektor2,
        erster,
        zweiter,
        felder: [1, 2].map((feld) => (zu(wert(`solar_ventil_${feld}`)) ? `data-zu${feld}` : "")).join(" "),
        haupt: leistung || kollektor,
        aktiv: pumpe ? an(pumpe) : leistung ? ueber(leistung) : SOLAR_LIEFERT.includes(zustand?.roh),
        stoerung: zustand?.roh === SOLAR_STOERUNG,
        heute,
        neben: [
          !leistung && zustand ? zustand.text : "",
          leistung && kollektor ? (kollektor2 ? `${t.kollektoren} ${kollektor.zahl} / ${kollektor2.text}` : `${t.kollektor} ${kollektor.text}`) : "",
          !leistung && kollektor2 ? `${zweiter} ${kollektor2.text}` : "",
          heute ? `${t.heute} ${heute.text}` : "",
        ].filter(Boolean).join(" · "),
      };
    },
    pvm() {
      const leistung = wert("pvm_heizstab");
      return { leistung, aktiv: ueber(leistung), zustand: wert("pvm_zustand"), oben: wert("pvm_temperatur_oben"), heute: wert("pvm_ertrag_heute") };
    },
    /**
     * Der Partikelabscheider: je Netzteil, dessen Sensoren es gibt, eine
     * Elektrode mit Hochspannung, Strom und Leistung. bauform: kurz oder
     * lang - wie am Gerät gewählt, sonst wie die Integration den Kessel
     * einordnet (lang am Hackgutkessel), siehe abscheiderBild. glut sagt von 0 bis
     * 1, wie stark ihre Spitzen leuchten: die Leistung gemessen an ihrem
     * Maximum, ohne Maximum an ihrem Soll - beide stehen als Attribute
     * am Sensor der Leistung. Fehlt beides, genügt es, dass Leistung
     * fließt. zustand: wie die Anlage den Zustand nennt, als Attribut
     * am Sensor der Leistung - die Karte zeigt ihn als Schildchen. Rot
     * wird es nur, wenn die Anlage selbst "Störung" meldet: Verriegelt
     * ist ein Abscheider oft, dann leuchtet nur nichts. Nennt die Anlage
     * keinen Zustand, steht "In Betrieb" oder "Aus".
     * Bricht bei einem Überschlag die Leistung kurz ein, wird der Schein
     * eben kurz schwächer.
     */
    partikelabscheider(teil) {
      const wahl = stand("partikelabscheider_bild")?.state;
      let zustand = "";
      const netzteile = NETZTEILE.map(([anhang, zusatz]) => {
        const spannung = wert(`partikelabscheider${anhang}_spannung`), strom = wert(`partikelabscheider${anhang}_strom`), leistung = wert(`partikelabscheider${anhang}_leistung`);
        if (!spannung && !strom && !leistung) return null;
        const beiwerte = stand(`partikelabscheider${anhang}_leistung`)?.attributes || {};
        if (typeof beiwerte.zustand === "string" && beiwerte.zustand && !zustand) zustand = beiwerte.zustand;
        const grenze = [beiwerte.maximum, beiwerte.soll].map(Number).find((zahl) => zahl > 0) || null;
        const watt = leistung && leistung.n !== null ? leistung.n : null;
        const an = watt !== null ? watt > 0 : Boolean(spannung) && spannung.n !== null && spannung.n > 0;
        const glut = !an ? 0 : watt !== null && grenze ? Math.min(1, Math.max(0.15, watt / grenze)) : 0.7;
        return { name: `${t.netzteil}${zusatz === null ? ` ${t.rechts}` : zusatz || " 1"}`, spannung, strom, leistung, glut };
      }).filter(Boolean);
      return { netzteile, bauform: wahl === "lang" || wahl === "kurz" ? wahl : teil.bauform === "lang" ? "lang" : "kurz", aktiv: netzteile.some((netzteil) => netzteil.glut > 0), zustand, stoerung: zustand === PARTIKEL_STOERUNG, spannung: netzteile[0]?.spannung || null, strom: netzteile[0]?.strom || null };
    },
    /**
     * Ein zweiter Wärmeerzeuger an der ETA-Regelung. status: sein Zustand in
     * den Worten der Heizung, ohne ihn die eigenen. ungemessen: Die Heizung
     * kennt die Temperatur eines fremden Kessels nicht. Dann steht an ihrer
     * Stelle der Zustand, in der Kachel die Anforderung.
     */
    brenner() {
      const anforderung = wert("brenner_anforderung"), zustand = wert("brenner_zustand"), temperatur = wert("brenner_temperatur");
      const aktiv = BRENNER_LAEUFT.includes(zustand?.roh) || (an(anforderung) && !BRENNER_STEHT.includes(zustand?.roh));
      const ungemessen = Boolean(zustand) && !temperatur?.roh;
      return {
        anforderung,
        zustand,
        aktiv,
        status: zustand?.text || (aktiv ? t.heizt : t.aus),
        stoerung: zustand?.roh === ZUSTAND_STOERUNG,
        temperatur,
        ungemessen,
        neben: zustand && !ungemessen ? zustand.text : anforderung ? `${t.anforderung} ${anforderung.text}` : "",
        leistung: wert("brenner_leistung_soll"),
        erzeuger: erzeuger("brenner"),
      };
    },
    fremdwaerme() {
      const zustand = wert("fremdwaerme_zustand"), ladepumpe = wert("fremdwaerme_ladepumpe");
      const heizt = FREMDWAERME_HEIZT.includes(zustand?.roh);
      return {
        zustand,
        ladepumpe,
        heizt,
        aktiv: heizt || an(ladepumpe),
        stoerung: zustand?.roh === FREMDWAERME_STOERUNG,
        temperatur: wert("fremdwaerme_temperatur"),
        speicher: wert("fremdwaerme_speicher"),
        erzeuger: erzeuger("fremdwaerme"),
      };
    },
    /**
     * Der Fremderzeuger hängt nicht an der Anlage. Ob er heizt, bewertet
     * die Integration - aus einer Entität, einem Temperaturfühler oder
     * beidem - und meldet es über "Fremderzeuger heizt". Ob er den Kessel
     * gerade sperrt, sagt der Schalter "Kessel sperren". Eine gewählte
     * Entität zeigt die Karte nur an; den Ein/Aus-Schalter gibt es nur,
     * wo die Integration ihn selbst mitbringt, also allein mit Fühler.
     * stellen: die Sperrtemperatur, soweit sie sich stellen lässt - nur
     * mit Fühler.
     */
    fremderzeuger(teil) {
      const melder = stand("fremderzeuger_heizt");
      const quelle = teil.entitaet ? hass.states[teil.entitaet] : undefined;
      const schalter = stand("fremderzeuger_schalter");
      const temperatur = teil.fuehler ? wertAus(hass.states[teil.fuehler]) : null;
      const schwelle = temperatur ? stand("fremderzeuger_schwelle") : undefined;
      const grenze = schwelle && schwelle.state !== "" && !Number.isNaN(Number(schwelle.state)) ? Number(schwelle.state) : null;
      const fehlt = !melder || melder.state === "unavailable" || melder.state === "unknown";
      const heizt = melder?.state === "on";
      const waermtAuf = !heizt && !fehlt && Boolean(temperatur) && quelle?.state === "on";
      const sperre = (teil.sperrt || []).includes("kessel") ? stand("kessel_sperre") : undefined;
      return {
        melder: melder ? { id: melder.entity_id } : null,
        heizt,
        aktiv: heizt,
        brennt: heizt || waermtAuf,
        temperatur,
        stellen: grenze === null
          ? null
          : { id: schwelle.entity_id, wert: grenze, min: schwelle.attributes.min ?? 0, max: schwelle.attributes.max ?? 100, schritt: schwelle.attributes.step || 1, einheit: schwelle.attributes.unit_of_measurement || "°C" },
        quelle: quelle ? { id: quelle.entity_id, text: quelle.state === "on" ? t.ein : quelle.state === "off" ? t.aus : t.unbekannt } : null,
        schalter: schalter ? { id: schalter.entity_id, an: schalter.state === "on" } : null,
        zustand: { id: melder?.entity_id, text: fehlt ? t.unbekannt : heizt ? t.heizt : waermtAuf ? t.heizt_an : t.aus },
        sperre: sperre ? { id: sperre.entity_id, text: sperre.state === "on" ? t.gesperrt : sperre.state === "off" ? t.frei : t.unbekannt, an: sperre.state === "on" } : null,
        erzeuger: erzeuger("fremderzeuger"),
      };
    },
    fernleitung(teil) {
      const pumpe = wert(`${teil.id}_pumpe`), zustand = wert(`${teil.id}_zustand`), pumpt = an(pumpe);
      return { pumpe, pumpt, zustand, stoerung: zustand?.roh === ZUSTAND_STOERUNG, status: zustand?.text || (pumpt ? t.in_betrieb : t.aus) };
    },
    /**
     * Eine externe Anforderung. Es gibt sie in mehreren Arten, deshalb kann
     * jeder dieser Werte fehlen. fordert: Der Kontakt ist geschlossen, oder
     * das Gerät verlangt eine Temperatur oder Leistung; nur dann steht sie
     * als angefordert da. Hat der Block keine Pumpe, fließt die Wärme,
     * solange er etwas anfordert.
     */
    externe_anforderung(teil) {
      const lies = (was) => wert(`${teil.id}_${was}`);
      const pumpe = lies("pumpe"), zustand = lies("zustand"), anforderung = lies("angefordert");
      const angefordert = [lies("temperatur"), lies("leistung")].find((w) => (w?.n ?? 0) > 0) || null;
      const fordert = Boolean(angefordert) || JA.includes(anforderung?.roh);
      const schalter = stand(`${teil.id}_schalter`);
      return { schalter: schalter ? { id: schalter.entity_id, an: schalter.state === "on" } : null, pumpe, zustand, anforderung, fordert, pumpt: pumpe ? an(pumpe) : fordert, angefordert, stoerung: zustand?.roh === ZUSTAND_STOERUNG, status: zustand?.text || (fordert ? t.in_betrieb : t.aus) };
    },
  };

  const stoerung = stand("stoerung");
  const gemeldet = (liste) => (Array.isArray(liste) ? liste : []).map((f) => ({ block: f?.funktionsblock || "", text: f?.meldung || "" }));
  const meldungen = gemeldet(stoerung?.attributes?.fehler);
  const gleich = (name) => String(name || "").trim().toLowerCase();
  const quittiert = gemeldet(stoerung?.attributes?.quittiert);
  const vom = (teil, liste) => {
    const bloecke = (teil.bloecke || [teil.block]).map(gleich).filter(Boolean);
    return liste.filter((m) => bloecke.includes(gleich(m.block)));
  };
  const meldungenVon = (teil) => (stoerung?.state === "on" ? vom(teil, meldungen) : []);
  const teile = struktur.teile.filter((teil) => lesen[teil.art]).map((teil) => ({ ...teil, name: teilName(teil, struktur.teile, t), meldungen: meldungenVon(teil), ...lesen[teil.art](teil) }));
  for (const teil of teile) if (teil.stoerung && !teil.meldungen.length && vom(teil, quittiert).length) teil.stoerung = false;
  for (const teil of teile) teil.zulauf = ankunft(teil, teile);
  const animationen = stand("animationen");
  const verbindung = stand("verbindung");
  return {
    teile,
    schreiben: true,
    aussen: wert("aussentemperatur"),
    stoerung: stoerung?.state === "on",
    meldungen,
    quittiert,
    quittierbar: Array.isArray(stoerung?.attributes?.quittiert),
    hinweise: [...new Set(gemeldet(stoerung?.attributes?.hinweise).map((h) => h.text).filter(Boolean))],
    fehler: struktur.entitaeten.aktive_fehler || struktur.entitaeten.stoerung || null,
    ruhe: animationen?.state === "off",
    getrennt: verbindung?.state === "off" ? { id: verbindung.entity_id, seit: verbindung.last_changed } : null,
  };
}

class EtaUebersichtKarte extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML = `<style>${STIL}</style>${vorrat()}<div class="eta"></div><dialog class="eta-dialog" aria-labelledby="eta-fenstertitel"><div class="eta-dialog-kopf"><b id="eta-fenstertitel"></b><button type="button" class="eta-rund" data-aktion="dialog-zu">${ICON.zu}</button></div><div class="eta-dialog-inhalt"></div></dialog>`;
    this._wurzel = this.shadowRoot.querySelector(".eta");
    this._dialog = this.shadowRoot.querySelector(".eta-dialog");
    this._zeitKarte = null;
    this._fensterOffen = false;
    this._druckDaneben = false;
    this._zurueck = () => this._zeitenSchliessen(true);
    this._neuFragen = (ereignis) => {
      if (ereignis.detail === this) return;
      this._gefragt = 0;
      this._fragen();
    };
    this._dialog.addEventListener("close", () => this._zeitenSchliessen());
    this._dialog.addEventListener("pointerdown", (ereignis) => {
      this._druckDaneben = ereignis.target === this._dialog;
    });
    this._dialog.addEventListener("click", (ereignis) => {
      if (ereignis.target === this._dialog && this._druckDaneben) this._zeitenSchliessen();
    });
    this._konfig = {};
    this._anlagen = null;
    this._struktur = null;
    this._fehler = false;
    this._gefragt = 0;
    this._fragt = false;
    this._staende = {};
    this._gezeichnet = "";
    this._frage = null;
    this._offen = null;
    this._wunsch = {};
    this._sollTakt = {};
    this._kanten = [];
    this._bedarf = "";
    this._rohre = "";
    this._ruhigBis = 0;
    this._beobachter = new ResizeObserver(() => this._leitungen(true));
    this.shadowRoot.addEventListener("click", (ereignis) => this._klick(ereignis));
    this.shadowRoot.addEventListener("keydown", (ereignis) => {
      if ((ereignis.key === "Enter" || ereignis.key === " ") && ereignis.target.matches?.("[data-info]:not(button), [data-aktion]:not(button)")) {
        ereignis.preventDefault();
        this._klick(ereignis);
      }
    });
  }

  static getStubConfig() {
    return { ansicht: "kacheln" };
  }

  /**
   * Die Einstellungen der Karte. Die Anlage steht nur zur Wahl, wenn es
   * mehrere gibt. Die Reihenfolge der Teile lässt sich ziehen, siehe
   * _geordnet. Welches Bild ein Teil zeigt, steht nicht hier, sondern
   * am Gerät unter Konfiguration - das gilt für alle Karten. Ebenso
   * die eigenen Werte je Teil: Die wählt man über das Zahnrad an der
   * Karte, siehe _eigeneFenster - dort auch je Wert, ob er immer
   * dasteht oder erst beim Antippen. Hier steht nur, ob das Anlagenbild
   * sich daran hält oder alle erst zeigt, wenn man das Teil antippt.
   * "Nur ansehen" gilt dagegen nur für diese eine Karte, siehe
   * _nurAnsehen.
   */
  static async getConfigForm() {
    const t = TEXTE[sprache(document.documentElement.lang)];
    let anlagen = [];
    try {
      const antwort = await document.querySelector("home-assistant")?.hass?.callWS({ type: "eta_heating_ws/uebersicht" });
      anlagen = antwort?.anlagen || [];
    } catch (fehler) {
      anlagen = [];
    }
    const auswahl = (name, optionen) => ({ name, selector: { select: { mode: "dropdown", options: optionen } } });
    const teile = [...new Map(anlagen.flatMap((a) => a.teile.map((teil) => [teil.id, { value: teil.id, label: teilName(teil, a.teile, t) }]))).values()];
    return {
      schema: [
        { name: "titel", selector: { text: {} } },
        auswahl("ansicht", ANSICHTEN.map((wert) => ({ value: wert, label: t[`ansicht_${wert}`] }))),
        ...(anlagen.length > 1 ? [auswahl("anlage", anlagen.map((a) => ({ value: a.eintrag, label: a.titel })))] : []),
        ...(teile.length > 1 ? [{ name: "reihenfolge", selector: { select: { multiple: true, reorder: true, options: teile } } }] : []),
        auswahl("eigene_im_bild", ["antippen", "immer"].map((wert) => ({ value: wert, label: t[`eigene_${wert}`] }))),
        { name: "nur_ansehen", selector: { boolean: {} } },
      ],
      computeLabel: (feld) => t[`feld_${feld.name}`],
      computeHelper: (feld) => t[`hilfe_${feld.name}`],
    };
  }

  setConfig(konfig) {
    this._konfig = konfig || {};
    this._waehlen();
    this._staende = {};
    this._zeichnen();
  }

  set hass(hass) {
    const sprache_ = hass?.locale?.language || hass?.language;
    if (sprache_ !== this._sprache) this._neuZeichnen = true;
    this._sprache = sprache_;
    this._hass = hass;
    this.toggleAttribute("dunkel", Boolean(hass?.themes?.darkMode));
    if (this._zeitKarte) this._zeitKarte.hass = hass;
    this._anhoeren();
    this._fragen();
    this._zeichnen();
  }

  /**
   * Füllt die Karte eine ganze Ansicht ("Panel"), bekommt sie einen Rand -
   * Home Assistant lässt dort keinen.
   */
  set layout(layout) {
    this.toggleAttribute("vollbild", layout === "panel");
  }

  set isPanel(vollbild) {
    this.toggleAttribute("vollbild", Boolean(vollbild));
  }

  connectedCallback() {
    this._beobachter.observe(this._wurzel);
    window.addEventListener(EIGENE_GEAENDERT, this._neuFragen);
    this._anhoeren();
  }

  /**
   * Bittet die Integration um Bescheid, sobald sich ihre Einrichtung
   * ändert, etwa nach dem Speichern unter Konfigurieren - die Karte fragt
   * dann gleich neu, siehe uebersicht._ws_aenderungen. Nach einer
   * unterbrochenen Verbindung meldet Home Assistant die Karte von selbst
   * wieder an. Kennt die laufende Integration den Befehl nicht, bleibt es
   * bei der Nachfrage alle paar Minuten, siehe _fragen.
   */
  _anhoeren() {
    const verbindung = this._hass?.connection;
    if (this._abmelden || !this.isConnected || !verbindung?.subscribeMessage) return;
    const anmeldung = verbindung.subscribeMessage(() => this._neuFragen({}), { type: "eta_heating_ws/aenderungen" });
    this._abmelden = () => anmeldung.then((beenden) => beenden()).catch(() => {});
    anmeldung.catch(() => {});
  }

  /** Ein Raum Soll, das noch auf seine Pause wartet, geht vorher noch an die Anlage. */
  disconnectedCallback() {
    window.removeEventListener(EIGENE_GEAENDERT, this._neuFragen);
    this._abmelden?.();
    this._abmelden = null;
    this._beobachter.disconnect();
    this._zeitenSchliessen();
    Object.keys(this._sollTakt).forEach((ziel) => this._sollSenden(ziel));
    this._wunsch = {};
  }

  getCardSize() {
    return this._ansicht === "kompakt" ? 8 : 10;
  }

  /**
   * In einem Dashboard vom Typ "Abschnitte" teilt sich jeder Abschnitt in
   * zwölf Spalten. "Kompakt" nimmt die ganze Breite eines Abschnitts,
   * die anderen Ansichten die ganze Zeile. Schmaler lässt sich die Karte
   * dort nicht ziehen: Mit dem halben Abschnitt, rund 170 bis 230 px,
   * brächen Namen und Werte mitten im Wort um.
   */
  getGridOptions() {
    return this._ansicht === "kompakt" ? { columns: 12, min_columns: 12 } : { columns: "full", min_columns: 12 };
  }

  get _ansicht() {
    return ANSICHTEN.includes(this._konfig.ansicht) ? this._konfig.ansicht : "kacheln";
  }

  get _t() {
    return TEXTE[sprache(this._hass?.locale?.language || this._hass?.language)];
  }

  /**
   * Fragt die Integration nach der Anlage - beim ersten Mal, danach alle
   * paar Minuten, falls sich die Einrichtung geändert hat. Bald noch
   * einmal, solange keine Anlage da ist - nach einem Neustart lädt die
   * Integration erst nach der Oberfläche -, ohne Antwort und wenn eine
   * der genannten Entitäten fehlt: Dann wurde die Anlage gerade neu
   * eingerichtet. Ebenso, solange die Integration die Zeitprogramme
   * noch prüft - das tut sie nach dem Start im Hintergrund, und erst
   * danach steht fest, wo der Knopf für die Zeiten hingehört.
   */
  async _fragen() {
    const steht = this._struktur && !this._struktur.leer && !this._struktur.fehlt && !this._veraltet && !this._fehler && this._struktur.zeitprogramme_bereit !== false;
    const abstand = steht ? NEU_FRAGEN_NACH : NOCHMAL_NACH;
    if (this._fragt || !this._hass?.callWS || (this._gefragt && Date.now() - this._gefragt < abstand)) return;
    this._fragt = true;
    this._gefragt = Date.now();
    try {
      const antwort = await this._hass.callWS({ type: "eta_heating_ws/uebersicht" });
      this._anlagen = Array.isArray(antwort?.anlagen) ? antwort.anlagen : [];
      this._wartend = Array.isArray(antwort?.wartend) ? antwort.wartend : [];
      this._fehler = false;
      this._waehlen();
    } catch (fehler) {
      this._fehler = true;
    }
    this._fragt = false;
    this._staende = {};
    this._zeichnen();
  }

  /**
   * Sucht aus der Antwort die Anlage dieser Karte. Nennt die Karte eine
   * Anlage, die nicht geladen ist, zeigt sie keine andere - sonst stünden
   * die Tasten einer fremden Anlage da. Nur wenn es überhaupt bloß eine
   * gibt, ist sie gemeint: Dann wurde sie neu eingerichtet und hat eine
   * neue Kennung. Wartet die gemeinte Anlage noch auf die Heizung, sagt
   * die Karte das, siehe uebersicht._ws_uebersicht.
   */
  _waehlen() {
    const anlagen = this._anlagen;
    if (!anlagen) return;
    const gewaehlt = this._konfig.anlage;
    const vorher = this._struktur?.eintrag;
    const wartet = (this._wartend || []).some((a) => !gewaehlt || a.eintrag === gewaehlt);
    this._struktur = !anlagen.length
      ? { leer: true, wartet }
      : anlagen.find((a) => a.eintrag === gewaehlt) || (gewaehlt && (anlagen.length > 1 || wartet) ? { fehlt: true, wartet } : anlagen[0]);
    if (this._struktur.eintrag !== vorher) {
      this._offen = null;
      this._frage = null;
    }
  }

  /**
   * Zeichnet nur, wenn sich eine der Entitäten der Anlage geändert hat -
   * oder die Entität oder der Fühler eines Fremderzeugers, die nicht zur
   * Integration gehören, oder ein Wert, den der Nutzer zu einem Teil
   * gewählt hat.
   */
  _zeichnen() {
    if (!this._hass) return;
    const struktur = this._struktur;
    if (struktur?.entitaeten) {
      const eigene = Object.values(struktur.entitaeten);
      const ids = [...eigene, ...(struktur.teile || []).flatMap((teil) => [teil.entitaet, teil.fuehler]).filter(Boolean), ...this._gewaehlteIds()];
      this._veraltet = eigene.some((id) => !(id in this._hass.states));
      const neu = ids.some((id) => this._hass.states[id] !== this._staende[id]) || !Object.keys(this._staende).length;
      if (!neu && !this._neuZeichnen) return;
      this._staende = Object.fromEntries(ids.map((id) => [id, this._hass.states[id]]));
      this._staende[""] = true;
    }
    this._neuZeichnen = false;
    const html = this._html();
    if (html === this._gezeichnet) return;
    this._gezeichnet = html;
    const vorlage = document.createElement("template");
    vorlage.innerHTML = html;
    angleichen(this._wurzel, vorlage.content.firstElementChild);
    this._leitungen(false);
  }

  /**
   * Die Entitäten, die bei einem Teil zusätzlich stehen. Gilt, was über
   * das Zahnrad gewählt und in der Integration gespeichert ist - auch
   * eine leere Auswahl. Nur wo dort zu einem Teil nichts steht, gilt
   * noch, was eine Karte aus der Zeit der Betas in ihren eigenen
   * Einstellungen trägt.
   */
  _eigeneIds(teilId) {
    const gespeichert = this._struktur?.eigene?.[teilId];
    const ids = Array.isArray(gespeichert) ? gespeichert : this._konfig[eigeneFeld(teilId)];
    return Array.isArray(ids) ? ids.slice(0, EIGENE_HOECHSTENS) : [];
  }

  /**
   * Welche eigenen Werte eines Teils erst erscheinen, wenn jemand das
   * Teil antippt. Das wählt man je Wert hinter dem Zahnrad, gespeichert
   * in der Integration; alle übrigen stehen immer da. So bleibt eine
   * Kachel schlank und der Wert trotzdem einen Tipp entfernt. Im
   * Anlagenbild gilt das nur, wenn die Karte dort überhaupt eigene
   * Werte fest zeigt, siehe _bild.
   */
  _eigeneAntippen(teilId) {
    const zurueck = this._struktur?.eigene_antippen?.[teilId];
    return Array.isArray(zurueck) ? zurueck : [];
  }

  /** Die eigenen Werte eines Teils, die beim Antippen als Kurve erscheinen, siehe _verlauf. */
  _eigeneKurve(teilId) {
    const kurve = this._struktur?.eigene_kurve?.[teilId];
    return Array.isArray(kurve) ? kurve : [];
  }

  /**
   * Die Kurve eines eigenen Werts. Den Verlauf der letzten 24 Stunden
   * holt die Karte bei Home Assistant, erst wenn sie ihn zeigt, und
   * höchstens alle VERLAUF_NEU_NACH; bis er da ist, steht nur der Wert.
   * Kommt er an, zeichnet sie neu.
   */
  _verlauf(id) {
    this._verlaeufe ||= {};
    const bekannt = this._verlaeufe[id];
    if (!bekannt || (Date.now() - bekannt.geholt > VERLAUF_NEU_NACH && !bekannt.laeuft)) this._verlaufHolen(id);
    return verlaufBild(bekannt?.punkte, this._t);
  }

  async _verlaufHolen(id) {
    const alt = this._verlaeufe[id];
    this._verlaeufe[id] = { punkte: alt?.punkte || null, geholt: Date.now(), laeuft: true };
    let punkte = alt?.punkte || null;
    try {
      const antwort = await this._hass.callWS({
        type: "history/history_during_period",
        start_time: new Date(Date.now() - VERLAUF_DAUER).toISOString(),
        entity_ids: [id],
        minimal_response: true,
        no_attributes: true,
        significant_changes_only: false,
      });
      punkte = (antwort?.[id] || [])
        .map((eintrag) => [((eintrag.lu ?? eintrag.lc ?? 0) * 1000) || Date.parse(eintrag.last_updated || eintrag.last_changed || ""), Number(eintrag.s ?? eintrag.state)])
        .filter(([zeit, n]) => Number.isFinite(zeit) && Number.isFinite(n));
    } catch (fehler) {
      punkte = alt?.punkte || null;
    }
    this._verlaeufe[id] = { punkte, geholt: Date.now(), laeuft: false };
    this._neuZeichnen = true;
    this._zeichnen();
  }

  /** Die Merkmale eines Elements, das auf- und zuklappt, was ein Teil erst beim Antippen zeigt. */
  _aufklappen(teil) {
    return `data-aktion="aufklappen" data-teil="${e(teil.id)}" tabindex="0" role="button" aria-expanded="${this._offen === teil.id}"`;
  }

  /** Die Entitäten, die der Nutzer zu den Teilen gewählt hat. */
  _gewaehlteIds() {
    return (this._struktur?.teile || []).flatMap((teil) => this._eigeneIds(teil.id));
  }

  _html() {
    const t = this._t;
    if (!this._struktur) return `<div class="eta"><div class="eta-meldung">${e(this._fehler ? t.keine_antwort : t.laedt)}</div></div>`;
    if (!this._struktur.entitaeten) return `<div class="eta"><div class="eta-meldung">${e(this._struktur.wartet ? t.anlage_wartet : this._struktur.fehlt ? t.anlage_fehlt : t.keine_anlage)}</div></div>`;
    const fussboden = Array.isArray(this._konfig.fussboden) ? this._konfig.fussboden : [];
    const anlage = this._geordnet(anlageLesen(this._hass, this._struktur, t, fussboden));
    this._getrennt = Boolean(anlage.getrennt);
    if (anlage.getrennt) anlage.schreiben = false;
    if (this._nurAnsehen) {
      anlage.schreiben = false;
      for (const teil of anlage.teile) if (teil.art === "fremderzeuger") Object.assign(teil, { stellen: null, schalter: null });
    }
    for (const teil of anlage.teile) teil.eigene = eigeneWerte(this._hass, this._eigeneIds(teil.id), teil, this._eigeneAntippen(teil.id), this._eigeneKurve(teil.id));
    const inhalt = this._ansicht === "anlagenbild" ? this._bild(anlage) : this._ansicht === "kompakt" ? this._kompakt(anlage) : this._kacheln(anlage);
    return `<div class="eta" ${anlage.ruhe || anlage.getrennt ? "data-ruhe" : ""} ${anlage.getrennt ? "data-getrennt" : ""}>${inhalt}${this._meldeHinweis()}</div>`;
  }

  /**
   * Stellt die Teile in die Reihenfolge aus den Einstellungen der Karte:
   * erst die dort genannten, dann die übrigen wie gewohnt. So stehen die
   * Kacheln und die Zeilen der Kompaktansicht. Im Anlagenbild bestimmen
   * die Verbindungen die Spalten; die Reihenfolge gilt dort innerhalb
   * einer Spalte, siehe _bild. gewaehlt sagt, an welcher Stelle der
   * Auswahl ein Teil steht.
   */
  _geordnet(anlage) {
    const folge = Array.isArray(this._konfig.reihenfolge) ? this._konfig.reihenfolge : [];
    const gewaehlt = (teil) => {
      const stelle = folge.indexOf(teil.id);
      return stelle < 0 ? Infinity : stelle;
    };
    const teile = anlage.teile
      .map((teil, platz) => ({ teil, platz }))
      .sort((a, b) => gewaehlt(a.teil) - gewaehlt(b.teil) || a.platz - b.platz)
      .map((x) => x.teil);
    return { ...anlage, teile, gewaehlt };
  }

  /* Bausteine */

  /**
   * Der Knopf, der die Zeiten eines Teils öffnet - Heizzeiten, Ladezeiten,
   * Zirkulation. Nur, wo die Anlage beschreibbare Zeitprogramme führt.
   */
  _zeitKnopf(teil) {
    if (!teil.programme?.length) return "";
    return `<button type="button" class="eta-rund eta-zeit" data-aktion="zeiten" data-teil="${e(teil.id)}" title="${e(this._t.zeiten)}" aria-label="${e(this._t.zeiten)}: ${e(teil.name)}">${ICON.uhr}</button>`;
  }

  /**
   * Das Zahnrad im Kopf der Karte öffnet das Fenster "Eigene Werte",
   * siehe _eigeneFenster. Nur für Administratoren: Die Auswahl gilt für
   * jede Karte dieser Anlage.
   */
  _einstellKnopf() {
    if (this._nurAnsehen || !this._hass?.user?.is_admin || !this._struktur?.teile?.length) return "";
    const name = this._t.anpassen;
    return `<button type="button" class="eta-rund eta-zeit" data-aktion="eigene-werte" title="${e(name)}" aria-label="${e(name)}">${ICON.zahnrad}</button>`;
  }

  /**
   * Der Hinweis unten in der Karte, dass sich die Anlage freiwillig
   * melden lässt. Er steht nur für Administratoren da, erst einige Tage
   * nach dem Einrichten und nur, bis jemand gemeldet oder ihn weggetippt
   * hat - danach nie wieder, siehe meldung.hinweis_offen. Wer mit einer
   * Version gemeldet hat, die das Häkchen für Rückfragen noch nicht
   * kannte, wird an derselben Stelle einmal danach gefragt.
   */
  _meldeHinweis() {
    const s = this._struktur, t = this._t;
    if (this._nurAnsehen || this._getrennt || !this._hass?.user?.is_admin) return "";
    const kasten = (titel, text, ...knoepfe) => `<div class="eta-melde-hinweis" role="note"><span><b>${e(titel)}</b><small>${e(text)}</small></span><div>${knoepfe.map(([aktion, name]) => `<button type="button" class="eta-textknopf" data-aktion="${aktion}">${e(name)}</button>`).join("")}</div></div>`;
    if (s?.rueckfragen_offen) return kasten(t.rueckfragen_frage, t.rueckfragen_text, ["rueckfragen-ja", t.rueckfragen_ja], ["rueckfragen-nein", t.rueckfragen_nein]);
    if (s?.melden_hinweis) return kasten(t.melden, t.melden_hinweis, ["anlage-melden", t.melden_ansehen], ["melden-nie", t.melden_nie]);
    return "";
  }

  /** Beantwortet die Frage nach den Rückfragen. Scheitert das Speichern, erscheint sie beim nächsten Laden wieder. */
  _rueckfragenAntwort(erlaubt) {
    if (!this._struktur?.rueckfragen_offen) return;
    this._struktur.rueckfragen_offen = false;
    this._neuZeichnen = true;
    this._zeichnen();
    this._hass.callWS({ type: "eta_heating_ws/rueckfragen", eintrag: this._struktur.eintrag, erlaubt }).catch(() => {});
  }

  /** Oben in der Karte: Zur gemeldeten Anlage liegt eine ungelesene Nachricht vor, siehe nachrichten.py. Nur für Administratoren. */
  _nachrichtHinweis() {
    const n = this._struktur?.nachrichten, t = this._t;
    if (!n || this._nurAnsehen || !this._hass?.user?.is_admin) return "";
    return `<button type="button" class="eta-banner" data-art="nachricht" data-aktion="nachrichten">${ICON.brief}<ul><li><b>${e(n > 1 ? t.nachricht_mehrere.replace("{n}", n) : t.nachricht)}</b></li><li>${e(t.nachricht_lesen)}</li></ul></button>`;
  }

  /** Nimmt den Hinweis weg und lässt die Integration es sich merken. Scheitert das, erscheint er beim nächsten Laden wieder. */
  _meldenNie() {
    if (!this._struktur?.melden_hinweis) return;
    this._struktur.melden_hinweis = false;
    this._neuZeichnen = true;
    this._zeichnen();
    this._hass.callWS({ type: "eta_heating_ws/meldung_hinweis", eintrag: this._struktur.eintrag }).catch(() => {});
  }

  /** Die Knöpfe am Namen eines Teils: am Kessel die Heizsaison, am Heizkreis die Kurve, die Uhr für seine Zeiten, am Pelletlager Lieferungen, Plus und Stift. */
  _knoepfe(teil) {
    if (this._nurAnsehen || this._getrennt) return "";
    return this._saisonKnopf(teil) + this._kurvenKnopf(teil) + this._zeitKnopf(teil) + this._lagerKnoepfe(teil);
  }

  /** Am Kessel öffnen die Balken das Fenster "Heizsaison" - nur, wenn die Integration den Rückblick rechnet. */
  _saisonKnopf(teil) {
    if (teil.art !== "kessel" || !teil.saison) return "";
    return `<button type="button" class="eta-rund eta-zeit" data-aktion="saison" title="${e(this._t.saison)}" aria-label="${e(this._t.saison)}">${ICON.saison}</button>`;
  }

  /**
   * Das Fenster "Heizsaison": oben der Verbrauch seit dem 1. Juli und wie
   * viel mehr oder weniger das ist als in der Vorsaison bis zum selben
   * Tag, darunter das Bild je Monat, siehe saisonBild. Ein Tipp auf einen
   * Monat nennt seine Zahlen; am Anfang ist der laufende gewählt. Geholt
   * wird alles erst beim Öffnen. Die Kosten rechnen mit dem heutigen
   * Pelletpreis, wie die Sensoren.
   */
  async _saisonFenster() {
    if (this._fensterOffen || !this._struktur || !this._hass) return;
    const t = this._t;
    const inhalt = document.createElement("div");
    inhalt.className = "eta-formular eta-saison";
    const animationen = this._hass.states[this._struktur.entitaeten?.animationen];
    inhalt.toggleAttribute("data-ruhe", animationen?.state === "off");
    inhalt.innerHTML = `<p class="eta-neben">${e(t.laedt)}</p>`;
    this._fensterOeffnen(t.saison, inhalt);
    let daten;
    try {
      daten = await this._hass.callWS({ type: "eta_heating_ws/saison", eintrag: this._struktur.eintrag });
    } catch (grund) {
      inhalt.innerHTML = `<p class="eta-hinweis" role="alert">${e(`${t.saison_fehler}: ${grund?.message || grund}`)}</p>`;
      return;
    }
    if (inhalt.isConnected) this._saisonZeigen(inhalt, daten);
  }

  _saisonZeigen(inhalt, daten) {
    const hackgut = daten?.brennstoff === "hackgut", sprache = this._sprache || "de";
    const einheit = daten?.einheit === "m³" ? "m³" : "kg";
    const t = hackgut
      ? { ...this._t, ...Object.fromEntries(["saison_seit", "saison_verbrauch"].map((name) => [name, this._t[`${name}_hackgut`].replace("{einheit}", einheit)])) }
      : this._t;
    const monate = daten?.monate || [];
    if (!monate.length) {
      inhalt.innerHTML = `<p class="eta-hinweis">${e(daten?.bereit ? t.saison_leer : t.saison_rechnet)}</p>`;
      return;
    }
    const da = (n) => typeof n === "number";
    const kg = (n) => saisonMenge(n, einheit, sprache);
    const euro = (n) => (da(daten.preis) ? ((n * daten.preis) / 1000).toLocaleString(sprache, { style: "currency", currency: "EUR", maximumFractionDigits: 0 }) : "");
    const menge = (n) => (da(n) ? [kg(n), euro(n)].filter(Boolean).join(" · ") : "–");
    const grad = (n) => `${(Math.round(n * 10) / 10 || 0).toLocaleString(sprache, { minimumFractionDigits: 1, maximumFractionDigits: 1 }).replace("-", "−")} °C`;
    const prozent = (neu, alt) => (da(neu) && da(alt) && alt > 0 ? (neu / alt - 1) * 100 : null);
    const vorzeichen = (n, stellen = 0) => {
      const rund = Math.round(n * 10 ** stellen) / 10 ** stellen || 0;
      return `${rund > 0 ? "+" : ""}${rund.toLocaleString(sprache).replace("-", "−")}\u00a0%`;
    };
    const vergleich = monate.some((m) => da(m.vorjahr));
    const datum = (tag, jahr = {}) => new Date(`${tag}T12:00:00`).toLocaleDateString(sprache, { day: "numeric", month: "long", ...jahr });
    const teilweise = daten.vergleich_ab && !daten.vergleich_ab.endsWith("-07-01");
    const text = (name) => (teilweise ? t[`${name}_ab`].replace("{datum}", datum(daten.vergleich_ab)) : t[name]);
    const mehr = prozent(daten.verbrauch_vergleich, daten.vorjahr_bis_heute);
    const gerundet = mehr === null ? null : Math.round(mehr);
    const satz = gerundet === null ? "" : gerundet === 0 ? text("saison_gleich") : text(gerundet < 0 ? "saison_weniger" : "saison_mehr").replace("{prozent}", Math.abs(gerundet).toLocaleString(sprache));
    const wertzeile = (titel, wert, neben = "") => `<div class="eta-wertzeile"><span>${e(titel)}${neben ? `<br><small class="eta-neben">${e(neben)}</small>` : ""}</span><b>${e(wert)}</b></div>`;
    const legende = (name, jetzt) => `<span><i ${jetzt ? "data-jetzt" : ""}></i>${e(name)}</span>`;
    const spalten = [daten.saison, ...(vergleich ? [daten.vorsaison] : [])];
    const zelle = (n) => `<td>${da(n) ? e(kg(n)) : "–"}</td>`;
    inhalt.innerHTML = `
      <div class="eta-saison-kopf"><span class="eta-label">${e(t.saison_seit)}</span><span class="eta-zahl">${e(saisonMenge(daten.verbrauch || 0, einheit, sprache, false))}<small>${einheit}${da(daten.preis) ? ` · ${e(euro(daten.verbrauch || 0))}` : ""}</small></span>${satz ? `<span class="eta-neben">${e(satz)}</span>` : ""}</div>
      ${vergleich ? `<div class="eta-legende">${legende(daten.saison, true)}${legende(daten.vorsaison, false)}</div>` : ""}
      ${saisonBild(daten, t, sprache)}
      <div class="eta-saison-monat" aria-live="polite"></div>
      ${teilweise ? wertzeile(t.saison_jetzt_ab.replace("{datum}", datum(daten.vergleich_ab)), menge(daten.verbrauch_vergleich)) : ""}
      ${da(daten.vorjahr_bis_heute) ? wertzeile(teilweise ? t.saison_vorjahr_ab : t.saison_vorjahr_heute, menge(daten.vorjahr_bis_heute)) : ""}
      ${da(daten.verbrauch_vorsaison) && daten.vorsaison_vollstaendig ? wertzeile(t.saison_vorjahr, menge(daten.verbrauch_vorsaison)) : ""}
      ${da(daten.vergleich) ? wertzeile(t.saison_bereinigt, vorzeichen(daten.vergleich, 1), t.saison_bereinigt_neben) : ""}
      ${!daten.vorsaison_vollstaendig && daten.daten_ab ? `<p class="eta-hinweis">${e(t.saison_ab.replace("{datum}", datum(daten.daten_ab, { year: "numeric" })))}</p>` : ""}
      ${hackgut ? `<p class="eta-hinweis">${e(einheit === "m³" ? t.saison_richtwert_m3 : t.saison_richtwert)}</p>` : ""}
      <details class="eta-saison-tabelle"><summary>${e(t.saison_tabelle)}</summary><table><thead><tr><th scope="col">${e(t.saison_monat)}</th>${spalten.map((name) => `<th scope="col">${e(name)}</th>`).join("")}</tr></thead><tbody>${monate.map((m) => `<tr><th scope="row">${e(monatsname(m.monat, sprache))}</th>${zelle(m.verbrauch)}${vergleich ? zelle(m.vorjahr) : ""}</tr>`).join("")}</tbody></table></details>`;
    const tafel = inhalt.querySelector(".eta-saison-monat");
    const waehlen = waehlbar([...inhalt.querySelectorAll("[data-monat]")], (i) => {
      const m = monate[i], laufend = "vorjahr_bis_heute" in m;
      const anders = m.vorjahr_unvollstaendig ? null : prozent(m.verbrauch, laufend ? m.vorjahr_bis_heute : m.vorjahr);
      const zeile = (name, jetzt, wert, temperatur, neben = "") => `<dt><i ${jetzt ? "data-jetzt" : ""}></i>${e(name)}</dt><dd>${e([menge(wert), da(temperatur) ? grad(temperatur) : ""].filter(Boolean).join(" · "))}${neben ? `<br><span class="eta-neben">${e(neben)}</span>` : ""}</dd>`;
      tafel.innerHTML = `<header><b>${e(monatsname(m.monat, sprache))}${laufend ? ` ${e(t.saison_bis_heute)}` : ""}</b>${anders === null ? "" : `<span>${e(vorzeichen(anders))}</span>`}</header><dl>${zeile(daten.saison, true, m.verbrauch, m.temperatur)}${vergleich ? laufend && da(m.vorjahr_bis_heute) && !m.vorjahr_unvollstaendig ? zeile(daten.vorsaison, false, m.vorjahr_bis_heute, m.temperatur_vorjahr_bis_heute, `${t.saison_ganzer_monat} ${menge(m.vorjahr)}`) : zeile(daten.vorsaison, false, m.vorjahr, m.temperatur_vorjahr, m.vorjahr_unvollstaendig ? t.saison_unvollstaendig : "") : ""}</dl>`;
    });
    waehlen(Math.max(0, monate.findIndex((m) => "vorjahr_bis_heute" in m)));
  }

  /**
   * Das Fenster "Pelletlieferungen": oben der Durchschnittspreis, nach
   * Menge gewichtet, und ob die letzte Lieferung günstiger oder teurer
   * war als die davor. Darunter das Bild, siehe lieferungenBild - ab zwei
   * Lieferungen. Ein Tipp auf eine Lieferung nennt ihre Zahlen, am Anfang
   * ist die letzte gewählt. Alles stammt aus den eingetragenen
   * Lieferungen. Kosten insgesamt stehen nur da, wenn jede einen Preis
   * hat - sonst wären sie zu niedrig.
   */
  _lieferungenFenster() {
    if (this._fensterOffen || !this._struktur || !this._hass) return;
    const anlage = anlageLesen(this._hass, this._struktur, this._t, []);
    const lieferungen = anlage.teile.find((teil) => teil.art === "lager")?.lieferungen || [];
    if (!lieferungen.length) return;
    const t = this._t, sprache = this._sprache || "de";
    const kg = (n) => `${Math.round(n).toLocaleString(sprache)} kg`;
    const euro = (n) => n.toLocaleString(sprache, { style: "currency", currency: "EUR", maximumFractionDigits: 0 });
    const jeTonne = (n) => `${n.toLocaleString(sprache, { maximumFractionDigits: 2 })} €/t`;
    const tag = (l, art = { day: "numeric", month: "long", year: "numeric" }) => new Date(`${l.datum}T12:00:00`).toLocaleDateString(sprache, art);
    const kosten = (l) => (l.menge * l.preis) / 1000;
    const mitPreis = lieferungen.filter((l) => l.preis);
    const summe = (liste, wert) => liste.reduce((n, l) => n + wert(l), 0);
    const menge = summe(lieferungen, (l) => l.menge);
    const zurVorherigen = (l) => {
      const vorige = mitPreis[mitPreis.indexOf(l) - 1];
      return l.preis && vorige ? Math.round((l.preis / vorige.preis - 1) * 100) || 0 : null;
    };
    const letzte = lieferungen[lieferungen.length - 1], anders = zurVorherigen(letzte);
    const satz = anders === null ? "" : (anders === 0 ? t.lieferungen_gleich : anders < 0 ? t.lieferungen_guenstiger : t.lieferungen_teurer).replace("{prozent}", Math.abs(anders).toLocaleString(sprache));
    const seit = t.lieferungen_gesamt.replace("{datum}", tag(lieferungen[0], { month: "long", year: "numeric" }));
    const gesamt = [kg(menge), mitPreis.length === lieferungen.length ? euro(summe(lieferungen, kosten)) : ""].filter(Boolean).join(" · ");
    const tiefste = mitPreis.reduce((a, b) => (a && a.preis <= b.preis ? a : b), null);
    const wertzeile = (titel, wert, neben = "") => `<div class="eta-wertzeile"><span>${e(titel)}${neben ? `<br><small class="eta-neben">${e(neben)}</small>` : ""}</span><b>${e(wert)}</b></div>`;
    const kopf = mitPreis.length
      ? `<span class="eta-label">${e(t.lieferungen_mittel)}</span><span class="eta-zahl">${e(Math.round(summe(mitPreis, kosten) / summe(mitPreis, (l) => l.menge / 1000)).toLocaleString(sprache))}<small>€/t</small></span>${satz ? `<span class="eta-neben">${e(satz)}</span>` : ""}`
      : `<span class="eta-label">${e(seit)}</span><span class="eta-zahl">${e(Math.round(menge).toLocaleString(sprache))}<small>kg</small></span>`;
    const mehrere = lieferungen.length > 1;
    const inhalt = document.createElement("div");
    inhalt.className = "eta-formular eta-saison";
    inhalt.toggleAttribute("data-ruhe", anlage.ruhe);
    inhalt.innerHTML = `
      <div class="eta-saison-kopf">${kopf}</div>
      ${mehrere ? lieferungenBild(lieferungen, t, sprache) : ""}
      <div class="eta-saison-monat" aria-live="polite"></div>
      ${mehrere && mitPreis.length ? wertzeile(seit, gesamt) : ""}
      ${mitPreis.length > 2 ? wertzeile(t.lieferungen_tiefster, jeTonne(tiefste.preis), tag(tiefste)) : ""}
      ${mehrere && mitPreis.length ? "" : `<p class="eta-hinweis">${e(mehrere ? t.lieferungen_ohne_preis : t.lieferungen_erste)}</p>`}
      ${mehrere ? `<details class="eta-saison-tabelle"><summary>${e(t.saison_tabelle)}</summary><table><thead><tr>${[t.datum, t.menge, "€/t", t.lieferungen_kosten].map((name) => `<th scope="col">${e(name)}</th>`).join("")}</tr></thead><tbody>${[...lieferungen].reverse().map((l) => `<tr><th scope="row">${e(tag(l, { day: "2-digit", month: "2-digit", year: "numeric" }))}</th><td>${e(kg(l.menge))}</td><td>${l.preis ? e(l.preis.toLocaleString(sprache, { maximumFractionDigits: 2 })) : "–"}</td><td>${l.preis ? e(euro(kosten(l))) : "–"}</td></tr>`).join("")}</tbody></table></details>` : ""}`;
    const tafel = inhalt.querySelector(".eta-saison-monat");
    const zeile = (name, wert, neben = "") => `<dt>${e(name)}</dt><dd>${e(wert)}${neben ? `<br><span class="eta-neben">${e(neben)}</span>` : ""}</dd>`;
    const waehlen = waehlbar([...inhalt.querySelectorAll("[data-lieferung]")], (i) => {
      const l = lieferungen[i], prozent = zurVorherigen(l);
      const vergleich = prozent === null ? "" : t.lieferungen_zur_vorherigen.replace("{prozent}", `${prozent > 0 ? "+" : ""}${prozent.toLocaleString(sprache).replace("-", "−")}\u00a0%`);
      tafel.innerHTML = `<header><b>${e(tag(l))}</b></header><dl>${zeile(t.menge, kg(l.menge))}${l.preis ? zeile(t.preis_je_tonne, jeTonne(l.preis), vergleich) + zeile(t.lieferungen_kosten, euro(kosten(l))) : ""}</dl>`;
    });
    waehlen(lieferungen.length - 1);
    this._fensterOeffnen(t.lieferungen, inhalt);
  }

  /**
   * Am Heizkreis öffnet die Kurve das Fenster "Heizkurve", siehe
   * _kurvenFenster - nur, wenn die Anlage beide Punkte der Kurve führt.
   */
  _kurvenKnopf(teil) {
    if (teil.art !== "heizkreis" || typeof teil.heizkurve?.kurve_minus10 !== "number" || typeof teil.heizkurve?.kurve_plus10 !== "number") return "";
    return `<button type="button" class="eta-rund eta-zeit" data-aktion="heizkurve" data-teil="${e(teil.id)}" title="${e(this._t.heizkurve)}" aria-label="${e(this._t.heizkurve)}: ${e(teil.name)}">${ICON.kurve}</button>`;
  }

  /**
   * Das Fenster "Heizkurve" eines Heizkreises: oben die Kurve als Bild,
   * darunter Vorlauf bei -10 °C und +10 °C und die Heizgrenzen für Heizen
   * und Absenken. Stellen lässt sich, wofür es ein Zahlenfeld gibt - also
   * wenn die Anlage den Wert als beschreibbar meldet, siehe
   * const.HEIZKURVE_ZAHLEN. Das Bild folgt der Eingabe schon vor dem
   * Speichern. Ohne Zahlenfeld steht der Wert, den die Anlage zuletzt
   * gemeldet hat, nur zum Ansehen da.
   */
  _kurvenFenster(id) {
    if (this._fensterOffen || !this._struktur || !this._hass) return;
    const t = this._t;
    const teil = (this._struktur.teile || []).find((x) => x.id === id);
    if (!teil?.heizkurve) return;
    const entitaeten = this._struktur.entitaeten || {};
    const praefix = teil.nummer === 1 ? "heizkreis" : `heizkreis${teil.nummer}`;
    const sprache = this._sprache || "de";
    const stand = (schluessel) => (entitaeten[schluessel] ? this._hass.states[entitaeten[schluessel]] : undefined);
    const zahl = (s) => (s && s.state !== "" && !Number.isNaN(Number(s.state)) ? Number(s.state) : null);
    const grad = (n) => `${n.toLocaleString(sprache, { maximumFractionDigits: 1 })} °C`;
    const aussen = zahl(stand("aussentemperatur"));
    const felder = [
      ["kurve_minus10", t.kurve_minus10],
      ["kurve_plus10", t.kurve_plus10],
      ["vorlauf_absenkung", t.vorlauf_absenkung, t.vorlauf_absenkung_neben],
      ["heizgrenze_heizen", t.heizgrenze_heizen],
      ["heizgrenze_absenken", t.heizgrenze_absenken],
    ].filter(([schluessel]) => typeof teil.heizkurve[schluessel] === "number" || stand(`${praefix}_${schluessel}_stellen`));
    const werte = {};
    for (const [schluessel] of felder) werte[schluessel] = zahl(stand(`${praefix}_${schluessel}_stellen`)) ?? teil.heizkurve[schluessel] ?? null;
    if (typeof teil.heizkurve.vorlauf_max === "number") werte.vorlauf_max = teil.heizkurve.vorlauf_max;
    const stellbar = felder.some(([schluessel]) => stand(`${praefix}_${schluessel}_stellen`));
    const formular = document.createElement("form");
    formular.className = "eta-formular";
    const feld = ([schluessel, titel, neben = ""]) => {
      const s = stand(`${praefix}_${schluessel}_stellen`);
      const wert = werte[schluessel];
      if (!s) return `<div class="eta-wertzeile"><span>${e(titel)}</span><b>${wert === null ? "–" : e(grad(wert))}</b></div>`;
      const fehlt = s.state === "unavailable" || s.state === "unknown";
      return `<label><span>${e(titel)}</span><span class="eta-eingabe"><input type="number" name="${schluessel}" inputmode="decimal" step="${e(String(s.attributes.step ?? 0.5))}" min="${e(String(s.attributes.min))}" max="${e(String(s.attributes.max))}" data-ziel="${e(s.entity_id)}" value="${wert ?? ""}" data-vorher="${wert ?? ""}" ${fehlt ? "disabled" : ""}><small>°C</small></span>${fehlt || neben ? `<span class="eta-neben">${e(fehlt ? t.nicht_verfuegbar : neben)}</span>` : ""}</label>`;
    };
    formular.innerHTML = `<div class="eta-kurvenbild"></div><p class="eta-hinweis" data-jetzt></p>${felder.map(feld).join("")}${stellbar ? this._formularKnoepfe(t.speichern) : `<p class="eta-hinweis">${e(t.kurve_ansehen)}</p>`}`;
    const bild = formular.querySelector(".eta-kurvenbild"), jetzt = formular.querySelector("[data-jetzt]");
    const zeichnen = () => {
      const k = { ...werte };
      for (const eingabe of formular.querySelectorAll("input[name]")) {
        if (eingabe.value !== "" && !Number.isNaN(Number(eingabe.value))) k[eingabe.name] = Number(eingabe.value);
      }
      if (typeof k.kurve_minus10 !== "number" || typeof k.kurve_plus10 !== "number") return;
      bild.innerHTML = heizkurveBild(k, aussen, t);
      const verlangt = heizkurveVorlauf(k, aussen ?? 0);
      jetzt.hidden = aussen === null;
      if (aussen !== null) {
        jetzt.textContent = typeof k.heizgrenze_heizen === "number" && aussen >= k.heizgrenze_heizen
          ? t.kurve_ueber_grenze.replace("{aussen}", grad(aussen))
          : t.kurve_jetzt.replace("{aussen}", grad(aussen)).replace("{vorlauf}", grad(Math.round(verlangt * 2) / 2));
      }
    };
    zeichnen();
    formular.addEventListener("input", zeichnen);
    formular.addEventListener("submit", (ereignis) => {
      ereignis.preventDefault();
      this._formularAusfuehren(formular, async () => {
        for (const eingabe of formular.querySelectorAll("input[data-ziel]")) {
          if (!eingabe.disabled && eingabe.value !== "" && eingabe.value !== eingabe.dataset.vorher) await this._hass.callService("number", "set_value", { entity_id: eingabe.dataset.ziel, value: Number(eingabe.value) });
        }
      });
    });
    this._fensterOeffnen(`${t.heizkurve} · ${teilName(teil, this._struktur.teile, t)}`, formular);
  }

  /**
   * "Nur ansehen" in den Einstellungen der Karte: keine Knöpfe zum
   * Stellen und Schalten, kein Zahnrad, keine Zeiten - für ein Tablet im
   * Flur, für Eltern oder Gäste. Gilt nur für diese Karte; ändern kann
   * es, wer Dashboards bearbeiten darf. Antippen zeigt weiter Verlauf
   * und Werte, Aufklappen bleibt. Das Fenster "Mehr Infos" öffnet nur
   * noch für Anzeigewerte, siehe NUR_LESEN - beim Heizkreis führt der
   * Tipp zum Vorlauf statt zum Thermostat.
   */
  get _nurAnsehen() {
    return this._konfig?.nur_ansehen === true;
  }

  /**
   * Am Pelletlager: Die Balken öffnen die eingetragenen Lieferungen,
   * siehe _lieferungenFenster - nur, wenn es welche gibt. Plus trägt eine
   * Lieferung ein, der Stift stellt Vorrat und Fassungsvermögen. Beides
   * nur, wo es die Zahlenfelder dafür gibt. Den Pelletpreis gibt es nur bei der Lieferung - eine
   * Stelle, nicht zwei.
   */
  _lagerKnoepfe(teil) {
    if (teil.art !== "lager") return "";
    const knopf = (aktion, symbol, name) => `<button type="button" class="eta-rund eta-zeit" data-aktion="${aktion}" title="${e(name)}" aria-label="${e(name)}">${symbol}</button>`;
    return (teil.lieferungen.length ? knopf("lieferungen", ICON.saison, this._t.lieferungen) : "") + (teil.preis ? knopf("lieferung", ICON.plus, this._t.lieferung) : "") + (teil.stellen || teil.vorratStellen ? knopf("lager-einstellen", ICON.stift, this._t.lager_einstellen) : "");
  }

  _info(w) {
    return w?.id ? `data-info="${e(w.id)}" tabindex="0" role="button"` : "";
  }

  _chip(text, an, art = "") {
    return `<span class="eta-chip klein" ${art ? `data-art="${art}"` : ""}><i class="eta-punkt" ${an ? "data-an" : ""}></i>${e(text)}</span>`;
  }

  /**
   * Die Zeilen einer Kachel aus Name und Wert - dahinter die eigenen
   * Werte des Teils, siehe eigeneWerte. Was davon erst beim Antippen
   * erscheinen soll, fehlt, bis die Kachel aufgeklappt ist.
   */
  _zeilen(paare, teil = null) {
    const offen = teil && this._offen === teil.id;
    const zeilen = [...paare, ...(teil?.eigene || []).filter(([, , spaeter]) => !spaeter || offen)].filter(([, w]) => w);
    if (!zeilen.length) return "";
    return `<dl class="eta-zeilen">${zeilen.map(([name, w, , kurve]) => `<div ${this._info(w)} ${kurve ? "data-kurve" : ""}><dt>${e(name)}</dt><dd>${w.html || e(w.text)}</dd>${kurve ? `<dd class="eta-kurve">${this._verlauf(w.id)}</dd>` : ""}</div>`).join("")}</dl>`;
  }

  /** Der große Wert einer Kachel. wort: Er ist ein Text der Anlage, der lang sein kann - dann kleiner und mit Umbruch. knoepfe: stehen hinter der Beschriftung, siehe _knoepfe. */
  _haupt(label, w, neben = "", wort = false, knoepfe = "") {
    return `<div class="eta-haupt"><span class="eta-label">${e(label)}${knoepfe}</span><span class="eta-zahl${wort ? " wort" : ""}">${e(w ? w.zahl : "–")}<small>${e(w ? w.einheit : "")}</small></span>${neben ? `<span class="eta-neben">${e(neben)}</span>` : ""}</div>`;
  }

  /** Die Zeichnung eines Teils. Hat der Nutzer dort etwas zum Öffnen gewählt, trägt sie ein kleines Zeichen, siehe _tipp. */
  _figur(teil, inhalt, breite, stil = "") {
    const [tipp, zeichen] = this._tipp(teil);
    const warm = typeof teil.zulauf === "number" ? `--w:${vorlauffarbe(teil.zulauf)};` : "";
    return `<div class="eta-figur" style="--b:${breite}px;${warm}${stil}" ${tipp}>${inhalt}${zeichen}</div>`;
  }

  /**
   * Was ein Tipp auf das Bild eines Teils öffnet, wenn der Nutzer dort
   * etwas gewählt hat, zum Beispiel die Kamera im Lager: die Merkmale für
   * das Bild und das kleine Zeichen darauf. Sonst bleibt beides leer, und
   * das Bild öffnet wie der Text daneben den Messwert - ebenso, wenn es die
   * Entität nicht mehr gibt oder die Karte nur zum Ansehen da ist und sich
   * dort etwas stellen ließe. In der Kompaktansicht gilt es für das Symbol
   * am Anfang der Zeile.
   */
  _tipp(teil) {
    const id = this._struktur?.beim_tippen?.[teil?.id], stand = id && this._hass.states[id], bereich = String(id).split(".")[0];
    if (!stand || (this._nurAnsehen && !NUR_LESEN.includes(bereich))) return ["", ""];
    const name = stand.attributes.friendly_name || id;
    return [
      `data-info="${e(id)}" tabindex="0" role="button" title="${e(name)}" aria-label="${e(`${this._t.tipp_oeffnet}: ${name}`)}"`,
      `<span class="eta-tippzeichen">${KAMERAS.includes(bereich) ? ICON.kamera : ICON.oeffnen}</span>`,
    ];
  }

  /**
   * Der Kessel - mit dem Brennwert-Wärmetauscher als Sichtfenster in
   * seiner Front, wenn die Anlage einen hat, und am SH TWIN mit dem
   * Pelletbrenner an der Seite. Ein Tipp auf das Fenster öffnet den
   * Zustand des Wärmetauschers, einer auf den Pelletbrenner seinen
   * Einschub.
   */
  _kesselFigur(kessel, breite) {
    const b = kessel.brennwert, pellets = kessel.brenner.at(-1), haus = gehaeuse(kessel);
    const zustand = !b ? "" : b.stoerung ? "stoerung" : b.spuelt ? "spuelt" : b.heizt ? "heizt" : "ruht";
    const tauscher = b ? tauscherFenster(zustand, this._info(b.zustand), e(`${this._t.brennwert}: ${b.zustand.text}`)) : "";
    const twin = haus.pelletteil ? pelletbrennerBild(haus, this._info(pellets[1]), e(`${pellets[0]}: ${pellets[1].text}`)) : "";
    return this._figur(kessel, kesselBild(kessel, tauscher, twin), Math.round((breite * haus.breite) / 104));
  }

  /** Die Merkmale für das Bild des Kessels: was im großen Sichtfenster zu sehen ist und ob daneben Pellets brennen. */
  _kesselMerkmale(kessel) {
    return `data-zustand="${kessel.feuer}" ${kessel.pellets ? "data-pellets" : ""}`;
  }

  _kopf(anlage) {
    const t = this._t;
    const kessel = anlage.teile.find((teil) => teil.art === "kessel");
    const titel = this._konfig.titel ?? t.titel;
    const chips = [];
    if (anlage.aussen) chips.push(`<button type="button" class="eta-chip" data-info="${e(anlage.aussen.id)}">${ICON.thermo}${e(t.aussen)} ${e(anlage.aussen.text)}</button>`);
    if (kessel?.zustand) chips.push(`<button type="button" class="eta-chip" data-info="${e(kessel.zustand.id)}"><i class="eta-punkt" ${kessel.bild !== "aus" && kessel.bild !== "stoerung" ? "data-an" : ""}></i>${e(t.kessel)}: ${e(kessel.zustand.text)}</button>`);
    if (anlage.fehler && !anlage.getrennt && !anlage.stoerung && anlage.quittiert.length) chips.push(`<button type="button" class="eta-chip" data-info="${e(anlage.fehler)}" title="${e(`${t.quittiert_titel}: ${anlage.quittiert.map((m) => `${m.block} ${m.text}`).join(", ")}`)}">${ICON.info}${e(t.quittiert_kurz.replace("{n}", anlage.quittiert.length))}</button>`);
    else if (anlage.fehler && !anlage.getrennt) chips.push(`<button type="button" class="eta-chip" ${anlage.stoerung ? 'data-art="stoer"' : ""} data-info="${e(anlage.fehler)}">${anlage.stoerung ? ICON.warn : ICON.haken}${e(anlage.stoerung ? t.stoerung : t.keine_stoerung)}</button>`);
    return `<div class="eta-kopf">${titel ? `<h2 class="eta-titel">${e(titel)}</h2>` : "<span></span>"}<div class="eta-chips">${chips.join("")}${this._einstellKnopf()}</div></div>${this._banner(anlage)}${this._nachrichtHinweis()}`;
  }

  /**
   * Steht eine Störung an, nennt die Karte die Meldungen der Anlage -
   * höchstens drei, dann die Zahl der übrigen. Antwortet die Heizung
   * nicht, steht davor, seit wann; die Zeichnungen sind dann grau und
   * stehen still, siehe data-getrennt. Was sie über eine gewöhnliche
   * Funktion meldet, steht darunter ohne Rot, siehe HINWEISE.
   *
   * Administratoren können eine Störung in Home Assistant quittieren. Das
   * steht nur kurz da, siehe _quittieren. Im Kopf steht danach die Zahl der
   * quittierten und nicht "Keine Störung", denn an der Heizung steht sie
   * weiter an. Eine ältere Integration kennt das nicht, dann fehlt der Knopf.
   */
  _banner(anlage) {
    const getrennt = anlage.getrennt ? `<button type="button" class="eta-banner" data-art="getrennt" data-info="${e(anlage.getrennt.id)}">${ICON.getrennt}<ul><li><b>${e(this._t.keine_verbindung)}</b> ${e(this._seit(anlage.getrennt.seit))}</li><li>${e(this._t.keine_verbindung_neben)}</li></ul></button>` : "";
    const mehr = anlage.fehler ? `data-info="${e(anlage.fehler)}"` : "";
    const hinweise = anlage.getrennt ? "" : anlage.hinweise.map((text) => `<button type="button" class="eta-banner" data-art="hinweis" ${mehr}>${ICON.info}<ul><li><b>${e(text)}</b></li>${HINWEISE[text.trim().toLowerCase()] ? `<li>${e(this._t[HINWEISE[text.trim().toLowerCase()]])}</li>` : ""}</ul></button>`).join("");
    const text = (m) => `<button type="button" class="eta-meldetext" ${mehr}><b>${e(m.block)}</b>${m.block && m.text ? ": " : ""}${e(m.text)}</button>`;
    const taste = (m) => (this._nurAnsehen || anlage.getrennt || !anlage.quittierbar || !this._hass?.user?.is_admin ? "" : `<button type="button" class="eta-quittung" data-aktion="quittieren" data-block="${e(m.block)}" data-meldung="${e(m.text)}" aria-label="${e(`${this._t.quittieren}: ${m.block} ${m.text}`)}">${e(this._t.quittieren)}</button>`);
    const m = this._quittung;
    const quittiert = anlage.getrennt || !m || Date.now() >= m.bis ? "" : `<div class="eta-banner" data-art="quittiert" role="status">${ICON.info}<ul><li><b>${e(m.block)}</b>${m.block && m.text ? ": " : ""}${e(m.text)}</li><li>${e(this._t.quittiert)} ${e(this._t.quittiert_wo)}</li></ul></div>`;
    if (!anlage.stoerung || !anlage.meldungen.length) return `${getrennt}${quittiert}${hinweise}`;
    const zeilen = anlage.meldungen.slice(0, 3).map((m) => `<li>${text(m)}${taste(m)}</li>`);
    if (anlage.meldungen.length > 3) zeilen.push(`<li>+${anlage.meldungen.length - 3} ${e(this._t.weitere)}</li>`);
    return `${getrennt}<div class="eta-banner" data-art="stoerung">${ICON.warn}<ul>${zeilen.join("")}</ul></div>${quittiert}${hinweise}`;
  }

  /**
   * Das Warnzeichen am Namen eines Teils, dessen Funktionsblock gerade
   * eine Störung meldet - dazu der rote Rand über data-meldung. Was
   * genau gemeldet ist, steht oben, siehe _banner, und bei den Kacheln
   * noch einmal am Teil, siehe _teilmeldung. In den Zeilen der kompakten
   * Ansicht steht das Zeichen an der Stelle des Symbols. Meldungen, die zu keinem
   * Teil gehören, etwa vom Block "Sys", stehen nur oben.
   */
  _meldezeichen(teil) {
    if (!teil?.meldungen?.length) return "";
    return `<span class="eta-meldezeichen" role="img" aria-label="${e(this._t.stoerung)}" title="${e(teil.meldungen.map((m) => m.text).join(", ") || this._t.stoerung)}">${ICON.warn}</span>`;
  }

  _teilmeldung(teil, anlage) {
    const texte = [...new Set(teil.meldungen.map((m) => m.text).filter(Boolean))];
    if (!texte.length) return "";
    const mehr = texte.length > 2 ? ` · +${texte.length - 2} ${this._t.weitere}` : "";
    return `<p class="eta-teilmeldung" ${this._info({ id: anlage.fehler })}>${ICON.warn}<span>${e(texte.slice(0, 2).join(" · ") + mehr)}</span></p>`;
  }

  /**
   * "seit 14:32" - an einem anderen Tag mit Datum davor. Zeitzone und
   * 12- oder 24-Stunden-Uhr wie im Profil von Home Assistant eingestellt.
   */
  _seit(zeit) {
    const d = new Date(zeit);
    if (Number.isNaN(d.getTime())) return "";
    const sprache = this._sprache || "de";
    const locale = this._hass?.locale || {};
    const zone = locale.time_zone === "server" && this._hass?.config?.time_zone ? { timeZone: this._hass.config.time_zone } : {};
    const format = locale.time_format === "12" ? { hour12: true } : locale.time_format === "24" ? { hour12: false } : {};
    const uhr = d.toLocaleTimeString(sprache, { hour: "2-digit", minute: "2-digit", ...zone, ...format });
    const tag = (x) => x.toLocaleDateString(sprache, { day: "numeric", month: "numeric", year: "numeric", ...zone });
    const heute = tag(new Date()) === tag(d);
    return `${this._t.seit} ${heute ? uhr : `${d.toLocaleDateString(sprache, { day: "numeric", month: "numeric", ...zone })}, ${uhr}`}`;
  }

  /**
   * Was sich an einem Teil stellen lässt: am Heizkreis Raum Soll und
   * Betriebsart, am Fremderzeuger Sperrtemperatur und Ein/Aus, an einer
   * externen Anforderung Ein/Aus. Im
   * Anlagenbild und in der kompakten Ansicht klappt es beim Antippen auf.
   */
  _stellen(teil, anlage) {
    if (teil.art === "fremderzeuger") return this._ofenStellen(teil);
    if (teil.art === "externe_anforderung") return anlage.schreiben ? this._einAus(teil) : "";
    return `${this._raumSoll(teil, anlage)}${this._modi(teil, anlage)}`;
  }

  /**
   * Die Sperrtemperatur des Fremderzeugers mit zwei Tasten - nur mit
   * Temperaturfühler - und sein Ein/Aus-Schalter, wo die Integration ihn
   * mitbringt. Beides steht in Home Assistant, nicht an der Anlage. Die
   * Zahl zwischen den Tasten öffnet das Zahlenfeld, für größere Sprünge.
   * Beschriftet ist sie kurz, damit
   * sie auch in die schmale Kachel passt: "Sperrt ab", und "Heizt ab",
   * wenn der Fremderzeuger nichts sperrt.
   */
  _ofenStellen(w) {
    const t = this._t;
    const grad = w.stellen
      ? this._stufen((w.sperrt || []).length ? t.sperrt_ab : t.heizt_ab, w.name, w.stellen, { nachkomma: Number.isInteger(w.stellen.schritt) ? 0 : 1, einheit: w.stellen.einheit, weniger: t.niedriger, mehr: t.hoeher, ansage: t.sperrtemperatur, hinweis: t.sperrtemperatur_hinweis, info: true })
      : "";
    return grad + this._einAus(w);
  }

  /** Der Ein/Aus-Knopf eines Teils, das einen eigenen Schalter hat. */
  _einAus({ name, schalter }) {
    if (!schalter) return "";
    return `<div class="eta-knoepfe"><button type="button" class="eta-knopf" data-aktion="schalter" data-ziel="${e(schalter.id)}" aria-pressed="${schalter.an}">${ICON.aus}<span>${e(`${name} ${schalter.an ? this._t.ein : this._t.aus}`)}</span></button></div>`;
  }

  /**
   * Ein Wert mit zwei Tasten. Gezeigt wird sofort der gewünschte Wert,
   * siehe _sollStellen. stellen: Entität, Wert, Grenzen und Schritt.
   * ansage: der Name für Vorleseprogramme, wenn er vom Titel abweicht.
   * info: Die Zahl selbst öffnet die Entität.
   */
  _stufen(titel, name, stellen, { nachkomma, einheit, weniger, mehr, ansage = titel, hinweis = "", info = false }) {
    const { id, min, max, schritt } = stellen;
    const wunsch = this._wunsch[id];
    if (wunsch && (wunsch.bis < Date.now() || Math.abs(wunsch.wert - stellen.wert) < 0.01)) delete this._wunsch[id];
    const wert = this._wunsch[id]?.wert ?? stellen.wert;
    const text = `${wert.toLocaleString(this._hass.locale?.language || "de", { minimumFractionDigits: nachkomma, maximumFractionDigits: nachkomma })} ${einheit}`;
    const taste = (ziel, symbol, wort) => `<button type="button" class="eta-rund" data-aktion="soll" data-ziel="${e(id)}" data-wert="${ziel}" aria-label="${e(wort)}" ${ziel < min || ziel > max ? "disabled" : ""}>${ICON[symbol]}</button>`;
    return `<div class="eta-soll" role="group" aria-label="${e(ansage)} ${e(name)}" ${hinweis ? `title="${e(hinweis)}"` : ""}><span>${e(titel)}</span>${taste(wert - schritt, "minus", weniger)}<b ${info ? `data-info="${e(id)}" tabindex="0" role="button"` : ""}>${e(text)}</b>${taste(wert + schritt, "plus", mehr)}</div>`;
  }

  /** Die Tasten am Kessel - nur, was die Anlage hat, und nicht bei „Nur ansehen“. */
  _bedienung(kessel, anlage) {
    const t = this._t;
    if (!anlage.schreiben || !kessel) return "";
    const knoepfe = [];
    for (const taste of kessel.schalter) knoepfe.push(`<button type="button" class="eta-knopf" data-aktion="${taste.aktion}" data-ziel="${e(taste.id)}" aria-pressed="${taste.an}">${ICON.aus}<span>${e(taste.name)}</span></button>`);
    for (const taste of kessel.entaschen) knoepfe.push(`<button type="button" class="eta-knopf" data-aktion="entaschen" data-ziel="${e(taste.id)}" ${taste.vorgemerkt ? "data-vorgemerkt" : ""} aria-pressed="${taste.vorgemerkt || (kessel.entaschen.length === 1 && kessel.bild === "entaschen")}">${ICON.besen}<span>${e(taste.name)}</span></button>`);
    if (kessel.entaschen.length && kessel.leeren) knoepfe.push(`<button type="button" class="eta-knopf" data-info="${e(kessel.leeren)}" aria-pressed="${Boolean(kessel.plan)}">${ICON.box}<span>${e(t.aschebox_leeren)}</span></button>`);
    if (!knoepfe.length) return "";
    const frage = this._frage
      ? `<div class="eta-frage" role="alertdialog"><span>${e(t[`frage_${this._frage}`])}</span><div><button type="button" data-aktion="ja">${e(t.ja)}</button><button type="button" data-aktion="nein">${e(t.nein)}</button></div></div>`
      : kessel.schalterHinweis
        ? `<div class="eta-frage" role="status"><span>${e(kessel.schalterHinweis)}</span></div>`
      : kessel.plan && kessel.abbrechen
        ? `<div class="eta-frage"><span>${e(kessel.plan.text)}</span><div><button type="button" data-aktion="plan">${e(t.plan_abbrechen)}</button></div></div>`
        : kessel.bild !== "entaschen" && kessel.entaschen.some((taste) => taste.vorgemerkt)
          ? `<div class="eta-frage" role="status"><span>${e(t.entaschen_vorgemerkt)}</span></div>`
          : "";
    return `<div class="eta-bedienung">${frage}<div class="eta-knoepfe">${knoepfe.join("")}</div></div>`;
  }

  /**
   * Die Tasten der Betriebsart, darüber die Frage nach der Dauer. Was bis zur
   * nächsten Schaltzeit gilt, steht nur in der Kachel dabei (mitStand): Sonst
   * nennt es schon die Zeile unter dem Namen des Heizkreises.
   */
  _modi(heizkreis, anlage, mitStand = false) {
    const t = this._t;
    if (!anlage.schreiben || !heizkreis.modus) return "";
    const { id, wert, auswahl } = heizkreis.modus;
    const bis = (modus) => (auswahl?.includes(MODI_BIS[modus]?.[0]) ? MODI_BIS[modus] : null);
    const offen = this._modusFrage?.id === id && bis(this._modusFrage.modus) ? this._modusFrage.modus : null;
    const laeuft = Object.keys(MODI_BIS).find((modus) => MODI_BIS[modus][0] === wert);
    const wahl = (option, text) => `<button type="button" data-aktion="modus-wahl" data-ziel="${e(id)}" data-modus="${option}">${e(text)}</button>`;
    const frage = offen
      ? `<div class="eta-frage eta-dauer" role="group" aria-label="${e(`${t[`frage_${offen}`]} ${heizkreis.name}`)}"><span>${e(t[`frage_${offen}`])}</span><div>${wahl(bis(offen)[0], t[bis(offen)[1]])}${wahl(offen, t.dauernd)}</div></div>`
      : laeuft && mitStand ? `<div class="eta-frage" role="status"><span>${e(t[`modus_${wert}`])}</span></div>` : "";
    const name = (modus) => t[`taste_${modus}`] || t[`modus_${modus}`];
    return `${frage}<div class="eta-modi" role="group" aria-label="${e(t.betriebsart)} ${e(heizkreis.name)}">${MODI.filter(([modus]) => !auswahl || auswahl.includes(modus)).map(([modus, symbol]) => `<button type="button" class="eta-modus" data-aktion="modus" data-ziel="${e(id)}" data-modus="${modus}" ${bis(modus) ? `data-dauer aria-expanded="${offen === modus}"` : ""} aria-pressed="${wert === modus || laeuft === modus}">${ICON[symbol]}<span>${e(name(modus))}</span></button>`).join("")}</div>`;
  }

  /**
   * Raum Soll mit zwei Tasten - nur mit Thermostat, siehe _stufen.
   */
  _raumSoll(h, anlage) {
    const t = this._t;
    if (!anlage.schreiben || !h.soll || !h.thermostat) return "";
    return this._stufen(t.raum_soll, h.name, { id: h.thermostat, ...h.soll }, { nachkomma: 1, einheit: "°C", weniger: t.kaelter, mehr: t.waermer });
  }

  /** Woran das Bild einer externen Anforderung zeigt, ob sie etwas anfordert und ob Wärme fließt. */
  _externMerkmale(x) {
    return `${x.fordert ? "data-fordert" : ""} ${x.pumpt ? "data-aktiv" : ""}`;
  }

  /** Was der Heizkreis gerade tut. Das Zeitprogramm zählt nur, solange er ihm folgt. */
  _heizkreisStatus(h) {
    const t = this._t;
    if (h.modus?.wert === "aus") return t.aus;
    if (h.heizt) return t.heizt;
    const gewaehlt = t[`taste_${h.modus?.wert?.split("_")[0]}`];
    if (gewaehlt) return gewaehlt;
    return h.programm ? h.programm.text : t.aus;
  }

  /** Betriebsart und Status in einer Zeile, ohne dasselbe Wort zweimal zu nennen. */
  _heizkreisStand(h) {
    const modus = h.modus ? this._t[`modus_${h.modus.wert}`] || "" : "", status = this._heizkreisStatus(h);
    return modus === status || modus.startsWith(`${status}:`) ? [modus] : [modus, status];
  }

  _umlauf(w, an) {
    return w ? { ...w, html: `${an ? ICON.umlaufAn : ICON.umlauf}${e(w.text)}` } : null;
  }

  _pufferBild(p, breite, hoehe) {
    const grade = p.fuehler.map((f) => f.n);
    const zeilen = p.fuehler.length;
    const mindest = Math.max(hoehe, zeilen * 26) + (p.kombi ? 44 : 0);
    const kombi = p.kombi ? p.kombi.temperatur : null;
    return this._figur(p, tank(grade.length ? grade : [null], p.fuehler.map((f) => f.text), { laedt: p.laedt, kombi, silber: p.silber }), breite, `--tankhoehe:${mindest}px`);
  }

  _warmwasserBild(w, breite) {
    return this._figur(w, w.bauart === "fwm" ? fwmBild() : speicherBild(w.temperatur?.n ?? null, w.laedt), breite);
  }

  /** Was beim Warmwasser gerade geschieht, und ob es dafür arbeitet - für Schild und Punkt. */
  _warmwasserStatus(w) {
    const t = this._t;
    const arbeitet = w.laedt || w.fliesst;
    if (w.zapft) return [t.zapfung, true];
    if (w.zustand && w.zustand.roh) return [w.zustand.text, arbeitet];
    if (w.bauart === "fwm" && w.zirkuliert) return [t.zirkulation_laeuft, true];
    return [w.laedt ? t.laden : t.bereit, arbeitet];
  }

  _warmwasserMerkmale(w) {
    return `${w.fliesst ? "data-fliesst" : ""} ${w.zapft ? "data-zapft" : ""} ${w.laedt && w.bauart !== "fwm" ? "data-aktiv" : ""}`;
  }

  /* Ansicht: Kacheln */

  _kacheln(anlage) {
    const t = this._t;
    const kachel = (teil, merkmale, kopf, inhalt) => {
      const klappt = haeltZurueck(teil);
      return `<article class="eta-kachel" data-art="${teil.art}" ${teil.meldungen.length ? "data-meldung" : ""} ${merkmale}><header class="eta-kachelkopf" ${klappt ? this._aufklappen(teil) : ""}><h3>${this._meldezeichen(teil)}${e(teil.name)}</h3><span class="eta-kopf-rechts">${kopf}${this._knoepfe(teil)}${klappt ? ICON.pfeil : ""}</span></header>${this._teilmeldung(teil, anlage)}${inhalt}</article>`;
    };
    const zeichnen = {
      kessel: (k) => kachel(k, this._kesselMerkmale(k), k.zustand ? this._chip(k.zustand.text, k.bild !== "aus" && k.bild !== "stoerung", k.bild === "stoerung" ? "stoer" : "") : "", `
        <div class="eta-buehne" ${this._info(k.temperatur)}>${this._kesselFigur(k, 90)}${this._haupt(t.kesseltemperatur, k.temperatur, k.soll ? `${t.soll} ${k.soll.text}` : "")}</div>
        ${this._zeilen([...k.brenner, ...k.zeilen], k)}
        ${k.asche ? `<div class="eta-messung" ${this._info(k.ascheStatus || k.asche)}><div class="eta-messung-kopf"><span>${e(t.aschebox)}</span><b>${k.ascheFaellig ? `<span class="eta-warnzeichen">${ICON.warn}</span>` : ""}${e((k.ascheStatus || k.asche).text)}</b></div>${k.ascheAnteil === null ? "" : `<div class="eta-balken" ${k.ascheFaellig ? 'data-art="warn"' : ""}><i style="width:${(k.ascheAnteil * 100).toFixed(1)}%"></i></div>`}${k.ascheVoll ? `<span class="eta-neben">${e(t.aschebox_voll.replace("{datum}", k.ascheVoll.text))}</span>` : ""}</div>` : ""}
        ${this._bedienung(k, anlage)}`),
      puffer: (p) => kachel(p, "", p.zustand ? this._chip(p.zustand.text, p.laedt) : "", `
        <div class="eta-buehne" ${this._info(p.ladung || p.fuehler[0])}>${this._pufferBild(p, 112, 208)}${p.ladung ? this._haupt(t.ladezustand, p.ladung) : p.fuehler.length ? this._haupt(t.oben, p.fuehler[0]) : ""}</div>
        ${this._zeilen([...(p.kombi ? [[t.warmwasser, p.kombi.temperatur], [t.warmwasser_zustand, p.kombi.zustand]] : []), ...(p.ladung && p.fuehler.length ? [[t.oben, p.fuehler[0]], ...(p.fuehler.length > 1 ? [[t.unten, p.fuehler[p.fuehler.length - 1]]] : [])] : []), [t.ladepumpe, p.ladepumpe]], p)}`),
      warmwasser: (w) => kachel(w, this._warmwasserMerkmale(w), this._chip(...this._warmwasserStatus(w)), `
        <div class="eta-buehne" ${this._info(w.temperatur)}>${this._warmwasserBild(w, 128)}${this._haupt(w.bauart === "fwm" ? t.temperatur_modul : t.speichertemperatur, w.temperatur)}</div>
        ${this._zeilen([[t.ladepumpe, w.ladepumpe], [t.durchfluss, w.durchfluss], [t.zirkulation, this._umlauf(w.zirkulation, w.zirkuliert)]], w)}`),
      heizkreis: (h) => kachel(h, h.heizt ? "data-aktiv" : "", this._chip(this._heizkreisStatus(h), h.heizt), `
        <div class="eta-buehne" ${h.thermostat && !this._nurAnsehen ? `data-info="${e(h.thermostat)}" tabindex="0" role="button"` : this._info(h.vorlauf)}>${this._figur(h, h.boden ? fussbodenBild() : heizkreisBild(), 132)}${this._haupt(t.vorlauf, h.vorlauf)}</div>
        ${this._zeilen([[t.raum, h.raum && h.raumSoll && !(anlage.schreiben && h.soll) ? { ...h.raum, text: `${h.raum.text} · ${t.soll} ${h.raumSoll}` } : h.raum], [t.zeitprogramm, h.programm], [t.anforderung, h.anforderung]], h)}
        ${this._raumSoll(h, anlage)}
        ${this._modi(h, anlage, true)}`),
      lager: (l) => kachel(l, l.foerdert ? "data-foerdert" : "", l.mangel ? this._chip(l.mangel, false, "warn") : l.zustand ? this._chip(l.zustand.text, l.foerdert) : "", `
        <div class="eta-buehne" ${this._info(l.vorrat)}>${this._figur(l, lagerBild(l.fuellung), 118)}${this._haupt(t.vorrat, l.vorrat, l.anteil !== null && l.maximum ? `${Math.round(l.anteil * 100)} % ${t.von} ${l.maximum.text}` : "")}</div>
        ${l.anteil === null ? "" : `<div class="eta-messung"><div class="eta-balken" data-art="${l.niedrig ? "warn" : "pellet"}"><i style="width:${(l.anteil * 100).toFixed(1)}%"></i>${l.warnAnteil === null ? "" : `<u style="left:${(l.warnAnteil * 100).toFixed(1)}%"></u>`}</div></div>`}
        ${this._zeilen([[t.reicht_bis, l.reichtBis], [t.bestellen_bis, l.bestellenBis], [t.verbrauch_heute, l.heute], [t.warnung_ab, l.warnung]], l)}`),
      hackgutlager: (l) => kachel(l, l.foerdert ? "data-foerdert" : "", this._chip(l.aktiv ? t.in_betrieb : t.aus, l.aktiv), `
        <div class="eta-buehne" ${this._info(l.heute || l.austragung || l.stoker)}>${this._figur(l, hackgutBild(), 118)}${l.heute ? this._haupt(t.richtwert_heute, l.heute) : ""}</div>
        ${this._zeilen([[t.austragung, l.austragung], [t.stoker, l.stoker]], l)}`),
      solar: (s) => kachel(s, `${s.aktiv ? "data-aktiv" : ""} ${s.felder}`, this._chip(s.zustand?.text || (s.aktiv ? t.liefert : t.aus), s.aktiv, s.stoerung ? "stoer" : ""), `
        <div class="eta-buehne" ${this._info(s.haupt)}>${this._figur(s, solarBild(), 132)}${this._haupt(s.leistung ? t.leistung : s.erster, s.haupt)}</div>
        ${this._zeilen([[s.erster, s.leistung ? s.kollektor : null], [s.zweiter, s.kollektor2], [t.ertrag_heute, s.heute]], s)}`),
      pvm: (p) => kachel(p, p.aktiv ? "data-aktiv" : "", this._chip(p.zustand?.text || (p.aktiv ? t.heizt : t.aus), p.aktiv), `
        <div class="eta-buehne" ${this._info(p.leistung)}>${this._figur(p, pvmBild(), 98)}${this._haupt(t.heizstab, p.leistung)}</div>
        ${this._zeilen([[t.speicher_oben, p.oben], [t.ertrag_heute, p.heute]], p)}`),
      partikelabscheider: (a) => kachel(a, a.aktiv ? "data-aktiv" : "", this._chip(a.zustand || (a.aktiv ? t.in_betrieb : t.aus), a.aktiv, a.stoerung ? "stoer" : ""), `
        <div class="eta-buehne" ${this._info(a.spannung || a.strom)}>${this._figur(a, abscheiderBild(a.netzteile, a.bauform), 104)}${this._haupt(t.hochspannung, a.spannung)}</div>
        ${this._zeilen(a.netzteile.length > 1 ? a.netzteile.map((n) => [n.name, n.spannung || n.strom ? { ...(n.spannung || n.strom), text: [n.spannung?.text, n.strom?.text].filter(Boolean).join(" · ") } : null]) : [[t.strom, a.strom]], a)}`),
      brenner: (b) => kachel(b, b.aktiv ? "data-aktiv" : "", this._chip(b.status, b.aktiv, b.stoerung ? "stoer" : ""), `
        <div class="eta-buehne" ${this._info(b.ungemessen ? b.zustand : b.temperatur || b.anforderung)}>${this._figur(b, b.erzeuger.bild(), 96)}${b.ungemessen ? this._haupt(t.anforderung, b.anforderung) : this._haupt(t.temperatur, b.temperatur)}</div>
        ${this._zeilen([[t.anforderung, b.ungemessen ? null : b.anforderung], [t.leistung_soll, b.leistung]], b)}`),
      fremdwaerme: (w) => kachel(w, w.heizt ? "data-aktiv" : "", this._chip(w.zustand?.text || (w.heizt ? t.heizt : t.aus), w.heizt, w.stoerung ? "stoer" : ""), `
        <div class="eta-buehne" ${this._info(w.temperatur || w.zustand)}>${this._figur(w, w.erzeuger.bild(), 96)}${this._haupt(t.temperatur, w.temperatur)}</div>
        ${this._zeilen([[t.ladepumpe, w.ladepumpe], [t.speichertemperatur, w.speicher]], w)}`),
      fremderzeuger: (w) => kachel(w, w.brennt ? "data-aktiv" : "", this._chip(w.zustand.text, w.brennt), `
        <div class="eta-buehne" ${this._info(w.temperatur || w.melder)}>${this._figur(w, w.erzeuger.bild(), 96)}${w.temperatur ? this._haupt(t.temperatur, w.temperatur) : this._haupt(t.zustand, { zahl: w.zustand.text, einheit: "" })}</div>
        ${this._zeilen([[t.schalter, w.temperatur ? w.quelle : null], [t.kessel, w.sperre]], w)}
        ${this._ofenStellen(w)}`),
      fernleitung: (f) => kachel(f, f.pumpt ? "data-pumpt" : "", this._chip(f.status, f.pumpt, f.stoerung ? "stoer" : ""), `
        <div class="eta-buehne" ${this._info(f.pumpe)}>${this._figur(f, fernBild(), 132)}${this._haupt(t.fernpumpe, f.pumpe)}</div>
        ${this._zeilen([], f)}`),
      externe_anforderung: (x) => kachel(x, this._externMerkmale(x), this._chip(x.status, x.fordert, x.stoerung ? "stoer" : ""), `
        <div class="eta-buehne" ${this._info(x.angefordert || x.anforderung || x.zustand)}>${this._figur(x, externBild(), 124)}${x.angefordert ? this._haupt(t.angefordert, x.angefordert) : x.anforderung ? this._haupt(t.anforderung, x.anforderung) : this._haupt(t.zustand, { zahl: x.status, einheit: "" })}</div>
        ${this._zeilen([[t.pumpe, x.pumpe]], x)}
        ${this._stellen(x, anlage)}`),
    };
    return `${this._kopf(anlage)}<div class="eta-raster">${anlage.teile.map((teil) => zeichnen[teil.art](teil)).join("")}</div>`;
  }

  /* Ansicht: Anlagenbild */

  /**
   * Stellt die Teile in Spalten: links die Erzeuger, dann je Stufe, was
   * an der vorigen hängt. Die Leitungen dazu merkt sich die Karte in
   * _kanten und misst sie nach dem Zeichnen aus, siehe _leitungen. In
   * einer Spalte steht oben, was an dem oberen Teil der vorigen hängt -
   * so kreuzen sich die Leitungen möglichst wenig. Was der Nutzer in den
   * Einstellungen in eine Reihenfolge gezogen hat, steht davor. Solar
   * rückt im breiten Bild von selbst nach oben (Klasse oben), in der
   * schmalen Liste folgt es dem Kessel - außer, in seiner Spalte ist
   * etwas gezogen: Dann gilt dort überall dieselbe Reihenfolge. Jede
   * Verbindung ist genau eine Linie, der Vorlauf. Den Rücklauf zeigt die
   * Karte nur dort, wo er ein Gerät verlässt, siehe _leitungen.
   *
   * Lädt Solar einen Warmwasserspeicher (ziele, gewählt unter
   * Konfigurieren), steht sie unter dem Teil, an dem der Speicher hängt,
   * und ihre Leitung geht unten in ihn hinein - so kreuzt sie keine
   * andere. Mit Umschaltventil lädt sie mehrere: Die Leitung teilt sich
   * dann vor dem Speicher und führt auch von rechts unten in den Puffer.
   * Welchen sie gerade lädt, meldet die Anlage nicht; bewegt sind alle,
   * solange die Kollektorpumpe läuft.
   */
  _bild(anlage) {
    const t = this._t;
    const nachId = Object.fromEntries(anlage.teile.map((teil) => [teil.id, teil]));
    const erzeugt = (teil) => ["solar", "pvm", "brenner", "fremdwaerme", "fremderzeuger"].includes(teil.art);
    const ladbar = (teil, ziel) => Boolean(ziel) && ziel !== teil && (ziel.art === "puffer" || (teil.art === "solar" && ziel.art === "warmwasser"));
    const ladeziele = (teil) => (Array.isArray(teil.ziele) ? teil.ziele : [teil.von]).filter((id) => ladbar(teil, id ? nachId[id] : null));
    const speicherZiel = (teil) => (teil.art === "solar" ? ladeziele(teil).find((id) => nachId[id].art === "warmwasser") : undefined);
    const quelle = (teil) => {
      if (erzeugt(teil)) return ladeziele(teil)[0] || null;
      const von = teil.von ? nachId[teil.von] : null;
      if (!von || von === teil) return null;
      return Boolean(AUS[von.art]) && !erzeugt(von) && !istLager(von) ? teil.von : null;
    };
    const tiefe = (teil, schutz = 0) => {
      if (teil.art === "kessel" || teil.art === "partikelabscheider" || schutz > 20) return 0;
      if (istLager(teil)) return -1;
      const von = speicherZiel(teil) || quelle(teil);
      if (erzeugt(teil)) return von ? tiefe(nachId[von], schutz + 1) - 1 : 0;
      return von ? tiefe(nachId[von], schutz + 1) + 1 : 1;
    };
    const anschluss = (teil) => {
      const ziele = erzeugt(teil) ? ladeziele(teil) : [quelle(teil)].filter(Boolean);
      const mehrere = anlage.teile.filter((x) => x.art === "puffer" || x.art === "fernleitung").length > 1;
      return mehrere && ziele.length && nachId[ziele[0]].art !== "kessel" ? `<span class="eta-anschluss"> · ${e(t.an_teil)} ${e(ziele.map((id) => nachId[id].name).join(", "))}</span>` : "";
    };
    /** Mehrere Fernleitungen stehen flach untereinander wie Heizkreise, damit das Bild nicht zu hoch wird. Hängt hinter einer noch etwas, bleibt sie groß: Ihre Leitung geht rechts weiter. */
    const endet = (teil) => teil.art === "fernleitung" && anlage.teile.filter((x) => x.art === "fernleitung").length > 1 && !anlage.teile.some((x) => quelle(x) === teil.id);
    const immer = this._konfig.eigene_im_bild === "immer";
    const fest = (teil) => (immer ? teil.eigene.filter(([, , spaeter]) => !spaeter) : []);
    const beimTipp = (teil) => (immer ? teil.eigene.filter(([, , spaeter]) => spaeter) : teil.eigene);
    const eigenZeilen = (teil) => fest(teil).map(([name, w]) => `<span class="eta-neben eta-eigen" ${this._info(w)}>${e(name)} <b>${e(w.text)}</b></span>`).join("");
    const eigenListe = (teil) => (beimTipp(teil).length ? `<dl class="eta-kennzahlen eta-eigen">${beimTipp(teil).map(([name, w]) => `<div ${this._info(w)}><dt>${e(name)}</dt><dd>${e(w.text)}</dd></div>`).join("")}</dl>` : "");
    const klappe = (teil) => `${["heizkreis", "fremderzeuger", "externe_anforderung"].includes(teil.art) ? this._stellen(teil, anlage) : ""}${eigenListe(teil)}`;
    const schild = (teil, w, neben, text = null, wort = false, mehr = "") => {
      const knoepfe = this._knoepfe(teil);
      return `<div class="eta-schild">${this._meldezeichen(teil)}<span class="eta-name">${e(teil.name)}${knoepfe ? `<span class="eta-knopfreihe">${knoepfe}</span>` : ""}</span><span class="eta-zahl${wort ? " wort" : ""}">${e(text ?? (w ? w.zahl : "–"))}<small>${e(text === null && w ? w.einheit : "")}</small></span><span class="eta-neben">${e(neben)}${erzeugt(teil) ? "" : anschluss(teil)}</span>${mehr}${eigenZeilen(teil)}</div>`;
    };
    const station = (teil, klasse, merkmale, info, bild, text) => {
      const inhalt = info.includes('data-aktion="aufklappen"') ? "" : klappe(teil);
      const offen = this._offen === teil.id;
      const tipp = inhalt ? `data-aktion="aufklappen" data-teil="${teil.id}" tabindex="0" role="button" aria-expanded="${offen}"` : info;
      const rohre = [kanten.some((k) => k.geraet && k.nach === teil.id) ? "data-zulauf" : "", kanten.some((k) => k.von === teil.id) ? "data-abgang" : "", vonSolar.has(teil.id) ? "data-belegt" : ""].join(" ");
      return `<div class="eta-station ${klasse}" data-id="${teil.id}" data-art="${teil.art}" ${teil.meldungen.length ? "data-meldung" : ""} ${merkmale} ${rohre} ${tipp}>${bild}${text}</div>${inhalt && offen ? `<div class="eta-klappe eta-inline">${inhalt}</div>` : ""}`;
    };
    const kanten = [];
    /** Speicher, die Solar unten lädt, siehe EIN.solarspeicher. Ihr Rücklauf hat dort keinen Platz. */
    const vonSolar = new Set(anlage.teile.map(speicherZiel).filter(Boolean));
    const rang = { solar: 1, kessel: 0, partikelabscheider: 0.5, brenner: 2, fremdwaerme: 2, fremderzeuger: 2, pvm: 3, lager: 0, hackgutlager: 0, fernleitung: 0, puffer: 1, heizkreis: 2, externe_anforderung: 2.5, warmwasser: 3 };

    const zeichnen = {
      lager: (l) => station(l, "", l.foerdert ? "data-foerdert" : "", this._info(l.vorrat), this._figur(l, lagerBild(l.fuellung), 128), schild(l, l.vorrat, [l.mangel, l.reichtBis ? `${t.reicht_bis} ${l.reichtBis.text}` : ""].filter(Boolean).join(" · "))),
      hackgutlager: (l) => station(l, "", l.foerdert ? "data-foerdert" : "", this._info(l.heute || l.austragung || l.stoker), this._figur(l, hackgutBild(), 128), schild(l, l.heute, l.heute ? t.richtwert_heute : "", l.heute ? null : l.aktiv ? t.in_betrieb : t.aus, !l.heute)),
      kessel: (k) => {
        const brenner = k.brenner.map(([name, w]) => `<span class="eta-neben" ${this._info(w)}>${e(name)}: ${e(w.text)}</span>`).join("");
        const neben = [k.gesperrt, brenner ? "" : k.zustand?.text, k.soll && !k.gesperrt ? `${t.soll} ${k.soll.text}` : ""].filter(Boolean).join(" · ");
        return station(k, "", this._kesselMerkmale(k), this._info(k.temperatur), this._kesselFigur(k, 100), schild(k, k.temperatur, neben, null, false, brenner));
      },
      solar: (s, frei) => station(s, `quer links ${frei && !speicherZiel(s) ? "oben" : ""}`, `${s.aktiv ? "data-aktiv" : ""} ${s.felder}`, this._info(s.haupt), this._figur(s, solarBild(), 92), schild(s, s.haupt, s.neben)),
      pvm: (p) => station(p, "quer links", p.aktiv ? "data-aktiv" : "", this._info(p.leistung), this._figur(p, pvmBild(), 72), schild(p, p.leistung, p.heute ? `${t.heute} ${p.heute.text}` : "")),
      partikelabscheider: (a) => station(a, "quer links", a.aktiv ? "data-aktiv" : "", this._info(a.spannung || a.strom), this._figur(a, abscheiderBild(a.netzteile, a.bauform), 70), schild(a, a.spannung, [a.zustand, a.strom ? `${t.strom} ${a.strom.text}` : ""].filter(Boolean).join(" · "))),
      brenner: (b) => station(b, "quer links", b.aktiv ? "data-aktiv" : "", this._info(b.ungemessen ? b.zustand : b.temperatur || b.anforderung), this._figur(b, b.erzeuger.bild(), 72), b.ungemessen ? schild(b, null, b.neben, b.status, true) : schild(b, b.temperatur, b.neben)),
      fremdwaerme: (w) => station(w, "quer links", w.heizt ? "data-aktiv" : "", this._info(w.temperatur || w.zustand), this._figur(w, w.erzeuger.bild(), 72), schild(w, w.temperatur, w.zustand ? w.zustand.text : "")),
      fremderzeuger: (w) => {
        const stellen = klappe(w), offen = this._offen === w.id;
        const tipp = stellen ? `data-aktion="aufklappen" data-teil="${w.id}" tabindex="0" role="button" aria-expanded="${offen}"` : this._info(w.temperatur || w.melder);
        const text = schild(w, w.temperatur, [w.temperatur ? w.zustand.text : "", w.sperre?.an ? `${t.kessel} ${t.gesperrt.toLowerCase()}` : ""].filter(Boolean).join(" · "), w.temperatur ? null : w.zustand.text);
        return `${station(w, "quer links", w.brennt ? "data-aktiv" : "", tipp, this._figur(w, w.erzeuger.bild(), 72), text)}${stellen && offen ? `<div class="eta-klappe eta-inline">${stellen}</div>` : ""}`;
      },
      puffer: (p) => station(p, "", p.kombi ? "data-kombi" : "", this._info(p.ladung || p.fuehler[0]), this._pufferBild(p, 118, 236), schild(p, p.ladung || p.fuehler[0], [p.zustand?.text, p.kombi ? `${t.warmwasser} ${p.kombi.temperatur.text}` : ""].filter(Boolean).join(" · "))),
      fernleitung: (f) => {
        const text = schild(f, null, f.pumpe ? `${t.fernpumpe} ${f.pumpe.text}` : "", f.status, true);
        return endet(f)
          ? station(f, "quer", f.pumpt ? "data-pumpt" : "", this._info(f.zustand || f.pumpe), this._figur(f, fernBild(), 96), text)
          : station(f, "", f.pumpt ? "data-pumpt" : "", this._info(f.zustand || f.pumpe), this._figur(f, fernBild(), 156), text);
      },
      externe_anforderung: (x) => station(x, "quer", this._externMerkmale(x), this._info(x.zustand || x.anforderung), this._figur(x, externBild(), 96), schild(x, null, [x.angefordert ? `${t.angefordert} ${x.angefordert.text}` : "", x.pumpe ? `${t.pumpe} ${x.pumpe.text}` : ""].filter(Boolean).join(" · "), x.status, true)),
      heizkreis: (h) => {
        const stellen = klappe(h), offen = this._offen === h.id;
        const tipp = stellen
          ? `data-aktion="aufklappen" data-teil="${h.id}" tabindex="0" role="button" aria-expanded="${offen}"`
          : h.thermostat && !this._nurAnsehen ? `data-info="${e(h.thermostat)}" tabindex="0" role="button"` : this._info(h.vorlauf);
        const bild = this._figur(h, h.boden ? fussbodenBild() : heizkreisBild(), 96);
        const text = schild(h, h.vorlauf, this._heizkreisStand(h).filter(Boolean).join(" · "));
        return `${station(h, "quer", h.heizt ? "data-aktiv" : "", tipp, bild, text)}${stellen && offen ? `<div class="eta-klappe eta-inline">${stellen}</div>` : ""}`;
      },
      warmwasser: (w) => station(w, "quer", this._warmwasserMerkmale(w), this._info(w.temperatur), this._warmwasserBild(w, 96), schild(w, w.temperatur, [this._warmwasserStatus(w)[0], w.zirkulation ? `${t.zirkulation} ${w.zirkulation.text}` : ""].filter(Boolean).join(" · "))),
    };

    /**
     * Eine Leitung. farben: womit sie beginnt und womit sie ankommt. geraet:
     * Sie versorgt ein Gerät, dann zeichnet _leitungen auch dessen Rücklauf,
     * ruecklauf ist sein Ansatz. belegt: Dort kommt schon Solar an.
     */
    const kante = (von, nach, art, aktiv, aus, ein, weitere = {}) => kanten.push({ von, nach, art, aktiv, aus, ein, weg: null, farben: [null, null], geraet: false, ruecklauf: null, belegt: vonSolar.has(nach), ...weitere });
    const gibtAb = (teil) => vorlauffarbe(abgabe(teil, anlage.teile));
    const mittlere = (teil) => ["brenner", "fremdwaerme", "fremderzeuger"].includes(teil.art);
    const einMitte = (teil, von) => {
      const reihe = anlage.teile.map((x, platz) => ({ x, platz })).filter(({ x }) => mittlere(x) && quelle(x) === von).sort((a, b) => anlage.gewaehlt(a.x) - anlage.gewaehlt(b.x) || a.platz - b.platz).map(({ x }) => x.id);
      return [0, reihe.length < 2 ? 0.6 : 0.46 + (0.28 * reihe.indexOf(teil.id)) / (reihe.length - 1)];
    };
    const bauform = (teil) => (teil.art === "warmwasser" ? teil.bauart : teil.boden ? "fussboden" : teil.art);
    const ausgang = (teil) => (teil.art === "kessel" ? amKessel(teil, "aus") : AUS[teil.art]);
    const aktiv = (teil) => Boolean(teil.laedt || teil.heizt || teil.pumpt || teil.fliesst);
    for (const teil of anlage.teile) {
      const von = quelle(teil);
      if (istLager(teil) && nachId.kessel) kante(teil.id, "kessel", "pellets", teil.foerdert, AUS[teil.art], amKessel(nachId.kessel, "ein"), { weg: { fall: gehaeuse(nachId.kessel).fall } });
      if (!von || istLager(teil) || teil.art === "kessel") continue;
      const speicher = speicherZiel(teil);
      if (speicher) {
        const weg = { ueber: [teil.id, quelle(nachId[speicher])].filter(Boolean), bis: speicher };
        for (const ziel of ladeziele(teil)) kante(teil.id, ziel, "heiss", teil.aktiv, AUS.solar, nachId[ziel].art === "warmwasser" ? EIN.solarspeicher : EIN.solarpuffer, { weg, farben: [gibtAb(teil), gibtAb(teil)] });
      } else if (erzeugt(teil)) {
        kante(teil.id, von, "heiss", teil.aktiv, teil.erzeuger?.aus || AUS[teil.art], { solar: [0, 0.14], pvm: [0, 0.88] }[teil.art] || einMitte(teil, von), { farben: [gibtAb(teil), gibtAb(teil)] });
      } else {
        const vomKessel = nachId[von].art === "kessel" && teil.art === "puffer", farben = [gibtAb(nachId[von]), vorlauffarbe(teil.zulauf)];
        kante(von, teil.id, "heiss", vomKessel ? nachId[von].brennt : aktiv(teil), ausgang(nachId[von]), vomKessel ? [0, 0.27] : EIN[bauform(teil)], { farben, geraet: teil.art !== "puffer", ruecklauf: RUECKLAUF[bauform(teil)] });
      }
    }
    this._kanten = kanten;

    const verteilt = anlage.teile.map((teil, platz) => ({ teil, platz, spalte: tiefe(teil) }));
    const stelle = {};
    const vorher = (x) => (erzeugt(x.teil) || !quelle(x.teil) ? 0 : stelle[quelle(x.teil)] ?? 0);
    const spalten = [...new Set(verteilt.map((x) => x.spalte))].sort((a, b) => a - b).map((nr) => {
      const inSpalte = verteilt.filter((x) => x.spalte === nr);
      const frei = inSpalte.every((x) => anlage.gewaehlt(x.teil) === Infinity);
      const stufe = (x) => (speicherZiel(x.teil) ? 9 : !frei && x.teil.art === "solar" ? -1 : rang[x.teil.art]);
      const drin = inSpalte.sort((a, b) => anlage.gewaehlt(a.teil) - anlage.gewaehlt(b.teil) || vorher(a) - vorher(b) || stufe(a) - stufe(b) || a.platz - b.platz);
      drin.forEach((x, i) => {
        stelle[x.teil.id] = i;
      });
      const quer = drin.every((x) => ["heizkreis", "warmwasser", "externe_anforderung"].includes(x.teil.art) || endet(x.teil));
      return `<div class="eta-spalte ${quer ? "eta-verbraucher" : ""}">${drin.map((x) => zeichnen[x.teil.art](x.teil, frei)).join("")}</div>`;
    });
    const kessel = nachId.kessel;
    const kennzahlen = kessel ? [...kessel.zeilen.filter(([name]) => name !== t.kessel_sperre), [t.aschebox, kessel.ascheStatus || kessel.asche], [t.aschebox_voll_am, kessel.ascheVoll]].filter(([, w]) => w) : [];
    const fuss = this._bedienung(kessel, anlage);
    const offener = anlage.teile.find((teil) => teil.id === this._offen);
    const stellen = offener ? klappe(offener) : "";
    return `${this._kopf(anlage)}<section class="eta-kachel eta-szene">
      <div class="eta-bild"><svg class="eta-leitungen" aria-hidden="true" data-fest></svg>${spalten.join("")}</div>
      ${stellen ? `<div class="eta-stellen"><b>${e(offener.name)}</b>${stellen}<button type="button" class="eta-rund zu" data-aktion="aufklappen" data-teil="${offener.id}" aria-label="${e(t.schliessen)}">${ICON.zu}</button></div>` : ""}
      ${kennzahlen.length || fuss ? `<div class="eta-szenenfuss"><dl class="eta-kennzahlen">${kennzahlen.map(([name, w]) => `<div ${this._info(w)}><dt>${e(name)}</dt><dd>${e(w.text)}</dd></div>`).join("")}</dl>${fuss}</div>` : ""}
    </section>`;
  }

  /**
   * Misst aus, wo die Zeichnungen stehen, und legt die Leitungen
   * dazwischen, möglichst ohne Kreuzung, siehe spurenLegen. Passt das Bild nicht in die Breite, rückt es erst enger
   * zusammen und wird dann zur Liste mit einer Leitung am Rand.
   *
   * Ob es passt, hängt an der Breite der Karte und an den Texten: Ein
   * längerer Zustand macht seine Spalte breiter. Neu entschieden wird
   * deshalb nur, wenn sich eines von beiden ändert - Ziffern zählen
   * nicht, sie sind alle gleich breit. Sonst spränge die Bewegung der
   * Leitung in der Liste bei jedem neuen Messwert. Die Leitungen selbst
   * werden jedes Mal nachgemessen und nur neu gezeichnet, wenn sie
   * anders verlaufen.
   *
   * Eine Leitung, durch die Wärme fließt, ist rot, umso kräftiger, je
   * wärmer sie ist, siehe vorlauffarbe. Sie beginnt in der Farbe ihrer
   * Quelle, so passen alle zusammen, die ein Stück gemeinsam laufen. Zum
   * Heizkreis wechselt sie hinter dem Abzweig zur Farbe seines Vorlaufs.
   *
   * Zu jedem Gerät, das versorgt wird, gehört sein Rücklauf: aus denselben
   * Rohren, blau, und nach links wird er durchsichtig. Er reicht höchstens
   * bis vor die nächste senkrechte Leitung. In der Liste laufen alle
   * Leitungen über eine Schiene am Rand: von der Höhe der Quelle bis zum
   * Ziel, zu einem Gerät noch das Stück hinüber, siehe anDerSchiene.
   *
   * Eine Leitung mit fall kommt von oben an: Sie läuft so viele Pixel über
   * ihrem Ziel und fällt dann hinein. So erreicht das Hackgut das
   * Kugelgelenk und die Pellets die Rohre auf dem Kessel.
   */
  _leitungen(neuMessen) {
    const bild = this._wurzel.querySelector(".eta-bild");
    if (!bild) {
      this._bedarf = "";
      this._rohre = "";
      return;
    }
    const svg = bild.querySelector(".eta-leitungen");
    const breite = Math.round(bild.getBoundingClientRect().width);
    if (!breite) return;
    const stationen = [...bild.querySelectorAll(".eta-station")];
    const bedarf = `${breite}|${stationen.length}|${bild.textContent.replace(/\d/g, "0")}`;
    if (neuMessen || bedarf !== this._bedarf) {
      this._bedarf = bedarf;
      bild.removeAttribute("data-schmal");
      bild.removeAttribute("data-dicht");
      if (bild.scrollWidth > bild.clientWidth + 1) {
        bild.setAttribute("data-dicht", "");
        if (bild.scrollWidth > bild.clientWidth + 1) {
          bild.removeAttribute("data-dicht");
          bild.setAttribute("data-schmal", "");
        }
      }
    }
    const rahmen = bild.getBoundingClientRect();
    const anker = (id, [fx, fy]) => {
      const figur = bild.querySelector(`[data-id="${id}"] .eta-figur`);
      if (!figur) return null;
      const r = figur.getBoundingClientRect();
      return [r.left - rahmen.left + r.width * fx, r.top - rahmen.top + r.height * fy];
    };
    const rand = (id) => {
      const station = bild.querySelector(`.eta-station[data-id="${id}"]`);
      return station ? station.getBoundingClientRect().right - rahmen.left : -Infinity;
    };
    const spalten = [...bild.querySelectorAll(".eta-spalte")];
    const spalte = (id) => spalten.findIndex((el) => el.querySelector(`.eta-station[data-id="${id}"]`));
    /** Die Lücke, in der eine Leitung senkrecht läuft: hinter ihrer Quelle. Von Solar zum Warmwasser führt sie unter allem hindurch bis vor den Warmwasserspeicher. */
    const verlauf = (kante, p, q) => {
      const ziel = kante.weg?.bis && anker(kante.weg.bis, EIN.solarspeicher), links = ziel ? Math.max(p[0], ...kante.weg.ueber.map(rand)) : p[0];
      return ziel && ziel[0] > links
        ? { gasse: spalte(kante.weg.bis) - 1, links, rechts: ziel[0], zurueck: q[0] <= links, mitte: links + (ziel[0] - links) * 0.2 }
        : { gasse: spalte(kante.von), links: p[0], rechts: q[0], zurueck: false, mitte: (p[0] + q[0]) / 2 };
    };
    const schmal = bild.hasAttribute("data-schmal");
    let wege = [];
    /** In der Liste führen alle Leitungen über die Schiene, zu einem Gerät noch das Stück hinüber. */
    const anDerSchiene = (kante) => {
      const hinueber = kante.geraet || kante.ein === EIN.solarspeicher, rot = vorlauffarbe(null);
      const p = anker(kante.von, [0, 0.5]), q = anker(kante.nach, hinueber ? kante.ein : [0, 0.5]);
      if (p && q) wege.push({ ...kante, farben: [rot, hinueber ? kante.farben[1] : rot], ab: SCHIENE, q, hinueber, oben: Math.min(p[1], q[1]), unten: Math.max(p[1], q[1]) });
    };
    /**
     * Wo ein Weg auf der Schiene beginnt: ganz oben an dem zusammenhängenden
     * Stück, auf dem er liegt. So deckt er die anderen dort genau ab, und es
     * bleibt keine Naht. Auch die Punkte aller Wege laufen dann im selben Takt.
     * Ein Weg ohne Abzweig, den ein längerer ganz verdeckt, wird nicht gezeichnet.
     */
    const schieneLegen = () => {
      const vonUnten = [...wege].sort((a, b) => b.oben - a.oben);
      for (const w of wege) {
        const anfang = vonUnten.filter((a) => !w.aktiv || (a.aktiv && a.art === w.art)).reduce((y, a) => (a.oben < y && a.unten >= y - 1 ? a.oben : y), w.oben);
        const weg = (y) => pfad([[SCHIENE, y], [SCHIENE, w.hinueber ? w.q[1] : w.unten], ...(w.hinueber ? [w.q] : [])]);
        Object.assign(w, { anfang, ende: w.hinueber ? w.q[1] - 12 : w.unten, d: weg(anfang), punkte: weg(Math.ceil(anfang / TAKT) * TAKT) });
      }
      const verdeckt = (w) => !w.hinueber && wege.some((a) => a.aktiv === w.aktiv && (!w.aktiv || a.art === w.art) && a.anfang === w.anfang && a.ende > w.ende);
      return wege.filter((w) => !verdeckt(w));
    };
    for (const kante of this._kanten) {
      if (schmal) {
        anDerSchiene(kante);
        continue;
      }
      const q = kante.ein && anker(kante.nach, kante.ein);
      if (!q) continue;
      const [x, y, hoch = y] = kante.aus || [], fuss = kante.aus && anker(kante.von, [x, y]), p = kante.aus && anker(kante.von, [x, hoch]);
      if (p) wege.push({ ...kante, fuss, p, q, hoehe: q[1] - (kante.weg?.fall || 0), ...verlauf(kante, p, q) });
    }
    if (schmal) wege = schieneLegen();
    else spurenLegen(wege);
    if (!schmal) for (const w of wege) [w.ab, w.d] = [w.mitte, pfad([w.fuss, w.p, [w.mitte, w.p[1]], [w.mitte, w.hoehe], [w.q[0], w.hoehe], w.q])];
    wege.sort((a, b) => a.aktiv - b.aktiv || Boolean(a.hinueber) - Boolean(b.hinueber));
    const defs = [], gerundet = (n) => +n.toFixed(1);
    const rohr = (d, art, an, farbton = "") => `<path class="eta-rohr" data-art="${art}" ${an ? "data-aktiv" : ""} ${an && farbton ? `style="stroke:${farbton}"` : ""} d="${d}"/><path class="eta-rohr-schatten" data-art="${art}" d="${d}"/><path class="eta-rohr-licht" data-art="${art}" d="${d}"/>`;
    const fluss = (d) => `<path class="eta-rohr-fluss" d="${d}"/>`;
    const farbton = ({ art, aktiv, farben: [von, bis], ab, q }) => {
      if (art !== "heiss" || !aktiv || von === bis) return art === "heiss" ? bis || "" : "";
      const id = `eta-wechsel-${defs.length}`;
      defs.push(`<linearGradient id="${id}" gradientUnits="userSpaceOnUse" x1="${ab.toFixed(1)}" y1="0" x2="${q[0].toFixed(1)}" y2="0"><stop offset="0" style="stop-color:${von}"/><stop offset="1" style="stop-color:${bis}"/></linearGradient>`);
      return `url(#${id})`;
    };
    const ruecklauf = (w) => {
      if (!w.ruecklauf || w.belegt) return "";
      const [x, y] = anker(w.nach, w.ruecklauf).map(gerundet), davor = (a) => a === w || (a.mitte < x - 4 && y > Math.min(a.p[1], a.hoehe) - 10 && y < Math.max(a.p[1], a.hoehe) + 10);
      const wand = schmal ? SCHIENE : Math.max(...wege.filter(davor).map((a) => a.mitte)), ende = gerundet(x - Math.max(16, Math.min(60, x - wand - 10)));
      const id = `eta-ruecklauf-${defs.length}`, d = pfad([[x, y], [ende, y]]);
      defs.push(ausblenden(id, [ende, 0], [gerundet(x - (x - ende) * 0.2), 0], [ende - 3, y - 8, x - ende + 8, 16].map(gerundet)));
      return `<g class="eta-ruecklauf" mask="url(#${id})">${rohr(d, "kalt", w.aktiv)}${w.aktiv ? fluss(d) : ""}</g>`;
    };
    const inhalt = wege.map((w) => rohr(w.d, w.art, w.aktiv, farbton(w))).join("") + wege.filter((w) => w.aktiv).map((w) => fluss(w.punkte || w.d)).join("") + wege.map(ruecklauf).join("");
    const rohre = `<defs>${defs.join("")}</defs>${inhalt}`;
    const groesse = `0 0 ${rahmen.width.toFixed(1)} ${rahmen.height.toFixed(1)}`;
    if (svg.getAttribute("viewBox") !== groesse) svg.setAttribute("viewBox", groesse);
    if (rohre === this._rohre && Boolean(svg.childNodes.length) === Boolean(rohre)) return;
    this._rohre = rohre;
    svg.innerHTML = rohre;
  }

  /* Ansicht: Kompakt */

  /**
   * Die kompakte Ansicht: Kessel und erster Puffer oben als Zeichnung,
   * alles Übrige als Zeilen. Eigene Werte stehen als kleine Zeilen unter
   * ihrem Teil. Was davon erst beim Antippen erscheinen soll, zeigt ein
   * Tipp auf die Zeile des Teils - sie trägt dann einen Pfeil. Kessel
   * und erster Puffer haben keine Zeile; für sie steht stattdessen eine
   * kleine Zeile "mehr" da. Für einen Pfeil oben in der Zeichnung reicht
   * der Platz auf schmalen Handys nicht.
   */
  _kompakt(anlage) {
    const t = this._t;
    const kessel = anlage.teile.find((teil) => teil.art === "kessel");
    const erster = anlage.teile.find((teil) => teil.art === "puffer");
    const mehrere = anlage.teile.filter((teil) => teil.art === "puffer").length > 1;
    const meldet = (teil) => (teil?.meldungen.length ? "data-meldung" : "");
    const zeichen = (teil, symbol, an) => {
      const [tipp, marke] = this._tipp(teil);
      return `<span class="eta-symbol" ${an ? "data-an" : ""} ${tipp}>${this._meldezeichen(teil) || ICON[symbol]}${marke}</span>`;
    };
    const zeile = (symbol, an, name, neben, w, extra = "", knopf = "", teil = null, wort = false) => {
      const klappt = teil && haeltZurueck(teil);
      return `<div class="eta-reihe" ${meldet(teil)} ${klappt ? this._aufklappen(teil) : this._info(w)}>${zeichen(teil, symbol, an)}<div class="eta-reihe-text"><b>${e(name)}</b>${extra}${neben ? `<span>${e(neben)}</span>` : ""}</div><span class="eta-reihe-wert${wort ? " wort" : ""}">${e(w ? w.text : "–")}</span>${knopf}${klappt ? ICON.pfeil : ""}</div>`;
    };
    /** Eine Zeile, unter der beim Antippen aufklappt, was sich an diesem Teil stellen lässt. */
    const klappzeile = (teil, symbol, an, neben, rechts, stellen, wort = false) => {
      const offen = this._offen === teil.id;
      return `<div class="eta-reihe" ${meldet(teil)} data-aktion="aufklappen" data-teil="${teil.id}" tabindex="0" role="button" aria-expanded="${offen}">${zeichen(teil, symbol, an)}<div class="eta-reihe-text"><b>${e(teil.name)}</b>${neben ? `<span>${e(neben)}</span>` : ""}</div><span class="eta-reihe-wert${wort ? " wort" : ""}">${e(rechts)}</span>${this._knoepfe(teil)}${ICON.pfeil}</div>${offen ? `<div class="eta-klappe">${stellen}</div>` : ""}`;
    };
    const balken = (anteil, art = "") => (anteil === null ? "" : `<div class="eta-balken" ${art ? `data-art="${art}"` : ""}><i style="width:${(anteil * 100).toFixed(1)}%"></i></div>`);
    const reihen = {
      kessel: (k) => k.brenner.map(([name, w, an]) => zeile("flamme", an, name, "", w, "", "", null, true)).join(""),
      puffer: (p) =>
        (p === erster ? "" : zeile("thermo", p.laedt, p.name, p.zustand?.text || "", p.ladung || p.fuehler[0], "", this._knoepfe(p), p)) +
        (p.kombi ? zeile("tropfen", p.kombi.laedt, mehrere ? `${t.warmwasser} ${p.name}` : t.warmwasser_im_puffer, p.kombi.zustand?.text || "", p.kombi.temperatur) : ""),
      warmwasser: (w) => zeile("tropfen", w.laedt || w.fliesst, w.name, [this._warmwasserStatus(w)[0], w.zirkulation ? `${t.zirkulation} ${w.zirkulation.text}` : ""].filter(Boolean).join(" · "), w.temperatur, "", this._knoepfe(w), w),
      heizkreis: (h) => {
        const neben = [...this._heizkreisStand(h), h.raum ? `${t.raum} ${h.raum.text}` : ""].filter(Boolean).join(" · ");
        const stellen = this._stellen(h, anlage);
        if (!stellen) return zeile("heizung", h.heizt, h.name, neben, h.vorlauf, "", this._knoepfe(h), h);
        return klappzeile(h, "heizung", h.heizt, neben, h.vorlauf ? h.vorlauf.text : "–", stellen);
      },
      lager: (l) => zeile("lager", l.foerdert, l.name, [l.mangel, l.reichtBis ? `${t.reicht_bis} ${l.reichtBis.text}` : ""].filter(Boolean).join(" · "), l.vorrat, balken(l.anteil, l.niedrig ? "warn" : "pellet"), this._knoepfe(l), l),
      hackgutlager: (l) => zeile("lager", l.aktiv, l.name, [l.aktiv ? t.in_betrieb : t.aus, l.heute ? t.richtwert_heute : ""].filter(Boolean).join(" · "), l.heute, "", "", l),
      solar: (s) => zeile("sonne", s.aktiv, s.name, s.neben, s.haupt, "", "", s),
      partikelabscheider: (a) => zeile("blitz", a.aktiv, a.name, [a.zustand, a.strom ? `${t.strom} ${a.strom.text}` : ""].filter(Boolean).join(" · "), a.spannung, "", "", a),
      pvm: (p) => zeile("blitz", p.aktiv, p.name, [p.oben ? `${t.speicher_oben} ${p.oben.text}` : "", p.heute ? `${t.heute} ${p.heute.text}` : ""].filter(Boolean).join(" · "), p.leistung, "", "", p),
      brenner: (b) => zeile("flamme", b.aktiv, b.name, b.neben, b.ungemessen ? b.zustand : b.temperatur, "", this._knoepfe(b), b, b.ungemessen),
      fremdwaerme: (w) => zeile("flamme", w.heizt, w.name, w.zustand ? w.zustand.text : "", w.temperatur, "", this._knoepfe(w), w),
      fremderzeuger: (w) => {
        const neben = [w.temperatur ? w.zustand.text : "", w.sperre?.an ? `${t.kessel} ${t.gesperrt.toLowerCase()}` : ""].filter(Boolean).join(" · ");
        const stellen = this._stellen(w, anlage);
        if (!stellen) return zeile("flamme", w.brennt, w.name, neben, w.temperatur || w.zustand, "", this._knoepfe(w), w);
        return klappzeile(w, "flamme", w.brennt, neben, (w.temperatur || w.zustand).text, stellen);
      },
      fernleitung: (f) => zeile("rohr", f.pumpt, f.name, f.pumpe ? `${t.fernpumpe} ${f.pumpe.text}` : "", { id: (f.zustand || f.pumpe)?.id, text: f.status }, "", "", f, true),
      externe_anforderung: (x) => {
        const neben = [x.angefordert ? `${t.angefordert} ${x.angefordert.text}` : "", x.pumpe ? `${t.pumpe} ${x.pumpe.text}` : ""].filter(Boolean).join(" · ");
        const stellen = this._stellen(x, anlage);
        return stellen
          ? klappzeile(x, "kontakt", x.fordert, neben, x.status, stellen, true)
          : zeile("kontakt", x.fordert, x.name, neben, { id: (x.zustand || x.anforderung)?.id, text: x.status }, "", "", x, true);
      },
    };
    const ohneReihe = (teil) => teil.art === "kessel" || teil === erster;
    const mehr = (teil) => (ohneReihe(teil) && haeltZurueck(teil) ? `<div class="eta-unter" ${this._aufklappen(teil)}><span>${e(`${teil.name} · ${t.eigene_mehr_zeigen}`)}</span>${ICON.pfeil}</div>` : "");
    const unter = (teil) => mehr(teil) + teil.eigene.filter(([, , spaeter]) => !spaeter || this._offen === teil.id).map(([name, w, , kurve]) => `<div class="eta-unter" ${this._info(w)} ${kurve ? "data-kurve" : ""}><span>${e(ohneReihe(teil) ? `${teil.name} · ${name}` : name)}</span><span>${e(w.text)}</span>${kurve ? `<span class="eta-kurve">${this._verlauf(w.id)}</span>` : ""}</div>`).join("");
    const liste = (!kessel && anlage.aussen ? zeile("thermo", false, t.aussentemperatur, "", anlage.aussen) : "") + anlage.teile.map((teil) => reihen[teil.art](teil) + unter(teil)).join("") + (kessel?.asche ? zeile("box", false, t.aschebox, kessel.ascheVoll ? t.aschebox_voll.replace("{datum}", kessel.ascheVoll.text) : "", kessel.ascheStatus || kessel.asche, balken(kessel.ascheAnteil, kessel.ascheFaellig ? "warn" : "")) : "");
    const titel = this._konfig.titel ?? t.titel;
    const pufferTeil = erster
      ? `<div class="eta-gruppe" ${meldet(erster)} ${this._info(erster.ladung || erster.fuehler[0])}>${this._meldezeichen(erster)}${this._figur(erster, tank(erster.fuehler.length ? erster.fuehler.map((f) => f.n) : [null], [], { laedt: erster.laedt, silber: erster.silber }), 36, "--tankhoehe:78px")}<div class="eta-haupt"><span class="eta-label">${e(erster.name)}${this._knoepfe(erster)}</span><span class="eta-zahl" style="font-size:24px">${e((erster.ladung || erster.fuehler[0])?.zahl ?? "–")}<small>${e((erster.ladung || erster.fuehler[0])?.einheit ?? "")}</small></span>${erster.zustand?.text ? `<span class="eta-neben">${e(erster.zustand.text)}</span>` : ""}</div></div>`
      : "";
    return `<section class="eta-kachel eta-kompakt" ${kessel ? this._kesselMerkmale(kessel) : 'data-zustand="aus"'}>
      ${this._banner(anlage)}${this._nachrichtHinweis()}
      <header class="eta-kompakt-kopf"><h3>${e(titel)}</h3>${kessel?.zustand ? this._chip(`${t.kessel}: ${kessel.zustand.text}`, kessel.bild !== "aus" && kessel.bild !== "stoerung", kessel.bild === "stoerung" ? "stoer" : "") : ""}${this._einstellKnopf()}</header>
      ${kessel || pufferTeil ? `<div class="eta-buehne">${kessel ? `<div class="eta-gruppe" ${meldet(kessel)} ${this._info(kessel.temperatur)}>${this._meldezeichen(kessel)}${this._kesselFigur(kessel, 46)}${this._haupt(t.kessel, kessel.temperatur, [kessel.gesperrt, anlage.aussen ? `${t.aussen} ${anlage.aussen.text}` : ""].filter(Boolean).join(" · "), false, this._knoepfe(kessel))}</div>` : ""}${pufferTeil}</div>` : ""}
      <div class="eta-liste">${liste}</div>
      ${this._bedienung(kessel, anlage)}
    </section>`;
  }

  /* Bedienen */

  /**
   * Klappt eine Taste etwas auf oder zu, rücken andere Tasten unter den
   * Finger. Ein Doppeltipp träfe dann eine Taste, die niemand gemeint
   * hat - etwa "Ja" gleich nach "Plan abbrechen". Deshalb zählt für einen
   * Augenblick danach kein weiterer Tipp, siehe _aktion.
   */
  _klick(ereignis) {
    if (Date.now() < this._ruhigBis) return;
    const knopf = ereignis.target.closest("[data-aktion]");
    const info = ereignis.target.closest("[data-info]");
    if (knopf && !(info && info !== knopf && knopf.contains(info))) {
      this._aktion(knopf);
      return;
    }
    if (info) {
      if (this._nurAnsehen && !NUR_LESEN.includes(info.dataset.info.split(".")[0])) return;
      this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: info.dataset.info }, bubbles: true, composed: true }));
    }
  }

  /**
   * Stellt Raum Soll am Thermostat oder die Sperrtemperatur am
   * Zahlenfeld. Die Karte zeigt den neuen Wert sofort und schickt ihn
   * erst nach einer kurzen Pause - wer mehrmals tippt, schreibt nur
   * einmal. Kommt der Wert nicht zurück, steht nach ein paar Sekunden
   * wieder der alte da.
   */
  _sollStellen(ziel, wert) {
    this._wunsch[ziel] = { wert, bis: Date.now() + SOLL_WARTEN };
    clearTimeout(this._sollTakt[ziel]?.takt);
    this._sollTakt[ziel] = { wert, takt: setTimeout(() => this._sollSenden(ziel), SOLL_SENDEN_NACH) };
  }

  /**
   * Schickt den gewünschten Wert ab - es sei denn, er steht dort schon:
   * Wer erst wärmer und gleich wieder kälter tippt, schreibt nichts.
   * Lehnt Home Assistant den Wert ab, meldet es das selbst; die Karte
   * zeigt nach der Wartezeit wieder den alten.
   */
  _sollSenden(ziel) {
    const offen = this._sollTakt[ziel];
    if (!offen) return;
    clearTimeout(offen.takt);
    delete this._sollTakt[ziel];
    const zahlenfeld = ziel.startsWith("number.");
    const zustand = this._hass?.states?.[ziel];
    const steht = zahlenfeld ? Number(zustand?.state) : zustand?.attributes?.temperature;
    const neuZeichnen = () => {
      this._neuZeichnen = true;
      this._zeichnen();
    };
    if (typeof steht === "number" && Math.abs(steht - offen.wert) < 0.01) {
      delete this._wunsch[ziel];
      neuZeichnen();
      return;
    }
    const antwort = zahlenfeld
      ? this._hass?.callService("number", "set_value", { entity_id: ziel, value: offen.wert })
      : this._hass?.callService("climate", "set_temperature", { entity_id: ziel, temperature: offen.wert });
    antwort?.catch?.(() => {});
    setTimeout(neuZeichnen, SOLL_WARTEN);
  }

  /**
   * Öffnet die Zeiten eines Teils in einem Fenster über dem Dashboard:
   * die Karte ETA Zeitprogramm, beschränkt auf die Programme dieses
   * Teils. Sie liest und schreibt selbst, die Übersicht reicht ihr nur
   * Home Assistant weiter.
   *
   * Das Fenster trägt einen Eintrag in den Verlauf des Browsers ein. So
   * schließt "Zurück" am Handy das Fenster, statt das Dashboard zu
   * verlassen.
   */
  _zeitenOeffnen(teilId) {
    const teil = this._struktur?.teile?.find((x) => x.id === teilId);
    if (!teil?.programme?.length || this._fensterOffen || !customElements.get(ZEITKARTE)) return;
    const karte = document.createElement(ZEITKARTE);
    karte.setConfig({ programme: teil.programme, anlage: this._struktur.eintrag, titel: this._t.zeitprogramm });
    karte.hass = this._hass;
    this._zeitKarte = karte;
    this._fensterOeffnen(teilName(teil, this._struktur.teile, this._t), karte);
  }

  /** Öffnet das Fenster der Karte mit diesem Titel und Inhalt. */
  _fensterOeffnen(titel, inhalt) {
    this._fensterOffen = true;
    this._dialog.querySelector("b").textContent = titel;
    this._dialog.querySelector("[data-aktion]").setAttribute("aria-label", this._t.schliessen);
    this._dialog.querySelector(".eta-dialog-inhalt").replaceChildren(inhalt);
    this._dialog.showModal();
    history.pushState({ etaZeiten: true }, "");
    window.addEventListener("popstate", this._zurueck);
  }

  /** Fehlerzeile und die Knöpfe Abbrechen und Absenden am Fuß eines Fensters der Karte. */
  _formularKnoepfe(text) {
    return `<p class="eta-fehler" role="alert" hidden></p><div class="eta-formular-knoepfe"><button type="button" data-aktion="dialog-zu">${e(this._t.abbrechen)}</button><button type="submit">${e(text)}</button></div>`;
  }

  /**
   * Führt aus, was ein Fenster der Karte beim Absenden tut. Solange das
   * läuft, sind die Knöpfe gesperrt. Klappt es, schließt das Fenster;
   * sonst bleibt es offen und nennt den Grund.
   */
  async _formularAusfuehren(formular, arbeit) {
    const t = this._t;
    const fehler = formular.querySelector(".eta-fehler"), knopf = formular.querySelector('button[type="submit"]'), zurueck = formular.querySelector('[data-aktion="dialog-zu"]');
    const beschriftung = knopf.textContent;
    knopf.disabled = true;
    zurueck.disabled = true;
    knopf.textContent = t.speichert;
    fehler.hidden = true;
    try {
      await arbeit();
      if (formular.isConnected) this._zeitenSchliessen();
    } catch (grund) {
      fehler.textContent = `${t.nicht_gespeichert}: ${grund?.message || grund}`;
      fehler.hidden = false;
    } finally {
      knopf.disabled = false;
      zurueck.disabled = false;
      knopf.textContent = beschriftung;
    }
  }

  /**
   * Das Fenster "Karte anpassen" hinter dem Zahnrad. Der Nutzer wählt ein
   * Teil der Anlage. Darunter stellt er ein, was ein Tipp auf dessen Bild
   * öffnet, siehe _tipp: ab Werk den Messwert, sonst zum Beispiel eine
   * Kamera. Dazu kommen bis zu EIGENE_HOECHSTENS Entitäten, die die
   * Karte dort zusätzlich zeigt. Vorgeschlagen werden die Entitäten
   * dieser Anlage, zuerst die mit dem Namen des Teils; die Suche findet
   * jede Entität von Home Assistant, die einen Wert zeigt, siehe
   * OHNE_WERT - auch die einer zweiten Heizung. Heißen zwei Zeilen
   * gleich, steht der Name der Entität dabei. An jedem gewählten Wert
   * steht, ob er immer dasteht oder erst beim Antippen des Teils, siehe
   * _eigeneAntippen - außer, die laufende Integration kennt das noch
   * nicht, weil Home Assistant nach dem Update nicht neu gestartet ist.
   * Gespeichert wird die Auswahl aller Teile auf einmal in der
   * Integration - so gilt sie für jede Karte dieser Anlage, und niemand
   * muss dafür das Dashboard bearbeiten.
   */
  _eigeneFenster() {
    if (this._fensterOffen || !this._struktur?.teile?.length || !this._hass) return;
    const t = this._t;
    const hass = this._hass;
    const teile = this._struktur.teile.map((teil) => ({ id: teil.id, name: teilName(teil, this._struktur.teile, t), block: teil.block }));
    const auswahl = Object.fromEntries(teile.map((teil) => [teil.id, this._eigeneIds(teil.id)]));
    const kennt = this._struktur.eigene_antippen !== undefined;
    const kenntKurve = this._struktur.eigene_kurve !== undefined;
    const antippen = Object.fromEntries(teile.map((teil) => [teil.id, this._eigeneAntippen(teil.id).filter((id) => auswahl[teil.id].includes(id))]));
    const kurve = Object.fromEntries(teile.map((teil) => [teil.id, this._eigeneKurve(teil.id).filter((id) => auswahl[teil.id].includes(id))]));
    const kenntTipp = this._struktur.beim_tippen !== undefined;
    const tippen = { ...this._struktur.beim_tippen };
    const name = (id) => hass.states[id]?.attributes.friendly_name || id;
    const wert = (id) => wertVon(hass, hass.states[id])?.text || "";
    const unsere = (id) => {
      const eingetragen = hass.entities?.[id];
      if (eingetragen?.platform !== "eta_heating_ws") return false;
      const anlagen = hass.devices?.[eingetragen.device_id]?.config_entries;
      return !Array.isArray(anlagen) || anlagen.includes(this._struktur.eintrag);
    };
    const zeile = (id, doppelt) => `<span><b>${e(name(id))}</b><small>${e([wert(id), doppelt.has(name(id)) ? id : ""].filter(Boolean).join(" · ") || id)}</small></span>`;
    const wann = (teil, id) => {
      if (!kennt) return "";
      const alsKurve = kurve[teil.id].includes(id);
      const zurueck = antippen[teil.id].includes(id) && !alsKurve;
      const gelesen = wertVon(hass, hass.states[id]);
      const zahl = Boolean(gelesen) && gelesen.n !== null;
      const knopf = (wahl, gedrueckt) => `<button type="button" data-wann="${wahl}" data-id="${e(id)}" aria-pressed="${gedrueckt}">${e(t[`eigene_wann_${wahl}`])}</button>`;
      return `<span class="eta-wann" role="group" aria-label="${e(t.eigene_wann)}: ${e(name(id))}">${knopf("immer", !zurueck && !alsKurve)}${knopf("antippen", zurueck)}${kenntKurve && (zahl || alsKurve) ? knopf("kurve", alsKurve) : ""}</span>`;
    };
    const formular = document.createElement("form");
    formular.className = "eta-formular";
    formular.innerHTML =
      `<label><span>${e(t.eigene_teil)}</span><span class="eta-eingabe"><select name="teil">${teile.map((teil) => `<option value="${e(teil.id)}">${e(teil.name)}</option>`).join("")}</select></span></label>` +
      (kenntTipp ? `<div class="eta-wahlliste" data-tipp></div>` : "") +
      `<b class="eta-abschnitt">${e(t.eigene_werte)}</b><div class="eta-wahlliste" data-gewaehlt></div>` +
      `<label data-suche><span>${e(t.eigene_dazu)}</span><span class="eta-eingabe"><input type="search" name="suche" placeholder="${e(t.eigene_suchen)}" autocomplete="off" enterkeyhint="search"></span></label>` +
      `<div class="eta-wahlliste" data-treffer></div>` +
      `<p class="eta-hinweis">${e(kennt ? `${t.eigene_hinweis} ${t.eigene_hinweis_wann}` : t.eigene_hinweis)}</p>` +
      (this._struktur.direkt_melden
        ? `<div class="eta-melden" data-wege><span><b>${e(t.melden)}</b><small>${e(t.melden_wege)}</small></span><button type="button" class="eta-textknopf" data-direkt>${e(t.melden)}</button><button type="button" class="eta-textknopf" data-melden>${e(t.melden_github)}</button></div>`
        : `<div class="eta-melden"><span><b>${e(t.melden)}</b><small>${e(t.melden_text)}</small></span><button type="button" class="eta-textknopf" data-melden>${e(t.melden)}</button></div>`) +
      this._formularKnoepfe(t.speichern);
    const quittiert = this._quittierteListe();
    if (quittiert) formular.prepend(quittiert);
    formular.querySelector("[data-melden]").addEventListener("click", () => this._melden(formular));
    formular.querySelector("[data-direkt]")?.addEventListener("click", () => this._meldenFenster(formular));
    const suche = formular.elements.suche;
    const gewaehlt = formular.querySelector("[data-gewaehlt]"), treffer = formular.querySelector("[data-treffer]");
    const treffen = (teil, ids) => {
      const worte = suche.value.toLowerCase().split(/\s+/).filter(Boolean);
      const rang = (id) => (unsere(id) ? 0 : 2) + ([teil.name, teil.block].some((davor) => davor && name(id).includes(davor)) ? 0 : 1);
      return Object.keys(hass.states)
        .filter((id) => !ids.includes(id) && !OHNE_WERT.includes(id.split(".")[0]) && (worte.length ? worte.every((wort) => `${name(id)} ${id}`.toLowerCase().includes(wort)) : unsere(id)))
        .sort((a, b) => rang(a) - rang(b) || name(a).localeCompare(name(b), this._sprache || "de"));
    };
    const passt = (id, suchtext) => suchtext.toLowerCase().split(/\s+/).filter(Boolean).every((wort) => `${name(id)} ${id}`.toLowerCase().includes(wort));
    const tippTreffer = () => {
      const suchtext = formular.elements.tippsuche.value, bild = (id) => KAMERAS.includes(id.split(".")[0]);
      const alle = Object.keys(hass.states)
        .filter((id) => (suchtext.trim() ? passt(id, suchtext) : bild(id)))
        .sort((a, b) => bild(b) - bild(a) || name(a).localeCompare(name(b), this._sprache || "de"));
      formular.querySelector("[data-tipptreffer]").innerHTML =
        alle.slice(0, TREFFER_HOECHSTENS).map((id) => `<button type="button" class="eta-treffer" data-tippwahl="${e(id)}"><span><b>${e(name(id))}</b><small>${e(id)}</small></span>${bild(id) ? ICON.kamera : ICON.oeffnen}</button>`).join("") +
        (alle.length ? "" : `<span class="eta-neben">${e(suchtext.trim() ? t.eigene_keine_treffer : t.tipp_keine_kamera)}</span>`) +
        (alle.length > TREFFER_HOECHSTENS ? `<span class="eta-neben">${e(t.eigene_mehr)}</span>` : "");
    };
    const tippZeichnen = (offen = false) => {
      const kasten = formular.querySelector("[data-tipp]"), ziel = tippen[formular.elements.teil.value];
      if (!kasten) return;
      const knopf = ziel
        ? `<button type="button" class="eta-rund eta-zeit" data-tippweg title="${e(t.tipp_weg)}" aria-label="${e(t.tipp_weg)}">${ICON.zu}</button>`
        : `<button type="button" class="eta-textknopf" data-tippoffen aria-expanded="${offen}">${e(t.tipp_waehlen)}</button>`;
      kasten.innerHTML =
        `<div class="eta-wahl"><span><b>${e(t.tipp)}</b><small>${e(ziel ? `${t.tipp_oeffnet}: ${name(ziel)}` : t.tipp_sonst)}</small></span>${knopf}</div>` +
        (offen ? `<label><span class="eta-eingabe"><input type="search" name="tippsuche" placeholder="${e(t.tipp_suchen)}" aria-label="${e(t.tipp_suchen)}" autocomplete="off" enterkeyhint="search"></span></label><div class="eta-wahlliste" data-tipptreffer></div>` : "");
      if (offen) tippTreffer();
    };
    const zeichnen = () => {
      const teil = teile.find((x) => x.id === formular.elements.teil.value) || teile[0];
      const ids = auswahl[teil.id];
      const voll = ids.length >= EIGENE_HOECHSTENS;
      const alle = voll ? [] : treffen(teil, ids);
      const gezeigt = [...ids, ...alle.slice(0, TREFFER_HOECHSTENS)].map(name);
      const doppelt = new Set(gezeigt.filter((x, i) => gezeigt.indexOf(x) !== i));
      gewaehlt.innerHTML = ids.length
        ? ids.map((id) => `<div class="eta-wahl">${zeile(id, doppelt)}${wann(teil, id)}<button type="button" class="eta-rund eta-zeit" data-weg="${e(id)}" title="${e(t.eigene_entfernen)}" aria-label="${e(t.eigene_entfernen)}: ${e(name(id))}">${ICON.zu}</button></div>`).join("")
        : `<span class="eta-neben">${e(t.eigene_leer)}</span>`;
      formular.querySelector("[data-suche]").hidden = voll;
      if (voll) {
        treffer.innerHTML = `<span class="eta-neben">${e(t.eigene_voll)}</span>`;
        return;
      }
      treffer.innerHTML =
        (alle.length ? alle.slice(0, TREFFER_HOECHSTENS).map((id) => `<button type="button" class="eta-treffer" data-dazu="${e(id)}">${zeile(id, doppelt)}${ICON.plus}</button>`).join("") : `<span class="eta-neben">${e(t.eigene_keine_treffer)}</span>`) +
        (alle.length > TREFFER_HOECHSTENS ? `<span class="eta-neben">${e(t.eigene_mehr)}</span>` : "");
    };
    formular.elements.teil.addEventListener("change", () => {
      suche.value = "";
      tippZeichnen();
      zeichnen();
    });
    suche.addEventListener("input", zeichnen);
    formular.addEventListener("input", (ereignis) => {
      if (ereignis.target.name === "tippsuche") tippTreffer();
    });
    formular.addEventListener("keydown", (ereignis) => {
      if (ereignis.key === "Enter" && ereignis.target.type === "search") ereignis.preventDefault();
    });
    formular.addEventListener("click", (ereignis) => {
      const knopf = ereignis.target.closest?.("[data-weg], [data-dazu], [data-wann], [data-tippoffen], [data-tippwahl], [data-tippweg]");
      if (!knopf) return;
      const teilId = formular.elements.teil.value;
      if (knopf.closest("[data-tipp]")) {
        const oeffnen = knopf.hasAttribute("data-tippoffen") && knopf.getAttribute("aria-expanded") !== "true";
        if (knopf.dataset.tippwahl) tippen[teilId] = knopf.dataset.tippwahl;
        if (knopf.hasAttribute("data-tippweg")) delete tippen[teilId];
        tippZeichnen(oeffnen);
        (oeffnen ? formular.elements.tippsuche : formular.querySelector("[data-tipp] button")).focus();
        return;
      }
      const ids = auswahl[teilId];
      const { wann: wahl, id: gestellt } = knopf.dataset;
      if (wahl) {
        antippen[teilId] = antippen[teilId].filter((id) => id !== gestellt);
        kurve[teilId] = kurve[teilId].filter((id) => id !== gestellt);
        if (wahl === "antippen") antippen[teilId].push(gestellt);
        if (wahl === "kurve") kurve[teilId].push(gestellt);
      } else if (knopf.dataset.weg) {
        ids.splice(ids.indexOf(knopf.dataset.weg), 1);
        antippen[teilId] = antippen[teilId].filter((id) => id !== knopf.dataset.weg);
        kurve[teilId] = kurve[teilId].filter((id) => id !== knopf.dataset.weg);
      } else if (ids.length < EIGENE_HOECHSTENS && !ids.includes(knopf.dataset.dazu)) {
        ids.push(knopf.dataset.dazu);
        suche.value = "";
      }
      zeichnen();
      if (wahl) [...gewaehlt.querySelectorAll("[data-wann]")].find((x) => x.dataset.wann === wahl && x.dataset.id === gestellt)?.focus();
    });
    formular.addEventListener("submit", (ereignis) => {
      ereignis.preventDefault();
      this._formularAusfuehren(formular, async () => {
        const antwort = await this._hass.callWS({ type: "eta_heating_ws/eigene_werte", eintrag: this._struktur.eintrag, werte: auswahl, ...(kennt ? { antippen } : {}), ...(kenntKurve ? { kurve } : {}), ...(kenntTipp ? { tippen } : {}) });
        this._struktur.eigene = antwort?.eigene || auswahl;
        if (kennt) this._struktur.eigene_antippen = antwort?.antippen || antippen;
        if (kenntKurve) this._struktur.eigene_kurve = antwort?.kurve || kurve;
        if (kenntTipp) this._struktur.beim_tippen = antwort?.tippen || tippen;
        this._neuZeichnen = true;
        this._zeichnen();
        window.dispatchEvent(new CustomEvent(EIGENE_GEAENDERT, { detail: this }));
      });
    });
    tippZeichnen();
    zeichnen();
    this._fensterOeffnen(t.anpassen, formular);
  }

  /**
   * Die kleinen Fenster zum Einstellen. "lager-einstellen" zeigt Vorrat
   * und Fassungsvermögen als Zahlenfelder und schreibt, was geändert
   * wurde. "lieferung" nimmt Datum, Menge und Preis und ruft die
   * Aktion "Pelletlieferung eintragen" auf - vor dem OK steht, ob dabei
   * auch der Vorrat an der Heizung geändert wird. Ab UNGEWOEHNLICH_VIEL
   * fragt es noch einmal nach. Unter der letzten Lieferung lässt sie
   * sich zurücknehmen, siehe _ruecknahmeFragen. Was gerade nicht
   * verfügbar ist, bleibt gesperrt und wird nicht geschrieben.
   */
  _lagerFenster(aktion) {
    if (this._fensterOffen || !this._struktur || !this._hass) return;
    const t = this._t;
    const entitaeten = this._struktur.entitaeten || {};
    const stand = (schluessel) => (entitaeten[schluessel] ? this._hass.states[entitaeten[schluessel]] : undefined);
    const zahl = (s) => (s && s.state !== "" && !Number.isNaN(Number(s.state)) ? Number(s.state) : null);
    const kg = (n) => `${Math.round(n).toLocaleString(this._sprache || "de")} kg`;
    const vorrat = stand("lager_vorrat_stellen"), maximum = stand("lager_maximum_stellen"), preis = stand("pellet_preis");
    const formular = document.createElement("form");
    formular.className = "eta-formular";
    const fehlt = (s) => Boolean(s) && (s.state === "unavailable" || s.state === "unknown");
    const feld = (name, titel, s, wert, einheit, neben = "", zusatz = "") => `<label><span>${e(titel)}</span><span class="eta-eingabe"><input type="number" name="${name}" inputmode="decimal" step="any" ${s ? `min="${e(String(s.attributes.min))}" max="${e(String(s.attributes.max))}" data-ziel="${e(s.entity_id)}"` : ""} value="${wert ?? ""}" data-vorher="${wert ?? ""}" ${fehlt(s) ? "disabled" : ""} ${zusatz}><small>${e(einheit)}</small></span>${fehlt(s) || neben ? `<span class="eta-neben">${e(fehlt(s) ? t.nicht_verfuegbar : neben)}</span>` : ""}</label>`;
    const knoepfe = (text) => this._formularKnoepfe(text);
    const ausfuehren = (arbeit) => this._formularAusfuehren(formular, arbeit);
    const gestellt = (eingabe) => !eingabe.disabled && eingabe.value !== "" && eingabe.value !== eingabe.dataset.vorher;

    if (aktion === "lager-einstellen") {
      const felder = [
        ["vorrat", t.vorrat, vorrat, "kg", t.an_der_heizung, true],
        ["maximum", t.fassungsvermoegen, maximum, "kg", maximum?.attributes.gespeichert === "Anlage" ? t.an_der_heizung : t.nur_in_ha, true],
      ].filter(([, , s]) => s);
      const erstes = felder.find(([, , s]) => !fehlt(s));
      formular.innerHTML =
        felder.map((eintrag) => {
          const [name, titel, s, einheit, neben, ganz] = eintrag;
          const wert = zahl(s);
          return feld(name, titel, s, wert === null ? null : ganz ? Math.round(wert) : wert, einheit, neben, eintrag === erstes ? "autofocus" : "");
        }).join("") + knoepfe(t.speichern);
      formular.addEventListener("submit", (ereignis) => {
        ereignis.preventDefault();
        ausfuehren(async () => {
          for (const eingabe of formular.querySelectorAll("input[data-ziel]")) {
            if (gestellt(eingabe)) await this._hass.callService("number", "set_value", { entity_id: eingabe.dataset.ziel, value: Number(eingabe.value) });
          }
        });
      });
      this._fensterOeffnen(t.lager_einstellen, formular);
      return;
    }

    const heute = new Date();
    const tag = `${heute.getFullYear()}-${String(heute.getMonth() + 1).padStart(2, "0")}-${String(heute.getDate()).padStart(2, "0")}`;
    const letzte = preis?.attributes?.lieferungen?.[0];
    const letzteText = letzte
      ? [new Date(`${letzte.datum}T00:00`).toLocaleDateString(this._sprache || "de"), kg(letzte.menge), letzte.preis ? `${Number(letzte.preis).toLocaleString(this._sprache || "de")} €/t` : ""].filter(Boolean).join(" · ")
      : "";
    const schreibtVorrat = this._struktur.vorrat_schreibbar ?? Boolean(vorrat);
    formular.innerHTML =
      `<label><span>${e(t.datum)}</span><span class="eta-eingabe"><input type="date" name="datum" value="${tag}" max="${tag}" required></span></label>` +
      feld("menge", t.menge, null, null, "kg", "", 'min="1" max="100000" required autofocus') +
      feld("preis", t.preis_je_tonne, null, zahl(preis) || null, "€", "", 'min="0" max="2000"') +
      (this._struktur.nachtragen ? `<label class="eta-haken"><input type="checkbox" name="nachtragen"><span>${e(t.nachtragen)}</span></label>` : "") +
      `<p class="eta-hinweis" data-vorrat></p>` +
      `<p class="eta-hinweis" data-viel role="alert" hidden></p>` +
      (letzteText ? `<div class="eta-letzte"><span class="eta-neben">${e(t.letzte_lieferung)}: ${e(letzteText)}</span><button type="button" class="eta-textknopf" data-zuruecknehmen>${e(t.zuruecknehmen)}</button></div>` : "") +
      knoepfe(t.ok);
    const hinweis = formular.querySelector("[data-vorrat]"), viel = formular.querySelector("[data-viel]");
    let nachgefragt = false;
    const felder = formular.elements;
    const nachtrag = () => Boolean(felder.nachtragen?.checked);
    const hinweisen = () => {
      if (nachtrag()) {
        hinweis.textContent = t.nachtrag_hinweis;
        return;
      }
      const jetzt = zahl(stand("lager_vorrat")) ?? zahl(vorrat), menge = Number(formular.elements.menge.value);
      if (!schreibtVorrat) {
        hinweis.textContent = t.vorrat_bleibt;
      } else {
        hinweis.innerHTML = `<b>${e(t.vorrat_wird_geaendert)}</b>${jetzt !== null && menge > 0 ? `: ${e(kg(jetzt))} → ${e(kg(Math.max(jetzt, 0) + menge))}` : "."}`;
      }
    };
    hinweisen();
    if (felder.nachtragen) this._nachtragAnbieten(felder, preis?.attributes?.lieferungen || [], hinweisen);
    formular.elements.menge.addEventListener("input", () => {
      nachgefragt = false;
      viel.hidden = true;
      hinweisen();
    });
    formular.querySelector("[data-zuruecknehmen]")?.addEventListener("click", () => this._ruecknahmeFragen(letzte, letzteText, schreibtVorrat, kg));
    formular.addEventListener("submit", (ereignis) => {
      ereignis.preventDefault();
      const daten = { config_entry_id: this._struktur.eintrag, datum: formular.elements.datum.value, menge: Number(formular.elements.menge.value) };
      if (daten.menge >= UNGEWOEHNLICH_VIEL && !nachgefragt) {
        nachgefragt = true;
        viel.textContent = t.ungewoehnlich_viel.replace("{menge}", kg(daten.menge));
        viel.hidden = false;
        return;
      }
      if (formular.elements.preis.value !== "") daten.preis = Number(formular.elements.preis.value);
      if (nachtrag()) daten.nachtragen = true;
      ausfuehren(() => this._hass.callService("eta_heating_ws", "lieferung_eintragen", daten));
    });
    this._fensterOeffnen(t.lieferung, formular);
  }

  /**
   * Der Haken "Frühere Lieferung nachtragen" setzt sich von selbst, wenn
   * das Datum vor der neuesten eingetragenen Lieferung liegt oder über
   * einen Monat zurück - wer ihn selbst angetippt hat, entscheidet. Der
   * Preis steht mit dem heutigen Pelletpreis vorausgefüllt da. Zu einer
   * früheren Lieferung passt der nicht: Mit dem Haken wird das Feld leer,
   * solange niemand etwas hineingeschrieben hat.
   */
  _nachtragAnbieten(felder, eingetragen, hinweisen) {
    const neueste = eingetragen.reduce((tag, l) => (l.datum > tag ? l.datum : tag), "");
    const vorgabe = felder.preis.value;
    let selbst = false;
    const uebernehmen = () => {
      if (felder.preis.value === (felder.nachtragen.checked ? vorgabe : "")) felder.preis.value = felder.nachtragen.checked ? "" : vorgabe;
      hinweisen();
    };
    felder.nachtragen.addEventListener("change", () => {
      selbst = true;
      uebernehmen();
    });
    felder.datum.addEventListener("change", () => {
      const datum = felder.datum.value;
      if (selbst || !datum) return;
      felder.nachtragen.checked = datum < neueste || Date.now() - new Date(`${datum}T12:00:00`) > NACHTRAG_AB_TAGEN * 864e5;
      uebernehmen();
    });
  }

  /**
   * "Anlage melden" im Fenster hinter dem Zahnrad: öffnet das Formular
   * "Wert fehlt / meine Anlage ist anders" auf GitHub mit Titel und
   * Version der Integration und lädt die Diagnose-Datei dieser Anlage
   * herunter - über einen signierten Pfad, wie Home Assistant es auf
   * der Geräteseite tut, mit demselben unsichtbaren Verweis wie dort -
   * die Apps fangen genau den ab. Die Datei zieht der Nutzer selbst ins
   * Formular. Der Weg ohne GitHub ist _meldenFenster.
   * GitHub öffnet zuerst, noch im Tipp - sonst hielte der Browser das
   * neue Fenster für ungebeten.
   */
  async _melden(formular) {
    const t = this._t;
    const fehler = formular.querySelector(".eta-fehler");
    fehler.hidden = true;
    const felder = new URLSearchParams({ template: "anlage.yml", title: t.melden_titel });
    if (this._struktur.version) felder.set("version_integration", this._struktur.version);
    window.open(`${MELDEN_FORMULAR}?${felder}`, "_blank", "noopener");
    try {
      const antwort = await this._hass.callWS({ type: "auth/sign_path", path: `/api/diagnostics/config_entry/${this._struktur.eintrag}` });
      const verweis = document.createElement("a");
      verweis.target = "_blank";
      verweis.href = antwort.path;
      verweis.download = "";
      verweis.style.display = "none";
      document.body.appendChild(verweis);
      verweis.dispatchEvent(new MouseEvent("click"));
      document.body.removeChild(verweis);
      this._meldenNie();
    } catch (grund) {
      fehler.textContent = `${t.melden_fehler}: ${grund?.message || grund}`;
      fehler.hidden = false;
    }
  }

  /**
   * Lässt die Integration alle Werte der Heizung lesen und zeigt, wie weit
   * sie ist. So lange bleibt "Senden" gesperrt, sonst ginge eine
   * unvollständige Meldung hinaus. Warum, steht auch neben dem Knopf, der
   * Fortschritt ist von dort aus nicht zu sehen. uebernehmen bekommt jede
   * ergänzte Fassung und gibt deren Nummer zurück. Fehlt etwas, bleibt
   * "Senden" gesperrt: "Noch einmal versuchen" holt nur den Rest, und erst
   * "Unvollständig melden" gibt frei, was da ist - trotzdem erfährt davon.
   * Wird das Fenster geschlossen, hört auch das Lesen auf.
   */
  async _allesLesen(formular, eintrag, nummer, uebernehmen, trotzdem) {
    const t = this._t, zahl = (n) => n.toLocaleString(this._sprache || "de");
    const kasten = formular.querySelector(".eta-lesen"), knopf = formular.querySelector('button[type="submit"]'), gesperrt = formular.querySelector("[data-gesperrt]");
    const sperren = (grund) => {
      knopf.disabled = Boolean(grund);
      gesperrt.textContent = grund;
      gesperrt.hidden = !grund;
    };
    sperren(t.melden_gesperrt);
    kasten.innerHTML = `<span>${e(t.melden_liest)}</span><progress max="1" value="0" aria-label="${e(t.melden_liest)}"></progress><span class="eta-neben" role="status">${e(t.melden_liest_beginn)}</span>`;
    const balken = kasten.querySelector("progress"), stand = kasten.querySelector('[role="status"]');
    let abmelden = null, vorbei = false, zuletzt = null;
    const schluss = () => {
      vorbei = true;
      clearInterval(wache);
      abmelden?.();
    };
    const wache = setInterval(() => {
      if (!formular.isConnected) schluss();
    }, 500);
    const unvollstaendig = (text) => {
      schluss();
      kasten.innerHTML = `<span role="status">${e(text)}</span><div class="eta-lesen-knoepfe"><button type="button" class="eta-textknopf" data-nochmal>${e(t.melden_nochmal)}</button><button type="button" class="eta-textknopf" data-trotzdem>${e(t.melden_trotzdem)}</button></div>`;
      kasten.querySelector("[data-nochmal]").addEventListener("click", () => this._allesLesen(formular, eintrag, nummer, uebernehmen, trotzdem));
      kasten.querySelector("[data-trotzdem]").addEventListener("click", () => {
        kasten.innerHTML = `<span role="status">${e(t.melden_liest_trotzdem)}</span>`;
        sperren("");
        trotzdem();
      });
    };
    const ereignis = (x) => {
      if (vorbei) return;
      if (x.inhalt) {
        nummer = uebernehmen(x);
        if (x.inhalt.data.alle_werte.vollstaendig) {
          schluss();
          kasten.remove();
          sperren("");
        } else {
          unvollstaendig(zuletzt?.gelesen ? t.melden_liest_teil.replace("{n}", zahl(zuletzt.gelesen)).replace("{gesamt}", zahl(zuletzt.gesamt)) : t.melden_liest_nicht);
        }
      } else if (x.fehler === "veraltet") {
        schluss();
        kasten.innerHTML = `<span role="status">${e(t.melden_grund_veraltet)}</span>`;
        sperren(t.melden_grund_veraltet);
      } else if (x.fehler) {
        unvollstaendig(t.melden_liest_nicht);
      } else {
        if (!x.angaben) zuletzt = x;
        balken.max = x.gesamt;
        balken.value = x.gelesen;
        stand.textContent = x.wartet ? t.melden_liest_wartet : (x.angaben ? t.melden_liest_angaben : t.melden_liest_stand).replace("{n}", zahl(x.gelesen)).replace("{gesamt}", zahl(x.gesamt));
      }
    };
    try {
      abmelden = await this._hass.connection.subscribeMessage(ereignis, { type: "eta_heating_ws/meldung_lesen", eintrag, nummer });
      if (vorbei) abmelden();
    } catch {
      if (formular.isConnected) unvollstaendig(t.melden_liest_nicht);
    }
  }

  /** Warum etwas an der Meldung nicht ging, in Worten. art unterscheidet, wobei. */
  _meldegrund(fehler, art = "") {
    const t = this._t;
    return t[`melden_grund_${fehler?.code}${art}`] || t[`melden_grund_${fehler?.code}`] || fehler?.message || String(fehler);
  }

  /** Das Fenster mit den ungelesenen Nachrichten zur gemeldeten Anlage, siehe _nachrichtenZeigen. */
  async _nachrichtenFenster() {
    if (this._fensterOffen || !this._struktur) return;
    const t = this._t, inhalt = document.createElement("div"), kasten = document.createElement("div");
    inhalt.className = "eta-formular eta-bericht";
    kasten.innerHTML = `<p class="eta-hinweis" role="status">${e(t.laedt)}</p>`;
    inhalt.append(kasten);
    this._fensterOeffnen(t.nachricht, inhalt);
    try {
      const { nachrichten } = await this._hass.callWS({ type: "eta_heating_ws/nachrichten", eintrag: this._struktur.eintrag });
      this._nachrichtenZeigen(kasten, nachrichten);
    } catch (fehler) {
      kasten.innerHTML = `<p class="eta-fehler" role="alert">${e(this._meldegrund(fehler))}</p>`;
    }
  }

  /**
   * Zeigt in kasten jede Nachricht mit ihrem Datum, zu einer Rückfrage
   * dazu ein Textfeld. Der Text stammt vom Server und wird nie als HTML
   * gelesen. Eine Antwort geht erst mit "Antwort senden" hinaus. Weg ist
   * eine Nachricht erst, wenn sie beantwortet oder abgehakt ist: Dann
   * löscht sie auch der Server, siehe nachrichten.py.
   */
  _nachrichtenZeigen(kasten, nachrichten, mitTitel = false) {
    const t = this._t, eintrag = this._struktur.eintrag;
    const datum = (zeit) => new Date(zeit).toLocaleString(this._sprache || "de", { dateStyle: "medium", timeStyle: "short" });
    const antwortfeld = `<label><span>${e(t.nachricht_antwort)}</span><span class="eta-eingabe"><textarea maxlength="2000" rows="3"></textarea></span><small>${e(t.nachricht_wohin)}</small></label>`;
    const knoepfe = (frage) => (frage ? `<button type="button" data-ohne>${e(t.nachricht_ohne)}</button><button type="button" data-antworten>${e(t.nachricht_senden)}</button>` : `<button type="button" data-ohne>${e(t.nachricht_gelesen)}</button>`);
    kasten.className = "eta-nachrichten";
    kasten.innerHTML =
      (mitTitel ? `<b>${e(t.nachricht)}</b>` : "") +
      (nachrichten.map((n) => `<section class="eta-nachricht" data-nachricht="${e(String(n.id))}"><small>${e(datum(n.id))}</small><p data-text>${e(n.text)}</p>${n.frage ? antwortfeld : ""}<p class="eta-fehler" role="alert" hidden></p><div class="eta-formular-knoepfe">${knoepfe(n.frage)}</div></section>`).join("") || `<p class="eta-hinweis">${e(t.nachricht_keine)}</p>`);
    kasten.addEventListener("click", async (ereignis) => {
      const knopf = ereignis.target.closest("[data-ohne], [data-antworten]");
      if (!knopf) return;
      const nachricht = knopf.closest("[data-nachricht]"), feld = nachricht.querySelector("textarea"), fehler = nachricht.querySelector(".eta-fehler");
      const antwortet = knopf.hasAttribute("data-antworten"), text = feld?.value.trim();
      if (antwortet && !text) {
        feld.focus();
        return;
      }
      const alle = [...nachricht.querySelectorAll("button, textarea")], beschriftung = knopf.textContent;
      for (const x of alle) x.disabled = true;
      if (antwortet) knopf.textContent = t.melden_sendet;
      fehler.hidden = true;
      let schluss = antwortet ? t.nachricht_gesendet : "";
      try {
        await this._hass.callWS({ type: "eta_heating_ws/nachricht_erledigen", eintrag, nachricht: Number(nachricht.dataset.nachricht), ...(antwortet ? { text } : {}) });
      } catch (grund) {
        if (grund?.code !== "zurueckgenommen") {
          for (const x of alle) x.disabled = false;
          knopf.textContent = beschriftung;
          fehler.textContent = `${antwortet ? t.melden_nicht_gesendet : t.nicht_gespeichert}: ${this._meldegrund(grund, "_antwort")}`;
          fehler.hidden = false;
          return;
        }
        schluss = this._meldegrund(grund);
      }
      const letzte = kasten.querySelectorAll("[data-nachricht]").length === 1;
      const zeile = document.createElement("p");
      zeile.className = "eta-hinweis";
      zeile.setAttribute("role", "status");
      zeile.textContent = schluss || t.nachricht_keine;
      if (schluss || letzte) nachricht.replaceWith(zeile);
      else nachricht.remove();
    });
  }

  /**
   * "Anlage melden" ohne GitHub, siehe meldung.py: zeigt im selben
   * Fenster, was gesendet würde - als Aufzählung und auf Wunsch jede
   * Zeile -, fragt nach dem Kesseltyp und sendet erst, wenn der Haken
   * zur Zustimmung gesetzt ist. Gesendet wird genau die gezeigte
   * Fassung, die Karte schickt dafür nur deren Nummer. "Zurück" führt zu
   * den eigenen Werten, eine dort begonnene Auswahl bleibt. Aus dem
   * Hinweis unten in der Karte geöffnet, gibt es kein davor: Dann ist es
   * ein eigenes Fenster und schließt.
   *
   * Liegt schon eine Meldung vor, steht sie oben und lässt sich
   * zurückziehen - auch wenn die Heizung gerade nicht antwortet. Dann
   * wirkt dort auch das Häkchen "Rückfragen erlauben" sofort. Ohne
   * bisherige Meldung gehört es zu den Angaben und gilt ab dem Senden.
   * Beim Öffnen sieht die Integration nach, ob es Nachrichten gibt.
   */
  async _meldenFenster(davor) {
    if (!davor && this._fensterOffen) return;
    const t = this._t;
    const rahmen = this._dialog.querySelector(".eta-dialog-inhalt"), kopf = this._dialog.querySelector("b"), titel = kopf.textContent;
    const eintrag = this._struktur.eintrag;
    const formular = document.createElement("form");
    formular.className = "eta-formular eta-bericht";
    formular.innerHTML = `<p class="eta-hinweis" role="status">${e(t.melden_laedt)}</p>`;
    if (davor) {
      kopf.textContent = t.melden;
      rahmen.replaceChildren(formular);
    } else {
      this._fensterOeffnen(t.melden, formular);
    }
    const zurueck = () => {
      if (!davor) {
        this._zeitenSchliessen();
        return;
      }
      kopf.textContent = titel;
      rahmen.replaceChildren(davor);
    };
    const knoepfe = (senden) => `<p class="eta-fehler" role="alert" hidden></p>${senden ? `<p class="eta-neben" data-gesperrt hidden></p>` : ""}<div class="eta-formular-knoepfe"><button type="button" data-zurueck>${e(davor ? t.zurueck : t.schliessen)}</button>${senden ? `<button type="submit">${e(t.melden_senden)}</button>` : ""}</div>`;
    const grund = (fehler, art) => this._meldegrund(fehler, art);
    const zeigen = (text) => {
      const zeile = formular.querySelector(".eta-fehler");
      zeile.textContent = text;
      zeile.hidden = !text;
      if (text) zeile.scrollIntoView({ block: "nearest" });
    };
    const zurueckziehbar = (text) => `<div class="eta-hinweis eta-letzte" data-bisher><span>${e(text)}</span><button type="button" class="eta-textknopf" data-zurueckziehen>${e(t.melden_zurueckziehen)}</button></div>`;
    formular.addEventListener("click", async (ereignis) => {
      if (ereignis.target.closest("[data-zurueck]")) {
        zurueck();
        return;
      }
      const knopf = ereignis.target.closest("[data-zurueckziehen]");
      if (!knopf) return;
      knopf.disabled = true;
      zeigen("");
      try {
        await this._hass.callWS({ type: "eta_heating_ws/meldung_zurueckziehen", eintrag });
        const bisher = formular.querySelector("[data-bisher]");
        bisher.setAttribute("role", "status");
        bisher.textContent = t.melden_zurueckgezogen;
        vorschau.gesendet = null;
        formular.querySelector(".eta-nachrichten")?.remove();
        const haken = formular.elements.rueckfragen;
        if (haken) {
          haken.checked = false;
          formular.querySelector("[data-rueckfragen]").textContent = t.rueckfragen_text;
        }
      } catch (fehler) {
        zeigen(`${t.melden_nicht_zurueckgezogen}: ${grund(fehler, "_zurueck")}`);
        knopf.disabled = false;
      }
    });
    let vorschau;
    try {
      vorschau = await this._hass.callWS({ type: "eta_heating_ws/meldung", eintrag });
    } catch (fehler) {
      if (!formular.isConnected) return;
      formular.innerHTML = knoepfe(false);
      zeigen(grund(fehler));
      return;
    }
    if (!formular.isConnected) return;
    const datum = (text) => new Date(text).toLocaleString(this._sprache || "de", { dateStyle: "medium", timeStyle: "short" });
    const bisher = vorschau.ungewiss ? zurueckziehbar(t.melden_offen) : vorschau.gesendet ? zurueckziehbar(t.melden_zuletzt.replace("{datum}", datum(vorschau.gesendet))) : "";
    const kennt = typeof this._struktur.nachrichten === "number";
    const rueckfragen = kennt ? `<label class="eta-haken"><input type="checkbox" name="rueckfragen" ${vorschau.rueckfragen ? "checked" : ""}><span>${e(t.rueckfragen)}<small role="status" data-rueckfragen>${e(t.rueckfragen_text)}</small></span></label>` : "";
    const oben = bisher + (vorschau.gesendet ? rueckfragen : "");
    formular.addEventListener("change", async ({ target: haken }) => {
      if (haken.name !== "rueckfragen" || !vorschau.gesendet) return;
      haken.disabled = true;
      zeigen("");
      try {
        await this._hass.callWS({ type: "eta_heating_ws/rueckfragen", eintrag, erlaubt: haken.checked });
        formular.querySelector("[data-rueckfragen]").textContent = haken.checked ? t.rueckfragen_an : t.rueckfragen_aus;
      } catch (fehler) {
        haken.checked = !haken.checked;
        zeigen(`${t.nicht_gespeichert}: ${grund(fehler)}`);
      }
      haken.disabled = false;
    });
    const nachsehen = () => {
      if (!kennt || !vorschau.gesendet) return;
      this._hass.callWS({ type: "eta_heating_ws/nachrichten", eintrag, nachsehen: true }).then(({ nachrichten }) => {
        if (!nachrichten.length || !formular.isConnected || !vorschau.gesendet) return;
        const kasten = document.createElement("div");
        formular.prepend(kasten);
        this._nachrichtenZeigen(kasten, nachrichten, true);
      }).catch(() => {});
    };
    if (!vorschau.inhalt) {
      formular.innerHTML = `${oben}<p class="eta-hinweis">${e(t.melden_heizung)}</p>${knoepfe(false)}`;
      nachsehen();
      return;
    }
    let nummer = vorschau.nummer, inhalt = vorschau.inhalt;
    const anzahl = (n) => n.toLocaleString(this._sprache || "de");
    let liest = Boolean(this._struktur.alles_lesen && this._hass.connection?.subscribeMessage), unvollstaendig = false;
    const umfang = () => {
      const daten = inhalt.data, alles = daten.alle_werte, gelesen = alles ? Object.keys(alles.werte).length : 0;
      const unbenutzt = daten.weitere_werte.werte.filter((x) => x.nicht_verwendet).length;
      const werte = Object.values(daten.messwerte).filter((x) => x.letzter_wert !== null).length + daten.weitere_werte.werte.length - unbenutzt;
      return [
        t.melden_inhalt_menue.replace("{n}", anzahl(daten.menuebaum.length)),
        ...(liest ? [t.melden_inhalt_alles_gleich] : alles?.vollstaendig ? [t.melden_inhalt_alles.replace("{n}", anzahl(gelesen))] : [...(gelesen ? [t.melden_inhalt_teil.replace("{n}", anzahl(gelesen))] : []), t.melden_inhalt_werte.replace("{n}", anzahl(werte)), ...(unbenutzt ? [t.melden_inhalt_nicht_verwendet] : [])]),
        t.melden_inhalt_anlage,
        ...(Object.keys(daten.schreibzugriff?.zeitprogramme || {}).length ? [t.melden_inhalt_zeiten] : []),
        t.melden_inhalt_version,
        t.melden_inhalt_angaben,
        t.melden_inhalt_kennung,
      ].map((zeile) => `<li>${e(zeile)}</li>`).join("");
    };
    const feld = (name, text, eingabe, hilfe = "") => `<label><span>${e(text)}</span><span class="eta-eingabe">${eingabe}</span>${hilfe ? `<small>${e(hilfe)}</small>` : ""}</label>`;
    formular.innerHTML =
      oben +
      feld("kessel", t.melden_kessel, `<select name="kessel" required><option value="">${e(t.melden_waehlen)}</option>${MELDEN_KESSEL.map(([wert, text]) => `<option value="${e(wert)}">${e(text ? t[`melden_kessel_${text}`] : wert)}</option>`).join("")}</select>`) +
      feld("modell", t.melden_modell, `<input name="modell" maxlength="40" autocomplete="off" placeholder="${e(t.melden_modell_beispiel)}">`) +
      feld("software", t.melden_software, `<input name="software" maxlength="20" autocomplete="off" placeholder="3.66.1">`, t.melden_software_hilfe) +
      feld("fehlt", t.melden_fehlt, `<textarea name="fehlt" maxlength="500" rows="3" placeholder="${e(t.melden_fehlt_beispiel)}"></textarea>`) +
      (vorschau.gesendet ? "" : rueckfragen) +
      (liest ? `<div class="eta-lesen"></div>` : "") +
      `<div class="eta-bericht-inhalt"><b>${e(t.melden_inhalt)}</b><ul>${umfang()}</ul><details><summary>${e(t.melden_vollstaendig)}</summary><pre tabindex="0"></pre></details><p>${e(t.melden_nicht)}</p></div>` +
      `<p class="eta-hinweis">${e(t.melden_wohin)} <a href="${e(vorschau.adresse)}" target="_blank" rel="noopener noreferrer">${e(t.melden_datenschutz)}</a></p>` +
      `<label class="eta-haken"><input type="checkbox" name="zustimmen" required><span>${e(t.melden_zustimmen)}</span></label>` +
      knoepfe(true);
    const angaben = () => Object.fromEntries(["kessel", "modell", "software", "fehlt"].map((name) => [name, formular.elements[name].value.trim()]).filter(([, wert]) => wert));
    const erlaubt = () => (kennt ? { rueckfragen: formular.elements.rueckfragen.checked } : {});
    nachsehen();
    const ganz = formular.querySelector("details");
    const fuellen = () => {
      if (ganz.open) ganz.querySelector("pre").textContent = JSON.stringify({ angaben: angaben(), ...erlaubt(), ...inhalt }, null, 1);
    };
    const neuerUmfang = () => {
      formular.querySelector(".eta-bericht-inhalt ul").innerHTML = umfang();
      fuellen();
    };
    if (liest) this._allesLesen(formular, eintrag, nummer, (fassung) => {
      ({ nummer, inhalt } = fassung);
      liest = !inhalt.data.alle_werte.vollstaendig;
      neuerUmfang();
      return nummer;
    }, () => {
      unvollstaendig = this._struktur.alles_lesen > 1;
      liest = false;
      neuerUmfang();
    });
    ganz.addEventListener("toggle", fuellen);
    formular.addEventListener("input", fuellen);
    formular.addEventListener("submit", async (ereignis) => {
      ereignis.preventDefault();
      const knopf = formular.querySelector('button[type="submit"]');
      if (knopf.disabled) return;
      const gesperrt = [knopf, ...formular.querySelectorAll("[data-zurueck], [data-zurueckziehen]")];
      for (const x of gesperrt) x.disabled = true;
      knopf.textContent = t.melden_sendet;
      zeigen("");
      try {
        await this._hass.callWS({ type: "eta_heating_ws/meldung_senden", eintrag, nummer, angaben: angaben(), ...erlaubt(), ...(unvollstaendig ? { unvollstaendig } : {}) });
        formular.innerHTML = zurueckziehbar(`${t.melden_danke} ${t.melden_danke_mehr}`) + knoepfe(false);
        formular.querySelector("[data-bisher]").setAttribute("role", "status");
        formular.querySelector("[data-zurueck]").focus();
      } catch (fehler) {
        for (const x of gesperrt) x.disabled = false;
        knopf.textContent = t.melden_senden;
        if (fehler?.code === "ungewiss") {
          formular.querySelector("[data-bisher]")?.remove();
          formular.insertAdjacentHTML("afterbegin", zurueckziehbar(t.melden_offen));
          zeigen(t.melden_grund_ungewiss);
          return;
        }
        zeigen(`${t.melden_nicht_gesendet}: ${grund(fehler)}`);
      }
    });
    formular.elements.kessel.focus();
  }

  /**
   * Fragt im offenen Fenster, ob die letzte Lieferung zurückgenommen
   * werden soll, und nennt, was dabei mit dem Vorrat an der Heizung
   * geschieht - wie die Integration es entscheidet, siehe
   * async_lieferung_zuruecknehmen. Abbrechen schließt das Fenster.
   */
  _ruecknahmeFragen(letzte, letzteText, schreibtVorrat, kg) {
    const t = this._t;
    const frage = document.createElement("form");
    frage.className = "eta-formular";
    const sinkt = schreibtVorrat && letzte.vorrat_geschrieben === true;
    frage.innerHTML =
      `<p>${e(t.zuruecknehmen_frage)}<br><b>${e(letzteText)}</b></p>` +
      `<p class="eta-hinweis">${sinkt ? `<b>${e(t.vorrat_sinkt.replace("{menge}", kg(Number(letzte.menge))))}</b>` : e(letzte.nachtrag ? t.nachtrag_zurueck : t.vorrat_bleibt_zurueck)}</p>` +
      this._formularKnoepfe(t.zuruecknehmen);
    frage.addEventListener("submit", (ereignis) => {
      ereignis.preventDefault();
      this._formularAusfuehren(frage, () => this._hass.callService("eta_heating_ws", "lieferung_zuruecknehmen", { config_entry_id: this._struktur.eintrag }));
    });
    this._dialog.querySelector("b").textContent = t.zuruecknehmen_titel;
    this._dialog.querySelector(".eta-dialog-inhalt").replaceChildren(frage);
    frage.querySelector('button[type="submit"]').focus();
  }

  /**
   * Schließt das Fenster der Karte - das mit den Zeiten ebenso wie die
   * des Pelletlagers. vonZurueck: "Zurück" hat den Eintrag im Verlauf
   * schon genommen - sonst nimmt ihn das Schließen.
   */
  _zeitenSchliessen(vonZurueck = false) {
    if (!this._fensterOffen) return;
    window.removeEventListener("popstate", this._zurueck);
    this._fensterOffen = false;
    this._zeitKarte = null;
    this._dialog.querySelector(".eta-dialog-inhalt").replaceChildren();
    if (this._dialog.open) this._dialog.close();
    if (!vonZurueck && history.state?.etaZeiten) history.back();
  }

  /**
   * Quittiert eine Störung in Home Assistant. An die Heizung geht nichts.
   * Danach steht QUITTUNG_ZEIGEN lang da, dass sie dort weiter ansteht und
   * wo es sich zurücknehmen lässt, siehe _banner und _quittierteListe.
   * Klappt es nicht, sagt Home Assistant es unten am Rand. Steht die
   * Störung inzwischen nicht mehr an, ist nichts zu sagen: Sie verschwindet
   * dann von selbst aus der Karte.
   */
  _quittieren(block, text) {
    const zeichnen = () => {
      this._neuZeichnen = true;
      this._zeichnen();
    };
    this._quittungSenden(block, text, true).then((erledigt) => {
      if (!erledigt) return;
      this._quittung = { block, text, bis: Date.now() + QUITTUNG_ZEIGEN };
      zeichnen();
      setTimeout(() => this.isConnected && zeichnen(), QUITTUNG_ZEIGEN + 50);
    });
  }

  /** true: geändert. false: Es war nichts mehr zu ändern. null: Es hat nicht geklappt, das ist dann schon gesagt. */
  async _quittungSenden(block, meldung, quittiert) {
    try {
      const antwort = await this._hass.callWS({ type: "eta_heating_ws/stoerung_quittieren", eintrag: this._struktur.eintrag, block, meldung, quittiert });
      return Boolean(antwort?.erledigt);
    } catch {
      this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message: this._t.quittieren_fehler }, bubbles: true, composed: true }));
      return null;
    }
  }

  /** Was in Home Assistant quittiert ist, je mit einer Taste zum Zurücknehmen - oder null, wenn es nichts gibt. */
  _quittierteListe() {
    const t = this._t;
    const melder = this._hass.states[this._struktur.entitaeten?.stoerung];
    const liste = (melder?.attributes?.quittiert || []).map((f) => ({ block: f?.funktionsblock || "", text: f?.meldung || "" }));
    if (!liste.length) return null;
    const kasten = document.createElement("div");
    kasten.className = "eta-quittiert";
    kasten.innerHTML = `<b class="eta-abschnitt">${e(t.quittiert_titel)}</b><div class="eta-wahlliste">${liste.map((m, i) => `<div class="eta-wahl"><span><b>${e(m.text)}</b><small>${e(m.block)}</small></span><button type="button" class="eta-textknopf" data-zurueck="${i}" aria-label="${e(`${t.quittieren_zurueck}: ${m.block} ${m.text}`)}">${e(t.quittieren_zurueck)}</button></div>`).join("")}</div><p class="eta-hinweis">${e(t.quittiert_hinweis)}</p>`;
    kasten.addEventListener("click", async (ereignis) => {
      const knopf = ereignis.target.closest?.("[data-zurueck]");
      if (!knopf) return;
      const { block, text } = liste[Number(knopf.dataset.zurueck)];
      knopf.disabled = true;
      if ((await this._quittungSenden(block, text, false)) === null) {
        knopf.disabled = false;
        return;
      }
      this._quittung = null;
      knopf.closest(".eta-wahl").remove();
      if (!kasten.querySelector("[data-zurueck]")) kasten.remove();
    });
    return kasten;
  }

  /**
   * Führt eine Taste aus. Das Abbrechen des Aschebox-Plans fragt vorher in
   * der Karte nach. Entaschen merkt der erste Tipp nur vor, der zweite
   * nimmt es zurück, wie am Display. Nach allem, was die Karte umbaut,
   * ruht sie kurz, siehe _klick.
   */
  _aktion(knopf) {
    const aktion = knopf.dataset.aktion;
    if (this._nurAnsehen && !["aufklappen", "dialog-zu"].includes(aktion)) return;
    if (["aufklappen", "entaschen", "plan", "ja", "nein", "modus", "modus-wahl", "quittieren"].includes(aktion)) this._ruhigBis = Date.now() + DOPPELTIPP;
    if (aktion === "zeiten") {
      this._zeitenOeffnen(knopf.dataset.teil);
      return;
    }
    if (aktion === "dialog-zu") {
      this._zeitenSchliessen();
      return;
    }
    if (aktion === "lieferung" || aktion === "lager-einstellen") {
      this._lagerFenster(aktion);
      return;
    }
    if (aktion === "eigene-werte") {
      this._eigeneFenster();
      return;
    }
    if (aktion === "anlage-melden") {
      this._meldenFenster();
      return;
    }
    if (aktion === "melden-nie") {
      this._meldenNie();
      return;
    }
    if (aktion === "rueckfragen-ja" || aktion === "rueckfragen-nein") {
      this._rueckfragenAntwort(aktion === "rueckfragen-ja");
      return;
    }
    if (aktion === "nachrichten") {
      this._nachrichtenFenster();
      return;
    }
    if (aktion === "heizkurve") {
      this._kurvenFenster(knopf.dataset.teil);
      return;
    }
    if (aktion === "saison") {
      this._saisonFenster();
      return;
    }
    if (aktion === "lieferungen") {
      this._lieferungenFenster();
      return;
    }
    if (aktion === "quittieren") {
      this._quittieren(knopf.dataset.block, knopf.dataset.meldung);
      return;
    }
    const entitaeten = this._struktur?.entitaeten || {};
    const dienst = (bereich, name, daten) => this._hass.callService(bereich, name, daten);
    if (aktion === "kessel" && entitaeten.kessel_schalter) {
      dienst("switch", knopf.getAttribute("aria-pressed") === "true" ? "turn_off" : "turn_on", { entity_id: entitaeten.kessel_schalter });
    } else if (aktion === "schalter") {
      dienst("switch", knopf.getAttribute("aria-pressed") === "true" ? "turn_off" : "turn_on", { entity_id: knopf.dataset.ziel });
    } else if (aktion === "modus" && "dauer" in knopf.dataset) {
      const { ziel: id, modus } = knopf.dataset;
      this._modusFrage = this._modusFrage?.id === id && this._modusFrage.modus === modus ? null : { id, modus };
    } else if (aktion === "modus" || aktion === "modus-wahl") {
      this._modusFrage = null;
      dienst("select", "select_option", { entity_id: knopf.dataset.ziel, option: knopf.dataset.modus });
    } else if (aktion === "aufklappen") {
      this._offen = this._offen === knopf.dataset.teil ? null : knopf.dataset.teil;
    } else if (aktion === "soll") {
      this._sollStellen(knopf.dataset.ziel, Number(knopf.dataset.wert));
    } else if (aktion === "entaschen") {
      const zurueck = knopf.hasAttribute("data-vorgemerkt");
      dienst(zurueck ? "eta_heating_ws" : "button", zurueck ? "entaschung_zuruecknehmen" : "press", { entity_id: knopf.dataset.ziel });
    } else if (aktion === "plan") {
      this._frage = aktion;
    } else if (aktion === "ja" || aktion === "nein") {
      const ziel = entitaeten.aschebox_plan_abbrechen;
      if (aktion === "ja" && ziel) dienst("button", "press", { entity_id: ziel });
      this._frage = null;
    } else {
      return;
    }
    this._neuZeichnen = true;
    this._zeichnen();
  }
}

const SEITENSTIL = `
  :host { display: block; min-height: 100%; color: var(--primary-text-color); background: var(--primary-background-color); }
  * { box-sizing: border-box; }
  header { position: sticky; top: 0; z-index: 4; display: flex; align-items: center; gap: 4px 12px; min-height: calc(var(--header-height, 56px) + var(--safe-area-inset-top, 0px)); padding: var(--safe-area-inset-top, 0px) calc(12px + var(--safe-area-inset-right, 0px)) 0 calc(12px + var(--safe-area-content-inset-left, var(--safe-area-inset-left, 0px))); background: var(--app-header-background-color, var(--primary-color)); color: var(--app-header-text-color, var(--text-primary-color, #fff)); border-bottom: var(--app-header-border-bottom, none); }
  h1 { margin: 0 auto 0 4px; font: inherit; font-size: 20px; font-weight: 400; }
  button { min-height: 40px; padding: 0 14px; border: 0; background: transparent; color: inherit; font: inherit; font-size: 14px; font-weight: 500; white-space: nowrap; cursor: pointer; }
  button:focus-visible { outline: 2px solid currentColor; outline-offset: -2px; }
  .menue { flex: none; width: 48px; height: 48px; padding: 12px; margin-left: -8px; border-radius: 50%; }
  .menue[hidden] { display: none; }
  .menue svg { display: block; width: 24px; height: 24px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; }
  .wahl { display: flex; border-radius: 20px; background: color-mix(in srgb, currentColor 8%, transparent); }
  .wahl button { border-radius: 20px; }
  .wahl button[aria-pressed="true"] { background: color-mix(in srgb, currentColor 16%, transparent); }
  .kurz { display: none; }
  main { max-width: 1500px; margin: 0 auto; padding: 0 var(--safe-area-inset-right, 0px) var(--safe-area-inset-bottom, 0px) var(--safe-area-content-inset-left, var(--safe-area-inset-left, 0px)); }
  main[data-ansicht="kompakt"] { max-width: 560px; }
  @media (max-width: 480px) {
    .lang { display: none; }
    .kurz { display: inline; }
    .wahl button { padding: 0 11px; }
  }
`;

/**
 * Die Seite hinter dem Eintrag "ETA" in der Seitenleiste von Home
 * Assistant, siehe seitenleiste.py. Sie zeigt je Heizung eine Karte "ETA
 * Übersicht" und darüber die Wahl der Ansicht. Die Wahl merkt sich der
 * Browser, sie gilt also je Gerät: am Wandtablet das Anlagenbild, am
 * Handy die Kacheln. So beginnt die Seite auch ohne Wahl.
 *
 * Welche Heizungen dazugehören, nennt Home Assistant in panel.config.
 * Eine, die nur Administratoren sehen sollen, fehlt für alle anderen.
 */
class EtaSeite extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML = `<style>${SEITENSTIL}</style><header><button type="button" class="menue" hidden>${ICON.menue}</button><h1>ETA</h1><div class="wahl" role="group">${["anlagenbild", "kacheln", "kompakt"].map((wert) => `<button type="button" data-ansicht="${wert}"></button>`).join("")}</div></header><main></main>`;
    this._menue = this.shadowRoot.querySelector(".menue");
    this._inhalt = this.shadowRoot.querySelector("main");
    this._karten = [];
    this._anlagen = "";
    this._beschriftet = "";
    this._gewaehlt = null;
    try {
      this._gewaehlt = localStorage.getItem(SEITE_ANSICHT);
    } catch (fehler) {
      this._gewaehlt = null;
    }
    this._menue.addEventListener("click", () => this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true })));
    this.shadowRoot.querySelector(".wahl").addEventListener("click", (ereignis) => {
      const knopf = ereignis.target.closest("[data-ansicht]");
      if (knopf) this._ansichtWaehlen(knopf.dataset.ansicht);
    });
  }

  /**
   * Home Assistant legt die Seite an, sobald die Datei geladen ist - das
   * kann vor der Anmeldung des Elements sein. Was es bis dahin gesetzt
   * hat, liegt dann neben den Settern und wird hier nachgereicht.
   */
  connectedCallback() {
    for (const name of ["panel", "narrow", "hass"]) {
      if (!Object.prototype.hasOwnProperty.call(this, name)) continue;
      const wert = this[name];
      delete this[name];
      this[name] = wert;
    }
  }

  set panel(panel) {
    this._panel = panel;
    this._aufbauen();
  }

  set narrow(schmal) {
    this._schmal = Boolean(schmal);
    this._kopf();
    this._einstellen();
  }

  set hass(hass) {
    this._hass = hass;
    this._kopf();
    this._aufbauen();
    this._karten.forEach((karte) => {
      karte.hass = hass;
    });
  }

  get _ansicht() {
    if (ANSICHTEN.includes(this._gewaehlt)) return this._gewaehlt;
    return this._schmal ? "kacheln" : "anlagenbild";
  }

  _ansichtWaehlen(ansicht) {
    this._gewaehlt = ansicht;
    try {
      localStorage.setItem(SEITE_ANSICHT, ansicht);
    } catch (fehler) {
      this._gewaehlt = ansicht;
    }
    this._einstellen();
  }

  /**
   * Der Knopf für die Seitenleiste steht da, wo Home Assistant ihn auf
   * seinen eigenen Seiten zeigt: wenn sie eingeklappt oder ganz
   * ausgeblendet ist - nicht im Kiosk-Modus und nicht in einer App, die
   * selbst eine Seitenleiste mitbringt.
   */
  _kopf() {
    const hass = this._hass;
    if (!hass) return;
    this._menue.hidden = !(this._schmal || hass.dockedSidebar === "always_hidden") || Boolean(hass.kioskMode) || hass.auth?.external?.config?.hasSidebar === true;
    const code = sprache(hass.locale?.language || hass.language);
    if (code === this._beschriftet) return;
    this._beschriftet = code;
    const t = TEXTE[code];
    this._menue.setAttribute("aria-label", t.seitenleiste);
    this.shadowRoot.querySelector(".wahl").setAttribute("aria-label", t.ansicht_wahl);
    this.shadowRoot.querySelectorAll("button[data-ansicht]").forEach((knopf) => {
      const name = t[`ansicht_${knopf.dataset.ansicht}`];
      knopf.innerHTML = knopf.dataset.ansicht === "anlagenbild" ? `<span class="lang">${e(name)}</span><span class="kurz">${e(t.ansicht_kurz)}</span>` : e(name);
    });
  }

  /** Legt die Karten an - neu nur, wenn sich die Heizungen geändert haben. */
  _aufbauen() {
    if (!this._hass || !this._panel) return;
    const anlagen = (this._panel.config?.anlagen || []).filter((a) => !a.nur_admin || this._hass.user?.is_admin).map((a) => a.eintrag);
    if (anlagen.join() === this._anlagen) return;
    this._anlagen = anlagen.join();
    this._karten = anlagen.map((eintrag) => {
      const karte = document.createElement(KARTE);
      karte.dataset.anlage = eintrag;
      karte.isPanel = true;
      return karte;
    });
    this._einstellen();
    this._karten.forEach((karte) => {
      karte.hass = this._hass;
    });
    this._inhalt.replaceChildren(...this._karten);
  }

  _einstellen() {
    const ansicht = this._ansicht;
    if (this._inhalt.dataset.ansicht !== ansicht) {
      this._inhalt.dataset.ansicht = ansicht;
      this.shadowRoot.querySelectorAll("button[data-ansicht]").forEach((knopf) => knopf.setAttribute("aria-pressed", String(knopf.dataset.ansicht === ansicht)));
    }
    this._karten.forEach((karte) => {
      if (karte.dataset.ansicht === ansicht) return;
      karte.dataset.ansicht = ansicht;
      karte.setConfig({ ansicht, anlage: karte.dataset.anlage });
    });
  }
}

/**
 * Erst anmelden, wenn Home Assistant steht - siehe eta-zeitprogramm-karte.js.
 */
function anmelden() {
  if (!customElements.get(KARTE)) {
    customElements.define(KARTE, EtaUebersichtKarte);
  }
  if (!customElements.get(SEITE)) {
    customElements.define(SEITE, EtaSeite);
  }
}

customElements.whenDefined("home-assistant").then(anmelden);

window.customCards = window.customCards || [];
if (!window.customCards.some((karte) => karte.type === KARTE)) {
  window.customCards.push({
    type: KARTE,
    name: "ETA Übersicht",
    description: TEXTE[sprache(document.documentElement.lang)].karte_beschreibung,
    preview: false,
    documentationURL: "https://github.com/dorsch95/ha-eta-webservices#-dashboard-karte",
  });
}
