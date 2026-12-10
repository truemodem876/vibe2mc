from i18n import tr
from pathlib import Path
from collections import deque
from PySide6.QtCore import Qt, QRectF, QSize, QEvent, Signal
from PySide6.QtGui import QIcon, QPainter, QColor, QPen, QPainterPath
from PySide6.QtWidgets import QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit, QWidget, QTabWidget, QTabBar, QListView

ASSETS=Path(__file__).resolve().parent/'icons'
def icon(name): return QIcon(str(ASSETS/(name+'.svg')))

class NoWheelCombo(QComboBox):
    def __init__(self,parent=None):
        super().__init__(parent)
        # Use Qt's normal list popup (STYLE disables menu-style popup).
        # Cap visible rows, not the view's pixel height: the latter leaves
        # empty space in Qt's popup container with long lists.
        view=QListView(self)
        view.setUniformItemSizes(True)
        self.setView(view)
        self.setMaxVisibleItems(12)
    def wheelEvent(self,event):
        # Closed controls must never change on scrolling. The open list
        # still receives wheel events in its own viewport for scrolling.
        event.ignore()

class NoWheelTabBar(QTabBar):
    def wheelEvent(self,event): event.ignore()

class NoWheelTabs(QTabWidget):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setTabBar(NoWheelTabBar(self))
        # Suppress the native style base line, keeping the QSS active-tab underline.
        self.tabBar().setDrawBase(False)
class NoWheelSpin(QSpinBox):
    def wheelEvent(self,event): event.ignore()
class NoWheelDouble(QDoubleSpinBox):
    def wheelEvent(self,event): event.ignore()
class DpiEdit(QLineEdit):
    cancel=Signal()
    def keyPressEvent(self,event):
        if event.key()==Qt.Key.Key_Escape:
            self.cancel.emit(); event.accept(); return
        super().keyPressEvent(event)

class DpiCard(QWidget):
    """One antialiased outer shape, transparent controls inside it."""
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setFixedHeight(48)
        self.parts=None
    def bind(self,button,stack,field,edit):
        self.parts=(button,stack,field,edit)
        button.toggled.connect(lambda _: self.update())
        stack.currentChanged.connect(lambda _: self.update())
        for w in self.parts:
            w.installEventFilter(self)
    def eventFilter(self,obj,event):
        if event.type() in (QEvent.Type.Enter,QEvent.Type.Leave,QEvent.Type.FocusIn,QEvent.Type.FocusOut,QEvent.Type.EnabledChange):
            self.update()
        return super().eventFilter(obj,event)
    def paintEvent(self,event):
        if self.parts is None: return
        button,stack,field,edit=self.parts
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(self.rect()).adjusted(.5,.5,-.5,-.5)
        path=QPainterPath(); path.addRoundedRect(r,10,10)
        enabled=button.isEnabled()
        editing=stack.currentIndex()==1
        selected=button.isChecked() and enabled
        divider=float(edit.x())
        p.fillPath(path,QColor('#30303e' if enabled else '#262631'))
        p.save(); p.setClipPath(path)
        if enabled and (editing or selected or button.underMouse()):
            fill='#242139' if editing else '#53408b' if selected else '#3b3a4d'
            p.fillRect(QRectF(0,0,divider,self.height()),QColor(fill))
        if enabled and edit.underMouse():
            p.fillRect(QRectF(divider,0,self.width()-divider,self.height()),QColor('#4d4b61'))
        p.setPen(QPen(QColor('#59566c' if enabled else '#343442'),1))
        p.drawLine(int(divider),0,int(divider),self.height())
        p.restore()
        p.setPen(QPen(QColor('#a68af7' if enabled and (selected or editing or button.hasFocus()) else '#464555' if enabled else '#343442'),1))
        p.setBrush(Qt.BrushStyle.NoBrush); p.drawPath(path)

class BatteryHistory(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent); self.samples=deque(maxlen=1200); self.setMinimumHeight(155)
    def add(self,ts,raw,estimate,power):
        self.samples.append((ts,raw,estimate,power)); self.update()
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(36,12,max(1,self.width()-49),max(1,self.height()-40))
        for val in (0,25,50,75,100):
            y=r.bottom()-r.height()*val/100; p.setPen(QPen(QColor('#393849'),1)); p.drawLine(int(r.left()),int(y),int(r.right()),int(y))
            p.setPen(QColor('#a5a2b7')); p.drawText(QRectF(0,y-9,30,18),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,str(val))
        if not self.samples:
            p.drawText(r,Qt.AlignmentFlag.AlignCenter,tr('Ожидание данных…')); return
        start=self.samples[0][0]; end=max(start+1,self.samples[-1][0]); span=end-start
        def x(t): return r.left()+r.width()*(t-start)/span
        for a,b in zip(self.samples,list(self.samples)[1:]):
            if a[3] and b[0]-a[0]<20: p.fillRect(QRectF(x(a[0]),r.top(),x(b[0])-x(a[0]),r.height()),QColor(72,185,143,28))
        for index,color,width in [(1,'#777386',1),(2,'#b5a2ff',2)]:
            path=QPainterPath(); prev=None
            for s in self.samples:
                xx=x(s[0]); yy=r.bottom()-r.height()*s[index]/100
                if prev is None or s[0]-prev>20: path.moveTo(xx,yy)
                else: path.lineTo(xx,yy)
                prev=s[0]
            p.setPen(QPen(QColor(color),width)); p.drawPath(path)
            s=self.samples[-1]; p.drawEllipse(QRectF(x(s[0])-2,r.bottom()-r.height()*s[index]/100-2,4,4))
        p.setPen(QColor('#a5a2b7')); p.drawText(QRectF(r.left(),r.bottom()+5,r.width(),22),Qt.AlignmentFlag.AlignRight,tr('Сейчас'))
        p.drawText(QRectF(r.left(),r.bottom()+5,r.width(),22),Qt.AlignmentFlag.AlignLeft,f"{int(span // 60)}{tr(' мин назад')}")
