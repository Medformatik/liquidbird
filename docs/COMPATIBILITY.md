# Compatibility and test matrix

LiquidBird depends on Thunderbird's internal interface selectors. This matrix
records configurations that have actually been exercised; it is not a promise
that every future point release will remain compatible.

## Tested configurations

| LiquidBird | Thunderbird | Operating system | Appearance | Density | Message list | Pane layout |
| --- | --- | --- | --- | --- | --- | --- |
| 0.1.1 | Thunderbird Beta 163.0, build 20261208201549 | macOS 27.2.1 (26B131) | Light and dark | Compact, default, touch | Card and table | Vertical, classic, wide |
| 0.1.1 (targeted) | Thunderbird 155.0, build 20260828141248 | macOS 27.2.1 (26B131) | Light and dark | Compact and default | Card | Vertical |
| 0.1.1 (targeted) | Thunderbird 154.0, build 20260818021538 | macOS 27.2.1 (26B131) | Light and dark | Compact and default | Card | Vertical |
| 0.1.0 | Thunderbird Beta 154.0, build 15426.7.21 | macOS 27 | Light and dark | Default | Card and table | Vertical and classic |

## 0.1.1 release verification record

Tested on 2026-12-12. Each row lists the settings exercised during the
release cycle. Coverage varied by surface and build.

### Checks across all three builds

The same offline inbox and three local tasks were used for each build.
Thunderbird 154 keeps the read marker in the layout. The later builds hide
it, so the checks also inspected its fill when hidden.

| Area | Result |
| --- | --- |
| Read and unread cards | Only unread cards had a filled dot. Selection stayed within the card margins. |
| Tabs and controls | Checked the active tab after switching, the inactive tab, light-mode card edges and list header controls. |
| Quick Filter | In dark compact mode, checked the pin and dropdown at 300 px and all six symbols at 646 px. |
| Compose | Measured 5 px above and below the Send control in light and dark appearances at compact and default density. |
| Tasks | Verified a 6 px inset on each side, aligned column headers and no header overflow. Checked keyboard selection and the Today Pane task list. |

### Additional Beta 163 checks

- In classic layout with the compact table, checked global search, Quick
  Filter, tag readability, column headers, alternating rows, tab icons and
  focus. Also inspected the wide layout with a touch-density table.
- In vertical layout, compared rendered two- and three-line cards with
  Thunderbird's calculated heights at all three densities and interface
  sizes of 11, 13, 17, 20 and 24 px. Checked the unread dot and Today Pane
  picker at each size.
- Checked the reader in broad and narrow panes, recipient icons, split
  buttons, attachment controls and a standalone message. Below 661 CSS pixels
  the default message toolbar uses icons. Text-only mode keeps its labels.
- Checked long reader subjects and multiple selection in the synthetic inbox,
  including a narrow summary with an unbroken subject and an item marked
  both unread and starred.
- Reviewed synthetic compose, contacts, calendar, Today Pane, settings,
  account settings and add-ons. Chat was checked in its empty state only.
  No sending or live account workflow was tested.
- Exercised keyboard focus on mail controls and emulated reduced motion and
  reduced transparency in disposable Thunderbird profiles. A full keyboard
  audit, macOS accessibility switches, increased contrast and forced colors
  remain unverified for this build.

The [screenshot workflow](SCREENSHOTS.md) explains how to reproduce the
offline UI tests. The README shows the theme on Beta 163.

## Unverified configurations

| Configuration | Support level | Notes |
| --- | --- | --- |
| Thunderbird 140–153 | Best effort | Earlier internal selectors may differ; no release matrix is recorded yet. |
| Thunderbird 156–162 and builds newer than 163 Beta | Best effort | Internal selectors can differ between builds. |
| Linux | Best effort | CSS color/material fallbacks exist; native AppKit materials do not. |
| Windows | Best effort | CSS color/material fallbacks exist; native AppKit materials do not. |

## 0.1.0 release verification record

Recorded on 2026-07-28 with Thunderbird Beta 154.0, build 15426.7.21, on
macOS 27. “Verified” means the behavior was exercised in the stated build;
“unverified” means LiquidBird contains targeted CSS but no release claim is made.

| Area | Status | Evidence and scope |
| --- | --- | --- |
| Light and dark appearances | Verified | The 0.1.0 tag contains the original synthetic mail captures. Affected secondary surfaces were also reviewed during development. |
| Active and inactive windows | Verified | Both active development use and inactive captured-window states were reviewed. |
| Default density | Verified | Used throughout the release review. |
| Compact and touch density | Unverified | Targeted CSS exists; no completed 0.1.0 manual pass. |
| Card and table message lists | Verified | Selection, unread state, header geometry, scrolling, and quick-filter interactions were exercised in both views. |
| Vertical and classic pane layouts | Verified | Reading-pane layout and the unified message-action bar were exercised in both layouts. |
| Wide pane layout | Unverified | Targeted CSS exists; no completed 0.1.0 manual pass. |
| Folder navigation, message selection, quick filter, and global search | Verified | Navigation, selection contrast, toolbar spacing, search fields, filter states, and menus were reviewed. |
| Reading-pane header and actions | Verified | Header layout, long and emoji subjects, action grouping, split actions, and hover states were reviewed. |
| Compose | Verified | Addressing rows, toolbar and overflow menus, fields, editor controls, and attachments were reviewed. |
| Address book, calendar, and Today Pane | Verified | Navigation, search, contact details, calendar content, and Today Pane were reviewed. |
| Settings, account settings, and add-ons | Verified | Navigation, controls, menus, forms, search, and add-on cards were reviewed. |
| Tasks and chat | Unverified | Targeted CSS exists; no completed 0.1.0 surface pass. |
| Keyboard focus and menu navigation | Partially verified | Focus and menu states were encountered during development; no systematic keyboard-only pass was recorded. |
| Increased contrast, reduced transparency, and reduced motion | Unverified | Fallback rules exist; no completed 0.1.0 manual pass with these system preferences enabled. |

For later releases, copy this table into a new versioned record, update the
exact Thunderbird and macOS builds, and retest every row whose selectors or
component structure changed.

Use the bug-report form for regressions. A report should state whether the
problem reproduces without personal `custom.css` rules and other add-ons.
