import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from protocol import write_report,parse,apply
from test_protocol import RAW
from test_buttons import RAW as KEYS
import macros, buttons, operations

EMPTY=(b'',)*32
COPY=macros.parse_text('PRESS CTRL 20\nTAP C 20\nRELEASE CTRL 20')

class FakeMacroMouse:
    def __init__(self,log): self.path=b'test'; self.log=log; self.memory=bytearray(4096)
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def transact(self,cmd,packet,matcher=None):
        if cmd==12:
            n=packet[2]; offset=int.from_bytes(packet[3:5],'little'); raw=(bytes((0xaa,0x0c,0,0,n,0,0,0))+self.memory[offset:offset+n]).ljust(64,b'\0'); assert matcher(raw); return raw
        if cmd==8:return KEYS
        if cmd==13:
            n=packet[5]; offset=int.from_bytes(packet[6:8],'little'); self.memory[offset:offset+n]=packet[9:9+n]
        elif cmd!=16:raise AssertionError(cmd)
        return bytes((0xaa,cmd)).ljust(64,b'\0')

class Tests(unittest.TestCase):
    def test_lighting_preserves_other_bytes(self):
        s=parse(RAW); base=write_report(RAW,s.rate,s.active,s.dpis,s.lod,s.debounce,s.sleep)
        rgb=bytes(range(18)); out=write_report(RAW,s.rate,s.active,s.dpis,s.lod,s.debounce,s.sleep,(6,rgb))
        self.assertEqual(out[10],6); self.assertEqual(out[26:44],rgb)
        self.assertEqual(out[:10],base[:10]); self.assertEqual(out[11:26],base[11:26]); self.assertEqual(out[44:],base[44:])
    def test_lighting_modes_from_probe(self):
        s=parse(RAW)
        for mode in range(7):
            raw=bytearray(RAW); raw[9]=mode
            out=write_report(bytes(raw),s.rate,s.active,s.dpis)
            self.assertEqual(out[10],mode)
        with self.assertRaises(ValueError):write_report(RAW,s.rate,s.active,s.dpis,lighting=(7,bytes(18)))
    def test_lighting_readback(self):
        from test_new import FakeMouse
        class LightMouse(FakeMouse):
            def transact(self,cmd,packet):
                ack=super().transact(cmd,packet); raw=bytearray(self.raw); raw[25:43]=packet[26:44]; self.raw=bytes(raw);return ack
        with TemporaryDirectory() as d,patch('protocol.Mouse',LightMouse),patch('protocol.DATA',Path(d)),patch('protocol.time.sleep'):
            s=parse(RAW); result=apply(lambda _:None,b'test',RAW,s.rate,s.active,s.dpis,lighting=(3,bytes(range(18))))
            self.assertEqual(result[9],3);self.assertEqual(result[25:43],bytes(range(18)))
    def test_macro_roundtrip(self):
        slots=list(EMPTY); slots[2]=COPY; slots[31]=macros.parse_text('WAIT 120\nTAP MOUSE_LEFT 20')
        self.assertEqual(macros.decode(macros.encode(slots)),tuple(slots))
        self.assertEqual(macros.parse_text(macros.format_text(COPY)),COPY)
        self.assertEqual(COPY[2],0x42);self.assertEqual(COPY[-2],0x82)
    def test_macro_invalid(self):
        for text in ['PRESS A','RELEASE A','WAIT 5','WAIT -1\nTAP A','TAP A 65536','TAP UNKNOWN','PRESS A\nPRESS A\nRELEASE A']:
            with self.assertRaises(ValueError): macros.parse_text(text)
        with self.assertRaises(ValueError): macros.decode(b'\xff'*64)
        with self.assertRaises(ValueError): macros.encode([COPY]*31+[COPY*300])
    def test_read_packets_and_partial_failure(self):
        fake=FakeMacroMouse(print); slots=list(EMPTY); slots[2]=COPY; data=macros.encode(slots); fake.memory[:len(data)]=data
        self.assertEqual(macros.decode(macros.read_memory(fake)),tuple(slots))
        self.assertEqual(macros.read_request(56,56)[:5],bytes((6,12,56,56,0)))
        with patch.object(fake,'transact',side_effect=TimeoutError('missing')):
            with self.assertRaises(TimeoutError): macros.read_memory(fake)
    def test_macro_write_backup(self):
        fake=FakeMacroMouse(print); slots=list(EMPTY); slots[0]=COPY
        with TemporaryDirectory() as d,patch('macros.Mouse',return_value=fake),patch('macros.DATA',Path(d)),patch('macros.time.sleep'):
            original=macros.read_memory(fake); log=[]
            actual=macros.apply_macros(log.append,b'test',original,slots,KEYS)
            self.assertEqual(macros.decode(actual),tuple(slots)); self.assertIn('MACRO VERIFY PASS',log)
            self.assertEqual(bytes.fromhex(next(Path(d).glob('macros-*.hex')).read_text()),original)
    def test_macro_assignment_guard(self):
        desired=list(buttons.DEFAULTS);desired[3]=macros.binding(0)
        self.assertEqual(buttons.packet(KEYS,desired)[21:25],bytes((0x70,0,1,0)))
        with patch('buttons.apply_buttons') as write:
            result=operations.apply_changes(lambda _:None,b'test',RAW,None,(KEYS,desired))
            self.assertIn('error',result);write.assert_not_called()
        with patch('macros.read_device_macros',return_value=macros.encode(EMPTY)),patch('buttons.apply_buttons') as write:
            result=operations.apply_changes(lambda _:None,b'test',RAW,None,(KEYS,desired),macro_snapshot=bytes(64))
            self.assertIn('пустой',result['error']);write.assert_not_called()
    def test_macro_before_button(self):
        slots=list(EMPTY);slots[0]=COPY;desired=list(buttons.DEFAULTS);desired[3]=macros.binding(0); order=[]
        with patch('macros.apply_macros',side_effect=lambda *a: order.append('macro') or macros.encode(slots)),patch('buttons.apply_buttons',side_effect=lambda *a: order.append('keys') or KEYS):
            result=operations.apply_changes(lambda _:None,b'test',RAW,None,(KEYS,desired), (bytes(64),slots),bytes(64),KEYS)
        self.assertNotIn('error',result);self.assertEqual(order,['macro','keys'])
if __name__=='__main__':unittest.main()
