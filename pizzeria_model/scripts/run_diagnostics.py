import json
import subprocess
import sys
import traceback
from importlib.metadata import version
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from journal import LOG,logger


def diagnostics():
    from model import Model
    from metrics import sample,aggregate
    from experiment import Experiment
    from gui import app
    def python_version():
        if sys.version_info[:2]!=(3,12):
            raise RuntimeError(f"Требуется Python 3.12, используется {sys.version}")
        return sys.version
    def tests():
        p=subprocess.run([sys.executable,"-m","pytest","-q"],cwd=ROOT,capture_output=True,text=True,errors="replace")
        if p.returncode:
            raise RuntimeError(p.stdout+p.stderr)
        return p.stdout
    def shift():
        m=Model()
        m.advance()
        return dict(end=m.now,orders=len(m.orders),**aggregate([sample(m)]))
    def experiment():
        e=Experiment()
        e.run(45,[(4,5),(5,6),(6,7),(16,17,18)])
        return dict(status=e.status,runs=e.runs,checked=len(e.rows),total=e.total)
    for name,check in [
        ("Интерпретатор",python_version),("Зависимости",lambda:{p:version(p) for p in ("simpy","dash","plotly","numpy","pandas","pytest")}),
        ("Автоматические тесты",tests),("Полная смена и статистика",shift),("Эксперимент",experiment),
        ("Интерфейс",lambda:app.server.test_client().get("/_dash-layout").status)]:
        yield name,check


if __name__=="__main__":
    report={}
    try:
        for name,check in diagnostics():
            print(name,flush=True)
            report[name]=check()
        report["status"]="Проверка пройдена"
    except Exception:
        report.update(status="Проверка не пройдена",traceback=traceback.format_exc())
        logger("errors").exception("Диагностика")
    (LOG/"diagnostic_report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    print(report["status"])
    sys.exit(int("traceback" in report))

