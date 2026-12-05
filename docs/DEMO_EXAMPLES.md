# Demo examples for the presentation

Forecast for **October 2026** (model `lgbm-v2-2026-11-07`). Log in first, open **Check my farm**, **type** the
latitude and longitude in the boxes (don't click the map, so you land exactly on the point), pick the crop and
irrigated yes/no, then press **Analyze**.
The full result of every example (with a screenshot) is in [Farm_Alert_Examples.pdf](Farm_Alert_Examples.pdf). Tip: save them in **My farms** before the presentation, then use
"Check this farm" for a one-click demo.

## Stress (red)

| Place | Latitude | Longitude | Crop | Irrigated | Main reason shown |
|---|---|---|---|---|---|
| El Nabatieh (P253) | 33.3224 | 35.4723 | olives | no | Greenness this month 0.23 (normal for September here: 0.27) |
| Marjaayoun (P265) | 33.3223 | 35.6144 | grapes | no | Greenness this month 0.25 (normal for September here: 0.28) |
| Zahle (P083) | 33.8258 | 35.9031 | potatoes | yes | Greenness this month 0.31 (normal for September here: 0.46) |
| Zahle (P080) | 33.77 | 35.91 | vegetables | yes | Greenness this month 0.19 (normal for September here: 0.30) |
| Akkar (P130) | 34.4762 | 35.9869 | wheat | no | Greenness this month 0.28 (normal for September here: 0.37) |

## Watch (orange)

| Place | Latitude | Longitude | Crop | Irrigated | Main reason shown |
|---|---|---|---|---|---|
| Saida (P219) | 33.446 | 35.3106 | citrus | no | Greenness this month 0.35 (normal for September here: 0.39) |
| Sour (P241) | 33.2881 | 35.2521 | citrus | yes | Greenness this month 0.55 (normal for September here: 0.63) |
| Akkar (P012) | 34.4974 | 35.9945 | wheat | no | Greenness this month 0.24 (normal for September here: 0.29) |
| Bent Jbeil (P278) | 33.12 | 35.47 | olives | no | Greenness this month 0.25 (normal for September here: 0.26) |
| Rachaya (P106) | 33.5962 | 35.8645 | fruit trees | no | Greenness this month 0.22 (normal for September here: 0.23) |

## Normal (green)

| Place | Latitude | Longitude | Crop | Irrigated | Main reason shown |
|---|---|---|---|---|---|
| Aley (P199) | 33.8089 | 35.6513 | grapes | no | Greenness this month 0.30 (normal for September here: 0.23) |
| El Koura (P153) | 34.3244 | 35.794 | olives | no | Greenness this month 0.41 (normal for September here: 0.31) |
| Akkar (P007) | 34.57 | 36.26 | apples | no | Greenness this month 0.69 (normal for September here: 0.59) |
| Jezzine (P226) | 33.5564 | 35.5239 | fruit trees | no | Temperature this month 23.4 °C (normal for September here: 23.0 °C) |
| Baalbek (P073) | 34.0188 | 36.2454 | potatoes | yes | Greenness this month 0.18 (normal for September here: 0.14) |

## National map: months full of stress

Pick these in **"Forecast for"** on the map page:

| Month | Districts in stress | Watch | Normal |
|---|---|---|---|
| **Apr 2022** | 16 | 4 | 4 |
| Nov 2022 | 14 | 9 | 1 |
| Dec 2025 | 13 | 11 | 0 |
| Dec 2021 | 12 | 12 | 0 |

The latest month (Oct 2026) is mostly normal: 2026 was a wet year.

## Good things to show

- Same place, **different crop** -> same level, **different advice** (try Saida with citrus, then olives).
- **Why**: each reason is compared with what is normal for that place and month.
- **Evidence**: the 5 similar past seasons and what happened after them.
- **History**: every check is saved with the exact answer given at that time.
- **العربية** (top right): the whole site in Arabic, right to left.
- Not logged in -> "Check my farm" asks to log in (browsing stays free).

Note: these levels are for the current data. After the next monthly update (`python -m ml.run_pipeline`) the
levels change, so pick new examples from the map.
