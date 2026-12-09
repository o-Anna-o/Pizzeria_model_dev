from itertools import product
from time import monotonic
from threading import Event
import config as c
from model import Model
from metrics import sample, aggregate
from journal import logger, failure


def select(rows):
    return min((r for r in rows if r["valid"]),key=lambda r:(r["cfg"].cost,r["total_mean"]),default=None)


class Experiment:
    def __init__(self):
        self.rows = []
        self.leaders = []
        self.stop = Event()
        self.status = "Ожидание"
        self.total = self.runs = self.rep = self.time = 0
        self.cfg = self.best = self.started = self.ended = None

    @property
    def elapsed(self):
        return ((self.ended or monotonic())-self.started)/60 if self.started else 0

    def run(self,demand,ranges):
        configs = sorted((c.Config(demand,*v) for v in product(*ranges)),key=lambda x:x.cost)
        if not configs:
            raise ValueError("Пустой диапазон")
        self.total = len(configs)
        self.started = monotonic()
        self.status = "Выполняется"
        try:
            for cfg in configs:
                if len(self.leaders) == 5 and cfg.cost > self.leaders[-1]["cfg"].cost:
                    break
                self.cfg = cfg
                samples = []
                for i in range(c.REPEATS+c.EXTRA):
                    if self.stop.is_set():
                        self.status = "Остановлен"
                        return
                    self.rep = i+1
                    model = Model(cfg,42+i)
                    self.time = 0
                    try:
                        while not model.advance(model.now+30):
                            self.time = model.now
                        self.time = model.now
                        samples.append(sample(model))
                    except Exception:
                        failure(model,self.rep)
                        raise
                    self.runs += 1
                    if self.rep == c.REPEATS and not aggregate(samples)["border"]:
                        break
                row = dict(id=len(self.rows),cfg=cfg,**aggregate(samples))
                self.rows.append(row)
                if row["valid"]:
                    self.leaders = sorted([*self.leaders, row], key=lambda r: (r["cfg"].cost, r["total_mean"]))[:5]
                    self.best = self.leaders[0]
                logger("experiment").info("seed=42..%s %s",42+i,row)
            self.status = "Завершён" if self.best else "В заданных диапазонах ресурсов допустимая конфигурация не найдена"
        except Exception:
            self.status = "Ошибка. Подробности в logs/errors.log"
            logger("errors").exception("Эксперимент")
            raise
        finally:
            self.ended = monotonic()

