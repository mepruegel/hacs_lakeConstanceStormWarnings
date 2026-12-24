# Stormbeacon-Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Die Integration liest Stormbeacon statt der alten API und stellt Warnungen, Messwerte und Vorhersage als Sensoren mit festen Namen bereit.

**Architecture:** `api.py` holt und prüft das Dokument, zwei Coordinators (Status alle 5 min, Vorhersage stündlich) halten die Daten, tabellengetriebene Entitäten lesen daraus.

**Tech Stack:** Python 3.14, Home Assistant ab 2026.3, pytest-homeassistant-custom-component in Docker.

**Spec:** `docs/superpowers/specs/2026-12-24-stormbeacon-integration-design.md`

## Global Constraints

- Domain `lake_constance_storm_checker`, Config-Version 6, `single_config_entry`
- Bestands-IDs und Rohzustände exakt wie in der Spec
- Sensorzustände höchstens 255 Zeichen
- Keine zusätzlichen Python-Abhängigkeiten
- Commit-Messages englisch; kein Push und kein Release ohne Freigabe

## Review Focus

- Veraltete Datei bei erreichbarem Server: `UnknownStatus`, nie „keine Warnung“ → Task 2
- Wetter-Entität startet nach unserer Integration: Vorhersage kommt nach, Einrichtung scheitert nicht → Task 3
- Deutsche HA-Sprache: Entity-IDs bleiben englisch → Task 2
- Wetter-Integration in mph oder °F, oder ohne Tiefstwert → Task 3
- HTML-Fehlerseite oder JSON ohne `areas` mit HTTP 200: Fehler statt leerer Werte → Task 1

### Task 1: Abruf und Datenmodell

**Files:** Create `api.py`, `coordinator.py`; rewrite `const.py`; Test `tests/test_api.py`, `tests/conftest.py`, `tests/fixtures/status.json`

**Produces:**
- `StormbeaconData(areas, measurements, checked_at, stale_after)` mit `is_stale(now) -> bool`
- `parse_status(raw: object) -> StormbeaconData`, wirft `StormbeaconError`
- `StormbeaconClient(session, url).async_get() -> StormbeaconData` mit ETag
- `StatusCoordinator`

- [x] Tests: Fixture wird gelesen; kein Dict, fehlende `areas` und kaputte Zeit werfen `StormbeaconError`; 304 liefert das vorherige Dokument; HTTP 500, HTML und Zeitüberschreitung werfen
- [x] Tests rot, umsetzen, Tests grün, Commit

### Task 2: Einrichtung, Migration, Entitäten

**Files:** rewrite `__init__.py`, `config_flow.py`, `sensor.py`, `binary_sensor.py`, `translations/`; create `entity.py`, `icons.json`; Test `tests/test_init.py`, `test_config_flow.py`, `test_sensor.py`, `test_binary_sensor.py`

- [x] Tests: Migration 5 → 6 mit vorher registrierten Entitäten behält umbenannte IDs; alle Zustände gegen die Fixture; Sprache `de` ändert keine Entity-ID; veraltet; fehlende Messwerte einzeln; Trend mit und ohne Bezugswert; Dialog mit Fehlern
- [x] Tests rot, umsetzen, Tests grün, Commit

### Task 3: Vorhersage

**Files:** create `forecast.py`; Test `tests/test_forecast.py`

**Produces:** `build_forecast(days, units, now) -> str | None`, `ForecastCoordinator`

- [x] Tests: genaues Format; vergangener Tag entfällt; mph, °F und inch; fehlendes Tief; ohne Wind; Länge unter 255; Wetter-Entität erscheint später
- [x] Tests rot, umsetzen, Tests grün, Commit

### Task 4: Diagnose und Veröffentlichung

**Files:** create `diagnostics.py`, `hacs.json`, `brand/`, `.gitignore`, `.github/workflows/validate.yml`; rewrite `README.md`, `manifest.json`; delete `info.md`, `VERSION`, `requirements-dev.txt`, alte Tests, `__pycache__`

- [x] Test: Diagnose enthält keinen Token
- [x] hassfest lokal ohne Fehler
- [x] Commit

### Task 5: Abschluss

- [ ] Gesamte Testsuite, Lauf gegen die echte API, Review des Branches
- [ ] Freigabe des Nutzers für Push und Vorabversion einholen
