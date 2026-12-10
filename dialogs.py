from PySide6.QtWidgets import QMessageBox
from i18n import LANGUAGE

def _show(icon,parent,title,text,buttons=None,default=None):
    buttons=buttons if buttons is not None else QMessageBox.StandardButton.Ok
    box=QMessageBox(icon,title,text,buttons,parent)
    if default is not None:box.setDefaultButton(default)
    if LANGUAGE=='ru':
        for code,label in ((QMessageBox.StandardButton.Yes,'Да'),(QMessageBox.StandardButton.No,'Нет'),(QMessageBox.StandardButton.Ok,'ОК'),(QMessageBox.StandardButton.Cancel,'Отмена')):
            b=box.button(code)
            if b is not None:b.setText(label)
    else:
        for code,label in ((QMessageBox.StandardButton.Yes,'Yes'),(QMessageBox.StandardButton.No,'No'),(QMessageBox.StandardButton.Ok,'OK'),(QMessageBox.StandardButton.Cancel,'Cancel')):
            b=box.button(code)
            if b is not None:b.setText(label)
    return QMessageBox.StandardButton(box.exec())

def question(parent,title,text,buttons=None,default=None):
    if buttons is None:buttons=QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No
    return _show(QMessageBox.Icon.Question,parent,title,text,buttons,default or QMessageBox.StandardButton.No)
def warning(parent,title,text,buttons=None,default=None):return _show(QMessageBox.Icon.Warning,parent,title,text,buttons,default)
def information(parent,title,text,buttons=None,default=None):return _show(QMessageBox.Icon.Information,parent,title,text,buttons,default)
