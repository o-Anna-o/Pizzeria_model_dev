import pytest
from config import Config,SPEEDS
from controller import Controller,duration
from model import Model

@pytest.mark.parametrize("speed",SPEEDS)
def test_speed(speed):
    clock=[0.]
    x=Controller(Config(),lambda:clock[0])
    x.update("Старт",speed)
    clock[0]=6
    x.update("Пауза")
    assert x.model.now==speed/10
    clock[0]+=10
    x.update()
    assert x.model.now==speed/10
    x.update("Шаг +1 минута")
    assert x.model.now==speed/10+1
    x.update("Продолжение",1000)
    clock[0]+=5000
    x.update()
    ref=Model()
    ref.advance()
    assert x.model.orders==ref.orders

@pytest.mark.parametrize("mins,label",[(35/60,"35 сек"),(7+32/60,"7 мин 32 сек"),(67,"1 ч 7 мин"),(480,"8 ч 0 мин")])
def test_duration(mins,label):
    assert duration(mins)==label

