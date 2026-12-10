from i18n import tr, install_qt
import dialogs
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QPlainTextEdit,QFileDialog,QMessageBox
from widgets import NoWheelCombo,NoWheelSpin,icon
from pathlib import Path
from protocol import DATA
import macros

class MacroEditor(QWidget):
    def __init__(self,owner):
        super().__init__(); self.owner=owner; self.raw=None; self.path=None; self.loading=False; self.slot_index=0; self.texts={}; self.base=None; self.force=False
        l=QVBoxLayout(self); l.setContentsMargins(0,0,0,0); l.setSpacing(10)
        self.status=QLabel(tr('Откройте локальную библиотеку макросов.')); self.status.setObjectName('muted'); self.status.setWordWrap(True); l.addWidget(self.status)
        row=QHBoxLayout(); self.read=QPushButton(icon('refresh'),tr('Открыть библиотеку')); self.read.clicked.connect(owner.read_macros); row.addWidget(self.read); self.restore=QPushButton(icon('history'),tr('Из копии…')); self.restore.clicked.connect(self.restore_backup); row.addWidget(self.restore); self.import_web=QPushButton(tr('Импорт AJAZZ…')); self.import_web.clicked.connect(self.import_browser); row.addWidget(self.import_web); l.addLayout(row)
        self.sync=QPushButton(tr('Подготовить загрузку в мышь')); self.sync.clicked.connect(self.force_upload); l.addWidget(self.sync)
        row=QHBoxLayout(); row.addWidget(QLabel(tr('Слот'))); self.slot=NoWheelCombo(); self.slot.setMinimumHeight(38)
        for i in range(32): self.slot.addItem(f"{tr('Макрос ')}{i + 1:02d}",i)
        self.slot.currentIndexChanged.connect(self.switch); row.addWidget(self.slot,1); l.addLayout(row)
        self.editor=QPlainTextEdit(); self.editor.setPlaceholderText('PRESS CTRL 20\nTAP C 20\nRELEASE CTRL 20'); self.editor.setMinimumHeight(130); self.editor.setMaximumHeight(200); self.editor.textChanged.connect(self.edited); l.addWidget(self.editor)
        row=QHBoxLayout(); self.action=NoWheelCombo();
        for title,code in [(tr('Нажать и отпустить'),'TAP'),(tr('Нажать'),'PRESS'),(tr('Отпустить'),'RELEASE'),(tr('Задержка'),'WAIT')]: self.action.addItem(title,code)
        row.addWidget(self.action); self.key=NoWheelCombo(); self.key.addItems(list(macros.KEYS)+list(macros.MOUSE)); row.addWidget(self.key,1); self.delay=NoWheelSpin(); self.delay.setRange(0,65535); self.delay.setValue(20); self.delay.setSuffix(tr(' мс')); row.addWidget(self.delay); self.add=QPushButton(tr('Добавить')); self.add.clicked.connect(self.add_event); row.addWidget(self.add); l.addLayout(row)
        row=QHBoxLayout(); self.example=QPushButton(tr('Пример Ctrl+C')); self.example.clicked.connect(lambda:self.editor.setPlainText('PRESS CTRL 20\nTAP C 20\nRELEASE CTRL 20')); row.addWidget(self.example); self.clear=QPushButton(tr('Очистить слот')); self.clear.clicked.connect(self.editor.clear); row.addWidget(self.clear); l.addLayout(row)
        self.note=QLabel(tr('Локальная библиотека · PRESS — нажать, RELEASE — отпустить, TAP — короткое нажатие, WAIT — задержка. Назначьте непустой слот во вкладке «Кнопки». Запись всей библиотеки через «Применить». Чтение из мыши отключено.')); self.note.setWordWrap(True); self.note.setObjectName('muted'); l.addWidget(self.note)
        self.controls(False)
    def controls(self,ready):
        self.read.setEnabled(ready)
        loaded=ready and self.raw is not None
        self.slot.setEnabled(loaded); self.restore.setEnabled(loaded); self.import_web.setEnabled(loaded); self.sync.setEnabled(loaded)
        editable=loaded and self.base is not None and macros.format_text(self.base[self.slot_index]) is not None
        for w in (self.editor,self.action,self.key,self.delay,self.add,self.example,self.clear): w.setEnabled(editable)
    def reset(self,message=tr('Откройте локальную библиотеку макросов.')):
        self.loading=True; self.raw=None; self.path=None; self.base=None; self.texts={}; self.force=False; self.editor.clear(); self.status.setText(message); self.loading=False
    def loaded(self,raw,path):
        self.raw=raw; self.path=path; self.base=macros.decode(raw); self.force=False; self.texts={}; self.switch(self.slot.currentIndex()); self.status.setText(f"{tr('Локально: ')}{sum((bool(v) for v in self.base))}{tr('/32 слотов. Содержимое мыши не считано.')}"); self.owner.refresh_macro_choices(); self.owner.set_controls()
    def switch(self,i):
        if i<0:return
        self.slot_index=i; self.loading=True
        text=self.texts.get(i,macros.format_text(self.base[i]) if self.base else '')
        self.editor.setPlainText(text if text is not None else tr('# Неизвестные события. Слот защищён.'))
        self.loading=False; self.owner.set_controls() if hasattr(self.owner,'save') else None
    def edited(self):
        if self.loading or self.base is None:return
        self.texts[self.slot_index]=self.editor.toPlainText(); self.owner.changed()
    def dirty(self):
        return self.base is not None and (self.force or any(t!=macros.format_text(self.base[i]) for i,t in self.texts.items()))
    def desired(self):
        out=list(self.base)
        for i,text in self.texts.items():
            if text!=macros.format_text(self.base[i]): out[i]=macros.parse_text(text)
        macros.encode(out); return tuple(out)
    def add_event(self):
        action=self.action.currentData(); ms=self.delay.value(); key=self.key.currentText()
        self.editor.appendPlainText(f'{action} {ms}' if action=='WAIT' else f'{action} {key} {ms}')
    def restore_backup(self):
        name,_=QFileDialog.getOpenFileName(self,tr('Восстановить макросы'),str(DATA),tr('Копии макросов (*.hex)'))
        if not name:return
        try:
            p=Path(name)
            if p.stat().st_size>16384: raise ValueError(tr('Файл слишком большой.'))
            slots=macros.decode(bytes.fromhex(p.read_text(encoding='ascii')))
            changes={}
            for i,v in enumerate(slots):
                if v!=self.base[i]:
                    t=macros.format_text(v)
                    if t is None or macros.format_text(self.base[i]) is None: raise ValueError(tr('Неизвестный формат событий в копии или мыши.'))
                    changes[i]=t
            self.texts=changes; self.switch(self.slot_index); self.owner.changed()
        except (ValueError,OSError) as exc: dialogs.warning(self,'Vibe 2MC',str(exc))

    def force_upload(self):
        self.force=True; self.owner.changed()
    def import_browser(self):
        name,_=QFileDialog.getOpenFileName(self,tr('Импорт mouse_macro'),str(DATA),tr('JSON / текст (*.json *.txt)'))
        if not name:return
        try:
            p=Path(name)
            if p.stat().st_size>1048576: raise ValueError(tr('Файл слишком большой'))
            slots=macros.decode(macros.import_browser(p.read_text(encoding='utf-8-sig')))
            self.texts={i:macros.format_text(v) for i,v in enumerate(slots)}
            self.force=True; self.switch(self.slot_index); self.owner.changed()
        except (ValueError,OSError,KeyError,TypeError) as exc: dialogs.warning(self,'Vibe 2MC',str(exc))
