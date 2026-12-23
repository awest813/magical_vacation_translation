import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import check_rom

FILES = {"text/script.bin": b"script", "text/cutscene.bin": b"cutscene"}


def make_rom():
    rom = bytearray(0x8A0000)
    rom[0xA0:0xB2] = b"TESTGAME\0\0\0\0TEST00"
    rom[0xB2] = 0x96
    rom[0xBD] = -(sum(rom[0xA0:0xBD]) + 0x19) & 0xFF
    struct.pack_into("<I", rom, 0xB5D4, 0x08820000)
    rom[0x820000:0x820006] = b"script"
    rom[0x810400:0x810408] = b"cutscene"
    return rom


class CheckRomTest(unittest.TestCase):
    def errors(self, change=None):
        original = make_rom()
        rom = make_rom()
        if change:
            change(rom)
        return check_rom.check_rom(bytes(rom), bytes(original), FILES)

    def test_valid(self):
        self.assertEqual(self.errors(), [])

    def test_changed_title(self):
        # Breaks both the checksum and the comparison with the original
        self.assertEqual(len(self.errors(lambda rom: rom.__setitem__(0xA0, 0))), 2)

    def test_changed_logo(self):
        self.assertEqual(len(self.errors(lambda rom: rom.__setitem__(0x04, 1))), 1)

    def test_overwritten_text(self):
        self.assertEqual(len(self.errors(lambda rom: rom.__setitem__(0x810400, 0))), 1)

    def test_wrong_pointer(self):
        self.assertEqual(len(self.errors(lambda rom: rom.__setitem__(0xB5D6, 0))), 1)

    def test_size(self):
        self.assertEqual(len(self.errors(lambda rom: rom.__delitem__(slice(0x400000, None)))), 1)
        self.assertEqual(len(self.errors(lambda rom: rom.extend(bytes(0x1800000)))), 1)


if __name__ == "__main__":
    unittest.main()
