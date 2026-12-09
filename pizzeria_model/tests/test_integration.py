import pytest
from gui import app,figure
from model import Model
from metrics import sample
pytestmark=pytest.mark.integration

def test_full_shift():
    m=Model()
    m.advance()
    assert m.now>=480 and all(o.end>=o.ready and o.ready>=o.arrival for o in m.orders)
    assert all(not p.busy and not p.waiting for p in m.pools)
    assert [p.id for p in m.pizzas]==list(range(1,len(m.pizzas)+1))
    assert all(0<=load<=100 for load in sample(m)[3])

def test_dash():
    client=app.server.test_client()
    for path in ("/","/_dash-layout","/_dash-dependencies"):
        assert client.get(path).status_code==200
    m=Model()
    m.advance(10)
    assert figure(m).data

