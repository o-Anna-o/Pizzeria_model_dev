import pytest
from config import Config

@pytest.mark.parametrize("cfg",[(31,1,1,1,1),(45,0,1,1,1),(45,1,11,1,1),(45,1,1,1.2,1),(45,1,1,1,31)])
def test_invalid(cfg):
    with pytest.raises(ValueError):
        Config(*cfg)

def test_cost():
    assert Config(45,3,4,5,13).cost==5000

