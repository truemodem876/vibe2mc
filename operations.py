"""One serialized job for reading and saving changed sections."""
from i18n import tr
from protocol import read_all, apply, write_report, apply_light
import buttons
import macros


def read_device(log):
    info=read_all(log)
    try:
        info['keys']=buttons.read_buttons(log,info['path'])
    except (ValueError,OSError) as exc:
        info['keys_error']=tr('Не удалось считать назначения: ')+str(exc)
        log('BUTTON READ WARN '+str(exc))
    return info


def apply_changes(log,path,raw,sensor,keys,macro=None,macro_snapshot=None,expected_keys=None, local=False, light=None):
    # Validate drafts before any hardware writes.
    if sensor is not None: write_report(raw,*sensor)
    if keys is not None: buttons.packet(*keys)
    if macro is not None: macros.encode(macro[1])
    result={}
    try:
        if keys is not None:
            old=buttons.decode(keys[0]); desired=keys[1]
            new_slots=[macros.binding_slot(v) for i,v in enumerate(desired) if v!=old[i] and macros.binding_slot(v) is not None]
            if new_slots:
                if macro_snapshot is None: raise ValueError(tr('Сначала откройте библиотеку макросов.'))
                if local and macro is None: raise ValueError(tr('Перед назначением нужна подтверждённая загрузка библиотеки.'))
                available=macro[1] if macro is not None else (macros.decode(macro_snapshot) if local else macros.decode(macros.read_device_macros(log,path)))
                if any(not available[i] for i in new_slots): raise ValueError(tr('Нельзя назначить пустой макрос.'))
        if local and macro is not None: result['macros']=macros.upload_library(log,path,macro[1],expected_keys)
        elif macro is not None: result['macros']=macros.apply_macros(log,path,*macro,expected_keys)
        if keys is not None: result['keys']=buttons.apply_buttons(log,path,*keys)
        if sensor is not None: result['raw']=apply(log,path,raw,*sensor)
        if light is not None: result['raw']=apply_light(log,path,result.get('raw',raw),light)
    except Exception as exc:
        done=[name for k,name in [('macros',tr('макросы')),('keys',tr('кнопки')),('raw',tr('сенсор / подсветка'))] if k in result]
        result['error']=(tr('Подтверждена запись: ')+', '.join(done)+'. ' if done else '')+str(exc)+tr('\nОбновите данные перед повторной записью.')
        log('APPLY ERROR '+result['error'].replace('\n',' '))
    return result
