# StarHelm (星寻者·星枢) v1.5.0

An unofficial live telemetry cockpit for *Star Citizen* on Windows. It is a pure Qt
desktop application that reads the client's local telemetry service on
`127.0.0.1:2942` (gRPC, SDK 5.0, `sc.game.telemetry.v1`).

[简体中文](README.md) · [English](README.en.md)

- **Current version:** v1.5.0 (2026-12-28)
- **Repository:** <https://github.com/ar-adai/sc-starhelm>
- **Downloads:** <https://github.com/ar-adai/sc-starhelm/releases>
- **New in v1.5.0:** Added a temporary **Allow dragging the overlay (locks automatically after a drag)** switch on the Overlay page. It is available only while the overlay is visible; turning it on temporarily disables click-through so the overlay can be dragged anywhere, then releasing the mouse saves the new position, restores mouse pass-through and turns the switch off. It also auto-locks after 30 seconds without interaction. Normal play remains click-through. See the v1.5.0 notes below.
- **New in v1.4.2:** Removed the last visible old community source name from the Settings → About card and replaced it with **publicly exported player-community data**. Obsolete translation entries and old references in code comments were removed, the English translation for the About block was regenerated, and the star-map asset was renamed to `assets/starmap_community.json` with loader, spec, README and third-party references updated. See the v1.4.2 notes below.
- **New in v1.4.1:** Fixed the Overlay page's checkbox controls. Unchecked boxes now use high-contrast square indicators, the whole row is clickable, a live status line explains whether the overlay is disabled, waiting for telemetry, showing N items, or has no selected data, and the Save/Reset bar is fixed at the bottom. This resolves the case where the controls looked like plain text, the saved configuration stayed disabled, and no overlay appeared. See the v1.4.1 notes below.
- **New in v1.4.0:** Added an **Overlay** page where the player selects which of **16 live telemetry items** appear above the game, plus screen corner, horizontal/vertical margins, font size (9–24 px) and opacity (35–100%). The overlay is **always on top, click-through by default and never takes focus**: during normal play, mouse clicks pass straight to the game, and all settings are changed from the main app. It appears only with live telemetry and hides when none of the selected items has data. Since v1.5.0 it can be dragged after temporarily enabling drag mode.
- **New in v1.3.10:** Cumulative fixes from v1.3.8–v1.3.10: displayed temperatures are truncated to whole degrees like the game panel; zero radiation shows Normal; the location caption is Current location; the top-bar frame rate is explicitly labelled telemetry frame rate; drug concentration shows the raw 0–3 level number instead of words; and the star-map/orbit-map notes now say publicly exported player-community data instead of naming a specific community.
- **New in v1.3.7:** Re-laid out the Character page's left column: **Personnel Records is fixed at the bottom-left**, and **the contract card fills the remaining space above it**. Contract title, issuer, goal and note now wrap by width (English at word boundaries), so contract text is no longer clipped.
- **New in v1.3.6:** Added a **voice quick switch** immediately left of the connection status in the top bar (`Voice On` / `Voice Off` in English). Clicking it applies and saves the setting immediately, without restarting, and the switch stays in sync with the master voice checkbox on the Voice page.
- **New in v1.3.5:** Rebuilt the Character page heartbeat tile from the supplied in-game reference video. The white brackets stay fixed while the white ECG trace is drawn from left to right, briefly held, then erased from left to right each beat, repeating at the real heart rate. The previous pink scan band, scan line and glow were removed.
- **New in v1.3.4:** Fixed the false "Hydrogen fuel low" alert right after boarding. Hydrogen and quantum fuel alerts now require telemetry to stay below 20% for 2 seconds and at least 5 frames; initialization values from boarding are discarded, and real low levels still announce the reported percentage.
- **New in v1.3.3:** The Ship page annunciator lights now use **two rows of five** instead of one long row of ten (first row PWR / WPN / THR / SHLD / COOL; second row QDRV / RADR / PROX / HIT / MISL). Light states, colours, blinking and voice alerts are unchanged.
- **New in v1.3.2:** Corrected the Character vitals mapping to **water / food / drug level** (top to bottom) and restored the blood-oxygen reading in the large O₂ ring.
- **New in v1.3.1:** Removed duplicate fuel/boost rows from the Ship reserves card; renamed the top panel to **Boost Output** and documented that it shows telemetry `boost.output` (afterburner thrust, not general main thrust).
- **New in v1.3.0:** Settings → Interface Language with **简体中文 / English**, switched offline and saved immediately.

Before real telemetry arrives, the app only shows a waiting window: it does not invent or
simulate any readings. It does not read game memory, inject code, modify game files, or
upload data.

| Ship page (Chinese) | Ship page (English) |
| --- | --- |
| ![Ship page Chinese](docs/screenshots/ship_zh.png) | ![Ship page English](docs/screenshots/ship_en.png) |

## What it does

