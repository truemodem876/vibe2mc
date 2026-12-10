import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import i18n,buttons,macros,protocol,profiles
from test_protocol import RAW

class ReleaseTests(unittest.TestCase):
    def test_localization(self):
        with patch.object(i18n,'LANGUAGE','en'):
            self.assertEqual(i18n.tr('Настройки'),'Settings')
            self.assertEqual(i18n.tr('Применить'),'Apply')
            self.assertEqual(i18n.tr('Бегущая радуга'),'Running rainbow')
        with patch.object(i18n,'LANGUAGE','ru'):
            self.assertEqual(i18n.tr('Применить'),'Применить')
    def test_macros_filtered(self):
        left=buttons.LEFT
        visible=buttons.visible_options(3,{0,7},left,left)
        self.assertEqual({macros.binding_slot(v) for v in visible if macros.binding_slot(v) is not None},{0,7})
        empty=buttons.visible_options(3,set(),left,left)
        self.assertFalse(any(macros.binding_slot(v) is not None for v in empty))
        # Do not silently drop an assignment stored on the hardware.
        original=bytes((0x70,12,1,0))
        self.assertIn(original,buttons.visible_options(3,set(),original,original))
        self.assertNotIn(original,empty)
    def test_legacy_profile_with_removed_wake_control(self):
        s=protocol.parse(RAW)
        desired=(s.rate,s.active,s.dpis,s.lod,s.debounce,s.sleep,None,0,None,s.count,49,0)
        text=profiles.export_profile(RAW,desired)
        imported=profiles.import_profile(text,RAW)
        self.assertEqual(imported[8],RAW[55])
    def test_count_normalization(self):
        class Mouse:
            path=b'x'; raw=RAW
            def __init__(self,log):pass
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def config(self):return self.raw
            def transact(self,cmd,p):
                b=bytearray(RAW);b[9:54]=p[10:55];b[15:25]=bytes(10);self.raw=bytes(b)
                return bytes.fromhex('AA 0F AE')+bytes(61)
        with TemporaryDirectory() as d,patch('protocol.DATA',Path(d)),patch('protocol.Mouse',Mouse),patch('protocol.time.sleep'):
            result=protocol.apply(lambda _:None,b'x',RAW,4,1,protocol.parse(RAW).dpis,count=1)
            self.assertEqual((result[11],result[12]),(1,1)); self.assertEqual(result[15:25],bytes(10))
    def test_rejected_count_not_success(self):
        class Mouse:
            path=b'x'
            def __init__(self,log):pass
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def config(self):return RAW
            def transact(self,cmd,p):return bytes.fromhex('AA 0F AE')+bytes(61)
        with TemporaryDirectory() as d,patch('protocol.DATA',Path(d)),patch('protocol.Mouse',Mouse),patch('protocol.time.sleep'):
            with self.assertRaisesRegex(RuntimeError,'число ступеней DPI'):
                protocol.apply(lambda _:None,b'x',RAW,4,1,protocol.parse(RAW).dpis,count=1)
    def test_sleep_rejects_subminute_value(self):
        s=protocol.parse(RAW)
        # Firmware field is whole minutes; do not encode seconds as minutes.
        for sleep in (0,-1,61):
            with self.assertRaises(ValueError):protocol.write_report(RAW,s.rate,s.active,s.dpis,sleep=sleep)
    def test_wake_not_verified_for_normal_write(self):
        class Mouse:
            path=b'x'; raw=RAW
            def __init__(self,log):pass
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def config(self):return self.raw
            def transact(self,cmd,p):
                b=bytearray(RAW);b[9:54]=p[10:55];b[55]=1;self.raw=bytes(b);return bytes.fromhex('AA 0F AE')+bytes(61)
        with TemporaryDirectory() as d,patch('protocol.DATA',Path(d)),patch('protocol.Mouse',Mouse),patch('protocol.time.sleep'):
            actual=protocol.apply(lambda _:None,b'x',RAW,4,4,protocol.parse(RAW).dpis,scroll=1)
            self.assertEqual(actual[48],1)
