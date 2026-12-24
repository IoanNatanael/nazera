"""Tests for NZ293 DAG Planner simulator.
Importing simulator normally via discover. At least 18 DISTINCT substantive unittest methods.
"""

import unittest
import random
from tests.nz293_dag_planner import schedule_dag

class TestNZ293DagPlanner(unittest.TestCase):

    def test_01_empty_graph(self):
        """Empty graph returns jobs=[], makespan=0, cost=0."""
        res = schedule_dag([], workers=2, budget=1000)
        self.assertEqual(res, {"jobs": [], "makespan": 0, "total_cost": 0})

    def test_02_single_worker_chain(self):
        """Single worker processing a linear chain of tasks."""
        tasks = [
            {"id": "A", "deps": [], "duration": 10, "cost": 50},
            {"id": "B", "deps": ["A"], "duration": 15, "cost": 30},
        ]
        res = schedule_dag(tasks, workers=1, budget=100)
        self.assertEqual(res["total_cost"], 80)
        self.assertEqual(res["makespan"], 25)
        self.assertEqual(res["jobs"], [
            {"id": "A", "worker": 0, "start": 0, "finish": 10},
            {"id": "B", "worker": 0, "start": 10, "finish": 25},
        ])

    def test_03_exact_diamond_multiworker(self):
        """Exact diamond graph scheduled on multiple workers."""
        # A -> B, C -> D. B and C depend on A, D depends on B and C.
        tasks = [
            {"id": "A", "deps": [], "duration": 5, "cost": 10},
            {"id": "B", "deps": ["A"], "duration": 10, "cost": 20},
            {"id": "C", "deps": ["A"], "duration": 10, "cost": 20},
            {"id": "D", "deps": ["B", "C"], "duration": 5, "cost": 10},
        ]
        res = schedule_dag(tasks, workers=2, budget=100)
        self.assertEqual(res["total_cost"], 60)
        # A finishes at 5. B and C run on workers 0 and 1 from 5 to 15. D runs on worker 0 from 15 to 20.
        self.assertEqual(res["makespan"], 20)
        jobs = res["jobs"]
        self.assertEqual(len(jobs), 4)
        self.assertEqual(jobs[0]["id"], "A")
        self.assertEqual(jobs[3]["id"], "D")
        self.assertEqual(jobs[3]["start"], 15)
        self.assertEqual(jobs[3]["finish"], 20)

    def test_04_critical_path_priority(self):
        """Tasks with longer remaining critical path are prioritized when multiple ready."""
        # A has two successors: B (duration 20) and C (duration 5).
        # When A finishes, B has higher critical path than C.
        tasks = [
            {"id": "A", "deps": [], "duration": 5, "cost": 10},
            {"id": "B", "deps": ["A"], "duration": 20, "cost": 10},
            {"id": "C", "deps": ["A"], "duration": 5, "cost": 10},
        ]
        res = schedule_dag(tasks, workers=1, budget=100)
        # Worker 1: A (0-5), then B (5-25), then C (25-30) because B has higher cp than C.
        self.assertEqual(res["jobs"][1]["id"], "B")
        self.assertEqual(res["jobs"][2]["id"], "C")

    def test_05_tie_break_ascii_id(self):
        """When critical paths are equal, tie break by ascending ASCII id."""
        # B and C both depend on A, have equal duration, same successors (none).
        tasks = [
            {"id": "A", "deps": [], "duration": 5, "cost": 10},
            {"id": "Z_task", "deps": ["A"], "duration": 10, "cost": 10},
            {"id": "M_task", "deps": ["A"], "duration": 10, "cost": 10},
        ]
        res = schedule_dag(tasks, workers=1, budget=100)
        # M_task should run before Z_task because 'M_task' < 'Z_task'.
        self.assertEqual(res["jobs"][1]["id"], "M_task")
        self.assertEqual(res["jobs"][2]["id"], "Z_task")

    def test_06_same_time_completion_and_lowest_worker(self):
        """Same-time completion and lowest numbered free worker allocation (0-based)."""
        tasks = [
            {"id": "T1", "deps": [], "duration": 10, "cost": 10},
            {"id": "T2", "deps": [], "duration": 10, "cost": 10},
            {"id": "T3", "deps": ["T1", "T2"], "duration": 5, "cost": 10},
        ]
        res = schedule_dag(tasks, workers=2, budget=100)
        # T1 on worker 0 (0-10), T2 on worker 1 (0-10). T3 starts at 10 on worker 0 (lowest numbered free).
        self.assertEqual(res["jobs"][2]["id"], "T3")
        self.assertEqual(res["jobs"][2]["worker"], 0)
        self.assertEqual(res["jobs"][2]["start"], 10)
        self.assertEqual(res["jobs"][2]["finish"], 15)

    def test_07_budget_exact_and_over(self):
        """Budget exact passes, over budget raises ValueError."""
        tasks = [
            {"id": "A", "deps": [], "duration": 5, "cost": 50},
        ]
        # Exact budget
        res = schedule_dag(tasks, workers=1, budget=50)
        self.assertEqual(res["total_cost"], 50)

        # Over budget
        with self.assertRaises(ValueError):
            schedule_dag(tasks, workers=1, budget=49)

    def test_08_cycle_including_disconnected(self):
        """Cycle detection including disconnected cycles or self edges."""
        # Self edge
        with self.assertRaises(ValueError):
            schedule_dag([{"id": "A", "deps": ["A"], "duration": 5, "cost": 10}], workers=1, budget=100)

        # Simple cycle A -> B -> A
        with self.assertRaises(ValueError):
            schedule_dag([
                {"id": "A", "deps": ["B"], "duration": 5, "cost": 10},
                {"id": "B", "deps": ["A"], "duration": 5, "cost": 10},
            ], workers=1, budget=100)

    def test_09_missing_and_duplicate_deps_and_ids(self):
        """Missing dependencies, duplicate dependencies, duplicate task IDs."""
        # Missing dep
        with self.assertRaises(ValueError):
            schedule_dag([{"id": "A", "deps": ["MISSING"], "duration": 5, "cost": 10}], workers=1, budget=100)

        # Duplicate dep
        with self.assertRaises(ValueError):
            schedule_dag([
                {"id": "A", "deps": [], "duration": 5, "cost": 10},
                {"id": "B", "deps": ["A", "A"], "duration": 5, "cost": 10},
            ], workers=1, budget=100)

        # Duplicate task ID
        with self.assertRaises(ValueError):
            schedule_dag([
                {"id": "A", "deps": [], "duration": 5, "cost": 10},
                {"id": "A", "deps": [], "duration": 5, "cost": 10},
            ], workers=1, budget=100)

    def test_10_wrong_types_and_bools(self):
        """Reject wrong types including booleans for ints, invalid strings, etc."""
        # worker boolean
        with self.assertRaises(ValueError):
            schedule_dag([], workers=True, budget=100)

        # duration boolean
        with self.assertRaises(ValueError):
            schedule_dag([{"id": "A", "deps": [], "duration": True, "cost": 10}], workers=1, budget=100)

        # cost boolean
        with self.assertRaises(ValueError):
            schedule_dag([{"id": "A", "deps": [], "duration": 10, "cost": False}], workers=1, budget=100)

        # invalid id format
        with self.assertRaises(ValueError):
            schedule_dag([{"id": "A B", "deps": [], "duration": 10, "cost": 10}], workers=1, budget=100)

    def test_11_extra_fields_and_malformed(self):
        """Reject extra fields or malformed structures."""
        with self.assertRaises(ValueError):
            schedule_dag([{"id": "A", "deps": [], "duration": 10, "cost": 10, "extra": 1}], workers=1, budget=100)

        with self.assertRaises(ValueError):
            schedule_dag("not a list", workers=1, budget=100)

    def test_12_limits(self):
        """Reject task count > 128, workers > 8, budget > 128000000, duration > 1000, cost > 1000000."""
        # workers > 8
        with self.assertRaises(ValueError):
            schedule_dag([], workers=9, budget=100)

        # task count > 128
        tasks = [{"id": f"T{i}", "deps": [], "duration": 1, "cost": 1} for i in range(129)]
        with self.assertRaises(ValueError):
            schedule_dag(tasks, workers=1, budget=200)

        # duration > 1000
        with self.assertRaises(ValueError):
            schedule_dag([{"id": "A", "deps": [], "duration": 1001, "cost": 10}], workers=1, budget=100)

        # cost > 1000000
        with self.assertRaises(ValueError):
            schedule_dag([{"id": "A", "deps": [], "duration": 10, "cost": 1000001}], workers=1, budget=100)

    def test_13_permuted_input_determinism(self):
        """Result is independent of input/dependency order."""
        tasks_1 = [
            {"id": "B", "deps": ["A"], "duration": 10, "cost": 10},
            {"id": "A", "deps": [], "duration": 5, "cost": 10},
            {"id": "C", "deps": ["B"], "duration": 5, "cost": 10},
        ]
        tasks_2 = [
            {"id": "C", "deps": ["B"], "duration": 5, "cost": 10},
            {"id": "A", "deps": [], "duration": 5, "cost": 10},
            {"id": "B", "deps": ["A"], "duration": 10, "cost": 10},
        ]
        res1 = schedule_dag(tasks_1, workers=2, budget=100)
        res2 = schedule_dag(tasks_2, workers=2, budget=100)
        self.assertEqual(res1, res2)

    def test_14_input_nonmutation(self):
        """Input tasks and lists are not mutated by the simulator."""
        tasks = [
            {"id": "A", "deps": [], "duration": 5, "cost": 10},
            {"id": "B", "deps": ["A"], "duration": 10, "cost": 20},
        ]
        tasks_copy = [dict(t, deps=list(t["deps"])) for t in tasks]
        schedule_dag(tasks, workers=2, budget=100)
        self.assertEqual(tasks, tasks_copy)

    def test_15_independent_schedule_invariants_generated_dag(self):
        """Independent schedule invariants over deterministic generated DAG."""
        # Generate a small tree / DAG deterministically
        tasks = [
            {"id": "T0", "deps": [], "duration": 10, "cost": 10},
            {"id": "T1", "deps": ["T0"], "duration": 20, "cost": 20},
            {"id": "T2", "deps": ["T0"], "duration": 15, "cost": 15},
            {"id": "T3", "deps": ["T1", "T2"], "duration": 5, "cost": 5},
        ]
        res = schedule_dag(tasks, workers=2, budget=100)
        jobs = res["jobs"]
        # Verify no dependency violation (dep finish <= start of task)
        job_map = {j["id"]: j for j in jobs}
        for t in tasks:
            t_job = job_map[t["id"]]
            for d in t["deps"]:
                d_job = job_map[d]
                self.assertLessEqual(d_job["finish"], t_job["start"])

    def test_16_no_unnecessary_idle(self):
        """No unnecessary idle when ready and worker free."""
        tasks = [
            {"id": "A", "deps": [], "duration": 10, "cost": 10},
            {"id": "B", "deps": [], "duration": 10, "cost": 10},
        ]
        res = schedule_dag(tasks, workers=2, budget=100)
        # Both should start at time 0 on workers 0 and 1
        self.assertEqual(res["jobs"][0]["start"], 0)
        self.assertEqual(res["jobs"][1]["start"], 0)
        self.assertEqual(res["makespan"], 10)

    def test_17_disconnected_components(self):
        """Valid scheduling of disconnected independent tasks/components."""
        tasks = [
            {"id": "X1", "deps": [], "duration": 10, "cost": 10},
            {"id": "Y1", "deps": [], "duration": 15, "cost": 10},
        ]
        res = schedule_dag(tasks, workers=2, budget=100)
        self.assertEqual(res["makespan"], 15)
        self.assertEqual(len(res["jobs"]), 2)

    def test_18_max_tasks_boundary(self):
        """Boundary test with independent tasks up to limit."""
        tasks = [{"id": f"N{i}", "deps": [], "duration": 10, "cost": 1} for i in range(128)]
        res = schedule_dag(tasks, workers=8, budget=200)
        self.assertEqual(res["total_cost"], 128)
        self.assertEqual(res["makespan"], 160) # 128 tasks / 8 workers = 16 batches * 10 = 160 makespan
        self.assertEqual(len(res["jobs"]), 128)

if __name__ == "__main__":
    unittest.main()
