# Island path walk: integration spec

The owner's ask (2026-11-29): on the island path, the pupil's own character really walks from one stone to the next
when a level is done, inside an angled 3D picture of the island. Six characters for now; the others hop as before.
Art: `assets/al/path/`. Ledger: caps F and G in `docs/ART_LEDGER.md`.

## What is in the folder

| File | What |
|---|---|
| `island-english.hf_…_46e7bf24….webp` | the English island, angled diorama, 540 x 965 (the clips' width), 142 KB, 4 stones on the path |
| `island-math.hf_…_85edeeb4….webp` | the Fraction Bay island, same camera and light, 540 x 965, 146 KB, 3 stones |
| `english-<character>-<from><to>.hf_….mp4` | one walking leg on the English island: `12`, `23`, `34` |
| `math-<character>-<from><to>.hf_….mp4` | one walking leg on the Fraction Bay island: `12`, `23` |

Characters: `girl-braids`, `fox`, `girl-curls`, `boy-cap`, `boy-curls`, `cat` (the `av/` ids). 30 clips in total,
5 per character, all in one folder (the credits test allows one level under `assets/al/`). Each clip: 5 s, 540 x 960,
H.264, 24 fps, no sound, faststart, 0.25 to 0.47 MB. Add them to `js/world_art.js` as `path/english-fox-12` and so on.
The camera is locked: every clip starts on the exact picture of the still with the character standing on stone N
and ends on the still with the character standing on stone N+1 (both ends were given to the model as key frames).

The game today uses one backdrop for all six English islands (`bg/english`) and one for all four Fraction Bay
islands (`bg/math`). These two dioramas replace them on the path screen only, so the same clips serve every island
of a world.

## Stones

Positions are the character's feet (bottom centre), in percent of the picture (x from the left, y from the top).
The character's height is in percent of the picture's height; the far stones are smaller.

| World | Stone | x % | y % | scale |
|---|---|---|---|---|
| English | 1 | 44.0 | 66.9 | 1.00 |
| English | 2 | 53.7 | 51.8 | 0.86 |
| English | 3 | 60.2 | 38.3 | 0.76 |
| English | 4 | 71.8 | 25.8 | 0.66 |
| Fraction Bay | 1 | 48.6 | 69.8 | 1.00 |
| Fraction Bay | 2 | 50.2 | 43.1 | 0.80 |
| Fraction Bay | 3 | 61.3 | 22.7 | 0.64 |

Height at scale 1.00: kids 11.7 % of the picture's height, fox and cat 10.8 %. The standing figure is the walker
sprite `assets/al/walk/<character>.…webp`, trimmed to its visible pixels, at that height times the stone's scale.
This is exactly how the key frames were made, so the still with the sprite and the first or last video frame match.

Which stones an island uses (an island with n levels uses the first n stones):

| Island | Levels | Stones | Legs played |
|---|---|---|---|
| English 1 to 5 | 4 | 1 2 3 4 | 12, 23, 34 |
| English 6 | 2 | 1 2 | 12 |
| Fraction Bay 1 to 3 | 3 | 1 2 3 | 12, 23 |
| Fraction Bay 4 | 2 | 1 2 | 12 |

The level stones (done / current / locked, stars, labels) are drawn by the game at the same points, as today
(`js/worldpath.js` `PATHS`); the diorama's own round platforms sit under them.

## Playing a leg

1. On the path screen: the still, the stone buttons, and the character's sprite on the current stone (idle: the
   sprite's existing small breathing bob is fine; no clip plays).
2. A level is done and the next stone opens: preload the leg's clip, then lay it exactly over the still (same box,
   `object-fit: cover`, same position), hide the sprite, play once, muted, `playsinline`.
3. On `ended`: show the sprite on the new stone, hide the video, then pop the new stone's ring (the existing effect).
4. Tapping during the clip skips to step 3.

Fallbacks: if the clip has not loaded within about 1.5 s, or fails, or the device asks for reduced motion
(`prefers-reduced-motion`), skip the clip and use the hopping walker (below). Keep only the next leg preloaded, never
all five.

## The other 24 characters

The hopping walker, as in the current path preview: the character's sprite (`assets/al/walk/`) moves along the path
from stone to stone with a small hop and a squash on landing, scaled by the stone's scale above. It runs on the new
diorama too, at the same stone points.

## Review notes

- No known characters, brands or real people; no writing, letters or digits in the pictures. One character per
  clip, checked frame by frame (strips in the PR); no teeth shown; the camera does not move.
- The Fraction Bay island's props are fraction-themed (a fraction wheel, an abacus, glowing cubes and pyramids);
  nothing has digits.
- Clip and still sizes at ship size: dioramas 142 and 146 KB, clips about 8 MB in total for all 30.

## As built (client engineer 2, 2026-11-29)

- Fraction Bay (2026-11-30, the owner's yes): its four islands open on the same path, on `path/island-math`, with its
  12 clips (`math-<character>-12`, `-23`). The island 4 (the exam) has two levels, so only its leg 1 to 2. Its levels,
  names and sub-lines come from `js/math.js` `pathLevels()` (the same as its list, the exam sheet's own sub-line
  included) and open at `mplay/`. The device remembers its stones under `m1` to `m4` (`wi_walk`), apart from the
  English islands. Its map fetches the diorama, the stones and the path's code ahead when the page is idle (`js/main.js`
  `mathWarm`, `js/islandpath.js` `warm`); `tests/weight.py` counts them apart from the map, as for English. The
  Fraction Bay map does not load `css/avatar.css`, so its island waits for it (and the art, 300 ms at most) before the
  labels are placed; otherwise the list stays for that visit. Flag off: its list as today, nothing of the path fetched.
- On the diorama the level stones are drawn at the stone points above, not at `PATHS` (those are the old backdrop's,
  and do not match the diorama's platforms). An island with n levels uses the first n points, so English island 6 has
  stones 1 and 2. The labels alternate sides, because the stones climb close together, and a label that would cross
  the screen's edge wraps narrower.
- The path's code moved to `js/islandpath.js`, which the map does not load (the flag-on map's weight budget). The map
  fetches it after its own pictures, together with the diorama and the stone pictures, so the island opens on its path
  at once. The clips' paths live in that module, not in `js/world_art.js`, which the map does load.
- A leg's clip plays only for a move of exactly one stone since the last visit. A longer move, a character without
  clips, data saving, a 2g or 3g link, a clip that has not started within 1.5 s or that fails all give the hop. Calm
  or reduced motion: neither, the character is simply on its stone. While the clip plays, the stones, their labels and
  the dotted line step aside; a tap on the clip skips to its end, and leaving the screen tears the video down.
