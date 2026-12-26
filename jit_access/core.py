"""Just-in-time access workflow simulation. By Aventure Cloud.

Fictional, offline, stdlib only. Access exists only as an approved,
expiring grant; every other state denies at use time.
"""
from dataclasses import dataclass

MAX_DURATION_SECONDS = 4 * 3600
REQUEST_WINDOW_SECONDS = 3600
MIN_REASON_LENGTH = 10


@dataclass
class AccessRequest:
    id: str
    requester: str
    resource: str
    role: str
    reason: str
    duration_seconds: int
    created_at: int
    request_expires_at: int
    status: str = "pending"
    approver: str | None = None
    decided_at: int | None = None
    grant_expires_at: int | None = None


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


class JitWorkflow:
    def __init__(self, approvers, max_duration=MAX_DURATION_SECONDS,
                 request_window=REQUEST_WINDOW_SECONDS):
        self.approvers = {a for a in (approvers or []) if a}
        self.max_duration = max_duration
        self.request_window = request_window
        self._requests = {}
        self._counter = 0

    def create_request(self, requester, resource, role, reason,
                       duration_seconds, now) -> AccessRequest:
        if not requester or not str(requester).strip():
            raise ValueError("requester is required")
        if not resource or not str(resource).strip():
            raise ValueError("resource is required")
        if not role or not str(role).strip():
            raise ValueError("role is required")
        if not reason or len(str(reason).strip()) < MIN_REASON_LENGTH:
            raise ValueError("a clear reason is required")
        if duration_seconds <= 0:
            raise ValueError("duration must be positive")
        if duration_seconds > self.max_duration:
            raise ValueError("duration exceeds the just-in-time cap")
        self._counter += 1
        req = AccessRequest(
            id=f"jit-{self._counter:04d}",
            requester=str(requester).strip(), resource=str(resource).strip(),
            role=str(role).strip(), reason=str(reason).strip(),
            duration_seconds=duration_seconds, created_at=now,
            request_expires_at=now + self.request_window,
        )
        self._requests[req.id] = req
        return req

    def _decide(self, request_id, approver, now, approve: bool) -> AccessRequest:
        req = self._requests.get(request_id)
        if req is None:
            raise KeyError(f"unknown request: {request_id!r}")
        if not approver or not str(approver).strip():
            raise PermissionError("approver is required")
        if approver == req.requester:
            raise PermissionError("self-approval is not allowed")
        if approver not in self.approvers:
            raise PermissionError("approver is not in the approver set")
        if req.status != "pending":
            raise PermissionError(f"request already decided: {req.status}")
        if now > req.request_expires_at:
            req.status = "expired"
            raise PermissionError("request window expired before decision")
        req.approver = approver
        req.decided_at = now
        if approve:
            req.status = "approved"
            req.grant_expires_at = now + req.duration_seconds
        else:
            req.status = "denied"
        return req

    def approve(self, request_id, approver, now) -> AccessRequest:
        return self._decide(request_id, approver, now, approve=True)

    def deny(self, request_id, approver, now) -> AccessRequest:
        return self._decide(request_id, approver, now, approve=False)

    def revoke(self, request_id, by, now) -> AccessRequest:
        req = self._requests.get(request_id)
        if req is None:
            raise KeyError(f"unknown request: {request_id!r}")
        if by not in self.approvers:
            raise PermissionError("only an approver can revoke a grant")
        if req.status != "approved":
            raise PermissionError(f"no active grant to revoke: {req.status}")
        req.status = "revoked"
        return req

    def use_grant(self, request_id, requester, resource, now) -> Decision:
        req = self._requests.get(request_id)
        if req is None:
            return Decision(False, "unknown_grant")
        if req.status != "approved":
            return Decision(False, f"grant_not_approved:{req.status}")
        if requester != req.requester:
            return Decision(False, "requester_mismatch")
        if resource != req.resource:
            return Decision(False, "resource_mismatch")
        if now >= req.grant_expires_at:
            return Decision(False, "grant_expired")
        return Decision(True, "allowed")

    def active_grants(self, now) -> list:
        return [r for r in self._requests.values()
                if r.status == "approved" and now < r.grant_expires_at]


def _sample():
    wf = JitWorkflow(approvers={"lee", "ana"})
    req = wf.create_request("priya", "prod-node-1", "prod-read",
                            "investigate payment timeouts", 3600, now=1000)
    return wf, req


def run_demo() -> dict:
    wf, req = _sample()
    before = wf.use_grant(req.id, "priya", "prod-node-1", now=1100).reason
    wf.approve(req.id, "lee", now=1200)
    return {
        "request_id": req.id,
        "use_before_approval": before,
        "use_after_approval": wf.use_grant(req.id, "priya", "prod-node-1", now=1300).reason,
        "use_after_grant_expiry": wf.use_grant(req.id, "priya", "prod-node-1", now=9999).reason,
        "active_grants_at_1300": len(wf.active_grants(now=1300)),
    }


def run_evaluation() -> list:
    wf, req = _sample()
    checks = [("pending grant cannot be used",
               not wf.use_grant(req.id, "priya", "prod-node-1", now=1100).allowed)]
    try:
        wf.approve(req.id, "priya", now=1100)
        checks.append(("self-approval denied", False))
    except PermissionError:
        checks.append(("self-approval denied", True))
    wf.approve(req.id, "lee", now=1200)
    checks += [
        ("approved grant usable", wf.use_grant(req.id, "priya", "prod-node-1", now=1300).allowed),
        ("expired grant denied", not wf.use_grant(req.id, "priya", "prod-node-1", now=9999).allowed),
        ("wrong person denied", not wf.use_grant(req.id, "mallory", "prod-node-1", now=1300).allowed),
        ("unknown grant denied", not wf.use_grant("jit-9999", "priya", "prod-node-1", now=1300).allowed),
    ]
    return checks
