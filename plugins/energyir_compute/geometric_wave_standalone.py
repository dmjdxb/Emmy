"""Portable, checked E8 solver. Other operations require the qualified engine."""

from functools import lru_cache
from numbers import Integral
from hashlib import sha256
import json

GEN = [tuple(2 * (k == i) - 2 * (k == i + 1) for k in range(8)) for i in range(6)]
GEN += [(0, 0, 0, 0, 0, 2, 2, 0), (-1, -1, -1, -1, -1, 1, 1, -1)]


def vector(v):
    if len(v) != 8 or any(
        isinstance(x, bool) or not isinstance(x, Integral) for x in v
    ):
        raise ValueError("expected eight integers in doubled coordinates")
    v = tuple(map(int, v))
    if len({x % 2 for x in v}) != 1 or sum(v) % 4 or sum(x * x for x in v) > 32767**2:
        raise ValueError("outside supported 2E8 domain")
    return v


def reflect(v, i):
    r = GEN[i]
    k, rem = divmod(sum(x * y for x, y in zip(v, r)), 4)
    if rem:
        raise ValueError("nonintegral reflection")
    return tuple(x - k * y for x, y in zip(v, r))


@lru_cache(maxsize=512)
def dominant(v):
    word = []
    for _ in range(121):
        for i, r in enumerate(GEN[:7] + [(-1,) * 8]):
            if sum(x * y for x, y in zip(v, r)) < 0:
                # Conjugate generator 7 by 6 to get the all-minus mirror.
                for j in (6, 7, 6) if i == 7 else (i,):
                    word.append(j)
                    v = reflect(v, j)
                break
        else:
            return v, tuple(word)
    raise ValueError("chamber step limit")


def solve(p):
    def one(keys):
        (v,) = [p[k] for k in keys if k in p]
        return vector(v)

    x = one(("start_2e8", "point_a_2x", "point_a"))
    y = one(("goal_2e8", "point_b_2x", "point_b"))
    a, u = dominant(x)
    b, v = dominant(y)
    if a != b:
        return False, dict(same_weyl_orbit=False, representatives=[a, b])
    word = u + v[::-1]
    end = x
    for i in word:
        end = reflect(end, i)
    if end != y:
        raise ValueError("reflection replay failed")
    return True, dict(
        same_weyl_orbit=True,
        start=x,
        goal=y,
        coxeter_word=word,
        generator_basis="MathIR.m6.2E8",
        alcove_crossings=len(word),
    )


def run_standalone_geometric_wave_reason(mode, params, **kwargs):
    ok = False
    payload = dict(status="unsupported", reason="qualified engine required")
    if mode == "weyl_orbit":
        try:
            ok, payload = solve(params)
            payload["status"] = "replayed" if ok else "different_chambers"
            payload["content_sha256"] = sha256(
                json.dumps(payload, sort_keys=True).encode()
            ).hexdigest()
        except (ValueError, TypeError, KeyError) as exc:
            payload = dict(status="invalid", reason=str(exc))
    return dict(
        task_kind=mode,
        passed=ok,
        verified=ok,
        verification_status="checked" if ok else "unknown",
        backend="integer_replay_v1",
        result_payload=payload,
        estimated_joules=None,
        offchip_dram_bytes_moved=None,
    )