| Page | Contents |
| --- | --- |
| Systems | Connection state, frame rate, client/network performance, server/shard information, official RSI Status summary, game session. First page after telemetry connects. |
| Ship | Speed gauge, hydrogen/quantum fuel, afterburner boost output (`boost.output`), G-force, compass, system state, IFCS, ship identity, shield arcs, shield/hull reserves, weapons/countermeasures, two-row annunciator matrix, altitude, location and jurisdiction. |
| Character | Tracked-contract summary (title, issuer, goal and note wrap to the card width; the card fills the left column above the records), personnel events fixed at the bottom-left, vitals board (health, temperature, water, food, drug level, plus a heartbeat ECG tile whose white waveform draws in, holds and wipes out per beat at the real heart rate) and clothing/environment (O₂ blood oxygen, radiation, temperature, breathable atmosphere, pressure, gravity), crime statistics. |
| Star Map | Interactive pan/zoom star map with three systems, search/filter, current location, and quantum destination/ETA. Automatically opens on quantum travel without locking you there. |
| Scan | SCMDB offline ore/blueprint reference, mining/salvage/scan operation state, and local OCR to read the in-game scan panel. OCR results are editable and must be confirmed by the user. |
| Emotes | 34 emote actions triggered through the official telemetry action API. A greyed-out button means the game is not currently reporting that action. |
| Voice | 16 configurable voice alerts, SAPI or custom local TTS command, rate/volume, per-line test, and a quick Voice On/Off switch next to the top-bar connection status. |
| Overlay (v1.4.0) | Custom always-on-top telemetry overlay: choose the items, screen corner, margins, font size and opacity; it is click-through by default; since v1.5.0 a temporary drag switch lets you move it and auto-locks on release; it takes no focus, and settings are made in the main app. |
| Settings | Telemetry connection, themes/accent color, **interface language**, logs and diagnostics export. |

## Installation

1. Download `StarHelm-v1.4.0-installer-win64.zip` from Releases and extract it.
2. Run `星寻者·星枢安装向导.exe` and follow the installer.
3. The default install path is `%LOCALAPPDATA%\Programs\星寻者·星枢`.

Requirements: Windows 10/11 x64, *Star Citizen* LIVE, and Game Telemetry enabled.
The installer contains the prebuilt OCR helper and the English language catalog.

There is currently no automatic updater. To upgrade, download the latest installer and install
over the old version; your settings under `%LOCALAPPDATA%\StarHelm` are kept.

## Enable telemetry in the game

1. Options → Comms, FOIP, VR & Head Tracking → scroll to the bottom.
2. Set **Game Telemetry** to Yes. Optionally enable **Game Telemetry Actions** (emotes) and
   **Game Telemetry Debug Info** (performance/network statistics).
3. The app finds the passphrase automatically from the game's `attributes.xml` when possible.
4. Alternatively add these lines to `StarCitizen/LIVE/user.cfg` (the app never edits game files):

   ```
   server.game.telemetry.enabled = 1
   server.game.telemetry.stream.interval.ms = 50
   server.game.telemetry.debug.displayinfo = 1
   server.game.telemetry.trigger.actions.enabled = 1
   ```

## Language

- Open **Settings → Interface Language → Display Language** and choose **简体中文** or **English**.
- The change is applied to all open windows immediately and saved to
  `%LOCALAPPDATA%\StarHelm\config.json` (`language`). No restart or telemetry reconnect is needed.
- On first launch, with no saved language, the UI follows the Windows display language.
- English text is shipped offline in `assets/i18n/en.json`; the app never downloads translations.
  Key UI and alert terms are reviewed overrides. The remaining base text is machine-translated at
  build time and some long sentences may read awkwardly — corrections are welcome.
- Ship/weapon/manufacturer/ore/blueprint/star-map names use the official English data when available;
  missing English place names are backfilled from the official `global.ini` bilingual entries.
  Some player-supplied text or Chinese-only community data may remain Chinese.
- Voice alerts: the default alert templates follow the UI language; your custom lines are preserved.
  SAPI auto-selection prefers a voice matching the UI language and reselects on the next utterance
  after switching.

## Custom always-on-top overlay (v1.4.0)

