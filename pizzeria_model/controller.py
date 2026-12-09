from time import monotonic
from model import Model
from config import SPEEDS


def duration(minutes):
    seconds = int(minutes*60)
    h, rem = divmod(seconds,3600)
    m,s = divmod(rem,60)
    return f"{h} ч {m} мин" if h else (f"{m} мин {s} сек" if m else f"{s} сек")


class Controller:
    def __init__(self, cfg, clock=monotonic, debug=False):
        self.model = Model(cfg,debug=debug)
        self.clock = clock
        self.last = clock()
        self.speed = 100
        self.status = "Готово к запуску"

    def update(self, action=None, speed=None):
        now = self.clock()
        target = self.model.now
        if self.status == "Выполняется":
            target += (now-self.last)*self.speed/60
        if action == "Шаг +1 минута":
            target += 1
        self.last = now
        if speed is not None:
            if speed not in SPEEDS:
                raise ValueError("Недопустимое ускорение")
            self.speed = speed
        if target > self.model.now and self.model.advance(target):
            self.status = "Завершено"
        elif self.status != "Завершено":
            if action in ("Старт","Продолжение"):
                self.status = "Выполняется"
            elif action in ("Пауза","Шаг +1 минута"):
                self.status = "Пауза"

