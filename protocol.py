"""Vibe 2MC HID transport. Variant matching A5/0B/2F/01/01 reads.
References: https://github.com/nico2525nn/AjazzAJ139V2/blob/main/ajazz_mouse.py
https://github.com/werquess/ajazz-aj139-macos/blob/main/PROTOCOL.md
"""
from i18n import tr
import struct
import time
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime
import os

VIDS = {0xA8A4: 'USB', 0xA8A5: '2.4 GHz'}
RATES = {1: 125, 2: 250, 3: 500, 4: 1000}
HEADERS = {3: '55 03', 0x30: '55 30 A5 0B 2E 01 01', 0x0E: '55 0E A5 0B 2F 01 01'}
SENSOR_FLAGS = {0x01: "Ripple Control", 0x10: "Linear Correction", 0x20: "Motion Sync"}
SENSOR_MASK = 0x31
DATA = Path(os.getenv('LOCALAPPDATA', str(Path.home()))) / 'Vibe2MC'

@dataclass(frozen=True)
class Settings:
    rate: int
    count: int
    active: int
    dpis: tuple
    lod: int
    debounce: int
    sleep: int


def parse(raw):
    if len(raw) != 64 or raw[:3] != b'\xaa\x0e\xa5' or raw[4:7] != b'\x2f\x01\x01':
        raise ValueError(tr('Неизвестный формат ответа конфигурации'))
    s = Settings(raw[10], raw[11], raw[12], struct.unpack_from('<6H',raw,13),raw[49],raw[51],raw[52])
    if not 1 <= s.active <= s.count <= 6 or any(not 50 <= x <= 26000 for x in s.dpis[:s.count]):
        raise ValueError(tr('Некорректная конфигурация / мышь спит'))
    return s


def write_report(raw, rate, active, dpis, lod=None, debounce=None, sleep=None, lighting=None, scroll=None, wake=None, count=None, sensor_flags=None, highspeed=None):
    s = parse(raw)
    count = s.count if count is None else count
    if type(count) is not int or not 1 <= count <= 6:
        raise ValueError(tr('Недопустимое число ступеней DPI'))
    if rate not in RATES or not 1 <= active <= count or len(dpis) != 6 or any(not 50 <= x <= 24000 and not (i < s.count and x == s.dpis[i]) for i,x in enumerate(dpis[:count])):
        raise ValueError(tr('Недопустимые DPI или частота опроса'))
    lod = s.lod if lod is None else lod
    debounce = s.debounce if debounce is None else debounce
    sleep = s.sleep if sleep is None else sleep
    # Preserve out-of-range values read from firmware, but limit newly entered values.
    if (lod != s.lod and lod not in (1, 2)) or (debounce != s.debounce and not 0 <= debounce <= 20) or (sleep != s.sleep and not 1 <= sleep <= 60):
        raise ValueError(tr('Недопустимые параметры LOD, debounce или Sleep LED'))
    mode, rgb = (raw[9], raw[25:43]) if lighting is None else lighting
    if type(mode) is not int or (mode!=raw[9] and not 0<=mode<=6) or type(rgb) is not bytes or len(rgb)!=18:
        raise ValueError(tr('Недопустимые параметры подсветки'))
    # The known Windows protocol uses a fixed 0A byte, not the checksum
    # variant documented for another revision. Do not copy battery telemetry.
    if any(raw[i] for i in [8, *range(43,48), *range(56,64)]):
        raise ValueError(tr('Обнаружены неизвестные поля. Запись заблокирована; нужен анализ лога.'))
    p = bytearray(64)
    p[:8] = bytes.fromhex('55 0F AE 0A 2F 01 01 00')
    p[9:25] = raw[9:25]
    p[9] = mode
    p[25:43] = rgb
    p[48:54] = raw[48:54]
    scroll = raw[48] if scroll is None else scroll
    wake = raw[55] if wake is None else wake
    if scroll not in (0,1) or wake not in (0,1):
        raise ValueError(tr('Неизвестный формат направления прокрутки / пробуждения'))
    p[48] = scroll
    # Vendor TX index 55 (including report ID), RX index 55 (without ID).
    p[54] = wake
    if sensor_flags is not None:
        if type(sensor_flags) is not int or sensor_flags & ~SENSOR_MASK:
            raise ValueError(tr('Недопустимая маска сенсора'))
        p[50] = (raw[50] & ~SENSOR_MASK) | sensor_flags
    if highspeed is not None:
        if type(highspeed) is not int or (highspeed != raw[53] and (highspeed not in (0,1) or raw[53] not in (0,1))):
            raise ValueError(tr('Недопустимый High Speed Mode'))
        p[53] = highspeed
    p[10], p[11], p[12] = rate, count, active
    p[49], p[51], p[52] = lod, debounce, sleep
    struct.pack_into('<6H',p,13,*dpis)
    return b'\x00' + p


