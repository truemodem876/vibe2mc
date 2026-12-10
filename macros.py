"""On-device macro memory, AJ139 V2 MC.
Wire format independently implemented from documented fields in
https://github.com/nico2525nn/AjazzAJ139V2/blob/main/ajazz_mouse.py
Never infer missing read chunks as zero. Only logical, terminated slots are edited.
"""
from i18n import tr
import struct
import time
from datetime import datetime
from protocol import Mouse, DATA

SIZE=4096
SLOTS=32
CHUNK=56
KEYS={c:4+i for i,c in enumerate('ABCDEFGHIJKLMNOPQRSTUVWXYZ')}
KEYS.update({c:30+i for i,c in enumerate('1234567890')})
KEYS.update({'ENTER':40,'ESC':41,'BACKSPACE':42,'TAB':43,'SPACE':44,'DELETE':76,'HOME':74,'END':77,'RIGHT':79,'LEFT':80,'DOWN':81,'UP':82,'CTRL':224,'SHIFT':225,'ALT':226,'WIN':227})
KEYS.update({f'F{i}':57+i for i in range(1,13)})
MOUSE={'MOUSE_LEFT':1,'MOUSE_RIGHT':2,'MOUSE_MIDDLE':4,'MOUSE_BACK':8,'MOUSE_FORWARD':16}
CODES={(2,v):k for k,v in KEYS.items()} | {(3,v):k for k,v in MOUSE.items()}


def binding(slot):
    if not 0<=slot<SLOTS: raise ValueError(tr('Некорректный слот'))
    return bytes((0x70,slot,1,0))


def binding_slot(value):
    return value[1] if len(value)==4 and value[0]==0x70 and value[1]<SLOTS else None


def parse_text(text):
    events=[]; held=set(); delay=0
    for n,line in enumerate(text.splitlines(),1):
        parts=line.upper().split()
        if not parts or parts[0].startswith('#'): continue
        try:
            if parts[0]=='WAIT' and len(parts)==2:
                wait=int(parts[1])
                if not 0<=wait<=65535 or delay+wait>65535: raise ValueError()
                delay+=wait; continue
            if len(parts) not in (2,3) or parts[0] not in ('PRESS','RELEASE','TAP'): raise ValueError()
            action,key=parts[:2]; ms=int(parts[2]) if len(parts)==3 else 20
            if key in KEYS: kind,code=2,KEYS[key]
            elif key in MOUSE: kind,code=3,MOUSE[key]
            else: raise ValueError()
            if not 0<=ms<=65535 or delay+ms>65535: raise ValueError()
            ident=(kind,code)
            if action=='TAP':
                if ident in held: raise ValueError()
                events.extend([(delay+ms,kind|0x40,code),(20,kind,code)])
            elif action=='PRESS':
                if ident in held: raise ValueError()
                held.add(ident); events.append((delay+ms,kind|0x40,code))
            else:
                if ident not in held: raise ValueError()
                held.remove(ident); events.append((delay+ms,kind,code))
            delay=0
        except ValueError: raise ValueError(f"{tr('Строка ')}{n}{tr(': некорректное действие, клавиша или задержка.')}") from None
    if held or delay: raise ValueError(tr('Все нажатия должны завершаться отпусканием; WAIT должен предшествовать действию.'))
    if len(events)>1008: raise ValueError(tr('Недостаточно памяти макросов.'))
    return b''.join(struct.pack('<HBB',ms,flags|(0x80 if i==len(events)-1 else 0),code) for i,(ms,flags,code) in enumerate(events))


def format_text(data):
    lines=[]
    for ms,flags,code in struct.iter_unpack('<HBB',data):
        key=CODES.get((flags&7,code))
        if key is None or flags&0x38: return None
        lines.append(f'{"PRESS" if flags&0x40 else "RELEASE"} {key} {ms}')
    text='\n'.join(lines)
    try:
        return text if parse_text(text)==data else None
    except ValueError: return None


