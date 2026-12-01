SEED=20261122
def intervals(matrix,baseline=None,reps=2000,seed=SEED):
    import numpy as np
    x=np.asarray(matrix,dtype=float);assert x.ndim==2 and x.shape[1]
    rng=np.random.default_rng(seed);b=None if baseline is None else np.asarray(baseline,dtype=float)
    draws=[]
    for _ in range(reps):
        vi=rng.integers(0,x.shape[0],x.shape[0]);ei=rng.integers(0,x.shape[1],x.shape[1])
        value=x[vi][:,ei].mean()
        if b is not None:value-=b[ei].mean()
        draws.append(value)
    point=x.mean()-(b.mean() if b is not None else 0)
    return [float(point),*map(float,np.quantile(draws,[.025,.975]))]

def paired_groups(a,b,reps=2000,seed=20261122):
    import numpy as np
    x=np.asarray(a,dtype=float);y=np.asarray(b,dtype=float);assert x.shape[1]==y.shape[1]
    rng=np.random.default_rng(seed);draws=[]
    for _ in range(reps):
        xi=rng.integers(0,len(x),len(x));yi=rng.integers(0,len(y),len(y));gi=rng.integers(0,x.shape[1],x.shape[1])
        draws.append(x[xi][:,gi].mean()-y[yi][:,gi].mean())
    return [float(x.mean()-y.mean()),*map(float,np.quantile(draws,[.025,.975]))]
