# UI audit: the screens behind the hub (take 4)

The owner, after testing the live hub (`?ds=1&hub=1`): the areas the hub leads to do not match its look, and the moves
between them feel off. "The UI is super super important." This page lists every screen one tap from the hub, what clashes
with take 4, and one shared pattern that fixes most of it. Shots are "before", taken at 390 × 844 on `game` (2026-11-29).
Not covered here (engineer 1 has them): Back returning to the hub, and the hero loop playing once.

## What take 4 is (the yardstick)

<img src="ui-audit/hub.jpg" width="160" align="left" hspace="10">

- **Night sea** behind everything; the character is the backdrop; soft diagonal light streaks.
- **Glossy, chunky, slanted** pieces: tiles skewed −12°, white or gold, 2–3 px navy outline, a 3 px navy drop.
- **Bold outlined Hebrew** (Fredoka/Rubik 800–900, navy stroke) on every label a child reads at a glance.
- **Gold means "go"** (the round ממשיכים, the home tab); aqua means "progress".
- Things **move a little** (bob, pulse, streaks), and stop under reduced motion or calm mode.

<br clear="all">

## The shared pattern (one header, one back, one move)

Every screen below gets the same three things. Built once in `css/ds.css` (a `.wi-hd` block) and used by every view.

**1. Header (`.wi-hd`, 64 px tall, sticky at the top)**
- Back at the inline start (right in Hebrew): a 48 px round button, `--wi-navy-800` fill, 2 px `--wi-line` ring, a 3 px
  navy drop, white arrow `→`; `aria-label="חזרה"`. Always the arrow, never the word "חזרה" alone (the characters screen
  uses the word today).
- Title in a **slanted plate**: `transform:skewX(-12deg)` (text un-skewed), gold-edged navy (`--wi-navy-900`, 2 px
  `--wi-gold` border, 3 px drop), outlined white text `--wi-fs-lg` 800. Same plate shape as the hub's tabs, so the
  child sees "the same game".
- Inline end (left): at most one chip (stars ★ n, or the level), the hub's `.chipx` style. Nothing else in the header;
  the round icon buttons for "collection" and "settings" on the maps go away, those are hub tabs now.
- On the light screens (mock exam only, by the design rule that the exam stays light): the same shapes, paper variant:
  `--wi-paper` plate with navy text and `--wi-focus-paper` ring.

**2. Background**
- Night: `--wi-navy-900` base + the sea art + the hub's streak layer at 40 % opacity (static under reduced motion).
- Panels on it: the dark glass already in settings (`--wi-navy-800` at 88 %, 1.5 px `--wi-line`, `--wi-r-lg`).
- Buttons: primary = the gold pill (`--wi-gold`, inset `--wi-gold-deep` bottom); secondary = navy glass with a 1.5 px
  `--wi-aqua` ring; choices that are "places" (run modes, collection shelves) = the hub's slanted white tiles.

**3. The move between screens** (today every change is a hard cut; the 120 ms shots below are already the end state)
- Forward (hub → screen, list → item): the new screen slides in 24 px from the inline end and fades in, 220 ms
  `--wi-ease`; its header plate lands with a small scale (0.92 → 1, 180 ms, 60 ms later).
- Back: the reverse direction, 180 ms.
- From the hub, the tapped piece "opens": the banner or tile scales 1 → 1.06 and brightens for 120 ms before the move,
  so the tap is felt.
- Use the View Transitions API where the browser has it (Chrome Android, Safari 18), a CSS class fallback otherwise.
- Reduced motion and calm mode: a 120 ms crossfade only.

## The screens, most seen first

