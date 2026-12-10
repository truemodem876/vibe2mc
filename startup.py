"""Opt-in per-user Windows startup. No admin privileges or scheduled task."""
from i18n import tr
import sys
import subprocess
from pathlib import Path

KEY=r'Software\Microsoft\Windows\CurrentVersion\Run'
NAME='Vibe2MC'

def command():
    if getattr(sys,'frozen',False):
        return subprocess.list2cmdline([sys.executable,'--tray'])
    exe=Path(sys.executable)
    pythonw=exe.with_name('pythonw.exe')
    if pythonw.is_file(): exe=pythonw
    return subprocess.list2cmdline([str(exe),str(Path(__file__).resolve().with_name('main.py')),'--tray'])

def enabled():
    if sys.platform!='win32': return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,KEY) as key:
            value,_=winreg.QueryValueEx(key,NAME)
            return value==command()
    except FileNotFoundError: return False

def set_enabled(value):
    if sys.platform!='win32': raise OSError(tr('Автозапуск доступен только на Windows'))
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,KEY,0,winreg.KEY_SET_VALUE) as key:
        if value: winreg.SetValueEx(key,NAME,0,winreg.REG_SZ,command())
        else:
            try: winreg.DeleteValue(key,NAME)
            except FileNotFoundError: pass
