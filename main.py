from i18n import tr, install_qt
import dialogs
import sys
import time
from pathlib import Path
from datetime import datetime
from PySide6.QtCore import Qt, QThread, Signal, QTimer, QRectF, QSettings, QSize, QLockFile, QUrl
from PySide6.QtGui import QPainter, QColor, QPainterPath, QIcon, QPixmap, QFont, QIntValidator, QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QPushButton, QFrame, QComboBox, QSpinBox, QPlainTextEdit, QTabWidget, QMessageBox,
    QInputDialog, QButtonGroup, QSystemTrayIcon, QMenu, QCheckBox, QScrollArea,
    QToolButton, QStackedWidget, QFileDialog, QColorDialog
)
from protocol import DATA, RATES, SENSOR_MASK, parse, poll
from operations import read_device, apply_changes
from battery import BatteryFilter
from widgets import icon, ASSETS, NoWheelCombo, NoWheelSpin, NoWheelDouble, NoWheelTabs, DpiEdit, DpiCard, BatteryHistory
from profiles import export_profile, import_profile, import_backup
import buttons as keymap
import startup
import macros
from macro_widget import MacroEditor
from lighting import NAMES as LIGHT_NAMES, DESCRIPTIONS as LIGHT_DESCRIPTIONS
from lighting_widget import LedPreview

VERSION = '1.0.0'
BATTERY_POLL_MS = 3000

STYLE = '''
QWidget {background:#17171f;color:#eeeaf6;font-family:Segoe UI;font-size:14px;}
QFrame#panel {background:#22222e;border:1px solid #343443;border-radius:14px;}
QFrame#subpanel {background:#1d1d28;border:1px solid #313041;border-radius:12px;}
QFrame#panel QLabel, QFrame#subpanel QLabel {background:transparent;}
QLabel#muted {color:#a5a2b7;}
QLabel#brand {font-size:29px;font-weight:700;color:#b5a2ff;}
QLabel#big {font-size:27px;font-weight:700;}
QPushButton {background:#30303e;border:1px solid #464555;border-radius:10px;padding:10px 16px;}
QPushButton:hover {background:#3b3a4d;border-color:#59586c;}
QPushButton#primary {background:#7257c7;border-color:#967deb;font-weight:600;padding:11px 18px;}
QPushButton#primary:hover:enabled {background:#7b61d0;}
QPushButton#primary:disabled {background:#292935;border-color:#393948;color:#858196;}
QPushButton:disabled {color:#777486;background:#262631;border-color:#343442;}
QWidget#dpiCard, QStackedWidget#dpiStack {background:transparent;border:none;}
QPushButton#dpi, QPushButton#edit {background:transparent;border:none;border-radius:0;}
QPushButton#dpi {text-align:left;font-size:17px;font-weight:600;padding:12px 14px;}
QPushButton#dpi:checked {color:#f0e8ff;}
QPushButton#dpi:disabled, QPushButton#edit:disabled {background:transparent;color:#777486;}
QPushButton#edit {padding:10px;font-size:16px;}
QToolButton#expander {text-align:left;font-size:15px;font-weight:600;padding:8px 10px;border:none;border-radius:8px;background:#262634;color:#ddd6f8;}
QToolButton#expander:hover {background:#303043;}
QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QLineEdit {
    background:#191922;border:1px solid #454356;border-radius:8px;padding:7px 10px;
    selection-background-color:#7257c7;
}
QComboBox:hover, QSpinBox:hover, QPlainTextEdit:hover {border-color:#5b5a70;}
QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus {border:1px solid #8d73e7;}
QComboBox {combobox-popup: 0;}
QComboBox::drop-down {subcontrol-origin: padding; subcontrol-position: top right; width:28px; border:none; background:#242433; border-top-right-radius:8px; border-bottom-right-radius:8px;}
QComboBox::down-arrow {image:url("@ICONS@/down.svg");width:15px;height:15px;}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {width:18px; border:none; background:#242433;}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {image:url("@ICONS@/up.svg");width:12px;height:12px;}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {image:url("@ICONS@/down.svg");width:12px;height:12px;}
QLineEdit#inlineDpi {font-size:17px;font-weight:600;background:transparent;border:none;padding:10px 12px;}
QComboBox QAbstractItemView {background:#242431;border:1px solid #4a4960;selection-background-color:#7257c7; outline:0; padding:0px;}
QComboBox QAbstractItemView::item {min-height:26px; padding:2px 6px;}
QTabWidget {border:none;}
QTabWidget::pane {border:none;background:transparent;}
QTabBar {border:none;background:transparent;}
QTabBar::tab {padding:11px 12px;color:#aaa6ba;background:transparent;border-bottom:2px solid transparent;}
QTabBar::tab:selected {color:#d7cafc;border-bottom:2px solid #ad92ff;}
QTabBar::tab:hover {color:#c7bddf;}
QScrollArea {border:0;}
QMenu {background:#252532;border:1px solid #444357;border-radius:10px;padding:6px;}
QMenu::item {padding:8px 16px;border-radius:6px;}
QMenu::item:selected {background:#4b3b79;}
QCheckBox {spacing:10px;background:transparent;}
QPushButton#quiet {background:transparent;border:none;color:#a5a2b7;padding:5px 8px;}
QPushButton#quiet:hover {color:#d7cafc;background:#30303e;}
QCheckBox::indicator {width:18px;height:18px;border:1px solid #58576b;border-radius:5px;background:#1f1f2a;}
QCheckBox::indicator:checked {background:#7257c7;border-color:#9a80f0;}
'''.replace('@ICONS@', ASSETS.as_posix())


class Task(QThread):
    result = Signal(object)
    error = Signal(str)
    trace = Signal(str)

    def __init__(self, fn, parent):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            self.result.emit(self.fn(self.trace.emit))
        except Exception as exc:
            self.error.emit(f'{type(exc).__name__}: {exc}')


def label(text, name=None):
    w = QLabel(text)
    if name:
        w.setObjectName(name)
    return w


def panel(name='panel'):
    f = QFrame()
    f.setObjectName(name)
    l = QVBoxLayout(f)
    l.setContentsMargins(17, 14, 17, 14)
    l.setSpacing(10)
    return f, l


def scroll_tab():
    area = QScrollArea()
    area.setWidgetResizable(True)
    content = QWidget()
    l = QVBoxLayout(content)
    l.setContentsMargins(0, 8, 2, 0)
    l.setSpacing(12)
    area.setWidget(content)
    return area, l


class ChargeBar(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(15)
        self.setMaximumHeight(15)
        self.target = None
        self.level = 0.0
        self.power = False
        self.phase = 0
        self.timer = QTimer(self)
        self.timer.setInterval(35)
        self.timer.timeout.connect(self.tick)

    def tick(self):
        active = False
        if self.target is not None and abs(self.level - self.target) > 0.2:
            self.level += (self.target - self.level) * 0.22
            active = True
        elif self.target is not None:
            self.level = float(self.target)
        if self.power and self.target is not None and self.target < 100:
            self.phase = (self.phase + 3) % 240
            active = True
        if active and self.isVisible():
            self.update()
        elif not (self.power and self.target is not None and self.target < 100):
            self.timer.stop()

    def set_state(self, level, power):
        self.target = None if level is None else max(0, min(100, level))
        self.power = power
        if self.target is None:
            self.level = 0.0
        if self.target is not None or (power and (level or 0) < 100):
            self.timer.start()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        rect = QRectF(0, 0, self.width(), self.height())
        p.setBrush(QColor('#393645'))
        p.drawRoundedRect(rect, 6, 6)
        if self.target is None or self.level <= 0:
            return
        shown = max(0.0, min(100.0, self.level))
        fill = QRectF(0, 0, rect.width() * shown / 100, rect.height())
        path = QPainterPath()
        path.addRoundedRect(fill, 6, 6)
        p.fillPath(path, QColor('#55c9a0' if self.power else '#a58af8'))
        if self.power and shown < 100:
            p.setClipPath(path)
            p.setBrush(QColor(255, 255, 255, 55))
            x = (self.phase / 240) * (fill.width() + 70) - 70
            p.drawRoundedRect(QRectF(x, 0, 36, rect.height()), 6, 6)


def tray_icon(level=None, power=False):
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor('#262536'))
    p.drawRoundedRect(QRectF(1, 1, 62, 62), 13, 13)
    p.setBrush(QColor('#55c9a0' if power else '#b5a2ff'))
    p.drawRoundedRect(QRectF(8, 51, 48 * (level or 0) / 100, 5), 2, 2)
    p.setPen(QColor('#f0ebff'))
    f = QFont('Segoe UI')
    f.setPixelSize(25)
    f.setBold(True)
    p.setFont(f)
    p.drawText(QRectF(2, 2, 60, 46), Qt.AlignmentFlag.AlignCenter, str(level) if level is not None else 'V')
    p.end()
    return QIcon(pix)


