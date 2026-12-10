import json
import unittest
from profiles import export_profile, import_profile, import_backup
from test_protocol import RAW
from protocol import parse

class ProfilesTests(unittest.TestCase):
    def test_roundtrip(self):
        desired=(3,5,(400,800,1200,1500,2400,2400),2,6,15)
        self.assertEqual(import_profile(export_profile(RAW,desired),RAW),desired)
    def test_backup(self):
        s=parse(RAW)
        self.assertEqual(import_backup(RAW.hex(' '),RAW),(s.rate,s.active,s.dpis,s.lod,s.debounce,s.sleep))
    def test_incompatible(self):
        s=parse(RAW); obj=json.loads(export_profile(RAW,(s.rate,s.active,s.dpis,s.lod,s.debounce,s.sleep)))
        for key,value in [('model','other'),('count',5),('rate',9),('sleep',61),('dpis',[0]*6),('lod',3),('debounce',True)]:
            with self.subTest(key=key),self.assertRaises(ValueError): import_profile(json.dumps(dict(obj,**{key:value})),RAW)
    def test_bad_backup(self):
        with self.assertRaises(ValueError): import_backup('AA 0E',RAW)
