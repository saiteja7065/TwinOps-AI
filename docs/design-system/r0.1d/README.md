# Design B · Campus switchroom

Proposal for owner review under R0.1D. Design A remains the accepted interface until the owner decides. Build, test and limitation details are in the [development log](../../development-log/R0.1D.md).

## Idea

A facility manager first asks whether anything needs attention, then which building, when it happened and how much energy it involved. Design B answers those questions in that order on one screen. Its look comes from the room where campus power is managed: grey cabinets, white instrument faces, engraved plates and a strip-chart recorder.

![Design B energy overview, light theme](design-b/overview-desktop-light.webp)

![Design B digital twin workspace, dark theme](design-b/twin-desktop-dark.webp)

## Main parts

| Part | Question it answers | Data behind it |
| --- | --- | --- |
| Title block (header) | Which campus, building and period is this, from what source and as of when? | Current selection and snapshot time |
| Load bus | Which building uses the most, and which has open alerts? Each feeder also selects its building. | Campus-wide consumption and alerts |
| Strip chart | When was use above the previous period, and did an alert fall in the same interval? | Interval readings and alerts |
| Campus drawing | Where is it? Shows alerts or energy share, angled or in plan. | Campus-wide readings on invented building shapes |
| Release track | What will this unfinished page do, and in which release? | Frozen SRS |

Each building has one engraved code, such as EB, that is the same in every view.

## Rules

1. **Blue is measured energy.** The only other blue is the keyboard focus ring.
2. **Amber and red need attention.** Normal stays grey. Priority also has a shape, so color is never the only signal: diamond for High, triangle for Medium, circle for Low, and an outline once resolved.
3. **Missing data is stated, never drawn.** An unloaded load bus is hollow and the text says what has not loaded. Zero, or a calm grey campus, would be misleading.
4. **One typeface.** Archivo has an adjustable width. Labels are narrower, headings and values are wider, and tight labels condense before they are cut. Text uses sentence case.
5. **Lines instead of cards.** Thin borders separate work areas. Corners are 4px at most. Only floating menus and side panels cast a shadow.
6. **Movement answers an action or shows loading.** It follows the device's reduced-motion setting.

## Core tokens

All values are in `frontend/src/styles/tokens.css`. Use the token, not the color.

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--frame` | `#dce0de` | `#14191b` | Navigation and header |
| `--plate` | `#fbfcfb` | `#1f2528` | Readings and charts |
| `--recess` | `#eef1ef` | `#191e21` | Supporting panels |
| `--ink` | `#12181a` | `#edf1ef` | Main text and selected controls |
| `--energy` | `#1d4fc4` | `#6d9ff7` | Measured energy |
| `--previous` | `#748082` | `#8b979b` | Comparison period |
| `--high-fill` | `#cf2a1d` | `#f4604f` | High priority and failures |
| `--medium-fill` | `#d98300` | `#f0b429` | Medium priority |

The lowest text contrast measured in the rendered pages was 4.90:1 in light and 6.05:1 in dark.

## Compare with Design A

Both sets show the same synthetic data at the same sizes. Design A was captured from commit `7cdb97a` before any change, and Design B from its production build.

| Screen | 1440 × 900 | 1280 × 800 | 390 wide | 320 wide |
| --- | --- | --- | --- | --- |
| Overview, light | [A](design-a/overview-desktop-light.webp) · [B](design-b/overview-desktop-light.webp) | [A](design-a/overview-laptop-light.webp) · [B](design-b/overview-laptop-light.webp) | [A](design-a/overview-mobile-light.webp) · [B](design-b/overview-mobile-light.webp) | [A](design-a/overview-narrow-light.webp) · [B](design-b/overview-narrow-light.webp) |
| Overview, dark | [A](design-a/overview-desktop-dark.webp) · [B](design-b/overview-desktop-dark.webp) | [A](design-a/overview-laptop-dark.webp) · [B](design-b/overview-laptop-dark.webp) | [A](design-a/overview-mobile-dark.webp) · [B](design-b/overview-mobile-dark.webp) | [A](design-a/overview-narrow-dark.webp) · [B](design-b/overview-narrow-dark.webp) |
| Digital Twin, light | [A](design-a/twin-desktop-light.webp) · [B](design-b/twin-desktop-light.webp) | [A](design-a/twin-laptop-light.webp) · [B](design-b/twin-laptop-light.webp) | [A](design-a/twin-mobile-light.webp) · [B](design-b/twin-mobile-light.webp) | [A](design-a/twin-narrow-light.webp) · [B](design-b/twin-narrow-light.webp) |
| Digital Twin, dark | [A](design-a/twin-desktop-dark.webp) · [B](design-b/twin-desktop-dark.webp) | [A](design-a/twin-laptop-dark.webp) · [B](design-b/twin-laptop-dark.webp) | [A](design-a/twin-mobile-dark.webp) · [B](design-b/twin-mobile-dark.webp) | [A](design-a/twin-narrow-dark.webp) · [B](design-b/twin-narrow-dark.webp) |

More Design B states:

- Overview with [an alert open](design-b-states/overview-alert-open-light.webp), [one building selected](design-b-states/overview-building-selected-light.webp) and [seven days](design-b-states/overview-7-days-light.webp)
- Digital Twin with [one building selected](design-b-states/twin-building-selected-light.webp), [energy share](design-b-states/twin-energy-share-dark.webp), [plan view](design-b-states/twin-plan-view-light.webp) and [a failed load](design-b-states/twin-load-failed-dark.webp), where the failure was injected in the development server
- [Notifications](design-b-states/notifications-light.webp) and [a planned page](design-b-states/planned-page-dark.webp)
