"""Presentation-only positive marker; no selected read or projection."""
import execution_authority as authority
import project_goal_preflight_http as bridge


def present(server, session, session_current):
    try:
        binding = getattr(server, "_project_goal_preflight_fixture", None)
        read = getattr(server, "_project_read_only_fixture", None)
        draft = getattr(server, "_project_draft_fixture", None)
        if (type(binding) is not bridge.GoalBinding or not session or read is None or draft is None
                or session_current() is not True):
            return False
        pinned = bridge.capture(binding)

        def current():
            return (session_current() is True and not authority._STOP.is_set()
                    and not hasattr(server, "_adaptive_budget_preview_fixture")
                    and getattr(server, "_project_goal_preflight_fixture", None) is binding
                    and getattr(server, "_project_read_only_fixture", None) is read
                    and getattr(server, "_project_draft_fixture", None) is draft)

        return current() and bridge._current(binding, read, draft, server, pinned, current) is read.store and current()
    except Exception:
        return False
