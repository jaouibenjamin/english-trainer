# The daily review, "החזרה של היום" (PR-C: built behind `?learn=1`)

A short daily session of the items the pupil is about to forget, the ones their history (`docs/features/hist.md`) says
are due. It is built on the history only: nothing new is saved, nothing is sent. **For the designer and the owner to
look at before anything is built.** Open questions are at the end.

## Who sees it
A device switch, `?learn=1` (`?learn=0` removes it), on the owner's devices and the Trial class only, as `?hist=1`.
`?learn=1` also switches the history on (a review without a history has nothing to show). The live class sees nothing.

## What is picked (at most 10 items, `REVIEW_MAX` in `js/hist.js`)
1. **Due:** items whose due day has come (`dueList`), the most fragile first (lowest box, then the longest overdue).
2. **Weak:** if fewer than 10 are due, items at box 0 or 1 that are not due yet, the lowest first.
3. **New:** one or two items never answered: a word of an open island, a skill of an open Fraction Bay island.
- Only what the pupil has open: words of open islands, Fraction Bay skills of open islands, mock and Beach Run items
  already in the history (they were seen).
- A pupil away for three weeks still gets 10, the most fragile first; the rest stay due for the next days.
- **Fewer than 3 items** in all: no session today (the card says so, below).

**Order: mixed.** Words, exam items and fractions take turns; never 3 of the same kind in a row (interleaving is the
point of the session). Within a kind, the order above.

## A session (about 5 minutes; no timer, no hearts, it cannot end in failure)
- One item per screen; the shared header with back (docs/UI_AUDIT.md) and the progress as **"3 / 10"**, never a score.
- **Right the first time:** a short "זוכרים!" and on to the next. Only the first answer to an item goes into the history
  (`recordAnswer`, once per item), as in the levels.
- **Wrong:** the right answer is shown with its explanation (the item's own tip or `why`), "לא נורא, נחזור על זה עוד
  מעט", and the item comes back 3 items later, once (as Beach Run does). Wrong again: the answer is shown, and on.
- Leaving in the middle loses nothing: what was answered is already in the history.

## What a child sees, per kind
- **A word (`w:`):** the English word, big, with its recorded clip (🔊, `say()`), and 4 Hebrew meanings to choose from
  (the other three from the same island); every other word the other way (the Hebrew meaning, 4 English words).
  A word already at box 2 (3 to 9 letters) is asked as recall instead, see "As built (PR-D)".
- **An exam or Beach Run item (`x:`):** drawn as the mock exam's practice draws it (picture, sentence, options or the
  typed field), with its tip after the answer.
- **A fraction skill (`m:`):** a new exercise of that skill (`add-mm-c` → `add('mm', true)`), with 3 answers to
  choose from: the right one and two of its known slips. A wrong pick shows the slip's own `why`; a second wrong shows
  the worked steps.

## The words (Hebrew copy, one neutral form; for the designer to polish)
| Where | Text |
|---|---|
| Hub card, items due | **החזרה של היום** · 8 שאלות · 5 דקות |
| Hub card, nothing due | **אין חזרה היום** · הכול זכור! אפשר לשחק חופשי |
| Title / subtitle | החזרה של היום / 5 דקות, כדי שמה שלמדתם יישאר בראש |
| Right | זוכרים! |
| Right, and the item is now mastered (box 3, two days) | המילה **goal** כבר שלכם! זכרתם אותה גם אחרי כמה ימים 🌟 |
| Wrong | לא נורא, נחזור על זה עוד מעט · (under the answer) המילה תחזור בעוד 3 שאלות |
| End | סיימתם את החזרה של היום! · **8 / 10** · זכרתם בפעם הראשונה · מחר מחכות לכם עוד 4 שאלות |
| Buttons | מתחילים · הבא · חזרה לבית (new look) / חזרה למפה (old look) |