class Mouse:
    def __init__(self, log):
        self.log = log
        self.dev = None
    def __enter__(self):
        import hid
        ds = [d for d in hid.enumerate() if d['vendor_id'] in VIDS and d['product_id']==0x2255 and d['usage_page']==0xff01 and d['usage']==0x10]
        if not ds:
            raise ConnectionError(tr('Мышь не найдена. Подключите USB или донгл 2.4 GHz.'))
        if len(ds)>1:
            raise ConnectionError(tr('Найдено несколько интерфейсов. Оставьте только один способ подключения.'))
        d = ds[0]
        self.path = d['path']
        self.mode = VIDS[d['vendor_id']]
        self.dev = hid.device()
        try:
            self.dev.open_path(self.path)
        except Exception:
            self.dev.close()
            raise
        return self
    def __exit__(self, *exc):
        self.dev.close()
    def transact(self, cmd, packet=None, matcher=None):
        packet = packet if packet is not None else b'\x00'+bytes.fromhex(HEADERS[cmd]).ljust(64,b'\x00')
        self.dev.set_nonblocking(True)
        try:
            for _ in range(64):
                if not self.dev.read(65): break
        finally:
            self.dev.set_nonblocking(False)
        self.log('TX '+packet.hex(' ').upper())
        if self.dev.write(packet)!=len(packet):
            raise OSError(tr('Неполная отправка HID-пакета'))
        deadline=time.monotonic()+1.8
        while time.monotonic()<deadline:
            raw=bytes(self.dev.read(65,150))
            if not raw: continue
            if len(raw)==65 and raw[0]==0: raw=raw[1:]
            self.log('RX '+raw.hex(' ').upper())
            if len(raw)==64 and raw[0]==0xaa and (matcher(raw) if matcher else raw[1]==cmd):
                return raw
        raise TimeoutError(f"{tr('Нет ответа на 0x')}{cmd:02X}{tr('. Подвигайте мышь и обновите данные.')}")
    def config(self):
        raw=self.transact(0x0e)
        parse(raw)
        return raw
    def battery(self):
        raw=self.transact(0x30)
        return parse_battery(raw)


def parse_battery(raw):
    if len(raw) != 64 or raw[:3] != b'\xaa\x30\xa5' or raw[8] > 100:
        raise ValueError(tr('Некорректный ответ аккумулятора'))
    return raw[8], bool(raw[9])


def poll(log, path, config=False):
    with Mouse(log) as m:
        if m.path != path:
            raise ConnectionError(tr('Способ подключения изменился. Нажмите «Обновить».'))
        battery, charging = m.battery()
        result = dict(battery=battery, charging=charging)
        if config:
            try:
                result['raw'] = m.config()
            except (TimeoutError, ValueError, OSError) as exc:
                log('CONFIG POLL WARN '+str(exc))
        return result


def read_all(log):
    with Mouse(log) as m:
        raw=m.config()
        battery,charging=m.battery()
        try:
            ver=m.transact(3)
            fw=ver[8:26].split(b'\0')[0].decode('ascii','replace')
            date=ver[26:45].decode('ascii','replace')
        except TimeoutError:
            fw,date=tr('Неизвестно'),''
        return dict(raw=raw, path=m.path, mode=m.mode,battery=battery,charging=charging,firmware=fw,date=date)


