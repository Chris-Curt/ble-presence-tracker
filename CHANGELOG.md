# BLE Presence Tracker 0.5.0

Erste öffentliche Version für Home Assistant.

- Anwesenheit für BLE-Tracker mit stabiler Adresse, lokaler Scan nach Signalstärke und Kennzeichnung bereits eingerichteter Geräte.
- Einstellbare Abwesenheitszeit, Signalgrenze und Paketanzahl mit sichtbaren Zahlenwerten.
- Akkuanzeige für kompatible Musegear Finder und andere Tracker mit demselben Übertragungsprofil. Der Tracker muss seinen Ladestand per Bluetooth GATT zum Lesen freigeben.
- Tägliche Messung ab 01:00 Uhr Ortszeit, manuelle Abfrage und Zeitpunkt der letzten erfolgreichen Messung.
- Automatische Profilerkennung und Auswahl des Bluetooth-Empfängers über Home Assistant.

## English

First public release. Includes local presence detection, a signal-sorted BLE scan, adjustable presence thresholds and scheduled or manual GATT battery readings for compatible tags. The last successful reading is retained when a check fails.
