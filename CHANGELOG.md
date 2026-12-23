# Change Log

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](http://keepachangelog.com/)
and this project adheres to [Semantic Versioning](http://semver.org/).

## [0.0.45] - 2026-12-23

### Changed

- **Stargate Jumps**: Calculate shortest routes from the SDE stargate map instead of requesting each one from ESI. ESI is still used for security-weighted routes.
- **ESI Rate Limits**: Reschedule background tasks for when ESI's limit resets instead of sleeping and retrying, and honor `Retry-After`.
- **ESI Compatibility Date**: Pin the date in the app instead of following the installed django-esi version, and remove fallbacks to retired sovereignty and route endpoints.
- **Timer Sync**: Create missing eveuniverse systems and types from the SDE instead of ESI.
- **Tests**: Answer unmocked ESI and zKillboard requests locally.

### Fixed

- **Light Years**: Use EVE's light year (9.46e15 m), so distances match in-game jump ranges.
- **Alliance Members**: Keep member corporations and their details when ESI is unavailable.
- **Bulk Lookups**: Split name, ID and affiliation requests to ESI's size limits.
- **Structure Types**: Prefer published types when names collide, and hide NPC and test variants from the structure type list.

## [0.0.44] - 2026-11-29

### Changed

- **Workforce Transfers**: Estimate balances through transit hubs while retaining verification warnings and marking impossible or uncertain downstream transfers as unknown.

## [0.0.43] - 2026-11-27

### Changed

- **Workforce Transfers**: Plan multi-hop routes through selected systems and identify intermediate hubs for transit; configure hub modes in game.

## [0.0.42] - 2026-11-27

### Added

- **Sovereignty Combat Sites**: Show CCP's published combat anomaly tables for selected upgrades, true security and region, with uncertain cases identified.

### Changed

- **Workforce Transfers**: Propagate impossible or uncertain transfers through planner chains; transit and cycles remain subject to in-game verification.

## [0.0.41] - 2026-11-27

### Changed

- **Sovereignty Map**: Enlarged and refreshed the map with clearer system indicators and navigation guidance.
- **Constellation Selection**: Automatically add all systems in the selected constellation to the plan.

## [0.0.40] - 2026-11-27

### Fixed

- **Sovereignty Workforce**: Calculate SDE workforce potential from planets without requiring a star workforce value; power continues to include stars and planets.

## [0.0.39] - 2026-11-27

### Added

- **Sovereignty Plans**: Export and import plans as JSON, with warnings before discarding changes.
- **System Map Navigation**: Zoom and pan the map; overlapping systems are separated when necessary.

### Changed

- **Sovereignty Upgrade Calculator**: Manage upgrades in a system dialog and see estimated remaining resources on the map. System details and SDE resource values are read-only; adjacent systems can be hidden.

## [0.0.38] - 2026-11-26

### Changed

- **Sovereignty Upgrade Calculator**: Load the SDE catalog asynchronously with progress and retry controls; search constellations, systems and upgrades.
- **System Map**: Display selected systems and linked neighbors using SDE 2D coordinates. Select systems to manage upgrades and view their descriptions.
- **Workforce Planning**: Warn when exports exceed local and incoming workforce, and clarify that balances and routing require in-game verification.

## [0.0.37] - 2026-11-26

### Added

- **Sovereignty Upgrade Calculator**: Plan gate-linked systems across constellations with published SDE upgrades, power and workforce balances, and manual workforce transfers. SDE resource values represent potential rather than live hub state and can be edited; plans are not saved across page reloads.

## [0.0.36] - 2026-11-22

### Added

- **Net for Moons with Structures (Moon Data)**: Each group's structure count now shows the net value of those moons, e.g. `3 with structure (Net: 1.2b)`.
- **Drill Net on Structures**: The Structures tab shows the drill **Net** (drill value after fuel blocks and magmatic gas) next to the drill value, on each drill and in every group total. Values below zero are shown in red.

### Changed

- **Same Drill Value on Both Tabs**: The Structures tab now uses the same drill value as Moon Data: aa-metenox's value where it has the moon, otherwise 40% of the moon value. This also feeds the reinforcement "ISK lost" figure.

## [0.0.35] - 2026-11-22

### Added

- **Quick Add Drills**: A new Moon Data button lets you paste Metenox drills from the overview / probe scanner (`F9-FUV - Bucket 10-10` plus its distance line) or from D-Scan. Several drills can go in one paste.

  - The system comes from the name, and a trailing planet-moon number such as `10-10` preselects the moon. Unscanned (SDE) moons can be picked too. If the name's planet-moon doesn't exist in that system, the row says so and no moon is assumed.
  - Overview lines need the usual `<System> - <Name>` form, so other text in the paste is ignored.
  - Each drill can be edited before saving (name, system, moon, owner, state, plus core, vulnerability hour and notes under *More details*), and one owner can be applied to every row.
  - Drills already in the registry are updated instead of duplicated. A drill that someone else linked to a different moon keeps its moon unless you can edit it.
  - Each drill saves on its own: one that fails is rolled back completely without affecting the others, and saving again only resends the drills that haven't saved yet (up to 50 per save).
  - New drills appear on their moon straight away, and the list jumps to the first one.

- **Drill Value After Costs**: Moon Data now shows three values for every moon, group total and KPI card: **Full**, **Drill** and **Net**. Net is the drill value after a Metenox's monthly fuel blocks and magmatic gas, using aa-metenox's prices. Net values below zero are shown in red, and the Value column can be sorted by any of the three. The moon details window shows the running cost breakdown.

### Changed

- **Drill Value from aa-metenox (Moon Data)**: When aa-metenox is installed, the Moon Data drill value is aa-metenox's own calculation (30,000 m³/h reprocessed at 40%, moon goo at Jita buy) for every moon it has. Other moons keep the 40%-of-moon-value estimate, marked as an estimate. The Structures tab is unchanged.
- **Trillion ISK Values**: Values of 1,000b or more are now shown in trillions (e.g. `1.2t`). Values just under a unit boundary round up to the next unit (`1b` rather than `1000.0m`).

## [0.0.34] - 2026-11-22

### Added

- **Unscanned Moons from the SDE**: Moon Data now lists every moon in the SDE for each region that has at least one moon scan or one known drill or refinery. Moons without a survey are shown in orange as *Not scanned*. A structure in the registry is still shown on its moon, with its owner, even if the moon hasn't been scanned.
- **Scan Completion**: Region, constellation and system groups show how much of the area has been scanned, with a progress bar and `scanned / total` counts. The first KPI card shows completion for the moons currently listed, and a new chip filters to scanned or unscanned moons.

### Changed

- **Full and Drill Values Everywhere**: Group totals and the *Total* and *Hostile-held* KPI cards now show the Metenox drill value next to the full moon value, like the rows do.

## [0.0.33] - 2026-11-22

### Added

- **Moon Data Tab**: A new tab showing every moon surveyed in aa-moonmining. For each moon you see:
  - its composition (ore shares and what each ore is worth per month), rarity, and the estimated monthly value and Metenox drill value, all taken from aa-moonmining;
  - the Metenox drill or refinery on it and its owner. The owner comes from the structure registry, or from aa-moonmining's own refinery record for corporations that have ESI tokens in Auth.
  - Groups by Region › Constellation › System or by owner, using the Structures tab's layout. Filters cover rarity, owner status (hostile / friendly / unclaimed / has structure), structure type, region, ore and a minimum value. A KPI strip shows totals for the moons currently shown.
  - A details window shows the full product table and lets you link a registry structure to the moon. You can also upload moon surveys from this tab.
  - Links between tabs: from the Structures tab's Moon Value to the moon (`?moon=`), from a moon to its structure (`?structure=`) or the reinforcement calculator, and "Add structure on this moon" opens the Add Structure form with the system and moon filled in.

### Changed

- **Refineries Matched to Moons**: Athanors and Tataras are now matched to aa-moonmining moons like Metenox drills. On the Structures tab they show the moon value (no drill value) and can be linked to a moon scan.
- **Moon Data Structure Query**: Moon structures are now looked up by structure type instead of a long list of solar systems, which helps on large installs.

### Fixed

- **Moon Location Parsing**: Planet numbers are now read from the end of the planet name. Moons in systems whose names start with Roman-looking letters (`I-`, `V-`, `X-`) and on planets above X now match the right structures. This also improves moon matching on the Structures tab.
- **Moon Details Placement**: The moon details window no longer shows a structure that was manually linked to a different moon in the same system.
- **Moon Label Colours**: aa-moonmining labels now use valid Bootstrap 5 colours, so grey labels are no longer invisible.
- **Filters Kept After Linking**: Linking a structure from the moon details window no longer clears the region and ore filters.

## [0.0.32] - 2026-11-17

### Added

- **Calculator Ref Timer Direct Entry**: The reinforcement calculator now supports direct entry of defender reinforcement timers with flexible military notation (`0200`, `1400`), colon format (`14:00`), or standard format (`14:00 UTC`), backed by a searchable datalist of UTC hours and auto-sync with selected structures.

### Changed

- **Single-Hour Structure Reinforcement Timers**: Normalized structure reinforcement timers across models, forms, show-info parsers, inline editors, and UI templates to represent a specific single hour (e.g. `14:00 UTC`), removing synthetic and ambiguous `±3` hour range calculations.

## [0.0.31] - 2026-11-17

### Added

- **Reinforcement Exit Details Box**: The reinforcement calculator now features a dedicated, prominent exit box above the structure details section displaying the nominal exit time, jitter margin, countdown badge, vulnerability window, base delay, and reinforced timestamp, with quick action buttons to copy intel or add to the Timer Board.
- **Calculator Time Offset Controls**: Added `+30m` and `+1h` adjustment buttons to the reinforcement calculator toolbar, and enabled continuous relative shifting across all time offset buttons upon repeated clicks.

## [0.0.30] - 2026-11-17

### Changed

- **Reinforcement Calculator Redesign**: The calculator now uses the Structures tab's look.

  - **Toolbar:** structure search, size chips, low power / abandoned chips, Space and Timer toggles, and the RF time with Now / -30m / -1h.
  - **Live answer:** the exit time recalculates as you change things, with the window, base delay and countdown underneath.
  - **Structure search:** picking a registry structure fills in its size, space, vulnerability hour and power state. A structure that's already armor-reinforced opens on its hull timer.
  - **Timer rules:** a collapsible table, generated from the calculator itself, replaces the old reference text.
  - **Add Timer:** saving a timer now asks for the solar system and notes in a small dialog.

- **Timer Calculation API**: The `api/calculate-timer/` response now also includes `reinforced_at`.

- **Expired Timers Hidden After 24 Hours**: The Timer Board's *Past / Expired Timers* list now only shows timers that expired in the last 24 hours. The window is set with the new `HOSTILE_EXPIRED_TIMER_VISIBLE_HOURS` setting (`None` = never hide). Older timers are hidden, not deleted, and linked aa-structuretimers / Timerboard timers are not touched.

### Fixed

- `StructureTimer.objects.expired(hours=...)` now applies the `hours` cutoff to structure timers. Before, it returned every past structure timer no matter how old.

## [0.0.29] - 2026-11-05

### Added

- **Drill Hourly Value**: The Structures tab now shows each drill's per-hour output next to its monthly value (`Drill 5.2b (7.2m/h)`), using a 720-hour month.
- **Reinforcement ISK Lost**: Reinforced drills show how much ISK the owner loses while reinforced, next to the state (`Hull Reinforced (133,851,851.85isk Lost)`). It is the drill's hourly value times the time from when the latest Armor/Hull timer was submitted to when it exits.

## [0.0.28] - 2026-11-02

### Changed

- **Python 3.11 Support Restored**: The minimum supported version is Python 3.11 again.

## [0.0.27] - 2026-11-02

### Added

- **Friendly Timers from Corptools Notifications**: A new periodic task (`hostile.tasks.import_corptools_notification_timers`, every 5 minutes) reads structure notifications from the last 24 hours that allianceauth-corptools has stored (`StructureLostShields`, `StructureLostArmor`, `StructureAnchoring`, `StructureUnanchoring`, `OrbitalReinforced`, `SkyhookLostShields`, `MercenaryDenReinforced`). It turns them into friendly Structure Timers posted to aa-structuretimers, so aa-structures is no longer needed. Several checks stop a timer from being posted twice: notifications already handled are skipped, a matching timer already in Hostile Intel is reused, an equivalent timer already on aa-structuretimers is linked rather than reposted, and only one import runs at a time. Mercenary Den timers include the aggressor's corporation and alliance in the notes. New settings: `HOSTILE_CORPTOOLS_NOTIFICATIONS_ENABLED`, `HOSTILE_CORPTOOLS_NOTIFICATION_LOOKBACK_HOURS` (24), `HOSTILE_NOTIFICATION_TIMER_TOLERANCE_MINUTES` (10).
- **Registry Updates from Notifications**: Notifications create or update the structure in the registry: ID, in-game name, type, planet, owner ticker, existing owner alliance/corp links, and reinforcement state. An older notification never overwrites a newer state.
- **Paste Reinforcement Timers**: *Add Timer* has a paste box for the timer copied from a reinforced structure (`Reinforced until 2026.11.03 19:13:30`). Known structures are matched by name (including ticker-prefixed and `<System> - <Name>` variants) and filled in, with the time and likely stage. Generic names like `Mercenary Den` show the matching structures to pick from. Unknown names pre-fill the new-structure fields, so the timer and the structure are added in one submit. A read-only API, `api/parse-reinforcement/`, backs the paste box.
- **Timer Status Updates**: Adding a timer now sets the structure's registry state (Armor / Hull / Reinforced / Anchoring / Unanchoring) using the same rules as notification timers. Adding a timer that already exists (same structure, type and time within the tolerance) no longer creates a duplicate.
- **Timer Source Tracking**: Structure Timers record where they came from (`source`) and which notification created them (`source_notification_id`).
- **Dry-run Check**: `python manage.py hostile_notification_timers --dry-run` lists every structure notification in the lookback window and whether it would create, link or skip a timer (with the reason), without changing anything.
- **Timer Board Sync Scheduling**: `hostile_setup_tasks` now also registers `hostile.tasks.sync_timerboard_timers` (every `HOSTILE_TIMERBOARD_SYNC_MINUTES`).

### Changed

- **No Friendly Timers on the Timerboard**: Friendly structure timers are no longer copied to the Alliance Auth Timerboard, which is for fleet operations. Hostile timers still sync to both boards, and timers that were already linked keep updating.
- **No Duplicate Posts to aa-structuretimers**: Before creating a timer on aa-structuretimers, the sync now looks for an equivalent existing timer (for example one posted by aa-structures) and links to it. Linked timers are never overwritten from Hostile Intel; edits made to them on aa-structuretimers are pulled in. Hostile-objective timers are never treated as the same timer as a friendly one.

## [0.0.26] - 2026-10-28

### Fixed

- **Duplicate Moon Drills from Timer Sync**: Timers synced from aa-structuretimers or Timerboard now update the existing drill instead of creating a new one when the timer's structure name differs from the registry name. Drills are matched on solar system + planet/moon (`P6M2`, `Planet 6 Moon 2`, or `BNX-AS VI - Moon 2`), and drills on a different moon are never matched by generic name.
- **Correlated Drill Deduplication**: Auto-deduplication and suspected-duplicate detection now recognise a moon-correlated drill and an uncorrelated copy at the same planet/moon as the same structure.

### Removed

- **Python 3.11 Support**: The minimum supported version is now Python 3.12.

## [0.0.25] - 2026-10-28

### Changed

- **Drill Value Roll-ups**: Owner, region, and system headers in the Structures registry now show the rolled-up drill value alongside the full moon value (`12.3b / Drill 4.9b ISK/mo`), and the per-row "Drill" label is capitalised.

## [0.0.24] - 2026-10-26

### Changed

- **Grouped Structures Registry**: The registry is now organised Alliance › Region › System with collapsible groups showing active/destroyed counts, system counts, and moon ISK totals. An "Expand to" control jumps between Alliances, Regions, Systems, and All, quick-filter chips sit alongside State and Quantum Core filters, and a sticky column header sorts rows within each system. Row actions are compact icons revealed on hover (always visible on touch devices).

### Added

- **Shared System Indicators**: Systems where other owners also hold structures show `also [TICKER] n` at the system level and shared-system counts at the region and alliance levels; clicking a ticker jumps to that owner's copy of the system.
- **Live Regrouping**: Inline owner and state edits move rows to their new group and refresh totals without a page reload.

### Fixed

- The suspected-duplicates review view now loads moon scan data like the main registry.
- The registry no longer errors when the optional Moon Mining integration fails to import.
- Structures with a 00:00 UTC vulnerability hour now sort correctly instead of being treated as unknown.

## [0.0.18] - 2026-10-24

### Added

- **Flexible Intel Scanner submissions**: Local chat, D-Scan, or both can now be submitted. D-Scan-only reports skip pilot enrichment and provide fast ship class and hull breakdowns.

## [0.0.6] - 2026-10-11

### Added

- **Ansiblex & FLEX Structure Timers**: Added full support for Ansiblex Jump Gates, Pharolux Cyno Beacons, Tenebrex Cyno Jammers, and Metenox Moon Drills across structure type selectors, structure registrations, and Structure Timers board.
- **Two-Way aa-structuretimers & Timerboard Synchronization**: Real-time invisible bidirectional synchronization between Hostile Intel Structure Timers, `aa-structuretimers` (v3.2.0+), and Alliance Auth built-in Structure Timers / Timerboard (`allianceauth.timerboard`).
- **Deterministic State Marker & Untracked Change Detection**: Implemented SHA-256 state hashing marker (`last_sync_hash`) on `StructureTimer` for instant change detection, distinguishing backend-initiated modifications from external untracked changes across Discord bots and external apps without recursion loops.
- **Self-Correcting Database Reconciliation**: Added automated periodic database sync scan and manual on-demand officer synchronization action (`hostile:timerboard_sync`) ensuring 100% parity across all boards with cross-app drift correction.
- **Consolidated Database Migrations**: Merged all external synchronization fields (`timerboard_timer_id`, `structuretimers_timer_id`, `last_sync_hash`) into migration `0003_structuretimer_timerboard_timer_id`.

## [0.0.1] - 2026-10-03

### Initial Release

- **Tactical Command Center Dashboard**: Real-time operational intelligence terminal featuring a Universal Fast-Triage Hero Deck (Omnisearch, Smart Ingest clipboard dropzone, Home Staging Anchor filter), Temporal Urgency KPI Deck, and dynamic 60-second auto-synchronization.
- **Non-ESI Structure & Fitting Ingestion**: Smart multi-format parsing for D-Scans, structure show-info copy-pastes, and EFT fitting blocks with automatic SDE module identification and quantum core status tracking.
- **Live Sovereignty Campaign Timers**: Dynamic real-time tracking of active and upcoming ADM sovereignty campaigns with 60-second change detection polling, live donut contest scores, and staging jump distance calculations.
- **Structure Reinforcement Timers Board**: Dedicated tracking for hostile armor and hull timers with live ticking countdowns, jump routing from home staging, and one-click FC Discord / broadcast ping generation.
- **Local Threat Scanner & Combat Drop Risk**: Non-blocking asynchronous pilot intelligence parsing with zKillboard integration, cyno alt detection, behavioral role tagging, real-time calculation of Black Ops and Capital drop probabilities, and comprehensive Local Activity Profile aggregating combat timezone breakdown (EUTZ/USTZ/AUTZ) and primary operational timezone across pilots.
- **Crowd-Sourced Tactical Sitreps & Gate Camp Ingestion**: System observation reporting with precise UTC Time Seen timestamps, interactive threat classification tags, quick operational presets, and integrated Local chat and D-Scan ingestion.
- **Hostile Pilot Dossiers Registry**: Comprehensive intelligence profiles for hostile cyno alts, supercarrier/titan pilots, fleet commanders, and scouts, with dedicated pilot detail dossier pages, alt character network visualization, threat scan sighting history, multi-field search, behavioral tag filtering, 3-box zKillboard danger ratio indicators, security status and character age displays, corporation/alliance entity tickers, top flown ships, and 1-click zKillboard combat synchronization.
- **Hostile Alliances & Corporations Profiling**: Automatic tracking of hostile coalition hierarchies, sovereignty footprints, timezone distributions, active PvP member metrics, formup estimations, 7x24 activity heatmaps via ESI and zKillboard, and support for friendly/ignored entity filtering across threat scanners.
- **Threat Scanner High-Contrast Legibility**: Tactical row coloring and calibrated dark table hover styling for extreme/warning pilots, eliminating red hover washouts and ensuring clear text readability.
- **Hostile Staging Hubs & Fleet Doctrines**: Forward deployment and staging base tracking with integrated doctrine fittings, interactive module slot modals, and copy-to-clipboard EFT actions.
- **Audit Logging & Tiered Permissions**: Role-based access control (`basic_access`, `manage_intel`, `officer_access`) with immutable audit trails for intel integrity.
