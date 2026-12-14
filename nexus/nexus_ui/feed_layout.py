"""Pure presentation helpers; no orchestration or execution authority."""
def display_order(rows):
    # Live state cards are a summary, not new chat messages. Keep them ahead
    # of the chronological conversation so the newest actual message is last.
    return sorted(rows, key=lambda r: (0 if r.get("pinned") else 1,
                                      float(r.get("ts") or 0), str(r["key"])))


def row_signature(row, actions):
    return (row.get("headline", row.get("title", "")), row.get("message", ""),
            bool(row.get("issue")), row.get("badge"), row.get("role_kind"),
            row.get("mid"), row.get("agent"), row.get("stamp") if not row.get("pinned") else None,
            tuple(actions))


def reconcile_keys(current, wanted):
    """Produce valid index edits; retain items already in their correct relative position."""
    current = list(current)
    wanted = list(wanted)
    if len(set(wanted)) != len(wanted):
        raise ValueError("Duplicate feed keys")
    keep = set(wanted)
    edits = []
    for i in range(len(current) - 1, -1, -1):
        if current[i] not in keep:
            edits.append(("remove", i, current.pop(i)))
    for i, key in enumerate(wanted):
        if i < len(current) and current[i] == key:
            continue
        if key in current:
            j = current.index(key)
            edits.append(("remove", j, current.pop(j)))
        current.insert(i, key)
        edits.append(("insert", i, key))
    return edits


def scroll_delta(angle_y, pixel_y=0):
    """One wheel detent is 44 logical pixels, never a row or a page."""
    if pixel_y:
        return int(pixel_y)
    return round(float(angle_y) * 44 / 120)

def history_identity(row):
    import hashlib
    import json
    key = str(row.get("key") or "")
    if key.startswith("brain:"):
        # Conversation serials change after reload. Match content and role.
        parts = ["brain", row.get("role_kind"), row.get("mid"), row.get("message")]
    else:
        parts = [key, row.get("mid")]
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, default=str).encode()).hexdigest()

def visible_history(row, cutoff, hidden):
    # Never suppress current state cards or unresolved live alerts.
    if row.get("pinned") or str(row.get("key", "")).startswith(("mission:", "report:", "tab:")):
        return True
    ts = float(row.get("ts") or 0)
    return ts > max(float(cutoff or 0), float(hidden.get(history_identity(row), 0)))
