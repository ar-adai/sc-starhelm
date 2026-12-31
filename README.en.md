# StarHelm (星巡者·星枢) v1.9.5

An unofficial live telemetry cockpit for *Star Citizen* on Windows. It is a pure Qt
desktop application that reads the client's local telemetry service on
`127.0.0.1:2942` (gRPC, SDK 5.0, `sc.game.telemetry.v1`).

[简体中文](README.md) · [English](README.en.md)

- **Current version:** v1.9.5 (2026-12-31) — **released**. [GitHub Release](https://github.com/ar-adai/sc-starhelm/releases/tag/v1.9.5)
- **Repository:** <https://github.com/ar-adai/sc-starhelm>
- **Downloads:** <https://github.com/ar-adai/sc-starhelm/releases>
- **Fixed in v1.9.5 (2026-12-31):** Official telemetry `heading` is the compass bearing over the planet below; in deep space (no planet) the game keeps resending the last value (observed frozen at 152.773°). Deep space is now detected via FLT_MAX altitude/radar_altitude (~3.4e38): heading/radar altitude are normalized to null, the compass shows "No heading data" with an explanatory tooltip instead of a fake frozen bearing, and resumes live heading near a planet/atmosphere. The deep-space radar-altitude readout (340,282,346,638,520,959.01 m) is fixed to —.
- **Fixed in v1.9.4 (2026-12-31):** The update-available dialog no longer shows the whole raw Markdown release page (tables, SHA-256 lists, heading syntax). It now extracts only the first few highlights from the release's change section as plain text with a length cap; the full notes remain available via "Open release page".
- **Fixed in v1.9.3 (2026-12-31):** Uninstall entry points. The registry `UninstallString`/`QuietUninstallString` now launch `星巡者·星枢.exe --uninstall` instead of invoking PowerShell from the command line; a Start Menu shortcut **卸载 星巡者·星枢** was added, and a double-clickable `卸载星巡者·星枢.cmd` is placed in the install folder (Windows opens `.ps1` files in an editor when double-clicked). The uninstall script is now `uninstall.ps1` with a top-most confirmation dialog, an error dialog, and it changes its working directory out of the install folder before removing itself. The standby "Waiting for telemetry" window is now only shown while starting up / waiting for telemetry and when the game returns to the main menu (GAME_STATE_FRONT_END); in-game frames without actor/vehicle data (character death, ship destruction, respawn loading) keep the cockpit open with missing values cleared, and data timeouts no longer return to the standby window; desktop shortcut now targets the real shell Desktop folder.
- **Fixed in v1.9.2 (2026-12-31):** System page — the game clock is now a readable local time (`YYYY-MM-DD HH:MM:SS`) instead of a raw Unix-ms timestamp, and a new Universe time row shows the in-game universe clock (year 2991); shard info now keeps only the region inferred from the `shard_id` prefix (e.g. Europe West / europe-west1-b) and no longer shows the misleading `shard 020` suffix; the Shard Name row clearly states that the game client does not send this field, and the note explains that official telemetry contains no player count (the in-game `r_displayinfo` pop./shard readout is not sent over telemetry); at the minimum window size the Systems page scrolls vertically instead of compressing cards and overlapping text, and metric values auto-shrink their font when too long; fixed the maximise button being greyed out in the cockpit because the standby window had locked its maximum size.
- **New in v1.9.1 (2026-12-30):** Maintenance release correcting the Chinese product name to **星巡者·星枢** (English name StarHelm unchanged). Window titles, installer/uninstaller, shortcuts, default install directory (`%LOCALAPPDATA%\Programs\星巡者·星枢`), i18n, README/release docs and repository file names were updated. No functional or telemetry-protocol changes since v1.9.0; the version was bumped to 1.9.1 for the rename release.
- **New in v1.9.0 (2026-12-30):** The Ship page was re-laid out so all 7 System Status rows (including Radar) fit at the minimum window size; hydrogen/quantum names and SCU readouts moved below their dials; following the user's “restore the original layout” feedback, the **instrument strip again uses the old full-width proportions (gauges 47.5% / Boost 13% / G-Force 13% / Heading 26.5%, compass at the far right and extended a little further left as requested)** instead of sitting compacted on the left. The duplicate Reserves card was removed, hull health moved to the bottom of the Ship Identification card, and **the right column stacks Ship Controls above Weapons & Countermeasures and matches the Ship Identification height**, with telemetry-synchronised lamp buttons (defaults: Door lock / Doors / Call ATC / Exterior lights / Landing gear / Scan pulse); the bottom row is back to the old three cards (alert lamps / altitude / location). Manually switching a control in-game changes the lamp; one-shot actions such as Call ATC or Scan pulse flash briefly. A new **Ship Buttons** sidebar page (between Overlay and Settings) lets the player choose which of **45** official-control candidates appear. Every action still obeys `ListTriggerableActions`, seated state and telemetry validation. Lamp semantics were cross-checked against the official `sc-stardeck-plugin` State Toggle: IFCS uses `Availability.enabled` rather than `active`, Gimbals-free lights when unlocked, and master power, light amplification plus six weapon-UI switches are included. The Character page handles contract revisions correctly and shows all protocol fields. Voice adds local Windows offline recognition, drill/live modes, 42 commands / 191 phrases and custom phrases; built-in alerts grew to **22**, and a new **“+ Add alert / spoken text”** editor lets players choose the monitored telemetry field, condition, threshold, cooldown and spoken text, then enable/pause, edit, delete or preview each rule (custom rows align with the built-in columns below: label | directly editable spoken text | preview). Pitch control, a real custom-TTS command probe, “Insert template”, Windows speech settings, voice refresh and a five-section “How do I add or switch voices?” help dialog were added. The Overlay offers **all 148 telemetry fields** (search/select visible/clear visible). Settings adds **Check for updates** with GitHub API, manifest/mirror fallback and mandatory SHA-256 verification; see [docs/updates.md](docs/updates.md). Community and official telemetry research is in [docs/research/sc-telemetry-community-2026-12-30.md](docs/research/sc-telemetry-community-2026-12-30.md). **Security warning:** the EXEs are currently unsigned, so 360/SmartScreen warnings cannot be ruled out; Windows version resources plus signing/release-gate scripts are included — see [docs/security-and-signing.md](docs/security-and-signing.md).
- **Fixed in v1.8.2 (2026-12-29, released):** Removed the sponsor entry from the Character page's **Personnel Records** card, the area the user circled. The only sponsor entry is now the persistent pink-heart **Voluntary Support** button at the bottom of the left sidebar (all pages, including offline pages). v1.8.1 wrongly kept the old v1.7.0 card entry; this release removes it completely and leaves no sponsor button on the Character page. Sponsorship remains optional — no network, payment processing or feature locking. See the v1.8.0–v1.8.2 notes below. **Same-version revision (still v1.8.2):** the Character-page drug-concentration OCR row was fully removed; drug concentration now shows only telemetry levels 0–3.
- **Fixed in v1.8.1 (local build, superseded by v1.8.2; never uploaded):** Added the persistent sidebar **Voluntary Support** entry and cleaned up a test artifact: the temporary local mock telemetry service used during v1.7.0 verification displayed `sponsor-test` / `123,456 aUEC` in the installed app's top bar; that was fabricated test data, not game telemetry. The service has been stopped and its script deleted; v1.8.0 / v1.8.1 checks used no mock telemetry and will not restore it. v1.8.1 also wrongly kept the old Personnel Records entry, which v1.8.2 removed.
- **New in v1.8.0 (local build, superseded by later versions; never uploaded):** The waiting window has three buttons — **Character / Support**, **Settings** and **All Pages** — that open pages **without any telemetry**. Live values on offline pages are placeholders (`— / Not reported`), never invented data. Once inside offline pages, a **Waiting Window** button in the top bar returns to the waiting window. When real telemetry arrives the app switches back to the live cockpit and hides that button. Character / Support opens the Character page offline; the sidebar sponsor entry opens the QR window (the old Character-page entry was removed in v1.8.2). This also fixes a stray `python` Character window that appeared from the source test harness (it was never part of the installed app); page tests now use hidden windows.
- **New in v1.7.0 (local build, superseded by v1.8.0; never uploaded):** Added a pink heart **Voluntary Support** entry at the bottom-left of the **Personnel Records** card on the Character page. Clicking it opens a modal window with the **Alipay** and **WeChat Pay** QR codes side by side and the text "支持本软件的后续开发 / 本软件是完全免费。自愿赞助，仅用于后续开发,不赞助也能体验全部功能， / 本软件完全免费". Sponsorship is entirely optional; the app does not use the network for it, does not process payments and does not lock or unlock any feature. The two QR cards are cropped from user-supplied images and bundled locally under `assets/sponsor`. See the v1.7.0 notes below.
- **Fixed in v1.6.1 (local build, superseded by later versions; never uploaded):** Re-checked telemetry semantics against the CIG SDK 5.0.0 documentation, proto files and Telemetry Viewer source. The Ship page's main **afterburner** reading is now the game HUD's boost bar value, `boost.reserves` (remaining afterburner fuel); `boost.output` (current thrust output) is the secondary readout at the bottom. The old output-primary readout showed 0% when the game HUD showed a full afterburner bar. Countermeasures now use the official `CountermeasureType` names **诱饵弹 / 噪声场 (Decoy / Noise)** and sum multiple pods per type (live Ironclad: Decoy 60, Noise 30). The Scan page now derives the operator mode only from `actor.state.operator_mode` — on foot/EVA it explicitly shows "Not reported (seated only)" instead of highlighting a fake "Mining mode" button. Flight/scan/mining/salvage mode, trigger scan, scan focus and tractor-distance buttons now use official `TriggerGameAction` actions; they are enabled only when the game lists the action in `ListTriggerableActions` and the player is seated. Drug percentage and scan-panel readings still use local OCR because the official telemetry has no such fields. See the v1.6.1 notes below.
- **New in v1.6.0 (local build, superseded by later versions; never uploaded):** The Character page can read the in-game **drug concentration** percentage from the game character panel with local OCR — press **Read drug concentration (game panel)** or enable **Auto (15 s)**. When a result is available the OCR text is shown exactly as read, with no rounding; until then the telemetry level is shown (e.g. `0 级` / `Level 0`). Percentages, heart rate and pressure on the Character page/overlay now follow the game panel's integer truncation instead of rounding. The Star Map remembers the quantum destination during idle/aligning, and during travel interpolates a moving **Me (estimated)** marker along the route from remaining distance (or ETA), with a live progress bar/percentage, remaining distance and ETA; gateway targets are paired with their jump point as the origin. OCR and the jump marker are screen/estimated data, not new telemetry fields. See the v1.6.0 notes below. **The Character-page drug-concentration OCR was removed completely in the v1.8.2 same-version revision; drug concentration now shows only the telemetry 0–3 level.**
- **Fixed in v1.5.1:** Some ship weapons still appeared in English in the Chinese UI (for example, the RSI Perseus's S8 main guns). A prebuilt offline ship-weapon catalog now resolves telemetry by current ship → mounted weapon → official localization key, and accepts 1- to 13+-digit instance suffixes, case differences, `_SCItem`, `MOX_` and `EntityClassDefinition.` prefixes. Weapons without an official Chinese entry keep their original class name; no translation is invented. See the v1.5.1 notes below.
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
Contact information: QQ group: 1136648128/oopz: 203931

| Page | Contents |
| --- | --- |
| Systems | Connection state, frame rate, client/network performance, server/shard information, official RSI Status summary, game session. First page after telemetry connects. |
| Ship | Speed gauge, hydrogen/quantum fuel, **boost reserves** (the game HUD's afterburner bar, `boost.reserves`; since v1.6.1, with `boost.output` as the secondary bottom readout), G-force, compass, system state, IFCS, ship identity, shield arcs, shield/hull reserves, weapons/countermeasures (Decoy / Noise), two-row annunciator matrix, altitude, location and jurisdiction. |
| Character | Tracked-contract summary (title, issuer, goal and note wrap to the card width; the card fills the left column above the records), personnel events fixed at the bottom-left, vitals board (health, temperature, water, food, drug concentration, plus a heartbeat ECG tile whose white waveform draws in, holds and wipes out per beat at the real heart rate) and clothing/environment (O₂ blood oxygen, radiation, temperature, breathable atmosphere, pressure, gravity), crime statistics. Since v1.6.0 percentages, heart rate and pressure use the game panel's integer truncation. The v1.8.2 same-version revision removed the Character-page drug OCR controls; drug concentration now shows only the telemetry 0–3 level. The Personnel Records card has no sponsor entry since v1.8.2; sponsorship is only in the sidebar. |
| Star Map | Interactive pan/zoom star map with three systems, search/filter, current location, and quantum destination/ETA. Automatically opens on quantum travel without locking you there. Since v1.6.0 it remembers the destination and pre-jump total distance during idle/aligning, then during travel interpolates a moving **Me (estimated)** marker and progress bar/percentage along the origin → destination route from remaining distance (or ETA); gateway targets are paired with the corresponding jump point as the origin. The marker is an estimate along the route, not continuous game coordinates. |
| Scan | Three blocks: the SCMDB offline ore theory archive when no scan panel has been read (clearly marked non-live), the official **operator mode** (`actor.state.operator_mode`, reported only while seated) plus official job actions, and the offline ore blueprint reference. Since v1.6.1 the Flight/Scan/Mining/Salvage mode, Trigger Scan, laser-type, scan-focus and tractor-distance buttons use the official `ListTriggerableActions` / `TriggerGameAction` API; they are enabled only when the game lists the action and the player is seated, and otherwise stay greyed out. Local OCR reads the in-game scan panel because official telemetry has no scan-target, composition, or focus readouts; OCR results are editable and must be confirmed. |
| Emotes | 34 emote actions triggered through the official telemetry action API. A greyed-out button means the game is not currently reporting that action. |
| Voice | 16 configurable voice alerts, SAPI or custom local TTS command, rate/volume, per-line test, and a quick Voice On/Off switch next to the top-bar connection status. |
| Overlay (v1.4.0) | Custom always-on-top telemetry overlay: choose the items, screen corner, margins, font size and opacity; it is click-through by default; since v1.5.0 a temporary drag switch lets you move it and auto-locks on release; it takes no focus, and settings are made in the main app. |
| Settings | Telemetry connection, themes/accent color, **interface language**, logs and diagnostics export. |
| Sidebar (v1.8.2) | The only sponsor entry: a persistent pink-heart **Voluntary Support** button at the bottom of the left navigation sidebar, visible on **all pages including the offline Systems page**. It opens the Alipay / WeChat Pay QR window. The Personnel Records card has no sponsor entry; sponsorship is optional, offline and never locks a feature. |
| Waiting window (v1.8.0) | The window shown while no real telemetry is available (560×410). Besides connection/passphrase checks it has **Character / Support**, **Settings** and **All Pages** buttons that open pages **without telemetry**; live values are shown as `— / Not reported` placeholders, with no fake data. A top-bar **Waiting Window** button appears only in offline pages and returns to the waiting window; real telemetry later switches back to the live cockpit and hides it. |

## Installation

1. Download the latest `StarHelm-v*-installer-win64.zip` from Releases and extract it.
2. Run `星巡者·星枢安装向导.exe` and follow the installer.
3. The default install path is `%LOCALAPPDATA%\Programs\星巡者·星枢`.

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
- Ship/weapon/manufacturer/ore/blueprint/star-map names use the official English data when available
  (weapons are resolved through the prebuilt ship-weapon catalog first, then by class name, with
  instance-suffix and case handling; missing official lines keep the original class name);
  missing English place names are backfilled from the official `global.ini` bilingual entries.
  Some player-supplied text or Chinese-only community data may remain Chinese.
- Voice alerts: the default alert templates follow the UI language; your custom lines are preserved.
  SAPI auto-selection prefers a voice matching the UI language and reselects on the next utterance
  after switching.

## Custom always-on-top overlay (v1.4.0)

- **Where:** left navigation → **Overlay**. It is disabled by default. After enabling and saving it appears only while real telemetry frames are arriving, and hides when the app returns to standby, telemetry times out, or the game returns to a menu.
- **Items (16):** character — Health, Oxygen, Food, Water, Drug concentration, Heart rate, Body temperature; vehicle — Speed, Hydrogen, Quantum, Boost Reserves, G-Force, Hull, Shield; location — Current location, Jurisdiction. The order is fixed.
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

## v1.8.0–v1.8.2 offline pages, persistent sidebar sponsor, and removal of the old Character entry

> Status: **v1.8.2** built, packaged, installed, verified and **released on GitHub** (tag `v1.8.2`) on 2026-12-29: <https://github.com/ar-adai/sc-starhelm/releases/tag/v1.8.2>. The v1.8.1, v1.8.0, v1.7.0, v1.6.1 and v1.6.0 local builds are superseded by this version and were never uploaded.

| Offline Systems page: v1.8.2 sidebar sponsor entry | Installed v1.8.2: offline Character page with no sponsor entry in Personnel Records |
| --- | --- |
| ![Sidebar sponsor entry](docs/screenshots/offline_system_sidebar_sponsor_v182.png) | ![Installed v1.8.2 Character page](docs/screenshots/offline_character_sidebar_only_v182.png) |

### v1.8.2 fix: remove the old Character-page entry

- The user circled the sponsor entry at the bottom of the Character page's **Personnel Records** card and pointed out that this was not the requested location. v1.8.1 wrongly kept that v1.7.0 entry while adding the sidebar button. v1.8.2 leaves **only the sidebar button** — the location the user originally marked at the lower-left of the sidebar.
- Code: `pages2.RecordsPanel` no longer creates a `SponsorButton`; `CharacterPage` no longer connects `records.btn_sponsor` and no longer has `_open_sponsor()`; the `SponsorButton` import was removed from `pages2.py`. The sole entry is `app.Sidebar.btn_sponsor`, above the version label.
- The QR dialog is still opened by `MainWindow._open_sponsor()` with the same text and optional-sponsorship behavior. The Character page contains no sponsor button or entry.
- `build\_test_offline_pages.py` now asserts `character.findChildren(sponsor.SponsorButton) == []`, no `records.btn_sponsor` and no `_open_sponsor`; the sidebar entry remains visible and can open the hidden `SponsorDialog`. `build\_test_sponsor.py` was rewritten as a hidden `MainWindow` test that verifies the Character page has no sponsor entry and the sole sidebar entry opens the same dialog in Chinese and English.
- Regressions actually run and passed for v1.8.2: `python -m py_compile` (all root `.py` files), `build\_test_offline_pages.py`, `build\_test_sponsor.py`, `build\_verify_i18n.py`, `_verify_ui.py`, `build\_test_character_live.py`, `build\_test_telemetry_semantics.py` and `build\_test_weapon_localization.py`. Overlay logic was unchanged.
- Installed v1.8.2 check (game not running, no mock telemetry): startup log `2026-12-29 01:30:22,181 INFO === 启动 v1.8.2 pid=24248 ===`; on the offline Character page the accessibility tree contained exactly one sponsor entry, `Cockpit.Sidebar.SponsorButton` 「自愿赞助」, plus `v1.8.2 · 非官方社区工具`; no sponsor button appeared in the Personnel Records card. The sidebar entry was still present on the offline Systems page. No fake telemetry service was used.
- Build (local v1.8.2): executable **4,029,208 B**, SHA-256 `e175b322085cec66b06710959350bcd2194c6ce44d786f4f5034879473399b6c`; dist 679 files / 394.2 MB; bundled `ocr_worker.exe` present; `ship_weapon_catalog.json` 89,062 B, SHA-256 `13b011e1795810351d18492220825749dff832a5245b3e50abce4ff79832936a`; both sponsor QR images present.
- Payload `installer\payload.zip`: 679 files / 164.6 MB, **172,608,226 B**, SHA-256 `7ab88f374e94ee48d4e49a6bd9349d94bfdbc7326b565aaf7c383454936e46de`; zip integrity check passed.
- Installer folder: 989 files / 189.7 MB; `星巡者·星枢安装向导.exe` **1,968,221 B**, SHA-256 `1f7a56776f88a978a9a380ffe5865d10f260f410ef766e34199a8d50452c9394`. Silent install `INSTALL_OK`; `DisplayVersion=1.8.2`, `EstimatedSize=403642` KB; installed folder 680 files; installed executable hash matches dist.
- Local archive `release\StarHelm-v1.8.2-installer-win64.zip`: **183,610,095 B (175.1 MB)**, SHA-256 `cdf573c8e68fb80bdd671f2d262486f469f6c64463fff90626fad462150906e0`; `release\SHA256SUMS-v1.8.2.txt` written.
- The cover install preserved the user's settings: `language=None`, `theme=极光`, `voice=False`, `overlay_enabled=False` (the user's earlier choice to turn off the overlay).

### v1.8.2 same-version revision: remove Character-page drug-concentration OCR (version stays v1.8.2)

- Per the user's choice, **the Character page's drug-concentration OCR feature was removed completely**: the **Read drug concentration (game panel)** button, the **Auto (15 s)** checkbox and the OCR status line at the top of the right column are gone. Drug concentration now shows only the official telemetry `intoxication_level` 0–3 level (for example `0 级`), with no OCR percentage.
- `pages2.py` cleanup: removed the `QGuiApplication` and `scan_reader` imports; `VitalsBoard` no longer has `_drug_ocr`, `set_drug_ocr()`, the OCR tooltip text or the percentage display branch; removed `_DRUG_OCR_ROI`, `_DRUG_PCT_RE`, `_DRUG_LABEL_RE`, `_DrugOcrBridge` and `parse_drug_ocr_result()`; `CharacterPage` no longer has `drug_ocr_changed`, the OCR row, state, bridge, timer, read/auto methods, `showEvent`/`hideEvent` or draft-language OCR retranslation. The Scan page's local OCR is unaffected.
- The version number was **not changed**: `theme.py` and `installer\setup.py` remain `1.8.2`. This is a same-version revision; installer and archive filenames are unchanged while contents and checksums were updated.
- `build\_test_character_live.py` was updated: the OCR parser and fake-capture flow were removed; it now asserts the Character page has no `btn_drug_ocr`, `chk_drug_auto`, `lb_drug_ocr`, `_read_drug_ocr`, `_drug_ocr`, `_drug_ocr_busy`, `_drug_timer` or `drug_ocr_changed`, that `VitalsBoard` has no `set_drug_ocr` and `pages2` has no `parse_drug_ocr_result`, and that the tooltip does not mention OCR; it prints `CHARACTER / VITALS / STARMAP TRACK TEST OK`. All regressions passed after the revision: root `py_compile`, offline pages, sponsor, i18n, `_verify_ui.py`, character/vitals/star map, telemetry semantics and weapon localization.
- Real-game check: with `StarCitizen.exe` running, the installed v1.8.2 (pid 24248) connected to real telemetry at about 20 fps; the Character page showed real 85% health, 59 bpm and drug level 0, with **no OCR row**. Screenshot: [character_no_ocr_live_v182.png](docs/screenshots/character_no_ocr_live_v182.png).
- Fresh captures: a hidden source window connected to real telemetry (127.0.0.1:2942) and captured nine pages at 1440×900; the actor was seated in operator mode **Scan** and the vehicle was `RSI_Perseus` (`001 - RSI 英仙座`). No user configuration was written and no mock telemetry was started.
- Tutorial video redone: the narrator is now the `zh-CN-YunxiNeural` neural voice at rate `-12%` (not the Windows-default SAPI voice), total length **8:36**; all live-demo scenes use real telemetry from this running game session; mid-video sponsor content and drug-OCR narration were removed, and only the exact sponsor sentence is kept at the very end. Local files are in `release\tutorial\` (MP4 23,045,202 B, SHA-256 `731543f07ee55f3be56780e8a83e6f6ee4f64c9001c1fcf0da2dae51f3933292`; cover SHA-256 `b08d87c3a3eee990cf15befdf628d770f4794aa9488729031c02608e3eed8d55`; subtitles SHA-256 `d42bcb1c263c34bfb66d575be6d575366e94bfd421bff0883ae16889bd4f89b9`). **Published on Bilibili:** <https://www.bilibili.com/video/BV1822czXEiR> (BV1822czXEiR, 2026-12-29 01:53:23); the old upload was deleted. See `release\tutorial\Bilibili-publish-record.md` for details.
- Rebuilt locally with the same version: executable **4,029,208 B**, SHA-256 `e175b322085cec66b06710959350bcd2194c6ce44d786f4f5034879473399b6c`; dist 679 files / 394.2 MB; catalog unchanged (SHA-256 `13b011e1795810351d18492220825749dff832a5245b3e50abce4ff79832936a`); payload **172,608,226 B** (SHA-256 `7ab88f374e94ee48d4e49a6bd9349d94bfdbc7326b565aaf7c383454936e46de`); installer **1,968,221 B** (rebuilt; SHA-256 `1f7a56776f88a978a9a380ffe5865d10f260f410ef766e34199a8d50452c9394`); silent install `INSTALL_OK`; `DisplayVersion=1.8.2`, `EstimatedSize=403642` KB; installed folder 680 files; installed executable hash matches dist; startup log `启动 v1.8.2 pid=24248`. Archive `release\StarHelm-v1.8.2-installer-win64.zip` overwritten with the revised build: **183,610,095 B**, SHA-256 `cdf573c8e68fb80bdd671f2d262486f469f6c64463fff90626fad462150906e0`; `release\SHA256SUMS-v1.8.2.txt` rewritten. User configuration was preserved. **Released on GitHub:** tag `v1.8.2`, <https://github.com/ar-adai/sc-starhelm/releases/tag/v1.8.2>; the installer archive and `SHA256SUMS-v1.8.2.txt` are attached.

### v1.8.2 same-version revision 2: fix the installer GUI crash (version stays v1.8.2)

- Symptom: the v1.8.2 installer wizard immediately raised `TclError: expected integer but got "9.5"`. `installer/setup.py` used the floating-point Tk font size `9.5`, while Tk requires integers. Earlier checks only ran `python installer\setup.py --silent` and did not cover the GUI path.
- Fix: the three `font=("Microsoft YaHei UI", 9.5)` tuples (intro label, Browse button and three checkboxes) now use integer `9`. The version remains `1.8.2`.
- Hardening: `do_install()` now extracts into a fresh `starhelm-unzip-*` directory under the system temp directory and always removes it in `finally`. Failure to delete files in the old install directory is no longer silently ignored, preventing a nested `_internal\_internal` layout.
- Verification: a hidden source-window GUI construction passed; the rebuilt wizard was actually launched, showed no TclError and completed an overwrite install through the GUI ("安装完成"); the packaged `--silent` path, run from a local Temp copy, returned `INSTALL_OK` with exit code 0, installed 680 files, matched the dist executable hash, reported `DisplayVersion=1.8.2` and `EstimatedSize=403642` KB, and preserved the user configuration. Running the packaged wizard directly from this machine's `E:\工作区` path was blocked once with `WinError 5` by the local security-software environment; the same build copied to `%TEMP%` succeeded in both GUI and silent modes. If `PermissionError`/`WinError 5` occurs, close any running old instance, allow the wizard in the security software, or move the installer to a local disk path and retry.
- Repacked under the same version `v1.8.2`: installer executable **1,968,221 B**, SHA-256 `1f7a56776f88a978a9a380ffe5865d10f260f410ef766e34199a8d50452c9394`; archive **183,610,095 B**, SHA-256 `cdf573c8e68fb80bdd671f2d262486f469f6c64463fff90626fad462150906e0`; `SHA256SUMS-v1.8.2.txt` updated; the GitHub Release assets and notes were replaced to match.

### v1.8.1 patch (historical): persistent sidebar sponsor entry

- `app.Sidebar` now owns `sponsor_clicked` and a `SponsorButton` at the bottom of the navigation column (`btn_sponsor`, pink vector heart + **Voluntary Support**, 150×34, above the version label). It is visible on **every page** — Ship, Systems, Character, Star Map, Scan, Emotes, Voice, Overlay, Settings and the offline pages opened from the waiting window.
- Clicking it emits `Sidebar.sponsor_clicked` → `MainWindow._open_sponsor()` and opens the modal `SponsorDialog` (Alipay / WeChat Pay QR codes and the free-software notice). **v1.8.1 wrongly kept the original entry at the bottom-left of the Character page's Personnel Records card; v1.8.2 removed it.**
- Sponsorship remains entirely optional: no network use, payment handling, payment verification, saved sponsorship state or feature locking.
- Button geometry: `(13,834,150,34)` at 1440×900; `(13,654,150,34)` at the minimum 1180×720, fully inside the sidebar and clear of the version label.
- English label: **Voluntary Support**; the dialog keeps **Alipay / WeChat Pay / Close**.

### v1.8.1: test-data cleanup

- The `sponsor-test` / `123,456 aUEC` values in the supplied screenshot were **not game data and not an app feature**. They came from a temporary local mock telemetry service (`build\_mock_telemetry_server.py`) started during v1.7.0 installed-app verification; it put a test user name and a fictional currency balance into telemetry frames. Using it alongside the installed app was a test-method mistake that disturbed the user, and we apologize.
- The service has been **stopped**, the script has been **deleted**, port 2942 is confirmed not listening and no `sponsor-test` remains in the configuration or logs. v1.8.0 / v1.8.1 installed-app checks used only the waiting window and telemetry-free offline pages, with **no mock telemetry injected**. We will not inject test data into the installed app again: use real game telemetry, or source-mode offline tests that never show on the desktop.
- Source page tests set `Qt.WA_DontShowOnScreen` before `show()`, and the sponsor-dialog test uses a hidden subclass, so no `python` test window appears on the desktop.

### v1.8.1 verification and build

- `build\_test_offline_pages.py` was extended and passes:
  - on the offline Systems page, `w.cockpit.sidebar.btn_sponsor` is visible, has a non-null icon and the text 「自愿赞助」; a `QTest` click opens `SponsorDialog` (hidden test subclass), which opens and closes successfully;
  - geometry is `(13,834,150,34)` at 1440×900 and `(13,654,150,34)` at 1180×720, fully inside the sidebar; English label is `Voluntary Support`; output `OFFLINE PAGES TEST OK`.
- Regressions actually run and passed for v1.8.1: `python -m py_compile` (all root `.py` files), `build\_test_offline_pages.py`, `build\_test_sponsor.py`, `build\_verify_i18n.py`, `_verify_ui.py`, `build\_test_character_live.py`, `build\_test_telemetry_semantics.py` and `build\_test_weapon_localization.py`. Overlay logic was not changed in this patch; its v1.8.0 regression had passed.
- Installed v1.8.1 check (game not running, **no mock telemetry**): startup log `2026-12-29 00:44:17,288 INFO === 启动 v1.8.1 pid=24148 ===`; the waiting window showed v1.8.1 and the three offline-page buttons; on the offline Systems page the accessibility tree contained `Cockpit.Sidebar.SponsorButton` 「自愿赞助」, `v1.8.1 · 非官方社区工具` and the top-bar 「等待窗口」; clicking the sidebar entry opened 「自愿赞助 · 星巡者·星枢」, with both Alipay/WeChat Pay QR images and all text verified; Close returned to the offline page; finally the top-bar button returned the app to the waiting window. No mock telemetry service was started.
- Build (local v1.8.1): executable **4,037,902 B**, SHA-256 `450fea83a030af12211f09e5bde1a12f910e5182f355f4e826f860e86a67e3c4`; dist 679 files / 394.2 MB; bundled `ocr_worker.exe` present; `ship_weapon_catalog.json` 89,062 B, SHA-256 `13b011e1795810351d18492220825749dff832a5245b3e50abce4ff79832936a`; both sponsor QR images present.
- Payload `installer\payload.zip`: 679 files / 164.6 MB, **172,616,219 B**, SHA-256 `e3db64485e57d38ecd1d820b40c077dfa5abe92d9b9d05b3d9e83cc93d41ad3d`; zip integrity check passed.
- Installer folder: 989 files / 189.7 MB; `星巡者·星枢安装向导.exe` **1,968,229 B**, SHA-256 `c57d109c020d6ca9c5622a5c69a05f1e7ec210a58f0f3653a426b46a5732ba78`. Silent install `INSTALL_OK`; `DisplayVersion=1.8.1`, `EstimatedSize=403651` KB; installed folder 680 files; installed executable hash matches dist.
- Local archive `release\StarHelm-v1.8.1-installer-win64.zip`: **183,619,092 B (175.1 MB)**, SHA-256 `77b73c092d6887544480e650e0be857ccb9fc885fc81a565ce22f8390e1cfc91`; `release\SHA256SUMS-v1.8.1.txt` written.
- The cover install preserved the user's settings: `language=None`, `theme=极光`, `voice=False`, `overlay_enabled=False` (the user's earlier choice to turn off the overlay).

### v1.8.0 feature: offline pages from the waiting window

- The waiting window grew from 560×360 to 560×410 (outer window about 562×442) and adds **Character / Support**, **Settings** and **All Pages** buttons under a “No telemetry needed — open a page directly:” heading.
  - **Character / Support** opens the Character page offline; the sponsor entry is at the bottom of the left sidebar (since v1.8.2 there is no entry in the Personnel Records card).
  - **Settings** opens the Settings page offline (connection, theme, language, logs/diagnostics).
  - **All Pages** enters the full cockpit shell (Systems page by default); every sidebar page can be opened, including offline scan archives and the Star Map. Emote and Scan action buttons are unavailable while no live action list exists.
- These buttons do **not** require the telemetry service. Entering offline pages clears the last frame, frame-rate history and overlay, then refreshes pages with empty data. All live values show `— / Not reported`; no stale frame, simulated data or invented value is displayed.
- In offline-page mode only, the top bar shows a **Waiting Window** button (`等待窗口` / `Waiting Window`); clicking it returns to the waiting window. When real telemetry later arrives, the app switches back to the live cockpit (Systems page), hides that button and shows telemetry normally, with no restart. Offline mode is not persisted.
- English labels: **Character / Support**, **Settings**, **All Pages**, **Waiting Window**.

### About the stray `python` Character window

- It was **not** an installed-app feature or a second application window. It was the Python source-test process (`build\_test_*.py`) calling `CharacterPage.show()`, which produced a separate test window titled `python` with no sidebar. It used the same page code, so the sponsor entry appeared there too.
- The tests now set `Qt.WA_DontShowOnScreen` before showing page windows, and the sponsor-dialog test uses a hidden test subclass; assertions are unchanged. No leftover python window or process remains. The installed app opens only its main window, and a modal sponsor window when the entry is clicked.

### v1.8.0 verification (historical)

- New `build\_test_offline_pages.py` (hidden source-mode page test):
  - waiting window 560×410, three buttons present/visible; clicking Character / Support switches the stack to the cockpit, the Character page's `records.btn_sponsor` is visible, `_last_frame is None`, `_data_live=False`, the top-bar Waiting Window button is visible and the title contains 「离线页面（等待遥测）」;
  - clicking the top-bar button returns to 560×410 waiting window; Settings opens offline; All Pages opens Systems with every sidebar button visible;
  - English labels are `Character / Support`, `Settings`, `All Pages` and `Waiting Window`;
  - output `OFFLINE PAGES TEST OK`.
- Installed v1.8.0 with the game exited (no telemetry at all): startup log `2026-12-29 00:37:43,472 INFO === 启动 v1.8.0 pid=24852 ===`; waiting window showed v1.8.0 and the three buttons; Character / Support opened the offline Character page (top-bar Waiting Window, all live values placeholders, Volunteer Support entry usable); Volunteer Support opened the QR window; after Close, the top-bar Waiting Window returned; Settings opened offline Settings; finally returned to the waiting window. No game or mock telemetry was used.
- Other regressions: `python -m py_compile`, `_verify_ui.py`, `build\_verify_i18n.py`, `build\_test_character_live.py`, `build\_test_telemetry_semantics.py`, `build\_test_sponsor.py`, `build\_test_overlay.py`, `build\_test_overlay_integration.py`, `build\_test_weapon_localization.py` all pass. Page-class source tests no longer pop up on the desktop.
- Build (local v1.8.0): executable **4,037,384 B**, SHA-256 `f6c62d0fd1e5cf100e6fcd0d65ae563d58d4754d53b349601ef3834879f928dc`; dist 679 files / 394.2 MB; `ship_weapon_catalog.json` 89,062 B, SHA-256 `13b011e1795810351d18492220825749dff832a5245b3e50abce4ff79832936a`; payload **172,616,552 B**, SHA-256 `64a0e279c3ae65dba11d0c3cea15182dddd73ef37e005b2ffb7b25eb3506ebb7`; installer **1,968,229 B**, SHA-256 `d920db77a2172623f032aa3d45148630bad4181c3ec64d07efa9134943e0c228`, build folder 989 files / 189.7 MB; silent install `INSTALL_OK`, `DisplayVersion=1.8.0`, `EstimatedSize=403650` KB; installed folder 680 files; installed executable hash matches dist; both sponsor QR assets remain under `_internal\assets\sponsor`.
- Local archive `StarHelm-v1.8.0-installer-win64.zip`: **183,619,609 B (175.1 MB)**, SHA-256 `109cb44272b1e4ea4c1646e8ebe92d0d02db79565b011320ac982c3bd29076d2`; `release\SHA256SUMS-v1.8.0.txt` written.
- Cover installation did not reset the user's settings; `overlay_enabled=False` remains the user's earlier choice to turn off the overlay. The app is left on the waiting window; the game is not running.

### Limits (v1.8.0–v1.8.2)

- There is only one sponsor entry, at the bottom of the sidebar. It only displays local QR images. There is no dynamic amount, order state, payment verification or saved sponsorship state; sponsorship is optional and never affects a feature.
- Offline pages provide the interface, offline archives, Settings and the sponsor entry only. Live readings are placeholders; emote and Scan-action buttons are unavailable because there is no live game action list. No telemetry is connected or fabricated. When real telemetry arrives the app switches to the live cockpit (Systems) and does not preserve the offline page position.
- The waiting window is now about 562×442; double-clicking empty waiting-window space still triggers reconnect.
- `WA_DontShowOnScreen` is used only by the source tests; it does not affect the installed app's normal waiting window, cockpit or sponsor dialog.
- Not yet uploaded; the latest published GitHub release is v1.8.2. Local archives, checksums and hashes remain under `release\`.

## v1.7.0 voluntary sponsorship entry and QR window

> Status: local v1.7.0 build, installed and verified on 2026-12-29; **superseded by later versions** (currently v1.8.2) and never uploaded to GitHub. The latest published GitHub release is v1.8.2.

| Character page: heart entry at the bottom of Personnel Records | Sponsor window: Alipay / WeChat Pay QR codes |
| --- | --- |
| ![Character page support entry](docs/screenshots/character_sponsor_zh.png) | ![Voluntary Support window](docs/screenshots/sponsor_dialog_zh.png) |

### Feature and placement

- Added a pink vector heart + **Voluntary Support** entry at the **bottom-left of the Personnel Records card on the Character page** (the location marked by the blue box in the supplied screenshot). No other page or existing feature changes.
- Clicking it opens a modal window with a heart and **Voluntary Support**, plus the user-specified text:
  - `支持本软件的后续开发`
  - `本软件是完全免费。自愿赞助，仅用于后续开发,不赞助也能体验全部功能，`
  - `本软件完全免费`
- Two payment QR cards are shown side by side: **Alipay** (blue heading) and **WeChat Pay** (green heading). The cards are `assets/sponsor/alipay_qr.png` and `assets/sponsor/wechat_qr.png`, cropped from the user-supplied payment images and preserving the QR code, avatar/logo and payee name.
- Sponsorship is entirely voluntary: **no network access, no payment processing, no verification of payment, no stored sponsorship state, and no feature is locked or unlocked**. The QR codes are local static images; the window only displays them.
- English UI labels: **Voluntary Support**, **Alipay**, **WeChat Pay**, **Close**, with an English translation of the notice. Text inside the original QR images (brand, payee, note) remains as supplied.
- Window size: 720×577 (Chinese) / 720×592 (English), sized to content; Esc or Close dismisses it.

### Verification

- New offline `build\_test_sponsor.py`: checks both QR assets exist and load; the Character-page button has the pink heart icon and 「自愿赞助」 text at page position `(32,813)`, size `150×34`, inside the bottom-left of the Personnel Records card; QTest clicks it and opens `SponsorDialog`, asserts the title, all three notice lines, Alipay/WeChat labels, two QR pixmaps plus the heart icon, and the English translation; saves `character_sponsor_zh.png`, `sponsor_dialog_zh.png`, `character_sponsor_en.png`, `sponsor_dialog_en.png`. Output: `SPONSOR DIALOG TEST OK`.
- Installed v1.7.0 (including a cleaned-up test-data incident): startup log `2026-12-29 00:27:12,407 INFO === 启动 v1.7.0 pid=15456 ===`; sidebar `v1.7.0 · 非官方社区工具`; installed folder 680 files; both `_internal\assets\sponsor\alipay_qr.png` and `wechat_qr.png` present. The game had exited, so a temporary local mock telemetry service was started to let the installed app enter the Character page. It displayed fabricated values `sponsor-test` / `123,456 aUEC` — **not game telemetry or product data** — in the user's actual installed app. That test method was wrong and caused confusion; we apologize. The service has been stopped, its script deleted, and port 2942 is not listening; v1.8.0 / v1.8.1 no longer use mock telemetry. During that verification, clicking **自愿赞助** opened the `自愿赞助·星巡者·星枢` window; the accessibility tree showed both 「支付宝收款码」/「微信支付收款码」 image elements and all Chinese text; Close dismissed it. After stopping the mock service the app returned to the waiting window. Installed-window screenshot: [sponsor_dialog_live_v170.png](docs/screenshots/sponsor_dialog_live_v170.png).
- Other regressions: `python -m py_compile` (all root `.py`), `_verify_ui.py`, `build\_verify_i18n.py`, `build\_test_character_live.py`, `build\_test_telemetry_semantics.py`, `build\_test_overlay.py`, `build\_test_overlay_integration.py`, `build\_test_weapon_localization.py` all pass.
- Build (local v1.7.0): executable **4,034,633 B**, SHA-256 `8ba1c04cb1596b215f889f3f27984f914d0a2de1c06ee0198499dcc2f51df212`; dist 679 files / 394.2 MB; catalog 89,062 B, SHA-256 `13b011e1795810351d18492220825749dff832a5245b3e50abce4ff79832936a`; payload **172,614,088 B**, SHA-256 `d5addcdf6cc660ee1494629d9aafc551f70f72fdef088fbdee160c09977b50b3`; installer **1,968,229 B**, SHA-256 `356de03ccba5d2a3e499b5314da6505f009f4bbc976ef63a91e92950fa0669c9`, build folder 989 files / 189.7 MB; silent install `INSTALL_OK`, `DisplayVersion=1.7.0`, `EstimatedSize=403647` KB; installed executable hash matches dist.
- Local archive `StarHelm-v1.7.0-installer-win64.zip`: **183,616,543 B (175.1 MB)**, SHA-256 `d5dc961a417e586bd629996bfa4e2c9f3a777f0367102512dac52c1826c3e274`; `release\SHA256SUMS-v1.7.0.txt` written.
- Cover installation did not reset user settings. The current `%LOCALAPPDATA%\StarHelm\config.json` has `language=None`, `theme=极光`, `voice=False`, `overlay_enabled=False` (already turned off by the user before this build), `overlay_corner=bottom_left`, `overlay_margin_x=4`, `overlay_margin_y=426`, `overlay_items=[speed, hydrogen, quantum, hull, shield, location]`; this version left that state untouched.

### Limits

- In v1.7.0 the sponsorship entry was only on the Character page. Since v1.8.2 the only entry is the persistent sidebar button; the old Character-page card entry has been removed.
- The QR codes are static images: no dynamic amount, order status or payment verification. The app does not process payment data and does not require sponsorship to use any feature. To replace the codes, replace the two files under `assets\sponsor` and rebuild.
- English translation covers the interface text only; Chinese brand/payee/note text inside the supplied images is unchanged.
- Not yet uploaded; the latest published GitHub release is v1.8.2. Local archives, checksums and hashes remain under `release\`.

## v1.6.1 official telemetry and game-action fixes

> Status: local v1.6.1 build, installed and verified on 2026-12-29; **superseded by later versions** (currently v1.8.2) and never uploaded to GitHub. The latest published GitHub release is v1.8.2.

| Installed v1.6.1 Ship page (live telemetry) | Installed v1.6.1 Scan page (live telemetry) |
| --- | --- |
| ![Installed Ship page](docs/screenshots/starhelm_ship_live_v161.png) | ![Installed Scan page](docs/screenshots/starhelm_scan_live_v161.png) |
| Game HUD: afterburner 100% (same frame: telemetry `reserves=100.0`, `output=0.0`) | Game MFD: 诱饵弹 60 / 噪声场 30 (same frame telemetry matches) |
| ![Game afterburner HUD](docs/screenshots/game_hud_boost_live.png) | ![Game countermeasure HUD](docs/screenshots/game_hud_countermeasures_live.png) |

### Official references checked (2026-12-29)

- [CIG Telemetry API 5.0.0](https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/telemetry/): `TelemetryStream` runs at **20 fps by default** (`stream.interval.ms=50`); `ListTriggerableActions` and `TriggerGameAction` trigger game actions. Actions require **Game Telemetry Actions**, are rate-limited, and accept `hold_ms` up to 10 s only for actions marked holdable.
- [sc.game.telemetry.v1 API reference](https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/api/sc-game-telemetry-v1/) and the local official proto: `VehicleThrusterBoost` has `engaged`, `output` (current thrust output 0–1), `reserves` (remaining afterburner fuel 0–1) and `critical`; `Countermeasures.CountermeasureType` is `DECOY=1` / `NOISE=2`; `ActorVitals` contains only health/oxygen/hunger/thirst/body_temperature/heart_rate/gravity/pressure/`intoxication_level` (0–3); `ActorState.operator_mode` is optional and **reported only while seated**.
- [cig-oss/starcitizen-sdk](https://github.com/cig-oss/starcitizen-sdk) (CIG's official SDK / Telemetry Viewer): `tools/telemetry-viewer/src/dashboard/modules/vehicle-boost.ts` displays `OUTPUT` (`boost.output`) and `RESERVES` (`boost.reserves`) separately; `crates/sc-field-catalog/fields.toml` labels `reserves` as `BOOST / Boost Reserves` and `output` as `BST OUT / Boost Output`; `extract.rs` sums `CountermeasureAmount(DECOY/NOISE)` over every pod; `types.rs` maps the enum to `Decoy` / `Noise`.
- Live check: the game was in the pilot seat of a `DRAK Ironclad` streaming at 20 fps; `ListTriggerableActions` returned 191 official actions and all 10 used by the Scan page were present. The game HUD showed 「加力 100%」 while telemetry reported `reserves=100.0`, `output=0.0`, `engaged=false`; reserves later changed to 95.4 and the installed app's main reading followed to 95.4%. The game MFD showed 「诱饵弹 60 / 噪声场 30」, matching the telemetry.

### Changes

- **Afterburner (Ship page + overlay):** `widgets.ThrustPanel` now uses `reserves` as its primary reading and bar (the game HUD's afterburner/boost bar), with 1 decimal and no smoothing so it tracks the 20 Hz telemetry; `output` is the secondary bottom readout. English labels follow the official Viewer (`BOOST` / `OUTPUT`). `core.normalize` now keeps `output_raw` / `reserves_raw` (raw 0–1). The overlay's `boost` item is now **Boost Reserves** and shows `reserves` (red when critical, gold when engaged). The old output-primary display showed 0% when the game HUD showed a full afterburner bar; fixed.
- **Countermeasures:** `core.ENUM["countermeasure"]` now maps `DECOY → 诱饵弹` and `NOISE → 噪声场` (official Chinese names `hud_countermeasure_decoy` / `hud_countermeasure_smokescreen` in `global.ini`). New `core.countermeasure_totals()` sums the `amount` of multiple pods per type, matching the official `CountermeasureAmount` extractors. The Ship page is titled **Weapons and Countermeasures**, its row is **Countermeasures**, and it shows `诱饵弹 60 · 噪声场 30`. The invented old terms 热焰诱饵/箔条干扰 and Flares/Chaff were removed from code and the English catalog.
- **Scan page operator mode:** `core.normalize` adds `operator_mode_present` / `operator_mode_code`. The Scan page, Character page and legacy ship summary display a mode only when telemetry reports it; on foot/EVA (field absent) they explicitly show **「未上报（仅就座时）」** / **Not reported (seated only)**. A mode button is highlighted only when `operator_mode` actually equals that mode; the old gold-tinted “Mining mode” button no longer looks active by default.
- **Official Scan-page actions:** the 10 static fake “operation buttons” were removed. The page now offers official actions: `v_set_flight_mode` (Flight Mode), `v_set_scan_mode` (Scan mode), `v_scanning_trigger_scan` (Trigger Scan), `v_set_mining_mode` (Mining mode), `v_toggle_mining_laser_type` (Laser Type), `v_set_salvage_mode` (Salvage mode), `v_inc_scan_focus_level` / `v_dec_scan_focus_level` (Scan Focus +/-), and `tractor_beam_vehicle_increase_distance` / `tractor_beam_vehicle_decrease_distance` (Tractor Distance +/-). `ListTriggerableActions` is delivered to both the Emotes page and the Scan page; a button is enabled only when the game lists that action and a `vehicle` frame is present (seated). Clicks call `TriggerGameAction` with `hold_ms=0`, and the official status receipt is shown (Sent / Rate-limited / Not supported / Not available now, etc.). The stale action list is cleared on reconnect.
- **OCR boundary:** `ActorVitals` has no drug percentage and telemetry has no scan-target, composition or scan-focus readings. Scan-panel readings remain local OCR (clearly labelled, requiring human confirmation). The Character-page drug OCR was removed in the v1.8.2 same-version revision; drug concentration now shows only the telemetry 0–3 level. The afterburner, countermeasures, operator mode and events are telemetry with no OCR. When no scan panel has been read, the left card is titled **Ore Archive** and marked as offline SCMDB reference; after OCR it becomes **Scan Result**. With no events the last-event row says **No events yet**, not “no scan target detected”.
- **English catalog:** `assets/i18n/en.json` and the overrides in `tools/i18n/build_catalog.py` were updated: 诱饵弹→Decoy, 噪声场→Noise, 对抗措施→Countermeasures, 加力余量→Boost Reserves, 加力→Afterburner; new Scan-page button, banner, note and receipt strings are translated. Old Flares/Chaff keys were removed.

### Verification

- New offline regression `build\_test_telemetry_semantics.py` (does not trigger real game actions):
  - Synthetic official proto `TelemetryStreamResponse` with `output=0.625 / reserves=0.8875`: raw fields correct, percentages 62.5 / 88.7. Countermeasures `DECOY(12)+NOISE(7)+DECOY(5)+UNSPECIFIED(99)` become 诱饵弹 17, 噪声场 7, 未知 99 (proves per-type summing). `operator_mode=MINING` becomes 采矿 with `present=True, code=7`. Without `operator_mode`, `present=False` and the field displays `—`; no vehicle/weapons.
  - `ThrustPanel`: `reserves=100.0 / output=0.0` captures `100.0`, `加力未启用`, `加力输出 0.0%`; `reserves=88.8 / output=62.5` captures `88.8`, `加力启用`, `加力输出 62.5%`; `reserves=3.2 / critical=True` captures `加力临界`; English captures `BOOST` / `OFF` / `OUTPUT 100.0%`. `ShipPage.update_frame` asserts `g_thrust._reserves=88.8` and `_output=62.5`.
  - `ScanPage`: on-foot frame → 「当前操作模式：未上报（仅就座时）」, no mode highlighted, all 10 actions disabled; seated Flight → only Flight Mode highlighted and 10/10 usable; clicks emit only `v_set_mining_mode` / `v_scanning_trigger_scan` signals (no real game call in tests); Mining is highlighted only when telemetry says Mining; absent mode clears all highlights; receipt shows 「采矿模式：已发送」; English labels/dynamic status contain no Chinese.
  - Output: `TELEMETRY SEMANTICS / SCAN ACTIONS TEST OK`.
- Other regressions: `python -m py_compile` (all root `.py`), `_verify_ui.py` (Chinese/English 9 pages + standby in the 深青 theme), `build\_verify_i18n.py`, `build\_test_overlay.py`, `build\_test_overlay_integration.py`, `build\_test_weapon_localization.py`, `build\_test_character_live.py` all pass.
- Installed v1.6.1 live: `v1.6.1 · 非官方社区工具`; startup log `2026-12-29 00:03:23,824 INFO === 启动 v1.6.1 pid=22028 ===`; telemetry at 20 fps; Ship page actually showed 「加力余量 95.4% / 加力未启用 / 加力输出 0.0%」 and 「对抗措施 诱饵弹 60 · 噪声场 30」; Scan page showed 「当前操作模式：量子导航」 and 「官方动作列表：已加载 191 项；本页可用 10/10 项」. The accessibility tree confirms all 10 official action buttons; the app window was restored to `1312×875 @ (-1669,107)` on the secondary screen without closing the game.
- User configuration preserved: `language=None` (system Chinese), `theme=极光`, `voice=False`, `overlay_enabled=True`, `overlay_corner=bottom_left`, `overlay_margin_x=4`, `overlay_margin_y=426`, `overlay_items=[speed, hydrogen, quantum, hull, shield, location]`; the visible `StarHelm Overlay` window remains at `(4,443,200,211)` with style `0x80800a8` (topmost/layered/click-through).
- Build (local v1.6.1): executable **4,028,131 B**, SHA-256 `18a170b61348732b9adf1795b45816edb19493209514f9e65c17d9713fa9a094`; dist 677 files / 393.9 MB; `ship_weapon_catalog.json` 89,062 B, SHA-256 `13b011e1795810351d18492220825749dff832a5245b3e50abce4ff79832936a`; payload **172,289,999 B**, SHA-256 `e740e9a9728530c611bf803a4ea69d160a85c0177122c6729b9d4967180338bc`; installer **1,968,229 B**, SHA-256 `00a602da483aefccfb0fd77b0b9d8487c16e6de2beab5a5fec7eed729abda032`, build folder 989 files / 189.4 MB; silent install `INSTALL_OK`, `DisplayVersion=1.6.1`, `EstimatedSize=403327` KB, installed folder 678 files, installed executable matches dist.
- Local archive `StarHelm-v1.6.1-installer-win64.zip`: **183,293,362 B (174.8 MB)**, SHA-256 `65f465368b18fa1e557451e350eb4772a92b2bc0ec310b5396b10a1aac056448`; `release\SHA256SUMS-v1.6.1.txt` written.

### Limits

- The live comparison covered the not-engaged state: the game HUD's 「加力 100%」 versus telemetry `reserves=100.0 / output=0.0` directly disproved the old output-primary reading; telemetry later showed `reserves=95.4`. Held afterburner (`engaged`), reserve drain and `critical` auto-disengage were not compared frame by frame against the game HUD; field semantics follow the official proto/API and Telemetry Viewer and still need a held-afterburner live check.
- Afterburner, countermeasures, operator mode, location and events come from telemetry; only scan-panel readings use local OCR because official telemetry has no such fields. Drug concentration shows the telemetry level only. OCR limits (1920×1080 panel, game on primary screen, visible character panel, possible misreads requiring manual confirmation) still apply.
- Official Scan-page actions require **Game Telemetry Actions**; buttons are disabled when the action list has not loaded, the action is not listed, or the player is not seated. The game may reject an action in its current state (cutscene/menu/quantum); the receipt shows Not available now. All buttons currently use a tap (`hold_ms=0`); hold/charged actions such as a charged `v_invoke_ping` are not implemented. Original buttons with no official action (modifier / tractor-beam toggle) are no longer faked.
- `operator_mode` is reported only while seated; showing 「未上报（仅就座时）」 on foot/EVA does not mean any job mode is selected. `_verify_ui.py`/`_verify_i18n.py` use saved non-live sample frames; the installed app was verified separately against live telemetry in this round.
- Live observation: during quantum travel the game's right MFD showed 「扫描已就绪」 while `actor.state.operator_mode` reported `量子导航` (Quantum Navigation). The MFD's scanner-station readiness is not the `operator_mode` field; the app follows the official telemetry field rather than replacing it with MFD wording.
- Not yet uploaded to GitHub; the latest published release is v1.8.2. All local archives, hashes and checksum files remain under `release\`.

## v1.6.0 character-panel drug OCR and live quantum-jump tracking (OCR removed in the v1.8.2 revision)

> Status: local v1.6.0 build, installed and verified on 2026-12-28; **superseded by later versions** and never uploaded to GitHub. The latest published GitHub release is v1.8.2.

> Note: this section records the v1.6.0 feature set. **The Character-page drug-concentration OCR was removed completely in the v1.8.2 same-version revision**; drug concentration now shows only the official telemetry 0–3 level. The OCR text below is historical.

### Character page: drug concentration from the game panel (local OCR)

- Official telemetry `ActorVitals.intoxication_level` is only a 0–3 level, with no percentage. v1.6.0 adds a row at the top of the Character page's right column:
  - **Read drug concentration (game panel)** — immediately grabs the drug area of the character panel from the primary screen and runs local OCR;
  - **Auto (15 s)** — unchecked by default; when checked it reads once every 15 seconds while the Character page is visible;
  - a status label: when unread, `药物浓度 OCR：未读取（遥测只有 0–3 等级）`; after success, `药物浓度 OCR：9%（HH:MM:SS）`.
- Flow: `QGuiApplication.primaryScreen().grabWindow(0)` captures the primary screen → crop the fixed relative region (about (1120,470)–(1320,680) at 1920×1080) → save to `%LOCALAPPDATA%\StarHelm\ocr_cache` → call the bundled `ocr_worker` (RapidOCR, local/offline) on a background thread → parse and delete the temporary image.
- `parse_drug_ocr_result` first finds a label containing 药 / 浓 / drug / concen, then accepts only a `%` number **below** that label. The 100% from the adjacent tile above is ignored; a result with the percentage above the label, no label, or only 100% returns empty. A tight crop (1140,620,1280,680) misreads 9% as 996, so a wider crop that includes the label and context is used.
- With an OCR result, the value shows the OCR text exactly (e.g. `9%`), with no rounding, and the ring is filled by `pct/100`. Without a result it falls back to the telemetry level (`0 级` / `Level 0`) and fills the ring by level/3. No percentage is invented.
- Limits: this is screen OCR, not telemetry. It requires the character panel to be visible, the game on the primary screen (the app normally runs on the secondary screen) and the 1920×1080 reference panel layout. A failed read reports unread/failed rather than inventing a value. **The overlay's Drug concentration item still shows only the telemetry level**; OCR percentages are not connected to it yet.

### Character page/overlay: game-panel integer truncation

- Telemetry normalization now keeps raw fields `actor.vitals.heart_rate_raw` and `actor.vitals.pressure_raw` (the existing `heart_rate`/`pressure` remain for compatibility); the existing `body_temperature_raw` is still used.
- Character page: health/oxygen/food/water use `core.gauge_floor()` (`int(current*100/max)`); heart rate uses `heart_rate_raw` then `int()` (60.657 → 60 bpm); pressure uses `core.pressure_hpa(pressure_raw)` (`pressure_raw × 1013`, truncated: 0.99996 atm → 1012 HPA, 1.0 → 1013 HPA); body/external temperature remain truncated. No `:.0f` or `round` rounding.
- Overlay: `_pct_int` is now `int(float(pct))`; health/oxygen/food/water text uses `core.gauge_floor` (colors still compare `_gauge_pct`); heart rate uses `heart_rate_raw` truncated; drug falls back to `N 级` / `Level N`.
- Heart rate can vary from beat to beat, so the app and a game-panel screenshot taken at another instant may differ by 1; compare against simultaneous raw telemetry.

### Star Map: live quantum-jump position (estimate)

- State codes: 1 off, 2 idle, 3 aligning, 4 traveling, 5 cooldown (`quantum_travel.state_code`; falls back to the Chinese state names when absent).
- Before travel: during idle/aligning (and any non-traveling frame) remember `destination` / `destination_id` whenever present; in state 2/3 record the pre-jump total distance when distance>0 (`_qt_pre_total_m`) and pre-jump ETA when eta>0 (`_qt_pre_eta`). In a real community capture the destination is already present during ALIGNING while distance is 0; remaining distance first appears during TRAVELING.
- Origin: prefer the last known telemetry location (frozen before the first traveling frame). If the target is a gateway (Gateway / Jump Point / 星门), pair it by shared `code` with the corresponding jump point or gateway station (e.g. `rs_ext_stan-magnus_jp1` Nyx Gateway ↔ `jumppoint_stanton_magnus` Stanton–Nyx jump point).
- Progress: during travel `progress = clamp(1 − distance/total)`. The total prefers the pre-jump distance; otherwise the first traveling frame's remaining distance is used as the baseline and the detail is marked `(since tracking)` / 「（自本次跟踪）」. If distance is missing, an ETA ratio is used; if neither is available, `progress=None` and no estimate is drawn.
- Display: a cyan moving marker with the label `Me (estimated)` / 「我（估算）」 is interpolated along the origin→destination route; a progress bar and percentage appear at the top-left; the route pill shows origin → destination; the detail line shows `Quantum travel: origin → destination    Progress 26.1% · … km remaining · ETA … s`. During travel the long node names and the normal Me marker are hidden to avoid overlap.
- End/off: leaving the traveling state clears origin/dest/total/progress; with `_follow` enabled the map fits again. State 1 (off) also clears the remembered destination and pre-jump distance.
- No estimate marker is drawn when not traveling or when origin/destination/total/remaining distance is unavailable. Cross-system or unrecorded nodes show progress text only (the canvas draws the route line only when both ends are in the same system). The marker is a progress estimate interpolated from scalar telemetry distance/time, **not continuous game coordinates**; star-map data still comes from `assets/starmap_community.json`.
- This live jump: the app had been started with the older version, so the destination was not captured during idle/aligning, `destination` was empty during travel, and the jump has ended (it cannot be re-tested). The in-game target was Nyx Gateway, origin the Stanton–Magnus jump point, total 18.41 Gm. The new build is designed to remember the destination before travel (the app is running now); the **next jump** can be observed live.

### Verification

- New offline regression `build\_test_character_live.py`:
  - Character page with a synthetic frame (health=100 / oxygen=1.0 / hunger=97.86 / thirst=96.79 / body_temp=36.5 / heart_rate_raw=60.657 / pressure_raw=0.99996) captures `100%`, `97%`, `96%`, `60 次/分钟`, `36 摄氏度`, `20 摄氏度`, `1012 HPA`; the unread drug item shows `0 级`.
  - Full OCR flow: the user-supplied 1920×1080 in-game character-panel screenshot showing 9% stands in for the primary-screen capture → crop → local OCR → parse → the Character page shows `9%` instead of `0 级` and the status line shows 9%. The parser also rejects results with only 100%, the percentage above the label, or no label.
  - Star Map synthetic/real timing: aligning (distance=0, destination Nyx Gateway, id `rs_ext_stan-magnus_jp1`) remembers the destination; traveling distance=18.41e9→13.6e9 gives paired origin/destination, progress 26.1%, detail with `进度 26.1%`, and a drawn `我（估算）`; the next frame distance=8.173047e9 gives 55.6%; after travel active=false, origin/destination are cleared and the detail no longer starts with `量子跃迁中`; when the total comes from the first traveling frame the detail is marked `（自本次跟踪）`.
  - Output: `CHARACTER / DRUG OCR / STARMAP TRACK TEST OK`.
- Other regressions: `python -m py_compile` (all root `.py`), `_verify_ui.py` (Chinese/English 9 pages + standby in the 深青 theme, screenshots in `E:\工作区\sc-ui-preview`), `build\_verify_i18n.py`, `build\_test_overlay.py`, `build\_test_overlay_integration.py`, `build\_test_weapon_localization.py` all pass. (`build\_test_overlay_integration.py` once failed an end-of-drag-switch assertion on a standalone run; a rerun and all later full runs passed, unrelated to the changes here.)
- Layout: Character page at 1312×875 and 1180×700 minimum, in Chinese and English, fits without the OCR row squeezing the panel; the 9% ring/status are correct (`build\character_drug_ocr_zh.png`, `character_zh_min.png`, `character_en_normal.png`, `character_en_min.png`); in the Star Map synthetic frame (`build\starmap_quantum_track_zh.png`) the origin/destination/Me labels do not overlap and the progress bar/26.1% render correctly. Both feature screenshots were copied to `docs\screenshots` (Character is a test frame with an OCR result; Star Map is a synthetic telemetry frame).
- Installed build: the installed OCR helper returns `100%`, `药物浓`, `9%` for the 9% crop and parses to 9%; the Character page OCR button/checkbox/status row are visible in the installed accessibility tree; startup log `启动 v1.6.0 pid=19396`; the app is running on the Character page. The game is currently not on the character panel, so **the installed app's OCR button was not exercised end-to-end against a live character panel** (the full source flow and the installed OCR helper were verified with the 9% screenshot). Live quantum tracking likewise needs the next in-game jump.

### Limits

- The drug OCR region is hard-coded for the 1920×1080 character-panel layout; other resolutions, HUD scales or panel layouts may fail to read. Failures are reported as unread/failed; no custom OCR region is supported.
- OCR is machine recognition and can misread digits; only a percentage below the `药物浓度` label in the wide region is accepted and shown exactly as read. Treat the game panel as authoritative and read again if a value looks wrong. OCR never writes back to the game or changes the telemetry level; the overlay still shows only the level.
- Auto OCR is off by default; when enabled it runs every 15 seconds (small CPU cost) only while the Character page is visible.
- The star-map estimate requires the app to be running before the jump (idle/aligning) so it can capture the destination and total distance. If the app starts mid-jump with an empty `destination`, no estimate marker is drawn. If the total is only available from the first traveling frame, progress starts at 0% and is marked "since tracking", not measured from the real departure point.
- The current jump's target and the player's in-game state have since changed. If a later jump still shows "destination not recorded" or no moving marker, keep the telemetry from that moment or report the symptoms for diagnosis.

## v1.5.1 ship-weapon Chinese names and verification

### Problem and causes

- Telemetry `weapons.weapons[].name` is an internal weapon class name plus a numeric instance ID, for example `MXOX_NeutronRepeater_S3_1014459094381`, `BEHR_LaserCannon_S4_12057` or `KLWE_LaserRepeater_S5_1`. Some ships' weapons still appeared in English in the Chinese UI.
- Three causes were found:
  1. The previous code stripped only 8+-digit instance IDs. Real captures also contain 1-digit and 5-digit IDs, which did not match any official `item_Name` key.
  2. Some telemetry class names differ from the official `item_Name` key. For example, the Perseus S8 main gun `RSI_Perseus_BallisticCannon_B_S8` maps to `item_NameRSI_BallisticCannon_S8` (**RSI 美杜莎 加农炮** / RSI Medusa Cannon). The same applies to SF7B, KRIG Wolf, Meteor Leonids, the Tiburon C-07T, ATLS/ATLS_NTLS, the S5 turret and the Meteor rocket pod.
  3. A few official English lines in `global.ini` are wrong or missing (CF-227/CF-337/CF-447/CF-557 are all labelled Bulldog), so an English-name reverse lookup alone is not enough; those inconsistencies must not be used to invent a translation.

### Offline ship-weapon catalog

- Added `assets/ship_weapon_catalog.json`, generated at build time by `tools/build_weapon_catalog.py`:
  - vehicle loadouts come from the current Live version `5.0.0-LIVE.13486822` through the Star Citizen Wiki API (all 308 vehicles in the snapshot share that version);
  - Chinese names come only from the shipped official `assets/global.ini`;
  - the catalog covers 286 armed vehicles and 269 current Live ship-weapon classes (181 guns, 66 missiles, 19 mining lasers, 3 bombs); 132 classes appear in the default loadouts of the 286 vehicles, and the rest come from the current Live item library so bought, swapped and non-default weapons are covered;
  - 250 classes have an official Chinese entry and 19 do not; the catalog stores class → localization key plus ship associations, and the runtime does not use the network.
- The localization key is chosen in this order:
  1. direct `item_Name<class>` / `vehicle_Name<class>` lookup (case-insensitive);
  2. when the direct key is absent, the official English display name from the vehicle/item data is matched against the English line of `item_Name` entries; it is accepted only when there is a single match or all matches share the same Chinese text;
  3. the few exceptions (wrong official English lines, S0 mining heads whose entity class differs from the item key, the CF-557 Idris variant and the CF-227 PDC variant) are listed in the generator's `MANUAL_ALIASES` after individual verification;
  4. classes without an official Chinese entry are stored with `key=null`.

### Runtime matching (`localization.py`)

- `localization.preload()` reads `global.ini` and the weapon catalog once at startup and builds case-insensitive indexes and a result cache, so the 11.5 MB text is never scanned per frame.
- `weapon_name(raw, ship_class)` resolves in this order:
  1. the current ship's weapon list (telemetry `vehicle.class_name` → mounted weapon class → localization key);
  2. the generic weapon-class catalog (supports swapped weapons that are not in the ship's default list);
  3. direct `item_Name` / `vehicle_Name` lookup (including `_SCItem`, `_short` and case differences);
  4. `MOX_` → `MXOX_` compatibility for older samples.
- Instance suffixes of 1 to 13+ digits, multiple numeric segments and whitespace-separated numbers are supported. A leading `EntityClassDefinition.` is also accepted. Numeric suffixes are stripped only when the full name is not already a known weapon class/localization entry, so a known unlocalized variant such as `MISL_S09_CS_TALN_Argos_2` is not mistaken for an instance of a base model.
- The Chinese UI takes only an official Chinese line; the English UI takes only an official English line and never turns a Chinese-only weapon into Chinese. Placeholder lines are not accepted as translations.
- When the official localization has no line in the current language, the original class name is kept (with numeric instance suffixes cleaned) — no translation is invented.
- `core.normalize`'s `display`, `ShipPage` and the legacy `FlightPage` summary all pass the current `vehicle.class_name`. Swapped weapons are not rejected by the default-loadout list: for example, the saved real Perseus telemetry frame reports two NDB-30s while the Live default loadout data lists GATS S3 secondary guns; the NDB-30s still resolve through the generic catalog.

### Representative results (Chinese / English)

| Telemetry weapon name | Chinese UI | English UI |
| --- | --- | --- |
| `RSI_Perseus_BallisticCannon_B_S8` | RSI 美杜莎 加农炮 | RSI Medusa Cannon |
| `MXOX_NeutronRepeater_S3_1014459094381` | NDB-30 中子速射炮 | NDB-30 Repeater |
| `KLWE_LaserRepeater_S5_1` | CF-557 吼兽 激光速射炮 | CF-557 Bulldog Repeater |
| `BEHR_LaserCannon_S4_12057` | M6A 激光加农炮 | M6A Cannon |
| `BEHR_BallisticGatling_S7` | SF7B 加特林 | SF7B Gatling |
| `BEHR_BallisticCannon_S7_Tiburon` | C-07T 加农炮 | C-07T Cannon |
| `Krig_LaserRepeater_Bespoke_S4` | 公理 L-22 激光速射炮 | Axiom L-22 Repeater |
| `Krig_BallisticGatling_Bespoke_S4` | 无情 L-21 加特林 | Relentless L-21 Gatling |
| `RSI_BallisticCannon_S5_Meteor_Bespoke` | 狮子座加农炮 | Leonids Cannon |
| `HRST_LaserBeam_Tiburon` | 霸权-10T 激光光束炮 | Supremacy-10T Laser Beam |
| `GATS_BallisticGatling_Mounted_S1_DRAK_Cutlass_Steel` | 黄蜂GT-210 实弹加特林 | YellowJacket GT-210 Gatling |
| `RPOD_S3_FSKI_9x_S3` | 捷瑞可 XL 火箭吊舱 | Jericho XL |
| `VNCL_Gen2_PlasmaCannon_S5` | “愤怒”加农炮 | 'WRATH' Cannon |
| `ASAD_DistortionRepeater_S3_1001708676832` | DR Model-XJ3 畸变速射炮 | DR Model-XJ3 Repeater |
| `KLWE_MassDriver_S10` | 毁灭者 电磁加农炮 | Destroyer Mass Driver Cannon |
| `KLWE_LaserRepeater_PDC_S2` | CF-227 獾 激光速射炮 | CF-227 Bulldog Repeater |
| `KLWE_LaserRepeater_S5_Idris_M` | CF-557 吼兽 激光速射炮 | CF-557 Bulldog Repeater |
| `GMISL_S03_CS_FSKI_Arrester` | 逮捕者 III-G 导弹 | Arrester III-G Missile |
| `BOMB_S05_FSKI` | 风爆 炸弹 | Stormburst Bomb |
| `RPOD_S1_FSKI_3x_S3` | 矢箙 I 火箭吊舱 | Yebira I |
| `ASAD_DistortionRepeater_S1` | DR Model-XJ1 畸变速射炮 | DR Model-XJ1 Repeater |
| `BEHR_MassDriver_S12` | M9A 激光加农炮 | M9A Cannon |
| `MOX_NeutronRepeater_S3` | NDB-30 中子速射炮 | NDB-30 Repeater |
| `EntityClassDefinition.KLWE_MassDriver_S10_1001708676832` | 毁灭者 电磁加农炮 | Destroyer Mass Driver Cannon |
| `Mining_Laser_GRIN_Arbor_S0` | S0 刀轴Arbor | `Mining_Laser_GRIN_Arbor_S0` |
| `Mining_Laser_THCN_Helix_S0` | S0 螺旋Helix | `Mining_Laser_THCN_Helix_S0` |

The English column is the official English line from `global.ini`; where the official file has no English line, the current language falls back to the original class name rather than showing Chinese.

### Weapons with no official Chinese entry

- 15 S1/S2 mining lasers: `Mining_Laser_GRIN_Arbor_S1`, `Mining_Laser_GRIN_Arbor_S2`, `Mining_Laser_GRIN_Lancet_S1`, `Mining_Laser_GRIN_Lancet_S2`, `Mining_Laser_SHIN_Hofstede_S1`, `Mining_Laser_SHIN_Hofstede_S2`, `Mining_Laser_SHIN_Klein_S1`, `Mining_Laser_SHIN_Klein_S2`, `Mining_Laser_THCN_Helix_S1`, `Mining_Laser_THCN_Helix_S2`, `Mining_Laser_THCN_Impact_S1`, `Mining_Laser_THCN_Impact_S2`, `Mining_Laser_DRAK_Golem_S1`, `Mining_Laser_GAMA_Hyun_S1`, `Mining_Laser_MPUV_Arm`.
- Four other non-mining classes: `VNCL_Gen2_LaserCannon_S1`, `BANU_EnergyRepeater_S2`, `MISL_S09_CS_TALN_Argos_2`, `MISL_S10_IR_VNCL_Cleaver`.
- These 19 classes have no matching Chinese entry in the current Live `global.ini`; the Chinese UI shows the cleaned original class name, the English UI does the same, and no translation is guessed.

### Verification

- `python build\_test_weapon_localization.py`:
  - asserts all 269 catalog classes: 250 become Chinese in the Chinese UI, 19 keep their original class name; the English UI weapon rows contain no Chinese and all 19 unlocalized classes stay original; `_1`, `_12057` and `_1014459094381` instance suffixes produce identical results. `GMISL_S03_CS_FSKI_Arrester`, whose API English name is written as Argos, still resolves correctly through its class name to the Chinese “逮捕者 III-G 导弹”;
  - page-level: a saved real Perseus telemetry frame with the S8 main gun, an NDB-30 with a 13-digit instance ID and an unlocalized mining laser is rendered in `ShipPage` and the legacy `ShipBriefWidget`; both show `RSI 美杜莎 加农炮`, `NDB-30 中子速射炮` and `Mining_Laser_GRIN_Arbor_S1`; the English UI shows `RSI Medusa Cannon`, `NDB-30 Repeater` and `Mining_Laser_GRIN_Arbor_S1`, with no Chinese in weapon rows;
  - 66 community sample weapon class names that have an official Chinese line in `global.ini` (such as `ASAD_DistortionRepeater_S3` and `KLWE_MassDriver_S10`) resolve correctly.
- `python -m py_compile`, `_verify_ui.py`, `build\_verify_i18n.py`, `build\_test_overlay.py` and `build\_test_overlay_integration.py` pass.
- Installed v1.5.1: executable **4,005,898 B**, SHA-256 `62f587e47fbcf1a6cc873007abc8224d7589419794f7be23e0c5b85c644126c2`; dist 677 files / 393.8 MB; `_internal/assets/ship_weapon_catalog.json` 89,062 B with SHA-256 `13b011e1795810351d18492220825749dff832a5245b3e50abce4ff79832936a` (matches the source); payload 172,266,863 B (SHA-256 `d6dae4090d87186904522cf4330d437e04fcbc2bbcf4bf746f1b49cce4b65940`); installer 1,968,229 B (SHA-256 `8166c32841aac06954a5fc99481db4b17067d86a3b9ed53eb457d9675c9b328b`); installer build folder 989 files / 189.4 MB; installed app folder 678 files / 393.8 MB; `DisplayVersion=1.5.1`; installed executable hash matches dist; startup log `启动 v1.5.1 pid=23020`; installed accessibility tree reports `v1.5.1 · 非官方社区工具`; live telemetry connected; OCR self-test passed (about 5.3 s).
- The saved real frame was captured while the player was in the Perseus turret/pilot seat. After this installation the game character was on foot and the installed Ship page showed "no vehicle connected", so there is no in-game weapon-list screenshot from this round; weapon display is verified by page-level rendering with the saved real telemetry frame.
- Local archive `StarHelm-v1.5.1-installer-win64.zip`: 183,269,501 B (174.8 MB), SHA-256 `90eb940faa81a43f1d37dd0382d57f91f077ead4396503bfad1f2284e975c550`. Published as GitHub Release `v1.5.1`: <https://github.com/ar-adai/sc-starhelm/releases/tag/v1.5.1>.

### Limits

- The catalog targets Live `5.0.0-LIVE.13486822`. After a game update adds weapons or changes entity class names, run `tools/build_weapon_catalog.py --fetch` to refresh it; unknown new classes still fall back to the generic `item_Name` lookup in `global.ini`.
- Weapons whose official Chinese entry is missing are not given an invented name; showing the original class name is intentional.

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
- Installed v1.5.0: executable **4,001,599 B**, SHA-256 `e26716ac2c657313c82a5d1ce0c55eb1e5a841640bf1d558e759ff4a4a69d4ac`; dist 676 files / 393.8 MB; payload 172,253,302 B (SHA-256 `6f2019f73fa6e3888a311f6966db85cafcb48002fb00cd7647d5e183526b37d7`); installer 1,968,229 B (SHA-256 `77e7bad2b15bc8b3da50c63a0a393da8894ea20f9c16667dec095e07bbbdd433`); installer build folder 989 files / 189.4 MB; installed app folder 676 files / 393.8 MB; `DisplayVersion=1.5.0`; startup log `启动 v1.5.0 pid=20556`; OCR self-test about 5.6 s.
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

- The official telemetry API has no scan result fields, and `ActorOperatorMode` reports only the
  current operator mode. The Scan page uses the offline SCMDB archive plus local OCR of the game
  screen for scan-panel readings; OCR can misread numbers or mineral names and must be
  confirmed/corrected by the user. OCR was tuned mainly against Chinese-language game panels;
  English-panel OCR is not yet verified. Since v1.6.1 the job buttons use official
  `ListTriggerableActions` / `TriggerGameAction` actions; they require Game Telemetry Actions and
  are enabled only when the action is listed and the player is seated. Tap (`hold_ms=0`) only;
  charged/hold actions are not implemented.
- The large O₂ ring is blood oxygen (`ActorVitals.oxygen`); there is no suit-oxygen field in the
  protocol. Telemetry provides drug concentration only as a 0–3 level, not a percentage. Since
  v1.6.0 the Character page can read the percentage from the visible game character panel with
  local OCR (manual button or optional 15 s auto; the OCR text is shown as read, without rounding;
  1920×1080 panel layout, game on the primary screen). Until read, it shows the telemetry level and
  fills the ring by level/3. The overlay's drug item still shows only the telemetry level. OCR is
  screen reading, not a telemetry field, and can misread.
- The Star Map's moving marker during quantum travel is interpolated from telemetry remaining
  distance/ETA against the captured pre-jump total distance, not continuous game coordinates. The
  destination must be captured during idle/aligning before travel (remaining distance is 0 during
  ALIGNING in real captures). If the app starts mid-jump with an empty destination, no marker is
  drawn. If the total is only known from the first traveling frame, progress starts at 0% and is
  marked "since tracking". Cross-system routes show progress text only.
- Shield alerts require the game's hit annunciator. "Missile incoming" uses the missile annunciator;
  the protocol does not expose a separate lock-vs-incoming field. These semantics have not been fully
  re-verified in a live game session by the maintainer.
- The telemetry protocol exposes only the afterburner `VehicleThrusterBoost` output/reserves, not a
  general main-engine thrust percentage. Since v1.6.1 the Ship page's main reading is the game HUD's
  afterburner bar, `boost.reserves`, with `boost.output` as the secondary readout. A live comparison
  on 2026-12-29 confirmed the game HUD's 「加力 100%」 against telemetry `reserves=100.0 / output=0.0`;
  held afterburner, reserve drain and critical auto-disengage still need a live frame-by-frame check.
- Windows only. Some custom-painted components still use theme-independent colors.
- The overlay is fixed to the primary screen, and the game must run in Windowed or Borderless
  Fullscreen mode; exclusive fullscreen cannot be covered by a normal external topmost window.
- The only Voluntary Support entry is persistent at the bottom of the sidebar on every page; the
  Personnel Records card has no sponsor entry since v1.8.2. Its Alipay / WeChat Pay QR codes are
  static user-supplied images; the app does not process or verify payments and no feature depends
  on sponsorship.
- The waiting window's Character / Support, Settings and All Pages buttons open offline pages
  without telemetry. Values on those pages are placeholders; real telemetry later returns to the
  live cockpit. Offline mode is not persisted.
- v1.8.2 ships only Simplified Chinese and English. More languages require a dictionary and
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

- **v1.8.x** maintenance: offline-page entry layout/shortcuts and more offline content; Voluntary
  Support text/QR replacement and theme adaptation; live quantum-tracking validation and cross-system
  display; overlay drag/items/layout details, multi-monitor support and English wording fixes;
  live English voice confirmation; OCR accuracy and correction workflow improvements.
- **v1.9**: more language packs after English stabilizes; broader localization of community data.
- Follows *Star Citizen* updates: refresh offline snapshots when CIG updates telemetry, star maps,
  ships or mining data. Missing protocol fields are shown as "not reported", never fabricated.
- No fixed release dates. Each release is built, installed, smoke-tested and published with version,
  changes, known limitations and SHA-256. No automatic update check is performed.

## Run/build from source

- Windows 10/11 x64, Python 3.13, dependencies in `requirements.txt`.
- `pip install -r requirements.txt`, then `python app.py`.
- Release build: `python -m PyInstaller starhelm.spec`. Build the OCR helper separately
  (`requirements-ocr.txt`, `ocr_worker.spec`); the release installer contains the prebuilt helper.
- Installer build: zip `dist\星巡者·星枢` into `installer\payload.zip`, then build
  `installer\星巡者星枢安装向导.spec` with PyInstaller.
- Character vitals / star-map tracking regression: `python build\_test_character_live.py`. Since the
  v1.8.2 same-version revision it needs no drug screenshot or OCR helper; it uses hidden widgets and
  synthetic frames to check that the Character page has no drug-OCR controls, attributes or methods,
  that drug concentration shows only the telemetry level, and that Star Map tracking works. It does
  not touch the real desktop or telemetry.
- Official telemetry semantics / Scan-action regression: `python build\_test_telemetry_semantics.py`
  (offline; does not trigger real game actions or read real telemetry). Covers afterburner
  `reserves`/`output`, DECOY/NOISE summation, the unreported `operator_mode` case, and the Scan-page
  official action buttons and receipts.
- Sponsor entry / QR window regression: `python build\_test_sponsor.py` (offline; no network or
  payments). Covers the entry position and heart icon, dialog text, both QR images and English
  labels. QR assets live under `assets\sponsor` and are bundled by `starhelm.spec`; replace the two
  images and rebuild to change them.
- Offline waiting-window and sidebar-sponsor regression: `python build\_test_offline_pages.py`
  (offline; no telemetry). Covers the three waiting-window buttons, page switching, placeholder
  data, the top-bar Waiting Window button, Settings/All Pages and English labels. Since v1.8.1 it
  also asserts `sidebar.btn_sponsor` visibility/geometry, clicking it opens a hidden `SponsorDialog`,
  the 1180×720 minimum-window layout and the English `Voluntary Support` label. **Since v1.8.2 it
  asserts the Character page has no `SponsorButton`, no `records.btn_sponsor` and no `_open_sponsor`,
  leaving the sidebar as the only entry.** Page-class source tests use `WA_DontShowOnScreen`, so no
  `python` test window appears on the desktop.
- Language catalog: edit `assets/i18n/en.json`, or apply the reviewed terminology overrides with
  `python tools/i18n/merge_overrides.py` (offline). A full rebuild with machine translation is in
  `tools/i18n/build_catalog.py` and needs network access at build time.

## Data sources and credits

- SCMDB (<https://scmdb.net>) for mining/ore data and blueprints (with the author's written permission,
  as stated by the project author).
- Publicly exported player-community star-map data for the interactive map.
- The curved shield visuals and interpolation follow the community "星巡者" reference implementation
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
