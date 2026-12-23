# Translation Style Guide

## General rules

- **Item and place names**: Capitalize the first letter of each word (title case).
- **Ellipses**: Always three periods — `...` never more or fewer.
- **Exclamation/question combo**: Use `?!`, not `!?`.
- **Character names in dialogue boxes**: Use a colon after the name for clarity (e.g. `Mokka: ...`). Quotation marks are not preferred since they are not consistently closed in the engine.
- **Profanity**: Keep the game E-rated. Do not use "crap", "hell", "damn", "shit", or stronger language.
- **Emphasis**: Words can be ALL CAPS to function like italics or bold (the engine does not support those styles).
- **Pronouns for spirits**: Use "it", not he/she.

## Established terminology

| Japanese | English | Notes |
|----------|---------|-------|
| プレーン | Realm | Not "plane" |
| 光のプレーン | Light Realm | |
| 闇のプレーン | Dark Realm | |
| 死のプレーン | Abyssal Realm | |
| カフェオレ | Mokka | To be consistent with *Magical Starsign* |
| こんにゃく / こんにゃく様 | Putty / Traveling Putty | Konjacs were renamed to Putties in *Starsign* |
| こんにゃく根 | Putty Peas | Konjac Roots in *Starsign* |
| 瞑想の間 | Meditation Room | Not "zen room" |
| ピナコン | Pinecone | One word, not "Pine Cone" |
| コヴォマカ | Kovomaka | Home planet/realm; consistent with *Starsign* |

## Character-specific notes

- **Biscotti**: Use "Biscotti" in dialogue boxes, not "Principal Biscotti".
- **Mokka**: Dry and deadpan robot (per *Magical Starsign*); speaks like a mathematician.
- **Kirsche**: Mimic Pico's speech style.
- **Cider**: Romanticist; can sound slightly Shakespearean.
- **Candy**: Valley girl speech pattern.
- **Pistachio**: Says "Meep" frequently.
- **Pyrites**: Play through *Magical Starsign* to pin down their speech style.

## Control codes

- Use `$n$` for a line break. A bare newline in the JSON is only for readability and is not exported, so `one⏎two` shows up as "onetwo" in the game. `make check` reports these.
- Dialogue starts with the speaker's name, then `$n$`, then `@`.
- `\85\00たち` — Currently translating as "\85\00 and the others". Consider dropping "and the others".

## Water People dialogue

Water People speech is genuine gibberish generated via a vigenère cipher with key `BUBBLE`.
End each Water People dialogue line with `, *bubble*`.

## Open questions

- Should sauce dwarfs keep "sauce" in their name?
- Should item names be capitalized inside dialogue (script), or just in menus?
- `\85\00 and the others` — keep "and the others", or drop it?
- `職人` — translate as "Artisan" or "Craftsman"?
- `alright` vs `all right` — pick one and be consistent.
- `"Oh ho ho"` as an alternative laughing expression — use it?
