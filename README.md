<img src="custom_components/lake_constance_storm_checker/brand/icon.png" width="96" alt="">

# Lake Constance Storm Checker

Home Assistant integration for Lake Constance (Bodensee): official strong wind and storm warnings for the areas West, Center and East, plus wind, water level, water temperature and visibility. No account, address or key needed.

## Installation

Requires Home Assistant 2026.3 or newer and [HACS](https://hacs.xyz).

1. HACS → menu (⋮) → *Custom repositories* → add `https://github.com/mepruegel/hacs_lakeConstanceStormWarnings` as type *Integration*.
2. Download *Lake Constance Storm Checker* and restart Home Assistant.
3. *Settings → Devices & services → Add integration → Lake Constance Storm Checker*.

The only question is an optional **weather entity**. It provides the four-day forecast for a display and must support daily forecasts. You can change it later with *Configure*.

## Entities

The entity ids are the same in every language, so displays and automations can rely on them. See [Languages](#languages) for what is translated.

| Entity | Value |
|---|---|
| `sensor.lake_constance_{west,center,east}_status` | `noWarning`, `StrongWindWarning`, `StormWarning` or `UnknownStatus`; during a warning with details such as `gusts` and `since` as attributes |
| `binary_sensor.lake_constance_{west,center,east}_warning` | on during any warning in the area |
| `binary_sensor.lake_constance_storm_warning`, `…_strong_wind_warning` | on if at least one area has this warning |
| `sensor.lake_constance_last_update` | when the warnings were last checked |
| `sensor.lake_constance_{west,center,east}_wind_speed`, `…_wind_gust` | km/h |
| `sensor.lake_constance_{west,center,east}_wind_beaufort`, `…_wind_direction` | Beaufort, degrees |
| `sensor.lake_constance_water_level` | Konstanz gauge in cm |
| `sensor.lake_constance_water_level_trend` | change in cm since the latest midnight value (attribute `reference_at`) |
| `sensor.lake_constance_water_level_history` | midnight values of up to 30 days, oldest first: `cm:285,285,284` |
| `sensor.lake_constance_water_temperature` | °C, Lindau |
| `sensor.lake_constance_visibility` | km, Konstanz |
| `sensor.lake_constance_forecast` | only with a weather entity, see below |

If the data is outdated, the status is `UnknownStatus` and the warning binary sensors are `unknown`. **Neither means that there is no warning.** Measurements without a current value are unavailable.

### Languages

| | German | All other languages |
|---|---|---|
| Setup dialog, options and entity names | German | English |
| Entity ids, device name (*Lake Constance*) | English | English |
| Warning states such as `noWarning` | not translated, automations rely on them | not translated |
| Text of the forecast sensor | German | German |

### Forecast format

Up to four days separated by `|`, each `name,condition,high,low,detail` in °C, with German texts:

```
HEUTE,rainy,8,3,W 5 Bft · 22 mm|FREITAG,cloudy,6,1,SW 3 Bft
```

## Use with ESPHome

```yaml
text_sensor:
  - platform: homeassistant
    id: warning_west
    entity_id: sensor.lake_constance_west_status
```

If you rename an entity in Home Assistant, change its name here as well.

## Updating from 0.0.7

Install the update and restart. Entity ids and states stay as they are; the address and API code are removed because they are no longer needed. Three things changed:

- With outdated data the warning binary sensors are now `unknown` instead of `off`.
- With German as language the display names are now German, e.g. *Warnung West* instead of *West Warning*.
- The attribute `full_data` is gone. Use *Download diagnostics* instead.

## Sources

Deutscher Wetterdienst (DWD), Wasserstraßen- und Schifffahrtsverwaltung des Bundes (WSV) via PEGELONLINE, Gewässerkundlicher Dienst Bayern.

This is not an official warning service. On the water, the storm warning lights and the announcements of the authorities apply.

## Development

Home Assistant cannot be tested natively on Windows, so the tests run in Docker:

```
docker build -t lcsc-test -f tests/Dockerfile .
docker run --rm -v "${PWD}:/src" lcsc-test
```

## License

MIT, see [LICENSE](LICENSE).
