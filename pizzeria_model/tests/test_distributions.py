import numpy as np
import pytest
from model import Model
import config as c

@pytest.mark.slow
def test_distributions():
    orders=[]; pizzas=[]; gaps=[]
    for seed in range(24):
        m=Model(seed=seed)
        m.advance()
        orders.extend(m.orders)
        pizzas.extend(m.pizzas)
        gaps.extend(np.diff([0]+[o.arrival for o in m.orders]))
    assert abs(np.mean(gaps)-60/45)<.04
    assert abs(np.mean([o.delivery for o in orders])-.4)<.02
    assert np.allclose(np.bincount([len(o.pizzas) for o in orders])[1:]/len(orders),c.COUNT_PROBS,atol=.015)
    assert np.allclose([sum(p.size==s for p in pizzas)/len(pizzas) for s in c.SIZES],c.SIZE_PROBS,atol=.015)
    for p in pizzas:
        assert all(a<=v<=b for v,(a,_,b) in zip(p.prep,c.PREP[c.SIZES.index(p.size)]))
    trips=[o.trip for o in orders if o.delivery]
    assert min(trips)>=10 and max(trips)<=30 and abs(np.mean(trips)-20)<.3

