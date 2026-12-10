import unittest
from unittest.mock import patch
import buttons
from operations import read_device, apply_changes
from test_protocol import RAW
from test_buttons import RAW as KEYS
from protocol import parse

SENSOR=(4,4,(400,800,1200,1500,2400,2400),1,4,10)
DESIRED=list(buttons.DEFAULTS)
DESIRED[3]=bytes.fromhex('30 EA 00 00')

class OperationTests(unittest.TestCase):
    def test_string_option_ids(self):
        for data in list(buttons.ACTIONS)+[bytes.fromhex('F0 01 01 00')]:
            self.assertIsInstance(buttons.option_id(data),str)
            self.assertEqual(buttons.option_value(buttons.option_id(data)),data)
        with self.assertRaises(ValueError): buttons.option_value(None)
    def test_observed_layout(self):
        raw=bytearray(KEYS)
        raw[20:32]=bytes.fromhex('30 EA 00 00 30 E9 00 00 F0 01 01 00')
        raw=bytes(raw)
        self.assertTrue(buttons.writable(raw))
        self.assertTrue(buttons.editable(raw,3))
        self.assertFalse(buttons.editable(raw,5))
        desired=list(buttons.decode(raw)); desired[3]=buttons.DEFAULTS[3]
        packet=buttons.packet(raw,desired)
        self.assertEqual(packet[29:33],bytes.fromhex('F0 01 01 00'))
        desired[5]=buttons.DEFAULTS[5]
        with self.assertRaises(ValueError): buttons.packet(raw,desired)
    def test_read_at_startup(self):
        with patch('operations.read_all',return_value={'path':b'x'}), patch('buttons.read_buttons',return_value=KEYS) as read:
            self.assertEqual(read_device(lambda _:None)['keys'],KEYS)
            read.assert_called_once()
    def test_read_failure_nonfatal(self):
        with patch('operations.read_all',return_value={'path':b'x','raw':RAW}), patch('buttons.read_buttons',side_effect=TimeoutError('timeout')):
            result=read_device(lambda _:None)
            self.assertEqual(result['raw'],RAW)
            self.assertIn('keys_error',result)
    def test_only_changed_section(self):
        with patch('operations.apply',return_value=RAW) as sensor,patch('buttons.apply_buttons',return_value=KEYS) as keys:
            self.assertEqual(apply_changes(print,b'x',RAW,None,(KEYS,DESIRED)),{'keys':KEYS})
            sensor.assert_not_called(); keys.assert_called_once()
            keys.reset_mock()
            self.assertEqual(apply_changes(print,b'x',RAW,SENSOR,None),{'raw':RAW})
            keys.assert_not_called(); sensor.assert_called_once()
    def test_partial_result(self):
        with patch('operations.apply',side_effect=RuntimeError('sensor error')),patch('buttons.apply_buttons',return_value=KEYS):
            result=apply_changes(lambda _:None,b'x',RAW,SENSOR,(KEYS,DESIRED))
            self.assertEqual(result['keys'],KEYS)
            self.assertIn('Подтверждена запись: кнопки',result['error'])
    def test_button_failure_skips_sensor(self):
        with patch('operations.apply') as sensor,patch('buttons.apply_buttons',side_effect=RuntimeError('button error')):
            result=apply_changes(lambda _:None,b'x',RAW,SENSOR,(KEYS,DESIRED))
            sensor.assert_not_called(); self.assertIn('error',result)
    def test_validation_before_either_write(self):
        with patch('operations.apply') as sensor,patch('buttons.apply_buttons') as keys:
            with self.assertRaises(ValueError): apply_changes(print,b'x',RAW,SENSOR,(KEYS,[None]*8))
            sensor.assert_not_called(); keys.assert_not_called()
