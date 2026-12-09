from dataclasses import dataclass

HORIZON, WARMUP = 480, 60
DEMAND = (30, 45, 60)
LIMITS = (10, 10, 10, 30)
RATES = (500, 100, 100, 200)
COUNT_PROBS = (.50, .25, .15, .05, .05)
SIZE_PROBS = (.30, .50, .20)
SIZES = ("Большая", "Средняя", "Маленькая")
PREP = (((.9,1.1,1.4),(.9,1.2,1.4),(.6,1.0,1.2)),
        ((.7,.9,1.2),(.7,1.0,1.2),(.4,.8,1.0)),
        ((.5,.7,.9),(.5,.8,1.0),(.4,.6,.8)))
TRIP = (10,20,30)
PICKUP = .6
SLOTS, BAKE, PACK, HANDOFF = 4, 10, 3, 1
DEADLINES = (30, 50)
QUALITY, REPEATS, EXTRA = 80, 10, 20
SPEEDS = (10,50,100,500,1000)
STAGES = ("Тесто и соусы","Основные ингредиенты","Специальные ингредиенты")
NAMES = ("Повара","Печные модули","Упаковщики","Курьеры")


@dataclass(frozen=True)
class Config:
    demand: int = 45
    cooks: int = 5
    ovens: int = 6
    packers: int = 7
    couriers: int = 20

    def __post_init__(self):
        if self.demand not in DEMAND:
            raise ValueError("Спрос должен составлять 30, 45 или 60 заказов/ч")
        for value, maximum in zip(self.resources, LIMITS):
            if type(value) is not int or not 1 <= value <= maximum:
                raise ValueError(f"Количество ресурсов должно быть целым от 1 до {maximum}")

    @property
    def resources(self):
        return self.cooks, self.ovens, self.packers, self.couriers

    @property
    def cost(self):
        return sum(n*r for n,r in zip(self.resources,RATES))

