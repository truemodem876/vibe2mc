"""Live, device-independent LED preview."""
import time
from PySide6.QtCore import Qt, QTimer, QEvent, QRectF
from PySide6.QtGui import QPainter, QPainterPath, QColor, QLinearGradient, QPen, QBrush
from PySide6.QtWidgets import QWidget
from lighting import color_at

class LedPreview(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setMinimumHeight(98)
        self.setMaximumHeight(120)
        self.mode=None
        self.started=time.monotonic()
        self.timer=QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.update)
        self._watched=None
        self.setAccessibleName('Предпросмотр полоски подсветки')

    def set_mode(self,mode):
        if self.mode != mode:
            self.mode=mode
            self.started=time.monotonic()
        self._sync_timer()
        self.update()

    def _sync_timer(self):
        active=self.mode in range(6) if isinstance(self.mode,int) else False
        if active and self.isVisible() and not self.window().isMinimized():
            if not self.timer.isActive(): self.timer.start()
        else: self.timer.stop()

    def showEvent(self,event):
        super().showEvent(event)
        win=self.window()
        if self._watched is not win:
            if self._watched is not None: self._watched.removeEventFilter(self)
            self._watched=win; win.installEventFilter(self)
        self._sync_timer()

    def hideEvent(self,event):
        self.timer.stop()
        super().hideEvent(event)

    def eventFilter(self,obj,event):
        if obj is self._watched and event.type()==QEvent.Type.WindowStateChange:
            self._sync_timer()
        return super().eventFilter(obj,event)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg=QPainterPath(); bg.addRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),12,12)
        p.fillPath(bg,QColor('#191922'))
        p.save()
        w=min(550.,max(1.,self.width()-36.))
        p.translate((self.width()-w)/2,self.height()/2-13)
        p.scale(w/320.,1.)
        shape=QPainterPath(); shape.moveTo(0,8)
        shape.cubicTo(12,17,28,17,48,17)
        shape.cubicTo(126,17,224,14,320,8)
        shape.cubicTo(315,14,309,17,296,18)
        shape.cubicTo(220,23,127,25,48,25)
        shape.cubicTo(20,25,5,21,0,8); shape.closeSubpath()
        p.fillPath(shape,QColor('#363541'))
        if isinstance(self.mode,int) and 0<=self.mode<6:
            t=time.monotonic()-self.started
            colors=[color_at(self.mode,i/32,t) for i in range(33)]
            def gradient(alpha):
                g=QLinearGradient(0,0,320,0)
                for i,rgb in enumerate(colors):
                    # Transparent near darkness, so the off strip remains visible.
                    c=QColor(*rgb); c.setAlpha(round(alpha*max(rgb)/255)); g.setColorAt(i/32,c)
                return g
            for width,alpha in ((19,13),(13,22),(8,40),(4,80)):
                pen=QPen(QBrush(gradient(alpha)),width); pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                p.setPen(pen); p.setBrush(Qt.BrushStyle.NoBrush); p.drawPath(shape)
            p.fillPath(shape,QBrush(gradient(255)))
        p.restore(); p.end()
