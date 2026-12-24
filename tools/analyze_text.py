import os
import json
import struct
import re
import sys

# File paths
SCRIPT_JSON = "text/_script.json"
TEXT_JSONS = [
    SCRIPT_JSON,
    "text/_battle_text.json",
    "text/_menu.json",
    "text/_names.json",
    "text/_cutscene.json",
    "text/_character_cutscene.json",
]
GLOSSARY_JS = "tools/lib/glossary.js"
SCRIPT_BIN = "text/script.bin"
ORIGINAL_SCRIPT_BIN = "text/original/original_script.bin"
TEXT_S = "text/text.S"

# Regex for control codes \xx
CONTROL_CODE_REGEX = re.compile(r"\\([0-9a-fA-F]{2})")
# Regex for macros $...$
MACRO_REGEX = re.compile(r"\$([^$]*)\$")
# A backslash that isn't followed by exactly two hex digits
BAD_ESCAPE_REGEX = re.compile(r"\\(?![0-9a-fA-F]{2})")
# Markup the editors use to display Japanese. The game would print it literally.
DISPLAY_MARKUP_REGEX = re.compile(r"<br>|</?span|\[space\]|\[icon ")
# Script entries of the debug menu, which the exporter leaves out
DEBUG_ENTRIES = range(1626, 1648)

def check_bin_file(filepath):
    print(f"Checking {filepath}...")
    try:
        with open(filepath, "rb") as f:
            data = f.read()
    except FileNotFoundError:
        print(f"Error: {filepath} not found.")
        return 1

    size = len(data)
    print(f"Size: {size} bytes ({size / 1024:.2f} KB)")

    if size > 65536:
        print("WARNING: Size exceeds 64KB (0x10000). 16-bit offsets will wrap.")

    # Check offsets
    first_offset = struct.unpack("<H", data[2:4])[0]
    num_entries = first_offset // 2
    print(f"Estimated number of entries: {num_entries}")

    prev_offset = 0
    wrap_count = 0

    for i in range(num_entries):
        offset_pos = 2 * i
        if offset_pos + 2 > size:
            break

        offset = struct.unpack("<H", data[offset_pos:offset_pos+2])[0]

        if offset < prev_offset:
            if prev_offset - offset > 1000: # Heuristic
                wrap_count += 1

        prev_offset = offset

    if wrap_count > 0:
        # Wraps are expected: the engine stores offsets modulo 0x10000.
        print(f"INFO: {wrap_count} 16-bit offset wrap(s) in the table (expected for this engine).")
    else:
        print("No offset wraps detected in the table range.")
    return 0

def check_script_bin():
    e1 = check_bin_file(SCRIPT_BIN)
    e2 = check_bin_file(ORIGINAL_SCRIPT_BIN)
    return e1 + e2

def load_glossary_names():
    with open(GLOSSARY_JS, "r", encoding="utf-8") as f:
        return set(re.findall(r'^\s*"([^"]+)"\s*:', f.read(), re.MULTILINE))

def find_dropped_newline(english):
    """Finds a bare newline that glues two words together.

    The exporter ignores newlines, so "one\\ntwo" is shown as "onetwo".
    Next to control codes, choices and spacing this is harmless.
    """
    for match in re.finditer(r"\n(?=\S)", english):
        before = re.sub(r"(\$(red|blue|black)\$)+$", "", english[:match.start()])
        after = english[match.end():]
        if not before or before[-1].isspace() or before.endswith(("$n$", "$N$", "$space$", "$align$")):
            continue
        if re.search(r"\\[0-9a-fA-F]{2}$", before) and not after.startswith("@"):
            continue
        if after.startswith(("\\", "$space$", "$choice$", "$end_choice$", "$N$", "$align$")):
            continue
        return english[max(0, match.start() - 15):match.end() + 15]
    return None

