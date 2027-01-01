# StarHelm (星巡者·星枢) v1.9.6

[简体中文](README.md) · [Downloads](https://github.com/ar-adai/sc-starhelm/releases/latest) · [v1.9.6 release notes](docs/releases/v1.9.6.md) · [Detailed notes & archive](docs/CHANGELOG_ARCHIVE.en.md)

[![StarHelm ship page live telemetry: gauges, holographic ship silhouette, four shield arcs and annunciators](docs/screenshots/ship_en.png)](docs/screenshots/ship_en.png)

## Just fly. The readings are already there.

How many seconds until you drop out of quantum? Which shield face is weakest? Where did that last hit land?

**No keybinds to memorize, no page switching. Glance at the screen, and the answer is waiting.**

StarHelm is a live telemetry cockpit for *Star Citizen* on Windows. It reads only the client's local telemetry service on `127.0.0.1:2942` (gRPC, SDK 5.0, `sc.game.telemetry.v1`). It does not read game memory, inject code, modify game files, or upload data.

Before real telemetry arrives, the app only shows a waiting window: it does not invent or simulate any readings.
On the same Wi-Fi, your phone, tablet or second monitor can scan the QR code to open a read-only second-screen cockpit.

> **Windows x64 · v1.9.6 (released)**　[Download installer](https://github.com/ar-adai/sc-starhelm/releases/latest) · [GitHub Release](https://github.com/ar-adai/sc-starhelm/releases/tag/v1.9.6)
> QQ group: 1136648128 / oopz: 203931 · [Baidu Netdisk mirror](https://pan.baidu.com/s/1_NTfW64sHHzbZ9fb5zkAFA?pwd=31c3) (code `31c3`)

## From the moment you take the seat

[![Ship page: speed / hydrogen / quantum gauges, compass, holographic ship, shield arcs, weapons and annunciator matrix](docs/screenshots/ship_en.png)](docs/screenshots/ship_en.png)

Speed, hydrogen and quantum gauges with a live compass up top; a holographic ship silhouette surrounded by four shield arcs; system status and IFCS at left; weapons, decoys / noise and hull-shield reserves at right; a 2×5 annunciator matrix at the bottom. Everything comes from the current telemetry frame.

## Character status, from contracts to heartbeat

[![Character page: contract, skeletal view, vitals rings and ECG waveform](docs/screenshots/character_en.png)](docs/screenshots/character_en.png)

[![Tracked contract with long title and cached progress](docs/screenshots/character_contract_en.png)](docs/screenshots/character_contract_en.png)

Tracked contract and personnel log at left; skeletal view with health / oxygen / hydration / food / intoxication rings at right. The ECG waveform draws beat by beat at the real heart rate; percentages follow the game panel's truncation rule, and intoxication is shown only as the official 0–3 level.

## How far to the jump, and what is left on arrival

[![Quantum jump route on the star map: origin, destination, estimated position, progress and ETA](docs/screenshots/starmap_quantum_tracking_zh.png)](docs/screenshots/starmap_quantum_tracking_zh.png)

[![Interactive star map: 284 public locations across Stanton, Pyro and Nyx](docs/screenshots/starmap_en.png)](docs/screenshots/starmap_en.png)

During quantum travel, StarHelm draws origin → destination, an interpolated position, progress and ETA. Otherwise, pan, zoom, search and filter across three star systems and locate "You". v1.9.6 also adds a three-stage quantum UI: ship-page spool card → full-screen quantum travel → interruption transition.

## Scanning, deposits and blueprint lookup

[![Scan page: official operator actions, local OCR and offline ore-blueprint lookup](docs/screenshots/scan_en.png)](docs/screenshots/scan_en.png)

Operator-mode buttons fire official `TriggerGameAction` commands; scan-panel readings come from local offline OCR with manual correction; 37 ores / 1717 blueprints are searchable offline. Before a scan panel is read, an SCMDB offline theoretical archive is shown and clearly marked as non-live.

## Phone, tablet or second monitor: scan to connect

[![Second-screen pairing QR code in the v1.9.6 waiting window](docs/screenshots/standby_second_screen_qr_v196.png)](docs/screenshots/standby_second_screen_qr_v196.png)

[![Read-only second-screen cockpit: fire control, quantum, ship state and location](docs/screenshots/second_screen_web_v196.png)](docs/screenshots/second_screen_web_v196.png)

With your PC and phone / tablet on the same Wi-Fi, a QR code appears on the right side of the waiting window as soon as StarHelm starts — scan it to open the read-only second-screen cockpit, or type the displayed address into a browser. The QR code encodes only `http://<LAN-IP>:<port>/?t=<temporary-token>` and **never the telemetry passphrase**; the API checks the token (403 without it) and accepts no control commands. The web view follows station changes: fire control moves to the top in a gunner seat, and flight overview returns when you take the pilot seat. LAN traffic is unencrypted — use only on a trusted network.

## Pin the fields you care about to a screen corner

[![Overlay settings: field selection, corner, margins, font size and opacity](docs/screenshots/overlay_en.png)](docs/screenshots/overlay_en.png)

| Live overlay (real sample frame) | Temporary drag mode |
| --- | --- |
| ![Always-on-top telemetry overlay](docs/screenshots/overlay_preview_en.png) | ![Gold border and auto-lock footer](docs/screenshots/overlay_drag_mode_en.png) |

Always on top and click-through by default, with 148 real telemetry fields to choose from. It never steals focus, all settings live in the main window, and dragging automatically re-locks the overlay.

## Alerts that speak only when they should

[![Voice settings: SAPI or custom local TTS, 16 customizable alert messages](docs/screenshots/voice_en.png)](docs/screenshots/voice_en.png)

16 alert messages can be edited and previewed individually, with a one-click top-bar toggle. Shield hits, incoming missiles, quantum travel, low fuel, critical vitals and disconnects only fire on real events; manual shield shutdown and quantum calibration stay silent, and low fuel must persist for 2 seconds before announcing.

## Appearance, language and connection in one place

[![Settings: telemetry connection, theme / accent color, UI language and diagnostics export](docs/screenshots/settings_en.png)](docs/screenshots/settings_en.png)

Four themes plus custom accent color apply instantly; Simplified Chinese / English switch offline; the passphrase is discovered read-only from the game config; logs and a diagnostic bundle can be exported for GitHub Issues.

## Look around before launching the game

[![Waiting window: passphrase check and offline entry points](docs/screenshots/standby_offline_entry_en.png)](docs/screenshots/standby_offline_entry_en.png)

[![Offline system page and persistent sidebar sponsor entry](docs/screenshots/offline_system_sidebar_sponsor_v182.png)](docs/screenshots/offline_system_sidebar_sponsor_v182.png)

Without the game running you can still open the Character, System and Settings pages offline. Live values always read "— / not reported" — no simulated data is ever generated. Once real telemetry arrives, the app switches back to the cockpit automatically.

## Same numbers as the in-game HUD

| In-game afterburner HUD | In-game countermeasures HUD |
| --- | --- |
| ![In-game boost bar](docs/screenshots/game_hud_boost_live.png) | ![In-game decoy and noise counts](docs/screenshots/game_hud_countermeasures_live.png) |

Boost reserves use the official `boost.reserves` (the HUD boost bar), and countermeasures aggregate official `Countermeasures` into Decoy / Noise, matching the in-game display.

---

## Get started in three steps

1. Download and extract the [latest installer](https://github.com/ar-adai/sc-starhelm/releases/latest), then run `星巡者·星枢安装向导.exe` (default install location: `%LOCALAPPDATA%\Programs\星巡者·星枢`).
2. In game, go to **Options → Comms, FOIP, VR & Head Tracking → scroll to the bottom**, and set **Game Telemetry** to Yes. Enabling **Game Telemetry Actions** and **Game Telemetry Debug Info** is recommended.
3. Launch StarHelm. The passphrase is discovered automatically, and the cockpit appears as soon as real telemetry arrives. `UNAUTHENTICATED` means a passphrase mismatch; `UNAVAILABLE` means telemetry is still off in game.

## Boundaries and data sources

- Read-only local official telemetry. No memory reading, no injection, no game-file edits, no uploads.
- Star map locations, deposits and blueprints are public community offline data; shard regions are inferred from shard IDs; official server status is fetched from the public RSI Status page. Full field definitions and version history are in [Detailed notes & archive](docs/CHANGELOG_ARCHIVE.en.md) and [CHANGELOG.md](CHANGELOG.md).
- Unofficial community tool, not affiliated with or endorsed by Cloud Imperium Games or Roberts Space Industries.

Contact information: QQ group: 1136648128 / oopz: 203931  
Baidu Netdisk file: 星际公民遥测显示  
Link: https://pan.baidu.com/s/1_NTfW64sHHzbZ9fb5zkAFA?pwd=31c3 (code: 31c3)

*Note: cockpit screenshots are live telemetry captures from v1.6–v1.8; the waiting-window QR code and second-screen web view are v1.9.6 captures. v1.9.6 also adds the three-stage quantum UI, fire-control station page and ship-page refinements — see the latest build for current appearance.*
