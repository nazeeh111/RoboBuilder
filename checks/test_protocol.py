import copy
import unittest

from forge.evidence import SPLIT, dataset, records, morphology, REF, split
from forge.evaluate import ARMS, compare_policies, execute, menus, predictions, totals, quantile
from forge.io import STUDY, read
from forge.judge import check_binding
from forge.policy import acquisition, diagnose, fit, load_model, probability, train
from forge.videos import load_signals


class Protocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev, cls.missing = dataset("development")
        cls.video = load_signals("development", cls.dev)
        cls.model = load_model()
        cls.menus, _ = menus(cls.dev)

    def test_exact_rope_build(self):
        v = read(STUDY / "rope-verdict.json")["verdict"]
        row = records()["rope-l1-sonnet"]
        path = REF / row["path"]
        self.assertTrue(check_binding(v, path, "rope", 1, row["id"])["passed"])
        with self.assertRaises(ValueError):
            check_binding(v, path, "rope", 1)
        with self.assertRaises(ValueError):
            check_binding(v, path, "rope", 2, row["id"])
        with self.assertRaises(ValueError):
            check_binding(dict(v, nudges=v["nudges"][:1]), path, "rope", 1, row["id"])
        self.assertEqual(row["rules"]["max_chains"], None)
        self.assertEqual(row["chains"], 3)

    def test_split_before_learning(self):
        self.assertEqual(len(self.dev) + len(self.missing), 46)
        self.assertFalse(set(SPLIT["development"]) & set(SPLIT["reserved"]))
        for key in ("all", "all_in_one", "round1", "calibration"):
            with self.assertRaises(ValueError):
                split(key)
        rows = copy.deepcopy(self.dev)
        rows[0]["bench"] = "seesaw"
        with self.assertRaises(ValueError):
            fit(rows, self.video)
        with self.assertRaises(ValueError):
            fit(self.dev + [self.dev[-1]], self.video)
        fitted = train()
        for a, b in zip(fitted["fit"]["weights"], self.model["fit"]["weights"], strict=True):
            self.assertAlmostEqual(a, b, places=8)

    def test_duplicate_clip_and_digest(self):
        for field in ("sim_sha256", "real_sha256", "design_sha256", "id"):
            index = read(STUDY / "development.json")
            eligible = [r for r in index["cases"] if "crossed" in r]
            eligible[0][field] = eligible[1][field]
            with self.assertRaises(ValueError):
                dataset("development", index)
        d = read(REF / self.dev[0]["path"])
        modified = copy.deepcopy(d)
        modified["motor_program"] = []
        for item in modified["parts"]:
            item["name"] += "_v2"
            item["pos_mm"][0] += 8
        self.assertEqual(morphology(d), morphology(modified))

    def test_preflight_cannot_use_field_label(self):
        for row in self.dev:
            after = dict(row, crossed=not row["crossed"], mode="tip", real_sha256=None)
            self.assertEqual(probability(self.model, row), probability(self.model, after))
        with self.assertRaises(ValueError):
            probability(self.model, dict(self.dev[0], sim_pass=False))
        menu = self.menus[("rope", 1)]
        for arm in ARMS:
            cold = execute(arm, menu, self.video, self.model, 11)
            altered = [dict(r, crossed=True, mode="cross") for r in menu]
            hot = execute(arm, altered, self.video, self.model, 11)
            self.assertEqual(cold["tries"][0], hot["tries"][0])
            self.assertLessEqual(cold["slots"], 2)

    def test_decisions_and_abstention(self):
        self.assertEqual(acquisition(0.06)["action"], "revise")
        self.assertEqual(acquisition(0.48)["action"], "measure")
        self.assertEqual(acquisition(0.90)["action"], "correct")
        self.assertNotEqual(acquisition(0.46, sensitivity=0.50)["action"], "measure")
        self.assertNotEqual(acquisition(0.46, measurement_cost=2)["action"], "measure")
        r = next(row for row in self.dev if row["id"] == "rope-l1-sonnet")
        signal = self.video[r["id"]]
        with self.assertRaises(ValueError):
            diagnose(self.model, [(r, signal), (r, signal)])
        with self.assertRaises(ValueError):
            diagnose(self.model, [(r, dict(signal, pair="other"))])
        self.assertEqual(diagnose(self.model, [(r, signal)])["action"], "measure")
        empty = totals([{"success": False, "experiments": 0, "waste": 0, "requests": 1, "cost": 0.2}])
        self.assertEqual(empty["task_success"], 0)
        self.assertIsNone(empty["false_pass_rate"])
        self.assertIsNone(empty["experiments_per_success"])

    def test_statistical_units(self):
        task = self.menus["rope", 1]
        outcomes = [execute(arm, task, self.video, self.model, 5) for arm in ARMS]
        result = compare_policies(outcomes)
        self.assertEqual(result["intervals"]["learned/task_success"]["total"], 1)
        with self.assertRaises(ValueError):
            compare_policies(outcomes + [dict(outcomes[0])])
        with self.assertRaises(ValueError):
            compare_policies(outcomes[1:])
        self.assertEqual(quantile([1, 2, 3], 0.5), 2)
        r = predictions(task, [], self.model)["summary"]["upstream"]
        self.assertEqual((r["n"], r["real_passes"], r["false_passes"]), (4, 1, 3))


if __name__ == "__main__":
    unittest.main()
