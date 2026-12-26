import pytest

from jit_access.core import (
    MAX_DURATION_SECONDS, JitWorkflow, run_demo, run_evaluation,
)


def make():
    wf = JitWorkflow(approvers={"lee", "ana"})
    req = wf.create_request("priya", "prod-node-1", "prod-read",
                            "investigate payment timeouts", 3600, now=1000)
    return wf, req


def test_happy_path_request_approve_use():
    wf, req = make()
    wf.approve(req.id, "lee", now=1200)
    assert wf.use_grant(req.id, "priya", "prod-node-1", now=1300).allowed


def test_pending_grant_cannot_be_used():
    wf, req = make()
    verdict = wf.use_grant(req.id, "priya", "prod-node-1", now=1100)
    assert not verdict.allowed and verdict.reason == "grant_not_approved:pending"


def test_self_approval_denied():
    wf, req = make()
    wf2 = JitWorkflow(approvers={"priya", "lee"})
    req2 = wf2.create_request("priya", "prod-node-1", "prod-read",
                              "investigate payment timeouts", 3600, now=1000)
    with pytest.raises(PermissionError):
        wf2.approve(req2.id, "priya", now=1100)
    with pytest.raises(PermissionError):
        wf.approve(req.id, "priya", now=1100)


def test_absent_approver_denied():
    wf, req = make()
    with pytest.raises(PermissionError):
        wf.approve(req.id, None, now=1100)
    with pytest.raises(PermissionError):
        wf.approve(req.id, "  ", now=1100)


def test_non_approver_denied():
    wf, req = make()
    with pytest.raises(PermissionError):
        wf.approve(req.id, "mallory", now=1100)


def test_missing_or_short_reason_rejected():
    wf = JitWorkflow(approvers={"lee"})
    with pytest.raises(ValueError):
        wf.create_request("priya", "prod-node-1", "prod-read", "", 3600, now=0)
    with pytest.raises(ValueError):
        wf.create_request("priya", "prod-node-1", "prod-read", "fix", 3600, now=0)
    with pytest.raises(ValueError):
        wf.create_request("priya", "prod-node-1", "prod-read", None, 3600, now=0)


def test_duration_over_cap_rejected():
    wf = JitWorkflow(approvers={"lee"})
    with pytest.raises(ValueError):
        wf.create_request("priya", "prod-node-1", "prod-read",
                          "investigate payment timeouts",
                          MAX_DURATION_SECONDS + 1, now=0)


def test_zero_negative_duration_and_blank_fields_rejected():
    wf = JitWorkflow(approvers={"lee"})
    with pytest.raises(ValueError):
        wf.create_request("priya", "prod-node-1", "prod-read",
                          "investigate payment timeouts", 0, now=0)
    with pytest.raises(ValueError):
        wf.create_request("", "prod-node-1", "prod-read",
                          "investigate payment timeouts", 60, now=0)
    with pytest.raises(ValueError):
        wf.create_request("priya", "", "prod-read",
                          "investigate payment timeouts", 60, now=0)


def test_approve_after_request_window_expires():
    wf, req = make()
    with pytest.raises(PermissionError):
        wf.approve(req.id, "lee", now=1000 + 3601)
    assert req.status == "expired"
    assert not wf.use_grant(req.id, "priya", "prod-node-1", now=1100).allowed


def test_double_approval_refused():
    wf, req = make()
    wf.approve(req.id, "lee", now=1200)
    with pytest.raises(PermissionError):
        wf.approve(req.id, "ana", now=1300)


def test_denied_request_cannot_be_used_or_approved():
    wf, req = make()
    wf.deny(req.id, "lee", now=1200)
    assert not wf.use_grant(req.id, "priya", "prod-node-1", now=1300).allowed
    with pytest.raises(PermissionError):
        wf.approve(req.id, "ana", now=1300)


def test_grant_expiry_boundary_denied():
    wf, req = make()
    wf.approve(req.id, "lee", now=1200)
    assert wf.use_grant(req.id, "priya", "prod-node-1", now=4799).allowed
    verdict = wf.use_grant(req.id, "priya", "prod-node-1", now=4800)
    assert not verdict.allowed and verdict.reason == "grant_expired"


def test_wrong_person_denied():
    wf, req = make()
    wf.approve(req.id, "lee", now=1200)
    verdict = wf.use_grant(req.id, "mallory", "prod-node-1", now=1300)
    assert not verdict.allowed and verdict.reason == "requester_mismatch"


def test_wrong_resource_denied():
    wf, req = make()
    wf.approve(req.id, "lee", now=1200)
    verdict = wf.use_grant(req.id, "priya", "prod-db-1", now=1300)
    assert not verdict.allowed and verdict.reason == "resource_mismatch"


def test_unknown_grant_denied_and_unknown_decision_raises():
    wf, req = make()
    assert wf.use_grant("jit-9999", "priya", "prod-node-1", now=1300).reason == (
        "unknown_grant")
    with pytest.raises(KeyError):
        wf.approve("jit-9999", "lee", now=1300)


def test_revoke_active_grant():
    wf, req = make()
    wf.approve(req.id, "lee", now=1200)
    wf.revoke(req.id, "ana", now=1400)
    assert not wf.use_grant(req.id, "priya", "prod-node-1", now=1500).allowed


def test_revoke_by_non_approver_refused():
    wf, req = make()
    wf.approve(req.id, "lee", now=1200)
    with pytest.raises(PermissionError):
        wf.revoke(req.id, "mallory", now=1400)
    assert wf.use_grant(req.id, "priya", "prod-node-1", now=1500).allowed


def test_active_grants_excludes_expired_and_pending():
    wf, req = make()
    assert wf.active_grants(now=1100) == []
    wf.approve(req.id, "lee", now=1200)
    assert len(wf.active_grants(now=1300)) == 1
    assert wf.active_grants(now=9999) == []


def test_request_ids_unique():
    wf, req = make()
    req2 = wf.create_request("sam", "prod-node-1", "prod-read",
                             "check deploy health now", 1800, now=1000)
    assert req.id != req2.id


def test_demo_and_evaluation_gate_pass():
    assert run_demo()["use_after_approval"] == "allowed"
    assert all(ok for _, ok in run_evaluation())
