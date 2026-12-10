import json
import unittest
import protocol
from test_protocol import RAW
from lighting import NAMES,DESCRIPTIONS,color_at
from profiles import export_profile,import_profile,import_backup

class LightingTests(unittest.TestCase):
    def test_names_and_modes(self):
        self.assertEqual(len(NAMES),7); self.assertEqual(len(DESCRIPTIONS),7)
        self.assertEqual(len(set(NAMES)),7)
    def test_color_bounds(self):
        for m in range(7):
            for x in (0,.125,.5,.75,1):
                for t in (0,.03,.5,1.3,5,50,3600):
                    c=color_at(m,x,t)
                    self.assertEqual(len(c),3); self.assertTrue(all(0<=v<=255 for v in c))
    def test_off(self):
        for m in (None,6,9): self.assertEqual(color_at(m,.5,1.5),(0,0,0))
    def test_temporal_change(self):
        for m in range(6):
            self.assertGreater(len({color_at(m,.5,t/10) for t in range(150)}),1)
    def test_uniform_vs_spatial(self):
        for m in (1,5): self.assertEqual(color_at(m,0,1),color_at(m,1,1))
        for m in (0,2,3,4): self.assertNotEqual(color_at(m,0,.2),color_at(m,.75,.2))

class HighSpeedTests(unittest.TestCase):
    def setUp(self):
        self.s=protocol.parse(RAW); self.args=(self.s.rate,self.s.active,self.s.dpis)
        self.draft=(*self.args,1,4,10,None,0,0,6,49,1)
    def test_write_only_one_byte(self):
        original=protocol.write_report(RAW,*self.args)
        changed=protocol.write_report(RAW,*self.args,highspeed=1)
        self.assertEqual([i for i in range(65) if original[i]!=changed[i]],[54])
    def test_invalid_values(self):
        for value in (2,-1,True,'1'):
            with self.assertRaises(ValueError):protocol.write_report(RAW,*self.args,highspeed=value)
    def test_unknown_preserved(self):
        raw=bytearray(RAW);raw[53]=7;raw=bytes(raw)
        self.assertEqual(protocol.write_report(raw,*self.args)[54],7)
        self.assertEqual(protocol.write_report(raw,*self.args,highspeed=7)[54],7)
        with self.assertRaises(ValueError):protocol.write_report(raw,*self.args,highspeed=1)
    def test_profile_v3(self):
        txt=export_profile(RAW,self.draft); self.assertEqual(json.loads(txt)['format'],'Vibe2MC/3')
        self.assertEqual(import_profile(txt,RAW),self.draft)
        bad=json.loads(txt);bad['highspeed']=2
        with self.assertRaises(ValueError):import_profile(json.dumps(bad),RAW)
    def test_backup(self):
        raw=bytearray(RAW);raw[53]=1
        self.assertEqual(import_backup(bytes(raw).hex(),RAW,extended=True,include_highspeed=True)[11],1)
