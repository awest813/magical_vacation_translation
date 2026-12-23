# Magical Vacation Translation (Active Fork)

This repository is an **active fork** focused on improving the English translation and overall playability of *Magical Vacation* (GBA).

## Project status

✅ Active maintenance is happening in this fork.

Current focus areas:
- improving English script quality (clarity, consistency, tone)
- fixing text rendering/layout issues (line breaks, overflow, spacing)
- updating UI/menu text where translation quality is weak
- documenting and tracking in-game glitches that affect translated content

## What this fork is trying to fix

The main goal is to make the English experience feel polished and coherent by iterating on:
- story dialogue and cutscene text
- battle text and system messages
- names/terms consistency across tools and in-game strings
- visual text glitches (misalignment, clipping, odd wrapping)

## Build overview

From the repository root:

```bash
make
```

The build process assembles graphics/text patches into `hacked.gba` (starting from your local `original.gba`). It packs the `text/*.bin` files as they are, so after editing any `text/_*.json` file run `make text` first.

Other targets:
- `make text` — regenerate `text/*.bin` from the `text/_*.json` files (needs Node); fails without writing anything if text does not fit
- `make check` — validate the text JSON and binary sizes (`tools/analyze_text.py`); also runs before every build
- `make test` — run the Node unit tests for the shared text parser (`tools/lib/parse.js`) and verify that `text/*.bin` matches the JSON
- `make check_rom` — check that `hacked.gba` can boot on real hardware; also runs after every build
- `make clean` — remove the build outputs

## Translation/editor tools

This repo includes browser-based helper tools under `tools/translate/` for working on script/menu/battle text data.

Typical local workflow:
1. Run a static server in repo root.
2. Open the desired tool in a browser (for example, a page under `tools/translate/`).
3. Export the JSON into `text/`, then run `make text` and `make`.
4. Test in emulator and note any glitches/regressions.

## Nintendo DS and other hardware

The DS and DS Lite run the hack in GBA mode from a Slot-2 flashcart. The hack keeps the original cartridge header, so the BIOS boot check passes and loaders still recognize the game and its save type. Its code doesn't depend on emulator behavior: it clears its variables before use and returns from functions in a way that also works on the ARM9, which loaders such as GBARunner2 use.

Things to know:
- The patched ROM is about 8.6 MB (0x8A0000 bytes), larger than the original 8 MB. It needs a flashcart with more than 8 MB of game memory.
- The DS has no link cable port, so battles over the link cable don't work there. This is also true for the original game.
- The DSi and 3DS have no Slot-2.

This is based on checking the ROM and code; reports from tests on real hardware are welcome.

## Glitch triage (translation-related)

If you notice glitches while testing, please prioritize reporting these:
- text overflows outside message windows
- broken line wrapping or newline behavior
- missing glyphs/characters
- menu labels overlapping icons or borders
- inconsistent terminology between menus, battle text, and dialogue

When reporting, include:
- where it happens (location/menu/battle/cutscene)
- screenshot if possible
- emulator + save state context, or console, flashcart and loader
- expected vs actual text

## Notes

- This repository does **not** distribute the original game ROM.
- You must provide your own legally obtained `original.gba` for local builds.