- **Where:** left navigation → **Overlay**. It is disabled by default. After enabling and saving it appears only while real telemetry frames are arriving, and hides when the app returns to standby, telemetry times out, or the game returns to a menu.
- **Items (16):** character — Health, Oxygen, Food, Water, Drug concentration, Heart rate, Body temperature; vehicle — Speed, Hydrogen, Quantum, Boost Output, G-Force, Hull, Shield; location — Current location, Jurisdiction. The order is fixed.
- **Appearance:** primary-screen corner (top left / top right / bottom left / bottom right), horizontal and vertical margins (0–1000 px), font size (9–24 px) and whole-window opacity (35–100%). With many items or a large font, the overlay automatically uses two or more columns to stay on screen.
- **Click-through and topmost:** on Windows the window uses `FramelessWindowHint | WindowStaysOnTopHint | Tool | WindowDoesNotAcceptFocus` with `WA_TranslucentBackground`, `WA_ShowWithoutActivating` and `WA_TransparentForMouseEvents`; click-through comes from Win32 `WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST`. It re-confirms topmost and the extended styles every 1.5 seconds using `SWP_NOACTIVATE`. It never takes focus, and game clicks pass through to the game. (`Qt.WindowTransparentForInput` is only used on non-Windows platforms because it would make Qt ignore mouse input during drag mode.)
- **Not interactive (locked):** the overlay is drawn entirely with `QPainter` and contains no buttons, menus or other interactive child widgets. While locked it cannot be clicked, dragged or closed on screen; all options live on the Overlay page. The v1.5.0 drag mode is a temporary exception and re-locks immediately on release.
- **Drag position (v1.5.0):** turning on **Allow dragging the overlay (locks automatically after a drag)** removes `WS_EX_TRANSPARENT` and enables mouse dragging while keeping the window topmost, layered and non-activating. On release it converts the position to the nearest screen corner and margins, updates the page fields, saves the configuration, turns the switch off and restores click-through. The border and footer turn gold while unlocked. The switch is available only while the overlay is visible and also auto-locks after 30 seconds without interaction.
- **Controls:** the Overlay page uses high-contrast checkbox squares with full-row click targets, a live status line, and a Save/Reset bar fixed to the bottom of the page.
- **Data rules:** only values reported by the current telemetry frame are shown. `core.normalize` now carries message-level and Gauge-level presence markers, so missing vitals, instruments or vehicle fields are skipped instead of being shown as `0%` or `0`. If none of the selected items has data, the overlay hides.
- **Limits:** it displays on the primary screen. Run the game in Windowed or Borderless Fullscreen mode; Windows does not allow a normal external topmost window to cover exclusive fullscreen. The overlay only reads local official telemetry; it does not inject into the game or modify game files.

![Overlay settings page](docs/screenshots/overlay_en.png)

![Overlay render example (real sample frame)](docs/screenshots/overlay_preview_en.png)

![Overlay drag mode: gold border and auto-lock footer](docs/screenshots/overlay_drag_mode_en.png)

### v1.4.0 verification

- `py_compile` and the Chinese/English UI regressions pass across 9 pages plus the standby window.
- Overlay-specific tests passed: native extended styles include transparent, layered, no-activate, tool-window and topmost; the foreground window does not change when the overlay appears; there are no interactive child widgets; `WindowFromPoint` returns the window below the overlay; empty data, disabled state, recovery, language switching, theme switching and automatic multi-column layout all pass.
- Main-window integration with a temporary `%LOCALAPPDATA%` verified: hidden by default; shown on live frames; saving immediately updates corner, margins, font size, opacity, items and configuration; an enabled overlay with no selected items is rejected; Reset Defaults disables it; timeout/empty frames hide it and it returns with new data; closing the main window closes the overlay.
- Installed v1.4.0: executable **3,992,449 B**, SHA-256 `349389ba4b429be2486f755ebd5d481d8acba582715a1e84ca18b1c00d98a2f1`; dist 676 files / 393.7 MB; payload 172,240,278 B (SHA-256 `40fa2c4a6c7ecb76a00fc871286808cc769052f713883163297741e00f408932`); installer 1,968,229 B (SHA-256 `586730487be12d5d011ac5e0dc67330777aca1e86f6e3d2e9fb62867d52bae1b`); installed folder 989 files / 189.4 MB; `DisplayVersion=1.4.0`; installed executable hash matches dist; startup log `启动 v1.4.0 pid=19684`; frozen English cockpit title; OCR self-test about 5.2 s.
- Frozen live check: with live game telemetry, the default overlay was temporarily enabled through the installed UI and verified on screen. The enumerated window style was `0x080800a8`, including `WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST`; it was visible, was not the foreground window, and `WindowFromPoint` in the overlay area returned the window below. The overlay was then disabled through the UI and the default items were restored.
- Release archive `StarHelm-v1.4.0-installer-win64.zip`: 183,243,408 B (174.8 MB), SHA-256 `b687ffb6a6b70cb8dbf144ca64fcb9926fca60f80558657c5fde7087b196f06a`.

## v1.4.1 fixes and verification

### Problem

- On the dark themes in v1.4.0, the native unchecked checkbox indicator was almost invisible; only the label text was obvious. The clickable area was also effectively concentrated near the text and small indicator.
- The saved configuration therefore remained `overlay_enabled=False` for players who could not enable it, so no overlay window appeared. Even when enabled, there was no clear in-page status explaining waiting, no-data or visible state.

### Fix

- Added `OverlayCheckBox`, a `QCheckBox` subclass that keeps keyboard, focus and accessibility behavior but replaces the indicator paint with a clearly visible bordered square, a high-contrast check mark, hover/focus feedback and a full-row `hitButton` target.
- Added a live status label: disabled / waiting for live telemetry / enabled but no selected telemetry currently available / overlay visible with the number of items.
- Moved Save and Reset Defaults into a bar fixed below the scrolling content, so they remain visible even at the 1180×720 minimum window size.
- Default disabled behavior, saved item choices, corner, margins, font size and opacity are unchanged.

### Verification

