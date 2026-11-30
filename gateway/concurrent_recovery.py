"""Run the frozen 8- and 32-request synthetic half-open recovery bursts."""
import asyncio
import json
from uuid import UUID

from .acceptance import BREAKER, POLICY, Checks, _breaker, _calls, _rig, check_invariants
from .providers import StubProvider, http_error, ok
from .simclient import asgi_post, request_body
from .simclock import run_simulated


async def burst(size):
    primary = StubProvider("primary", "stub-primary", [http_error(503), http_error(503), ok(delay_s=0.3)])
    fallback = StubProvider("fallback", "stub-fallback", [ok()])
    app, gateway, events = _rig(primary, fallback)
    await asgi_post(app)
    before = _breaker(gateway, 0).state.value
    await asyncio.sleep(BREAKER.open_duration_s + 0.001)
    events.clear()
    ids = [str(UUID(int=i + 1, version=4)) for i in range(size)]
    responses = await asyncio.gather(*(asgi_post(app, request_body(request_id=i)) for i in ids))
    calls = _calls(events)
    checks = Checks()
    check_invariants(events, POLICY, checks, "burst")
    observed = {
        "requests": size,
        "http_200": sum(r.status == 200 for r in responses),
        "matching_request_ids": sum(r.json["request_id"] == i for r, i in zip(responses, ids)),
        "primary_probe_calls": sum(c["role"] == "primary" and c["probe"] for c in calls),
        "fallback_calls": sum(c["role"] == "fallback" for c in calls),
        "total_calls": len(calls),
        "one_call_each": sorted(c["request_id"] for c in calls) == sorted(ids),
        "state_before_cooldown": before,
        "state_after_burst": _breaker(gateway, 0).state.value,
        "budget_checks": checks.all_passed,
    }
    passed = (observed["http_200"] == observed["matching_request_ids"] == size
              and observed["primary_probe_calls"] == 1 and observed["fallback_calls"] == size - 1
              and observed["one_call_each"] and before == "open"
              and observed["state_after_burst"] == "closed" and checks.all_passed)
    return dict(observed, passed=passed)


def main():
    records = [run_simulated(burst(size)) for size in (8, 32)]
    print(json.dumps(records, indent=2))
    return 0 if all(record["passed"] for record in records) else 1


if __name__ == "__main__":
    raise SystemExit(main())
