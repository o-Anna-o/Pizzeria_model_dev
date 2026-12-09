from collections import deque
from dataclasses import dataclass, field
import heapq
import numpy as np
import simpy
import config as c


@dataclass
class Pizza:
    id: int
    order: int
    number: int
    size: str
    prep: tuple
    state: str = "Н1"
    history: list = field(default_factory=list)


@dataclass
class Order:
    id: int
    arrival: float
    delivery: bool
    trip: float
    pizzas: list
    packed: int = 0
    ready: float | None = None
    start: float | None = None
    end: float | None = None
    state: str = "Производство"


class Pool:
    """FIFO SimPy requests and numbered channels, with time-weighted counters."""
    def __init__(self, env, capacity):
        self.resource = simpy.Resource(env, capacity)
        self.free = list(range(1,capacity+1))
        self.busy = {}
        self.waiting = {}
        self.last = self.area = self.queue_area = self.peak = 0

    def measure(self, now):
        dt = max(0, min(c.HORIZON,now)-max(c.WARMUP,self.last))
        self.area += dt*len(self.busy)
        self.queue_area += dt*len(self.waiting)
        if dt:
            self.peak = max(self.peak,len(self.waiting))
        self.last = now


class EventLog(deque):
    def __init__(self, debug):
        from journal import logger
        super().__init__(maxlen=200)
        self.log = logger("debug") if debug else None

    def append(self, item):
        super().append(item)
        if self.log:
            self.log.debug("t=%.10f заказ=%d пицца=%d операция=%s",*item)


class Model:
    def __init__(self, cfg=c.Config(), seed=42, source=True, debug=False):
        self.cfg, self.seed = cfg, seed
        self.rng = np.random.default_rng(seed)
        self.env = simpy.Environment()
        self.orders, self.pizzas = [], []
        self.events = EventLog(debug)
        self.pools = [Pool(self.env,n) for n in (cfg.cooks,c.SLOTS*cfg.ovens,cfg.packers,cfg.couriers)]
        if source:
            self.env.process(self.source())
            self.env.timeout(c.HORIZON)

    @property
    def now(self):
        return self.env.now

    def source(self):
        while True:
            delay = self.rng.exponential(60/self.cfg.demand)
            if self.now+delay >= c.HORIZON:
                return
            yield self.env.timeout(delay)
            delivery = self.rng.random() >= c.PICKUP
            count = self.rng.choice(range(1,6),p=c.COUNT_PROBS)
            specs = []
            for _ in range(count):
                size = self.rng.choice(3,p=c.SIZE_PROBS)
                specs.append((c.SIZES[size],tuple(self.rng.triangular(*tri) for tri in c.PREP[size])))
            self.submit(delivery,self.rng.triangular(*c.TRIP) if delivery else 0,specs)

    def submit(self, delivery, trip, specs):
        order = Order(len(self.orders)+1,self.now,delivery,trip,[])
        self.orders.append(order)
        self.events.append((self.now,order.id,0,"Заказ поступил"))
        jobs = []
        for number,(size,prep) in enumerate(specs,1):
            pizza = Pizza(len(self.pizzas)+1,order.id,number,size,prep)
            self.pizzas.append(pizza)
            order.pizzas.append(pizza.id)
            jobs.append(self.env.process(self.produce(order,pizza)))
        self.env.process(self.finish(order,jobs))
        return order

    def service(self, index, order, pizza, steps):
        pool = self.pools[index]
        obj = pizza or order
        key = (order.id,pizza.id if pizza else 0)
        pool.measure(self.now)
        obj.state = f"Н{index+1}"
        pool.waiting[key] = self.now
        self.events.append((self.now,*key,obj.state))
        with pool.resource.request() as request:
            yield request
            pool.measure(self.now)
            del pool.waiting[key]
            channel = heapq.heappop(pool.free)
            pool.busy[channel] = key
            if not pizza:
                order.start = self.now
            for state, duration in steps:
                obj.state = state
                begin = self.now
                self.events.append((begin,*key,f"{state} · {c.NAMES[index]} №{channel}"))
                yield self.env.timeout(duration)
                if pizza:
                    pizza.history.append((state,channel,begin,self.now))
                elif state == "Передача клиенту":
                    self.complete(order)
            pool.measure(self.now)
            del pool.busy[channel]
            heapq.heappush(pool.free,channel)

    def produce(self, order, pizza):
        yield from self.service(0,order,pizza,zip(c.STAGES,pizza.prep))
        yield from self.service(1,order,pizza,[("Выпечка",c.BAKE)])
        yield from self.service(2,order,pizza,[("Упаковка",c.PACK)])
        pizza.state = "Упакована"
        order.packed += 1
        self.events.append((self.now,order.id,pizza.id,pizza.state))

    def complete(self, order):
        if order.end is not None or order.packed != len(order.pizzas):
            raise RuntimeError("Нарушена синхронизация заказа")
        order.end = self.now
        self.events.append((self.now,order.id,0,"Заказ выполнен"))

    def finish(self, order, jobs):
        yield self.env.all_of(jobs)
        order.ready = self.now
        self.events.append((self.now,order.id,0,"Заказ собран"))
        if order.delivery:
            yield from self.service(3,order,None,[("Поездка",order.trip),
                ("Передача клиенту",c.HANDOFF),("Возвращение",order.trip)])
        else:
            yield from self.service(2,order,None,[("Выдача",c.HANDOFF)])
            self.complete(order)
        order.state = "Завершён"
        if order.delivery:
            self.events.append((self.now,order.id,0,"Курьер вернулся"))

    def validate(self):
        active=set()
        for pool in self.pools:
            free=set(pool.free)
            if free.intersection(pool.busy) or len(pool.free)+len(pool.busy)!=pool.resource.capacity:
                raise RuntimeError("Нарушена вместимость ресурса")
            for key in pool.busy.values():
                if key in active:
                    raise RuntimeError(f"Двойное обслуживание заявки {key}")
                active.add(key)
        for i,o in enumerate(self.orders,1):
            if o.id!=i or not 0<=o.packed<=len(o.pizzas):
                raise RuntimeError(f"Неверное состояние заказа №{o.id}")
            if o.end is not None and (o.ready is None or not o.arrival<=o.ready<=o.start<=o.end or o.packed!=len(o.pizzas)):
                raise RuntimeError(f"Неверный момент завершения заказа №{o.id}")
        for i,p in enumerate(self.pizzas,1):
            if p.id!=i or any(end<start for _,_,start,end in p.history):
                raise RuntimeError(f"Нарушена история пиццы №{p.id}")

    def advance(self, target=float("inf")):
        while self.env.peek() != float("inf") and self.env.peek() <= target:
            self.env.step()
        if self.env.peek() != float("inf") and target > self.now:
            self.env.run(until=target)
        if self.env.peek() == float("inf"):
            self.validate()
            if any(o.end is None for o in self.orders) or any(p.busy or p.waiting for p in self.pools):
                raise RuntimeError("Незавершённые заявки после окончания прогона")
            return True
        return False