- Source checks: actual mouse-event clicks on the far-right blank part of the top toggle row and on an unchecked item row both switch the checkbox; the status line tracks disabled/waiting/visible/empty data through timeout and recovery; Chinese and English regressions pass across 9 pages plus standby; the Save bar is visible at 1180×720.
- Installed v1.4.1 live check: with telemetry at about 20 fps, a real mouse click on the blank part of the top toggle row checked it; clicking the fixed Save button changed the status to `当前状态：悬浮窗正在显示（3 项）` and a visible `StarHelm Overlay` window appeared.
- The overlay window's extended style was `0x080800a8`, including `WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST`; it was not the foreground window and `WindowFromPoint` returned the window below it.
- Installed v1.4.1: executable **3,996,585 B**, SHA-256 `f481dbb8ca201583bab78e7f69515b8f53ddcfdd2411575a0d5e0e01518c5102`; dist 676 files / 393.7 MB; payload 172,245,609 B (SHA-256 `7188cba38dda8c5c237b1c9259241342be75b09aba1caa4a1254166b8f39e7bb`); installer 1,968,229 B (SHA-256 `37cadde558347917826a1692cffd28f840eae0e121e8c9e94f234302e890e6b4`); installed folder 989 files / 189.4 MB; `DisplayVersion=1.4.1`; startup log `启动 v1.4.1 pid=13452`; OCR self-test about 5.6 s.
- Release archive `StarHelm-v1.4.1-installer-win64.zip`: 183,246,337 B (174.8 MB), SHA-256 `a62f6ad8ba420fd95426b6927e34947441fd73657ea261dcd1f38a218c93af6b`.

### Note

- If the status says the overlay is visible but you still cannot see it, make sure the game is in Windowed or Borderless Fullscreen mode (Windows cannot cover exclusive fullscreen with a normal external topmost window) and that you are looking at the primary screen (the overlay is fixed to the primary screen in this version).

## v1.4.2 cleanup and verification

### Problem

- The Settings → About card's acknowledgements still ended with a specific old community source name. The Star Map footer, orbit-map note, README and release notes had already moved to generic wording, so this was inconsistent.
- Some unused old translation entries, comments and the star-map data filename also still carried the same old name.

### Fix

- The About acknowledgement now reads **publicly exported player-community data** for the panel information architecture, alongside StarSeeker for curved shield visuals and SCMDB for mining data.
- Removed two obsolete translation entries and their English translations, and regenerated the English pattern for the full About block so it translates correctly.
- Replaced the remaining old references in code comments with generic community wording.
- Renamed the star-map asset to **`assets/starmap_community.json`** and updated the loader, `starhelm.spec`, README and `THIRD_PARTY_NOTICES.md`. The older `assets/starmap.json` remains as a compatibility fallback.
- The installer clears the previous program directory during upgrade, so the old-named asset does not remain. No star-map, overlay, telemetry or settings behavior changed.

![About card (Chinese): publicly exported player-community data](docs/screenshots/about_zh.png)

![About card (English)](docs/screenshots/about_en.png)

### Verification

- A controlled scan of current tracked files finds zero occurrences of the old source name, its old English rendering, or the old asset filename.
- The Star Map loads all three systems (`nyx / pyro / stanton`, 284 nodes) in Chinese and English; the About card is fully translated in both languages.
- `python -m py_compile`, `_verify_ui.py` and `build\_verify_i18n.py` pass across 9 pages plus standby.
- Installed v1.4.2: executable **3,996,601 B**, SHA-256 `c67b9b65ad6bf137b185363e704f384ee02f8c031afdb2a564aaabfba85c883c`; dist 676 files / 393.7 MB; payload 172,247,141 B (SHA-256 `29f78bcf89d4aabe08a62f4f7383bf28d1c0835e04655ea52562bbfdeee63ae5`); installer 1,968,229 B (SHA-256 `840f18b5ff83230b0b20b12773c538ae116e15ed0161afde9c734ba7c7498166`); installed folder 989 files / 189.4 MB; `DisplayVersion=1.4.2`; installed executable hash matches dist; startup log `启动 v1.4.2 pid=8764`; OCR self-test about 5.1 s.
- The installed directory, payload and release archive contain no old-named asset.
- Reading the installed Settings → About label confirms it now shows public player-community data wording with no old source name; the existing overlay configuration remains enabled and its visible topmost click-through window is still present.
- Release archive `StarHelm-v1.4.2-installer-win64.zip`: 183,246,038 B (174.8 MB), SHA-256 `32104e0f1e07e1a3e31300427d18d7ca104f671300e03d4334ffca7b84c95a58`.

## v1.5.0 temporary drag mode and verification

### Feature

- Added **Allow dragging the overlay (locks automatically after a drag)** to the top card of the Overlay page. It is enabled only while the overlay is currently visible and has no persisted on-state.
- While unlocked, the overlay removes `WS_EX_TRANSPARENT`, temporarily accepts mouse drags and shows a gold border and **Drag mode · locks on release** footer. It remains topmost, layered, tool-window and non-activating, so it does not steal game focus.
- Releasing a drag computes the nearest screen corner plus horizontal/vertical margins, updates the page controls and config, then automatically turns the switch off and restores mouse pass-through. A press without movement does not end drag mode; 30 seconds without interaction also locks it.
- Normal gameplay remains click-through by default. Locked overlays have no interactive child widgets.

### Verification

