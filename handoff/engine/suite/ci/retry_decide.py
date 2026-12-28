#!/usr/bin/env python3
"""retry_decide: should a failed release-gate run be re-run? (2026-12-02, the limit set in review: retry infrastructure
failures only, never a test failure: re-running a real failure until it passes would hide flakiness, and a flaky test gets fixed)

    retry_decide.py jobs.json     prints "retry" or "no: <reason>" and exits 0 / 1

jobs.json: the GitHub API's /actions/runs/{id}/jobs response ({"jobs": [...]}). A failed job is
  - an INFRASTRUCTURE failure when none of its steps concluded "failure": it never got a runner (no runner_name, no steps: "The
    job was not acquired by Runner of type hosted"), lost its runner, or was cancelled by the runner (its steps cancelled or
    still in progress when it ended);
  - a TEST failure when any of its steps concluded "failure": the step ran and failed, a real result.
A downstream aggregator (a job named merge*, reference_merge* or verdict*) fails by design when an upstream job is missing, so
its test failure is excused only when some other job failed on infrastructure. Retry when there is at least one infrastructure
failure and every test failure is such an aggregator's; otherwise no."""
import json, sys

AGGREGATORS = ("merge", "reference_merge", "verdict")

def classify(job):
    if job.get("conclusion") not in ("failure", "cancelled", "timed_out", "startup_failure"): return None
    steps = job.get("steps") or []
    return "test" if any(s.get("conclusion") == "failure" for s in steps) else "infrastructure"

def decide(jobs):
    """("retry" | "no", reason)"""
    cls = [(j.get("name", ""), classify(j)) for j in jobs]
    infra = [n for n, c in cls if c == "infrastructure"]; test = [n for n, c in cls if c == "test"]
    real = [n for n in test if not n.lower().startswith(AGGREGATORS)]
    if real: return "no", f"test failure in {', '.join(real)}: a real result, not retried"
    if not infra: return "no", ("only aggregators failed, with no infrastructure failure upstream: their verdict stands" if test else "no failed job")
    return "retry", f"infrastructure failure in {', '.join(infra)}" + (f" (aggregators failing downstream: {', '.join(test)})" if test else "")

def selftest(verbose=True):
    """the two paths and their edges, on GitHub-shaped job lists. Returns the number of failures."""
    fails = 0
    def chk(name, ok, detail):
        nonlocal fails; fails += not ok
        if verbose: print(f"  {'PASS' if ok else 'FAIL'}  {name}: {detail}")
    ok_ = lambda n: {"name": n, "conclusion": "success", "runner_name": "r", "steps": [{"name": "s", "conclusion": "success"}]}
    never = lambda n: {"name": n, "conclusion": "failure", "runner_name": None, "steps": []}
    lost = lambda n: {"name": n, "conclusion": "failure", "runner_name": "r", "steps": [{"name": "s", "conclusion": "cancelled"}]}
    failed = lambda n: {"name": n, "conclusion": "failure", "runner_name": "r", "steps": [{"name": "s", "conclusion": "success"}, {"name": "t", "conclusion": "failure"}]}
    cases = [
        ("a shard never got a runner, its merge failed downstream: retry", [ok_("deep1 (1)"), never("deep1 (2)"), failed("merge-deep"), failed("verdict")], "retry"),
        ("a lost runner: retry", [lost("full1 (3)"), failed("merge-full"), failed("verdict")], "retry"),
        ("a shard's step ran and failed: no retry", [failed("deep1 (4)"), failed("merge-deep"), failed("verdict")], "no"),
        ("a real failure beside an infrastructure one: no retry", [never("deep1 (2)"), failed("check_samples"), failed("verdict")], "no"),
        ("only the merge failed (a real FAIL row), nothing missing: no retry", [ok_("deep1 (1)"), failed("merge-deep"), failed("verdict")], "no"),
    ]
    for name, jobs, want in cases:
        got, why = decide(jobs); chk(name, got == want, f"{got}: {why}")
    return fails

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        f = selftest(); print(f"retry_decide selftest: {f} failed"); sys.exit(f)
    d = json.load(open(sys.argv[1])); got, why = decide(d.get("jobs", d))
    print(got if got == "retry" else f"no: {why}"); print(why, file=sys.stderr); sys.exit(0 if got == "retry" else 1)
