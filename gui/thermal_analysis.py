"""Calculations use source sample timestamps, with no interpolation across gaps."""
import math


def derivative(previous, current):
    if previous is None or current.seq != previous.seq + 1 or current.time_s <= previous.time_s:
        return None
    if previous.temp_c is None or current.temp_c is None:
        return None
    return (current.temp_c-previous.temp_c)/(current.time_s-previous.time_s)


def estimate(samples, initial, final, onset):
    empty = {'tau': None, 'rise': None, 't10': None, 't90': None, 't63': None}
    if any(v is None or not math.isfinite(v) for v in (initial, final, onset)) or abs(final-initial) < 0.5:
        return empty
    samples = list(samples)
    # The selected onset must be inside the retained data, not before an unknown history.
    if not samples or onset < samples[0].time_s or onset >= samples[-1].time_s:
        return empty
    crossings = []
    for fraction in (0.1, 1-math.exp(-1), 0.9):
        target = initial + fraction*(final-initial)
        crossing = None
        for a, b in zip(samples, samples[1:]):
            if a.temp_c is None or b.temp_c is None or b.seq != a.seq+1 or b.time_s <= a.time_s:
                continue
            direction = 1 if final > initial else -1
            if direction*(a.temp_c-target) <= 0 <= direction*(b.temp_c-target) and b.temp_c != a.temp_c:
                t = a.time_s+(target-a.temp_c)*(b.time_s-a.time_s)/(b.temp_c-a.temp_c)
                if t >= onset:
                    crossing = t
                    break
        crossings.append(crossing)
    t10, t63, t90 = crossings
    return {'tau': None if t63 is None else t63-onset,
            'rise': None if t10 is None or t90 is None or t90 < t10 else t90-t10,
            't10': t10, 't63': t63, 't90': t90}
