# BLE Presence Tracker

<img src="custom_components/ble_presence_lab/brand/icon.png" width="128" height="128" alt="BLE Presence Tracker">

**Version 0.5.0** · [Änderungen](CHANGELOG.md) · [English](#english) · [MIT](LICENSE)

BLE Presence Tracker zeigt in Home Assistant an, ob ein Bluetooth-Tracker in Reichweite ist. Die Erkennung läuft lokal über die Bluetooth-Integration von Home Assistant. Du brauchst weder einen Hersteller-Account noch einen separaten Scan-Dienst.

## Kompatibilität und Akkuanzeige

**Musegear Tracker (Finder) und andere Tracker mit demselben Übertragungsprofil unterstützen die Akkuanzeige**, sofern sie den Batteriestand über den standardisierten Bluetooth-Batteriedienst lesbar bereitstellen. Die Integration erkennt passende iTrack-Werbepakete oder einen angekündigten Battery Service. Sie liest den Prozentwert direkt aus dem Dienst `0x180F` über das Merkmal `0x2A19`. Die Erkennung einzelner Modelle und Firmwarevarianten kann abweichen.

| Funktion | Voraussetzung |
| --- | --- |
| Anwesenheit und Signalstärke | Regelmäßige BLE-Sendungen mit stabiler Bluetooth-Adresse |
| Akkuanzeige und letzte erfolgreiche Prüfung | Erkanntes Profil, lesbarer Batteriedienst und Empfänger mit aktiven Bluetooth-Verbindungen |
| Geräte mit wechselnden Adressen | Anhand der Adresse allein nicht zuverlässig verfolgbar |

Nicht jedes Bluetooth-Gerät in der Scanliste eignet sich als Tracker. Die Integration erkennt die Funkreichweite, keine Personenidentität oder genaue Entfernung. Verwende sie nicht als alleinige Zugangskontrolle.

## Installation

1. Richte Bluetooth in Home Assistant ab Version 2026.12 ein. Verwende einen lokalen Adapter oder einen ESPHome Bluetooth Proxy. Aktiviere für Akkuabfragen aktive Verbindungen am Proxy.
2. Kopiere die URL dieses GitHub-Repositorys. Öffne im Marketplace das Menü für benutzerdefinierte Repositorys und füge die URL als **Integration** hinzu.
3. Installiere **BLE Presence Tracker** und starte Home Assistant neu.
4. Öffne **Einstellungen → Geräte & Dienste → Integration hinzufügen → BLE Presence Tracker**.

Für eine manuelle Installation kopiere den kompletten Ordner `custom_components/ble_presence_lab` aus dem Release nach `/config/custom_components/ble_presence_lab` und starte Home Assistant neu. Der technische Ordnername bleibt für vorhandene Installationen erhalten. Verwende nur eine Installationsmethode.

## Tracker hinzufügen

Lege den Tag neben den Empfänger und wähle **BLE-Scan starten**. Nach etwa acht Sekunden erscheinen bis zu 40 Geräte, stärkstes Signal zuerst. Ein Wert von −40 dBm ist stärker als −85 dBm. Bereits eingerichtete Adressen sind markiert. Wähle einen neuen Tag aus und vergib einen Namen. Alternativ kannst du die feste Bluetooth-Adresse manuell eintragen.

Unter **Konfigurieren → Anwesenheit einstellen** kannst du die Erkennung pro Tracker anpassen.

| Einstellung | Standard | Wirkung |
| --- | --- | --- |
| Zeit bis zur Abwesenheit | 300 s | So lange darf das letzte gültige Signal zurückliegen. |
| Minimale Signalstärke | −100 dBm | Schwächere Pakete zählen nicht. |
| Pakete zur Anwesenheitsbestätigung | 2 | Anzahl benötigter Pakete innerhalb von 30 Sekunden. |

Beim Start kann der Status vorübergehend „nicht verfügbar“ sein. Wenn alle Scanner ausfallen, wird daraus keine Abwesenheit abgeleitet.

## Batterie prüfen

Sobald die Integration das Profil erkennt, erscheinen die Batterieentitäten. Die automatische Abfrage beginnt täglich um 01:00 Uhr Ortszeit. Jeder eingerichtete Tracker hat gemäß Einrichtungsreihenfolge ein Zeitfenster im Abstand von zwei Minuten. Nicht unterstützte Geräte belegen gegebenenfalls einen Platz in der Reihenfolge, werden aber nicht abgefragt. Für die Messung muss der Tracker anwesend und über einen verbindungsfähigen Empfänger aktuell erreichbar sein.

Mit **Akku-Diagnose** kannst du sofort messen. Bleibt der Wert unbekannt, lege den Tag näher an den Empfänger und trenne eine eventuell bestehende App-Verbindung. Nach einem Fehler oder bei Abwesenheit bleiben der letzte gültige Wert und der Zeitpunkt **Letzte erfolgreiche Akkuprüfung** erhalten. Vor der ersten erfolgreichen Messung sind beide unbekannt.

Die Bluetooth-Adressen werden lokal in Home Assistant verarbeitet. Entferne Adressen und private Namen aus Diagnosedaten, bevor du diese in einem öffentlichen Fehlerbericht teilst.

## English

BLE Presence Tracker uses Home Assistant Bluetooth to track nearby BLE tags with stable addresses. It supports a local adapter or ESPHome Bluetooth proxy. Add this repository as a custom **Integration** in Marketplace, install it, restart Home Assistant and add **BLE Presence Tracker** under **Settings → Devices & services**. Scan with the tag close to the receiver or enter its fixed address. The strongest signals appear first.

**Compatible Musegear Finder tags and other trackers using the same transmission profile support battery reporting.** The integration detects iTrack-compatible advertisements or an advertised Battery Service. A readable GATT Battery Level and an adapter capable of active connections are required. Checks start at 01:00 local time in two-minute slots, only for present tags. A manual check is also available. Failed checks preserve the previous charge and timestamp. Some diagnostic labels and scan messages are in German.
