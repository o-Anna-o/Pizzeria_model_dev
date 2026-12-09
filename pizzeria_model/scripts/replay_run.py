import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from model import Model
from config import Config
from metrics import sample

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--report",required=True,type=Path)
    report_path = parser.parse_args().report
    if not report_path.is_file():
        print(f"Отчёт не найден: {report_path}")
        print("Если ошибок при моделировании не было, воспроизводить нечего.")
        sys.exit(0)

    report = json.loads(report_path.read_text(encoding="utf-8"))
    model = Model(Config(**report["configuration"]),report["seed"],debug=True)
    model.advance()
    print("Прогон завершён",model.now,sample(model))

