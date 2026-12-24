"""Updates the text inside mv.bps from text/*.bin. Needs no ROM.

    python3 tools/update_patch.py          update mv.bps
    python3 tools/update_patch.py --check  only verify that it is up to date

If original.gba is in the repository root, the fixes in CODE_FIXES are added
as well. Their checksum can't be calculated without the original bytes.

This covers nothing else. After other changes to assembly or graphics, build the ROM
and create mv.bps from original.gba and hacked.gba with a BPS tool instead.
"""
import os
import re
import struct
import sys
import zlib
from array import array

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATCH = os.path.join(ROOT, "mv.bps")
TEXT = os.path.join(ROOT, "text")

# Parts of the original ROM that are in the repository: (file, ROM offset)
ORIGINALS = [
    ("original_names.bin", 0x226FB8),
    ("original_battle_text.bin", 0x698E98),
    ("original_character_cutscene.bin", 0x6ED428),
    ("original_menu.bin", 0x7C229C),
]

ORIGINAL_ROM = os.path.join(ROOT, "original.gba")

# Small code fixes that were added after mv.bps was made: {ROM offset: bytes}.
# The assembly files contain them too.
CODE_FIXES = {
    0x0C358: bytes.fromhex("010C080A4028"),  # vwf_script.S
    0x1650C: bytes.fromhex("3070"),  # battle_text.S
}

SOURCE_READ, TARGET_READ, SOURCE_COPY, TARGET_COPY = range(4)
LITERAL = -1


def read(*path):
    with open(os.path.join(*path), "rb") as f:
        return f.read()


def text_layout():
    """Returns {file name: ROM offset} as defined by text/text.S."""
    symbols = {}
    layout = {}
    offset = None

    def evaluate(expression):
        expression = re.sub(r"\b[A-Z]\w+", lambda m: str(symbols[m.group(0)]), expression)
        if not re.fullmatch(r"[0-9a-fA-Fx+*() ]+", expression):
            raise ValueError(f"Unsupported expression in text.S: {expression}")
        return eval(expression)  # only numbers, + and * at this point

    for line in read(TEXT, "text.S").decode("utf-8").splitlines():
        line = line.split(";")[0].strip()
        if match := re.fullmatch(r"(\w+)\s+equ\s+(.+)", line):
            symbols[match.group(1)] = evaluate(match.group(2))
        elif match := re.fullmatch(r"\.org\s+(.+)", line):
            offset = evaluate(match.group(1)) - 0x08000000
        elif match := re.fullmatch(r"\.incbin\s+text/(\S+)", line):
            layout[match.group(1)] = offset
    return layout


