import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import protocol
from profiles import export_profile, import_profile, import_backup
from test_protocol import RAW

class SensorTests(unittest.TestCase):
    def setUp(self):
        self.s = protocol.parse(RAW)
        self.args = (self.s.rate,self.s.active,self.s.dpis)
    def test_flag_masks_preserve_other_bits(self):
        for flags in (0,1,16,32,49):
            with self.subTest(flags=flags):
                p=protocol.write_report(RAW,*self.args,sensor_flags=flags)
                self.assertEqual(p[51],(RAW[50]&~0x31)|flags)
                self.assertEqual(p[:51],protocol.write_report(RAW,*self.args)[:51])
                self.assertEqual(p[52:],protocol.write_report(RAW,*self.args)[52:])
        with self.assertRaises(ValueError):protocol.write_report(RAW,*self.args,sensor_flags=4)
    def test_count(self):
        p=protocol.write_report(RAW,4,2,self.s.dpis,count=2)
        self.assertEqual(p[12:14],bytes((2,2)))
        self.assertEqual(p[14:26],RAW[13:25])
        for count in (0,7,2):
            with self.assertRaises(ValueError):protocol.write_report(RAW,*self.args,count=count)
    def test_reactivate_invalid_stage(self):
        raw=bytearray(RAW);raw[11]=4;raw[21:23]=b'\0\0'
        with self.assertRaises(ValueError):protocol.write_report(bytes(raw),4,4,protocol.parse(bytes(raw)).dpis,count=5)
    def test_profile_v2(self):
        desired=(4,2,self.s.dpis,1,4,10,None,1,0,2,32)
        txt=export_profile(RAW,desired)
        self.assertEqual(import_profile(txt,RAW),desired)
        bad=json.loads(txt);bad['sensor_flags']=4
        with self.assertRaises(ValueError):import_profile(json.dumps(bad),RAW)
    def test_extended_backup(self):
        raw=bytearray(RAW);raw[11]=2;raw[12]=2;raw[50]=0x14
        d=import_backup(bytes(raw).hex(),RAW,extended=True)
        self.assertEqual(d[-2:],(2,16))
    def test_hardware_verification_mock(self):
        class Mouse:
            path=b'x'
            raw=RAW
            def __init__(self,log):pass
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def config(self):return self.raw
            def transact(self,cmd,p):
                assert cmd==15
                self.raw=RAW[:9]+p[10:55]+RAW[54:55]+p[55:56]+RAW[56:]
                return b'\xaa\x0f\xae'+bytes(61)
        with TemporaryDirectory() as d,patch('protocol.DATA',Path(d)),patch('protocol.Mouse',Mouse),patch('protocol.time.sleep'):
            actual=protocol.apply(lambda _:None,b'x',RAW,4,2,self.s.dpis,count=2,sensor_flags=0x20)
            self.assertEqual((actual[11],actual[12],actual[50]),(2,2,0x24))
