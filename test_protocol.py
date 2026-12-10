import unittest
from protocol import parse,write_report,RATES
RAW=bytes.fromhex('AA 0E A5 81 2F 01 01 00 00 00 04 06 04 90 01 20 03 B0 04 78 05 60 09 60 09 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 01 35 04 0A 00 47 00 00 00 00 00 00 00 00 00')
class Test(unittest.TestCase):
    def test_parse(self):
        s=parse(RAW); self.assertEqual(s.dpis,(400,800,1200,1400,2400,2400)); self.assertEqual((RATES[s.rate],s.active,s.lod,s.debounce,s.sleep),(1000,4,1,4,10))
    def test_write(self):
        s=parse(RAW); p=write_report(RAW,3,4,(400,800,1200,1500,2400,2400)); self.assertEqual(len(p),65); self.assertEqual(p[:9],bytes.fromhex('00 55 0F AE 0A 2F 01 01 00')); self.assertEqual(p[49:55],RAW[48:54]); self.assertEqual(p[55],0); self.assertEqual(p[20:22],bytes.fromhex('DC 05')); self.assertEqual(p[11],3)
    def test_reject(self):
        s=parse(RAW)
        for rate,active,dpis in [(5,4,s.dpis),(4,7,s.dpis),(4,4,(1,)*6)]:
            with self.assertRaises(ValueError):write_report(RAW,rate,active,dpis)
        b=bytearray(RAW); b[55]=2
        with self.assertRaises(ValueError):write_report(bytes(b),4,4,s.dpis)
if __name__=='__main__':unittest.main()
