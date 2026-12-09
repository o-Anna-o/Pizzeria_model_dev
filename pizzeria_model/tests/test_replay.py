import json
from pathlib import Path
import subprocess
import sys
import pytest
import journal
from model import Model

pytestmark=pytest.mark.integration


def test_error_context_and_replay(tmp_path,monkeypatch):
    monkeypatch.setattr(journal,"LOG",tmp_path)
    tests_logger=journal.logger("tests")
    monkeypatch.setattr(journal,"logger",lambda _:tests_logger)
    model=Model(seed=91)
    model.advance(45)
    model.pools[0].free.append(999)
    with pytest.raises(RuntimeError):
        try:
            model.validate()
        except RuntimeError:
            journal.failure(model,3)
            raise
    report=tmp_path/"failed_run.json"
    context=json.loads(report.read_text(encoding="utf-8"))
    assert context["model_time"]==45 and context["function"]=="validate"
    assert context["seed"]==91 and context["resources"] and context["events"]
    script=Path(__file__).resolve().parents[1]/"scripts"/"replay_run.py"
    p=subprocess.run([sys.executable,str(script),"--report",str(report)],capture_output=True)
    assert p.returncode==0

