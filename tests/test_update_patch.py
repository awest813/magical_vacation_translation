import os
import struct
import sys
import unittest
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
from update_patch import LITERAL, Patch, text_layout


def make_patch(source, target, origin):
    """Builds a patch with the encoder. origin is as in Patch."""
    patch = Patch.__new__(Patch)
    patch.source_size = len(source)
    patch.metadata = b""
    patch.source_crc = zlib.crc32(source)
    patch.target_crc = zlib.crc32(target)
    patch.data = bytearray(t if o == LITERAL else 0 for t, o in zip(target, origin))
    patch.origin = origin
    return patch.encode()


def apply(patch, source):
    return bytes(patch.data[i] if o == LITERAL else source[o] for i, o in enumerate(patch.origin))


class UpdatePatchTest(unittest.TestCase):
    def setUp(self):
        self.source = bytes((i * 7) & 0xFF for i in range(1000))
        # Unchanged data, new text, a long run and data moved from elsewhere
        self.target = self.source[:600] + b"old text" + b"\xff" * 300 + self.source[50:150]
        origin = list(range(600)) + [LITERAL] * 308 + list(range(50, 150))
        self.encoded = make_patch(self.source, self.target, origin)

    def test_round_trip(self):
        patch = Patch(self.encoded)
        self.assertEqual(apply(patch, self.source), self.target)
        self.assertEqual(patch.encode(), self.encoded)

    def test_write_updates_checksum(self):
        patch = Patch(self.encoded)
        changes = {600 + i: (old, new) for i, (old, new) in enumerate(zip(b"old text", b"NEW TEXT"))}
        changes[10] = (self.source[10], 0x55)  # was taken from the source ROM
        patch.write(changes)
        updated = Patch(patch.encode())
        target = apply(updated, self.source)
        self.assertEqual(target[600:608], b"NEW TEXT")
        self.assertEqual(target[10], 0x55)
        self.assertEqual(updated.target_crc, zlib.crc32(target))

    def test_rejects_damaged_patch(self):
        damaged = bytearray(self.encoded)
        damaged[20] ^= 1
        self.assertRaises(ValueError, Patch, bytes(damaged))

    def test_layout(self):
        layout = text_layout()
        self.assertEqual(layout["script.bin"], 0x820000)
        self.assertEqual(layout["items.bin"], 0x226FB8 + 32 * 53)
        self.assertEqual(len(layout), 24)


if __name__ == "__main__":
    unittest.main()
