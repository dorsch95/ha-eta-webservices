# ETA Web-Services für Home Assistant

<a href="https://buymeacoffee.com/dorsch95"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="60"></a> <a href="https://github.com/dorsch95/ha-eta-webservices" title="Stern auf GitHub geben"><img src="https://raw.githubusercontent.com/dorsch95/ha-eta-webservices/main/bilder/stern.png" alt="Star on GitHub" height="60"></a>

[![hacs_badge](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://github.com/hacs/integration)
[![Downloads](https://img.shields.io/github/downloads/dorsch95/ha-eta-webservices/total?label=Downloads)](https://github.com/dorsch95/ha-eta-webservices/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Bindet **ETA-Heizungen** über die eingebauten Webservices (ETAtouch) in Home Assistant ein: Pellet-, Hackgut- und Stückholzkessel samt Pufferspeichern, Warmwasser, Heizkreisen, Solaranlage, PV-Heizmodul, Pelletlager, zweitem Wärmeerzeuger, Fremdwärme und Fernleitung. Alles läuft lokal im Heimnetz. Ins Internet geht nichts - außer einer Meldung über deine Anlage, wenn du sie selbst absendest. Nach Antworten darauf sieht Home Assistant nur nach, wenn du es erlaubst, siehe [Anlage melden](#anlage-melden).

- **Einfach einzurichten:** Du gibst nur die IP-Adresse der Heizung ein. Was deine Anlage hat, liest die Integration selbst aus.
- **Fertige Dashboard-Karten:** „ETA Übersicht“ zeigt deine Anlage als Anlagenbild, als Kacheln oder kompakt, ohne YAML und mit eigenen Zeichnungen, für PC, Tablet und Handy.
- **Pelletverbrauch:** im Energie-Dashboard und je Tag, Woche und Jahr, auf Wunsch mit Kosten.
- **Verbrauchsprognose:** lernt aus deinem Verlauf und sagt, wann das Pelletlager leer ist.
- **Bedienen:** Kesselschalter, Betriebsart, Thermostat, Zeitprogramm, Heizkurve und Aschebox-Plan, soweit deine Anlage es zulässt. Für Mitbewohner oder Gäste gibt es die Karte auch **nur zum Ansehen**.

> ℹ️ Benötigt Home Assistant **2026.9** oder neuer.

**Inhalt:** [Vorbereitung](#-vorbereitung-an-der-heizung) · [Installation](#-installation) · [Einrichtung](#-einrichtung) · [Entitäten](#-entitäten) · [Dashboard-Karten](#-dashboard-karten) · [Was deine Anlage liefert](#-was-deine-anlage-liefert) · [Verbrauch und Energie-Dashboard](#-verbrauch-kosten-und-energie-dashboard) · [Prognose](#-verbrauchsprognose-und-reichweite-des-lagers) · [Schalten und Einstellen](#-schalten-und-einstellen) · [Störungen](#-störungen) · [Blueprints](#-blueprints) · [Fehlersuche](#-fehlersuche)

## 👀 So sieht es aus

[![Das Anlagenbild der Karte ETA Übersicht in Bewegung: Pellets laufen zum Kessel, Wärme fließt in den Pufferspeicher und weiter zu Heizkreisen und Frischwassermodul](https://raw.githubusercontent.com/dorsch95/ha-eta-webservices/main/bilder/anlagenbild_bewegt.webp)](https://dorsch95.github.io/ha-eta-webservices/)

**[Karte ausprobieren](https://dorsch95.github.io/ha-eta-webservices/)** - im Browser, mit Beispielwerten und ohne Home Assistant.

![Die Karte ETA Übersicht im hellen Design: am PC als Anlagenbild mit Pelletlager, Kessel, Solar, PV-Heizmodul, Pufferspeicher, zwei Heizkreisen und Frischwassermodul, daneben kompakt am Handy](https://raw.githubusercontent.com/dorsch95/ha-eta-webservices/main/bilder/vorschau_hell.webp)

![Dieselbe Karte im dunklen Design: am PC als Kacheln, daneben kompakt am Handy](https://raw.githubusercontent.com/dorsch95/ha-eta-webservices/main/bilder/vorschau_dunkel.webp)

Die Karte [ETA Übersicht](#karte-eta-übersicht) als Anlagenbild, als Kacheln und kompakt am Handy, im hellen und im dunklen Design. Die Werte sind Beispiele.

<details>
<summary>🇬🇧 <b>English summary</b></summary>

**ETA Web-Services** reads ETA heating systems (pellet, wood chip and log boilers with buffer tanks, hot water, heating circuits, solar, PV heating module, pellet store and more) **entirely locally** via the ETAtouch webservices built into the boiler. Boiler and heating circuits can be operated as far as the heating system allows it.

- Requires Home Assistant 2026.9 or newer. Install via the Marketplace (Home Assistant 2026.11 and newer) or HACS (older versions), restart, then **Settings → Devices & services → Add integration → ETA Web-Services**. Enter the boiler's IP address (port 8080) and confirm what the integration found.
- Values are found by their names in the boiler's menu tree, not by fixed addresses. The search uses the German menu names. If a part is not recognised, pick it from the list during setup.
- What your system does not have gets no sensor. A value the search misses on an older or unusual system can be assigned by hand under **Configure → Assign missing values**.
- Each part of the system (boiler, buffer tank, hot water, heating circuits, pellet store, ...) is its own sub-device of *ETA Heizung* and can have its own area. Entity IDs are the same in every language (e.g. `sensor.eta_heizung_kesseltemperatur`), display names are translated.
- The card **ETA Overview** needs no YAML: add it like any other card and pick tiles, a system diagram or a compact list. [Try it in your browser](https://dorsch95.github.io/ha-eta-webservices/?sprache=en) with example values. The card **ETA Zeitprogramm** shows and edits time programs.
- What can be operated: boiler on/off, heating circuit modes, thermostat, time programs, ash box plan, pellet store and buffer tank volume, and locking the boiler while a wood stove heats. The integration writes nothing on its own unless you set it up. For guests, the card has a **view only** option.
- A self-learning forecast predicts tomorrow's pellet consumption and the day the pellet store runs empty.
- Any other value from the boiler's menu tree can be added as a read-only sensor under **Configure → Select additional values**.
- Tested with webservices 1.2 and two older controls with webservices 1.1 (read-only there).
- Problems: open an [issue](https://github.com/dorsch95/ha-eta-webservices/issues/new/choose) and attach the **diagnostics file** (device page → *Download diagnostics*). The IP address is redacted.

</details>

---

## 🔧 Vorbereitung an der Heizung

1. Auf der Anlage läuft **Systemsoftware x.20.0 oder neuer**.
2. Die Anlage ist bei [meinETA](https://meineta.at) registriert.
3. Am Touch-Display unten links den **Werkzeugkasten** öffnen, dann **Internet & Schnittstellen → meinETA Zugang**.
4. Dort die **Webservices** aktivieren.

Zur Probe im Browser `http://<IP-der-Heizung>:8080/user/menu` öffnen: Erscheint eine XML-Seite, ist alles bereit.

Geprüft ist die Integration mit **Webservices 1.2** und an einer älteren Regelung mit **Webservices 1.1**. Die Version deiner Anlage steht in Home Assistant am Gerät *ETA Heizung*.

## 🚀 Installation

Seit Home Assistant 2026.11 heißt HACS **Marketplace** und ist in Home Assistant eingebaut. Ältere Versionen (ab 2026.9) nutzen weiter HACS. Der Knopf öffnet jeweils das Richtige:

[![Im Marketplace oder in HACS öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=dorsch95&repository=ha-eta-webservices&category=integration)

Oder von Hand: **Marketplace** (ab 2026.11) oder **HACS** (ältere Versionen) öffnen, nach **ETA Web-Services** suchen, **Herunterladen**, Home Assistant neu starten.

## 🧭 Einrichtung

Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** die Integration **ETA Web-Services** wählen.

**1. Adresse der Heizung**

Trag die IP-Adresse der Heizung ein. Sie steht in der Geräteliste deines Routers. Der Port ist ab Werk `8080`.

**2. Deine Anlage bestätigen**

Die Integration liest aus, was an deiner Heizung vorhanden ist, und ordnet es selbst zu. Jedes Feld heißt wie am Display der Heizung und zeigt, was es ist, zum Beispiel „HK Bernd“ → **Heizkreis 1**. Das gelingt auch mit eigenen Namen. Stimmt alles, genügt **Weiter**. Sonst wählst du im Feld das richtige Teil aus.

- **Nicht verwendet:** Manche Heizung führt im Menü einen Puffer oder ein Warmwasser, das es an der Anlage nicht gibt. Misst dort kein Fühler etwas, steht der Eintrag in diesem zugeklappten Bereich und bekommt keine Sensoren. Ist das Teil doch vorhanden, wählst du es dort aus.
- **Fremderzeuger:** für einen Ofen, der nicht am Display der Heizung steht, siehe [Fremderzeuger](#fremderzeuger).

Darunter liegen zugeklappt die übrigen Einstellungen. Die Vorgaben passen für die meisten Anlagen:

| Bereich | Feld | Vorgabe | Bedeutung |
|---|---|---|---|
| Pellets | Heizwert der Pellets | 4,8 kWh/kg | Richtwert für ENplus A1 |
| Pellets | Pelletverbrauch je Zeitraum | an | heute, Woche und Jahr |
| Pellets | Pelletprognose und Reichweite des Lagers | an | siehe [Verbrauchsprognose](#-verbrauchsprognose-und-reichweite-des-lagers) |
| Pellets | Wettervorhersage | automatisch | für die Prognose |
| Abfrage | Abfrageintervall | 30 Sekunden | 1 bis 600. Bei wenigen Sekunden die Auslastung am Display der Anlage im Auge behalten |
| Abfrage | Schnelle Abfrage | 3 Sekunden | 0 = aus. Liest öfter, was sich schnell ändert: alles Schaltbare, Kessel-Zustand, Raumtemperatur und das Zapfen am Frischwassermodul |
| Abfrage | Störungsmeldungen auslesen | an | siehe [Störungen](#-störungen) |

**3. Puffervolumen**

Der Schritt erscheint nur beim älteren Funktionsblock „Puffer“: Trag die Liter vom Typenschild oder aus den Unterlagen ein. Beim PufferFlex liest die Integration das Gesamtvolumen von der Heizung. Ändern lässt sich beides später im Feld [Puffervolumen](#puffervolumen).

**Weitere Schritte, je nach Anlage**

- **Fremderzeuger**, wenn angekreuzt, siehe [Fremderzeuger](#fremderzeuger).
- **Wer hängt woran**, nur mit mehreren Pufferspeichern oder einer Fernleitung, siehe [Karte „ETA Übersicht“](#karte-eta-übersicht). Ob die Solaranlage den Warmwasserspeicher lädt, stellst du danach unter Konfigurieren ein.

**Zum Schluss**

Die Einrichtung endet mit einer Auswahl: **Einrichtung abschließen**, **Weitere Werte auswählen** oder **Fehlende Werte zuordnen**, siehe [Weitere Werte](#weitere-werte) und [Fehlende Werte](#fehlende-werte). Beides geht auch später unter **Konfigurieren**.

Danach zeigt Home Assistant die gefundenen Teile und fragt nach ihren Namen und Räumen. Trägt ein Heizkreis am Display einen eigenen Namen, steht er dort schon. Der Name des Heizkreises gilt auch in der Karte „ETA Übersicht“, siehe [Namen der Heizkreise](#namen-der-heizkreise).

Alles lässt sich später unter **Einstellungen → Geräte & Dienste → ETA Web-Services → Konfigurieren** ändern. Dort wählst du, was du ändern willst, alles andere bleibt, wie es ist:

| Menüpunkt | Was dort steht |
|---|---|
| Anlage | welcher Eintrag der Heizung welches Teil ist, Fremderzeuger, [fehlende Werte](#fehlende-werte) ausblenden. Dafür muss die Heizung erreichbar sein |
| Abfrage | Abfrageintervall, schnelle Abfrage, Störungsmeldungen, am Hackgutkessel auch **Austragung in Echtzeit** |
| Pellets | Heizwert, Verbrauch je Zeitraum, Prognose, Wettervorhersage |
| Schalten | Schalter [„Kessel sperren“](#kessel-sperren), danach [Raumfühler](#thermostat-und-raumfühler-aus-home-assistant) und [Zeitplan](#zeitprogramm-aus-home-assistant) je Heizkreis |
| Fremderzeuger | Name, Erkennung und was er sperrt, nur wenn er unter **Anlage** angekreuzt ist |
| Anlagenbild | wer woran hängt, nur mit mehreren Pufferspeichern, einer Fernleitung oder Solar neben einem Warmwasserspeicher |
| Seitenleiste | wer den Eintrag „ETA“ in der Seitenleiste sieht, siehe [Seite „ETA“](#seite-eta-in-der-seitenleiste) |
| Weitere Werte auswählen | siehe [Weitere Werte](#weitere-werte) |
| Fehlende Werte zuordnen | siehe [Fehlende Werte](#fehlende-werte) |

Die IP-Adresse steht im Drei-Punkte-Menü unter **Neu konfigurieren**. Den Pelletpreis stellst du nicht hier. Du gibst ihn mit einer Lieferung an, siehe [Pelletlager](#pelletlager-vorrat-fassungsvermögen-preis-und-lieferung).

### Namen der Heizkreise

Ein Heizkreis heißt in Home Assistant und in der Karte wie am Display der Heizung, wenn er dort umbenannt wurde, sonst „Heizkreis 1“ bis „Heizkreis 8“. Du kannst ihn auch in Home Assistant umbenennen: **Einstellungen → Geräte & Dienste → ETA Web-Services**, das Gerät des Heizkreises öffnen und den Stift oben rechts antippen. Dieser Name geht vor, und die Karte übernimmt ihn sofort. Am Display der Heizung ändert sich dadurch nichts. Dasselbe gilt für externe Anforderungen.

### Funktionsblock-Namen

Funktionsblöcke (FUB) sind die Einträge im Menü der Heizung. Sie lassen sich an der Steuerung umbenennen. Die Integration erkennt sie deshalb an ihrer Nummer im Menübaum und erst danach am Namen. Ab Werk heißen sie so:

| Komponente | Standardname |
|---|---|
| Kessel | `Kessel` |
| Pelletteil des SH TWIN | `Twin` |
| Pufferspeicher | `PufferFlex`, bei älteren Anlagen `Puffer`. Weitere heißen `PufferFlex 2` oder `Puffer 2` und so fort bis 8 |
| Frischwassermodul, Warmwasserspeicher | `FWM` oder `WW`. Weitere heißen `FWM 2` oder `WW 2` und so fort bis 8 |
| Heizkreis 1 bis 8 | `HK` (auch `HK1` oder `HK 1`). Weitere heißen `HK2` oder `HK 2` und so fort bis 8 |
| Pelletlager | `Lager` |
| Solaranlage | `Solar` |
| PV-Heizmodul | `PVM` |
| Partikelabscheider | `Part.-Absch.` |
| Brennwert-Wärmetauscher | `Brennwert-WT` |
| Brenner | `Brenner` |
| Fremdwärme | `F.Wärme`, auch `Fremdwärme` oder `Ofen` |
| Fernleitung | `Fernl`. Weitere heißen `Fernl 2` und so fort bis 8 |
| Externe Anforderung | meist ein eigener Name, sonst `Externe Anforderung` |
| Außentemperatur | `Sys` |

Namen von Zusatzmodulen (etwa `HK 1.1`) und selbst vergebene trägst du hier ein. Den genauen Namen zeigt das Display der Heizung als Reiter über dem Funktionsblock.

---

## 📊 Entitäten

Jedes Teil der Anlage ist ein eigenes Gerät unter **ETA Heizung**: Kessel, Pufferspeicher, Warmwasser, Heizkreise, Pelletlager und so weiter. Jedem kannst du einen eigenen Raum geben, etwa den Heizkreis 1 ins Wohnzimmer. Was die ganze Anlage betrifft, steht am Gerät *ETA Heizung* selbst: Verbindung, Störung, Außentemperatur, Prognose, Pelletpreis und Animationen. Die Namen der Entitäten tragen das Teil nicht noch einmal, Home Assistant setzt den Namen des Geräts davor. Die Entitäts-IDs sind davon unberührt und in jeder Sprache gleich.

- **Nur gewählte Komponenten** bekommen Entitäten.
- **Führt deine Anlage einen Wert nicht, gibt es keinen Sensor dafür**, siehe [Fehlende Werte](#fehlende-werte).
- **Die Entitäts-IDs sind in jeder Sprache gleich**, nur der angezeigte Name ist übersetzt.
- **Schalter, Tasten und Einstellwerte** gibt es nur, soweit deine Anlage sie zum Ändern freigibt, siehe [Schalten und Einstellen](#-schalten-und-einstellen).

Gut zu wissen:

- **Pufferfühler:** PufferFlex hat 3 bis 9, der ältere Funktionsblock „Puffer“ 2 bis 5. Fühler 1 ist der oberste (Attribut `position`).
- **Puffervolumen:** ein Zahlenfeld, siehe [Puffervolumen](#puffervolumen). Mit ihm rechnet die Prognose.
- **Ladezustand:** PufferFlex meldet ihn, der ältere „Puffer“ nur mit mehr als zwei Fühlern. Sonst rechnet ihn die Integration aus den Fühlern: 0 % bis 30 °C, 100 % ab 80 °C. Der Sensor trägt dann das Attribut `berechnet`.
- **Weitere Speicher:** Pufferspeicher 2 bis 8 bringen Fühler, Zustand, Ladezustand, Puffervolumen und Ladepumpe mit, Warmwasser 2 bis 8 dieselben Werte wie das erste, Fernleitung 2 bis 8 ebenso.
- **Pumpen** melden `Ein` oder `Aus`.
- **Warmwasser:** Der Warmwasserspeicher hat eine **Ladepumpe**, das Frischwassermodul eine **Pufferpumpe**. Ob gerade Wasser fließt, zeigen **Durchfluss** und **Drehzahl**. Mit einem zweiten Fühler unten gibt es die **Temperatur unten**.
- **Kombispeicher:** Mit einem Warmwasserbereich im Puffer gibt es **Puffer Warmwasser**.

<details>
<summary><b>Alle Entitäten im Überblick</b> (aufklappen)</summary>

| Entität | Bedeutung | Einheit |
|---|---|---|
| **Kessel** | | |
| `sensor.eta_heizung_aschebox_leeren_nach` | Aschebox Leeren nach | kg |
| `sensor.eta_heizung_aschebox_verbrauch_seit_leerung` | Aschebox Verbrauch seit Leerung | kg |
| `sensor.eta_heizung_aschebox_voll_am` | Aschebox voraussichtlich voll am, siehe [Verbrauchsprognose](#-verbrauchsprognose-und-reichweite-des-lagers) | Datum |
| `sensor.eta_heizung_aussentemperatur` | Außentemperatur | °C |
| `sensor.eta_heizung_kessel_solltemperatur` | Solltemperatur | °C |
| `sensor.eta_heizung_kessel_zustand` | Zustand | Text |
| `sensor.eta_heizung_kesseldruck` | Druck | bar |
| `sensor.eta_heizung_kesseltemperatur` | Temperatur | °C |
| `sensor.eta_heizung_pellet_gesamtverbrauch` | Pellet Gesamtverbrauch | kg |
| `sensor.eta_heizung_kessel_volllaststunden` | Volllaststunden | h |
| `sensor.eta_heizung_kessel_warmeleistung` | Wärmeleistung | kW |
| `sensor.eta_heizung_kessel_warmemenge` | Wärmemenge | kWh |
| `sensor.eta_heizung_kessel_ertrag_heute` | Ertrag heute | kWh |
| `sensor.eta_heizung_kessel_stromverbrauch` | Stromverbrauch | kWh |
| `sensor.eta_heizung_heizungsumfeld_stromverbrauch` | Heizungsumfeld Stromverbrauch | kWh |
| `sensor.eta_heizung_pelletverbrauch_heute` | Pelletverbrauch seit Mitternacht | kg |
| `sensor.eta_heizung_pelletverbrauch_diese_woche` | Pelletverbrauch seit Montag | kg |
| `sensor.eta_heizung_pelletverbrauch_dieses_jahr` | Pelletverbrauch seit 1. Januar | kg |
| `sensor.eta_heizung_pelletverbrauch_diese_saison` | Pelletverbrauch seit 1. Juli, aus der Langzeitstatistik | kg |
| `sensor.eta_heizung_pelletverbrauch_letzte_saison` | Pelletverbrauch der Saison davor, 1. Juli bis 30. Juni | kg |
| `sensor.eta_heizung_pelletkosten_diese_saison` | Kosten seit 1. Juli zum heutigen Pelletpreis | EUR |
| `sensor.eta_heizung_pelletkosten_letzte_saison` | Kosten der Saison davor zum heutigen Pelletpreis | EUR |
| `sensor.eta_heizung_saisonvergleich` | Pellets je Heizgradtag gegenüber denselben Tagen des Vorjahres | % |
| `sensor.eta_heizung_pelletkosten_heute` … `_diese_woche`, `_dieses_jahr` | Kosten dazu, nur mit eingetragenem Pelletpreis | EUR |
| `sensor.eta_heizung_pellet_inhalt_tagesbehalter` | Pellet Inhalt Tagesbehälter | kg |
| `sensor.eta_heizung_pelletprognose_morgen` | Erwarteter Verbrauch morgen | kg |
| `sensor.eta_heizung_pelletprognose_treffsicherheit` | Wie gut die Prognose die letzten 14 Tage getroffen hat | % |
| `sensor.eta_heizung_pelletprognose_status` | Was die Prognose gerade tut („lernt noch“, „bereit“) | Text |
| `sensor.eta_heizung_restsauerstoff` | Restsauerstoff | % |
| `sensor.eta_heizung_rucklauftemperatur` | Rücklauftemperatur | °C |
| `sensor.eta_heizung_abgastemperatur` | Abgastemperatur | °C |
| `sensor.eta_heizung_verbrauch_seit_entaschung` | Verbrauch seit Entaschung | kg |
| `sensor.eta_heizung_hackgut_austragung_anforderung` | Austragung Anforderung | % |
| `sensor.eta_heizung_hackgut_austragung` | Austragung | Text |
| `sensor.eta_heizung_hackgut_stoker` | Stoker | Text |
| `sensor.eta_heizung_hackgutverbrauch_heute` … `_diese_woche`, `_dieses_jahr`, `_diese_saison`, `_letzte_saison` | am Hackgutkessel statt des Pelletverbrauchs, Richtwert, siehe [Hackgutkessel](#hackgutkessel) | kg |
| `sensor.eta_heizung_hackgutverbrauch_heute_m3` … `_diese_woche_m3`, `_dieses_jahr_m3`, `_diese_saison_m3`, `_letzte_saison_m3` | dieselben in Kubikmetern, wenn am [Hackgutkessel](#hackgutkessel) so gewählt. Die in kg entfallen dann | m³ |
| `sensor.eta_heizung_hackgut_gesamtverbrauch` | Hackgut seit der Inbetriebnahme, gerechnet aus der Laufzeit der Austragschnecke | m³ |
| `sensor.eta_heizung_hackgutprognose_morgen`, `…_treffsicherheit`, `…_status` | am Hackgutkessel statt der Pelletprognose | kg, %, Text |
| `number.eta_heizung_verbrauchskorrektur` | Verbrauchskorrektur der Heizung zum Einstellen, nur am Pelletkessel und nur, wenn die Anlage sie als beschreibbar meldet | von der Anlage |
| `number.eta_heizung_hackgut_korrekturfaktor` | Korrekturfaktor für den Verbrauch, nur am [Hackgutkessel](#hackgutkessel) | – |
| `select.eta_heizung_hackgutverbrauch_in` | Verbrauch in Kilogramm oder Kubikmetern, nur am [Hackgutkessel](#hackgutkessel) | – |
| `switch.eta_heizung_kessel` | Ein/Aus | Schalter |
| `switch.eta_heizung_kessel_sperren` | Kessel sperren, wenn in den Einstellungen angekreuzt oder wenn ein Fremderzeuger den Kessel sperrt | Schalter |
| `button.eta_heizung_kessel_entaschen` | Entaschen | Knopf |
| `button.eta_heizung_kessel_entaschen_stueckholz` | Entaschen Stückholz (nur am SH TWIN) | Knopf |
| `datetime.eta_heizung_aschebox_leeren_um` | Aschebox leeren um, startet den Aschebox-Plan | Datum/Uhrzeit |
| `sensor.eta_heizung_aschebox_plan` | Schritt des Aschebox-Plans | Text |
| `button.eta_heizung_aschebox_plan_abbrechen` | Aschebox-Plan abbrechen | Knopf |
| `select.eta_heizung_kessel_bild` | Bild in der Karte „ETA Übersicht“: automatisch oder ein bestimmter Kessel | Auswahl |
| **Pufferspeicher** | | |
| `sensor.eta_heizung_puffer_ladezustand` | Ladezustand | % |
| `sensor.eta_heizung_puffer_zustand` | Zustand | Text |
| `number.eta_heizung_puffervolumen` | Volumen zum Einstellen | L |
| `sensor.eta_heizung_puffer_ladepumpe` | Ladepumpe | Text |
| `sensor.eta_heizung_puffer_warmwasser` | Warmwasser | °C |
| `sensor.eta_heizung_puffer_warmwasser_zustand` | Warmwasser Zustand | Text |
| `sensor.eta_heizung_puffer_fuhler_1` … `_9` | je vorhandenem Pufferfühler einer | °C |
| `select.eta_heizung_puffer_bild` | Bild in der Karte „ETA Übersicht“: Melonengelb oder Silber | Auswahl |
| **Pufferspeicher 2 bis 8** (hier für Nummer 2, die weiteren heißen genauso mit ihrer Nummer) | | |
| `sensor.eta_heizung_puffer_2_zustand` | Zustand | Text |
| `sensor.eta_heizung_puffer_2_ladezustand` | Ladezustand | % |
| `number.eta_heizung_puffer_2_volumen` | Volumen zum Einstellen | L |
| `sensor.eta_heizung_puffer_2_ladepumpe` | Ladepumpe | Text |
| `sensor.eta_heizung_puffer_2_warmwasser` | Warmwasser | °C |
| `sensor.eta_heizung_puffer_2_warmwasser_zustand` | Warmwasser Zustand | Text |
| `sensor.eta_heizung_puffer_2_fuhler_1` … `_9` | je vorhandenem Pufferfühler einer | °C |
| `select.eta_heizung_puffer_2_bild` | Bild in der Karte „ETA Übersicht“: Melonengelb oder Silber | Auswahl |
| **FWM** (erstes Frischwassermodul oder erster Warmwasserspeicher) | | |
| `sensor.eta_heizung_fwm_warmwassertemperatur` | Warmwassertemperatur | °C |
| `sensor.eta_heizung_fwm_warmwassertemperatur_unten` | Warmwassertemperatur unten | °C |
| `sensor.eta_heizung_fwm_zirkulationspumpe` | Zirkulationspumpe | Text |
| `sensor.eta_heizung_fwm_zustand` | Zustand | Text |
| `sensor.eta_heizung_fwm_ladepumpe` | Ladepumpe | Text |
| `sensor.eta_heizung_fwm_pufferpumpe` | Pufferpumpe | Text |
| `sensor.eta_heizung_fwm_durchfluss` | Durchfluss | von der Anlage |
| `sensor.eta_heizung_fwm_pufferpumpe_drehzahl` | Pufferpumpe Drehzahl | von der Anlage |
| **Warmwasser 2 bis 8** (hier für Nummer 2, die weiteren heißen genauso mit ihrer Nummer) | | |
| `sensor.eta_heizung_warmwasser_2_temperatur` | Warmwassertemperatur | °C |
| `sensor.eta_heizung_warmwasser_2_temperatur_unten` | Warmwassertemperatur unten | °C |
| `sensor.eta_heizung_warmwasser_2_zirkulationspumpe` | Zirkulationspumpe | Text |
| `sensor.eta_heizung_warmwasser_2_zustand` | Zustand | Text |
| `sensor.eta_heizung_warmwasser_2_ladepumpe` | Ladepumpe | Text |
| `sensor.eta_heizung_warmwasser_2_pufferpumpe` | Pufferpumpe | Text |
| `sensor.eta_heizung_warmwasser_2_durchfluss` | Durchfluss | von der Anlage |
| `sensor.eta_heizung_warmwasser_2_pufferpumpe_drehzahl` | Pufferpumpe Drehzahl | von der Anlage |
| **Heizkreis 1** | | |
| `select.eta_heizung_heizkreis_1_betriebsart` | Betriebsart | Auswahl |
| `sensor.eta_heizung_heizkreis_anforderung` | Anforderung | Text |
| `sensor.eta_heizung_heizkreis_vorlauftemperatur` | Vorlauftemperatur | °C |
| `sensor.eta_heizung_heizkreis_raumtemperatur` | Raumtemperatur | °C |
| `sensor.eta_heizung_heizkreis_zeitprogramm` | Zeitprogramm | Text |
| `climate.eta_heizung_heizkreis_1_thermostat` | Thermostat | Thermostat |
| `select.eta_heizung_heizkreis_1_bild` | Bild in der Karte „ETA Übersicht“: Heizkörper oder Fußbodenheizung | Auswahl |
| **Heizkreis 2 bis 8** (hier für Nummer 2, die weiteren heißen genauso mit ihrer Nummer) | | |
| `select.eta_heizung_heizkreis_2_betriebsart` | Betriebsart | Auswahl |
| `sensor.eta_heizung_heizkreis_2_anforderung` | Anforderung | Text |
| `sensor.eta_heizung_heizkreis_2_vorlauftemperatur` | Vorlauftemperatur | °C |
| `sensor.eta_heizung_heizkreis_2_raumtemperatur` | Raumtemperatur | °C |
| `sensor.eta_heizung_heizkreis_2_zeitprogramm` | Zeitprogramm | Text |
| `climate.eta_heizung_heizkreis_2_thermostat` | Thermostat | Thermostat |
| `select.eta_heizung_heizkreis_2_bild` | Bild in der Karte „ETA Übersicht“: Heizkörper oder Fußbodenheizung | Auswahl |
| **Pelletlager** | | |
| `sensor.eta_heizung_lager_austragung` | Austragung | Text |
| `sensor.eta_heizung_lager_fassungsvermogen` | Fassungsvermögen | kg |
| `number.eta_heizung_lager_fassungsvermogen` | Fassungsvermögen zum Einstellen | kg |
| `number.eta_heizung_lager_vorrat` | Vorrat zum Einstellen, nur wenn die Anlage ihn als beschreibbar meldet | kg |
| `number.eta_heizung_pelletpreis` | Pelletpreis zum Einstellen, auch ohne Pelletlager; die Attribute nennen die eingetragenen Lieferungen | EUR/t |
| `sensor.eta_heizung_lager_fullstand` | Füllstand (Vorrat geteilt durch Fassungsvermögen) | % |
| `sensor.eta_heizung_lager_reicht_bis` | Tag, an dem das Lager voraussichtlich leer ist | Datum |
| `sensor.eta_heizung_lager_bestellen_bis` | Tag, an dem voraussichtlich die Warngrenze erreicht ist | Datum |
| `sensor.eta_heizung_lager_reichweite` | Tage, bis das Lager voraussichtlich leer ist | d |
| `sensor.eta_heizung_lager_vorrat` | Vorrat | kg |
| `sensor.eta_heizung_lager_warngrenze` | Warngrenze | kg |
| **Solar** | | |
| `sensor.eta_heizung_solar_ertrag_gestern` | Ertrag gestern | kWh |
| `sensor.eta_heizung_solar_ertrag_heute` | Ertrag heute | kWh |
| `sensor.eta_heizung_solar_kollektorpumpe` | Kollektorpumpe | Text |
| `sensor.eta_heizung_solar_kollektortemperatur` | Kollektortemperatur | °C |
| `sensor.eta_heizung_solar_kollektor_2_temperatur` | Kollektor 2 Temperatur | °C |
| `sensor.eta_heizung_solar_kollektor_1_ventil` | Kollektor 1 Ventil | Text |
| `sensor.eta_heizung_solar_kollektor_2_ventil` | Kollektor 2 Ventil | Text |
| `sensor.eta_heizung_solar_leistung` | Leistung | kW |
| `sensor.eta_heizung_solar_warmemenge` | Wärmemenge | kWh |
| `sensor.eta_heizung_solar_zustand` | Zustand | Text |
| **Partikelabscheider** | | |
| `sensor.eta_heizung_partikelabscheider_hochspannung` | Hochspannung | von der Anlage |
| `sensor.eta_heizung_partikelabscheider_strom` | Strom | von der Anlage |
| `sensor.eta_heizung_partikelabscheider_leistung` | Leistung | von der Anlage |
| `sensor.eta_heizung_partikelabscheider_netzteil_2_hochspannung` | Netzteil 2 Hochspannung | von der Anlage |
| `sensor.eta_heizung_partikelabscheider_netzteil_2_strom` | Netzteil 2 Strom | von der Anlage |
| `sensor.eta_heizung_partikelabscheider_netzteil_2_leistung` | Netzteil 2 Leistung | von der Anlage |
| `select.eta_heizung_partikelabscheider_bild` | Bild in der Karte „ETA Übersicht“: automatisch, kurze oder lange Elektrode | Auswahl |
| **Brennwert-Wärmetauscher** | | |
| `sensor.eta_heizung_brennwert_warmetauscher_zustand` | Brennwert-Wärmetauscher Zustand | Text |
| **Pelletbrenner am SH TWIN** (die Werte des Stückholzkessels stehen unter Kessel) | | |
| `switch.eta_heizung_pelletbrenner` | Pelletbrenner Ein/Aus | Schalter |
| `sensor.eta_heizung_pelletbrenner_zustand` | Pelletbrenner Zustand | Text |
| `sensor.eta_heizung_pelletbrenner_einschub` | Pelletbrenner Einschub | % |
| `sensor.eta_heizung_pelletbrenner_kesseltemperatur` | Pelletbrenner Kesseltemperatur | °C |
| `sensor.eta_heizung_pelletbrenner_abgastemperatur` | Pelletbrenner Abgastemperatur | °C |
| `sensor.eta_heizung_pelletbrenner_restsauerstoff` | Pelletbrenner Restsauerstoff | % |
| `sensor.eta_heizung_pelletbrenner_volllaststunden` | Pelletbrenner Volllaststunden | h |
| **PV-Heizmodul** | | |
| `sensor.eta_heizung_pv_heizmodul_ertrag_gestern` | Ertrag gestern | kWh |
| `sensor.eta_heizung_pv_heizmodul_ertrag_heute` | Ertrag heute | kWh |
| `sensor.eta_heizung_pv_heizmodul_gesamtenergie` | Gesamtenergie | kWh |
| `sensor.eta_heizung_pv_heizmodul_heizstab` | Heizstab | kW |
| `sensor.eta_heizung_pv_heizmodul_temperatur_mitte` | Temperatur Mitte | °C |
| `sensor.eta_heizung_pv_heizmodul_temperatur_oben` | Temperatur oben | °C |
| `sensor.eta_heizung_pv_heizmodul_temperatur_unten` | Temperatur unten | °C |
| `sensor.eta_heizung_pv_heizmodul_zustand` | Zustand | Text |
| **Brenner** | | |
| `sensor.eta_heizung_brenner_anforderung` | Anforderung | Text |
| `sensor.eta_heizung_brenner_temperatur` | Temperatur | °C |
| `sensor.eta_heizung_brenner_leistung_soll` | Leistung Soll | kW |
| `sensor.eta_heizung_brenner_volllaststunden` | Volllaststunden | h |
| `sensor.eta_heizung_brenner_zustand` | Zustand | Text |
| `select.eta_heizung_brenner_bild` | Bild in der Karte „ETA Übersicht“: Gastherme, Ölkessel, Kaminofen oder Allgemein | Auswahl |
| **Fremdwärme** | | |
| `sensor.eta_heizung_fremdwarme_temperatur` | Temperatur | °C |
| `sensor.eta_heizung_fremdwarme_speichertemperatur` | Speichertemperatur | °C |
| `sensor.eta_heizung_fremdwarme_zustand` | Zustand | Text |
| `sensor.eta_heizung_fremdwarme_ladepumpe` | Ladepumpe | Text |
| `select.eta_heizung_fremdwarme_bild` | Bild in der Karte „ETA Übersicht“, dieselbe Auswahl | Auswahl |
| **Fremderzeuger** | | |
| `binary_sensor.eta_heizung_fremderzeuger_heizt` | Fremderzeuger heizt, so wie die Integration es aus Entität und Fühler bewertet | an/aus |
| `number.eta_heizung_fremderzeuger_sperrtemperatur` | Sperrtemperatur, nur mit Temperaturfühler | °C |
| `switch.eta_heizung_fremderzeuger` | eigener Ein/Aus-Schalter, nur wenn allein ein Temperaturfühler gewählt ist | Schalter |
| `select.eta_heizung_fremderzeuger_bild` | Bild in der Karte „ETA Übersicht“, dieselbe Auswahl | Auswahl |
| **Fernleitung** | | |
| `sensor.eta_heizung_fernleitung_pumpe` | Pumpe | Text |
| `sensor.eta_heizung_fernleitung_zustand` | Zustand | Text |
| **Fernleitung 2 bis 8** (hier für Nummer 2, die weiteren heißen genauso mit ihrer Nummer) | | |
| `sensor.eta_heizung_fernleitung_2_pumpe` | Pumpe | Text |
| `sensor.eta_heizung_fernleitung_2_zustand` | Zustand | Text |
| **Externe Anforderung** (die weiteren bis Nummer 8 heißen genauso, etwa `switch.eta_heizung_externe_anforderung_2`) | | |
| `sensor.eta_heizung_externe_anforderung_zustand` | Zustand | Text |
| `sensor.eta_heizung_externe_anforderung_angefordert` | Angefordert | Text |
| `sensor.eta_heizung_externe_anforderung_pumpe` | Pumpe | Text |
| `sensor.eta_heizung_externe_anforderung_angeforderte_temperatur` | Angeforderte Temperatur | °C |
| `sensor.eta_heizung_externe_anforderung_angeforderte_leistung` | Angeforderte Leistung | kW |
| `switch.eta_heizung_externe_anforderung` | Ein/Aus | Schalter |
| **Raum 1 bis 16** einer [Einzelraumregelung](#räume-auf-dem-dashboard) (hier für Nummer 1, die weiteren heißen genauso mit ihrer Nummer) | | |
| `sensor.eta_heizung_raum_1_temperatur` | Raumtemperatur | °C |
| `sensor.eta_heizung_raum_1_soll` | Raum Soll | °C |
| `sensor.eta_heizung_raum_1_ventil` | Ventil | % |
| `sensor.eta_heizung_raum_1_zustand` | Zustand | Text |
| `climate.eta_heizung_raum_1` | Thermostat | Thermostat |
| **Unabhängig von den Komponenten** | | |
| `sensor.eta_heizung_aschebox_status` | „459/1000kg“ für die Dashboard-Anzeige | Text |
| `sensor.eta_heizung_pellet_energieverbrauch_gesamt` | Gesamtverbrauch als Energie fürs Energie-Dashboard | kWh |
| `sensor.eta_heizung_aktive_fehler` | Anzahl der anstehenden Störungen | |
| `binary_sensor.eta_heizung_verbindung` | aus, solange die Heizung nicht antwortet. Seit wann, steht in der Karte | Verbunden/Getrennt |
| `binary_sensor.eta_heizung_storung` | an, sobald eine Störung ansteht | |
| `binary_sensor.eta_heizung_aschebox_leeren` | an, sobald die Schwelle erreicht ist | |
| `binary_sensor.eta_heizung_pelletvorrat_niedrig` | an, sobald der Vorrat die Warngrenze erreicht | |
| `switch.eta_heizung_animationen` | bewegte oder stehende Bilder in der Karte „ETA Übersicht“ | Schalter |

</details>

### Fehlt ein Wert dauerhaft oder nur gerade?

Das sagt das Attribut `status` jedes Sensors:

| `status` | Anzeige | Bedeutung |
|---|---|---|
| `ok` | der Wert | alles in Ordnung |
| `nicht_vorhanden` | `-` | die Anlage hat den Wert nicht, nur ohne [Fehlende Werte ausblenden](#fehlende-werte) |
| `nicht_erreichbar` | *Nicht verfügbar* | kam bei den letzten zwei Abfragen nicht an |
| `kein_messwert` | *Unbekannt* | die Anlage zeigt nur `---`, meist ein Fühlerfehler |

### Weitere Werte

Der Menübaum einer Anlage führt weit mehr Werte als die festen Sensoren, an einer echten Anlage über tausend. Unter **Konfigurieren → Weitere Werte auswählen** oder gleich am Ende der Einrichtung suchst du dir daraus aus, was du zusätzlich als Sensor haben willst, etwa Betriebsstunden oder Zählerstände.

- **Auswählen:** Jeder Funktionsblock deiner Heizung hat sein eigenes Feld. Tipp dort einen Teil des Namens ein, um zu suchen. Der Sensor heißt wie der Weg im Menübaum, etwa „Kessel › Zählerstände › Zähler Zündungen“.
- **Nur lesen:** Geschrieben wird nie. Einheit und Text kommen von der Heizung.
- **Einheiten:** Nach der Einheit bekommt ein Wert seine Geräteklasse. Eine Dauer in Sekunden kannst du dir so in Stunden anzeigen lassen, eine Energie in kWh steht dem Energie-Dashboard zur Verfügung.
- **Nicht zur Wahl:** der Funktionsblock „Diagnose“, weil er am Display der Heizung erst nach Eingabe eines Passworts zu sehen ist, und der Partikelabscheider, von dem die Integration nur Spannung, Strom und Leistung führt.
- **Takt:** Die weiteren Werte werden getrennt von den festen gelesen. Im zweiten Schritt stellst du mit zwei Reglern ein, wie viele je Abfrage gelesen werden (ab Werk 25) und in welchem Abstand (ab Werk dein Abfrageintervall). Passen nicht alle in eine Abfrage, kommen sie reihum dran. Höchstens 100 Werte. Wie oft ein Wert drankommt, steht in seinem Attribut `abfrage_alle`.
- **Schnell:** Bis zu 10 der gewählten Werte kannst du dort zusätzlich in die schnelle Abfrage nehmen. Sie kommen dann in deren Abstand, ab Werk alle 3 Sekunden.

### Fehlende Werte

Nicht jede Heizung führt jeden Wert: Ein Stückholzkessel misst keinen Pelletverbrauch, ein älterer Kessel hat keinen Kesseldruck.

- **Ausblenden:** Mit dem Haken **Fehlende Werte ausblenden** bekommt so ein Wert keinen Sensor. Eine neue Einrichtung schlägt den Haken vor. Wer die Integration schon länger nutzt, behält seine Sensoren mit `-`, bis er den Haken unter **Konfigurieren → Anlage** setzt. Sie verschwinden dann sofort.
- **Von Hand zuordnen:** Zeigt deine Heizung am Display einen Wert, den die Integration nicht findet, steht er im Menü vermutlich an anderer Stelle. Unter **Konfigurieren → Fehlende Werte zuordnen** wählst du erst den Wert und dann den Eintrag aus dem Menü deiner Heizung. Zur Wahl stehen nur Einträge aus demselben Funktionsblock, die nach Art und Einheit passen, je mit dem Wert, den die Heizung gerade anzeigt.
- **Nur lesen:** Zuordnen lässt sich nur, was gelesen wird. Schalter, Zeitprogramme, der Partikelabscheider und Vorrat und Fassungsvermögen des Pelletlagers stehen nicht zur Wahl.
- **Aschebox-Plan:** Ordnest du **Kessel Zustand** oder **Aschebox Verbrauch seit Leerung** von Hand zu, gibt es den [Aschebox-Plan](#entaschen-und-aschebox-leeren) nicht. Er schaltet den Kessel nur nach Werten, die die Integration selbst gefunden hat. Am SH TWIN gilt das auch für den Verbrauch seit der Entaschung und den Einschub.
- **Melde es bitte trotzdem:** Mit deiner [Diagnose-Datei](https://github.com/dorsch95/ha-eta-webservices/issues/new/choose) findet die nächste Version den Wert von selbst, auch bei anderen.

---

## 📺 Dashboard-Karten

Die Integration bringt drei Karten mit: **ETA Übersicht** für die ganze Anlage, [ETA Räume](#räume-auf-dem-dashboard) für eine Einzelraumregelung und [ETA Zeitprogramm](#zeitprogramm-auf-dem-dashboard) für die Heiz- und Ladezeiten. Home Assistant lädt sie von selbst, YAML ist nicht nötig. Die frühere YAML-Karte (Aktion „Dashboard-Karte erzeugen“, `dashboard/eta-karte.yaml`) gibt es nicht mehr. An ihre Stelle tritt die Karte „ETA Übersicht“.

### Karte „ETA Übersicht“

**Karte hinzufügen**, Reiter **Nach Karte**, nach „ETA“ suchen. Fehlt sie nach einem Update, Home Assistant neu starten und die Seite neu laden. In den Einstellungen der Karte wählst du die **Ansicht**:

| Ansicht | Zeigt |
|---|---|
| Kacheln | je Teil der Anlage eine Kachel mit Zeichnung, Werten und Tasten |
| Anlagenbild | die Anlage als Schema: links die Erzeuger, dann Puffer und Verbraucher, dazwischen Leitungen. Fließt Wärme, sind sie rot: hell, wenn das Wasser lauwarm ist, kräftig, wenn es heiß ist. Blau ist der Rücklauf eines Geräts, er wird nach außen durchsichtig. Bei wenig Platz wird das Bild zur Liste, dann zweigen die Leitungen von einer Schiene am Rand ab |
| Kompakt | das Wichtigste als Liste, für das Handy oder neben anderen Karten |

- **Kesselbild:** Die Karte zeichnet deinen Kessel nach seinem Vorbild: PU, PC, ePE, ePE-BW, HACK, eHACK, SH oder eSH, die letzten beiden auch mit TWIN. PU und PC gibt es in den heutigen Farben und in Grau, wie sie bis 2016 waren. Grau ist er auch an einer Regelung, die sich nicht über Software 3.35 hinaus aktualisieren lässt. Welcher es ist, erkennt sie am Menü der Heizung, einen PC bei älteren Heizungen erst an seinem gefüllten Tagesbehälter. Passt das Bild nicht, wählst du es am Gerät „Kessel“ unter „Konfiguration“ → „Bild“. Das Sichtfenster in der Front gibt es am echten Kessel nicht. Es zeigt, was im Brennraum geschieht: Zünden, Heizen, Glut oder Entaschen.
- **Reihenfolge der Teile:** Teile auswählen und in die gewünschte Reihenfolge ziehen.
- **Stellen:** Am Heizkreis stellst du die Betriebsart und, mit Thermostat, **Raum Soll** in Schritten von 0,5 °C. Im Anlagenbild und in der Kompaktansicht klappt ein Tipp auf den Heizkreis die Tasten auf.
- **Eigene Werte:** Über das **Zahnrad** oben an der Karte wählst du je Teil bis zu drei Entitäten, die dort zusätzlich stehen, etwa die Volllaststunden am Kessel oder einen der [weiteren Werte](#weitere-werte). Das Dashboard musst du dafür nicht bearbeiten. Die Auswahl gilt für jede Karte dieser Heizung, das Zahnrad sehen nur Administratoren. Je Wert stellst du dort auch ein, ob er **immer** dasteht, erst **beim Antippen** erscheint oder **als Kurve**: in den Kacheln mit einem Tipp auf den Namen der Kachel, in der Kompaktansicht mit einem Tipp auf die Zeile. Ein Pfeil zeigt, wo noch etwas steckt. So bleibt eine Kachel schlank. **Als Kurve** zeigt den Wert beim Antippen zusätzlich mit seinem Verlauf der letzten 24 Stunden, das gibt es für Zahlen. Das Anlagenbild hat wenig Platz und zeigt eigene Werte von sich aus alle erst nach einem Tipp auf das Teil; in den Einstellungen der Karte legst du fest, dass es sich an deine Wahl am Zahnrad hält. Ein Tipp auf den Wert öffnet seinen Verlauf.
- **Kamera im Lager:** Im Fenster hinter dem Zahnrad stellst du je Teil ein, was ein Tipp auf sein Bild öffnet. Am Pellet- oder Hackgutlager passt eine Kamera, mit der du den Vorrat siehst. Möglich ist jede andere Entität aus Home Assistant, etwa das Licht im Heizraum. Ein kleines Zeichen am Bild zeigt, wo etwas hinterlegt ist. Der Wert daneben öffnet weiter seinen Verlauf. In der Kompaktansicht tippst du dafür auf das Symbol am Anfang der Zeile.
- **Heizkurve:** Am Heizkreis öffnet der Knopf mit der Kurve ein Diagramm der Heizkurve: Vorlauftemperatur über der Außentemperatur, die Kurve für das Absenken, beide Heizgrenzen, die maximale Vorlauftemperatur und der aktuelle Betriebspunkt. Darunter stehen Vorlauf bei −10 °C und +10 °C, die Vorlauf Absenkung und die Heizgrenzen für Heizen und Absenken - einstellbar, wenn deine Anlage es zulässt, siehe [Heizkurve](#heizkurve).
- **Heizsaison:** Am Kessel öffnet der Knopf mit den Balken ein Diagramm der Heizsaison: der Pelletverbrauch je Monat von Juli bis Juni, diese Saison neben der letzten, darunter die mittlere Außentemperatur. Ein Tipp auf einen Monat nennt Menge, Kosten und Temperatur. Den laufenden Monat vergleicht die Karte mit demselben Zeitraum des Vorjahres. Den Knopf gibt es an Anlagen mit Gesamtverbrauch und an Hackgutkesseln, siehe [Pelletverbrauch](#-verbrauch-kosten-und-energie-dashboard).
- **Pelletlieferungen:** Am Pelletlager öffnet der Knopf mit den Balken alle eingetragenen Lieferungen: Menge je Lieferung, darunter der Preis je Tonne, dazu der Durchschnittspreis und der niedrigste Preis. Ein Tipp auf eine Lieferung nennt Datum, Menge, Preis und Kosten. Den Knopf gibt es, sobald eine Lieferung eingetragen ist, siehe [Pelletlager](#pelletlager-vorrat-fassungsvermögen-preis-und-lieferung). Frühere Lieferungen lassen sich nachtragen.
- **Uhr:** Hat ein Teil ein Zeitprogramm, öffnet der Knopf mit der Uhr seine Zeiten wie in der Karte [ETA Zeitprogramm](#zeitprogramm-auf-dem-dashboard).
- **Anlage melden:** Unten im Fenster hinter dem Zahnrad, direkt aus Home Assistant oder über GitHub, siehe [Anlage melden](#anlage-melden).
- **Nur ansehen:** In den Einstellungen der Karte blendet **Nur ansehen** alle Bedienelemente aus, auch Zahnrad, Uhr und die Diagramme - etwa für ein Tablet im Flur, für Eltern oder Gäste. Die Werte bleiben, ein Tipp öffnet weiter den Verlauf eines Messwerts. Thermostat, Schalter und Zahlenfelder öffnen sich nicht, beim Heizkreis zeigt der Tipp den Vorlauf. Das gilt nur für diese eine Karte. Wer in Home Assistant angemeldet ist, kann die Schalter auf anderen Seiten weiterhin bedienen.
- **Hinweise:** Eine Störung steht oben mit ihrer Meldung. Zusätzlich ist das Teil rot umrandet, dessen Funktionsblock sie meldet, zum Beispiel der Kessel oder ein Heizkreis. Betrifft die Meldung die ganze Anlage, steht sie nur oben. Eine bekannte Störung lässt sich in Home Assistant quittieren, siehe [Störungen](#-störungen). Antwortet die Heizung nicht, wird die Karte grau und nennt, seit wann. Niedriger Vorrat und fällige Aschebox sind farbig hervorgehoben. An der Aschebox steht, wann sie voraussichtlich voll ist, siehe [Verbrauchsprognose](#-verbrauchsprognose-und-reichweite-des-lagers).
- **Platz:** Das Anlagenbild liegt waagerecht ab etwa 750 Pixeln Breite, mit mehreren Pufferspeichern oder einer Fernleitung ab etwa 1050. Am einfachsten ist eine eigene Ansicht mit dem Layout **Panel (einzelne Karte)**. Reicht der Platz nicht, wird das Bild zur Liste.
- **An den Geräten:** Am Gerät *ETA Heizung* unter *Konfiguration* schaltet `switch.eta_heizung_animationen` die Bewegung aus, etwa für ein Wandtablet. An den Geräten von Brenner, Fremdwärme und Fremderzeuger wählst du das Bild (Gastherme, Ölkessel, Kaminofen oder Allgemein), an jedem Heizkreis Heizkörper oder Fußbodenheizung.
- **Wer hängt woran:** Die Webservices verraten nicht, welches Teil welches versorgt. Die Karte nimmt an: Der Kessel lädt den ersten Pufferspeicher, weitere hängen hintereinander, Heizkreise und Warmwasser am letzten. Mit mehreren Pufferspeichern oder einer Fernleitung fragt die Einrichtung je Teil, woher es seine Wärme bekommt. Später änderst du das unter **Konfigurieren → Anlagenbild**. Dort wählst du auch, ob die Solaranlage den Pufferspeicher lädt, den Warmwasserspeicher oder - mit Umschaltventil - beide. Lädt sie den Warmwasserspeicher, steht sie im Anlagenbild unter dem Pufferspeicher, und ihre Leitung führt unten in den Warmwasserspeicher. Ein Frischwassermodul steht dort nicht zur Wahl, es hat keinen Speicher.

### Seite „ETA“ in der Seitenleiste

Die Integration legt in der Seitenleiste von Home Assistant den Eintrag **ETA** an. Er öffnet die Karte „ETA Übersicht“ auf einer eigenen Seite, ein Dashboard brauchst du dafür nicht. Deine Dashboards bleiben unverändert.

- **Ansicht:** Oben rechts wechselst du zwischen Anlagenbild, Kacheln und Kompakt. Jedes Gerät merkt sich seine Ansicht. Ohne Auswahl zeigt die Seite am breiten Bildschirm das Anlagenbild und am Handy die Kacheln.
- **Wer den Eintrag sieht:** ab Werk nur Administratoren, denn auf der Seite lässt sich die Heizung bedienen. Unter **Konfigurieren → Seitenleiste** wählst du **Alle Personen**, **Nur Administratoren** oder **Niemand**.
- **Für dich allein ausblenden:** die Kopfzeile der Seitenleiste gedrückt halten und den Eintrag abwählen.
- **Mehrere Heizungen** stehen untereinander auf derselben Seite. Personen ohne Verwaltungsrechte sehen nur die Heizungen, die für alle freigegeben sind.

---

## 🪵 Was deine Anlage liefert

Welche Werte ankommen, entscheidet die Anlage.

- **Pelletkessel** führen einen Gesamtverbrauch. Daraus entstehen Energiewert, Verbrauch je Zeitraum und Prognose. **Stückholzkessel** messen ihren Verbrauch nicht, die Pelletwerte fallen dort weg, siehe [Fehlende Werte](#fehlende-werte).
- **Hackgutkessel** zählen die Kilogramm seit der letzten Entaschung. Daraus entstehen Verbrauch je Zeitraum, Heizsaison und Prognose, siehe [Hackgutkessel](#hackgutkessel).
- **Ältere Stückholzkessel:** Belegt an einem SH30 von 2015. Kessel, Rücklauf, Abgas und Restsauerstoff stehen dort an anderer Stelle im Menü und werden trotzdem gefunden.
- **SH TWIN:** ein Stückholzkessel mit angebautem Pelletbrenner. Pelletverbrauch, Tagesbehälter und Aschebox erscheinen wie bei einem Pelletkessel. Der Pelletbrenner hat zusätzlich eigene Werte: Zustand, Einschub (wie stark er gerade Pellets nachschiebt, in Prozent), Kesseltemperatur, Abgastemperatur, Restsauerstoff und Volllaststunden. Die Karte zeigt beide Brenner getrennt. Jeder Brenner hat seine eigenen Tasten zum [Ein- und Ausschalten](#kessel-ein-und-aus) und zum [Entaschen](#entaschen-und-aschebox-leeren).
- **Abgastemperatur:** nur, wenn der Kessel einen Abgasfühler im Menübaum führt.
- **Pelletlager:** Vorrat, Warngrenze und Fassungsvermögen kommen von der Anlage, siehe [Pelletlager](#pelletlager-vorrat-fassungsvermögen-preis-und-lieferung).
- **Ältere Regelungen** (Webservices 1.1): Manche Steuerungen lassen sich nicht auf neuere Software bringen, und ihr Menü zeigt weniger. Die Integration liest dort Pelletkessel, Pufferspeicher, Warmwasserspeicher, Frischwassermodul, Heizkreise, Pelletlager, Fernleitung, externe Anforderung, Außentemperatur und Solaranlage. Ein PufferFlex nennt nur die Temperatur oben und unten, den Ladezustand des älteren Puffers rechnet die Integration selbst. Ob eine Pumpe läuft, leitet sie aus dem Zustand oder der Drehzahl ab. Das Fassungsvermögen des Lagers trägst du ein. Ein Partikelabscheider steht dort nicht zur Wahl, denn er nennt weder Hochspannung noch Strom oder Leistung. Bedienen lässt sich die Heizung erst ab Webservices 1.2.
- **Solaranlage:** Die Kollektortemperatur gibt es immer, Leistung, Wärmemenge und Erträge nur mit Wärmemengenmessung. Dazu kommen der Zustand, so wie die Heizung ihn nennt, etwa „In Betrieb“ oder „Kollektortemperatur zu niedrig“, und die Kollektorpumpe mit „Ein“ oder „Aus“ - beide nur, wenn die Anlage sie führt. Die Karte „ETA Übersicht“ nennt bei Solar den Zustand und leuchtet, solange die Pumpe läuft; ohne Wärmemengenmessung zeigt sie die Kollektortemperatur groß. Die Pumpe selbst steht nicht in der Kachel, du holst sie dir bei Bedarf über das Zahnrad als eigenen Wert dazu - fest in der Kachel oder erst beim Antippen. Mit zwei Kollektorfeldern kommen die Temperatur des zweiten und das Ventil jedes Felds hinzu, die Karte zeigt beide Temperaturen. Fürs Energie-Dashboard eignet sich die Wärmemenge nicht.
- **Partikelabscheider:** je Netzteil Hochspannung, Strom und Leistung, sonst nichts aus diesem Block. Die Integration liest dort nur und schreibt nie, er arbeitet mit Hochspannung. Das erste Netzteil ist von Anfang an da. Die Sensoren der übrigen (`_netzteil_2_`, dann `_netzteil_3_` bis `_netzteil_6_` und `_netzteil_rechts_`) sind ausgeschaltet, weil der Menübaum alle aufführt, gleich wie viele eingebaut sind: Schalte in Home Assistant die ein, die deine Anlage hat. Die Karte „ETA Übersicht“ zeichnet die Elektrode und lässt ihre Zacken umso heller leuchten, je mehr Leistung fließt. Am Hackgutkessel ist sie lang, an Pellet- und Stückholzkesseln kurz. Liegt die Karte daneben, etwa bei einem großen Pelletkessel, wählst du die Form am Gerät mit `select.eta_heizung_partikelabscheider_bild`. Ist der Abscheider verriegelt, leuchtet nichts - eine Störung ist das nicht.
- **Brennwert-Wärmetauscher:** an ePE-BW und PC. Die Integration führt seinen Zustand, so wie die Heizung ihn nennt, etwa „Bereit“, „Heizen“ oder „Spülen“. Die Karte „ETA Übersicht“ zeigt ihn als zweites Sichtfenster im Kessel, nennt seinen Zustand bei den Werten des Kessels und lässt beim Spülen Wasser laufen. Weitere Werte des Blocks, etwa die Spülwassermenge, holst du dir bei Bedarf über [Weitere Werte](#weitere-werte).
- **PV-Heizmodul (PVM):** heizt mit überschüssigem PV-Strom ins Wasser. `sensor.eta_heizung_pv_heizmodul_gesamtenergie` gehört im Energie-Dashboard unter **Einzelne Geräte**. An einer echten Anlage ist das PV-Heizmodul noch nicht geprüft.
- **Brenner:** ein zweiter Wärmeerzeuger wie Gastherme, Ölkessel oder Wärmepumpe, den die ETA-Regelung freigibt oder sperrt. Die Karte zeigt seinen Zustand so, wie die Heizung ihn nennt, etwa „Ein“, „Warte Verzögerung“ oder „Aus Schaltuhr“. Ob er wirklich brennt, meldet er nicht zurück.
- **Fremdwärme:** ein Ofen an der ETA-Regelung, etwa ein Kaminofen mit Wassertasche. Gelesen werden Temperatur, Speichertemperatur, Zustand und Ladepumpe.
- **Fernleitung:** die Leitung zu einem Nebengebäude, bis zu acht davon. Gelesen werden der Zustand, so wie die Heizung ihn nennt, und ob die Fernpumpe läuft. Gibt es mehrere, trägt jede in der Karte ihren Namen vom Display.
- **Externe Anforderung:** ein fremdes Gerät, das bei der Heizung Wärme anfordert, etwa eine Lüftung oder ein Schwimmbad, bis zu acht davon. Gelesen werden Zustand, Anforderung und Pumpe sowie die angeforderte Temperatur und Leistung. Es gibt sie in mehreren Arten, deshalb erscheint nur, was ihr Funktionsblock enthält. Ein- und ausschalten lässt sie sich auch in der Karte. Dort trägt sie ihren Namen vom Display.
- **Fremdwärme oder Fremderzeuger?** Steht dein Ofen am Display der Heizung als eigener Block (ab Werk `F.Wärme`), nimm **Fremdwärme**. Steht er dort nicht, nimm **Fremderzeuger**.

| | Fremdwärme | Fremderzeuger |
|---|---|---|
| Am Display der Heizung | eigener Block, ab Werk `F.Wärme` | steht dort nicht |
| Wer merkt, dass der Ofen heizt | die ETA-Regelung, über ihren Fühler | Home Assistant, über eine Entität oder einen Temperaturfühler |
| Was dann passiert | die Regelung lädt selbst in den Puffer | Home Assistant kann den Kessel sperren, siehe [Fremderzeuger](#fremderzeuger) |

Einzelne Werte, die fehlen, holst du dir selbst über [Weitere Werte](#weitere-werte). Fehlt mehr, hilft ein [Issue](https://github.com/dorsch95/ha-eta-webservices/issues/new/choose) mit der Diagnose-Datei.

### Läuft schon mit

Von diesen Anlagen liegt der Menübaum vor. Die Tests prüfen bei jeder Änderung, dass die Integration an ihnen dieselben Werte findet - ein Update bricht sie also nicht unbemerkt:

| Anlage | Woher |
|---|---|
| Pelletkessel ePE mit Pelletlager, PufferFlex, Frischwassermodul, Solar mit Wärmemengenmessung, Partikelabscheider, Brennwert-Wärmetauscher, Wärme- und Strommessung | Anlage des Entwicklers |
| Brenner an der ETA-Regelung, älterer Puffer, zwei PufferFlex, zwei Heizkreise, Warmwasser und Fernleitung | zweite Anlage des Entwicklers |
| Pelletkessel mit Software von 2017, Pelletlager, älterer Puffer, Solar und Fremdwärme (Webservices 1.1) | Diagnose einer älteren Anlage |
| Stückholzkessel SH30 von 2015 mit älterem Puffer (Webservices 1.1) | [Issue #11](https://github.com/dorsch95/ha-eta-webservices/issues/11) |

**Noch gesucht:** HACK, eSH, eSH TWIN, ePE ohne Brennwert, PE-K und PC ab 33 kW, dazu das PV-Heizmodul und Frischwassermodule der ersten Generation mit nur einer Pumpe. Von diesen Geräten liegt noch kein Menübaum vor. Steht eines davon bei dir, melde deine Anlage bitte über [Anlage melden](#anlage-melden) im Fenster hinter dem Zahnrad der Karte „ETA Übersicht“. Ein GitHub-Konto brauchst du dafür nicht.

---

## 📈 Verbrauch, Kosten und Energie-Dashboard

Für Kessel mit Gesamtverbrauch, also Pellets und SH TWIN. Was am Hackgutkessel anders ist, steht unter [Hackgutkessel](#hackgutkessel).

**Je Zeitraum:** Die Integration zählt, was **heute**, **diese Woche** (ab Montag) und **dieses Jahr** verbrannt wurde, in kg und mit Pelletpreis auch in Euro. Gezählt wird ab dem Einrichten.

**Wann gezählt wird:** Tag, Monat, Woche und Jahr enden um Mitternacht. Die Heizung zählt ihren Gesamtverbrauch laufend weiter, während sie Pellets verbrennt. Wann sie saugt, spielt dafür keine Rolle.

**Stimmt die Menge nicht mit deinen Lieferungen überein?** Pelletkessel mit neuerer Software haben dafür eine eigene **Verbrauchskorrektur**. Führt deine Heizung sie und lässt sie sich beschreiben, gibt es am Gerät *Kessel* das Feld `number.eta_heizung_verbrauchskorrektur`. Es ändert die Einstellung an der Heizung selbst, am Display steht sie im Menü des Kessels unter **Einschub**. Einheit und Grenzen gibt die Heizung vor. Verbrauch und Vorrat zählt die Heizung, die Integration übernimmt ihre Werte.

**Heizsaison:** Eine Saison läuft vom 1. Juli bis zum 30. Juni. `sensor.eta_heizung_pelletverbrauch_diese_saison` und `…_letzte_saison` zeigen die Pellets je Saison, die Kosten-Sensoren dazu die Euro zum heutigen Pelletpreis. Gerechnet wird aus der Langzeitstatistik von Home Assistant, deshalb gibt es auch die vergangene Saison, sofern Home Assistant den Gesamtverbrauch damals schon aufgezeichnet hat; das Attribut `vollstaendig` sagt, ob die ganze Saison erfasst ist.

`sensor.eta_heizung_saisonvergleich` rechnet die Kälte heraus: Er vergleicht die Pellets je Heizgradtag seit dem 1. Juli mit denselben Tagen des Vorjahres. Reicht die Aufzeichnung nicht so weit zurück, beginnt der Vergleich am ersten Tag, der in beiden Saisons vollständig aufgezeichnet ist; das Attribut `vergleich_ab` nennt ihn. Heizgradtage nach VDI 3807 zählen für jeden Tag unter 15 °C Tagesmittel die Differenz zu 20 °C. **+5 %** heißt: 5 % mehr Pellets je kalten Tag als im Vorjahr, unabhängig davon, wie kalt der Winter ist. Der Vergleich braucht die Außentemperatur, mindestens 14 Tage und in beiden Zeiträumen mindestens 100 Heizgradtage - im Sommer und Frühherbst bleibt er deshalb leer. Die Attribute nennen Heizgradtage und Verbrauch beider Zeiträume. Als Diagramm zeigt die Karte „ETA Übersicht“ die Saison am Kessel über den Knopf mit den Balken; einzelne Werte holst du über das **Zahnrad** zum Kessel.

**Energie-Dashboard:** `sensor.eta_heizung_pellet_energieverbrauch_gesamt` ist der Gesamtverbrauch mal dem Heizwert, in kWh. Du wählst ihn unter **Einstellungen → Dashboards → Energie → Gasverbrauch hinzufügen**.

> ⚠️ Ändere den Heizwert möglichst nur beim Einrichten. Bei einer späteren Änderung springt der Wert, und der Gesamtverbrauch fällt einmalig zu hoch aus.

**Strom und Wärme der Heizung:** Neuere Kessel messen ihren Stromverbrauch selbst, manche auch die abgegebene Wärme (Wärmemengenmessung). Dann gibt es `sensor.eta_heizung_kessel_stromverbrauch` und `sensor.eta_heizung_heizungsumfeld_stromverbrauch` (Pumpen und Ventile) - beide wählst du unter **Einstellungen → Dashboards → Energie → Einzelne Geräte** und siehst, was die Heizung an Strom kostet. `sensor.eta_heizung_kessel_warmemenge` ist die Wärme, die der Kessel insgesamt abgegeben hat, `sensor.eta_heizung_kessel_ertrag_heute` die von heute und `sensor.eta_heizung_kessel_warmeleistung` die jetzige. Misst deine Anlage das nicht, gibt es diese Sensoren nicht.

### Hackgutkessel

Ein Hackgutkessel führt keinen Gesamtverbrauch. Er zählt aber die Kilogramm seit der letzten Entaschung, und damit rechnet die Integration. Sie zählt auch weiter, wenn der Zähler bei einer Entaschung wieder bei null beginnt.

- **Richtwert:** Die Heizung wiegt das Hackgut nicht, sie errechnet die Kilogramm selbst. Wassergehalt und Dichte des Hackguts verändern das Ergebnis. Der Vergleich zwischen Tagen und Heizsaisons ist aussagekräftig, solange das Hackgut ähnlich bleibt. Kosten und Kilowattstunden berechnet die Integration daraus nicht.
- **Korrekturfaktor:** Weißt du, wie viel wirklich verbrannt wurde, gleichst du den Verbrauch mit `number.eta_heizung_hackgut_korrekturfaktor` an. Du findest das Feld am Gerät *Kessel*. Teile dafür die wirkliche Menge durch die angezeigte: 10 t geliefert und verbrannt, 8 t angezeigt, ergibt 1,25. Der Faktor gilt sofort und auch rückwirkend für Verbrauch, Heizsaison und Prognose. Die Zähler der Heizung selbst bleiben unverändert, an die Heizung wird nichts geschrieben. Führt deine Heizung im Menü selbst eine **Verbrauchskorrektur**, nimm diese und lass den Faktor auf 1.
- **Kubikmeter statt Kilogramm:** Hackgut wird nach Schüttraummetern geliefert. Am Gerät *Kessel* wählst du unter **Hackgutverbrauch in**, ob der Verbrauch in Kilogramm oder in Kubikmetern gezählt wird. Die Kubikmeter rechnet die Integration aus drei Werten der Heizung: Laufzeit der Austragschnecke mal Umdrehungen je Minute mal Kubikzentimeter je Umdrehung. Es sind lose Kubikmeter, also Schüttraummeter. Auch sie sind ein Richtwert, denn die Rechnung nimmt an, dass die Schnecke voll läuft. Die Auswahl gibt es nur, wenn die Heizung alle drei Werte führt.
  - **Gesamtverbrauch:** `sensor.eta_heizung_hackgut_gesamtverbrauch` nennt die Kubikmeter seit der Inbetriebnahme, auch wenn Kilogramm gewählt sind. Seine Attribute nennen die drei Werte, so lässt sich die Rechnung am Display nachvollziehen.
  - **In Kubikmetern** gelten Verbrauch je Zeitraum, Heizsaison und die Karte. Die Sensoren dafür enden auf `_m3`, die in Kilogramm entfallen. Die Heizsaison beginnt mit dem Tag, seit dem es den Gesamtverbrauch gibt, also frühestens mit dem Update auf diese Version.
  - **In Kilogramm bleiben** die Prognose und alles zur Aschebox. So führt sie die Heizung.
  - **Korrekturfaktor:** Jede Einheit hat ihren eigenen. Das Feld stellt den der gewählten Einheit, der für Kubikmeter steht anfangs auf 1.
- **Aschebox:** Steht **Aschebox leeren nach** an der Heizung auf 0 kg, ist die Meldung dort ausgeschaltet. Dann zeigt die Integration nur den Verbrauch seit dem letzten Leeren, ohne Schwelle, Datum und Erinnerung. Stellst du dort später eine Menge ein, erscheint das Datum nach einem Neustart von Home Assistant. Auf Verbrauch und Prognose hat das keinen Einfluss.
- **Hackgutlager:** Die Karte „ETA Übersicht“ zeichnet es neben dem Kessel, mit dem Zustand von Austragung und Stoker. Maßgeblich ist die Anforderung der Austragung: Bei 100 % läuft sie durchgehend, dazwischen in kurzen Takten, bei 0 % steht sie. Über 0 % gilt das Lager als „In Betrieb“, und das Rührwerk dreht sich. Nennt die Heizung keine Prozent, zählt, ob der Kessel in den letzten fünf Minuten Hackgut geholt hat. Willst du jeden einzelnen Lauf sehen, setz unter **Konfigurieren → Abfrage** den Haken **Austragung in Echtzeit**. Home Assistant fragt die Austragung dann jede Sekunde ab, die Heizung muss dadurch deutlich mehr Anfragen beantworten. Für Automationen steht das im Attribut `in_betrieb` dieser Sensoren. Einen Füllstand nennt die Heizung nicht. Hast du einen eigenen Sensor dafür, wählst du ihn über das Zahnrad der Karte.

---

## 🔮 Verbrauchsprognose und Reichweite des Lagers

Die Integration lernt aus deinem Verlauf, wie viel dein Haus bei welcher Außentemperatur verbrennt, und rechnet damit voraus.

| Entität | Bedeutung |
|---|---|
| `sensor.eta_heizung_pelletprognose_morgen` | erwarteter Verbrauch morgen in kg |
| `sensor.eta_heizung_pelletprognose_treffsicherheit` | wie gut die Prognose die letzten 14 Tage getroffen hat |
| `sensor.eta_heizung_pelletprognose_status` | „lernt noch (…)“ oder „bereit“ |
| `sensor.eta_heizung_lager_reicht_bis` | Tag, an dem das Lager leer ist, mit *frühestens* und *spätestens* |
| `sensor.eta_heizung_lager_bestellen_bis` | Tag, an dem die Warngrenze erreicht ist |
| `sensor.eta_heizung_lager_reichweite` | Tage, die der Vorrat noch reicht |
| `sensor.eta_heizung_aschebox_voll_am` | Tag, an dem die Aschebox voraussichtlich geleert werden muss, mit *frühestens* und *spätestens* |

- **Was sie braucht:** einen Kessel mit Gesamtverbrauch oder einen [Hackgutkessel](#hackgutkessel), den Recorder von Home Assistant und 14 vollständige Tage, davon 7 mit höchstens 12 °C. Bis dahin steht im Status, worauf sie wartet. Die drei Lager-Werte gibt es nur mit Pelletlager, das Datum der Aschebox nur, wenn die Heizung ihren Verbrauch seit dem Leeren und die Schwelle **Aschebox Leeren nach** meldet. Steht die Schwelle auf 0 kg, entfällt das Datum.
- **Aktualisierung:** stündlich, außerdem sofort nach einer Lieferung und nach dem Leeren der Aschebox.
- **Wettervorhersage:** Wähle unter **Konfigurieren → Pellets** eine Wetter-Entität. Gibt es genau eine, nimmt die Prognose sie von selbst. Ohne Vorhersage rechnet sie mit dem langjährigen Mittel.
- **Pufferspeicher:** Mit bekanntem [Puffervolumen](#puffervolumen) rechnet sie heraus, was der Puffer über Mitternacht mitnimmt. Beim PufferFlex steht es an der Heizung ab Werk auf 1000 l - prüf, ob das zu deinem Puffer passt.
- **Genauigkeit:** In einer Simulation mit 120 Häusern lag der geschätzte Leer-Tag ohne Wettervorhersage im Mittel 3 Tage daneben, wenn das Lager in 30 Tagen leer war, und 6 Tage bei 120 Tagen.

Die Prognose rechnet nur in Home Assistant und schreibt nichts in die Heizung.

---

## 🔌 Schalten und Einstellen

In Home Assistant lässt sich alles bedienen, was deine Anlage zum Ändern freigibt. Voraussetzung sind Webservices **1.2** oder neuer. Von sich aus verändert die Integration nichts an der Heizung. Das geschieht erst, wenn jemand etwas bedient oder du eine Funktion dafür einrichtest, zum Beispiel einen Zeitplan, einen Raumfühler oder die Sperre durch einen Fremderzeuger.

Alle Personen mit Zugang zu deinem Home Assistant können die Heizung bedienen. Für eine Karte ohne Bedienelemente, zum Beispiel auf einem Tablet im Flur, gibt es die Einstellung **Nur ansehen**, siehe [Karte „ETA Übersicht“](#karte-eta-übersicht).

> ⚠️ Änderungen wirken direkt auf die Heizung. Schaltet eine Automation im Winter den Kessel oder einen Heizkreis ab, können Räume auskühlen. Für den Frostschutz bleibt die Anlage selbst zuständig.

### Kessel ein und aus

`switch.eta_heizung_kessel` bedient die Ein/Aus-Taste des Kessels. Heizkreise haben keinen eigenen Schalter, dort ist „Aus“ eine Betriebsart. Eine externe Anforderung schaltest du mit `switch.eta_heizung_externe_anforderung`.

**Am SH TWIN** hat jeder Brenner seine eigene Taste: `switch.eta_heizung_kessel` bedient die des Stückholzkessels, `switch.eta_heizung_pelletbrenner` die des Pelletbrenners. In der Karte heißen sie „Stückholz Ein/Aus“ und „TWIN Ein/Aus“.

**Am Stückholzkessel** legt die Taste fest, ob er starten darf. Solange das Holz brennt, lässt er sich nicht ausschalten. Die Heizung stellt die Taste dann von selbst wieder auf „Ein“.

**Nach jedem Schalten liest die Integration nach**, was die Heizung wirklich meldet, zuerst nach drei Sekunden, zuletzt nach 45. Das gilt für alle Schalter, die Betriebsart der Heizkreise und das Entaschen. Am Kessel liest sie dabei auch seinen Zustand, so siehst du gleich, wie er reagiert. Übernimmt die Heizung einen Schaltbefehl nicht, zeigt der Schalter wieder ihren tatsächlichen Stand. Bei Schaltern steht für eine Minute ein Hinweis in der Karte, und das Attribut `nicht_uebernommen` steht so lange auf `true`. Bei Schaltern und Betriebsart gibt es dazu einen Eintrag im Logbuch.

### Fremderzeuger

Ein Ofen oder eine andere Wärmequelle **ohne Anschluss an die ETA-Regelung**, etwa ein Kaminofen mit eigener Regelung. Home Assistant erkennt, ob er heizt, und kann solange den Kessel sperren. Steht dein Ofen am Display als eigener Block, nimm stattdessen Fremdwärme, siehe [Was deine Anlage liefert](#-was-deine-anlage-liefert).

**Einrichten:** Beim Einrichten oder unter **Konfigurieren → Anlage** den **Fremderzeuger** ankreuzen. Im Schritt **Fremderzeuger** gibst du an, woran Home Assistant erkennt, dass er heizt:

| Du gibst an | Er gilt als heizend | Gesperrt wird |
|---|---|---|
| nur eine **Entität** (Schalter, Helfer oder Binärsensor) | solange sie an ist | nach der Wartezeit „Sperren nach“ (ab Werk 1 Minute) |
| nur einen **Temperaturfühler** | sobald die Sperrtemperatur erreicht ist | sofort |
| **beides** | wenn die Entität an ist und die Sperrtemperatur erreicht ist | sofort |

Im Feld **Sperren, solange er heizt** kreuzt du den Kessel an. Ab Werk sperrt er nichts und wird nur angezeigt. Die **Sperrtemperatur** (ab Werk 60 °C) stellst du in der Karte unter **Sperrt ab** oder mit `number.eta_heizung_fremderzeuger_sperrtemperatur`. Als aus gilt er erst wieder 5 °C darunter.

**Was dann passiert:**

- Heizt er, schaltet Home Assistant den Kessel über dessen Ein/Aus-Taste aus. Heizt er die Wartezeit „Freigeben nach“ lang nicht mehr (ab Werk 5 Minuten), schaltet es ihn wieder ein. Ein Kessel, den du selbst ausgeschaltet hattest, bleibt aus.
- Fällt die Entität oder der Fühler aus, wird der Kessel nach derselben Wartezeit freigegeben.
- Nimmt die Heizung das Sperren oder Freigeben nicht an, versucht Home Assistant es jede Minute wieder. Nach fünf Fehlversuchen beim Freigeben erscheint eine Meldung.
- Schaltest du den gesperrten Kessel von Hand ein, bleibt er an, bis der Fremderzeuger das nächste Mal anfängt zu heizen - oder bis Home Assistant neu startet, während er noch heizt.
- Wählst du den Fremderzeuger ab, während der Kessel gesperrt ist, schaltet Home Assistant ihn wieder ein und meldet das.

In der Karte [ETA Übersicht](#karte-eta-übersicht) hat er eine eigene Kachel. Hast du nur einen Temperaturfühler angegeben, gibt es `switch.eta_heizung_fremderzeuger`: Aus heißt, Home Assistant beachtet den Ofen nicht. Für eigene Automationen sagt `binary_sensor.eta_heizung_fremderzeuger_heizt`, ob er heizt.

> ⚠️ Fällt Home Assistant aus, während der Kessel gesperrt ist, bleibt er aus. Im Notfall schaltest du ihn am Display der Heizung wieder ein.

### Kessel sperren

`switch.eta_heizung_kessel_sperren` hält den Kessel ausgeschaltet, zum Beispiel per Automation. Angelegt wird der Schalter unter **Konfigurieren → Schalten** mit **Schalter „Kessel sperren“ anlegen**. Mit der Komponente [Fremderzeuger](#fremderzeuger) geschieht das automatisch.

- **Ein** schaltet den Kessel über seine Ein/Aus-Taste aus.
- **Aus** schaltet ihn wieder ein, aber nur, wenn der Schalter ihn ausgeschaltet hat. War der Kessel beim Sperren schon aus, bleibt er aus.
- Schaltest du den gesperrten Kessel selbst wieder ein, ist die Sperre aufgehoben.

**Am Stückholzkessel** verhindert die Sperre, dass er von selbst zündet. Brennt beim Sperren schon Holz, lässt er sich noch nicht ausschalten. Die Sperre wartet dann, bis es verbraucht ist, und schaltet ihn danach aus. So lange steht das Attribut `wartet_auf_abbrand` auf `true`.

**Am SH TWIN** sperrt sie beide Brenner. Unter **Konfigurieren → Schalten** wählst du mit **Was gesperrt wird**, ob sie nur für den Stückholzkessel oder nur für den Pelletbrenner gelten soll. Die Auswahl gilt auch für den Fremderzeuger. Schaltest du einen der beiden Brenner selbst wieder ein, bleibt der andere gesperrt.

Was der Schalter sich gemerkt hat, übersteht einen Neustart. Nimmst du das Häkchen weg, während der Kessel gesperrt ist, schaltet Home Assistant ihn wieder ein und meldet das. Der Blueprint [Kessel sperren](#-blueprints) verbindet den Schalter mit einer Entität.

> ⚠️ Der Kessel bleibt aus, bis der Schalter wieder aus ist - auch wenn Home Assistant in der Zeit ausfällt. **Im Notfall schaltest du den Kessel am Display der Heizung wieder ein.** An der Heizung steht er nur als ausgeschaltet da.

### Entaschen und Aschebox leeren

Findet die Integration die **Entaschentaste** (am Display unter *Sonstiges*), gibt es:

- **`button.eta_heizung_kessel_entaschen`** drückt die Entaschentaste. Wie am Display ist die Entaschung damit vorgemerkt: Der Kessel läuft normal weiter und entascht nach dem nächsten Glutabbrand. So lange ist der Knopf in der Karte gelb, und das Attribut `vorgemerkt` steht auf `true`. Ein zweites Tippen in der Karte nimmt die Vormerkung zurück, in Automatisierungen die Aktion `eta_heating_ws.entaschung_zuruecknehmen`. An einem Stückholzkessel ohne automatische Reinigung des Wärmetauschers gibt es den Knopf nicht, sobald das Menü der Heizung das erkennen lässt.
- **`button.eta_heizung_kessel_entaschen_stueckholz`**, nur am SH TWIN: Dort hat jeder Brenner seine eigene Entaschentaste. Diese reinigt den Wärmetauscher des Stückholzkessels, `button.eta_heizung_kessel_entaschen` den Pelletbrenner und den Wärmetauscher dazu.
- **Den Aschebox-Plan**, wenn dein Kessel eine Aschebox führt. Ein Stückholzkessel ohne TWIN hat keine. Die Aschebox darf nur bei ausgeschaltetem Kessel abgenommen werden. Unter `datetime.eta_heizung_aschebox_leeren_um` stellst du ein, wann du leeren willst. Home Assistant
  1. schaltet den Kessel rechtzeitig aus - beim ersten Mal 30 Minuten vorher, danach nach der gemessenen Dauer plus 5 Minuten,
  2. drückt die Entaschentaste, sobald der Kessel *Bereit* oder *Ausgeschaltet* meldet,
  3. meldet, wenn die Aschebox geleert werden kann,
  4. schaltet den Kessel wieder ein, sobald die Box wieder eingesetzt ist - nach 2 Stunden auch ohne Leeren.

**Am SH TWIN** müssen zum Leeren beide Brenner aus sein. Der Plan schaltet nur den Pelletbrenner aus. Den Stückholzkessel bedient er nicht, sondern wartet, bis das Holz verbraucht ist. Leg deshalb rechtzeitig nicht mehr nach. Sind beide Brenner eine Viertelstunde lang aus, wird entascht, danach kommt die Meldung. Prüf vor dem Abnehmen trotzdem am Display, dass beide aus sind. Nach dem Leeren geht der Pelletbrenner wieder an, außer er war schon vor dem Plan aus. Meldet der Kessel eine Störung oder brennt nach 24 Stunden immer noch Holz, endet der Plan und schaltet den Pelletbrenner wieder ein.

`sensor.eta_heizung_aschebox_plan` zeigt den Schritt, `button.eta_heizung_aschebox_plan_abbrechen` bricht ab. Schaltest du den Kessel selbst ein, endet der Plan. Er übersteht einen Neustart von Home Assistant. Ein gesperrter Kessel bleibt am Ende des Plans aus, bis die Sperre endet. Jeder Schritt löst das Ereignis `eta_heating_ws_aschebox` aus (mit `phase` und `nachricht`), etwa für eine Nachricht aufs Handy.

### Pelletlager: Vorrat, Fassungsvermögen, Preis und Lieferung

In der Karte [ETA Übersicht](#karte-eta-übersicht) hat das Pelletlager bis zu drei Knöpfe. Die **Balken** öffnen den Überblick über alle Lieferungen. **Plus** trägt eine Lieferung ein (Datum, Menge, Preis je Tonne) und erhöht den Vorrat an der Heizung. Ab 30 t fragt sie noch einmal nach, falls du dich vertippt hast. Neben der zuletzt eingetragenen Lieferung steht **Zurücknehmen**: Das entfernt sie wieder und zieht die Menge vom Vorrat ab - nur, wenn diese Lieferung den Vorrat an der Heizung erhöht hat, und nie unter 0. Bei Lieferungen aus älteren Versionen ist das nicht bekannt; dann bleibt der Vorrat, und du stellst ihn am Display. Der Pelletpreis von davor gilt wieder. **Stift** stellt Vorrat und Fassungsvermögen. Den Pelletpreis gibst du mit der Lieferung an, er gilt ab dann für die Kosten. Ohne Karte:

| | Was | Wohin |
|---|---|---|
| `number.eta_heizung_lager_vorrat` | Vorrat in kg | an die Anlage. Nur, wenn sie den Vorrat als beschreibbar meldet |
| `number.eta_heizung_lager_fassungsvermogen` | Fassungsvermögen in kg | an die Anlage, sonst nur in Home Assistant |
| `number.eta_heizung_pelletpreis` | Preis in Euro je Tonne, zum Berichtigen oder ohne Pelletlager | nur in Home Assistant. 0 schaltet die Kosten ab |
| Aktion `eta_heating_ws.lieferung_eintragen` | `datum`, `menge` in kg, `preis` in Euro je Tonne, `nachtragen` | merkt sich die Lieferung, übernimmt den Preis, erhöht den Vorrat an der Anlage. Mit `nachtragen: true` nur merken |
| Aktion `eta_heating_ws.lieferung_zuruecknehmen` | - | entfernt die zuletzt eingetragene Lieferung und zieht ihre Menge wieder vom Vorrat ab, wenn sie ihn erhöht hat |

**Frühere Lieferungen nachtragen:** Im Fenster hinter dem Plus gibt es den Haken **Frühere Lieferung nachtragen**. Die Lieferung erscheint dann nur in der Übersicht, Vorrat und Pelletpreis bleiben unverändert. Der Haken setzt sich von selbst, wenn das Datum vor der neuesten eingetragenen Lieferung oder mehr als einen Monat zurückliegt. Du kannst ihn jederzeit ändern.

Die 20 neuesten Lieferungen stehen im Attribut `lieferungen` von `number.eta_heizung_pelletpreis`, die Karte zeigt sie als Diagramm. Lässt sich der Vorrat nicht schreiben, wird die Lieferung gemerkt und der Preis übernommen. Den Vorrat stellst du dann am Display.

Das **Fassungsvermögen** geht an die Anlage (*Lager → Vorrat → Maximaler Vorrat*), wenn sie den Wert als beschreibbar meldet. Sonst merkt es sich Home Assistant, 0 verwirft deinen Wert wieder. Wohin das Feld schreibt, zeigt sein Attribut `gespeichert`.

### Puffervolumen

Jeder Pufferspeicher hat an seinem Gerät unter **Konfiguration** das Zahlenfeld **Volumen** (`number.eta_heizung_puffervolumen`, weitere Puffer `number.eta_heizung_puffer_2_volumen` usw.). Mit diesen Litern rechnet die Prognose.

| Puffer | Das Feld zeigt | Eine Änderung geht |
|---|---|---|
| PufferFlex | das Gesamtvolumen der Heizung (*PufferFlex → Einstellungen → Gesamtvolumen*, ab Werk 1000 l) | an die Heizung, ab 50 l |
| PufferFlex, dessen Volumen sich nicht ändern lässt | das Gesamtvolumen der Heizung | nur an Home Assistant. 0 nimmt wieder den Wert der Heizung |
| Älterer „Puffer“ | die Liter aus der Einrichtung | nur an Home Assistant. 0 heißt unbekannt |

> ⚠️ Beim PufferFlex ändert das Feld das Gesamtvolumen **an der Heizung**. Home Assistant meldet jede solche Änderung mit dem Wert von vorher.

Wohin das Feld schreibt, zeigt sein Attribut `gespeichert`.

### Betriebsart je Heizkreis

Findet die Integration am Heizkreis die Tasten **Auto**, **Heizen** und **Absenken** sowie seine Ein/Aus-Taste, entsteht `select.eta_heizung_heizkreis_1_betriebsart` (bis `_8_`):

| Auswahl | Was geschieht | Wert in Automatisierungen |
|---|---|---|
| Auto | Der Heizkreis folgt seinem Zeitprogramm | `automatik` |
| Heizen: Dauernd | dauerhaft Heizbetrieb | `heizen` |
| Absenken: Dauernd | dauerhaft Absenkbetrieb | `absenken` |
| Aus | Der Heizkreis wird über seine Ein/Aus-Taste abgeschaltet | `aus` |
| Heizen: Bis zur nächsten Absenkzeit | Heizbetrieb, auch die kommende Nacht hindurch. Danach gilt wieder **Auto** | `heizen_bis_absenkzeit` |
| Absenken: Bis zur nächsten Heizzeit | Absenkbetrieb, danach gilt wieder **Auto** | `absenken_bis_heizzeit` |

Die Worte sind dieselben wie am Display der Heizung. Die letzten beiden gibt es nur, wenn die Heizung sie anbietet. In der Karte tippst du auf **Heizen** oder **Absenken** und wählst dann **Bis zur nächsten Absenkzeit** (beim Absenken: **Heizzeit**) oder **Dauernd**. Ohne **Dauernd** geht die Heizung später von selbst auf **Auto** zurück, auch wenn Home Assistant dann nicht läuft.

Ob das Zeitprogramm gerade eine Heizzeit oder eine Absenkzeit hat, zeigt `sensor.eta_heizung_heizkreis_zeitprogramm` (bis `_8_`) als **Heizen** oder **Absenken**, in Automatisierungen `heizzeit` oder `absenkzeit`.

### Heizkurve

Führt der Heizkreis eine Heizkurve, zeigt die Karte „ETA Übersicht“ sie am Knopf mit der Kurve. Meldet die Anlage die Werte als beschreibbar, entstehen dazu am Gerät des Heizkreises unter **Konfiguration**:

| Entität | Was sie stellt |
|---|---|
| `number.eta_heizung_heizkreis_vorlauf_bei_minus_10_grad` | Vorlauf bei −10 °C außen |
| `number.eta_heizung_heizkreis_vorlauf_bei_plus_10_grad` | Vorlauf bei +10 °C außen |
| `number.eta_heizung_heizkreis_vorlauf_absenkung` | Differenz der Vorlauftemperatur im Absenkbetrieb zum Heizbetrieb, in Kelvin |
| `number.eta_heizung_heizkreis_heizgrenze_heizen` | Heizgrenze im Heizbetrieb: Liegt die Außentemperatur darüber, schaltet der Heizkreis ab |
| `number.eta_heizung_heizkreis_heizgrenze_absenken` | Heizgrenze im Absenkbetrieb |

Heizkreis 2 bis 8 heißen `number.eta_heizung_heizkreis_2_…` usw. Jede Änderung steht im Logbuch. Die maximale Vorlauftemperatur („Vorlauf Max“) zeigt das Diagramm als Linie. Einstellbar ist sie nicht, am Display ist sie durch ein Passwort geschützt. Das Diagramm stellt die Heizkurve vereinfacht als Gerade durch die beiden Vorlaufwerte dar.

### Thermostat und Raumfühler aus Home Assistant

Ist ein Heizkreis im ETA-Assistenten mit **„Raumfühler ext. Schnittstelle“** eingerichtet, kann Home Assistant der Anlage die Raumtemperatur liefern, etwa von einem Zigbee-Thermometer. Dann entsteht:

- **`climate.eta_heizung_heizkreis_1_thermostat`** (bis `_8_`): Istwert ist „Raum“, Sollwert „Raum Soll“ von 10 bis 30 °C in halben Grad. Stellst du ihn um, ändert das wie am Display die Temperatur der Heizzeiten für alle Tage. Die Voreinstellung **Absenken** stellt den Heizkreis dauerhaft auf Absenkbetrieb. In Automatisierungen heißt sie `eco`. Hebst du sie auf, heizt der Heizkreis wieder dauerhaft. Galt das Absenken nur bis zur nächsten Heizzeit, gilt danach wieder das Zeitprogramm. Steht der Heizkreis nicht auf Absenken, ändert das Aufheben nichts.
- **Der Schritt „Raumfühler aus Home Assistant“** unter **Konfigurieren → Schalten**: je Heizkreis ein Thermometer und die **Zeitüberwachung** (1 bis 60 Minuten).

Die Integration schreibt den Wert des Thermometers alle 30 Sekunden und bei jeder Änderung in die Anlage.

- **Zeitüberwachung:** Kommt in dieser Zeit kein neuer Wert, verwirft die Anlage den alten und meldet „Raumfühler: Keine Verbindung“. Ab Werk steht sie auf 1 Minute. **10 Minuten** überbrücken einen Neustart von Home Assistant.
- **Thermometer nicht verfügbar:** Die Integration schreibt nichts.
- **Thermometer mit leerer Batterie:** Hat es sich **12 Stunden** nicht gemeldet, erscheint ein Hinweis unter **Einstellungen → Reparaturen**.

### Zeitprogramm auf dem Dashboard

Die Karte **ETA Zeitprogramm** zeigt die Heizzeiten jedes Heizkreises als Wochenbalken, und du änderst sie direkt dort.

<p>
<img src="https://raw.githubusercontent.com/dorsch95/ha-eta-webservices/main/bilder/zeitprogramm.webp" alt="Die Karte ETA Zeitprogramm mit den Heizzeiten einer Woche" width="400">
<img src="https://raw.githubusercontent.com/dorsch95/ha-eta-webservices/main/bilder/zeitprogramm_bearbeiten.webp" alt="Die Karte ETA Zeitprogramm, Montag zum Bearbeiten geöffnet" width="330">
</p>

1. **Dashboard bearbeiten → Karte hinzufügen**, Reiter **Nach Karte**, **ETA Zeitprogramm** wählen.
2. **Einen Tag antippen.** Darunter öffnen sich seine Zeitfenster mit Beginn, Ende und Temperatur, dazu die Temperatur außerhalb der Zeitfenster (die Absenkung).
3. Unter **Gilt für** weitere Tage wählen, etwa **Mo–Fr**.
4. **Speichern.** Die Integration schreibt nur, was sich ändert, und liest es zur Kontrolle nach.

Die Heizung erlaubt höchstens 3 Zeitfenster je Tag, Zeiten in Viertelstunden und Temperaturen von 10 bis 30 °C. **⟳** liest das Programm neu von der Heizung. Folgt ein Heizkreis einem Zeitplan aus Home Assistant (nächster Abschnitt), zeigt die Karte sein Programm nur an. Unter **Karte bearbeiten → Anzeigen** lassen sich weitere Zeitprogramme einblenden:

| Anzeigen | Was es ist | Temperatur |
|---|---|---|
| Heizzeiten | Zeitprogramm der Heizkreise, ab Werk gewählt | 10 bis 30 °C |
| Ladezeiten Puffer | wann der Puffer geladen wird | keine |
| Warmwasser | Ladezeiten des Warmwasserspeichers, Warmwasserbereich eines Kombi-Puffers, Bereitschaftszeiten des Frischwassermoduls | Frischwassermodul 0 bis 80 °C, sonst im Bereich, den die Heizung meldet |
| Zirkulation | wann die Zirkulationspumpe läuft | keine |

> ⚠️ Beim Warmwasser muss über 60 °C **zwingend ein Verbrühschutz** verbaut sein. Beim Frischwassermodul ist unter 40 °C keine gleichmäßige Regelung mehr gewährleistet. Die Karte weist vor dem Speichern darauf hin.

### Räume auf dem Dashboard

Manche Heizungen regeln jeden Raum einzeln, mit eigenem Fühler, eigenem Sollwert und eigenem Ventil. Die Räume erkennt die Integration von selbst, bis zu 16. Jeder ist in Home Assistant ein eigenes Gerät und heißt wie am Display.

<img src="https://raw.githubusercontent.com/dorsch95/ha-eta-webservices/main/bilder/raeume.webp" alt="Die Karte ETA Räume mit elf Räumen, ihrer Temperatur, ihrem Sollwert und ihrem Ventil" width="393">

Die Karte **ETA Räume** zeigt alle in einer Tabelle: Temperatur, Sollwert und ob das Ventil offen ist. Darüber steht, wie viele Räume gerade heizen, dazu Vorlauf und Pumpe des gemeinsamen Heizkreises. Liegt ein Raum mindestens 1 °C unter seinem Sollwert, ist seine Temperatur blau. Ein Tipp auf den Namen öffnet den Verlauf.

Den Sollwert stellst du mit **−** und **+** in halben Grad, zwischen 10 und 30 °C, oder mit `climate.eta_heizung_raum_1`. Ob die Heizung das zulässt, ist unterschiedlich:

- **Webservices ab 1.2:** Die Heizung sagt es selbst. Ohne ihre Erlaubnis zeigt die Karte den Sollwert nur an.
- **Ältere Webservices:** Die Heizung sagt es nicht vorher. Die Karte bietet das Verstellen an. Lehnt die Heizung es einmal ab, bleibt der Sollwert, wie er war, und die Karte zeigt ihn danach nur noch an. Nach einem Update der Heizung kannst du es erneut versuchen: Unter **Konfigurieren → Schalten** einmal speichern, dann bietet die Karte das Verstellen wieder an.

### Zeitprogramm aus Home Assistant

Statt über die Karte kann das Zeitprogramm eines Heizkreises einem **Zeitplan** aus Home Assistant folgen. Lege unter **Einstellungen → Geräte & Dienste → Helfer** einen Zeitplan an und wähle ihn unter **Konfigurieren → Schalten** im Schritt **„Zeitprogramm aus Home Assistant“** beim Heizkreis aus. Jeder Block wird ein Zeitfenster der Heizung, außerhalb gilt die Absenkung.

- **Beim ersten Mal fragt die Integration nach:** Weicht der Zeitplan von der Heizung ab, zeigt sie unter **Einstellungen → Reparaturen** die geplanten Änderungen und schreibt erst mit **Absenden**.
- **Danach** schreibt sie ohne Rückfrage, sobald du den Zeitplan änderst, und beim Start. Was jemand am Display ändert, gilt bis dahin.
- **Grenzen der Heizung:** höchstens 3 Zeitfenster je Tag, Zeiten in Viertelstunden. Hat ein Tag mehr Blöcke, bleibt er, wie er ist, und unter **Reparaturen** erscheint ein Hinweis.
- **Temperatur:** Sie wird nur geschrieben, wenn ein Block sie in seinen zusätzlichen Daten mitbringt (`temperatur: 21`). Die Absenktemperatur stellst du an der Heizung ein.
- **Nie geschrieben** wird ein Zeitplan ganz ohne Blöcke. Dafür gibt es die Betriebsart *Absenken: Dauernd*.

Das Zeitprogramm wirkt nur in der Betriebsart *Auto*. Stehen Temperaturen im Zeitplan, überschreibt der nächste Abgleich, was du am Thermostat verstellt hast.

---

## 🚨 Störungen

`sensor.eta_heizung_aktive_fehler` zeigt die Anzahl der anstehenden Störungen, die Meldungen stehen in den Attributen:

```yaml
fehler:
  - funktionsblock: Kessel
    meldung: Wasserdruck zu niedrig 1,20 bar
    prioritaet: Error
    zeit: '2026-09-14 11:02:31'
    hinweis: Heizungswasser nachfüllen!
```

Für Automatisierungen genügt meist `binary_sensor.eta_heizung_storung`. Fertig verpackt gibt es das als Blueprint **Störung melden**. Er meldet auch jede weitere Störung, die dazukommt, während schon eine ansteht.

**Eine bekannte Störung quittieren:** Manche Störung steht lange an, etwa wegen eines defekten Fühlers. In der Karte „ETA Übersicht“ sehen Administratoren an jeder Störung den Knopf **Störung in Home Assistant quittieren**.

- **An der Heizung ändert sich nichts.** Dort steht die Störung weiter an. Darauf weist die Karte nach dem Quittieren kurz hin.
- **Sie zählt nicht mehr mit** und verschwindet aus der Karte. Oben steht dann „1 quittiert“ statt „Keine Störung“. Der Störungsmelder ist damit frei für die nächste Störung. In den Attributen steht sie unter `quittiert`.
- **Es gilt nur für genau diese Meldung.** Jede andere Störung meldet sich wie bisher.
- **Es verfällt von selbst,** sobald die Heizung die Meldung nicht mehr nennt. Kommt sie wieder, ist sie eine neue Störung.
- **Zurücknehmen** kannst du es jederzeit über das Zahnrad der Karte unter **Quittierte Störungen**. Im Logbuch steht, wer quittiert hat.

**Der Blockierschutz ist keine Störung.** Dabei bewegt die Heizung Pumpen und Mischer kurz, damit sie nicht festsitzen, und meldet das auf demselben Weg wie eine Störung. Die Integration zählt diese Meldung nicht mit, der Störungsmelder bleibt aus, und im Logbuch steht nichts. Die Karte zeigt solange einen Hinweis ohne Rot. In den Attributen steht die Meldung unter `hinweise`.

Beginn und Ende jeder Störung schreibt die Integration ins **Logbuch** von Home Assistant, denn die Heizung selbst nennt nur, was gerade ansteht. Ebenso steht dort, was Home Assistant an der Heizung ändert: Zahlenfelder, Betriebsart, Schalter, Raum Soll, Entaschen, Lieferungen, Zeitprogramme (aus der Karte und aus einem Zeitplan) und das Schalten durch Kesselsperre und Aschebox-Plan - mit vorher, nachher und wer es war, etwa „Heizkreis 1 Betriebsart von Automatik auf Heizen gestellt – Anna“. Ohne Person steht „Automation oder Skript“ da. Home Assistant führt die Zustandswechsel dieser Entitäten ohnehin im Logbuch; die Einträge der Integration nennen zusätzlich den alten Wert. Nicht darin stehen die Raumtemperatur, die Home Assistant regelmäßig an einen Heizkreis schickt, und Einstellungen aus **Konfigurieren**. Das Logbuch hält die Einträge so lange wie die übrige Geschichte, ab Werk 10 Tage.

Antwortet die Heizung gar nicht mehr - nach einem Stromausfall, mit gestörtem Netzwerk -, geht `binary_sensor.eta_heizung_verbindung` auf *Getrennt*. Die Karte wird dann grau, ohne Knöpfe, und nennt, seit wann. Fehlt die Heizung schon beim Start von Home Assistant, versucht Home Assistant es von selbst weiter; die Karte sagt so lange „Keine Verbindung zur Heizung“. Der Blueprint **Heizung nicht erreichbar** meldet sich nach einer Wartezeit und noch einmal, sobald sie wieder da ist - mit dem Zustand des Kessels und einer anstehenden Störung.

---

## 🧩 Blueprints

**Importieren** öffnet Home Assistant und übernimmt den Blueprint. Danach wählst du ihn unter **Einstellungen → Automatisierungen & Szenen → Blueprints** aus.

| Blueprint | Wofür | |
|---|---|---|
| **Störung melden** | Nachricht mit dem Klartext der Meldung, sobald eine Störung ansteht oder eine weitere dazukommt | [![Importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdorsch95%2Fha-eta-webservices%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Feta_webservices%2Fstoerung_melden.yaml) |
| **Heizung nicht erreichbar** | Nachricht, wenn die Heizung eine Weile nicht antwortet, und noch einmal, sobald sie wieder da ist - mit Kesselzustand und Störung | [![Importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdorsch95%2Fha-eta-webservices%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Feta_webservices%2Fheizung_erreichbar.yaml) |
| **Aschebox leeren** | Erinnerung, sobald die Schwelle der Anlage erreicht ist | [![Importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdorsch95%2Fha-eta-webservices%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Feta_webservices%2Faschebox_leeren.yaml) |
| **Pelletvorrat niedrig** | Erinnerung zum Bestellen, sobald der Vorrat die Warngrenze der Anlage erreicht | [![Importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdorsch95%2Fha-eta-webservices%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Feta_webservices%2Fpelletvorrat_melden.yaml) |
| **Heizkreis absenken bei offenem Fenster** | Senkt den Heizkreis ab, solange ein Fenster offen steht, und stellt danach die Betriebsart von vorher wieder her | [![Importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdorsch95%2Fha-eta-webservices%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Feta_webservices%2Fheizkreis_absenken.yaml) |
| **Kessel sperren** | Sperrt den Kessel, solange eine andere Wärmequelle heizt, und gibt ihn danach wieder frei. Braucht den Schalter [Kessel sperren](#kessel-sperren) | [![Importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdorsch95%2Fha-eta-webservices%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Feta_webservices%2Fkessel_sperren.yaml) |

Die Dateien liegen unter [`blueprints/automation/eta_webservices`](blueprints/automation/eta_webservices). Ohne Zugang zu GitHub kopierst du sie von Hand nach `config/blueprints/automation/eta_webservices/` und startest Home Assistant neu.

---

## 🩺 Fehlersuche

Die Integration findet die Werte über die **Namen** im Menübaum deiner Anlage, nicht über feste Adressen. Fehlt etwas, ist es an deiner Anlage meist nicht verbaut.

**Eine ganze Komponente ohne Werte** meldet Home Assistant unter **Einstellungen → Reparaturen**. Der Hinweis führt zu **Konfigurieren → Anlage**, wo du dem Teil den richtigen Eintrag deiner Heizung zuordnest.

**Ein einzelner Wert fehlt oder stimmt nicht:** Über das **Zahnrad** der Karte „ETA Übersicht“ → [Anlage melden](#anlage-melden). Ohne Karte: **Einstellungen → Geräte & Dienste → ETA Web-Services → Gerät „ETA Heizung“ → Diagnose herunterladen** und die Datei an ein [Issue](https://github.com/dorsch95/ha-eta-webservices/issues/new/choose) hängen. Sie enthält den vollständigen Menübaum, die IP-Adresse ist geschwärzt. Das Issue ist öffentlich, du brauchst ein GitHub-Konto.

**Ein Schalter erscheint nicht:** Meist meldet die Anlage den Wert als nicht beschreibbar, oder ihre Webservices sind älter als 1.2. Den Grund nennt das Debug-Protokoll. Dafür in der `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.eta_heating_ws: debug
```

**Die Integration lässt sich gar nicht einrichten:** [`tools/eta_bericht.py`](tools/eta_bericht.py) fragt die Anlage direkt. Nötig ist nur Python auf einem Rechner im selben Netz:

```bash
python3 eta_bericht.py <IP-der-Heizung>
```

Heraus kommt `eta_bericht.txt` mit dem vollständigen Menübaum, die IP-Adresse ebenfalls geschwärzt. Das Skript liest nur.

### Anlage melden

Jede gemeldete Anlage hilft, die Integration an weitere Heizungen anzupassen. Unten im Fenster hinter dem **Zahnrad** der Karte „ETA Übersicht“ gibt es dafür zwei Wege:

- **Anlage melden** sendet direkt aus Home Assistant, ohne Konto. Du gibst den Kesseltyp an und auf Wunsch Modell, Softwareversion (am Display unter **Werkzeugkasten → Software → Versionsübersicht**) und was fehlt.
- **Über GitHub** lädt die Diagnose-Datei herunter und öffnet das Formular „Wert fehlt / meine Anlage ist anders“ mit deiner Version. Die Datei ziehst du dort hinein. Das Issue ist öffentlich, du brauchst ein GitHub-Konto. Rückfragen stehen dann dort.

Für das direkte Senden gilt:

- **Nur auf Knopfdruck:** Gesendet wird ausschließlich, wenn ein Administrator den Inhalt gesehen, zugestimmt und auf **Senden** getippt hat. Es gibt keine automatischen Meldungen und keine Wiederholung im Hintergrund.
- **Einmaliger Hinweis:** Einige Tage nach dem Einrichten weist die Karte Administratoren darauf hin, dass sich die Anlage melden lässt. Der Hinweis sendet nichts. Nach einer Meldung oder mit **Nicht mehr anzeigen** verschwindet er dauerhaft.
- **Was gesendet wird:** der komplette Menübaum der Heizung mit allen Werten, Einstellungen, Zeiten und Namen, dazu die Einrichtung dieser Anlage in Home Assistant (Komponenten, Puffervolumen, Zuordnungen, weitere Werte), die Version der Integration und der Webservices sowie deine Angaben. Das Fenster zeigt den vollständigen Inhalt.
- **Auslesen:** Beim Öffnen des Fensters liest die Integration die Heizung vollständig aus. Das dauert meist ein bis zwei Minuten, das Fenster zeigt den Fortschritt. Sie liest dabei nur und verändert nichts. Die laufende Abfrage geht weiter. Antwortet die Heizung zwischendurch nicht, versucht die Integration es mehrmals. Fehlt danach noch etwas, sagt es das Fenster: Du kannst weiterlesen lassen oder die Meldung ausdrücklich unvollständig senden.
- **Was nicht gesendet wird:** die Adresse der Heizung, die Verbrauchsprognose und alles Übrige aus Home Assistant.
- **Wohin:** verschlüsselt an `eta-meldungen.eta-berichte.workers.dev`, einen Server bei Cloudflare, und von dort an den Entwickler dieser Integration. Die Meldung wird nicht veröffentlicht. Unter [dieser Adresse](https://eta-meldungen.eta-berichte.workers.dev) steht der Datenschutzhinweis mit Speicherdauer und Kontakt.
- **Rückfragen und Antworten:** Zu deiner Meldung kann eine Nachricht kommen, etwa eine Rückfrage oder der Hinweis, dass etwas behoben ist. Mit dem Haken **Rückfragen erlauben** sieht Home Assistant einmal am Tag auf demselben Server danach. Ab Werk ist er aus, dann geschieht das nur, wenn du das Fenster „Anlage melden“ öffnest. Eine Nachricht steht oben in der Karte, nur für Administratoren, dazu kommt eine Benachrichtigung in Home Assistant. Deine Antwort geht erst hinaus, wenn du sie abschickst. Wer seine Anlage mit einer früheren Version gemeldet hat, wird in der Karte einmal gefragt, ob er Rückfragen erlaubt.
- **Zurückziehen:** jederzeit über das **Zahnrad** → **Anlage melden**. Die Meldung wird dann mit allen Nachrichten und Antworten gelöscht, und Home Assistant sieht nicht mehr nach. Eine neue Meldung ersetzt die bisherige. Ziehe sie zurück, bevor du die Integration entfernst - danach geht es erst wieder, wenn du dieselbe Heizung neu eingerichtet hast.

---

## 🧪 Entwicklung

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements_test.txt
pytest
```

Dieselben Tests laufen bei jedem Push in GitHub Actions, zusammen mit `hassfest` und der HACS-Validierung.

---

⭐ Gefällt dir die Integration? Ein Stern auf GitHub hilft anderen ETA-Besitzern, sie zu finden.

☕ Wer die Entwicklung unterstützen möchte, kann das freiwillig über [Buy Me a Coffee](https://buymeacoffee.com/dorsch95) tun.

## 📄 Lizenz

MIT, siehe [LICENSE](LICENSE).
