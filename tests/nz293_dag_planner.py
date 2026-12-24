"""NZ293 DAG Planner: Independent pure Python stdlib deterministic DAG scheduling simulator.
Never invoked by product.
"""

import copy
import re

def schedule_dag(tasks, workers=1, budget=0):
    """Schedule tasks on workers with budget constraint.

    Task input: list of 0..128 exact-key dicts {id, deps, duration, cost}.
    Returns: {'jobs': sorted list of dictionaries id, worker, start, finish; order by start then worker then id, 'makespan': int, 'total_cost': int}
    """
    # 1. Validate inputs strictly
    if not isinstance(tasks, list):
        raise ValueError("tasks must be a list")
    if not (0 <= len(tasks) <= 128):
        raise ValueError("task count must be between 0 and 128")
    if not isinstance(workers, int) or isinstance(workers, bool) or not (1 <= workers <= 8):
        raise ValueError("workers must be integer between 1 and 8")
    if not isinstance(budget, int) or isinstance(budget, bool) or not (0 <= budget <= 128_000_000):
        raise ValueError("budget must be integer between 0 and 128_000_000")

    seen_ids = set()
    parsed_tasks = {}

    for t in tasks:
        if not isinstance(t, dict):
            raise ValueError("task must be a dict")
        # Check exact keys: id, deps, duration, cost (and no extra fields)
        if set(t.keys()) != {"id", "deps", "duration", "cost"}:
            raise ValueError("task must have exact keys id, deps, duration, cost")

        tid = t["id"]
        # id: unique ASCII [A-Za-z0-9_-]{1,32}
        if not isinstance(tid, str) or isinstance(tid, bool):
            raise ValueError("task id must be string")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", tid):
            raise ValueError("invalid task id format or length")
        if tid in seen_ids:
            raise ValueError(f"duplicate task id: {tid}")
        seen_ids.add(tid)

        deps = t["deps"]
        if not isinstance(deps, list):
            raise ValueError("deps must be a list")
        # deps unique list of valid ids
        seen_deps = set()
        for d in deps:
            if not isinstance(d, str) or isinstance(d, bool):
                raise ValueError("dependency id must be string")
            if d in seen_deps:
                raise ValueError(f"duplicate dependency id in task {tid}: {d}")
            seen_deps.add(d)
            if d == tid:
                raise ValueError(f"self edge not allowed for task {tid}")

        duration = t["duration"]
        if not isinstance(duration, int) or isinstance(duration, bool) or not (1 <= duration <= 1000):
            raise ValueError("duration must be int between 1 and 1000")

        cost = t["cost"]
        if not isinstance(cost, int) or isinstance(cost, bool) or not (0 <= cost <= 1_000_000):
            raise ValueError("cost must be int between 0 and 1000000")

        parsed_tasks[tid] = {
            "id": tid,
            "deps": list(deps),
            "duration": duration,
            "cost": cost
        }

    # Check missing deps
    for tid, t in parsed_tasks.items():
        for d in t["deps"]:
            if d not in parsed_tasks:
                raise ValueError(f"missing dependency {d} for task {tid}")

    # Check sum costs > budget
    total_cost = sum(t["cost"] for t in parsed_tasks.values())
    if total_cost > budget:
        raise ValueError(f"total cost {total_cost} exceeds budget {budget}")

    # Check cycles (topological sort check / DFS)
    visited = {} # 0: unvisited, 1: visiting, 2: visited
    for tid in parsed_tasks:
        visited[tid] = 0

    def dfs(tid):
        visited[tid] = 1
        for d in sorted(parsed_tasks[tid]["deps"]):
            if visited[d] == 1:
                raise ValueError(f"cycle detected involving {tid} and {d}")
            if visited[d] == 0:
                dfs(d)
        visited[tid] = 2

    for tid in sorted(parsed_tasks.keys()):
        if visited[tid] == 0:
            dfs(tid)

    if not parsed_tasks:
        return {"jobs": [], "makespan": 0, "total_cost": 0}

    # 2. Compute longest remaining critical path
    successors = {tid: [] for tid in parsed_tasks}
    predecessors = {tid: set(parsed_tasks[tid]["deps"]) for tid in parsed_tasks}
    for tid, t in parsed_tasks.items():
        for d in t["deps"]:
            successors[d].append(tid)

    cp = {}
    def get_cp(tid):
        if tid in cp:
            return cp[tid]
        succs = successors[tid]
        if not succs:
            val = parsed_tasks[tid]["duration"]
        else:
            max_succ_cp = max(get_cp(s) for s in succs)
            val = parsed_tasks[tid]["duration"] + max_succ_cp
        cp[tid] = val
        return val

    for tid in parsed_tasks:
        get_cp(tid)

    # 3. Simulate integer time
    completed = set()
    in_progress = {} # worker_id -> (job_id, start_time, finish_time)
    jobs_records = []

    current_time = 0

    while len(completed) < len(parsed_tasks):
        # 1. Release all jobs finishing at time t before choosing ready tasks
        finished_at_current = []
        for w, (jid, start, finish) in list(in_progress.items()):
            if finish <= current_time:
                finished_at_current.append((w, jid, start, finish))

        finished_at_current.sort(key=lambda x: (x[3], x[0], x[1]))

        for w, jid, start, finish in finished_at_current:
            completed.add(jid)
            jobs_records.append({
                "id": jid,
                "worker": w,
                "start": start,
                "finish": finish
            })
            del in_progress[w]

        # 2. Find ready tasks
        ready = []
        for tid in parsed_tasks:
            if tid not in completed and tid not in [job_info[0] for job_info in in_progress.values()]:
                if all(d in completed for d in predecessors[tid]):
                    ready.append(tid)

        # 3. Allocate lowest numbered free worker (0-based) to ready tasks chosen by descending critical path then ASCII id
        free_workers = [w for w in range(workers) if w not in in_progress]
        free_workers.sort()

        if ready and free_workers:
            ready.sort(key=lambda tid: (-cp[tid], tid))
            while ready and free_workers:
                tid = ready.pop(0)
                w = free_workers.pop(0)
                start = current_time
                duration = parsed_tasks[tid]["duration"]
                finish = start + duration
                in_progress[w] = (tid, start, finish)
        else:
            # Advance to next earliest finish when no more admissions
            if in_progress:
                next_finish = min(info[2] for info in in_progress.values())
                if next_finish > current_time:
                    current_time = next_finish
                    continue
            if not in_progress and not ready:
                break
            current_time += 1

    makespan = max((j["finish"] for j in jobs_records), default=0)
    # order by start then worker then id
    jobs_records.sort(key=lambda x: (x["start"], x["worker"], x["id"]))

    return {
        "jobs": jobs_records,
        "makespan": makespan,
        "total_cost": total_cost
    }