def check_english(english, macros):
    """Returns a list of problems that would garble the text in the game."""
    problems = []
    if BAD_ESCAPE_REGEX.search(english):
        problems.append("Malformed control code (expected \\ and two hex digits)")
    if DISPLAY_MARKUP_REGEX.search(english):
        problems.append("Display markup in text (use $n$ and $space$)")
    if english.count("$") % 2 != 0:
        problems.append("Unbalanced macro '$'")
    else:
        for name in MACRO_REGEX.findall(english):
            if name not in macros:
                problems.append(f"Unknown macro ${name}$")

    dropped = find_dropped_newline(english)
    if dropped:
        problems.append(f"Newline is not exported, use $n$ or a space: {dropped!r}")

    # The fonts only cover ASCII.
    plain = CONTROL_CODE_REGEX.sub("", MACRO_REGEX.sub("", english))
    bad = sorted({c for c in plain if c != "\n" and not 0x20 <= ord(c) < 0x7F})
    if bad:
        problems.append("Characters without a glyph: " + ", ".join(f"U+{ord(c):04X}" for c in bad))
    return problems

def check_colors(english):
    """Finds text that stays colored because the color isn't set back to black."""
    colored = False
    for color in re.findall(r"\$(red|blue|black)\$", english):
        colored = color != "black"
    return ["Color isn't set back with $black$"] if colored else []

def check_against_japanese(entry):
    """Compares the control codes of a dialogue entry with the Japanese ones."""
    english = entry.get("English", "")
    if not english:
        return []
    japanese = re.sub(r"<[^>]+>|/|\s", "", entry.get("Japanese", ""))
    problems = []

    # \8b\xx is the portrait, \86\xx the name of the speaker.
    speaker = re.match(r"\\8b\\[0-9a-f]{1,2}\\86\\([0-9a-f]{1,2})(\([^)]*\))?「", japanese)
    if speaker:
        name = re.match(r"\\86\\([0-9a-fA-F]{2})", english)
        if not name or int(name.group(1), 16) != int(speaker.group(1), 16):
            problems.append(f"Speaker isn't \\86\\{int(speaker.group(1), 16):02x} as in Japanese")

    def items(text):
        return {int(code, 16) for code in re.findall(r"\\87\\([0-9a-fA-F]{1,2})", text)}
    if items(japanese) != items(english):
        problems.append("Item codes \\87\\xx differ from Japanese")

    # Dialogue with a portrait needs a name, a line break and the text after @.
    # Boxes lacking one of these may be behind the freezes players reported.
    if re.match(r"\\8b\\[0-9a-f]{1,2}[^「]*「", japanese):
        if not re.match(r"[^@]+(\$n\$|\\80)\n?@.*\S", english, re.DOTALL):
            problems.append("Dialogue isn't of the form name$n$@text")
    if english.endswith("UNTRANSLATED"):
        problems.append("Untranslated")

    # More choices on a line than in Japanese means that a $n$ is missing.
    def choices_per_line(text, newline, choice):
        return max(len(re.findall(choice, line)) for line in re.split(newline, text))
    if (choices_per_line(english, r"\$n\$|\\80", r"\$choice\$|\\83") >
            choices_per_line(entry.get("Japanese", ""), r"<br>", r"\\83")):
        problems.append("Missing $n$ between choices")
    return problems

def check_text_json(filepath, macros):
    print(f"Checking {filepath}...")
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        print(f"Error reading {filepath}: {e}")
        return 1

    # Menus and names are split into sections, the others are flat.
    sections = data if data and isinstance(data[0], list) else [data]
    errors = 0
    for s, section in enumerate(sections):
        for i, entry in enumerate(section):
            if filepath == SCRIPT_JSON and i in DEBUG_ENTRIES:
                continue
            english = entry.get("English", "")
            where = f"{s}/{i}" if len(sections) > 1 else i
            problems = check_english(english, macros) + check_colors(english)
            if filepath == SCRIPT_JSON and i >= 2:
                problems += check_against_japanese(entry)
            for problem in problems:
                print(f"Error at index {where}: {problem}: {english[:80]!r}")
                errors += 1
            if "TODO" in english or "FIXME" in english:
                print(f"Warning at index {where}: 'TODO' or 'FIXME' found in text: {english[:50]!r}")

    print(f"Entries: {sum(map(len, sections))}, errors: {errors}")
    return errors

