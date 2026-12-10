"""GUI regression checks; no device required."""
import os
import unittest
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
try:
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt, QPoint, QPointF
    from PySide6.QtGui import QWheelEvent
except ImportError:
    QApplication=None

@unittest.skipIf(QApplication is None,'PySide6 unavailable')
class WheelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from main import STYLE
        cls.app=QApplication.instance() or QApplication([])
        cls.app.setStyle('Fusion')
        cls.app.setStyleSheet(STYLE)

    def wheel(self,widget,delta):
        event=QWheelEvent(QPointF(5,5),QPointF(5,5),QPoint(),QPoint(0,delta),Qt.MouseButton.NoButton,Qt.KeyboardModifier.NoModifier,Qt.ScrollPhase.NoScrollPhase,False)
        QApplication.sendEvent(widget,event)

    def test_closed_fields_do_not_change(self):
        from widgets import NoWheelCombo,NoWheelSpin,NoWheelDouble
        box=NoWheelCombo(); box.addItems(['A','B','C']); box.setCurrentIndex(1)
        spin=NoWheelSpin(); spin.setValue(5)
        double=NoWheelDouble(); double.setValue(5.5)
        for w in (box,spin,double):
            w.show(); w.setFocus(); self.app.processEvents()
            self.wheel(w,120); self.wheel(w,-240)
        self.assertEqual(box.currentIndex(),1)
        self.assertEqual(spin.value(),5)
        self.assertEqual(double.value(),5.5)
        for w in (box,spin,double): w.close()

    def test_tabs_do_not_change(self):
        from widgets import NoWheelTabs
        from PySide6.QtWidgets import QWidget
        tabs=NoWheelTabs()
        for name in ('A','B','C'): tabs.addTab(QWidget(),name)
        tabs.setCurrentIndex(1); tabs.show(); self.app.processEvents()
        self.wheel(tabs.tabBar(),120); self.wheel(tabs.tabBar(),-240)
        self.assertEqual(tabs.currentIndex(),1); tabs.close()

    def test_tabs_have_no_native_base_line(self):
        from widgets import NoWheelTabs
        tabs=NoWheelTabs()
        self.assertFalse(tabs.tabBar().drawBase())
        tabs.close()

    def test_open_list_has_scrollbar_and_keeps_selection(self):
        from widgets import NoWheelCombo
        box=NoWheelCombo(); box.addItems([str(i) for i in range(60)])
        box.resize(300,40); box.show(); box.showPopup(); self.app.processEvents()
        view=box.view()
        self.assertEqual(box.maxVisibleItems(),12)
        self.assertGreater(view.verticalScrollBar().maximum(),0)
        self.wheel(view.viewport(),-240); self.app.processEvents()
        self.assertEqual(box.currentIndex(),0)
        box.hidePopup(); box.close()
