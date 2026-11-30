import numpy as np


def statistics(values):
    a = np.asarray([v for v in values if v is not None and np.isfinite(v)], dtype=float)
    if not len(a):
        return dict.fromkeys(('n', 'mean', 'min', 'max', 'std', 'median', 'p95', 'p99'))
    return dict(n=len(a), mean=float(a.mean()), min=float(a.min()), max=float(a.max()),
                std=float(a.std()), median=float(np.median(a)), p95=float(np.percentile(a,95)), p99=float(np.percentile(a,99)))


def sample_timing(samples, period=None):
    actual, errors = [], []
    for a,b in zip(samples, samples[1:]):
        if b.seq == a.seq+1 and b.time_s > a.time_s and (period is None or a.period_s == period):
            interval = b.time_s-a.time_s
            actual.append(interval)
            errors.append(interval-a.period_s)  # firmware period applies to the NEXT interval
    return actual, errors


def latest_sample_period(samples):
    """Return the last interval only when it spans exactly one source sample."""
    if len(samples) < 2:
        return None
    previous, current = samples[-2], samples[-1]
    if current.seq != previous.seq + 1 or current.time_s <= previous.time_s:
        return None
    return current.time_s - previous.time_s
