"""Read-only data acquisition for Diagnostic Live. No Qt widgets or operational decisions."""

def collect_frame(backend, perspective, filters, show_all=False):
    obs = backend.observability
    if perspective == "neural":
        graph = obs.build_neural_graph(show_all=show_all, mission_filter=filters.mission_id,
                                       agent_filter=filters.agent, query=filters.query)
        return {"graph": graph, "agents": backend.agent_status_snapshot()}
    all_rows = backend.store.list_missions(include_local_chat=True)
    missions = [m for m in all_rows if m.get("source") not in ("ui:local_chat", "chat_ui")]
    health = obs.build_system_health(missions=missions)
    incidents = obs.detect_incidents(missions=missions)
    graph = {"health": health, "incidents": [i for i in incidents if filters.matches(i)],
             "open_incidents": [i for i in incidents if i.get("status") == "OPEN"],
             "health_summary": {"healthy": sum(h["status"] == "HEALTHY" for h in health),
                                "attention": sum(h["status"] in ("DEGRADED", "UNAVAILABLE", "STALE") for h in health)}}
    frame = {"graph": graph, "agents": backend.agent_status_snapshot(missions=missions)}
    if perspective == "stream":
        frame["snapshot"] = backend.diagnostic_snapshot(include_live_preview=True, missions=missions)
        if hasattr(backend, 'coordinator_answers'):
            frame['answers'] = backend.coordinator_answers()
        frame["events"] = obs.collect_events(limit=120, group_repetitive=True, mission_rows=all_rows)
    elif perspective == "timeline":
        frame["spans"] = obs.build_timeline_spans(agent_filter=filters.agent, mission_filter=filters.mission_id)
    elif perspective == "messages":
        frame["events"] = obs.collect_events(limit=250, mission_rows=all_rows)
        frame["communications"] = obs.build_communications(filters=filters)
    return frame