- Source: drag mode switched native style `0x080800a8` → `0x08080088`; a mouse drag moved the overlay from `(1692,110)` to `(1622,150)`; releasing restored `0x080800a8` and wrote `top_right / 98 / 150`; focus was not taken and there were no child widgets.
- Installed v1.5.0: after enabling the switch with live telemetry, the overlay's native style switched to `0x08080088`; Windows mouse down/move/up messages moved it from `(1616,110)` to `(1346,15)`, and release immediately restored `0x080800a8` and saved `overlay_corner=top_right`, `overlay_margin_x=298`, `overlay_margin_y=15`. The test position was then restored to the original `28 / 110`.
- Chinese and English 9-page + standby regressions pass, including the new drag switch and status translations.
- Installed v1.5.0: executable **4,001,599 B**, SHA-256 `e26716ac2c657313c82a5d1ce0c55eb1e5a841640bf1d558e759ff4a4a69d4ac`; dist 676 files / 393.8 MB; payload 172,253,302 B (SHA-256 `6f2019f73fa6e3888a311f6966db85cafcb48002fb00cd7647d5e183526b37d7`); installer 1,968,229 B (SHA-256 `77e7bad2b15bc8b3da50c63a0a393da8894ea20f9c16667dec095e07bbbdd433`); installed folder 989 files / 189.4 MB; `DisplayVersion=1.5.0`; startup log `启动 v1.5.0 pid=20556`; OCR self-test about 5.6 s.
- Release archive `StarHelm-v1.5.0-installer-win64.zip`: 183,256,993 B (174.8 MB), SHA-256 `9e567122598c82ff5eb767627b72b542d103c635cc8098fec1928e3f471bb09e`.

### Limits

- The dragged position is stored as the nearest screen corner plus margins; if overlay content size changes later, it expands toward the opposite side from that corner.
- The overlay remains fixed to the primary screen, and the game must use Windowed or Borderless Fullscreen mode.
- Drag mode is available only while the overlay is visible and auto-locks on release; this intentionally preserves the game-click pass-through guarantee.

## v1.3.8–v1.3.10 fixes

### v1.3.8: live telemetry and game-panel alignment

- The body-temperature tile now shows whole degrees using the game panel's truncation rule
  (36.5 → **36 °C**); the external-temperature tile preserves the raw float before truncating
  (20.999994 → **20 °C**, not a rounded 21).
- Radiation at 0 R/s now shows **Normal** instead of "Low dose". The data caption that was
  mislabelled "Site" for a jump point now says **Current location**.
- The top-bar frame-rate label now reads **Telemetry N fps** (Chinese: `遥测 N 帧/秒`) so it is not
  confused with the game's render/server FPS. `core.normalize` now also exposes
  `body_temperature_raw` and `external_temp_raw` for this display.
- At the time of comparison the character was on foot with no vehicle frame, so the Ship page was
  not live-compared in this round.

### v1.3.9: numeric drug concentration

- The capsule ring caption now shows the raw telemetry level **0 / 1 / 2 / 3** instead of the words
  Sober / Mild / Intoxicated / Overdosed. The ring still fills by `level/3`.
- CIG telemetry exposes only the 0–3 level, not a percentage; the numeric caption therefore does
  not invent a `%` value. The tooltip was updated accordingly.

### v1.3.10: generic star-map source wording

- The Star Map footer and orbit-map source note now say **publicly exported player-community data**
  (Chinese: `玩家社区公开导出的数据`) and no longer name a specific community in user-visible text.
- English translations were updated for both notes.

### Verification

- Live role frame at comparison time: on foot, UEE, no vehicle. Values after the fixes matched the
  game panel: health 95%, O2 100%, heart rate about 60, 36 °C, 20 °C, 0 R/s, 1013 HPA, 1.00 G.
- Drug level 0 displayed `0`; synthetic level 2 displayed `2` with a 2/3 ring; level 3 was also
  tested. Chinese and English Star Map screenshots show the generic source wording.
- `py_compile`, `_verify_ui.py` and `build\_verify_i18n.py` passed across 8 pages plus standby.
- Installed v1.3.10: executable 3,966,541 B, SHA-256
  `ba37775a64352ccec7e6380bf05d98e895c9e3df6c814defa2b6dbbe25d63d78`; dist 676 files / 393.7 MB;
  payload 172,216,810 B; installer folder 989 files / 189.3 MB; `DisplayVersion=1.3.10`;
  installed executable hash matches dist; startup log `启动 v1.3.10 pid=9520`; frozen English
  cockpit title; OCR self-test passed (about 5.7 s).
- Limits: no percentage is available for drug concentration; the Ship page was not live-checked
  because no vehicle frame was present.

## v1.3.7 fixes

- Re-laid out the Character page's left column: the contract card uses stretch=1 and fills all space
  above the footer; Personnel Records keeps its 270 px height and is pinned to the bottom-left
  (the previous trailing stretch below it was removed).
- `ContractPanel` now uses width-based wrapping for the title, issuer, goal and footer note. English
  breaks at spaces/word boundaries; Chinese wraps by character. Higher panels allow more lines
  (at height ≥330: title up to 3, issuer 2, goal 3, note 4); smaller panels step down to fewer lines,
  and only text beyond those caps ends with an ellipsis. The prior single-line goal ellipsis and
  hard-clipped footer note are gone.
