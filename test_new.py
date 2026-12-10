import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from protocol import write_report,parse_battery,apply,poll
from test_protocol import RAW
from battery import BatteryFilter

class FakeMouse:
    def __init__(self,log): self.log=log; self.path=b'test'; self.raw=RAW
    def __enter__(self): return self
    def __exit__(self,*args): pass
    def config(self):return self.raw
    def battery(self):return 71,False
    def transact(self,cmd,packet):
        assert cmd==15
        raw=bytearray(self.raw); raw[9:25]=packet[10:26]; raw[48:54]=packet[49:55]; self.raw=bytes(raw)
        return bytes.fromhex('aa 0f ae')+bytes(61)

class NewTests(unittest.TestCase):
    def test_extra_preserve(self):
        a=write_report(RAW,4,4,(400,800,1200,1400,2400,2400)); b=write_report(RAW,4,4,(400,800,1200,1400,2400,2400),2,6,15)
        self.assertEqual([i for i in range(65) if a[i]!=b[i]],[50,52,53]); self.assertEqual((b[50],b[52],b[53]),(2,6,15))
    def test_invalid_extra(self):
        for extra in [(3,4,10),(1,21,10),(1,4,61),(1,4,0)]:
            with self.assertRaises(ValueError):write_report(RAW,4,4,(400,800,1200,1400,2400,2400),*extra)
    def test_apply_and_backup(self):
        logs=[]
        with TemporaryDirectory() as d,patch('protocol.Mouse',FakeMouse),patch('protocol.DATA',Path(d)),patch('protocol.time.sleep'):
            actual=apply(logs.append,b'test',RAW,3,5,(400,800,1200,1400,2450,2400),2,6,15)
            self.assertEqual((actual[10],actual[12],actual[49],actual[51],actual[52]),(3,5,2,6,15)); self.assertIn('VERIFY PASS',logs); self.assertEqual(bytes.fromhex(next(Path(d).glob('backup-*.hex')).read_text()),RAW)
    def test_poll(self):
        with patch('protocol.Mouse',FakeMouse):
            self.assertEqual(poll(print,b'test'),dict(battery=71,charging=False)); self.assertEqual(poll(print,b'test',True)['raw'],RAW)
            with self.assertRaises(ConnectionError):poll(print,b'other')
    def test_battery_parse(self):
        r=bytearray(64); r[:3]=b'\xaa\x30\xa5'; r[8]=71; self.assertEqual(parse_battery(r),(71,False)); r[9]=1; self.assertEqual(parse_battery(r),(71,True)); r[8]=101
        with self.assertRaises(ValueError):parse_battery(r)
    def test_smoothing(self):
        f=BatteryFilter(); self.assertEqual(f.update(67,False),(67,False)); self.assertEqual(f.update(73,False),(70,False)); self.assertEqual(f.update(80,True),(80,False)); self.assertEqual(f.update(9,False),(9,True)); self.assertEqual(f.update(9,False),(9,False)); f.reset(); self.assertEqual(f.update(99,True),(99,False))
    def test_window_of_five(self):
        f=BatteryFilter()
        for n in [10,20,30,40,50,60]: last=f.update(n,False)
        self.assertEqual(last,(40,False))
if __name__=='__main__':unittest.main()
