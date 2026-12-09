import pytest
from experiment import Experiment,select
from config import Config
pytestmark=pytest.mark.experiment

def test_select():
    def row(cfg,valid,mean):
        return dict(cfg=Config(45,*cfg),valid=valid,total_mean=mean)
    a=row((3,4,5,13),False,10)
    b=row((3,5,5,13),True,27)
    c=row((3,4,6,13),True,26)
    d=row((3,5,6,13),True,24)
    assert select([a,b,d,c]) is c
    assert select([a]) is None

def test_boundary_runs():
    e=Experiment()
    e.run(45,[(3,),(4,),(5,),(13,)])
    assert e.rows[0]["repeats"] in (10,30)
    assert e.best is None and not e.rows[0]["valid"]

def test_additional_repetitions():
    e=Experiment()
    e.run(45,[(4,),(5,),(6,),(14,)])
    assert e.runs==30 and e.rows[0]["border"]
    assert e.rows[0]["repeats"]==30

def test_search():
    e=Experiment()
    e.run(45,[(4,5),(5,6),(6,7),(16,17,18)])
    assert e.best is e.rows[0] and len(e.rows)==5 and e.total==24 and e.runs==50
    assert [r["cfg"].resources for r in e.leaders]==[
        (4,5,6,16),(4,5,7,16),(4,6,6,16),(4,6,7,16),(4,5,6,17)]

