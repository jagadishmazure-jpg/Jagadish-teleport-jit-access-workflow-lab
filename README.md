# Teleport Just-in-Time Access Workflow Lab

By Aventure Cloud.

> **Fictional, offline simulation.** Every user, host, credential, and
> resource here is invented. This lab simulates one idea inspired by
> identity-based infrastructure access (the problem space Teleport works
> in). It is **not** Teleport, does not use Teleport code or APIs, does not
> connect to any real system, and is **not production software**. Nothing
> is deployed.

## Recruiter summary

Nobody holds production access all day; they request it for a named reason, a second person approves, and the grant expires by itself. This lab simulates that just-in-time workflow with self-approval, missing reason, over-long duration, stale requests, and expired grants all refused.

Proof from a real local run: **20 tests pass**, the demo exits 0, and the
evaluation gate prints `EVALUATION GATE: PASS`. These are regression
checks on synthetic scenarios, not real-world performance or security
claims.

## How it works

1. `create_request` requires requester, resource, role, a real reason, and a duration under the cap; the request itself expires if nobody decides.
2. `approve`/`deny` require a named approver from the approver set who is not the requester, exactly once.
3. `use_grant` re-checks status, requester, resource, and grant expiry at use time; grants can be revoked early.

## Security gates tested (bypass / reject / absent)

- Self-approval denied; absent approver and non-approver denied.
- Missing or too-short reason rejected at request time.
- Duration above the cap (or zero/negative) rejected.
- Approving after the request window expires is refused and marks it expired.
- Double approval and approving a denied request refused.
- Expired, revoked, wrong-person, wrong-resource, and unknown grants denied at use time.

Every gate is tested three ways where it applies: the allowed path, a
rejected path, an absent/missing input path, and a bypass attempt (for
example tampering, casing tricks, self-approval, or a claimed approval
flag that the code deliberately ignores).

## How to run

Offline, Python standard library only, no network, no deployment:

```bash
python3 -m pytest -q                 # 20 tests
python3 scripts/demo.py              # end-to-end fictional scenario
python3 scripts/evaluation_gate.py   # prints EVALUATION GATE: PASS
```

Requires Python 3.11+ and pytest for the tests. The lab code itself has
zero third-party dependencies.

## Honest limits

- Simulation, not production: in-memory state only, no persistence, no
  network, no real cryptography, no real identity provider.
- Approvers are a static fictional set; no notifications, escalation, quorum, or identity proofing are simulated.
- A green test suite here proves the simulated rules behave as written;
  it does not prove any real deployment is secure.

## Built vs planned

| Item | Status |
| --- | --- |
| Simulated core logic with fail-closed gates | Built |
| 20 tests (allowed / reject / absent / bypass) | Built |
| Demo script and evaluation gate script | Built |
| Real Teleport / IdP / cloud integration | Planned, not built |
| Persistence, networking, production hardening | Planned, not built |
