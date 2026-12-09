from dataclasses import asdict
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import traceback

LOG = Path(__file__).parent/"logs"
LOG.mkdir(exist_ok=True)


def logger(name):
    log = logging.getLogger("pizzeria."+name)
    if not log.handlers:
        path=LOG/(name+".log")
        path.touch(exist_ok=True)
        handler = RotatingFileHandler(path,maxBytes=2000000,backupCount=3,encoding="utf-8",delay=True)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(filename)s:%(lineno)d %(funcName)s %(message)s"))
        log.addHandler(handler)
        log.setLevel(logging.DEBUG if name=="debug" else logging.INFO)
    return log


def failure(model, repetition):
    trace = traceback.format_exc()
    record = dict(configuration=asdict(model.cfg),seed=model.seed,repetition=repetition,
        model_time=model.now,rng=model.rng.bit_generator.state,events=list(model.events),
        resources=[dict(capacity=p.resource.capacity,busy=p.busy,waiting=list(p.waiting),queue_length=len(p.waiting)) for p in model.pools],
        orders=len(model.orders),completed=sum(o.end is not None for o in model.orders),traceback=trace)
    import sys
    frame=traceback.extract_tb(sys.exc_info()[2])
    if frame:
        record.update(file=frame[-1].filename,function=frame[-1].name,line=frame[-1].lineno)
    if model.events:
        _,oid,pid,operation=model.events[-1]
        record.update(order_id=oid,pizza_id=pid,operation=operation)
    (LOG/"failed_run.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf-8")
    logger("errors").error(trace)


for filename in ("app","experiment","debug","errors","tests"):
    logger(filename)