| # | Screen | How often a child sees it | What clashes with take 4 | Direction |
|---|---|---|---|---|
| 1 | **Every move between screens** | every tap | Hard cut, no sense of going "into" a place or back | The move above |
| 2 | **English map** (`#map`) <br><img src="ui-audit/map.jpg" width="120"> | daily, the main path | Already night sea, good. Header: small round icon buttons (collection, settings) and a separate "מקצועות" pill; the bottom "שלום! / רמה 3" bar repeats the hub's top strip; island labels are flat navy boxes | Shared header (title "אנגלית", stars chip). Drop the bottom bar. Island labels as small slanted plates; the current island's plate gold with outlined text, the hub's "here now" glow |
| 3 | **English island** (`#island/1`) <br><img src="ui-audit/island.jpg" width="120"> | daily | Fits the palette. Title pill and back differ from the hub's; mission stones' labels are thin boxes | Shared header. Stone labels as slanted plates (white for open, gold for current, `--wi-locked` for locked) |
| 4 | **Fraction Bay map + island menu** (`#math`) <br><img src="ui-audit/math.jpg" width="120"> <img src="ui-audit/mathisland.jpg" width="120"> | daily for math | Same as 2 and 3; the level rows are good dark glass but their title style differs | Shared header. Level rows keep the glass, title outlined, the play-type icon in a gold-ringed circle |
| 5 | **Slingshot level frame** ("the balls", קלע השברים) <br><img src="ui-audit/sling.jpg" width="120"> | daily for math; the owner named it | **The biggest jump**: a bright daytime beach in soft pastels after the night hub; the top bar is three small separate icons (hint, stars, ×); the question card is a thin outlined box; the hint pill at the bottom is small | Keep the play area (the game itself), but frame it: the shared header (× as the back button, the stars as the chip), the question in a glossy dark plate with the outlined fraction, the hint as a gold-edged plate. Sky: a dusk tint over the beach (CSS gradient, free) so it is the same world at sunset; a night version of the art later only if the owner wants it (one image, about 1.25 credits, ask first) |
| 6 | **Collection** (אוסף, a hub tab) <br><img src="ui-audit/collection.jpg" width="120"> | weekly; a tab, so one tap away all the time | **Light paper** background, cream panels, a ribbon title: the only non-exam screen still in the old light look | Night background; shared header "האוסף"; the ball bubbles as glossy dark-glass circles with a gold ring when earned, `--wi-locked` when not; the "next ball" note as a gold-edged plate |
| 7 | **Beach Run menu** (`run.html`) <br><img src="ui-audit/run-menu.jpg" width="120"> <img src="ui-audit/run-play.jpg" width="120"> | a few times a week | The menu card is close (dark glass, gold button) but its mode choices are boxy cyan-outlined buttons and the "back to game" link is a pale pill; the play HUD is fine | Mode and speed choices as the hub's slanted white tiles (selected = gold); "רצים!" stays the gold pill; "חזרה למשחק" becomes the shared back button in a header. Play scene and HUD: leave |
| 8 | **Characters** (דמויות, a hub tab) <br><img src="ui-audit/characters.jpg" width="120"> | after each level-up | Fits the palette. Back is the word "חזרה"; locked tiles are flat squares with "רמה n" text | Shared header. Tiles in a slanted frame like the hub's character tab; the chosen one gold; locked ones dimmed with a small lock and the level in an outlined chip |
| 9 | **Class board** (לוח, signed in only) <br><img src="ui-audit/board.jpg" width="120"> | after sessions, signed-in pupils | Plain dark rows; no title plate; the class/grade switch is a different pill style; the pupil's own row is only a thin gold border | Shared header "לוח". Top three as a small podium (gold, silver, bronze slanted plates, each with the pupil's chosen character's thumbnail, first name and letter only); the rest as slanted rows; the pupil's own row pinned at the bottom in gold. The switch as two slanted tiles. Names stay as today (first name + letter) |
| 10 | **Mock exam** (מבחן דמו) <br><img src="ui-audit/mock.jpg" width="120"> | before the exam, then daily for a week | Stays light by the design rule (it should feel like paper). Its header already has a navy pill and a round back; only the shapes differ | Paper variant of the shared header; the start button stays the gold pill. Nothing else |
| 11 | **Settings** (הגדרות, a hub tab) <br><img src="ui-audit/settings.jpg" width="120"> | rarely | Fits (dark glass panels). Header only | Shared header |

## Order of work (for the engineer)