class Patch:
    """A decoded BPS patch.

    origin[i] is the offset in the source ROM that target byte i is copied from,
    or LITERAL if the patch itself contains the byte, which is then in data[i].
    """

    def __init__(self, patch):
        if patch[:4] != b"BPS1" or zlib.crc32(patch[:-4]) != struct.unpack("<I", patch[-4:])[0]:
            raise ValueError("Not a valid BPS patch")
        self.pos = 4
        self.patch = patch
        self.source_size = self._number()
        target_size = self._number()
        size = self._number()
        self.metadata = patch[self.pos:self.pos + size]
        self.pos += size
        self.source_crc, self.target_crc = struct.unpack("<II", patch[-12:-4])

        self.data = bytearray(target_size)
        self.origin = array("i", bytes(4 * target_size))
        out = source = target = 0
        while self.pos < len(patch) - 12:
            command = self._number()
            action, length = command & 3, (command >> 2) + 1
            if action == SOURCE_READ:
                self.origin[out:out + length] = array("i", range(out, out + length))
            elif action == TARGET_READ:
                self.data[out:out + length] = patch[self.pos:self.pos + length]
                self.origin[out:out + length] = array("i", [LITERAL]) * length
                self.pos += length
            elif action == SOURCE_COPY:
                source += self._signed()
                self.origin[out:out + length] = array("i", range(source, source + length))
                source += length
            else:
                target += self._signed()
                for i in range(length):  # may overlap
                    self.data[out + i] = self.data[target + i]
                    self.origin[out + i] = self.origin[target + i]
                target += length
            out += length
        if out != target_size:
            raise ValueError("BPS patch has the wrong length")

    def _number(self):
        result, shift = 0, 1
        while True:
            byte = self.patch[self.pos]
            self.pos += 1
            result += (byte & 0x7F) * shift
            if byte & 0x80:
                return result
            shift <<= 7
            result += shift

    def _signed(self):
        number = self._number()
        return -(number >> 1) if number & 1 else number >> 1

    def encode(self):
        out = bytearray(b"BPS1")

        def number(value):
            while True:
                byte = value & 0x7F
                value >>= 7
                if value == 0:
                    out.append(byte | 0x80)
                    return
                out.append(byte)
                value -= 1

        def command(action, length):
            number((length - 1) << 2 | action)

        def signed(value):
            number(abs(value) << 1 | (value < 0))

        number(self.source_size)
        number(len(self.data))
        number(len(self.metadata))
        out += self.metadata

        data, origin, end = self.data, self.origin, len(self.data)
        source = target = pos = 0
        while pos < end:
            start = pos
            if origin[pos] != LITERAL:
                delta = origin[pos] - pos
                while pos < end and origin[pos] - pos == delta:
                    pos += 1
                if delta == 0:
                    command(SOURCE_READ, pos - start)
                else:
                    command(SOURCE_COPY, pos - start)
                    signed(start + delta - source)
                    source = pos + delta
                continue

            while pos < end and origin[pos] == LITERAL:
                pos += 1
            # Store long runs of the same byte as an overlapping copy.
            written = start
            for run in re.finditer(rb"(.)\1{15,}", bytes(data[start:pos]), re.DOTALL):
                first, last = start + run.start() + 1, start + run.end()
                command(TARGET_READ, first - written)
                out += data[written:first]
                command(TARGET_COPY, last - first)
                signed(first - 1 - target)
                target = last - 1
                written = last
            if written < pos:
                command(TARGET_READ, pos - written)
                out += data[written:pos]

        out += struct.pack("<II", self.source_crc, self.target_crc)
        out += struct.pack("<I", zlib.crc32(out))
        return bytes(out)

    def write(self, changes):
        """Changes target bytes, given as {offset: (old, new)}."""
        # crc(a ^ b ^ c) = crc(a) ^ crc(b) ^ crc(c) for data of the same length,
        # so the new checksum follows from the bytes that differ.
        difference = bytearray(len(self.data))
        self.target_crc ^= zlib.crc32(difference)
        for offset, (old, new) in changes.items():
            difference[offset] = old ^ new
            self.data[offset] = new
            self.origin[offset] = LITERAL
        self.target_crc ^= zlib.crc32(difference)


def find_changes(patch, files, layout, source):
    """Compares the patch with the text files. source is {ROM offset: byte}."""
    changes = {}
    for name, start in layout.items():
        for offset, new in enumerate(files[name], start):
            origin = patch.origin[offset]
            old = patch.data[offset] if origin == LITERAL else source.get(origin)
            if old is None:
                # Everything is known except for bytes the patch takes from the ROM
                # because they are equal. Those can't be compared.
                raise ValueError(f"{name}: the original ROM's byte at {origin:#x} is unknown")
            if old != new:
                changes[offset] = (old, new)
    return changes


def main():
    layout = text_layout()
    files = {name: read(TEXT, name) for name in layout}
    source = {}
    for name, start in ORIGINALS:
        source.update(enumerate(read(TEXT, "original", name), start))

    patch = Patch(read(PATCH))
    if os.path.exists(ORIGINAL_ROM):
        rom = read(ORIGINAL_ROM)
        if zlib.crc32(rom) != patch.source_crc:
            print("ERROR: original.gba isn't the ROM that mv.bps is for.")
            return 1
        source = dict(enumerate(rom))
    has_fixes = all(patch.origin[offset + i] == LITERAL
                    for offset, data in CODE_FIXES.items() for i in range(len(data)))
    if has_fixes or os.path.exists(ORIGINAL_ROM):
        for offset, data in CODE_FIXES.items():
            files[offset] = data
            layout[offset] = offset
    else:
        print("NOTE: mv.bps lacks the code fixes. Put original.gba here and run \"make patch\".")
    changes = find_changes(patch, files, layout, source)
    if not changes:
        print("mv.bps contains the current text.")
        return 0
    if "--check" in sys.argv[1:]:
        print(f"ERROR: mv.bps is out of date ({len(changes)} bytes). Run \"make patch\".")
        return 1

    patch.write(changes)
    encoded = patch.encode()
    # Decode the result again to be sure that it is what was intended.
    decoded = Patch(encoded)
    if decoded.data != patch.data or decoded.origin != patch.origin:
        raise AssertionError("The encoded patch doesn't match")
    with open(PATCH, "wb") as f:
        f.write(encoded)
    print(f"Updated mv.bps: {len(changes)} bytes changed, "
          f"patched ROM has CRC32 {patch.target_crc:08X}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