def check_json():
    macros = load_glossary_names()
    return sum(check_text_json(filepath, macros) for filepath in TEXT_JSONS)

def check_other_files():
    print("Checking other text files...")
    errors = 0

    # Parse text.S for limits
    limits = {}
    try:
        with open(TEXT_S, "r") as f:
            lines = f.readlines()
            for line in lines:
                match = re.search(r"SIZE_([A-Z_]+)\s+equ\s+(0x[0-9A-Fa-f]+)", line)
                if match:
                    name = match.group(1).lower()
                    size = int(match.group(2), 16)
                    limits[name] = size
    except FileNotFoundError:
        print(f"Error: {TEXT_S} not found.")
        return 1

    # cutscene.bin is placed at 0x08810400 (text/text.S). The code at 0x08815000
    # (text_rendering/control_characters/control_characters.S) comes after it.
    limits["cutscene"] = 0x08815000 - 0x08810400

    # Map internal names to filenames
    # SIZE_MENU_TEXT -> text.bin
    # SIZE_MENU_EXPLANATIONS -> explanations.bin
    # etc.

    mapping = {
        "cutscene": "cutscene.bin",
        "menu_text": "text.bin",
        "menu_explanations": "explanations.bin",
        "menu_magic_notebook": "magic_notebook.bin",
        "menu_bestiary": "bestiary.bin",
        "menu_species_descriptions": "species_descriptions.bin",
        "menu_md_dictionary": "md_dictionary.bin",
        "menu_name_kanji": "name_kanji.bin",
        "menu_element_descriptions": "element_descriptions.bin"
    }

    for name, limit in limits.items():
        if name in mapping:
            filename = mapping[name]
            filepath = os.path.join("text", filename)
            if os.path.exists(filepath):
                size = os.path.getsize(filepath)
                if size > limit:
                    print(f"ERROR: {filename} size {size} exceeds limit {limit} ({size - limit} bytes over)")
                    errors += 1
                else:
                    print(f"OK: {filename} size {size} <= {limit}")
            else:
                print(f"Warning: {filename} not found.")

    print("\nComparing translated binaries with originals...")
    text_dir = "text"
    original_dir = os.path.join(text_dir, "original")

    # Files known to be relocated, so size increase is acceptable (within reason)
    relocated_files = ["script.bin", "cutscene.bin"]

    if os.path.exists(original_dir):
        for filename in sorted(os.listdir(text_dir)):
            if filename.endswith(".bin"):
                original_filename = "original_" + filename
                original_filepath = os.path.join(original_dir, original_filename)
                translated_filepath = os.path.join(text_dir, filename)

                if os.path.exists(original_filepath):
                    orig_size = os.path.getsize(original_filepath)
                    trans_size = os.path.getsize(translated_filepath)
                    diff = trans_size - orig_size

                    if filename in relocated_files:
                         print(f"INFO: {filename} is relocated. Size: {trans_size} (Original: {orig_size}). Delta: {diff:+} bytes. This is usually fine.")
                    elif diff > 0:
                        print(f"WARNING: {filename} is larger than original! ({trans_size} > {orig_size}, +{diff} bytes). This might overwrite data!")
                        errors += 1
                    else:
                        print(f"OK: {filename} is smaller or equal ({trans_size} <= {orig_size}, {diff} bytes)")
                else:
                    # Some files might not have originals if they are new or named differently
                    pass
    else:
        print("Original directory not found.")

    return errors

if __name__ == "__main__":
    # Paths are relative to the repository root; allow running from anywhere.
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    err_bin = check_script_bin()
    err_json = check_json()
    err_files = check_other_files()

    if err_bin > 0 or err_json > 0 or err_files > 0:
        sys.exit(1)