def encode(slots):
    if len(slots)!=SLOTS: raise ValueError(tr('Некорректное количество слотов'))
    result=bytearray(64)
    for i,events in enumerate(slots):
        if not events: continue
        if len(events)%4 or not events[-2]&0x80 or any(events[j]&0x80 for j in range(2,len(events)-4,4)) or any(events[j]&7 not in (2,3,4) for j in range(2,len(events),4)):
            raise ValueError(tr('Некорректное завершение макроса'))
        if len(result)+len(events)>SIZE: raise ValueError(tr('Превышено 4096 байт памяти макросов.'))
        struct.pack_into('<H',result,i*2,len(result)); result.extend(events)
    return bytes(result)


def decode(data):
    if not 64<=len(data)<=SIZE: raise ValueError(tr('Неполная таблица макросов'))
    offsets=struct.unpack_from('<32H',data); used=sorted((p,i) for i,p in enumerate(offsets) if p)
    if len({p for p,i in used})!=len(used) or any(p<64 or p>=len(data) or p%4 for p,i in used): raise ValueError(tr('Неизвестный формат адресов макросов'))
    out=[b'']*SLOTS
    for n,(p,i) in enumerate(used):
        end=used[n+1][0] if n+1<len(used) else len(data)
        for q in range(p,end-3,4):
            if data[q+2]&7 not in (2,3,4): raise ValueError(tr('Неизвестное событие макроса'))
            if data[q+2]&0x80:
                out[i]=bytes(data[p:q+4]); break
        else: raise ValueError(tr('Неполный макрос'))
    return tuple(out)


def read_request(offset,length):
    return bytes((6,12,length))+struct.pack('<H',offset)+bytes(60)


def read_memory(m):
    # Read every chunk needed for header and referenced events. Sparse unused tail
    # is intentionally not read or assumed to contain zeroes.
    data=bytearray()
    def more():
        off=len(data); n=min(CHUNK,SIZE-off)
        if n<=0: raise ValueError(tr('Нет окончания макроса'))
        reply=m.transact(12,read_request(off,n),matcher=lambda r: r[1] in (12,250) and r[4]==n)
        data.extend(reply[8:8+n])
    while len(data)<64: more()
    offsets=struct.unpack_from('<32H',data); used=sorted(p for p in offsets if p)
    if len(set(used))!=len(used) or any(p<64 or p>SIZE-4 or p%4 for p in used): raise ValueError(tr('Неизвестная таблица адресов'))
    for i,p in enumerate(used):
        limit=used[i+1] if i+1<len(used) else SIZE
        while p+4<=limit:
            while len(data)<p+4: more()
            if data[p+2]&7 not in (2,3,4): raise ValueError(tr('Неизвестное событие макроса'))
            if data[p+2]&0x80: break
            p+=4
        else: raise ValueError(tr('Нет окончания макроса'))
    decode(data)
    return bytes(data)


def read_device_macros(log,path):
    with Mouse(log) as m:
        if m.path!=path: raise ConnectionError(tr('Подключение изменилось.'))
        raw=read_memory(m)
        log('MACRO READ PASS')
        return raw


def packets(data):
    for off in range(0,len(data),CHUNK):
        chunk=data[off:off+CHUNK]
        yield (bytes((0,85,13,0,0,len(chunk)))+struct.pack('<H',off)+b'\0'+chunk).ljust(65,b'\0')


