# Art ledger: Arcade Lagoon

Owner's cap for all art and sound of the new look: **450 credits** until 2026-11-25, now **750** (below). Tool: the owner's own
Higgsfield account, existing credits only. Every batch is quoted with the estimate tool first; "charged" is what the
account was charged for the batch. Files and their job ids: `assets/al/sources.tsv`. No account balance is written here.

**Budget raised to 750 (300 more) by the owner on 2026-11-25** ("קח 300", in the lead's session). The lead split the
new 300 into hard caps so one item cannot eat the others; each cap stops its item, and every spend still waits for the
owner's approval in the designer's session (briefs: `docs/ART_QUEUE.md`):

| Cap | For | Credits | Status |
|---|---|---|---|
| (spent before the raise) | everything up to batch k9, the welcome film included (k8, k9 are in the film's PR) | 448.69 | the film is locked at its current version: no more generation on it without a new, separate number from the owner |
| A | the secret-picture grid and its clips for the pupil sign-in (`docs/SIGNIN.md`) | 25 | approved by the owner on 2026-11-26; **11.95 charged, 13.05 left** (batches l1, l1b) |
| B | Fraction Bay islands in the new look, with locked versions | 20 | approved by the owner on 2026-11-26; **2.00 charged, 18.00 left** (batch l2) |
| C | ten more avatars with their tap animations | 45 | approved by the owner on 2026-11-26; **44.00 charged, 1.00 left** (batch l3) |
| D | held: walking characters 25, two new subject worlds 100, reserve 86 | 211 | only on the lead's word; **167.72 used**: the teaser music (batch l8, 8.72);: the waist-up hands test (batch l4, 14.50), option 2 for all 30 characters (batch l5, 109.50, working cap 125) and the welcome film's laughing shot redone (batch l6, 35.00, ceiling 48 approved by the owner on 2026-11-29), 52.00 left |
| E | ten signature hero loops for the home screen (full-height still + 5 s full-body loop, upscaled to 1080), `docs/mock/hub.html` | 400 | approved by the owner on 2026-11-29 (first 250, raised to 400 the same day: "use it for quality"); **243.50 charged, 156.50 left** (batch l7: all ten; l7b: the cat retake; l9: tab icons and banners; l9c: science and language banners; l9d, l9e, l9f: UI audit part 2 art; l10, l10b: path walkers) |
| F | island path exploration: how a character should walk the path (tilted and angled dioramas, toy sprites, a green-screen walk cycle, a rigged 3D model, chained grok legs for girl-braids, the fox's first legs) | 153 | spent on 2026-11-29 on the owner's asks, before a cap was set; recorded here afterwards at the lead's word. **about 153 charged** (batch l11); itemised from the session's quotes, the account's transaction list could not be read |
| G | island path walk for 6 characters: the Fraction Bay diorama and 5 walking legs per character (`docs/PATH_WALK.md`) | 230 | the owner chose 6 characters on 2026-11-29; the lead's ceiling 230 includes the fox's and the girl's first legs (in F); **137.50 charged** (batch l12) |
| H | the home screen by the time of day on the device: a morning and a sunset version of the ten hero stills and loops (night is the existing set), and girl-braids' ball loop | 300 | approved by the owner on 2026-11-30 in his own words to the lead ("מאשר 300 לבוקר ושקיעה"); **245.50 charged** (batches l13, l14) |

Batches after the raise:

| Batch | Cap | What | Model, settings | Jobs | Quoted | Charged | Cap total |
|---|---|---|---|---|---|---|---|
| l1 | A | 20 secret pictures as 5 sheets of 4 (all used, no retake), and 22 voice clips with the preset voice Kaia (2 lines, 20 names), plus 13 retakes of names that speech recognition misheard (8, 2, then 3 after the lead's review; 6 used); all clips levelled to -16 LUFS locally | gpt_image_2_5 high 1:1, style reference: the bolt icon (5 x 1.25); text2speech_v2 elevenlabs, preset voice (35 takes) | 40 | 32.50 (5 x 1.25 + 35 x 0.75) | 11.50 (6.25 + 35 x 0.15) | 11.50 of 25 |
| l1b | A | ענבים re-recorded three ways after the owner's listen (the take used sounded wrong to him); the one spelled with א is used | text2speech_v2 elevenlabs, preset voice (3 takes) | 3 | 2.25 (3 x 0.75) | 0.45 (3 x 0.15) | 11.95 of 25 |
| l2 | B | Four Fraction Bay islands (round with a cove; two halves and a bridge; a lagoon cut out; the terraced last island), all used; locked versions made here | gpt_image_2_5 medium 1:1 transparent, style reference: English island 1 (4 x 0.5) | 4 | 2.00 | 2.00 | 2.00 of 20 |
| l3 | C | Ten new characters (hedgehog, koala, raccoon, capybara, otter, flamingo, zebra, badger, kangaroo, eagle (briefed as a griffin)), all used; their 2 s tap animations, 10 + 3 retakes (zebra, kangaroo, badger showed teeth); badger, griffin and flamingo trimmed and played forward and back | gpt_image_2_5 medium 1:1, style reference: the penguin portrait (10 x 0.5); grok_video 2 s 1:1, start image the portrait (13 x 3) | 23 | 44.00 | 44.00 | 44.00 of 45 |
| l4 | D | Waist-up hands test for the character sheet (`docs/AVATAR_CHARACTER.md`, option 2 on three characters), approved by the owner on 2026-11-26: waist-up stills of boy-cap, girl-ponytail, raccoon (the two kids redone closer), and their gestures (crossed arms, fist pump, "shh"; the fist pump redone, its first take showed teeth). Not in the game: preview only | gpt_image_2_5 medium (5 x 0.5); grok_video 2 s (4 x 3) | 9 | 14.50 | 14.50 | 14.50 of 15 (test) |
| l5 | D | Option 2 for all 30 characters, approved by the owner on 2026-11-26 (`docs/AVATAR_CHARACTER.md`): 27 waist-up stills from the approved portraits (none redone; the 3 of l4 reused), 27 sign-off gestures + 5 retakes (cat, shark showed teeth; zebra opened its mouth; kangaroo left the frame twice), added next to the approved set in `av/` and `avanim/` (nothing deleted or rewired until the owner approves) | gpt_image_2_5 medium 1:1, reference: the character's portrait (27 x 0.5); grok_video 2 s 1:1, start image: the waist-up still (32 x 3) | 59 | 109.50 | 109.50 | 109.50 of 125 (working cap) |
| l6 | D | Welcome film, the owner's fix (approved 2026-11-29, ceiling 48): the laughing shot and the turn to the island as ONE new 10 s shot, all four children in frame throughout (the old clips cL3 and cI3 lost the girl at the frame edge); 2 takes (the first raised the island too early: unused), the second upscaled to 1080p and retimed locally; replaces output 11.2 to 21.2 s, the sound mix unchanged. Jobs: start frame (upload) bb4cb1cf, take 1 43889f44 (unused), take 2 f0922a22 (used), upscale fb17278c | grok_video 10 s 9:16 (2 x 15); topaz_video 1080p (5) | 3 | 30.00 + upscale (no quote offered) | 35.00 | 35.00 of 48 |
| l7 | E | Signature hero loops for ten characters (the 8 kids, fox, cat; moves per `docs/AVATAR_CHARACTER.md`, list checked by the lead): 10 full-height stills (references: each waist-up still and portrait), 15 loops of 5 s (10 used; retakes: girl-braids x2 (the ball vanished, then grew in the air), girl-ponytail (no flip), boy-curls x2 (drawn motion lines), and one unused pilot take), 12 upscales to 1080; each cut to a seamless 4.5 s loop here, posters from the stills. Strips: `docs/mock/hero-loops-strips.jpg` | gpt_image_2_5 high 9:16 (10 x 1.25); grok_video 5 s 9:16 (15 x 7.5); topaz_video 1080p (12) | 37 | 125.00 + upscales | 158.00 | 158.00 of 400 |
| l7b | E | Cat loop retake, asked by the lead before merging #172: the first take (6a93196a) changed the moon and lit the horizon mid-loop, so every restart jumped; one retake with the background locked (19965773), upscaled (e7e83ce8), cut to the same seamless 4.5 s loop. The poster (the still) is unchanged and matches its first frame | grok_video 5 s 9:16 (1 x 7.5); topaz_video 1080p (1) | 2 | 10.25 | 10.50 | 168.50 of 400 |
| l8 | D | "Coming soon" teaser music for the owner's meeting with the teacher (the lead's brief, at most 15): one original instrumental track, 26 s, mysterious start and a beat drop (the teaser itself is made from existing art; not in the repo) | elevenlabs_music_v2_5, 26 s, instrumental | 1 | 8.72 | 8.72 | D 167.72 |
| l9 | E | Home screen tab icons, the owner's notes on the hub (illustrated, glossy): two sheets of five (board, characters, home, collection, settings); the second chosen, cut to `docs/mock/hub2/` | gpt_image_2_5 high 16:9 (2 x 1.25) | 2 | 2.50 | 2.50 | 171.00 of 400 |
| l9b | E | Home screen take 4 (the owner's reference screenshot, format only): two feature banners, English (girl-curls with flying letters) and Math (fox with fraction pieces), made with each character's hero still as reference; `docs/mock/hub2/ban-*.webp` | gpt_image_2_5 high 16:9 (2 x 1.25) | 2 | 2.50 | 2.50 | 173.50 of 400 |
| l10 | E | Path walkers, batch 1 (the lead's brief: a full-body figure that hops stone to stone on the island path): the 10 hero characters, each made with its hero still as reference, transparent background, 3/4 view facing right; trimmed and fitted to 192 x 256 here, 11 to 16 KB each; `assets/al/walk/` | gpt_image_2_5 high 3:4, background transparent (10 x 1.25) | 10 | 12.50 | 12.50 | 186.00 of 400 |
| l10b | E | Path walkers, batch 2: the other 20 avatars, each made with its waist-up portrait as reference (legs and feet drawn by the model), same settings and fitting as l10, 15 to 24 KB each; no retakes | gpt_image_2_5 high 3:4, background transparent (20 x 1.25) | 20 | 25.00 | 25.00 | 211.00 of 400 |
| l9c | E | Home screen with four subjects (the owner, via the lead): two more banners in the style of l9b, Science (girl-glasses) and Language (boy-scarf), each made with the character's hero still and ban-en as references, 2 takes each (the flask and the storybook used; the telescope 4ddf7a50 and the calling-out 41896435 unused); `assets/al/hub/ban-science`, `ban-language`; mock `docs/mock/hub4.html` | gpt_image_2_5 high 16:9 (4 x 1.25) | 4 | 5.00 | 5.00 | 216.00 of 400 |
| l9d | E | UI audit part 2, group 1 of 3 (the lead's go, ceiling 33 for the three groups): night versions of the eight level backgrounds (sling1 to sling5, listen, read, bridge), each made from the old daytime picture as the layout reference and the girl-braids hero still for the style; all used, no retakes; `assets/al/bg/level-*` | gpt_image_2_5 high 9:16 (8 x 1.25) | 8 | 10.00 | 10.00 | 226.00 of 400 |
| l9e | E | UI audit part 2, group 2 of 3: the level props in the new look, four balloons (aqua, gold, magenta, azure), the slingshot, the trophy, the treasure chest; the star icon as style reference; all used, no retakes; trimmed and fitted to 384 px; assets/al/level/ | gpt_image_2_5 high, background transparent (7 x 1.25) | 7 | 8.75 | 8.75 | 234.75 of 400 (with l9d on its own branch) |
| l9f | E | UI audit part 2, group 3 of 3: the six collection prizes redrawn in the new look, the same objects, names and star thresholds (coconut, beach ball, shell, football, orange, gold ball); the star icon as style reference, the beach ball as reference for the gold ball's retake (the first, 155fe2bb, read as a flat coin: unused); trimmed and fitted to 384 px; assets/al/prize/. The two optional prizes at 55 and 66 stars were not made (a game-rule change, for the owner and the learning owner) | gpt_image_2_5 high, background transparent (7 x 1.25) | 7 | 8.75 | 8.75 | 243.50 of 400 (with l9d and l9e on their own branches); part 2 in all 27.50 of the lead's 33 |
| l11 | F | Island path exploration (the owner's notes, one after another): dioramas of the English island, straight then tilted then angled and turned 35 degrees right (the last one, 46e7bf24, kept as `assets/al/path/island-english`); toy sprite sheets; green-screen walk cycles; a rigged and animated 3D model (the owner: it looked bad and walked backwards); girl-braids' route as three chained 5 s legs (0ff505c5, eabfd864, d856294c, replaced by l12); the fox's first legs (two zoomed in and grew the fox: unused) and its locked-camera legs a3717961, 32462784, 4365e356 (the first leg 3, fe31a50b, walked down the path: unused). Itemised: dioramas and sprites 11.25, 3D model 39.25, walk cycles 15, girl's route 52.50, fox 35 | gpt_image_2_5 high; image_to_3d (Meshy) textured, rigged, animated; grok_video 5 s 9:16; cinematic_studio_video_v2 5 s 9:16 std, start and end key frames | not counted | about 153 | about 153 | F 153 |
| l12 | G | Island path walk, 6 characters (girl-braids, fox, girl-curls, boy-cap, boy-curls, cat): the Fraction Bay diorama in the English diorama's camera and light, 2 takes (85edeeb4 used, 0ce54d2d unused); key frames made here by placing each character's walker sprite on each stone; English legs 12, 23, 34 for 4 characters plus girl-braids again (her l11 legs drifted the camera and weighed 1.5 to 1.9 MB) and Fraction Bay legs 12, 23 for all 6: 27 legs, all used, no retakes (each checked for one character, forward only, still camera); re-encoded here to 540 x 960, 0.25 to 0.47 MB | gpt_image_2_5 high 9:16 (2 x 1.25); cinematic_studio_video_v2 5 s 9:16 std, start and end key frames (27 x 5) | 29 | 137.50 | 137.50 | G 137.50 of 230 (with the fox and the girl's first legs in F: about 225) |
| l13 | H | Time-of-day sample on girl-braids (the owner's asks: the background follows the device's time; the ball must be seen above the menu): a morning and a sunset still from the night still (a22a5e07, c2c3b0bf), three ball loops, night, morning, sunset (3936da6f, 3daca605, 1bba3f10); all used | gpt_image_2_5 high 9:16 (2 x 1.25); grok_video 5 s 9:16 (3 x 7.5) | 5 | 25.00 | 25.00 | H 25.00 of 300 |
| l14 | H | Time-of-day set for the other nine heroes: a morning and a sunset still each from the night still (18), the night loop's own move on each (18 loops), all used, no retakes (each strip-checked: one character, still camera, back to the start pose); then 21 upscales to 1080 (the 18 and girl-braids' three); loops cut to 4.5 s, posters fitted to 1080 x 1920 | gpt_image_2_5 high 9:16 (18 x 1.25); grok_video 5 s 9:16 (18 x 7.5); topaz_video 1080p (21 x 3) | 57 | 220.50 | 220.50 | H 245.50 of 300 |
| l15 | H | Hero loop fixes (the owner, 2026-12-03): girl-ponytail night (backflip hung upside down), girl-glasses morning (two pairs of headphones), boy-cap night, morning and sunset (the finger-spun ball replaced by a toss and catch with a friendly grin); each made from its existing hero still, one take each, strip-checked (no doubled props, no frozen frames, ends on the poster pose); upscaled to 1080, cut to 4.5 s. girl-ponytail morning done 2026-12-06 (owner approved the 3-credit upscale) | grok_video 5 s 9:16 (6 x 7.5); topaz_video 1080p (5 x 3) | 12 | 63.00 | 63.00 | 688.93 credits left |

The voice quote (0.75 a take) is above what the account charges (0.15); the cap is counted on what was charged. The
quote alone would have crossed cap A with the retakes; next time the retakes are quoted at 0.15 only after checking
the account's charge for the first take.

| Batch | What | Model, settings | Jobs | Quoted | Charged | Running total | Left of 450 |
|---|---|---|---|---|---|---|---|
| a | 20 character portraits (8 animals, 4 robots / helmets, 4 girls, 4 boys) + 2 redos | gpt_image_2_5, medium, 1k, 1:1, style reference: the approved picker frame | 22 | 11.00 | 11.00 | 11.00 | 439.00 |
| b | Pitzi in the new look, 6 poses (wave, happy, listen, oops, star, walk) | gpt_image_2_5, medium, 1k, 1:1, transparent | 6 | 3.00 | 3.00 | 14.00 | 436.00 |
| c | World map background (no islands), 2 subject islands, 3 "not open yet" islands | background: high, 9:16; islands: medium, 1:1, transparent | 6 | 3.75 | 3.75 | 17.75 | 432.25 |
| d | Island path backdrops, English and maths | gpt_image_2_5, high, 1k, 9:16 | 2 | 2.50 | 2.50 | 20.25 | 429.75 |
| e | Mission stones (done, current, locked), HUD icons (star, bolt, lock, focus, gear, sound on / off) | gpt_image_2_5, medium, 1k, 1:1, transparent | 9 | 4.50 | 4.50 | 24.75 | 425.25 |
| g | Review fixes: robot portrait redone, Pitzi "listen" redone, world map sea from above | portrait and pose: medium, 1:1; sea: high, 9:16 | 3 | 2.25 | 2.25 | 27.00 | 423.00 |
| f | Sound: 2 island themes x 2 takes (30 s each, 4.36), 3 signature sounds x 2 takes (3 s each, 0.44) | elevenlabs_music_v2_5, instrumental | 10 | 20.08 | 20.08 | 47.08 | 402.92 |
| h | The six English map islands redrawn in the night-sea style; the map sea with quiet details (whale, lantern boats, lighthouse, jellyfish); painted frames: panel, gold button, HUD pill (9-slice) | islands and frames: gpt_image_2_5, medium, 1k, transparent, style reference: the English island of batch c; sea: high, 9:16, reference: the batch g sea | 10 | 5.75 | 5.75 | 52.83 | 397.17 |
| i | Character animations: 2 s per character, played once on tap (20 used); sample first (fox), then 19, then two retakes | grok_video, 2 s, 1:1, start image: the character's portrait (batch a/g) | 22 | 66.00 | 66.00 | 118.83 | 331.17 |
| i2 | Character animations, lead's frame review: retakes of penguin, fox, owl (one each); penguin and fox used, owl failed again and gets a CSS tilt-and-bounce instead | grok_video, 2 s, 1:1, same start images | 3 | 9.00 | 9.00 | 127.83 | 322.17 |
| j | Welcome film: 3 animated shots (5 s, 5 s, 2 s) and the Hebrew narration (preset voice Kaia); shots 1, 4, 6 cut here from our pictures | grok_video 720p (7.5 + 7.5 + 3); text2speech_v2 elevenlabs (0.75) | 4 | 23.25 | 23.25 | 151.08 | 298.92 |
| j2 | Welcome film: new narration with the platform's new name (preset voice Kaia, nikud on two words) | text2speech_v2 elevenlabs | 1 | 0.75 | 0.75 | 151.83 | 298.17 |
| j3 | Welcome film: music bed, original, instrumental, 30 s (the platform's own theme, for the film and later the map); one take, used | elevenlabs_music_v2_5 | 1 | 4.36 | 4.36 | 156.19 | 293.81 |
| k | Welcome film v2 (the owner's story, one continuous camera): 4 key images; 4 shots from them (gate used; path, grass, flight unused once he asked for no cuts); 5 chained shots (side, grass, faces, zoom-out, flight); narration and 2 voices for Pitzi's line (one used). Intro cap raised by the owner to 115 | gpt_image_2_5 high 9:16 (4 x 1.25); grok_video 5 s 9:16 (9 x 7.5); text2speech_v2 elevenlabs (3 x 0.75) | 16 | 74.75 | 74.75 | 230.94 | 219.06 |
| k2 | Welcome film v3 (the owner's notes): the island rising from the sea, Pitzi's key image, Pitzi's shot x 2 (the first showed pointed teeth: unused), a closing zoom-out (a second crab appeared: unused; a digital pull-back of Pitzi's last frame instead), one narration line. Intro cap raised by the owner to 140 | grok_video 5 s (4 x 7.5); gpt_image_2_5 high (1.25); text2speech_v2 (0.75) | 6 | 32.00 | 32.00 | 262.94 | 187.06 |
| k3 | Welcome film v4 (the owner's notes): the turn and the island rising in one camera move, Pitzi's key image in the same frame, Pitzi's lip-synced shot x 2 (the first made him a giant: unused). Intro cap raised by the owner to 160 | grok_video 5 s (3 x 7.5); gpt_image_2_5 high (1.25) | 4 | 23.75 | 23.75 | 286.69 | 163.31 |
| k4 | Welcome film v5 (the owner's notes): the laughs (each character its own, no words), the slow rise, Pitzi's leap out of the sea (key image and 6 s shot), the kids' answer and run. Intro cap raised by the owner to 200 | grok_video (5 s x 3 = 22.5, 6 s = 9); gpt_image_2_5 high (1.25) | 5 | 32.75 | 32.75 | 319.44 | 130.56 |
| k5 | Welcome film v6 (the owner's notes): the shocked faces and slower rise, small Pitzi's leap (key image and 6 s shot), the run again with Pitzi small. The owner approved spending within the 450 budget | grok_video (5 s x 2 = 15, 6 s = 9); gpt_image_2_5 high (1.25) | 4 | 25.25 | 25.25 | 344.69 | 105.31 |
| k6 | Welcome film v7 (the owner's notes): laughs with Pitzi peeking from the sea, the shock flowing into the camera turn as the island rises, Pitzi's leap (key image, 6 s shot x 2: the first turned him into a crab with a penguin's face, unused), the run to the same island | grok_video (5 s x 3 = 22.5, 6 s x 2 = 18); gpt_image_2_5 high (1.25) | 6 | 41.75 | 41.75 | 386.44 | 63.56 |
| k7 | Welcome film: the closing line re-recorded, 3 spellings (the take said "לנתני"); checked by speech recognition, the plain spelling used | text2speech_v2 elevenlabs (3 x 0.75) | 3 | 2.25 | 2.25 | 388.69 | 61.31 |
| k8 | Welcome film: a 5 s test of upscaling the finished film to 4K (Topaz, 2160p), to price a sharper sharing version. Not used | topaz_video 2160p, 5 s | 1 | (no quote offered) | 9.00 | 397.69 | 52.31 |
| k9 | Welcome film: the whole film (no title, 36 s) upscaled to 4K for sharing with the teacher; the title is then rendered at 4K over it. The owner asked for it | topaz_video 2160p, 36 s | 1 | (no quote offered; the test priced it about 65) | 51.00 | 448.69 | 1.31 |

Since batch l6 the film is built from a title-less 1080 x 1920 master (the k9 4K master with the l6 shot, sound from the film before it), kept outside the repo, sha256 `25369ba03296966a729e6e50bd772bb16441d01f45e96a22a44851cba71eab43`; the 720 and 540 masters are scaled from it. Before that, the welcome film's title-less master (540 x 982, the source for `tools/intro_film.py`) is kept outside the repo; sha256
before the fade-in `4ec80b21110a97f51b19443b064f37f05d5300acc017b8c25a732085b73f521c`, with the 1 s fade-in now used
`d52f372b003770d7760f70e56d73e658942dd457c4062d0426359057ae31345a`.

Total charged so far: **448.69** of 450. Left: 1.31. (The account charges voice takes less than their quote, 0.15 for most; the ledger keeps the quote, so it errs on the safe side.) (Batches i and i2 together: 75.00, the cap set for the animations; the welcome film, j to k9: 320.86 (the owner approved spending within the 450 budget). Version 1's files, batches j and j2, are spent and no longer used; its music, j3, is reused.)

## Jobs

The first-set portraits (batches a and g) and their tap animations (batches i and i2) were the game's characters
until the waist-up set (batch l5) replaced them. Their 39 files left the repo after the sixth ship (#148), once no live
page could ask for them. The rows below keep the jobs as a record of what was charged; "file removed" marks them.

Batch a (in the file order `assets/al/av/` had; the two not used are marked):

| Subject | Job id | Used |
|---|---|---|
| fox | 13666c83-348b-431b-b04d-d074564ab9fd | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| owl | dc061f6f-695e-4b6c-a996-d0b4e74350d8 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| sea turtle | bd14c2df-0a0c-4503-913a-c618ad758171 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| octopus, first try | c920d9d0-4534-41b0-b2d9-8af3c0efbd99 | no: big lashed eyes, read babyish |
| shark | ebdc7601-0e4f-4db6-b376-84e91dd84f87 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| parrot | 8182976b-36b2-49bf-9bb6-8e79477af20e | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| cat | 98c66024-7444-4d43-b85c-e32596bc0a82 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| penguin | b06fade6-d121-4d46-ba6d-dd434c30f3bc | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| round white robot | 5e24ee72-0163-4447-9719-fbeab2128607 | no: too close to well-known white game robots with a black visor |
| robot, box head | 8e9be566-a832-4ec2-bc0a-46cbbed67678 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| diver, brass helmet | 9ef9220a-3ee3-43b5-b9b8-1dc8cd3e07c3 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| explorer, closed helmet | 947a73dd-7a75-4153-af79-eed8ba753557 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| girl, curls and headband | 038b25bc-891b-4454-8816-30bc402e16d8 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| girl, braids | e3e65a4e-765d-4e6c-a55e-bd82ecfed64a | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| girl, glasses and headphones | 29e62949-8a89-4238-b6b5-82767b20433f | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| girl, ponytail and goggles | 28c64740-7668-4b38-98e4-c4a154e32e30 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| boy, cap | 8963b8c9-566d-48e1-af0b-6821ec7db0f8 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| boy, curls and rain jacket | a05319fb-6024-40fa-83d0-004133d8b41f | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| boy, glasses and vest | b8ec8cff-d393-4d2c-9f4d-a7148f64e7d4 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| boy, bandana | 431de75e-e64b-46fa-a0df-33ddf428cc62 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| robot, lantern (redo) | fb75c13b-cd6a-4301-8a9b-a58550679386 | no: orange and white stripes with one round lens read close to well-known film droids |
| octopus (redo) | b1c753c1-abca-4c2e-9a73-d209ae4faad3 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |

Batch g:

| Subject | Job id | Used |
|---|---|---|
| robot, green diving bell | 6c7fc276-a450-4cc4-930d-e689225044d4 | yes, replaces the lantern robot; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| Pitzi, listen (redo) | 1f234b5a-9ec8-4fcc-b2e2-772bb152ee73 | yes, replaces b9e9501a-74ed-448a-9404-5c28e1127b78 (eyes and mouth did not match the other poses) |
| sea from above | f6e9010a-f742-47cc-a849-a034fbb86389 | yes, the world map background; the horizon picture stays for the title screen |

Batch f, sound. The takes were chosen by measurement (even loudness over the 30 s, clean start and end), not by ear:
nobody has listened to them yet. **The owner or the lead must listen before any of it reaches pupils.**

| Sound | Job id | Used |
|---|---|---|
| English theme, take a | 871f8e07-2003-4dfb-b916-9477e1f872c2 | no: loudness wanders (7.7 dB between seconds) |
| English theme, take b | 0d3749f9-5b1f-41eb-9aad-ca3a2c664a3f | yes |
| maths theme, take a | a1f71038-a6ad-43c7-9ee2-3f3b2ccbfc01 | no: drops 14 dB in places and fades at the end |
| maths theme, take b | df140166-4701-433a-91a8-79dfe8618c63 | yes |
| animals, take a | dd0ee639-ca5a-40eb-ab25-1b7207a993b8 | no: 5 s long |
| animals, take b | b7364c03-16fe-42a0-9ef0-b85483a79c8c | yes |
| robots and helmets, take a | 32dd90d2-d557-408b-8a24-8f57e7e6ca18 | yes |
| robots and helmets, take b | 6b9d7e5c-3ff3-4815-9b9c-5a3c65313a5d | no: clips at the peak |
| kids, take a | 6517f4b3-2431-4fc7-9381-2508da43efb2 | yes |
| kids, take b | 4c608dbb-5c2a-47e3-a3a9-488ca4f3644e | no: half a second long |

Themes: mono MP3, 64 kbit/s, 28 s, about 224 KB, levelled to about -24 LUFS so they sit under a voice. Each file starts
and ends at second 15 of the original, with the original end crossfaded into the original start in the middle, so the
loop point is continuous. An MP3 still has a few milliseconds of silence at its edges; the player should crossfade or
use Web Audio to loop without a tick. Signature sounds: mono MP3, 2.4 s, under 20 KB.

Batch h (owner's go-ahead through the lead, about 20 to 30 credits for closing the gap to the concept frames). All ten jobs are used, first try. Locked islands are made here from the same pictures (80 % grey, half brightness, a cool mist), no extra jobs. Nine requests were first sent with a wrong reference id and refused before any job started; nothing was charged for them.

| Subject | Job id |
|---|---|
| island 1, hobbies | f1f77e6e-b4a9-4f6c-9eb3-53faf1fb46d5 |
| island 2, school | 015dc5a7-8cf0-4957-9a08-a0b036734301 |
| island 3, the new home | b74f0f8d-8612-409a-9938-2d53629d4086 |
| island 4, the birthday | 2c5654f8-c012-4de6-ab90-f80dd20c6f40 |
| island 5, presents | 4417a597-d43d-4c75-afbc-86525a35ac92 |
| island 6, treasure | 742bbc3a-52ff-4652-a1c9-b43679ba2e26 |
| sea with details | 17486f52-96ee-4372-9033-9dd45cfa5736 |
| panel frame | 18d17d0b-a2d1-4c77-a6fa-d9e5c3368dca |
| gold button | cc6e3e5f-f91a-4a1a-84fa-df545ab8aa3f |
| HUD pill | 050c516b-9715-499a-b981-3306dd6a4694 |

Batch i (owner's go-ahead through the lead, cap 75 including retakes). Every frame of every take was looked at; the human characters were checked for a changed face, teeth, hands or extra fingers. Two first takes were not used: the owl (it puffed up and the framing jumped in) and the parrot (its crest turned into blue spikes, it stopped looking like its portrait). Each file: animated WebP, 192 x 192, 12 fps, the 24 generated frames plus 4 that fade back to the first, so it ends on the still portrait; 91 to 146 KB.

| Character | Job id | Used |
|---|---|---|
| owl | d2d2b170-25ff-49b5-8d7d-0fcef6ed25d5 | no (lead's frame review): both eyes narrow into a scowl, f13 to f14 |
| turtle | e0c51c5f-6901-4c33-89bb-89313b26215c | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| shark | d982cc13-a6f1-46e8-9d8f-9cca79ccfaf7 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| parrot | 9028e4dd-1693-4a0d-abd8-1a7219bcef28 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| cat | 2d6e7703-b127-467d-a053-b9b8ebd478c2 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| penguin | 52510732-c825-4c1c-a0b5-63d53da3ebfb | no (lead's frame review): pose cut f4 to f5, beak wide open, double image in the fade |
| robot-box | 079ba72f-84f8-488a-b4f2-c2993213ec78 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| diver | 47e0e32c-cfc8-416b-a766-4c9c11c9681d | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| pilot | b554383f-e6e2-447f-814b-a2631f39a0b3 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| girl-curls | 71e97db1-4ff6-4158-b859-fe8aab0c0420 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| girl-braids | dc24c69f-f02f-4a62-8471-3446698fc491 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| girl-glasses | 36896b79-c6e7-4229-9bd4-94bfd3f9e073 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| girl-ponytail | ff0b06a1-c050-406a-bcbf-f839ca4b147c | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| boy-cap | 28e1c89e-fa99-4ede-bd23-61b296bc3900 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| boy-curls | c2d74619-7816-46f9-af65-b8bf92836a8b | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| boy-blond | b6caefca-93f5-4684-ac8a-c5336523c0dd | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| boy-scarf | 29b9100c-d989-49ad-894b-ddcd03be8800 | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| octopus | 719b4000-fc5c-460a-a244-508cc849d7ce | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| robot-bell | c1de682e-ac27-40f8-b210-34792001ae2d | yes; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| fox | 4e6e410f-561b-45c3-92d3-8a7b72309d9a | no (lead's frame review): toothy grin, ears pinned back, ghost ears in the fade |
| owl, first take | cbd4da92-6c26-4777-8b1f-7fc7ed2a9553 | no: puffed up, framing jumped |
| parrot, first take | 73fbce94-1121-405b-82ff-8a1476aee2ff | no: crest turned into blue spikes |

Batches b to e: every job is used, except the first "listen" pose named above; the ids are in `assets/al/sources.tsv` (Pitzi's wave pose,
c2effc24-9597-44ee-9eb7-204c981203c3, was the reference for the other five poses).

Style references (approved frames, made before this ledger, not counted in the cap): world map
339d6b72-d680-4b39-86de-d4927d9cb120, island path 16f37d15-7965-43c3-9666-fb1ee2c49611, avatar picker
b1f0d687-5d18-4811-af95-f2aca8285246, first frame 34b3388f-09b1-4b65-93c7-8b0579be81a4.

Batch i2 (retakes; prompt: closed-mouth smile, small head tilt, one blink or wink, nothing new). Each take's frames were
all looked at. None returns to the starting pose, so the used ones play frames 1 to k and back (ending exactly on the still,
no blended frames):

| Character | Job | Used |
|---|---|---|
| penguin | 37bd5424-72a9-45fd-8b9e-4b44c36d7e3c | yes, frames 1 to 15 and back: smile, tilt, one blink, beak closed; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| fox | ab8ea61d-9a2c-4fe1-beda-89141de05554 | yes, frames 1 to 13 and back: closed-mouth smile, tilt, one wink; file removed after the sixth ship (#148): the waist-up set (batch l5) replaced it |
| owl | 797aa225-841f-4c78-b8ef-7fc1f4e57e95 | no: one eye half-lidded into a side-eye (f7 to f9), then a frowning wink; CSS tilt-and-bounce instead |

Batch j jobs: shot 2 7621ea4f-5457-4816-a8dd-cd722b9e9af3, shot 3 970ab3ba-1efa-4c15-af1b-be2b890a8e29 (start frame: our sea picture, uploaded),
shot 5 d3df4296-1b5f-42b1-9c97-c8a8d09bb4dc, narration b87a763d-1a3c-481d-852e-87d9a69afa0f (replaced). Batch j2: narration 1ec486fb-379a-4ec2-9613-83ddce779343. Batch j3: music c9f440f8-64c5-4dfe-ac0c-db1ae20e57bd.

Batch k jobs. Key images: gate 5f2c23a8-7ac6-4f64-a6f3-ca1152e431a8, path 14f86136-3284-4ec4-b8fe-91dc0954e9a1, grass
c3ab51b6-1bcd-4ade-ab1f-a01102901f13, hill 5195d0a8-38e7-49a4-b517-5dafea99db55 (references: the portraits of girl-braids, boy-cap,
fox, penguin). Shots used: gate d69a525d-1314-4d96-984b-e04c7bd04658, side 95ba6021-a085-4b40-9954-04cff5e7c5da, to the grass
33b2a7ea-c94f-4a53-ac57-522ca9bd26e4 (first 1.8 s only: later frames drift, the penguin loses his goggles), faces
e1b88c79-d744-4a09-8724-6af2218648c1, zoom-out 9f533fd3-72c0-49aa-b65c-8b09bdf03b96, flight f47c0bff-0f28-4752-80da-32d4a42b4992.
Unused: b2acb6fc (path), 4ae25e54 (grass), e6aade1b (hill flight), Pitzi voice Dylan 13bb7b67. Narration dd64b78b-db60-4e55-9e97-e908bb1cd35a,
Pitzi (preset voice Archie) 7e57dcd5-6db4-4210-b861-97ad87358c78. Every shot's frames were looked at: generic illustrated gate, no
signs, names or logos; our four avatars as their portraits; the friends at the gate are generic.

Batch k2 jobs: island rising 43b94f4e-17f5-477e-b88f-fa5d5882b416 (from the faces shot's last frame), Pitzi key image
89744b75-fe4e-4e4c-9982-aa3636e2812f (references: Pitzi's wave pose c2effc24, the hill 5195d0a8, the grass c3ab51b6), Pitzi used
f7ce2658-a46d-4523-8a64-a33ebc88e245, unused 2c24bc12 (teeth) and e34ffa12 (two crabs), narration "ופתאום... מתוך הים עולה אי ענק!"
9e3d099a-f624-4dfb-a1b1-52a711fa9798. The shots' own generated sound is used as the background (no recordings of real children).

Batch k3 jobs: turn and rise a13d3fa0-7c64-4219-83d8-77f472592e21 (from the faces shot's last frame), Pitzi added to its last frame
dd2336d6-710e-4e93-a793-498bfcef58c1 (reference: Pitzi's wave pose), Pitzi speaking fdd4513c-1a7a-407c-83fc-f335f5abeb53 (used; his line
is the shot's own generated voice, not a clone), unused 197e8c49 (he grew to giant size). v3's shots 43b94f4e, 89744b75 and f7ce2658
and the narration line's v3 timing are no longer used.

Batch k4 jobs: laughs e2d71bef-ca94-46a4-b59f-64b44bf67b92, slow rise 70bf74cf-6116-46b1-b3a5-6e4bbdcaa93f, Pitzi leaping key image
e3e5f8d1-9338-4b86-93f6-3ce2ed9c2afe, Pitzi's leap and line 91f4e24c-8574-40a6-a385-e4d435b1f5c0, "Yeah, let's go!" and the run
30220de2-7942-4db5-bb82-9f99b71a615f. All used. v4's shots e1b88c79 (its fox said "break the ice"), a13d3fa0, dd2336d6, fdd4513c are
no longer used.

Batch k5 jobs: shock and slow rise 7c37a49d-aee3-4d11-a0e2-bc8b63dbb8c9, small Pitzi leaping key image 9e3ca1ab-c4ec-48df-8a40-5e5d6f07688a,
Pitzi's leap and line b9285b21-2c2a-42f5-abd2-bfe4f5ca614a, "Yeah, let's go!" and the run 00980a2b-0f5a-4695-b31f-982280cb406b. All used.
v5's 70bf74cf, e3e5f8d1, 91f4e24c and 30220de2 are no longer used. The title fonts (Rubik Bubbles, Rubik Moonrocks) are Google
Fonts under the SIL Open Font License; only rendered pictures of them are in the film.

Batch k6 jobs: laughs and the peek 61679f79-a354-4edb-abce-2831547d829d, shock and rise e0b4570c-6d40-4646-ad80-7edd7efeddd6, Pitzi
leaping key image c70906f9-77f4-4183-9011-a3855d1b53b5, Pitzi's leap and line 525c9966-647b-41e7-8339-a21560ef3c5d (unused:
122e47e5, his face turned into a penguin's), the run e78eef89-88e1-4b0e-ab69-1469ee330bf6. v6's e2d71bef, 7c37a49d, 9e3ca1ab,
b9285b21 and 00980a2b are no longer used.

Batch k7 jobs: b1e4b4c4-8238-4bd1-9f4b-be1a9e838dd5 (used, plain spelling "לניצני אופק"), 720437b1 (nikud, also heard right,
unused), 65fdf0c9 (heard as "הופק", unused). Checked with a local speech-recognition model (faster-whisper medium); a person
still listens.

## Review notes

- No known characters, brands, logos or real people. No pirate or ninja figures (the picker frame's were too close to
  known ones). Nothing religious or national.
- Kids: 4 girls, 4 boys, varied skin tones and hair, drawn as 10 to 11 year olds, no make-up, normal-sized eyes.
- Nothing has writing, letters or digits in it. The speech-bubble stones on the English island are blank on purpose.
- Glow is painted in. Sprites have transparent backgrounds with lossless alpha; faint haze under alpha 14 of 255 was
  removed, and the pale halo around Pitzi's "oops" pose was cut away.
- The open book on the English island backdrop had faint pseudo-writing; its pages were blanked.
- The world map uses the sea from above (`bg/sea`). The picture with a horizon and moon (`bg/world`) is kept for the
  title screen.
