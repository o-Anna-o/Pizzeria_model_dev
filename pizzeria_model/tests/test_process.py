import pytest
from model import Model

@pytest.mark.parametrize("delivery,end,stop",[(False,15,15),(True,35,55)])
def test_single(delivery,end,stop):
    m = Model(source=False)
    o = m.submit(delivery,20,[("Контроль",(.25,.25,.5))])
    assert m.advance()
    assert (o.ready,o.end,m.now)==(14,end,stop)
    if delivery:
        assert m.now-o.start == 41
    assert len({r[1] for r in m.pizzas[0].history[:3]})==1