def apply_macros(log,path,original,desired,expected_keys=None):
    import buttons
    data=encode(desired); previous=decode(original)
    with Mouse(log) as m:
        if m.path!=path: raise ConnectionError(tr('Подключение изменилось.'))
        fresh=read_memory(m)
        if decode(fresh)!=previous: raise ValueError(tr('Макросы изменились. Считайте их повторно.'))
        # Do not delete the contents of a slot already referenced by a button.
        keys=buttons.decode(m.transact(8,buttons.READ))
        if expected_keys is not None and keys!=buttons.decode(expected_keys): raise ValueError(tr('Назначения кнопок изменились.'))
        for value in keys:
            slot=binding_slot(value)
            if slot is not None and previous[slot] and not desired[slot]: raise ValueError(tr('Сначала снимите назначение удаляемого макроса с кнопки и примените изменения.'))
        DATA.mkdir(parents=True,exist_ok=True)
        backup=DATA/('macros-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.hex')
        backup.write_text(fresh.hex(' '),encoding='ascii'); log('MACRO BACKUP '+str(backup))
        # No reset/erase; only upload the logical prefix, then documented commit.
        for packet in packets(data): m.transact(13,packet)
        m.transact(16,bytes((0,85,16,165,34,0,0,0,5)).ljust(65,b'\0'))
        time.sleep(.25)
        actual=read_memory(m)
        if decode(actual)!=tuple(desired): raise RuntimeError(tr('Проверка макросов не прошла. Копия: ')+str(backup))
        log('MACRO VERIFY PASS'); return actual


def library_path(): return DATA/'macro-library.hex'

def load_library():
    path=library_path()
    if not path.exists(): return bytes(64)
    if path.stat().st_size>16384: raise ValueError(tr('Файл библиотеки слишком большой'))
    raw=bytes.fromhex(path.read_text(encoding='ascii')); decode(raw); return raw

def save_library(data):
    decode(data); DATA.mkdir(parents=True,exist_ok=True)
    path=library_path()
    if path.exists():
        old=load_library()
        (DATA/('library-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.hex')).write_text(old.hex(' '),encoding='ascii')
    tmp=path.with_suffix('.tmp'); tmp.write_text(data.hex(' '),encoding='ascii'); tmp.replace(path)

def import_browser(text):
    import json
    obj=json.loads(text)
    if not isinstance(obj,list) or len(obj)>SLOTS: raise ValueError(tr('Неизвестный формат библиотеки AJAZZ'))
    slots=[b'']*SLOTS
    for i,macro in enumerate(obj):
        events=macro['list']; out=[]
        for j,event in enumerate(events):
            kind={1:3,2:2,3:4}[event['type']]; code=event['code']; ms=event.get('delay') or 0; action=event['action']
            if type(code) is not int or type(ms) is not int or not 0<=code<=255 or not 0<=ms<=65535 or action not in (1,2): raise ValueError(tr('Некорректное событие'))
            out.append(struct.pack('<HBB',ms,kind|(64 if action==1 else 0)|(128 if j==len(events)-1 else 0),code))
        slots[i]=b''.join(out)
        if format_text(slots[i]) is None: raise ValueError(tr('Неподдерживаемые или несбалансированные события в макросе ')+str(i+1))
    return encode(slots)

def upload_library(log,path,desired,expected_keys):
    import buttons
    data=encode(desired)
    if expected_keys is None: raise ValueError(tr('Сначала считайте назначения кнопок'))
    with Mouse(log) as m:
        if m.path!=path: raise ConnectionError(tr('Подключение изменилось.'))
        fresh=m.transact(8,buttons.READ)
        keys=buttons.decode(fresh)
        if keys!=buttons.decode(expected_keys): raise ValueError(tr('Назначения кнопок изменились.'))
        for value in keys:
            slot=binding_slot(value)
            if slot is not None and not desired[slot]: raise ValueError(tr('Сначала снимите назначение отсутствующего макроса с кнопки и примените отдельно.'))
        save_library(data)
        for packet in packets(data):
            ack=m.transact(13,packet)
            if ack[2]!=0 or ack[4:8]!=packet[5:9] or ack[8:8+packet[5]]!=packet[9:9+packet[5]] or ack[3]!=sum(ack[4:])%256:
                raise RuntimeError(tr('Блок макросов не подтверждён; запись могла быть частичной.'))
        ack=m.transact(16,bytes((0,85,16,165,34,0,0,0,5)).ljust(65,b'\0'))
        if ack[2]!=165 or ack[4:8]!=bytes((0,0,0,5)): raise RuntimeError(tr('Применение макросов не подтверждено'))
        log('MACRO ACK PASS (no independent readback)'); return data