1. The shared header + back + move (one CSS block and one helper in `main.js`'s `go()`), switched on with `?ds=1` like
   the hub. This alone fixes rows 1, 3, 4, 8, 10, 11.
2. Collection to night (row 6).
3. The slingshot frame (row 5) and the map details (row 2).
4. Beach Run menu tiles (row 7), then the board (row 9).

All of it is CSS on art the repo already has: 0 credits. The only optional spend is a night version of the slingshot
beach, which needs the owner's yes first.

# Part 2: the level screens and the prizes (2026-11-30)

The owner: the collection's prizes do not match the game, and "the flow should be the same everywhere". Engineer 1
surveyed every level played to its result (contact sheets A to E in his session, 390 × 844, `?ds=1` + hub), so this
part does not repeat his screenshots; it gives the direction for what he found and the prize plan with its credit
number. His findings, most-seen first:

1. The four English levels in play (sling, listen, read, bridge): a daytime pastel beach with old painted props
   (wooden planks and the old crab on the bridge, white bubbles in listen, a parchment scroll in read) and the old HUD
   (× "יציאה" top left, a lighthouse "רמז" top right, a star pill and dots). Only the prompt box is navy.
2. The result screen: the navy card is fine, but the daytime beach and the old Pitzi sit behind it.
3. Fraction Bay levels: the same as 1 (they use the same backgrounds, `sling1` to `sling5`).
4. The collection's balls are the old painted props (coconut, beach ball, shell, football, orange, gold ball) with a
   lilac lock.
5. The Fraction Bay map header is not the shared one (part 1, row 4).
6. Help is light parchment.
7. The mock exam stays light (the design rule; the lead is asking the owner).

## The stage: one night world for every level

| Old (in `assets/sp/`, `assets/bg/`) | Where | Becomes | Cost |
|---|---|---|---|
| Daytime beaches `sling1` to `sling5`, `listen`, `read`, `bridge` | every level, English and Fraction Bay | **Night versions of the same eight pictures**: the same composition and props on each island's beach (the goal and guitar on island 1, the bottle in read, the two cliffs of the bridge), redrawn in the take-4 style: night sky, moon, glowing teal sea, lantern light, glossy 3D. Made with the old picture as the layout reference, so nothing in the levels moves. Until they exist: the CSS dusk layer engineer 1 is building (the picture at `brightness(.55) saturate(1.15)` under a navy-to-teal gradient) | 8 × 1.25 = **10** |
| Old crab `crab_wave`, `_happy`, `_oops`, `_listen`, `_star`, `_walk` | sling, listen, the bridge, the result | **The new Pitzi**, already made (`assets/al/pitzi/`): the same six poses with the same names, so it is a path swap | 0 |
| Wooden planks `plank_0` to `plank_4` | the bridge's answer tiles | The hub's **slanted white tiles** (`.tb` shape: white to `#D9E6F7`, navy keyline, 3 px navy drop); a right answer turns gold and "lands" in the bridge with the existing motion; a wrong one shakes and goes `--wi-fix` | 0 (CSS) |
| White bubbles `bubble_0` to `bubble_3` | listen | **Glass orbs** in CSS: a dark-teal radial fill, a 2 px aqua rim, a white highlight at the top left and a soft aqua glow; the word inside in outlined white. A right pop: gold ring burst | 0 (CSS) |
| Parchment `scroll` | read | The shared **dark glass panel** (navy 800 at 88 %, gold edge, `--wi-r-lg`) with the text on it; the highlighted word in gold | 0 (CSS) |
| `pill_*`, `label`, `sign`, `ribbon` | question boxes, labels, titles | The slanted **navy plate** with a gold edge (the header's title plate) | 0 (CSS) |
| Balloons `balloon_0` to `balloon_3` | the slingshot targets | **Glossy balloons** in the night palette (aqua, gold, magenta, azure) with a small glow, transparent | 4 × 1.25 = **5** |
| Slingshot `fork` | sling | A **glossy wooden slingshot** with a gold band, transparent | 1.25 |
| `star`, `star_off`, `lock` | stars, locks | `assets/al/ui/star` (off: the same art at `grayscale(1) brightness(.5)`), `assets/al/ui/lock` | 0 |
| `trophy`, `chest` | level end, island end | A **glossy trophy** and a **treasure chest** in the night style, transparent | 2 × 1.25 = **2.50** |

**The HUD** (engineer 1's plan, agreed): the shared 48 px round back at the inline start (× for "leave the level"), a
round hint button with the lightbulb at the inline end, the stars as the hub's `.chipx`, and the progress as take 4's
dots. The question in the slanted navy plate with outlined text.

**The result screen**: the level's own night backdrop, blurred (`blur(10px) brightness(.6)`), the pupil's chosen
character (their waist-up portrait from `assets/al/avhero/`) rising behind the navy card instead of the old crab, the
stars landing one by one (gold, a small burst each), the new Pitzi small at the card's corner. The buttons as today:
the gold pill and the navy-glass secondary.

## The prizes

**What exists**: 6 balls (`BALLS` in `js/data.js`), unlocked by total stars: coconut 0, beach ball 5, shell 12,
football 20, orange 30, gold ball 45 (66 stars in all). The chosen ball is the slingshot's ammunition, so a prize is
used, not only shown. Keep the 6 objects, their names and thresholds: pupils already own some, and changing what they
earned would feel like losing it.

**New look**: each ball redrawn as a chunky glossy 3D object in the night palette: strong rim light, a white highlight,
a soft coloured glow under it, a 3 px navy outline so it reads on any background; transparent; one style reference for
all six so they are a set. The gold ball gets a slow shimmer (CSS).
- In the collection: on a dark-glass shelf, each in a round gold-ringed socket; locked ones are **the same art** as a
  dark silhouette (`brightness(0)` at 40 %) with `assets/al/ui/lock`, and the stars still needed in an outlined chip
  ("עוד 4 ★"); the chosen ball sits in a gold socket with a small "בקלע" plate.
- **The moment it is won** (after the star award that crosses a threshold): the screen dims, the **same object** grows
  from the middle with gold rays behind it (CSS), "כדור חדש!" in an outlined gold plate, then it shrinks and flies to
  the collection tab (or its socket if the collection is open). One object, one look, from the win to the shelf.
- Optional, the owner's choice: two more prizes for the top of the range, so the last 21 stars also lead somewhere:
  a **rainbow ball** at 55 and a **star ball** at 66.

**Cost**: 6 balls × 1.25 = **7.50**; the two optional ones 2 × 1.25 = 2.50.

## Order of work (part 2)

1. 0 credits, now (engineer 1): the HUD, the CSS dusk layer, Pitzi path swap, planks → tiles, bubbles → orbs,
   scroll → panel, plates, stars and locks, the result screen layout.
2. The prizes (the balls, 7.50, or 10 with the two new ones) and the win moment: the owner named the prizes first.
3. The night backgrounds (10) and the level props (balloons, slingshot, trophy, chest: 8.75).

All new art together: 26.25 credits (28.75 with the two new prizes), with retakes a ceiling of about **35**. Nothing is
generated before the lead confirms the number with the owner.
