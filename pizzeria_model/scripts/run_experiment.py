import argparse
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from experiment import Experiment


def interval(value):
    a,b = map(int,value.split(":"))
    if a>b:
        raise argparse.ArgumentTypeError("Минимум превышает максимум")
    return range(a,b+1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demand",type=int,default=45)
    for key,default in zip(("cooks","ovens","packers","couriers"),("4:5","5:6","6:7","16:18")):
        parser.add_argument("--"+key,type=interval,default=default)
    args = parser.parse_args()
    exp = Experiment()
    from concurrent.futures import ThreadPoolExecutor, TimeoutError
    with ThreadPoolExecutor(max_workers=1) as executor:
        work=executor.submit(exp.run,args.demand,[args.cooks,args.ovens,args.packers,args.couriers])
        while not work.done():
            try:
                work.result(timeout=1)
            except TimeoutError:
                print(exp.status,f"{exp.elapsed*60:.1f} сек",f"{len(exp.rows)}/{exp.total}",f"прогонов {exp.runs}",flush=True)
        work.result()
    print(f"Время расчёта {exp.elapsed*60:.2f} сек")
    for row in exp.leaders:
        print(row)
    print(exp.status,len(exp.rows),"/",exp.total,"прогонов",exp.runs,"оптимум",exp.best)

