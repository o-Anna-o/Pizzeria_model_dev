from model import Model
from metrics import sample,aggregate

def test_observation():
    m=Model(source=False)
    for t in (59,60,479):
        m.env.run(until=t)
        m.submit(False,0,[("Контроль",(0,0,1))])
    m.advance()
    r=aggregate([sample(m)])
    assert r["counts"]==[2,0] and r["mean"]==[15,0]
    assert not r["valid"]
    assert m.now==494

