# Third-party notices

StarHelm is an unofficial community tool for *Star Citizen*. The project's own
source code and documentation are released under the MIT License (see `LICENSE`).
The MIT License does **not** cover the third-party content listed below.
This includes the Star Citizen game assets, game localization files and
community data bundled in this repository or its release packages; they remain
subject to their respective rights holders' terms.

## Game content and localization

- *Star Citizen*, the game names, ship images/icons, and related game assets are
  the property of Cloud Imperium Games and its affiliates. The project is not
  affiliated with or endorsed by CIG.
- `assets/global.ini` is an official Simplified Chinese game localization file
  used for bilingual item/vehicle/place names.
- `assets/ship_atlas/`, `assets/vitals_icons/`, and game-derived iconography are
  used for this unofficial fan tool. Their rights remain with CIG and the
  respective authors.
- The curved shield arc layout, colour interpolation and arc-scale rules follow
  the community "星寻者" reference implementation. According to the reference's
  provenance note, that implementation was itself developed from CIG's in-game
  curved shield. Rights in the original in-game design and visuals remain with
  CIG; this project does not claim authorship of the original design.

## Community data

- SCMDB (<https://scmdb.net>) data — used with the author's written permission
  as stated by this project's author. SCMDB data remains subject to SCMDB's terms.
- Publicly exported player-community star-map data (`assets/starmap_community.json`,
  `assets/starmap.json`).
- Community ship-speed/fuel snapshots (`assets/ship_speeds.json`,
  `assets/ship_fuel.json`) and mining equipment/UEX purchase caches
  (`assets/mining_equipment.json`). These remain subject to their source terms.

## OCR helper dependencies

The release installer's OCR helper (`ocr_worker`, built with PyInstaller) bundles
third-party open-source packages including RapidOCR, ONNX Runtime, OpenCV,
NumPy, Pillow, Shapely, pyclipper, PyYAML and six. Each package remains under its
own license; the installed helper directory contains the packages' license files.
The main application uses PySide6, grpcio and protobuf under their respective
licenses.

## Trademarks

All trademarks are the property of their respective owners.
