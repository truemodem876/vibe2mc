import json,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import macros,buttons,operations,protocol
from test_protocol import RAW
from test_buttons import RAW as KEYS

SLOTS=(bytes.fromhex('32 00 42 04 64 00 02 04 32 00 42 05 00 00 82 05'),)+(b'',)*31
class Mouse:
    def __init__(self,log): self.path=b'x'; self.calls=[]
    def __enter__(self): return self
    def __exit__(self,*args): pass
    def transact(self,cmd,p):
        self.calls.append(cmd)
        if cmd==8: return KEYS
        if cmd==13:
            a=bytearray(p[1:]); a[0]=170; a[3]=sum(a[4:])%256; return bytes(a)
        if cmd==16: return bytes.fromhex('AA 10 A5 05 00 00 00 05').ljust(64,b'\0')
        raise AssertionError(cmd)

class Tests(unittest.TestCase):
    def test_exact_capture(self):
        p,q=list(macros.packets(macros.encode(SLOTS)))
        self.assertEqual(p,bytes.fromhex('00 55 0D 00 00 38 00 00 00 40 00').ljust(65,b'\0'))
        self.assertEqual(q,bytes.fromhex('00 55 0D 00 00 18 38 00 00')+bytes(8)+SLOTS[0]+bytes(32))
        self.assertEqual(sum(q[5:])%256,0x32)
    def test_import(self):
        events=[dict(type=2,code=code,action=act,delay=ms) for code,act,ms in [(4,1,50),(4,2,100),(5,1,50),(5,2,0)]]
        self.assertEqual(macros.decode(macros.import_browser(json.dumps([{'name':'AB','list':events}]))),SLOTS)
    def test_upload_and_no_read(self):
        fake=Mouse(print)
        with TemporaryDirectory() as d,patch('macros.DATA',Path(d)),patch('macros.Mouse',return_value=fake):
            self.assertEqual(macros.upload_library(print,b'x',SLOTS,KEYS),macros.encode(SLOTS)); self.assertEqual(fake.calls,[8,13,13,16]); self.assertEqual(macros.load_library(),macros.encode(SLOTS))
    def test_bad_ack_stops(self):
        fake=Mouse(print); original=fake.transact
        def bad(cmd,p):
            r=original(cmd,p)
            if cmd==13: return r[:8]+b'\xff'+r[9:]
            return r
        fake.transact=bad
        with TemporaryDirectory() as d,patch('macros.DATA',Path(d)),patch('macros.Mouse',return_value=fake):
            with self.assertRaises(RuntimeError): macros.upload_library(print,b'x',SLOTS,KEYS)
            self.assertEqual(fake.calls,[8,13])
    def test_scroll_wake(self):
        s=protocol.parse(RAW); p=protocol.write_report(RAW,s.rate,s.active,s.dpis,scroll=1,wake=1)
        self.assertEqual(p[49],1); self.assertEqual(p[55],1); self.assertEqual(p[56],0)
        b=bytearray(RAW); b[55]=1; self.assertEqual(protocol.write_report(bytes(b),s.rate,s.active,s.dpis)[55],1)
    def test_keycodes(self):
        self.assertEqual(buttons.KEYBOARD[bytes.fromhex('10 01 06 00')],'Ctrl+C'); self.assertEqual(buttons.ACTIONS[bytes.fromhex('30 92 01 00')],'Калькулятор')
    def test_light(self):
        class LightMouse(Mouse):
            def __init__(self,log):super().__init__(log); self.raw=RAW
            def config(self):return self.raw
            def transact(self,cmd,p):
                assert cmd==33 and p==bytes.fromhex('00 55 21 00 00 03 00 00 00 00 00 04').ljust(65,b'\0'); self.raw=self.raw[:9]+bytes([p[11]])+self.raw[10:];return bytes(64)
        with TemporaryDirectory() as d,patch('protocol.DATA',Path(d)),patch('protocol.Mouse',LightMouse),patch('protocol.time.sleep'):
            self.assertEqual(protocol.apply_light(print,b'x',RAW,4)[9],4)