def apply(log, path, original, rate, active, dpis, lod=None, debounce=None, sleep=None, lighting=None, scroll=None, wake=None, count=None, sensor_flags=None, highspeed=None):
    with Mouse(log) as m:
        if m.path != path: raise ValueError(tr('Устройство изменилось. Сначала обновите данные.'))
        fresh=m.config()
        if fresh[8:54]!=original[8:54] or fresh[56:]!=original[56:] or (wake is not None and fresh[55]!=original[55]):
            raise ValueError(tr('Настройки изменились после чтения. Обновите данные и повторите попытку.'))
        packet=write_report(fresh,rate,active,dpis,lod,debounce,sleep,lighting,scroll,wake,count,sensor_flags,highspeed)
        DATA.mkdir(parents=True,exist_ok=True)
        backup=DATA / ('backup-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.hex')
        backup.write_text(fresh.hex(' '),encoding='ascii')
        log('BACKUP '+str(backup))
        ack_error=None
        try:
            ack=m.transact(0x0f,packet)
            if ack[2]!=0xae: log(tr('WARN: неожиданный ACK, проверяем чтением'))
        except (TimeoutError,OSError) as exc:
            ack_error=exc
            log('WARN '+str(exc))
        time.sleep(0.25)
        try:
            actual=m.config()
        except Exception as exc:
            raise RuntimeError(tr('Запись могла пройти, но проверить её не удалось. Обновите данные перед повторной записью.')) from exc
        requested_count=packet[12]
        offsets=[9,10,11,12,*range(13,13+2*requested_count),*range(25,43),*range(48,54),*range(56,64)]
        if wake is not None: offsets.append(55)
        expected=lambda i: packet[55] if i==55 else packet[i+1] if i<55 else fresh[i]
        diff=' '.join(f'{i:02X}:{expected(i):02X}->{actual[i]:02X}' for i in offsets if actual[i]!=expected(i))
        if diff:
            log('VERIFY FAIL offsets (expected->actual): '+diff)
            if actual[11]!=requested_count:
                raise RuntimeError(f"{tr('Мышь не приняла число ступеней DPI: запрошено ')}{requested_count}{tr(', получено ')}{actual[11]}{tr('. Резервная копия: ')}"+str(backup))
            raise RuntimeError(tr('Настройки не совпали с ожидаемыми. Обновите данные и сохраните журнал диагностики. Резервная копия: ')+str(backup))
        if actual[13+2*requested_count:25]!=packet[14+2*requested_count:26]:
            log('Inactive DPI slots normalized by firmware')
        log('VERIFY PASS'+(tr(' (ACK отсутствовал)') if ack_error else ''))
        return actual


def apply_light(log,path,original,mode):
    if mode not in range(7): raise ValueError(tr('Неизвестный режим'))
    with Mouse(log) as m:
        if m.path != path: raise ConnectionError(tr('Подключение изменилось.'))
        fresh=m.config()
        if fresh[8:54]!=original[8:54] or fresh[56:]!=original[56:]: raise ValueError(tr('Настройки изменились. Обновите данные.'))
        DATA.mkdir(parents=True,exist_ok=True)
        backup=DATA/('backup-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.hex')
        backup.write_text(fresh.hex(' '),encoding='ascii')
        packet=bytearray(65); packet[:6]=bytes((0,85,33,0,0,3)); packet[11]=mode
        try: m.transact(0x21,bytes(packet))
        except TimeoutError: log(tr('LIGHT ACK отсутствует, проверяем конфигурацию'))
        time.sleep(.25); actual=m.config()
        if actual[9]!=mode or actual[10:54]!=fresh[10:54] or actual[55:]!=fresh[55:]: raise RuntimeError(tr('Подсветка не подтверждена. Копия: ')+str(backup))
        log('LIGHT VERIFY PASS'); return actual
