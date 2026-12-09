import numpy as np
import config as c


def sample(model):
    counts, hits, times = np.zeros(2,int),np.zeros(2,int),np.zeros(2)
    for o in model.orders:
        if c.WARMUP <= o.arrival < c.HORIZON and o.end is not None:
            i = int(o.delivery)
            elapsed = o.end-o.arrival
            counts[i] += 1
            hits[i] += elapsed <= c.DEADLINES[i]
            times[i] += elapsed
    for p in model.pools:
        p.measure(model.now)
    span = c.HORIZON-c.WARMUP
    loads = np.array([p.area/(span*p.resource.capacity)*100 for p in model.pools])
    if np.any(loads>100+1e-10):
        raise RuntimeError("Загрузка превышает вместимость")
    return counts,hits,times,loads,model.pools[1].queue_area/span


def aggregate(samples):
    counts,hits,times,loads,queue = zip(*samples)
    n = np.sum(counts,axis=0)
    h = np.sum(hits,axis=0)
    t = np.sum(times,axis=0)
    pct = 100*h/np.maximum(n,1)
    # Cluster-level ratio standard errors account for variation between shifts.
    k = len(samples)
    residual = np.asarray(hits)*100-np.asarray(counts)*pct
    error = 1.96*np.std(residual,axis=0,ddof=1)*np.sqrt(k)/np.maximum(n,1) if k>1 else np.zeros(2)
    return dict(pct=pct.tolist(), counts=n.tolist(), mean=(t/np.maximum(n,1)).tolist(),
        total_mean=float(t.sum()/max(n.sum(),1)), satisfaction=float(100*h.sum()/max(n.sum(),1)),
        loads=np.mean(loads,axis=0).tolist(),queue=float(np.mean(queue)),repeats=k,
        error=error.tolist(),border=bool(np.any(abs(pct-c.QUALITY)<=error)),
        valid=bool(np.all(pct>=c.QUALITY)))

