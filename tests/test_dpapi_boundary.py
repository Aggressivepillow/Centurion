import unittest
from unittest.mock import patch
from privacy_guardian import dpapi

class DPAPIBoundaryTests(unittest.TestCase):
    def test_invalid_inputs_refused_before_native_loading(self):
        with patch.object(dpapi.sys,'platform','win32'),patch.object(dpapi.ctypes,'WinDLL',create=True) as load:
            for data,entropy,protect in ((b'',b'x',True),(b'x',b'',True),(b'x'*(dpapi.MAX_DATA+1),b'x',True),(b'x',b'x'*(dpapi.MAX_ENTROPY+1),True),(b'x',b'x',1),(bytearray(b'x'),b'x',True)):
                with self.subTest(lengths=(len(data),len(entropy)),protect=protect),self.assertRaises(ValueError):
                    dpapi.transform(data,entropy,protect)
            load.assert_not_called()
    def test_system32_load_policy(self):
        with patch.object(dpapi.sys,'platform','win32'),patch.object(dpapi.ctypes,'WinDLL',create=True,side_effect=OSError('synthetic loader refusal')) as load:
            with self.assertRaises(OSError):dpapi.protect(b'fictional',b'context')
            load.assert_called_once_with('crypt32.dll',use_last_error=True,winmode=0x800)
