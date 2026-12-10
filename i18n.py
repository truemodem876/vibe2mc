"""Application translations selected at startup; protocol payloads remain unchanged."""
import json
from pathlib import Path
try:
    from PySide6.QtCore import QSettings
    LANGUAGE=QSettings('Vibe2MC','Vibe2MC').value('language','ru')
except ImportError:
    LANGUAGE='ru'
EN=json.loads(Path(__file__).with_name('translations_en.json').read_text(encoding='utf-8'))

def tr(text):
    return EN.get(text,text) if LANGUAGE=='en' else text

def install_qt(app):
    from PySide6.QtCore import QTranslator, QLibraryInfo
    translator=QTranslator(app)
    if translator.load('qtbase_'+LANGUAGE,QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(translator)
    app._vibe_translators=(translator,)
