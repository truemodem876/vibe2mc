"""AJ139 V2 MC key map, separate from sensor settings.
Wire layout reference: https://github.com/nico2525nn/AjazzAJ139V2/blob/main/ajazz_mouse.py
No guessed defaults are used for device reads or writes.
"""
from i18n import tr
from datetime import datetime
from protocol import Mouse, DATA
import time

NAMES=(tr('Левая кнопка'),tr('Правая кнопка'),tr('Нажатие колёсика'),tr('Боковая — назад'),tr('Боковая — вперёд'),tr('Кнопка DPI'),tr('Прокрутка вверх'),tr('Прокрутка вниз'))
ACTIONS={bytes((32,1,0,0)):tr('Левый клик'),bytes((32,2,0,0)):tr('Правый клик'),bytes((32,4,0,0)):tr('Средний клик'),bytes((32,8,0,0)):tr('Назад'),bytes((32,16,0,0)):tr('Вперёд'),bytes((33,85,0,0)):tr('Следующая ступень DPI'),bytes((33,56,1,0)):tr('Прокрутка вверх'),bytes((33,56,255,0)):tr('Прокрутка вниз')}
DEFAULTS=tuple(ACTIONS)
ACTIONS.update({bytes.fromhex("30 EA 00 00"): tr('Уменьшить громкость'), bytes.fromhex("30 E9 00 00"): tr('Увеличить громкость')})

# Consumer-page usages encoded like the observed volume commands.
# Consumer commands may vary by operating system.
ACTIONS.update({bytes.fromhex(code):name for code,name in (
    ('30 E2 00 00',tr('Отключить / включить звук')),
    ('30 B5 00 00',tr('Следующий трек')),
    ('30 B6 00 00',tr('Предыдущий трек')),
    ('30 CD 00 00',tr('Воспроизведение / пауза')),
    ('30 B7 00 00',tr('Остановить воспроизведение')),
    ('30 6F 00 00',tr('Увеличить яркость экрана')),
    ('30 70 00 00',tr('Уменьшить яркость экрана')),
)})
ACTIONS.update({bytes.fromhex(code):name for code,name in (
 ('20 00 00 00',tr('Отключить кнопку')),('30 83 01 00',tr('Мультимедиа')),
 ('30 23 02 00',tr('Домашняя страница')),('30 27 02 00',tr('Обновить страницу')),
 ('30 26 02 00',tr('Остановить загрузку')),('30 25 02 00',tr('Страница вперёд')),
 ('30 24 02 00',tr('Страница назад')),('30 2A 02 00',tr('Избранное')),
 ('30 21 02 00',tr('Поиск')),('30 92 01 00',tr('Калькулятор')),
 ('30 94 01 00',tr('Мой компьютер')),('30 8A 01 00',tr('Почта')))})

from macros import KEYS

def keyboard_options():
    return {bytes((16,mask,code,0)):'+'.join([name for bit,name in enumerate(('Ctrl','Shift','Alt','Win')) if mask & (1<<bit)]+[key]) for mask in range(16) for key,code in KEYS.items() if code<224}

KEYBOARD=keyboard_options()
DPI_NATIVE=bytes.fromhex('F0 01 01 00')
LEFT=DEFAULTS[0]

def options(i):
    result=dict(ACTIONS)
    if i<6: result.update(KEYBOARD)
    if 1 <= i <= 5:
        result.update({bytes((0x70,slot,1,0)):f"{tr('Макрос ')}{slot + 1:02d}{tr(' · один раз')}" for slot in range(32)})
    if i==5:
        result[DPI_NATIVE]=tr('Исходная функция DPI (F0 01 01 00)')
    return result


def visible_options(i, active_slots, current, original):
    """Only nonempty macros, except the currently stored hardware assignment.
    An existing binding must stay visible even if its local contents are missing.
    """
    from macros import binding_slot
    return {data:name for data,name in options(i).items()
            if (binding_slot(data) is None or binding_slot(data) in active_slots or data==original)
            and (data not in KEYBOARD or data in (current,original))}

def option_id(value):
    return value.hex()

def option_value(value):
    if not isinstance(value, str) or len(value)!=8:
        raise ValueError(tr('Некорректное назначение кнопки'))
    return bytes.fromhex(value)

def editable(raw, i, unlock=False):
    return (writable(raw) and 0 <= i <= 5 and (unlock or i not in (0,5))
            and decode(raw)[i] in options(i))

READ=b'\0'+bytes.fromhex('55 08 A5 0B 20 00 00 00').ljust(64,b'\0')

def decode(raw):
    if len(raw)!=64 or raw[:3]!=b'\xaa\x08\xa5' or raw[4] not in (0x20,0x31):
        raise ValueError(tr('Неизвестный ответ таблицы кнопок (0x08). Сохраните журнал диагностики.'))
    slots=tuple(raw[i:i+4] for i in range(8,40,4))
    if not any(raw[8:40]): raise ValueError(tr('Пустой ответ таблицы кнопок'))
    return slots

def writable(raw):
    slots=decode(raw)
    return LEFT in slots[:6] and not any(raw[5:8]) and not any(raw[40:])

def packet(raw, desired, unlock=False):
    old=decode(raw)
    if not writable(raw): raise ValueError(tr('Непроверенный формат или основная кнопка изменена. Запись заблокирована.'))
    if len(desired)!=8 or any(type(x) is not bytes or len(x)!=4 for x in desired): raise ValueError(tr('Некорректная таблица'))
    if any(desired[i]!=old[i] for i in (6,7)): raise ValueError(tr('Прокрутка защищена'))
    if not unlock and any(desired[i]!=old[i] for i in (0,5)): raise ValueError(tr('Разблокируйте основные кнопки'))
    if LEFT not in desired[:6]: raise ValueError(tr('Назначьте левый клик хотя бы одной физической кнопке.'))
    if any(new!=prev and (prev not in options(i) or new not in options(i)) for i,(prev,new) in enumerate(zip(old,desired))): raise ValueError(tr('Неизвестное назначение'))
    return (b'\0'+bytes.fromhex('55 09 A5 22 31 00 00 00')+b''.join(desired)).ljust(65,b'\0')

def read_buttons(log,path):
    with Mouse(log) as m:
        if m.path!=path: raise ConnectionError(tr('Подключение изменилось. Обновите данные.'))
        raw=m.transact(8,READ)
        decode(raw)
        return raw

def apply_buttons(log,path,original,desired,unlock=False):
    with Mouse(log) as m:
        if m.path!=path: raise ConnectionError(tr('Подключение изменилось. Обновите данные.'))
        fresh=m.transact(8,READ)
        if decode(fresh)!=decode(original): raise ValueError(tr('Назначения изменились. Считайте их повторно.'))
        data=packet(fresh,desired,unlock)
        DATA.mkdir(parents=True,exist_ok=True)
        backup=DATA/('buttons-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.hex')
        backup.write_text(fresh.hex(' '),encoding='ascii')
        log('BUTTON BACKUP '+str(backup))
        try: m.transact(9,data)
        except (TimeoutError,OSError) as exc: log('BUTTON ACK WARN '+str(exc))
        time.sleep(.25)
        actual=m.transact(8,READ)
        if decode(actual)!=tuple(desired): raise RuntimeError(tr('Проверка кнопок не прошла. Считайте назначения повторно. ')+str(backup))
        log('BUTTON VERIFY PASS')
        return actual
