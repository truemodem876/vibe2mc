import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import buttons
import startup

RAW=(bytes.fromhex('AA 08 A5 00 20 00 00 00')+b''.join(buttons.DEFAULTS)).ljust(64,b'\0')

class FakeMouse:
    def __init__(self,log): self.raw=RAW; self.path=b'test'; self.log=log
    def __enter__(self): return self
    def __exit__(self,*args): pass
    def transact(self,cmd,packet):
        if cmd==8:
            assert packet==buttons.READ
            return self.raw
        assert cmd==9
        self.raw=self.raw[:8]+packet[9:41]+self.raw[40:]
        return bytes.fromhex('AA 09 A5')+bytes(61)

class ButtonTests(unittest.TestCase):
    def test_decode(self):
        self.assertEqual(buttons.decode(RAW),buttons.DEFAULTS)
        self.assertTrue(buttons.writable(RAW))
        self.assertEqual(len(buttons.READ),65)
    def test_packet(self):
        desired=list(buttons.DEFAULTS); desired[3]=buttons.DEFAULTS[5]
        p=buttons.packet(RAW,desired)
        self.assertEqual(len(p),65)
        self.assertEqual(p[:9],bytes.fromhex('00 55 09 A5 22 31 00 00 00'))
        self.assertEqual(p[9:41],b''.join(desired))
    def test_protected(self):
        for i in (0,6,7):
            desired=list(buttons.DEFAULTS); desired[i]=buttons.DEFAULTS[1]
            with self.assertRaises(ValueError):buttons.packet(RAW,desired)
    def test_unrecognized(self):
        with self.assertRaises(ValueError):buttons.decode(bytes(64))
        b=bytearray(RAW); b[41]=1
        self.assertFalse(buttons.writable(bytes(b)))
        with self.assertRaises(ValueError):buttons.packet(bytes(b),buttons.DEFAULTS)
        desired=list(buttons.DEFAULTS); desired[1]=b'\xff'*4
        with self.assertRaises(ValueError):buttons.packet(RAW,desired)
    def test_unknown_preserved(self):
        b=bytearray(RAW); b[12:16]=b'\x11\x22\x33\x44'
        raw=bytes(b); desired=list(buttons.decode(raw)); desired[4]=buttons.DEFAULTS[5]
        self.assertEqual(buttons.packet(raw,desired)[13:17],raw[12:16])
    def test_apply_and_backup(self):
        with TemporaryDirectory() as d,patch('buttons.Mouse',FakeMouse),patch('buttons.DATA',Path(d)),patch('buttons.time.sleep'):
            logs=[]; desired=list(buttons.DEFAULTS); desired[3]=buttons.DEFAULTS[5]
            self.assertEqual(buttons.read_buttons(logs.append,b'test'),RAW)
            actual=buttons.apply_buttons(logs.append,b'test',RAW,desired)
            self.assertEqual(buttons.decode(actual),tuple(desired))
            self.assertIn('BUTTON VERIFY PASS',logs)
            self.assertEqual(bytes.fromhex(next(Path(d).glob('buttons-*.hex')).read_text()),RAW)
    def test_stale(self):
        with patch('buttons.Mouse',FakeMouse):
            with self.assertRaises(ConnectionError):buttons.read_buttons(print,b'other')
            raw=bytearray(RAW); raw[12:16]=buttons.DEFAULTS[5]
            with self.assertRaises(ValueError):buttons.apply_buttons(print,b'test',bytes(raw),buttons.DEFAULTS)
    def test_startup_command(self):
        with patch('startup.sys.executable',r'C:\Program Files\Vibe2MC\Vibe2MC.exe'),patch('startup.sys.frozen',True,create=True):
            self.assertEqual(startup.command(),'"C:\\Program Files\\Vibe2MC\\Vibe2MC.exe" --tray')

if __name__=='__main__':unittest.main()