- Verified at 1440×900: contract 534 px high, Personnel Records pinned at y=558 with height 270;
  at the 1180×720 minimum the contract is 338 px high and Records remains 270. In a 1020×654 page
  test the contract was 346 px and Records began at y=370. Chinese long-title/goal and English long-note
  wrapping tests passed; extreme overlong text elides only at the configured line cap.
- `py_compile`, `_verify_ui.py` and `build\_verify_i18n.py` passed. Installed build: executable SHA-256
  `00313ed2a76e443edb81f5f00f6d93550d997ffa3eab733a568a5f373d593c80`; `DisplayVersion=1.3.7`;
  startup log `启动 v1.3.7 pid=17924`; English frozen standby title
  `StarHelm · Waiting for Telemetry` (the game was not running); OCR self-test passed (about 5.5 s).
- Limit: only the left-column layout and contract text wrapping changed; telemetry fields and contract
  caching are unchanged. With no tracked contract the tall contract card stays empty, and extremely
  long text still ends with an ellipsis at the line cap instead of growing without bound.

## v1.3.6 fixes

- Added a checkable capsule button in the top bar immediately to the left of the telemetry connection
  indicator. It reads `Voice On` / `Voice Off` in English and `语音 开` / `语音 关` in Chinese, with
  localized tooltips. Its width follows the actual text and reserves space in the right-hand layout;
  it fits at both 1440×900 and the 1180×720 minimum window without covering the connection label,
  player name or aUEC.
- Clicking the button immediately saves `voice` to `config.json`, enables or disables the voice engine,
  resets the per-event debounce state and synchronises the master checkbox on the Voice page. Saving
  the Voice page updates the quick switch through the same configuration path. No restart is needed.
- Alerts stop being spoken when off, but the alert state machine keeps running, matching the existing
  behaviour; re-enabling voice does not replay stale alerts. The language switch refreshes the button
  label, tooltip and width.
- Verified by automated UI checks: toggling the top-bar button changed `voice`, `voice.is_enabled()`,
  the button text/check state and the Voice-page checkbox, and persisted to the config file; saving
  the Voice page updated the top-bar button. English labels were `Voice On` / `Voice Off` with English
  tooltips. Layout coordinates at 1440×900 and 1180×720 were inside the reserved area.
  `py_compile`, `_verify_ui.py` and `build\_verify_i18n.py` passed.
- Installed build verified: executable SHA-256
  `1774ed6385e9b190fba360534b292d4da4f9dca08831e454d2b6e3396d8c41a6`; `DisplayVersion=1.3.6`;
  startup log `启动 v1.3.6 pid=26384`; English frozen window title; OCR self-test passed (about 5.6 s).
- Limit: the switch is in the cockpit top bar, not in the not-yet-connected standby window. It only
  controls voice output; it does not add automatic mining-mode switching.
- Mining-ship check (not changed in this build): telemetry supplies `vehicle.state.class_name`, so
  ships such as `ARGO_MOLE*` (including MOLE Teach), `MISC_Prospector*` and `DRAK_Golem*` are
  identifiable for ship name and hologram display. (`MISC_Fortune` is a salvage ship, not a miner.)
  The protocol has no
  "is mining ship", "currently mining" or current mining-head field; those would require an offline
  class list or other data and must not be presented as live mining state.

## v1.3.5 fixes

- Rebuilt the Character page heartbeat animation after frame-by-frame review of the supplied 2.04-second,
  720×1600, 25 fps in-game recording. In the game, the white brackets stay still and the white ECG trace is
  drawn from left to right, held complete briefly, then erased from left to right. There is no pink scan
  band, moving scan line or glow.
- `VitalsBoard._heart_tile` now uses only the fixed white `heart_frame.png` and white `heart_trace.png`.
  The beat phase runs 0.00–0.40 draw, 0.40–0.60 full hold, 0.60–1.00 erase, then loops. `_beat_tick`
  still advances phase by `dt × heart_rate / 60` every 33 ms, so speed follows the real heart rate;
  missing heart-rate data keeps the static icon.
- Removed the pink waveform layer from the active animation, the wipe band, scan line, QRS radial glow
  and breathing glow. `heart_trace_pink.png` remains in the asset folder but is no longer referenced.
  The phase strip in `docs/screenshots/heart_beat_phases.png` was updated (phases 0.10 / 0.25 / 0.40 /
  0.50 / 0.70 / 0.85 / 0.95).
- Pixel checks: bright waveform pixels increase 6 → 100 → 197 while drawing, stay at 200 at phases
  0.40 / 0.50 / 0.60, then decrease 177 → 24 → 6 while erasing; zero pink pixels in the heartbeat tile;
  bracket side strips are pixel-identical across phases. `py_compile`, `_verify_ui.py` and
  `build\_verify_i18n.py` passed. Installed build: executable SHA-256
  `614246aecb04742692dc131245356790e0cf1ecc6e6df2c85eee87156aee7372`; `DisplayVersion=1.3.5`;
  startup log `启动 v1.3.5 pid=6760`; English frozen window title; OCR self-test passed.
