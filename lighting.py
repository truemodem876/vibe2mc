"""Procedural approximations of the six filmed AJ139 V2 MC effects.
Pure Python; x=0 is the curled end on the reference photograph.
No device access or video playback.
"""
from i18n import tr
from colorsys import hsv_to_rgb
from math import cos, pi

NAMES = (tr('Бегущая радуга'), tr('Плавная смена цвета'), tr('Быстрая радужная волна'),
         tr('Цветовой перелив'), tr('Цветовая волна с затуханием'), tr('Медленная смена цвета'), tr('Выключено'))
DESCRIPTIONS = (
    tr('Широкие цветные участки плавно движутся слева направо.'),
    tr('Вся полоска плавно меняет оттенок.'),
    tr('Быстрые разноцветные участки сменяют друг друга.'),
    tr('Новый цвет постепенно перекрывает предыдущий слева направо.'),
    tr('Цветная волна проходит по полоске и затухает.'),
    tr('Один цвет сохраняется несколько секунд, затем меняется.'),
    tr('Подсветка отключена.'),
)
# Approximate timing from recordings; not firmware constants.
PALETTE = (0.0, 1/6, 1/3, .50, 2/3, 5/6)

def _rgb(h, v=1.0, s=1.0):
    return tuple(round(c*255) for c in hsv_to_rgb(h % 1, s, max(0.0, min(1.0,v))))

def color_at(mode, x, t):
    x=max(0.0,min(1.0,x))
    if mode == 0:
        return _rgb(x*.66-t/2.5)
    if mode == 1:
        return _rgb(t/7.4)
    if mode == 2:
        # Narrower, faster stripes; modestly sharpen hue bands.
        phase=(x*.98-t/1.05)%1
        return _rgb(phase)
    if mode == 3:
        # A new solid colour wipes over the previous one from left to right.
        # The soft boundary starts and ends outside the strip: no jump at wrap.
        step=max(0.0,t)/.55
        idx=int(step)%len(PALETTE)
        old=_rgb(PALETTE[idx]); new=_rgb(PALETTE[(idx+1)%len(PALETTE)])
        width=.10
        front=(step%1)*(1+width)-width/2
        mix=max(0.,min(1.,(front-x)/width+.5))
        mix=mix*mix*(3-2*mix)
        return tuple(round(a+(b-a)*mix) for a,b in zip(old,new))
    if mode == 4:
        step=t/.96; idx=int(step)%len(PALETTE); f=step%1
        # Bright colour travels along the strip; ends fade before next colour.
        envelope=min(1.,max(0.,(f-x*.42)/.10),max(0.,(1.0-f+x*.12)/.12))
        return _rgb(PALETTE[idx],envelope)
    if mode == 5:
        step=t/3.5; idx=int(step)%4; f=step%1
        colors=(1/3,2/3,0.,5/6)
        brightness=.82+.18*cos((f-.5)*2*pi)
        return _rgb(colors[idx],brightness)
    return (0,0,0)
