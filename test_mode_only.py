import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from protocol import parse,apply,write_report
from test_protocol import RAW
from test_new import FakeMouse

class ModeOnly(unittest.TestCase):
    def test_only_mode_byte_changes(self):
        s=parse(RAW)
        base=write_report(RAW,s.rate,s.active,s.dpis)
        for mode in range(7):
            p=write_report(RAW,s.rate,s.active,s.dpis,lighting=(mode,RAW[25:43]))
            self.assertEqual(p[10],mode)
            self.assertEqual(p[:10]+p[11:],base[:10]+base[11:])
    def test_mode_readback(self):
        s=parse(RAW)
        with TemporaryDirectory() as d,patch('protocol.Mouse',FakeMouse),patch('protocol.DATA',Path(d)),patch('protocol.time.sleep'):
            actual=apply(lambda _:None,b'test',RAW,s.rate,s.active,s.dpis,lighting=(4,RAW[25:43]))
            self.assertEqual(actual[9],4)
            self.assertEqual(actual[25:43],RAW[25:43])
