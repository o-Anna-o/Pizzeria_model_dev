import time
import pytest
import gui
from controller import Controller
from config import Config
from experiment import Experiment
pytestmark=pytest.mark.integration


def post(output_key,changed,values):
    key=next(k for k in gui.app.callback_map if k.startswith(output_key))
    meta=gui.app.callback_map[key]
    def fields(name):
        return [dict(**f,value=values.get(f["id"])) for f in meta[name]]
    outputs=meta["output"]
    response=gui.app.server.test_client().post("/_dash-update-component",json={
        "output":key,"outputs":[{"id":o.component_id,"property":o.component_property} for o in outputs],
        "inputs":fields("inputs"),"state":fields("state"),"changedPropIds":[changed]})
    assert response.status_code==200
    return response.json["response"]


def test_controls(monkeypatch):
    monkeypatch.setattr(gui,"ctrl",Controller(Config()))
    v=dict(speed=100,order=1,demand=45,v0=4,v1=5,v2=6,v3=16)
    for act in ["Старт","Пауза","Продолжение","Перезапуск","Сброс"]:
        state=post("..clock",act+".n_clicks",v)
        assert "figure" in state["scheme"]
        if act=="Сброс":
            assert state["clock"]["children"]=="0 сек"


def test_previous_layout_preserves_polling_without_advancing_clock():
    key=next(k for k in gui.app.callback_map if k.startswith("..clock."))
    meta=gui.app.callback_map[key]
    inputs=[dict(**field,value=None) for field in meta["inputs"]]
    inputs.insert(6,{"id":"Шаг +1 минута","property":"n_clicks","value":None})
    before=gui.ctrl.model.now
    response=gui.app.server.test_client().post("/_dash-update-component",json={
        "output":key,"inputs":inputs,"state":[dict(**f,value=None) for f in meta["state"]],
        "changedPropIds":["tick.n_intervals"]})
    assert response.status_code==200
    update=response.json["sideUpdate"]
    assert "tick" not in update
    assert update["header-state"]["children"]["props"]["href"]=="/"
    assert response.json["response"]=={}
    assert gui.ctrl.model.now==before


def test_experiment_poll(monkeypatch):
    monkeypatch.setattr(gui,"exp",Experiment())
    monkeypatch.setattr(gui,"ctrl",Controller(Config()))
    v=dict(ed=45,lo0=4,hi0=5,lo1=5,hi1=6,lo2=6,hi2=7,lo3=16,hi3=18)
    post("..progress","launch.n_clicks",v)
    controls=dict(speed=100,order=1,demand=45,v0=4,v1=5,v2=6,v3=16)
    post("..clock","Старт.n_clicks",dict(controls,tab="Моделирование"))
    assert gui.ctrl.status=="Выполняется"
    hidden=post("..clock","tab.value",dict(controls,tab="Эксперимент"))
    assert "clock" in hidden and "scheme" not in hidden
    visible=post("..clock","tab.value",dict(controls,tab="Моделирование"))
    assert visible["scheme"]["figure"]["data"]
    deadline=time.monotonic()+60
    while gui.exp.ended is None and time.monotonic()<deadline:
        state=post("..progress","tick.n_intervals",v)
        assert "children" in state["progress"]
        time.sleep(.02)
    assert gui.exp.ended and gui.exp.runs==50
    state=post("..progress","tick.n_intervals",v)
    assert len(state["results"]["data"])==5
    assert "Спрос, заказ/ч" not in state["results"]["data"][0]
    assert state["results"]["data"][0]["Затраты, руб./ч"]==6300

