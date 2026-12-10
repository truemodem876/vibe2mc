"""Portable, validated drafts. Never write arbitrary backup bytes to hardware."""
from i18n import tr
import json
from protocol import parse, write_report, SENSOR_MASK


def export_profile(raw, desired):
    write_report(raw, *desired)
    rate, active, dpis, lod, debounce, sleep = desired[:6]
    obj=dict(format='Vibe2MC/1', model='AJ139 V2 MC', count=parse(raw).count,
             rate=rate, active=active, dpis=list(dpis), lod=lod,
             debounce=debounce, sleep=sleep)
    if len(desired)>=11:
        _, scroll, wake, count, flags=desired[6:11]
        obj.update(format='Vibe2MC/2',count=count,scroll=scroll,wake=raw[55] if wake is None else wake,sensor_flags=flags)
    if len(desired)==12 and desired[11] in (0,1):
        obj.update(format='Vibe2MC/3',highspeed=desired[11])
    return json.dumps(obj, indent=2)


def import_profile(text, raw):
    obj=json.loads(text)
    if not isinstance(obj,dict) or obj.get('format') not in ('Vibe2MC/1','Vibe2MC/2','Vibe2MC/3') or obj.get('model')!='AJ139 V2 MC':
        raise ValueError(tr('Несовместимый профиль'))
    v3=obj['format']=='Vibe2MC/3'
    v2=obj['format'] in ('Vibe2MC/2','Vibe2MC/3')
    if not v2 and obj.get('count')!=parse(raw).count:
        raise ValueError(tr('Несовместимое число ступеней DPI'))
    keys=('rate','active','lod','debounce','sleep') + (('count','scroll','wake','sensor_flags') if v2 else ()) + (('highspeed',) if v3 else ())
    if any(type(obj.get(k)) is not int for k in keys) or not isinstance(obj.get('dpis'),list) or any(type(v) is not int or not 0 <= v <= 65535 for v in obj['dpis']):
        raise ValueError(tr('Некорректные данные профиля'))
    desired=(obj['rate'],obj['active'],tuple(obj['dpis']),obj['lod'],obj['debounce'],obj['sleep'])
    if v2: desired+= (None,obj['scroll'],obj['wake'],obj['count'],obj['sensor_flags'])
    if v3:
        if obj['highspeed'] not in (0,1): raise ValueError(tr('Недопустимый High Speed Mode'))
        desired+=(obj['highspeed'],)
    write_report(raw,*desired)
    return desired


def import_backup(text, raw, extended=False, include_highspeed=False):
    old_raw=bytes.fromhex(text); old=parse(old_raw); now=parse(raw)
    if old.count!=now.count and not extended:
        raise ValueError(tr('Несовместимое число ступеней DPI'))
    desired=(old.rate,old.active,old.dpis,old.lod,old.debounce,old.sleep)
    if extended: desired+=(None,old_raw[48],old_raw[55],old.count,old_raw[50]&SENSOR_MASK)
    if extended and include_highspeed and old_raw[53] in (0,1): desired+=(old_raw[53],)
    write_report(raw,*desired)
    return desired
