import unittest
import buttons
from test_buttons import RAW

class ProtectedTests(unittest.TestCase):
    def test_native_dpi_roundtrip(self):
        raw=bytearray(RAW); raw[28:32]=buttons.DPI_NATIVE; raw=bytes(raw)
        desired=list(buttons.decode(raw)); desired[5]=bytes.fromhex('30 B5 00 00')
        self.assertFalse(buttons.editable(raw,5))
        self.assertTrue(buttons.editable(raw,5,True))
        with self.assertRaises(ValueError): buttons.packet(raw,desired)
        packet=buttons.packet(raw,desired,True)
        self.assertEqual(packet[29:33],desired[5])
        current=raw[:8]+b''.join(desired)+raw[40:]
        desired[5]=buttons.DPI_NATIVE
        self.assertEqual(buttons.packet(current,desired,True)[29:33],buttons.DPI_NATIVE)
    def test_left_swap_and_restore(self):
        desired=list(buttons.DEFAULTS); desired[0],desired[1]=desired[1],desired[0]
        with self.assertRaises(ValueError): buttons.packet(RAW,desired)
        buttons.packet(RAW,desired,True)
        current=RAW[:8]+b''.join(desired)+RAW[40:]
        self.assertTrue(buttons.writable(current))
        buttons.packet(current,buttons.DEFAULTS,True)
        desired[1]=buttons.DEFAULTS[1]
        with self.assertRaises(ValueError): buttons.packet(RAW,desired,True)
    def test_media_codes(self):
        for code in ('30 E2 00 00','30 B5 00 00','30 B6 00 00','30 CD 00 00','30 B7 00 00','30 6F 00 00','30 70 00 00'):
            desired=list(buttons.DEFAULTS); desired[3]=bytes.fromhex(code)
            self.assertEqual(buttons.packet(RAW,desired)[21:25],desired[3])
    def test_unknown_still_protected(self):
        raw=RAW[:28]+b'\xff'*4+RAW[32:]
        self.assertFalse(buttons.editable(raw,5,True))
        with self.assertRaises(ValueError): buttons.packet(raw,buttons.DEFAULTS,True)