class Window(QMainWindow):
    def __init__(self, *, auto_start=True):
        super().__init__()
        self.setWindowTitle('Vibe 2MC • ' + VERSION)
        self.resize(920, 790)
        self.setMinimumSize(720, 620)
        self.setWindowIcon(QIcon(str(ASSETS / 'app.ico')))
        self.info = None
        self.task = None
        self.kind = None
        self._shutting_down = False
        self.loading = False
        self.values = [0] * 6
        self.filter = BatteryFilter()
        self.estimate = None
        self.quitting = False
        self.stale = False
        self.saved_notice = False
        self.inline = None
        self.pending = None
        self.poll_count = 0
        self.poll_errors = 0
        self.sleep_display_unit = 'min'
        self.prefs = QSettings('Vibe2MC', 'Vibe2MC')
        self.tray = None
        self.key_raw = None
        self.key_path = None
        self.key_loading = False
        self.key_unlock = False
        self._macro_choice_cache=None

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(12)
        # The device photo is on the left of the entire three-line brand block.
        self.device_photo = QLabel()
        self.device_photo.setObjectName('devicePhoto')
        self.device_photo.setFixedSize(46, 84)
        self.device_photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        photo = QPixmap(str(ASSETS / 'device_mouse.png'))
        if not photo.isNull():
            dpr = max(1.0, self.devicePixelRatioF())
            photo = photo.scaled(QSize(round(46*dpr), round(84*dpr)),
                                 Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
            photo.setDevicePixelRatio(dpr)
            self.device_photo.setPixmap(photo)
        else:
            self.device_photo.hide()
        header.addWidget(self.device_photo, 0, Qt.AlignmentFlag.AlignVCenter)
        brand = QVBoxLayout()
        brand.setSpacing(5)
        brand.addWidget(label('Vibe 2MC', 'brand'))
        brand.addWidget(label('AJ139 V2 MC   /   ' + VERSION, 'muted'))
        self.status = label(tr('Поиск устройства…'), 'muted')
        self.status.setWordWrap(True)
        brand.addWidget(self.status)
        header.addLayout(brand, 1)
        self.refresh = QPushButton(icon('refresh'), tr('Обновить'))
        self.refresh.clicked.connect(self.reload)
        header.addWidget(self.refresh, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(header)

        cards = QHBoxLayout()
        a, al = panel()
        al.addWidget(label(tr('Аккумулятор'), 'muted'))
        self.bat = label('—', 'big')
        al.addWidget(self.bat)
        self.progress = ChargeBar()
        al.addWidget(self.progress)
        self.power_status = label(tr('Ожидание данных'), 'muted')
        al.addWidget(self.power_status)
        cards.addWidget(a, 2)
        b, bl = panel()
        bl.addWidget(label(tr('Текущий DPI'), 'muted'))
        self.current = label('—', 'big')
        bl.addWidget(self.current)
        self.current_rate = label('—', 'muted')
        bl.addWidget(self.current_rate)
        cards.addWidget(b, 1)
        layout.addLayout(cards)

        tabs = NoWheelTabs()
        layout.addWidget(tabs, 1)

        settings, sl = scroll_tab()
        p, pl = panel()
        pl.addWidget(label(tr('Ступени чувствительности')))
        g = QGridLayout()
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(12)
        self.dpis = []
        self.edits = []
        self.stacks = []
        self.dpi_cards = []
        self.inputs = []
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for i in range(6):
            v = QVBoxLayout()
            v.setSpacing(4)
            v.addWidget(label(f"{tr('Ступень ')}{i + 1}", 'muted'))
            card = DpiCard()
            card.setObjectName("dpiCard")
            h = QHBoxLayout(card)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(0)
            b = QPushButton('— DPI')
            b.setObjectName('dpi')
            b.setCheckable(True)
            b.setMinimumHeight(48)
            self.group.addButton(b, i + 1)
            b.clicked.connect(self.changed)
            self.dpis.append(b)
            stack = QStackedWidget()
            stack.setObjectName("dpiStack")
            stack.setFixedHeight(48)
            stack.addWidget(b)
            field = DpiEdit()
            field.setObjectName('inlineDpi')
            field.setValidator(QIntValidator(50, 24000, field))
            field.setMaxLength(5)
            field.returnPressed.connect(lambda i=i: self.finish_dpi(i, True))
            field.cancel.connect(lambda i=i: self.finish_dpi(i, False))
            # Do not switch pages on focus-out: it can run before a button click
            # is delivered, causing the confirmation click to reopen the editor.
            stack.addWidget(field)
            self.stacks.append(stack)
            self.inputs.append(field)
            h.addWidget(stack, 1)
            e = QPushButton(icon('pencil'), '')
            e.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            e.setObjectName('edit')
            e.setMinimumHeight(48)
            e.setFixedWidth(42)
            e.setToolTip(f"{tr('Изменить DPI ступени ')}{i + 1}")
            e.clicked.connect(lambda checked=False, i=i: self.edit_dpi(i))
            self.edits.append(e)
            h.addWidget(e)
            card.bind(b, stack, field, e)
            self.dpi_cards.append(card)
            v.addWidget(card)
            g.addLayout(v, i // 3, i % 3)
        pl.addLayout(g)
        # Retain firmware-reported count internally; changing it is unsupported on tested hardware.
        self.dpi_count = NoWheelCombo(self)
        for n in range(1,7): self.dpi_count.addItem(str(n), n)
        self.dpi_count.hide()
        self.dpi_count.setEnabled(False)
        sl.addWidget(p)

        p, pl = panel()
        base_grid = QGridLayout()
        base_grid.setHorizontalSpacing(12)
        base_grid.setVerticalSpacing(8)
        self.rate = NoWheelCombo()
        self.rate.setMinimumHeight(40)
        base_grid.addWidget(label(tr('Частота опроса'), 'muted'), 0, 0)
        base_grid.addWidget(self.rate, 1, 0)
        pl.addLayout(base_grid)

        self.advanced_btn = QToolButton()
        self.advanced_btn.setObjectName('expander')
        self.advanced_btn.setText(tr('Дополнительно'))
        self.advanced_btn.setIcon(icon('right'))
        self.advanced_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.advanced_btn.setCheckable(True)
        self.advanced_btn.setChecked(False)
        self.advanced_btn.toggled.connect(self.toggle_advanced)
        pl.addWidget(self.advanced_btn)

        self.advanced_box, adv = panel('subpanel')
        adv.addWidget(label(tr('Дополнительные параметры сенсора'), 'muted'))
        adv_grid = QGridLayout()
        adv_grid.setHorizontalSpacing(12)
        adv_grid.setVerticalSpacing(8)
        self.lod = NoWheelCombo()
        self.debounce = NoWheelSpin()
        self.debounce.setSuffix(tr(' мс'))
        self.debounce.setRange(0, 20)
        for w in (self.lod, self.debounce):
            w.setMinimumHeight(40)
        adv_grid.addWidget(label('LOD', 'muted'), 0, 0)
        adv_grid.addWidget(label('Debounce', 'muted'), 0, 1)
        adv_grid.addWidget(self.lod, 1, 0)
        adv_grid.addWidget(self.debounce, 1, 1)
        adv.addLayout(adv_grid)
        self.sensor_flags = {}
        for bit, name, tip in (
            (1, 'Ripple Control', tr('Подавление колебаний при высоком DPI (по описанию AJAZZ — выше 9000).')),
            (16, tr('Коррекция траектории (Angle Snapping)'), tr('Выравнивание движения по прямой.')),
            (32, 'Motion Sync', tr('Синхронизация данных сенсора с опросом.')),
        ):
            cb = QCheckBox(name)
            cb.setToolTip(tip)
            cb.toggled.connect(self.changed)
            self.sensor_flags[bit] = cb
            adv.addWidget(cb)
        self.highspeed = NoWheelCombo()
        self.highspeed.addItem(tr('Выключено (0)'), 0)
        self.highspeed.addItem(tr('Включено (1)'), 1)
        self.highspeed.currentIndexChanged.connect(self.changed)
        adv.addWidget(label('High Speed Mode', 'muted'))
        adv.addWidget(self.highspeed)
        self.sensor_raw_label = label(tr('Флаги сенсора: —'), 'muted')
        self.sensor_raw_label.setWordWrap(True)
        self.advanced_box.setVisible(False)
        pl.addWidget(self.advanced_box)

        self.rate.currentIndexChanged.connect(self.changed)
        self.lod.currentIndexChanged.connect(self.changed)
        self.debounce.valueChanged.connect(self.changed)
        self.scroll_dir=NoWheelCombo(); self.scroll_dir.addItem(tr('Обычное'),0); self.scroll_dir.addItem(tr('Обратное'),1); self.scroll_dir.currentIndexChanged.connect(self.changed)
        pl.addWidget(label(tr('Направление прокрутки'),'muted')); pl.addWidget(self.scroll_dir)
        sl.addWidget(p)
        sl.addStretch()
        tabs.addTab(settings, icon('sensor'), tr('Сенсор'))

        keys, kl = scroll_tab()
        p, pl = panel()
        pl.addWidget(label(tr('Назначения кнопок')))
        self.key_status = label(tr('Ожидание чтения назначений…'), 'muted')
        self.key_status.setWordWrap(True)
        pl.addWidget(self.key_status)
        self.key_read = QPushButton(icon('refresh'), tr('Считать кнопки'))
        self.key_read.setObjectName('quiet')
        self.key_read.setToolTip(tr('Повторно считать назначения с мыши'))
        self.key_read.clicked.connect(self.read_keys)
        self.key_boxes = []
        self.key_keyboard=[]
        for i, name in enumerate(keymap.NAMES[:6]):
            row = QHBoxLayout()
            row.addWidget(label(name), 1)
            combo = NoWheelCombo()
            combo.setMinimumHeight(38)
            combo.addItem('—', None)
            combo.currentIndexChanged.connect(self.keys_changed)
            self.key_boxes.append(combo)
            row.addWidget(combo, 1)
            kb=QPushButton(tr('Клавиша…')); kb.clicked.connect(lambda checked=False,i=i:self.choose_keyboard(i)); self.key_keyboard.append(kb); row.addWidget(kb)
            pl.addLayout(row)
        self.unlock_keys=QCheckBox(tr('Разрешить изменение левой кнопки и кнопки DPI'))
        self.unlock_keys.toggled.connect(self.toggle_key_unlock)
        pl.addWidget(self.unlock_keys)
        self.key_restore = QPushButton(icon('history'), tr('Стандартные назначения'))
        self.key_restore.setObjectName('quiet')
        self.key_restore.clicked.connect(self.restore_keys)
        row = QHBoxLayout()
        row.addWidget(self.key_restore)
        row.addStretch()
        row.addWidget(self.key_read)
        pl.addLayout(row)
        self.key_backup=QPushButton(icon('folder'),tr('Восстановить назначения из копии…'))
        self.key_backup.setObjectName('quiet')
        self.key_backup.clicked.connect(self.restore_key_backup)
        pl.addWidget(self.key_backup)
        kl.addWidget(p)
        kl.addStretch()
        tabs.addTab(keys, icon('mouse'), tr('Кнопки'))

        lighting, ll = scroll_tab()
        p, pl = panel()
        pl.addWidget(label(tr('Подсветка')))
        pl.addWidget(label(tr('Режим подсветки'), 'muted'))
        self.light_mode=NoWheelCombo(); self.light_mode.setMinimumHeight(40)
        self.light_mode.currentIndexChanged.connect(self.changed); pl.addWidget(self.light_mode)
        self.led_preview=LedPreview(); pl.addWidget(self.led_preview)
        self.led_description=label(tr('Предпросмотр · ожидание данных'),'muted'); self.led_description.setWordWrap(True); pl.addWidget(self.led_description)
        self.light_mode.currentIndexChanged.connect(self.update_light_preview)
        self.rgb=bytes(18); self.color_buttons=[]
        self.light_restore=QPushButton(icon('history'),tr('Восстановить режим из копии…')); self.light_restore.clicked.connect(self.restore_lighting); pl.addWidget(self.light_restore)
        note=label(tr('Предпросмотр. Нажмите «Применить», чтобы изменить подсветку мыши.'), 'muted'); note.setWordWrap(True); pl.addWidget(note)
        ll.addWidget(p); ll.addStretch(); tabs.addTab(lighting,icon('light'),tr('Свет'))

        macro_tab, ml=scroll_tab(); p,pl=panel(); pl.addWidget(label(tr('Аппаратные макросы')))
        self.macro_editor=MacroEditor(self); pl.addWidget(self.macro_editor); ml.addWidget(p); ml.addStretch(); tabs.addTab(macro_tab,icon('macro'),tr('Макросы'))

        power, pol = scroll_tab()
        p, pl = panel()
        pl.addWidget(label(tr('Питание мыши')))
        pl.addWidget(label(tr('Таймер сна'), 'muted'))
        sleep_row = QHBoxLayout()
        self.sleep_value = NoWheelDouble()
        self.sleep_value.setMinimumHeight(40)
        self.sleep_unit = NoWheelCombo()
        self.sleep_unit.setMinimumHeight(40)
        self.sleep_unit.addItem(tr('сек'), 'sec')
        self.sleep_unit.addItem(tr('мин'), 'min')
        self.sleep_unit.addItem(tr('ч'), 'hour')
        self.sleep_value.valueChanged.connect(self.changed)
        self.sleep_value.setKeyboardTracking(False)
        self.sleep_value.editingFinished.connect(self.normalize_sleep)
        self.sleep_unit.currentIndexChanged.connect(self.sleep_unit_changed)
        sleep_row.addWidget(self.sleep_value, 2)
        sleep_row.addWidget(self.sleep_unit, 1)
        pl.addLayout(sleep_row)
        note = label(tr('Таймер мыши задаётся целыми минутами (60 секунд — минимум).'), 'muted')
        note.setWordWrap(True)
        pl.addWidget(note)
        pol.addWidget(p)

        p, pl = panel()
        pl.addWidget(label(tr('Мониторинг')))
        self.raw_battery = label(tr('Исходные показания: —'), 'muted')
        pl.addWidget(self.raw_battery)
        pol.addWidget(p)
        p, pl = panel()
        pl.addWidget(label(tr('История заряда')))
        self.history = BatteryHistory()
        pl.addWidget(self.history)
        legend=label(tr('Фиолетовый — оценка · серый — исходные данные · зелёный фон — USB-питание'), 'muted')
        legend.setWordWrap(True)
        pl.addWidget(legend)
        pol.addWidget(p)
        pol.addStretch()
        tabs.addTab(power, icon('battery'), tr('Питание'))

        profiles, pfl = scroll_tab()
        p, pl = panel()
        pl.addWidget(label(tr('Профили')))
        pl.addWidget(label(tr('Сохраняйте настройки сенсора в JSON и загружайте их для редактирования.'), 'muted'))
        self.profile_save = QPushButton(icon('save'), tr('Сохранить профиль…'))
        self.profile_load = QPushButton(icon('folder'), tr('Загрузить профиль…'))
        self.profile_save.clicked.connect(self.save_profile)
        self.profile_load.clicked.connect(lambda: self.load_profile(False))
        pl.addWidget(self.profile_save)
        pl.addWidget(self.profile_load)
        pfl.addWidget(p)
        p, pl = panel()
        pl.addWidget(label(tr('Резервные копии')))
        self.backup_load = QPushButton(icon('history'), tr('Восстановить из копии…'))
        self.backup_load.clicked.connect(lambda: self.load_profile(True))
        pl.addWidget(self.backup_load)
        note=label(tr('Загруженные параметры вступят в силу только после «Применить».'), 'muted')
        note.setWordWrap(True)
        pl.addWidget(note)
        pfl.addWidget(p)
        pfl.addStretch()
        tabs.addTab(profiles, icon('folder'), tr('Профили'))
        app_settings, apl = scroll_tab()
        p, pl = panel()
        pl.addWidget(label('Язык интерфейса / Interface language'))
        self.language=NoWheelCombo()
        self.language.addItem(tr('Русский'),'ru'); self.language.addItem('English','en')
        self.language.setCurrentIndex(self.language.findData(self.prefs.value('language','ru')))
        if self.language.currentIndex()<0: self.language.setCurrentIndex(0)
        self.language.currentIndexChanged.connect(self.language_changed)
        pl.addWidget(self.language)
        pl.addWidget(label(tr('Язык изменится после полного перезапуска программы.'),'muted'))
        apl.addWidget(p)
        p, pl = panel()
        pl.addWidget(label(tr('Уведомления и фоновые задачи')))
        self.auto = QCheckBox(tr('Обновлять заряд автоматически'))
        self.auto.setChecked(self.prefs.value('auto', True, type=bool))
        self.auto.toggled.connect(self.auto_changed)
        pl.addWidget(self.auto)
        self.low = QCheckBox(tr('Уведомлять при заряде около 10%'))
        self.low.setChecked(self.prefs.value('low', True, type=bool))
        self.low.toggled.connect(lambda v: self.prefs.setValue('low', v))
        pl.addWidget(self.low)
        self.hide_on_close = QCheckBox(tr('Сворачивать в трей при закрытии окна'))
        self.hide_on_close.setChecked(self.prefs.value('tray', True, type=bool))
        self.hide_on_close.toggled.connect(lambda v: self.prefs.setValue('tray', v))
        pl.addWidget(self.hide_on_close)
        self.poll_interval=NoWheelCombo()
        for sec in (3,5,10,15,30): self.poll_interval.addItem(f'{sec} s',sec*1000)
        self.poll_interval.setCurrentIndex(max(0,self.poll_interval.findData(self.prefs.value('poll_ms',3000,type=int))))
        self.poll_interval.currentIndexChanged.connect(self.poll_interval_changed)
        pl.addWidget(label(tr('Интервал обновления заряда'),'muted')); pl.addWidget(self.poll_interval)
        self.preview_enabled=QCheckBox(tr('Анимировать предпросмотр подсветки'))
        self.preview_enabled.setChecked(self.prefs.value('animate',True,type=bool))
        self.preview_enabled.toggled.connect(self.preview_changed); pl.addWidget(self.preview_enabled)
        apl.addWidget(p)
        p, pl = panel()
        pl.addWidget(label(tr('Запуск программы')))
        self.launch_windows = QCheckBox(tr('Запускать Vibe 2MC при входе в Windows (в трее)'))
        try:
            self.launch_windows.setChecked(startup.enabled())
        except OSError:
            self.launch_windows.setChecked(False)
        self.launch_windows.setEnabled(sys.platform == 'win32')
        self.launch_windows.toggled.connect(self.change_startup)
        pl.addWidget(self.launch_windows)
        note=label(tr('После переноса папки программы включите автозапуск повторно.'), 'muted')
        note.setWordWrap(True)
        pl.addWidget(note)
        apl.addWidget(p)
        p, pl = panel()
        open_logs=QPushButton(icon('folder'),tr('Открыть папку журналов и резервных копий'))
        open_logs.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(DATA))))
        pl.addWidget(open_logs)
        apl.addWidget(p); apl.addStretch()
        tabs.addTab(app_settings,icon('settings'),tr('Настройки'))
        self.tabs=tabs
        debug = QWidget()
        dl = QVBoxLayout(debug)
        self.fw = label(tr('Прошивка: —'), 'muted')
        self.fw.setWordWrap(True)
        dl.addWidget(self.fw)
        dl.addWidget(self.sensor_raw_label)
        self.logs = QPlainTextEdit()
        self.logs.setReadOnly(True)
        self.logs.setMaximumBlockCount(2000)
        dl.addWidget(self.logs)
        copy = QPushButton(icon('copy'), tr('Скопировать лог'))
        copy.clicked.connect(lambda: QApplication.clipboard().setText(self.logs.toPlainText()))
        dl.addWidget(copy)
        self.debug_index=tabs.addTab(debug, icon('terminal'), tr('Диагностика'))
        tabs.setTabVisible(self.debug_index,False)

        footer = QHBoxLayout()
        self.hint = label('', 'muted')
        self.hint.setWordWrap(True)
        footer.addWidget(self.hint, 1)
        self.save = QPushButton(icon('check'), tr('Применить'))
        self.save.setObjectName('primary')
        self.save.clicked.connect(self.write)
        footer.addWidget(self.save)
        layout.addLayout(footer)

        self.setup_tray()
        self.monitor = QTimer(self)
        self.monitor.setInterval(self.poll_interval.currentData())
        self.monitor.timeout.connect(self.monitor_tick)
        self.initial_timer = QTimer(self)
        self.initial_timer.setSingleShot(True)
        self.initial_timer.timeout.connect(self.initial_load)
        if auto_start:
            self.auto_changed(self.auto.isChecked())
            self.initial_timer.start(100)
        self.set_controls()

    def language_changed(self):
        self.prefs.setValue('language',self.language.currentData())
        self.prefs.sync() if hasattr(self.prefs,'sync') else None

    def poll_interval_changed(self):
        ms=self.poll_interval.currentData()
        if ms is not None:
            self.prefs.setValue('poll_ms',ms)
            if hasattr(self,'monitor'): self.monitor.setInterval(ms)

    def preview_changed(self, value):
        self.prefs.setValue('animate',value)
        self.update_light_preview()

    def initial_load(self):
        if self._shutting_down: return
        if '--tray' in sys.argv and self.tray and not self.isVisible():
            self.start(read_device,self.reconnected,'poll')
        else: self.reload()

    def toggle_advanced(self, checked):
        self.advanced_btn.setIcon(icon('down' if checked else 'right'))
        self.advanced_box.setVisible(checked)

    def setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.hide_on_close.setEnabled(False)
            return
        self.tray = QSystemTrayIcon(tray_icon(), self)
        self.tray.setToolTip(tr('Vibe 2MC • ожидание данных'))
        self.menu = QMenu(self)
        self.menu.addAction(tr('Открыть Vibe 2MC'), self.show_window)
        self.menu.addAction(tr('Обновить заряд'), self.monitor_tick)
        self.menu.addSeparator()
        self.menu.addAction(tr('Выход'), self.exit_app)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(lambda reason: self.show_window() if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick) else None)
        self.tray.show()

    def show_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def exit_app(self):
        self.quitting = True
        self.close()
        self.quitting = False

    def auto_changed(self, value):
        self.prefs.setValue('auto', value)
        if value and not self._shutting_down:
            self.monitor.start()
        else:
            self.monitor.stop()

    def log(self, line):
        line = datetime.now().strftime('%H:%M:%S ') + line
        self.logs.appendPlainText(line)
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            fpath = DATA / 'vibe2mc.log'
            if fpath.exists() and fpath.stat().st_size > 2_000_000:
                fpath.replace(DATA / 'vibe2mc.old.log')
            with fpath.open('a', encoding='utf-8') as f:
                f.write(line + '\n')
        except OSError:
            pass

    def busy(self):
        return self.task is not None

    def desired_sleep_minutes(self):
        unit = self.sleep_display_unit
        value = self.sleep_value.value()
        return round(value / 60) if unit == 'sec' else round(value * 60) if unit == 'hour' else round(value)

    def desired(self):
        return (
            self.rate.currentData(),
            self.group.checkedId(),
            tuple(self.values),
            self.lod.currentData(),
            self.debounce.value(),
            self.desired_sleep_minutes(),
        )

    def sensor_mask(self):
        return sum(bit for bit, cb in self.sensor_flags.items() if cb.isChecked())

    def count_changed(self, *_):
        if self.loading or not self.info: return
        count = self.dpi_count.currentData()
        if self.inline is not None and self.inline >= count:
            self.finish_dpi(self.inline, False)
        defaults=(400,800,1200,1600,2400,3200)
        for i in range(count):
            if not 50<=self.values[i]<=24000 and not (i<parse(self.info['raw']).count and self.values[i]==parse(self.info['raw']).dpis[i]):
                self.values[i]=defaults[i]; self.dpis[i].setText(f'{defaults[i]} DPI')
        if self.group.checkedId() > count:
            self.group.button(count).setChecked(True)
        self.changed()

    def sensor_draft(self):
        return (*self.desired(), None, self.scroll_dir.currentData(),
                None, self.dpi_count.currentData(), self.sensor_mask(), self.highspeed.currentData())

    def dirty(self):
        if not self.info:
            return False
        s = parse(self.info['raw'])
        return self.desired() != (s.rate, s.active, s.dpis, s.lod, s.debounce, s.sleep) or self.scroll_dir.currentData()!=self.info['raw'][48] or self.dpi_count.currentData()!=s.count or self.sensor_mask()!=(self.info['raw'][50]&SENSOR_MASK) or self.highspeed.currentData()!=self.info['raw'][53]

    def any_dirty(self):
        return self.dirty() or self.key_dirty() or self.lighting_dirty() or self.macro_editor.dirty()

    def set_controls(self):
        ready = bool(self.info)
        blocking = self.busy() and self.kind != 'poll'
        self.refresh.setEnabled(not blocking)
        enabled = ready and not blocking
        self.rate.setEnabled(enabled)
        self.lod.setEnabled(enabled)
        self.debounce.setEnabled(enabled)
        self.sleep_value.setEnabled(enabled)
        self.sleep_unit.setEnabled(enabled)
        self.scroll_dir.setEnabled(enabled)
        self.dpi_count.setEnabled(False)
        for cb in self.sensor_flags.values(): cb.setEnabled(enabled)
        self.highspeed.setEnabled(enabled and self.info['raw'][53] in (0,1))
        if not ready or self.stale:
            self.led_preview.set_mode(None)
            self.led_description.setText(tr('Предпросмотр · ожидание данных'))
        else:
            self.update_light_preview()
        count = self.dpi_count.currentData() if self.info else 0
        for i, (w, e) in enumerate(zip(self.dpis, self.edits)):
            allow = enabled and i < count
            w.setEnabled(allow)
            e.setEnabled(allow)
            self.inputs[i].setEnabled(allow)
            self.dpi_cards[i].update()
        self.advanced_btn.setEnabled(ready and not blocking)
        for w in (self.profile_save,self.profile_load,self.backup_load): w.setEnabled(enabled)
        self.save.setEnabled(enabled and not self.stale and (self.any_dirty() or self.inline is not None) and (not self.dirty() or self.rate.currentData() in RATES))
        self.set_key_controls()
        self.light_mode.setEnabled(enabled and not self.stale)
        self.light_restore.setEnabled(enabled and not self.stale)
        for b in self.color_buttons: b.setEnabled(False)
        self.macro_editor.controls(enabled and not self.stale)

    def change_startup(self, value):
        try:
            startup.set_enabled(value)
        except OSError as exc:
            self.launch_windows.blockSignals(True)
            try:
                self.launch_windows.setChecked(startup.enabled())
            except OSError:
                self.launch_windows.setChecked(False)
            finally:
                self.launch_windows.blockSignals(False)
            dialogs.warning(self, 'Vibe 2MC', str(exc))

    def key_desired(self):
        if self.key_raw is None: return None
        old=keymap.decode(self.key_raw)
        return tuple(keymap.option_value(box.currentData()) for box in self.key_boxes)+old[6:]

    def key_dirty(self):
        return self.key_raw is not None and self.key_desired()!=keymap.decode(self.key_raw)

    def keys_changed(self,*_):
        if self.key_loading: return
        self.saved_notice=False
        self.set_controls()
        self.set_hint(tr('Есть несохранённые изменения') if self.any_dirty() else '')
        if self.key_dirty(): self.key_status.setText(tr('Есть несохранённые назначения'))
        elif self.key_raw is not None: self.key_status.setText(tr('Назначения прочитаны'))

    def set_key_controls(self):
        if not hasattr(self,'key_boxes'): return
        ready=bool(self.info) and not self.stale and not (self.busy() and self.kind!='poll')
        loaded=ready and self.key_raw is not None and self.key_path==self.info['path']
        allowed=loaded and keymap.writable(self.key_raw)
        self.key_read.setEnabled(ready)
        for i,box in enumerate(self.key_boxes):
            editable=bool(allowed and keymap.editable(self.key_raw,i,self.key_unlock)); box.setEnabled(editable); self.key_keyboard[i].setEnabled(editable)
        self.key_restore.setEnabled(bool(allowed))
        self.key_backup.setEnabled(bool(allowed))
        self.unlock_keys.setEnabled(bool(allowed))

    def choose_keyboard(self,i):
        if not self.key_keyboard[i].isEnabled(): return
        names=list(dict.fromkeys(keymap.KEYBOARD.values()))
        name,ok=QInputDialog.getItem(self,tr('Клавиатурная команда'),tr('Клавиша или комбинация (можно ввести, например Ctrl+C):'),names,0,True)
        if not ok:return
        data=next((v for v,n in keymap.KEYBOARD.items() if n.casefold()==name.strip().casefold()),None)
        if data is None: dialogs.warning(self,'Vibe 2MC',tr('Неизвестная клавиатурная комбинация.')); return
        box=self.key_boxes[i]; index=box.findData(keymap.option_id(data))
        if index<0: box.addItem(keymap.KEYBOARD[data],keymap.option_id(data)); index=box.count()-1
        box.setCurrentIndex(index)

    def read_keys(self):
        if self.busy():
            if self.kind=='poll': self.pending=self.read_keys
            return
        if not self.info or self.stale: return
        if self.key_dirty() and dialogs.question(self,'Vibe 2MC',tr('Отменить несохранённые назначения?'))!=QMessageBox.StandardButton.Yes: return
        self.key_status.setText(tr('Чтение назначений…'))
        path=self.info['path']
        self.start(lambda log:keymap.read_buttons(log,path),self.keys_loaded,'keys')

    def active_macro_slots(self):
        if self.macro_editor.base is None: return set()
        out=set()
        for i,base in enumerate(self.macro_editor.base):
            try:
                data=macros.parse_text(self.macro_editor.texts[i]) if i in self.macro_editor.texts and self.macro_editor.texts[i]!=macros.format_text(base) else base
                if data: out.add(i)
            except ValueError: pass
        return out

    def refresh_macro_choices(self, force=False):
        if self.key_loading or self.key_raw is None: return
        active=self.active_macro_slots()
        signature=(self.key_raw,frozenset(active))
        if not force and signature==self._macro_choice_cache: return
        self._macro_choice_cache=signature
        self.key_loading=True
        try:
            for i,(box,original) in enumerate(zip(self.key_boxes,keymap.decode(self.key_raw))):
                current=keymap.option_value(box.currentData()) if box.currentData() else original
                if macros.binding_slot(current) is not None and macros.binding_slot(current) not in active and current!=original: current=original
                box.clear()
                for data,name in keymap.visible_options(i,active,current,original).items():
                    box.addItem(name,keymap.option_id(data))
                for data in (original,current):
                    if box.findData(keymap.option_id(data))<0:
                        box.addItem(keymap.options(i).get(data,tr('Неизвестно: ')+data.hex(' ').upper()),keymap.option_id(data))
                box.setCurrentIndex(box.findData(keymap.option_id(current)))
                box.setMaxVisibleItems(12)
        finally: self.key_loading=False

    def keys_loaded(self,raw):
        self.key_loading=True
        try:
            self.key_raw=raw
            self.key_path=self.info['path']
            for box,value in zip(self.key_boxes,keymap.decode(raw)):
                box.clear(); box.addItem('—',keymap.option_id(value))
            self.key_status.setText(tr('Назначения прочитаны') if keymap.writable(raw) else tr('Только чтение: формат таблицы не подтверждён.'))
        finally: self.key_loading=False
        self.refresh_macro_choices(force=True)
        self.set_controls()
        if self.kind=='keys': self.set_hint(tr('Есть несохранённые изменения') if self.any_dirty() else '')

    def toggle_key_unlock(self, checked):
        if checked:
            reply=dialogs.warning(self,tr('Изменение основных кнопок'),
                tr('Изменение левой кнопки или кнопки DPI может лишить привычного управления. Левый клик должен остаться хотя бы на одной кнопке. Перед записью создаётся резервная копия. Используйте дополнительную мышь или клавиатуру для восстановления. Продолжить?'),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if reply != QMessageBox.StandardButton.Yes:
                self.unlock_keys.blockSignals(True)
                self.unlock_keys.setChecked(False)
                self.unlock_keys.blockSignals(False)
                return
        self.key_unlock=checked
        if not checked and self.key_raw is not None:
            self.key_loading=True
            try:
                for i in (0,5):
                    box=self.key_boxes[i]
                    box.setCurrentIndex(box.findData(keymap.option_id(keymap.decode(self.key_raw)[i])))
            finally: self.key_loading=False
            self.keys_changed()
        self.set_controls()

    def load_key_draft(self, desired):
        keymap.packet(self.key_raw,desired,self.key_unlock)
        self.key_loading=True
        try:
            for i,box in enumerate(self.key_boxes):
                index=box.findData(keymap.option_id(desired[i]))
                if index<0 and desired[i] in keymap.options(i) and (macros.binding_slot(desired[i]) is None or macros.binding_slot(desired[i]) in self.active_macro_slots()):
                    box.addItem(keymap.options(i)[desired[i]],keymap.option_id(desired[i])); index=box.count()-1
                if index<0: raise ValueError(tr('Назначение недоступно в этой версии.'))
                box.setCurrentIndex(index)
        finally: self.key_loading=False
        self.keys_changed()

    def restore_keys(self):
        if not self.key_raw or not keymap.writable(self.key_raw): return
        old=keymap.decode(self.key_raw)
        desired=list(old)
        for i in range(6):
            if keymap.editable(self.key_raw,i,self.key_unlock):
                # Preserve native DPI code when already present. Exact recovery
                # after remapping is available from the automatically saved file.
                desired[i]=old[i] if i==5 and old[i]==keymap.DPI_NATIVE else keymap.DEFAULTS[i]
        try: self.load_key_draft(desired)
        except ValueError as exc: dialogs.warning(self,'Vibe 2MC',str(exc))

    def restore_key_backup(self):
        if not self.key_raw: return
        name,_=QFileDialog.getOpenFileName(self,tr('Восстановить назначения кнопок'),str(DATA),tr('Копии кнопок (buttons-*.hex)'))
        if not name: return
        try:
            path=Path(name)
            if path.stat().st_size>4096: raise ValueError(tr('Файл слишком большой.'))
            raw=bytes.fromhex(path.read_text(encoding='ascii'))
            self.load_key_draft(keymap.decode(raw))
            self.set_hint(tr('Назначения загружены. Нажмите «Применить».'))
        except (OSError,ValueError) as exc: dialogs.warning(self,'Vibe 2MC',str(exc))

    def lighting_dirty(self):
        return bool(self.info) and self.light_mode.currentData() != self.info['raw'][9]

    def paint_colors(self):
        for i,b in enumerate(self.color_buttons):
            color=self.rgb[i*3:i*3+3]; c=QColor(*color)
            b.setStyleSheet('background:'+c.name()+';color:'+('#17171f' if c.lightness()>145 else '#eeeaf6')+';')
            b.setToolTip(c.name().upper())

    def pick_color(self,i):
        c=QColorDialog.getColor(QColor(*self.rgb[i*3:i*3+3]),self,tr('Цвет ступени DPI'))
        if c.isValid():
            self.rgb=self.rgb[:i*3]+bytes((c.red(),c.green(),c.blue()))+self.rgb[i*3+3:]; self.paint_colors(); self.changed()

    def update_light_preview(self,*_):
        mode=self.light_mode.currentData()
        self.led_preview.set_mode(mode if not hasattr(self,"preview_enabled") or self.preview_enabled.isChecked() else None)
        self.led_description.setText(LIGHT_DESCRIPTIONS[mode] if isinstance(mode,int) and 0<=mode<7 else tr('Неизвестный режим · предпросмотр недоступен'))

    def load_lighting(self,raw):
        self.light_mode.blockSignals(True)
        try:
            self.light_mode.clear()
            for i,name in enumerate(LIGHT_NAMES): self.light_mode.addItem(f'{name} · {i}',i)
            if raw[9]>6: self.light_mode.addItem(f"{tr('Неизвестный режим ')}{raw[9]}",raw[9])
            self.light_mode.setCurrentIndex(self.light_mode.findData(raw[9]))
        finally:
            self.light_mode.blockSignals(False)
        self.update_light_preview()
        self.rgb=raw[25:43]; self.paint_colors()

    def restore_lighting(self):
        name,_=QFileDialog.getOpenFileName(self,tr('Восстановить подсветку'),str(DATA),tr('Копии настроек (backup-*.hex)'))
        if not name:return
        try:
            p=Path(name)
            if p.stat().st_size>4096: raise ValueError(tr('Файл слишком большой.'))
            raw=bytes.fromhex(p.read_text(encoding='ascii')); parse(raw)
            if raw[9]>6: raise ValueError(tr('Неизвестный режим подсветки.'))
            self.light_mode.setCurrentIndex(self.light_mode.findData(raw[9])); self.changed()
        except (OSError,ValueError) as exc: dialogs.warning(self,'Vibe 2MC',str(exc))

    def read_macros(self):
        if not self.info or self.stale:return
        if self.macro_editor.dirty() and dialogs.question(self,'Vibe 2MC',tr('Отменить несохранённые макросы?'))!=QMessageBox.StandardButton.Yes:return
        try: self.macro_editor.loaded(macros.load_library(),self.info['path'])
        except (OSError,ValueError) as exc: dialogs.warning(self,'Vibe 2MC',str(exc))

    def set_hint(self, text=''):
        self.hint.setText(text)

    def changed(self, *_):
        if self.loading:
            return
        self.saved_notice = False
        self.refresh_macro_choices()
        self.set_controls()
        self.set_hint(tr('Есть несохранённые изменения') if self.any_dirty() else '')

    def edit_dpi(self, i):
        if not self.info or (self.busy() and self.kind != 'poll'):
            return
        if self.inline == i:
            self.finish_dpi(i, True)
            return
        if self.inline is not None and not self.finish_dpi(self.inline, True):
            return
        self.inline = i
        field = self.inputs[i]
        field.setText(str(self.values[i]))
        self.stacks[i].setCurrentIndex(1)
        self.edits[i].setIcon(icon('check'))
        self.edits[i].setToolTip(tr('Подтвердить DPI'))
        field.setFocus()
        field.selectAll()
        self.set_controls()

    def finish_dpi(self, i, commit):
        if self.inline != i: return True
        field = self.inputs[i]
        if commit and not field.hasAcceptableInput():
            self.set_hint(tr('DPI: допустимо 50–24000.'))
            field.setFocus()
            field.selectAll()
            return False
        if commit:
            self.values[i] = int(field.text())
            self.dpis[i].setText(f'{self.values[i]} DPI')
        self.inline = None
        self.stacks[i].setCurrentIndex(0)
        self.edits[i].setIcon(icon('pencil'))
        self.edits[i].setToolTip(f"{tr('Изменить DPI ступени ')}{i + 1}")
        self.changed()
        return True

    def save_profile(self):
        if not self.info: return
        if self.inline is not None and not self.finish_dpi(self.inline, True): return
        try:
            text=export_profile(self.info['raw'],self.sensor_draft())
            DATA.mkdir(parents=True,exist_ok=True)
            name,_=QFileDialog.getSaveFileName(self,tr('Сохранить профиль'),str(DATA/'profile.json'),'Vibe 2MC (*.json)')
            if name: Path(name).write_text(text,encoding='utf-8'); self.set_hint(tr('Профиль сохранён!'))
        except Exception as exc: dialogs.warning(self,'Vibe 2MC',str(exc))

    def load_profile(self, backup):
        if not self.info: return
        if self.inline is not None and not self.finish_dpi(self.inline,True): return
        if self.dirty() and dialogs.question(self,'Vibe 2MC',tr('Заменить текущие несохранённые изменения?'))!=QMessageBox.StandardButton.Yes: return
        name,_=QFileDialog.getOpenFileName(self,tr('Выбрать резервную копию') if backup else tr('Загрузить профиль'),str(DATA),tr('Резервные копии (*.hex)') if backup else 'Vibe 2MC (*.json)')
        if not name: return
        try:
            path=Path(name)
            if path.stat().st_size>65536: raise ValueError(tr('Файл слишком большой'))
            text=path.read_text(encoding='utf-8')
            desired=import_backup(text,self.info['raw'],extended=True,include_highspeed=True) if backup else import_profile(text,self.info['raw'])
            rate,active,dpis,lod,debounce,sleep=desired[:6]
            if len(desired)>=11 and desired[9]!=parse(self.info['raw']).count:
                raise ValueError(tr('Несовместимое число ступеней DPI'))
            self.loading=True
            try:
                self.rate.setCurrentIndex(self.rate.findData(rate))
                self.lod.setCurrentIndex(self.lod.findData(lod))
                self.debounce.setValue(debounce)
                self.set_sleep_raw(sleep)
                self.values=list(dpis)
                for w,v in zip(self.dpis,dpis): w.setText(f'{v} DPI')
                if len(desired)>=11:
                    _,scroll,wake,count,flags=desired[6:11]
                    self.scroll_dir.setCurrentIndex(self.scroll_dir.findData(scroll))
                    self.dpi_count.setCurrentIndex(self.dpi_count.findData(count))
                    for bit,cb in self.sensor_flags.items(): cb.setChecked(bool(flags & bit))
                    if len(desired)==12: self.highspeed.setCurrentIndex(self.highspeed.findData(desired[11]))
                else:
                    self.dpi_count.setCurrentIndex(self.dpi_count.findData(parse(self.info['raw']).count))
                self.group.button(active).setChecked(True)
            finally: self.loading=False
            self.changed()
            self.set_hint(tr('Параметры загружены. Нажмите «Применить».') if self.dirty() else tr('Параметры уже совпадают.'))
        except Exception as exc: dialogs.warning(self,'Vibe 2MC',str(exc))

    def display_config(self):
        s = parse(self.info['raw'])
        self.current.setText(f'{s.dpis[s.active-1]} DPI')
        self.current_rate.setText(f'{RATES.get(s.rate, "?")} Hz')
        self.status.setText(tr('● Подключено  /  ') + self.info['mode'])
        self.fw.setText(tr('Прошивка: ') + self.info['firmware'] + '  /  ' + self.info['date'])

    def configure_sleep(self, minutes, unit):
        old_loading = self.loading
        self.loading = True
        try:
            self.sleep_display_unit=unit
            self.sleep_unit.setCurrentIndex(self.sleep_unit.findData(unit))
            low,high=min(1,minutes),max(60,minutes)
            if unit=='sec':
                self.sleep_value.setDecimals(0); self.sleep_value.setRange(low*60,high*60); self.sleep_value.setSingleStep(60); self.sleep_value.setValue(minutes*60)
            elif unit=='hour':
                self.sleep_value.setDecimals(3); self.sleep_value.setRange(round(low/60,3),round(high/60,3)); self.sleep_value.setSingleStep(0.017); self.sleep_value.setValue(minutes/60)
            else:
                self.sleep_value.setDecimals(0); self.sleep_value.setRange(low,high); self.sleep_value.setSingleStep(1); self.sleep_value.setValue(minutes)
        finally: self.loading=old_loading

    def normalize_sleep(self):
        if self.info and not self.loading:
            self.configure_sleep(self.desired_sleep_minutes(),self.sleep_display_unit)
            self.changed()

    def set_sleep_raw(self, minutes):
        self.configure_sleep(minutes,self.sleep_display_unit)

    def sleep_unit_changed(self):
        if self.loading: return
        minutes=self.desired_sleep_minutes() if self.info else 10
        self.configure_sleep(minutes,self.sleep_unit.currentData())
        self.changed()

    def load_widgets(self):
        self.loading = True
        try:
            s = parse(self.info['raw'])
            self.display_config()
            self.rate.clear()
            for code, hz in RATES.items():
                self.rate.addItem(f'{hz} Hz', code)
            if s.rate not in RATES:
                self.rate.addItem(f"{tr('Неизвестный код ')}{s.rate}", s.rate)
            self.rate.setCurrentIndex(self.rate.findData(s.rate))
            self.lod.clear()
            for n in (1, 2):
                self.lod.addItem(f"{n}{tr(' мм')}", n)
            if s.lod not in (1, 2):
                self.lod.addItem(f"{tr('Код ')}{s.lod}", s.lod)
            self.lod.setCurrentIndex(self.lod.findData(s.lod))
            self.debounce.setMaximum(max(20, s.debounce))
            self.debounce.setValue(s.debounce)
            self.set_sleep_raw(s.sleep)
            self.values = list(s.dpis)
            for w, value in zip(self.dpis, s.dpis):
                w.setText(f'{value} DPI')
            self.group.button(s.active).setChecked(True)
            raw=self.info['raw']
            self.scroll_dir.clear(); self.scroll_dir.addItem(tr('Обычное'),0); self.scroll_dir.addItem(tr('Обратное'),1)
            if raw[48] not in (0,1): self.scroll_dir.addItem(f"{tr('Код ')}{raw[48]}",raw[48])
            self.scroll_dir.setCurrentIndex(self.scroll_dir.findData(raw[48]))
            self.dpi_count.setCurrentIndex(self.dpi_count.findData(s.count))
            for bit,cb in self.sensor_flags.items(): cb.setChecked(bool(raw[50]&bit))
            self.highspeed.clear(); self.highspeed.addItem(tr('Выключено (0)'),0); self.highspeed.addItem(tr('Включено (1)'),1)
            if raw[53] not in (0,1): self.highspeed.addItem(f"{tr('Неизвестный код ')}{raw[53]}",raw[53])
            self.highspeed.setCurrentIndex(self.highspeed.findData(raw[53]))
            self.sensor_raw_label.setText(f"{tr('Флаги сенсора: 0x')}{raw[50]:02X}{tr(' · неизвестные биты: 0x')}{raw[50] & ~SENSOR_MASK:02X}{tr(' (только чтение)')}")
            self.load_lighting(raw)
        finally:
            self.loading = False
        self.set_controls()

    def update_battery(self, percent, power, log=True):
        self.stale = False
        self.estimate, alert = self.filter.update(percent, power)
        self.history.add(time.monotonic(),percent,self.estimate,power)
        self.bat.setText(f'~{self.estimate}%')
        self.bat.setStyleSheet('color:#74dfb4;' if power else '')
        self.progress.set_state(self.estimate, power)
        self.power_status.setText((tr('⚡ На зарядке') if percent < 100 else tr('⚡ USB-питание · 100%')) if power else tr('От аккумулятора  •  Оценка заряда'))
        self.power_status.setStyleSheet('color:#74dfb4;' if power else '')
        self.raw_battery.setText(f"{tr('Исходные показания: ')}{percent}%  •  " + (tr('На зарядке') if power else tr('От аккумулятора')))
        if log:
            self.log(f'BATTERY raw={percent}% estimate={self.estimate}% USB={int(power)}')
        if self.tray:
            self.tray.setIcon(tray_icon(self.estimate, power))
            self.tray.setToolTip(f'Vibe 2MC • ~{self.estimate}%'+(tr(' • зарядка') if power else ''))
            if alert and self.low.isChecked():
                self.tray.showMessage('Vibe 2MC', f"{tr('Заряд мыши около ')}{self.estimate}{tr('%. Пора зарядить.')}", QSystemTrayIcon.MessageIcon.Warning, 5000)

    def start(self, fn, success, kind='manual'):
        if self._shutting_down or self.busy():
            return
        self.kind = kind
        self.task = Task(fn, self)
        self.task.trace.connect(self.log)
        self.task.result.connect(success)
        self.task.error.connect(self.failed)
        self.task.finished.connect(self.finished)
        self.set_controls()
        self.task.start()

    def finished(self):
        task = self.task
        if task is None: return
        task.wait()
        self.task = None
        self.kind = None
        task.deleteLater()
        if self._shutting_down: return
        self.set_controls()
        pending,self.pending=self.pending,None
        if pending: QTimer.singleShot(0,lambda: None if self._shutting_down else pending())

    def failed(self, msg):
        if self._shutting_down: return
        self.log('ERROR ' + msg)
        if self.kind == 'macros':
            self.macro_editor.reset(tr('Чтение макросов не удалось: ')+msg); self.set_controls(); return
        if self.kind == 'keys':
            self.clear_keys(tr('Не удалось считать назначения: ')+msg)
            return
        if self.kind == 'poll':
            self.poll_errors += 1
            self.stale = True
            self.power_status.setText(tr('Нет свежих данных • мышь спит или отключена'))
            self.power_status.setStyleSheet('')
            self.progress.set_state(self.estimate, False)
            self.bat.setStyleSheet('color:#a5a2b7;')
            self.status.setText(tr('○ Ожидание ответа') + ('  /  '+self.info['mode'] if self.info else ''))
            if self.tray:
                self.tray.setToolTip(tr('Vibe 2MC • заряд не обновлён'))
                self.tray.setIcon(tray_icon(self.estimate or None, False))
            return
        self.info = None
        self.macro_editor.reset(tr('Требуется повторное чтение.'))
        self.clear_keys(tr('Требуется повторное чтение.'))
        self.poll_errors = 1
        self.filter.reset()
        self.estimate = None
        self.status.setText(tr('Ошибка связи или проверки'))
        self.set_hint(tr('Обновите данные перед следующей попыткой'))
        self.bat.setText('—')
        self.bat.setStyleSheet('')
        self.power_status.setText(tr('Нет данных'))
        self.power_status.setStyleSheet('')
        self.progress.set_state(None, False)
        self.current.setText('—')
        self.current_rate.setText('—')
        self.fw.setText('—')
        self.raw_battery.setText(tr('Исходные показания: —'))
        if self.tray:
            self.tray.setIcon(tray_icon())
            self.tray.setToolTip(tr('Vibe 2MC • нет данных'))
        self.set_controls()
        dialogs.warning(self, 'Vibe 2MC', msg)

    def reload(self):
        if self.busy():
            if self.kind=='poll': self.pending=self.reload
            return
        if self.inline is not None and not self.finish_dpi(self.inline,True): return
        if self.any_dirty() and dialogs.question(self, 'Vibe 2MC', tr('Отменить несохранённые изменения?')) != QMessageBox.StandardButton.Yes:
            return
        self.status.setText(tr('Чтение устройства…'))
        self.start(read_device, self.loaded)

    def loaded(self, info):
        if self._shutting_down: return
        if not self.info or self.info['path'] != info['path']:
            self.filter.reset()
        self.key_raw=None
        self.key_path=None
        self.info = info
        self.macro_editor.reset()
        self.poll_errors = 0
        self.load_widgets()
        try: self.macro_editor.loaded(macros.load_library(),info['path'])
        except (OSError,ValueError) as exc: self.log('MACRO LIBRARY '+str(exc))
        self.update_battery(info['battery'], info['charging'])
        if info.get('keys') is not None:
            self.keys_loaded(info['keys'])
        else:
            self.clear_keys(info.get('keys_error',tr('Назначения не считаны.')))
        self.saved_notice = False
        self.set_hint('')
        if self.auto.isChecked(): self.monitor.start()

    def clear_keys(self, message):
        self.key_loading=True
        try:
            self.key_raw=None
            self.key_path=None
            for box in self.key_boxes:
                box.clear()
                box.addItem('—',None)
            self.key_status.setText(message)
        finally: self.key_loading=False
        self.set_controls()

    def monitor_tick(self):
        if self._shutting_down or self.busy() or self.pending or QApplication.activeModalWidget(): return
        self.poll_count += 1
        # Failed links: retry every 15 seconds, never erase an edited draft.
        if self.poll_errors and self.poll_count % 5: return
        if not self.info or (self.stale and not self.any_dirty() and self.inline is None and not QApplication.activePopupWidget()):
            self.start(read_device,self.reconnected,'poll')
            return
        path=self.info['path']
        config=self.poll_count%5==0 and self.inline is None and not self.dirty() and not self.lighting_dirty() and not QApplication.activePopupWidget() and self.isVisible()
        self.start(lambda log:poll(log,path,config),self.polled,'poll')

    def reconnected(self, info):
        if self._shutting_down: return
        if self.info and (self.any_dirty() or self.inline is not None or QApplication.activePopupWidget()):
            return
        self.poll_errors=0
        self.loaded(info)

    def polled(self, result):
        if self._shutting_down: return
        self.poll_errors=0
        self.info.update(battery=result['battery'], charging=result['charging'])
        self.update_battery(result['battery'], result['charging'])
        self.status.setText(tr('● Подключено  /  ') + self.info['mode'])
        if 'raw' in result and self.inline is None and not self.dirty() and not self.lighting_dirty() and not QApplication.activePopupWidget():
            old=self.info['raw']; new=result['raw']
            self.info['raw']=new
            if old[8:54]!=new[8:54] or old[56:]!=new[56:]: self.load_widgets()
        if self.saved_notice and not self.any_dirty():
            self.saved_notice=False; self.set_hint('')

    def write(self):
        if self.inline is not None and not self.finish_dpi(self.inline,True): return
        if self.busy():
            if self.kind=='poll': self.pending=self.write
            return
        if not self.info or self.stale or not self.any_dirty(): return
        raw = self.info['raw']
        path = self.info['path']
        sensor = self.sensor_draft() if self.dirty() else None
        light=self.light_mode.currentData() if self.lighting_dirty() else None
        keys = (self.key_raw,self.key_desired(),self.key_unlock) if self.key_dirty() else None
        macro=None
        try:
            if self.macro_editor.dirty():
                if self.macro_editor.path!=path: raise ValueError(tr('Считайте макросы повторно.'))
                macro=(self.macro_editor.raw,self.macro_editor.desired())
            if keys:
                if self.key_path!=path: raise ValueError(tr('Подключение изменилось. Обновите данные.'))
                keymap.packet(*keys)
                old=keymap.decode(self.key_raw)
                new_slots=[macros.binding_slot(v) for i,v in enumerate(keys[1]) if v!=old[i] and macros.binding_slot(v) is not None]
                if new_slots:
                    if self.macro_editor.path!=path or self.macro_editor.raw is None: raise ValueError(tr('Сначала откройте локальную библиотеку во вкладке «Макросы».'))
                    available=macro[1] if macro is not None else self.macro_editor.base
                    if any(not available[i] for i in new_slots): raise ValueError(tr('Нельзя назначить пустой макрос.'))
                    if macro is None: macro=(self.macro_editor.raw,available)
        except ValueError as exc:
            self.set_hint(str(exc)); return
        if macro is not None:
            if dialogs.question(self,'Vibe 2MC',tr('Заменить библиотеку макросов в мыши локальной? Существующие аппаратные макросы не считаны и могут быть потеряны. Сохраняется только локальная копия. Возможна частичная запись. Продолжить?'))!=QMessageBox.StandardButton.Yes: return
        self.set_hint(tr('Сохранение…'))
        snapshot=self.macro_editor.raw if self.macro_editor.path==path else None
        expected_keys=self.key_raw
        self.start(lambda log: apply_changes(log,path,raw,sensor,keys,macro,snapshot,expected_keys,local=True,light=light), self.saved)

    def saved(self, result):
        if self._shutting_down: return
        if result.get('macros') is not None:
            self.macro_editor.loaded(result['macros'],self.info['path'])
        if result.get('raw') is not None:
            self.info['raw']=result['raw']
            self.load_widgets()
        if result.get('keys') is not None:
            self.keys_loaded(result['keys'])
        if result.get('error'):
            # A write may have reached the device even without verification.
            self.stale=True
            self.info=None
            self.macro_editor.reset(tr('Требуется повторное чтение.'))
            self.clear_keys(tr('Требуется повторное чтение.'))
            self.monitor.stop()
            self.status.setText(tr('○ Требуется обновление данных'))
            self.set_hint(tr('Сохранение не завершено. Обновите данные.'))
            self.set_controls()
            dialogs.warning(self,'Vibe 2MC',result['error'])
            return
        self.saved_notice = True
        self.set_hint(tr('Сохранено!'))

    def shutdown(self):
        """Stop scheduled HID work and join the current worker before Qt teardown."""
        self._shutting_down = True
        self.initial_timer.stop()
        self.monitor.stop()
        self.pending = None
        if self.task is not None:
            self.task.wait()
        if self.tray:
            self.tray.hide()

    def closeEvent(self, event):
        if self.inline is not None and not self.finish_dpi(self.inline,True):
            event.ignore()
            return
        if self.busy() and self.kind != 'poll':
            event.ignore()
            return
        if self.any_dirty():
            if dialogs.question(self, 'Vibe 2MC', tr('Закрыть без сохранения изменений?')) != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            if self.info: self.load_widgets()
            if self.macro_editor.raw is not None and self.info: self.macro_editor.loaded(self.macro_editor.raw,self.info['path'])
            if self.key_raw is not None and self.info: self.keys_loaded(self.key_raw)
            self.set_hint('')
        if self.tray and self.hide_on_close.isChecked() and not self.quitting:
            self.hide()
            event.ignore()
            return
        self.shutdown()
        event.accept()
        QApplication.instance().quit()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    install_qt(app)
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon(str(ASSETS / 'app.ico')))
    if '--smoke-test' in sys.argv:
        import hid  # Verify the bundled native HID module can load, without opening a device.
        assert not QPixmap(str(ASSETS / 'device_mouse.png')).isNull()
        assert not app.windowIcon().isNull()
        w = Window(auto_start=False)
        app.aboutToQuit.connect(w.shutdown)
        w.show()
        QTimer.singleShot(0, app.quit)
        result = app.exec()
        w.shutdown()
        sys.exit(result)
    try:
        DATA.mkdir(parents=True,exist_ok=True)
    except OSError as exc:
        dialogs.warning(None,'Vibe 2MC',str(exc))
        sys.exit(1)
    lock=QLockFile(str(DATA/'instance.lock'))
    if not lock.tryLock(0):
        if '--tray' not in sys.argv:
            dialogs.information(None,'Vibe 2MC',tr('Программа уже запущена или папка недоступна. Проверь системный трей.'))
        sys.exit(0)
    w = Window()
    app.aboutToQuit.connect(w.shutdown)
    if '--tray' not in sys.argv or not w.tray: w.show()
    result=app.exec()
    w.shutdown()
    lock.unlock()
    sys.exit(result)
