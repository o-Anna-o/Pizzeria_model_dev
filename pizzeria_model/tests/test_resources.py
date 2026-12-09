from config import Config
from model import Model


def test_four_slots_join_and_fifo():
    m=Model(Config(45,10,1,1,1),source=False)
    o=m.submit(False,0,[("Контроль",(0,0,1))]*5)
    m.advance(2)
    assert len(m.pools[1].busy)==4 and len(m.pools[1].waiting)==1
    m.advance()
    assert [p.history[-1][3] for p in m.pizzas]==[14,17,20,23,26]
    assert (o.ready,o.end)==(26,27)

def test_shared_fifo():
    m=Model(Config(45,3,1,1,1),source=False)
    orders=[m.submit(False,0,[("Контроль",(0,0,1))]) for _ in range(3)]
    m.advance()
    assert [o.end for o in orders]==[21,22,23]

def test_courier_returns_before_reuse():
    m=Model(Config(45,2,1,2,1),source=False)
    a,b=[m.submit(True,20,[("Контроль",(0,0,1))]) for _ in range(2)]
    m.advance()
    assert (a.end,b.start,b.end,m.now)==(35,55,76,96)