Polished by the designer on 2026-11-30 (mock: `docs/mock/review.html`): "פריטים" became "שאלות" (a child's word);
the card says how long it takes; the subtitle covers fractions too ("מה שלמדתם", not only "המילים"); the mastery line
says the word is theirs now; the end shows the number big as "8 / 10" with the line under it; the button goes back to
the hub in the new look. One neutral plural form throughout, as in the spec.

## Where it is entered
- **The hub** (new look): the card "המיקוד להיום" becomes the review's card, with the number of items. Tapping it opens
  `#review`.
- **The map** (old look): the same card in the map's dock.
- Nothing else changes on either screen; with the switch off, both are exactly as today.

## Tests (with the code)
`tests/review.py`: the session at 360×740, 390×844, 412×915 and a laptop, the switch on and off (off: no card, no
`#review`, nothing loaded), screenshots; the pick (due first, at most 10, never 3 of a kind in a row); one history
update per item; a session with every answer wrong still ends on the end screen.

## Defaults (the lead's, 2026-11-30; the owner can change any of them)
All in `RV` at the top of `js/review.js`, except the session's length (`REVIEW_MAX` in `js/hist.js`).

| Question | Default | Where |
|---|---|---|
| Points | the levels' own: 10 right the first time, 4 right on its return, nothing wrong; through `award()` (words through `mark()`, as the levels) | `js/review.js` |
| Once a day? | yes; after it the hub's card says "אין חזרה היום" and `#review` goes back | `S.rv` (the device's record only, never saved to the backend) |
| New items per session | one | `RV.fresh` |
| Words both ways | yes, every other word Hebrew → English (no voice button then: it would say the answer) | `RV.bothWays` |
| The mastery moment | the line on the end screen only, no animation | `js/review.js` |
| Questions per session | at most 10 | `REVIEW_MAX` |

## As built (PR-C)
- `js/review.js` and `css/review.css` are fetched only on a device with `?learn=1`, by the hub's card and `#review`;
  nothing of them is on any first load. `?learn=1` also switches the history on; both switches leave the address.
- The hub's card takes the place of today's focus (not of the "choose a character" card); the count is in its text,
  no badge (our rule: no red dots). Entry from the hub only.
- Exam items in the review are the mock's choice questions (pictures, sentences, numbers); the other kinds (word
  order, reading, typing) wait. A word's question has no example sentence yet (the content has none).
- The end screen shows the star (the mock had the hero; the pupil's own character can come with the motion designer).
- No start screen: the hub's card opens the first question at once (one tap fewer for a child; the spec had a title
  and "מתחילים"). Review of #217, S5.
- The hub draws its focus card first and swaps in the review's card when `js/review.js` answers; with too little to
  review (fewer than 3 questions) the focus card stays; after today's review the card says "אין חזרה היום".
- A question that cannot be made (content gone since it was answered) is left out and not counted.
- A fraction wrong again on its return shows the worked steps ("כך פותרים:").
- `?hist=0` does not switch the history off while `?learn=1` is on (the review needs it); `?learn=0` first.

## As built (PR-D): recall with letter tiles
- A word at box 2 or more whose English is one word of 3 to 9 letters is asked as recall: "איך כותבים באנגלית?" under
  its Hebrew meaning, the 🔊 button (the first hint: the clip is not played by itself, as the Hebrew to English
  choice hides the voice), its letters as mixed tiles (lower case, as `js/scramble.js`). A keyboard types them too.
- A wrong letter is not placed: the tile shakes, "האות הבאה היא לא x". Two wrong in a row: the right tile glows. After
  3 wrong letters: "תראו לי", which writes the word (the tiles and the hint line go; the help box, not the red one).
  The numbers are in `RV` (`glow`, `showMe`, `spell`).
- In the history (`mode:'r'`): spelled with no wrong letter, right the first time (climbs past box 2, 10 points,
  "כתבתם בעצמכם! זה הכי חזק לזיכרון"); spelled with wrong letters on the way, right but not first (keeps its box, one
  more wrong in the history only: the word's knowledge and counts in the record are left as they were; comes back once,
  4 points if right on its return); "תראו לי", wrong (2 boxes down, comes back once).
- Everything else in the review stays a choice (`mode:'c'`), capped at box 2 (`docs/features/hist.md`).

## Open questions (answered by the defaults above; kept for the owner)
1. **Points:** none in the review for now (docs/LEARNING.md: points change last, only with the owner's yes), or the
   levels' own 10 / 4?
2. **Once a day, or again?** A second session the same day would only have weak and new items.
3. **New items per session:** one, two, or none (review only)?
4. **Words both ways** (English → Hebrew and back), or English → Hebrew only at first?
5. **The mastery moment:** a line only, or a small animation (the motion designer)?