- Limit: the 2-second clip confirms the wipe direction and style but cannot uniquely determine the
  game's exact internal phase proportions. This build uses 40% draw / 20% hold / 40% erase at one beat
  per second for the 58–60 bpm seen in the clip, driven by real heart rate. No side-by-side recording
  against the game was captured after installing this build.

## v1.3.4 fixes

- Fixed a false **Hydrogen fuel low** announcement immediately after sitting in a ship. In the
  protocol `VehicleFlightInstruments.hydrogen_fuel` is a non-optional float, so an initialization
  frame with no reading yet looks like `0.0`; the old `< 20%` check announced it at once.
  `quantum_fuel` is optional and was already `None` when absent.
- The voice engine now requires a low reading for either fuel to persist for **2 seconds and at
  least 5 frames**. Each fuel keeps its own timer and sample count. Boarding, leaving or changing
  vehicle class discards these pending low states; a non-low reading clears the pending state;
  refuelling to 25% or more re-arms the alert; a reactor explicitly marked off suppresses fuel-low
  voice alerts. Once confirmed, the message still contains the actual reported percentage.
- The low-fuel threshold remains 20% and the alert text/device handling is unchanged. The two Voice
  page descriptions were updated in Chinese and English to say that low fuel must be confirmed.
- Verified with seven synthetic-timing scenarios: transient boarding zeros then normal fuel (no
  alert), sustained low values for both fuels (each alerts once after the confirmation), one-frame
  low glitch (no alert), genuinely persistent 0% (alerts), reactor off then on, refuel/re-arm, and
  exit/re-board. `py_compile`, `_verify_ui.py` and `build\_verify_i18n.py` passed.
- Installed build verified: executable SHA-256
  `7e86d7354132104d908754fbe486b5576ac17948d02ab2e1d31a4319462a1935`; `DisplayVersion=1.3.4`;
  startup log `启动 v1.3.4 pid=25160`; English frozen window title; OCR self-test passed.
- Limit: no live boarding frame was captured during this fix (the character was on foot); the
  conclusion uses protocol semantics, a saved real vehicle frame and synthetic timing. The 2-second
  confirmation delay for a real low-fuel alert is intentional, and the threshold is still 20%.

## v1.3.3 fixes

- Re-laid out the Ship page annunciator matrix from **one row of 10** to **two rows of five**:
  PWR / WPN / THR / SHLD / COOL on the first row and QDRV / RADR / PROX / HIT / MISL on the
  second. The control's minimum height increased from 64 to 96 px; chip height and row spacing are
  computed from the available height. All ten lamps, state colours, blink timing and voice-alert
  logic are unchanged.
- Verified with the Chinese and English 8-page UI regression plus the standby window. At 1440×900
  both rows, their captions, the Altitude card and the Location/Jurisdiction card are visible without
  clipping. The installed v1.3.3 build reported `DisplayVersion=1.3.3`, the expected executable
  hash, the English window title and a successful OCR self-test.

## v1.3.2 fixes

- Corrected the Character vitals mapping after user confirmation: the three rings to the right of the
  skeleton under Body Condition are, top to bottom, **water (`thirst`)**, **food (`hunger`)** and
  **drug level (`intoxication_level`, 0–3)**. Previously they were drawn from oxygen / food / water.
- The large O₂ ring under Clothing and Environmental Conditions is **blood oxygen
  (`ActorVitals.oxygen`)**, not suit oxygen. It now shows the value again; v1.2.1–v1.3.1 displayed
  "not reported". The official telemetry has no suit-oxygen field.
- The drug ring is filled by `level/3` and captions the level as **Sober / Mild / Intoxicated /
  Overdosed**. The telemetry provides only the 0–3 level, not a percentage; no percentage is invented.
- Verified from a live character frame: `oxygen=100`, `hunger=98.8`, `thirst=78.2`, `intoxication=0`
  renders as water 78% / food 99% / drug "Sober" / O₂ 100%. Chinese and English 8-page UI regression
  passed; the character screenshots are updated.

## v1.3.1 fixes

- The Ship page **Reserves** card now contains only shield and hull. The hydrogen/quantum fuel
  rows and the afterburner reserves row were removed because they duplicate the top gauges and the
  Boost Output panel; the duplicate tank-capacity header was removed as well.
- The top thrust panel is now labeled **Boost Output** (`加力输出`) and reads telemetry
  `flight.instruments.boost.output` and `boost.reserves`. The value is not derived from speed or a
  physics model. The official protocol has no separate general main-engine thrust field, so this
  panel should not be treated as the normal throttle/main-thrust percentage shown elsewhere in the game.
- Live check at the time of the report: 287 telemetry frames over 15 seconds all reported
  `vehicle=False` and walking; every frame included location with `jurisdiction=无政府`. Blank speed,
  fuel, boost and G readings while on foot are therefore expected, not lost data. An in-vehicle
  afterburner/HUD comparison is still pending.

## v1.3.0 highlights

- **Offline i18n layer** (`i18n.py`): exact dictionary + regex templates, runtime hooks for Qt
  widgets, retranslation of open windows, window/tray/dialog titles and custom-painted text.
