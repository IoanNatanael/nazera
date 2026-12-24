# NZ293 OpenCode Stress Test & DAG Planner Specification

## 1. Executive Summary
This document specifies the design, architecture, validation, and test inventory for the **NZ293 DAG Planner & OpenCode Stress Test** (`tests/nz293_dag_planner.py` and `tests/test_nz280_q0_evidence_nz293.py`). The module provides a pure Python standard library deterministic DAG scheduling simulator designed to evaluate OpenCode robustness, type safety, constraint validation, and deterministic task scheduling without product or OS coupling.

## 2. API & Behavioral Specification
- **Function Signature**: `schedule_dag(tasks, workers=1, budget=0)`
- **Input**:
  - `tasks`: list of 0..128 exact-key dictionaries `{id, deps, duration, cost}`.
    - `id`: unique ASCII string matching `[A-Za-z0-9_-]{1,32}`.
    - `deps`: unique list of valid task IDs. No self-edges.
    - `duration`: integer from 1 to 1000.
    - `cost`: integer from 0 to 1,000,000.
  - `workers`: integer from 1 to 8.
  - `budget`: integer from 0 to 128,000,000.
- **Validation & Rejections (`ValueError`)**:
  - Malformed structures, non-list tasks, non-dict tasks.
  - Missing or extra dictionary keys (exact keys required: `id`, `deps`, `duration`, `cost`).
  - Invalid types, including booleans (`True`/`False` passed as int/workers/duration/cost).
  - Duplicate task IDs or duplicate dependency IDs within a task.
  - Self-references (`deps` containing task's own `id`).
  - Missing dependency references.
  - Cyclic dependencies (including disconnected cycles).
  - Sum of task costs exceeding `budget`.
  - Out-of-range counts or limits (tasks > 128, workers outside 1..8, budget outside bounds, duration > 1000, cost > 1,000,000).
- **Scheduling Algorithm**:
  - Computes longest remaining critical path (duration plus max successor path) for each task.
  - Simulates integer time monotonically:
    1. Releases all jobs finishing at current time $t$ before choosing ready tasks.
    2. Identifies ready tasks (dependencies fully completed, not yet in progress or completed).
    3. Sorts ready tasks by descending critical path length, then ascending ASCII `id`.
    4. Allocates lowest-numbered free worker (0-based) to ready tasks.
    5. Advances time to the next earliest finish when no more admissions can be made due to worker exhaustion or lack of ready tasks.
  - Never schedules a dependent task before all dependencies finish.
  - Preserves exact makespan, avoids unnecessary idle time when ready tasks and free workers are available.
  - Input remains unchanged (non-mutation guarantee).
  - Results are completely independent of input task or dependency order.
- **Output Structure**:
  - Dictionary: `{'jobs': sorted list of dictionaries id, worker, start, finish; order by start then worker then id, 'makespan': int, 'total_cost': int}`.
  - Empty graph returns `{'jobs': [], 'makespan': 0, 'total_cost': 0}`.

## 3. Test Inventory (`tests/test_nz280_q0_evidence_nz293.py`)
The test suite implements **18 DISTINCT substantive unittest methods**:
1. `test_01_empty_graph`: Empty graph handling.
2. `test_02_single_worker_chain`: Linear task chain on 1 worker.
3. `test_03_exact_diamond_multiworker`: Diamond graph on multi-worker setup.
4. `test_04_critical_path_priority`: Priority ordering based on critical path.
5. `test_05_tie_break_ascii_id`: Tie-breaking by ascending ASCII ID.
6. `test_06_same_time_completion_and_lowest_worker`: Worker allocation and same-time completion.
7. `test_07_budget_exact_and_over`: Budget boundary and over-budget rejection.
8. `test_08_cycle_including_disconnected`: Cycle and self-edge rejection.
9. `test_09_missing_and_duplicate_deps_and_ids`: Missing/duplicate deps and duplicate IDs.
10. `test_10_wrong_types_and_bools`: Strict type checking and boolean rejections.
11. `test_11_extra_fields_and_malformed`: Exact key check and malformed input rejection.
12. `test_12_limits`: Boundary constraints on task count, workers, duration, cost, budget.
13. `test_13_permuted_input_determinism`: Input permutation invariance.
14. `test_14_input_nonmutation`: Input immutability assertion.
15. `test_15_independent_schedule_invariants_generated_dag`: Precedence and invariant checks on generated DAGs.
16. `test_16_no_unnecessary_idle`: Idle prevention when workers are free and tasks ready.
17. `test_17_disconnected_components`: Independent disconnected components.
18. `test_18_max_tasks_boundary`: Scaling boundary test with 128 tasks.

## 4. Actual Limitations & Constraints
- Pure Python stdlib execution only (no external packages or network access).
- Integer-only time discretization.
- Worker count strictly bounded between 1 and 8.
- Maximum task count capped at 128 per schedule request.
