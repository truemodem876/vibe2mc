import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from protocol import apply,parse
from test_protocol import RAW
from test_new import FakeMouse

class LightingHotfix(unittest.TestCase):
    def test_ignored_rgb_is_reported(self):
        log=[]; s=parse(RAW)
        with TemporaryDirectory() as d,patch('protocol.Mouse',FakeMouse),patch('protocol.DATA',Path(d)),patch('protocol.time.sleep'):
            with self.assertRaises(RuntimeError):
                apply(log.append,b'test',RAW,s.rate,s.active,s.dpis,lighting=(s.lod-1,b'\xff'+bytes(17)))
        self.assertTrue(any('19:FF->00' in line for line in log))
        self.assertNotIn('VERIFY PASS',log)
    def test_sensor_preserves_lighting(self):
        raw=bytearray(RAW);raw[9]=5;raw[25:43]=bytes(range(18));raw=bytes(raw)
        class ExistingLighting(FakeMouse):
            def __init__(self,log):super().__init__(log);self.raw=raw
        s=parse(raw)
        with TemporaryDirectory() as d,patch('protocol.Mouse',ExistingLighting),patch('protocol.DATA',Path(d)),patch('protocol.time.sleep'):
            actual=apply(lambda _:None,b'test',raw,s.rate,5,s.dpis)
        self.assertEqual(actual[9],5);self.assertEqual(actual[25:43],raw[25:43]);self.assertEqual(actual[12],5)