- **Language picker** in Settings, with theme selection kept language-independent via `userData`.
- **Voice page** defaults switch with the language; custom alert text is kept; only edited lines are saved.
- **Data-name localisation**: `display_name`, `weapon_name`, `manufacturer`, `category`,
  star-map nodes, ore names and blueprint names switch between official Chinese and English.
- **Layout fixes for English**: gauge title bubbles and reserve columns are measured from the
  translated text; annunciator captions use a smaller font; button text avoids Qt `&` mnemonics.
- Tested en → zh → en live switching, config persistence, theme/language data integrity, and
  8 + 1 page screenshots in both languages. Only the native language names in the language picker
  remain untranslated by design. See [CHANGELOG.md](CHANGELOG.md) for the detailed version history.

### Known limitations

- The official telemetry API has no scan result fields. The scan page uses an offline SCMDB
  reference and local OCR of the game screen; OCR can misread numbers or mineral names and must be
  confirmed/corrected by the user. OCR was tuned mainly against Chinese-language game panels;
  English-panel OCR is not yet verified.
- The large O₂ ring is blood oxygen (`ActorVitals.oxygen`); there is no suit-oxygen field in the
  protocol. Drug concentration is available only as a 0–3 level, not a percentage; the UI shows the
  raw level number (v1.3.9) and fills the ring by level/3. Reading the exact in-game drug percentage
  would require OCR of the character panel.
- Shield alerts require the game's hit annunciator. "Missile incoming" uses the missile annunciator;
  the protocol does not expose a separate lock-vs-incoming field. These semantics have not been fully
  re-verified in a live game session by the maintainer.
- The telemetry protocol exposes only the afterburner `VehicleThrusterBoost` output/reserves, not a
  general main-engine thrust percentage. The "Boost Output" panel is rounded and visually smoothed;
  exact in-vehicle comparison with the game HUD is still pending.
- Windows only. Some custom-painted components still use theme-independent colors.
- The overlay is fixed to the primary screen, and the game must run in Windowed or Borderless
  Fullscreen mode; exclusive fullscreen cannot be covered by a normal external topmost window.
- v1.5.0 ships only Simplified Chinese and English. More languages require a dictionary and
  language registration.

## Privacy and safety

- Reads only the local loopback telemetry service; no game memory reading, no injection, no game-file edits.
- The optional OCR helper runs locally and never uploads screenshots.
- Network access is used only for the optional official RSI status panel (public status page).
  The app does not upload player data or telemetry.
- Diagnostics exported from Settings contain logs, a sanitized configuration and environment
  information suitable for attaching to a GitHub Issue. Never post your telemetry passphrase or
  account tokens.

## Roadmap and update policy

- **v1.5.x** maintenance: overlay drag/items/layout details, multi-monitor support and English wording
  fixes; live English voice confirmation; OCR accuracy and correction workflow improvements.
- **v1.6**: more language packs after English stabilizes; broader localization of community data.
- Follows *Star Citizen* updates: refresh offline snapshots when CIG updates telemetry, star maps,
  ships or mining data. Missing protocol fields are shown as "not reported", never fabricated.
- No fixed release dates. Each release is built, installed, smoke-tested and published with version,
  changes, known limitations and SHA-256. No automatic update check is performed.

## Run/build from source

- Windows 10/11 x64, Python 3.13, dependencies in `requirements.txt`.
- `pip install -r requirements.txt`, then `python app.py`.
- Release build: `python -m PyInstaller starhelm.spec`. Build the OCR helper separately
  (`requirements-ocr.txt`, `ocr_worker.spec`); the release installer contains the prebuilt helper.
- Installer build: zip `dist\星寻者·星枢` into `installer\payload.zip`, then build
  `installer\星寻者星枢安装向导.spec` with PyInstaller.
- Language catalog: edit `assets/i18n/en.json`, or apply the reviewed terminology overrides with
  `python tools/i18n/merge_overrides.py` (offline). A full rebuild with machine translation is in
  `tools/i18n/build_catalog.py` and needs network access at build time.

## Data sources and credits

- SCMDB (<https://scmdb.net>) for mining/ore data and blueprints (with the author's written permission,
  as stated by the project author).
- Publicly exported player-community star-map data for the interactive map.
- The curved shield visuals and interpolation follow the community "星寻者" reference implementation
  (matched verbatim, including its colour interpolation and arc-scale thresholds). Per the reference's
  provenance note, that implementation was itself developed from CIG's in-game curved shield.
- Community data for ship speeds, fuel capacities and mining equipment/UEX purchase caches.
- The official game `global.ini` localization file for bilingual names.
- Special thanks to the Star Citizen community tools that inspired this project.

## License and third-party content

This is an unofficial community tool, not affiliated with or endorsed by Cloud Imperium Games.
Game names, ship images/icons and the game localization file are the property of CIG and its
affiliates. SCMDB and other community data remain subject to their respective terms.
The project's own source code and documentation are released under the MIT License (see `LICENSE`).
Third-party game assets, localization files and community data are not covered by MIT and remain
with their respective rights holders; see `THIRD_PARTY_NOTICES.md`.

See the [Chinese README](README.md) for the full technical details and the complete version history.
