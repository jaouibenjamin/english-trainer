# The home screen by the time of day

The owner's ask (2026-11-30): the hero's backdrop follows the time on the pupil's own device. Morning shows sun, the
afternoon a sunset, the evening night. The device's local clock only (`new Date().getHours()`); nothing is sent or
stored. Art: `assets/al/hero/` (cap H in `docs/ART_LEDGER.md`).

## Which set, when

| Local time | Set | Files |
|---|---|---|
| 05:00 to 15:59 | morning | `<hero>-day.hf_….webp` (poster), `<hero>-day-loop.hf_….mp4` |
| 16:00 to 18:59 | sunset | `<hero>-sunset.hf_….webp`, `<hero>-sunset-loop.hf_….mp4` |
| 19:00 to 04:59 | night | the existing `<hero>.hf_….webp`, `<hero>-loop.hf_….mp4` |

The heroes: girl-braids, boy-cap, girl-ponytail, girl-curls, girl-glasses, boy-blond, boy-scarf, boy-curls, fox, cat.
girl-braids' night loop becomes `girl-braids-ball-loop.hf_….mp4` (the ball juggled up into view above the menu, the
owner's ask); her old night loop stays as a fallback until the owner has seen it.

The set is chosen when the hub opens (no switch mid-visit). The other 20 characters keep their still in a glow, as
today.

## Playing

- Every loop is 4.5 s, 1080 x 1920, muted, and plays once when the hub opens (as now).
- On `ended`: fade the video out over 300 ms to its poster (the owner noticed characters frozen mid-move or with eyes
  closed on the last frame). The poster is the clean still with the eyes open.
- Reduced motion, calm mode, data saver or a slow connection: the poster only, as now.
- Behind the flag the hub already uses; the live class sees nothing until the owner ships it.
