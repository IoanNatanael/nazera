"""Non-content presentation only; never approval consumption/readback."""
import time
import execution_authority as authority
import project_mission_handoff as hand
import project_mission_handoff_http as bridge
import project_mission_handoff_schema as mh
import project_goal_preflight as goal


def present(server,session,session_current):
    try:
        b=getattr(server,hand._ATTR,None)
        p=getattr(server,bridge.READ_ATTR,None)
        if (type(b) is not hand.Binding or type(p) is not hand.ReadPermit
                or type(b.goal) is not goal.GoalBinding or p.goal is not b.goal
                or type(p.claim) is not mh.Claim or not session
                or session_current() is not True):
            return False
        ga=b.goal.approval
        if type(ga) is not goal.GoalApproval or ga.server is not server:return False
        s=ga.selection
        a=b.approval
        read,draft=ga.read,ga.draft
        def current():
            return (session_current() is True and not authority._STOP.is_set()
                    and not hasattr(server,'_adaptive_budget_preview_fixture')
                    and getattr(server,hand._ATTR,None) is b
                    and getattr(server,bridge.READ_ATTR,None) is p
                    and getattr(server,'_project_read_only_fixture',None) is read
                    and getattr(server,'_project_draft_fixture',None) is draft
                    and b.approval is a and b.goal.approval is ga and ga.selection is s)
        if not current():return False
        # _common is the existing metadata-only goal/current owner path.
        # _approval/_read_permit would recheck workspace/root: intentionally
        # do not invoke those content/IO paths for a presentation marker.
        store=hand._common(b)
        if (b.owner.approved_read() is not p or not hand._same(p,b.owner.observe_read(),hand.ReadPermit)
                or type(p.expires_ns) is not int or p.expires_ns<=time.monotonic_ns()
                or type(p.session) is not hand.Session or p.session.token!=session
                or (p.claim.project_id,p.claim.conversation_id,p.claim.saved_revision,p.claim.draft_sha256,p.claim.owner_generation)!=
                    (s.project_id,s.conversation_id,s.revision,s.draft_sha256,ga.generation)
                or not any(x is p.workspace_exclusion for x in ga.exclusions)
                or type(p.parent_identity) is not tuple or len(p.parent_identity)!=3
                or any(type(x) is not int for x in p.parent_identity)):
            return False
        mh.claim_fields(p.claim,read.pin)
        hand._session(b.owner,p.session)
        if a is not None:
            if (type(a) is not hand.Approval or a.goal is not b.goal
                    or b.owner.approved_handoff() is not a
                    or not hand._same(a,b.owner.observe_handoff(),hand.Approval)
                    or type(a.expires_ns) is not int or not time.monotonic_ns()<a.expires_ns<=time.monotonic_ns()+300_000_000_000
                    or type(a.session) is not hand.Session or a.session.token!=session
                    or type(a.limits) is not tuple or any(type(x) is not int for x in a.limits)
                    or a.limits!=(4,0,0,3,180)
                    or a.workspace_exclusion is not p.workspace_exclusion or a.parent_identity!=p.parent_identity
                    or hand._claim(b,a,store)!=p.claim):
                return False
            hand._session(b.owner,a.session)
        # Reobserve the exact same independent pointers and owner; no root,
        # selected content, ledger, anchor or file is inspected.
        return (current() and hand._common(b) is store
                and b.owner.approved_read() is p
                and hand._same(p,b.owner.observe_read(),hand.ReadPermit)
                and (a is None or (b.owner.approved_handoff() is a
                                   and hand._same(a,b.owner.observe_handoff(),hand.Approval)))
                and current())
    except Exception:
        return False
