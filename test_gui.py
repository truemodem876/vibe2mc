"""Offline regression tests for DPI editing; no HID device is used."""
import os
import unittest
from unittest.mock import patch
from test_protocol import RAW

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt, QCoreApplication, QEvent
    from PySide6.QtTest import QTest
except ImportError:
    QApplication = None


class Prefs:
    def value(self, key, default=None, **kw):
        return default
    def setValue(self, key, value):
        pass


@unittest.skipIf(QApplication is None, 'PySide6 unavailable')
class DpiGuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from main import STYLE
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle('Fusion')
        cls.app.setStyleSheet(STYLE)

    def setUp(self):
        from main import Window
        with patch('main.QSettings', return_value=Prefs()), patch.object(Window, 'setup_tray'), patch.object(Window, 'reload'):
            self.w = Window(auto_start=False)
        self.w.monitor.stop()
        self.w.info = dict(raw=RAW, path=b'test', mode='test', firmware='test', date='')
        self.w.load_widgets()
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.shutdown()
        self.w.hide()
        self.w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def edit(self, text='1500'):
        QTest.mouseClick(self.w.edits[3], Qt.MouseButton.LeftButton)
        self.assertEqual(self.w.inline, 3)
        self.w.inputs[3].setText(text)

    def test_check_click_after_focus_loss(self):
        self.edit()
        self.w.rate.setFocus()
        self.app.processEvents()
        self.assertEqual(self.w.inline, 3)
        QTest.mousePress(self.w.edits[3], Qt.MouseButton.LeftButton)
        self.assertEqual(self.w.inline, 3)
        QTest.mouseRelease(self.w.edits[3], Qt.MouseButton.LeftButton)
        self.assertIsNone(self.w.inline)
        self.assertEqual(self.w.values[3], 1500)
        self.assertTrue(self.w.save.isEnabled())

    def test_apply_commits_open_editor(self):
        self.edit()
        with patch.object(self.w, 'start') as start:
            QTest.mouseClick(self.w.save, Qt.MouseButton.LeftButton)
            self.assertIsNone(self.w.inline)
            self.assertEqual(self.w.values[3], 1500)
            start.assert_called_once()

    def test_key_dropdown_and_common_apply(self):
        import buttons
        from test_buttons import RAW as KEYS
        self.w.keys_loaded(KEYS)
        self.assertEqual(self.w.key_desired(),buttons.DEFAULTS)
        self.assertEqual(self.w.key_boxes[0].currentText(),'Левый клик')
        self.assertFalse(self.w.key_boxes[0].isEnabled())
        self.assertFalse(self.w.save.isEnabled())
        box=self.w.key_boxes[3]
        box.setCurrentIndex(box.findData('30ea0000'))
        self.assertTrue(self.w.key_dirty())
        self.assertTrue(self.w.save.isEnabled())
        from PySide6.QtWidgets import QMessageBox
        with patch.object(self.w,'start') as start,patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes):
            self.w.write()
            start.assert_called_once()

    def test_escape_and_invalid_input(self):
        self.edit('')
        with patch.object(self.w, 'start') as start:
            QTest.mouseClick(self.w.save, Qt.MouseButton.LeftButton)
            start.assert_not_called()
        self.assertEqual(self.w.inline, 3)
        QTest.keyClick(self.w.inputs[3], Qt.Key.Key_Escape)
        self.assertIsNone(self.w.inline)
        self.assertEqual(self.w.values[3], 1400)


@unittest.skipIf(QApplication is None, 'PySide6 unavailable')
class LightingGuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_shutdown_cancels_initial_read(self):
        from main import Window
        with patch('main.QSettings', return_value=Prefs()), patch.object(Window,'setup_tray'), patch.object(Window,'reload') as reload:
            w=Window()
            try:
                self.assertTrue(w.initial_timer.isActive())
                w.shutdown()
                QTest.qWait(150)
                reload.assert_not_called()
                self.assertFalse(w.monitor.isActive())
                self.assertFalse(w.initial_timer.isActive())
            finally:
                w.shutdown(); w.deleteLater()
                QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def test_shutdown_waits_for_worker(self):
        import time
        from threading import Event
        from main import Window
        with patch('main.QSettings', return_value=Prefs()), patch.object(Window,'setup_tray'):
            w=Window(auto_start=False)
        started=Event(); completed=Event()
        def work(log):
            started.set(); time.sleep(.05); completed.set()
        try:
            self.assertFalse(w.initial_timer.isActive())
            self.assertFalse(w.monitor.isActive())
            w.start(work, w.polled, 'poll')
            self.assertTrue(started.wait(2))
            w.shutdown()
            self.assertTrue(completed.is_set())
            self.assertFalse(w.task.isRunning())
            w.start(lambda log: None, w.polled)
            self.assertFalse(w.task.isRunning())
            self.app.processEvents()
        finally:
            w.shutdown(); w.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def test_preview_pauses_when_hidden_or_off(self):
        from lighting_widget import LedPreview
        w=LedPreview();w.resize(400,100);w.show();self.app.processEvents()
        w.set_mode(0);self.assertTrue(w.timer.isActive());w.grab()
        w.set_mode(6);self.assertFalse(w.timer.isActive())
        w.set_mode(1);w.hide();self.app.processEvents();self.assertFalse(w.timer.isActive())
        w.deleteLater()

    def test_preview_is_not_a_write(self):
        from main import Window
        with patch('main.QSettings', return_value=Prefs()), patch.object(Window,'setup_tray'),patch.object(Window,'reload'):
            w=Window(auto_start=False)
        self.addCleanup(self._dispose_window,w)
        w.info=dict(raw=RAW,path=b'test',mode='test',firmware='test',date='')
        w.load_widgets();w.monitor.stop()
        with patch.object(w,'start') as start:
            w.light_mode.setCurrentIndex(w.light_mode.findData(3))
            self.assertEqual(w.led_preview.mode,3)
            self.assertTrue(w.lighting_dirty());start.assert_not_called()
    def _dispose_window(self,w):
        w.shutdown();w.hide();w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


if __name__ == '__main__':
    unittest.main()
