# Changelog

All notable changes to LiquidBird are documented in this file. LiquidBird follows
[Semantic Versioning](https://semver.org/) for its public releases.

## Unreleased

### Fixed

- Restored both search prompts, Quick Filter symbols and tab icons on
  Thunderbird Beta 163. Hidden folder toolbar actions stay hidden.
- Matched card heights to Thunderbird's scrolling calculations, restored
  missing message actions and improved selected and tagged row contrast.
- Kept reader actions reachable in narrow panes and distinguished saved
  contacts from new addresses.
- Restored Thunderbird's interface font size and larger subject settings.
  Long subjects, selection counts and the Today Pane date now wrap.
- Separated the active folder from the focused selection and added subtle
  alternating rows and a clearer sort heading to wide message tables.
- Kept actions, unread markers and stars visible in conversation summaries,
  even with long subjects in a narrow pane.
- Improved Address Book and settings contrast. Reduced motion now stops
  press animations and reduced transparency removes additional blur effects.
- Updated the offline demo and rendered UI tests for Beta 163.

## 0.1.0 - 2026-07-25

### Added

- Initial public preview of the LiquidBird macOS 27 theme for Thunderbird.
- Styling for mail, compose, address book, calendar, tasks, chat, settings,
  account settings, add-ons, menus, panels, and dialogs.
- Adaptive light and dark appearances, system accent integration, density
  support, increased-contrast behavior, and reduced-motion/transparency
  fallbacks.
- A freely redistributable Lucide icon set and complete third-party notices.
- Safe installation, update, rollback, and troubleshooting documentation.
- Automated repository validation and deterministic release packaging.
