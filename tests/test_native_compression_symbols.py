import unittest
from scripts.native_pe_imports import targeted_name,COMPRESSION_NAMES

class NativeCompressionSymbolTests(unittest.TestCase):
    def test_named_targets_only(self):
        for name in COMPRESSION_NAMES:
            self.assertEqual(targeted_name(name.encode()),name)
        for name in (None,b'crc32',b'deflate',b'crc32_combine_extra',b'\xff'):
            self.assertIsNone(targeted_name(name))
        self.assertEqual(targeted_name(b'CRC32_COMBINE'),'crc32_combine')
