"""Checks that the built ROM can boot and run on real hardware (GBA, Nintendo DS).

    python3 tools/check_rom.py [hacked.gba [original.gba]]

Emulators often skip the header checks of the GBA/DS BIOS and hide such errors.
"""
import os
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# The dump that mv.bps applies to. The hack writes to fixed addresses, so
# another version of the game would be corrupted.
ORIGINAL_CRC32 = 0x59CBE914
ORIGINAL_SIZE = 0x800000
HEADER_SIZE = 0xC0
# The GBA maps at most 32 MB of cartridge ROM.
MAX_ROM_SIZE = 0x2000000

# Relocated files and the pointer that makes the game use them: (file, ROM offset)
SCRIPT = ("text/script.bin", 0x820000)
SCRIPT_POINTER = 0xB5D4
CUTSCENE = ("text/cutscene.bin", 0x810400)


def check_header(rom, original):
    """The BIOS refuses to boot if the logo or the header checksum is wrong."""
    errors = []
    if rom[0xB2] != 0x96:
        errors.append("Header: fixed value at 0xB2 is not 0x96")
    checksum = -(sum(rom[0xA0:0xBD]) + 0x19) & 0xFF
    if rom[0xBD] != checksum:
        errors.append(f"Header: checksum is {rom[0xBD]:02X}, expected {checksum:02X}")
    # Loaders and flashcarts choose the save type by the game code.
    if original is not None and rom[:HEADER_SIZE] != original[:HEADER_SIZE]:
        errors.append("Header: differs from the original ROM (logo, title or game code)")
    return errors


def check_rom(rom, original, files):
    if len(rom) < ORIGINAL_SIZE:
        return [f"ROM is only {len(rom):#x} bytes, expected at least {ORIGINAL_SIZE:#x}"]
    errors = check_header(rom, original)
    if len(rom) > MAX_ROM_SIZE:
        errors.append(f"ROM is {len(rom):#x} bytes, the hardware maps at most {MAX_ROM_SIZE:#x}")
    for filename, offset in (SCRIPT, CUTSCENE):
        data = files[filename]
        if rom[offset:offset + len(data)] != data:
            errors.append(f"{filename} is missing or overwritten at {offset:#x}")
    pointer = struct.unpack_from("<I", rom, SCRIPT_POINTER)[0]
    if pointer != 0x08000000 + SCRIPT[1]:
        errors.append(f"Script pointer is {pointer:#010x}")
    return errors


def read(path):
    with open(path, "rb") as f:
        return f.read()


def main(args):
    rom_path = args[0] if args else os.path.join(ROOT, "hacked.gba")
    original_path = args[1] if len(args) > 1 else os.path.join(ROOT, "original.gba")
    if not os.path.exists(rom_path):
        print(f"ERROR: {rom_path} not found. Build it with make first.")
        return 1

    original = read(original_path) if os.path.exists(original_path) else None
    if original is None:
        print("WARNING: No original ROM to compare the header with.")
    elif zlib.crc32(original) != ORIGINAL_CRC32:
        print(f"WARNING: The original ROM has CRC32 {zlib.crc32(original):08X}, "
              f"expected {ORIGINAL_CRC32:08X}. The hack may not work with this dump.")

    rom = read(rom_path)
    files = {name: read(os.path.join(ROOT, name)) for name, _ in (SCRIPT, CUTSCENE)}
    errors = check_rom(rom, original, files)
    for error in errors:
        print(f"ERROR: {error}")
    if not errors:
        print(f"OK: {rom_path} ({len(rom) / 0x100000:.1f} MB) passes the hardware checks.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
