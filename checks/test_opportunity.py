"""Recompute the resource minimum by enumerating all second options in each world."""

import unittest

from checks.ledger import hardware_map
from checks.opportunity import CASES, options
from forge.io import STUDY, read


class Capacity(unittest.TestCase):
    def test_every_resource_target(self):
        frames, legal = hardware_map()
        data = read(STUDY / "agreement/opportunity.json")
        for key, (report, source) in CASES.items():
            starts = {
                f"{e['bench']}/{e['seed']}": e
                for e in read(STUDY / report)["episodes"]
                if e["arm"] == "upstream"
            }
            cheapest = {0: (0, 0)}
            for name, outcomes in read(STUDY / source).items():
                e = starts[name]
                first = e["tries"][0]
                self.assertEqual(set(outcomes), legal)
                slot = e["official_checks"].index(first) < 3
                first_hit = int(outcomes[first]["passed"])
                paths = {(first_hit, 1, 1)}
                if slot and not first_hit:
                    for k, r in outcomes.items():
                        if k != first:
                            paths.add((int(r["passed"]), 1 + int(frames[k] != frames[first]), 2))
                after = {}
                for score, (built, tests) in cheapest.items():
                    for hit, more, attempts in paths:
                        total = score + hit
                        candidate = (built + more, tests + attempts)
                        after[total] = min(after.get(total, candidate), candidate)
                cheapest = after
            bounds = data[key]["frontier"]
            self.assertEqual(sorted(cheapest), [b["successes"] for b in bounds])
            for b in bounds:
                score = b["successes"]
                built, tests = cheapest[score]
                self.assertEqual((built, tests), (b["replacements"] + len(starts), b["tries"]))
                self.assertEqual(built - score, b["wasted"])
                self.assertAlmostEqual(0.8 * built + 0.2 * tests, b["cost"])

    def test_slot_and_replacement(self):
        world = {"x": {"passed": False}, "y": {"passed": True}}
        hardware = {"x": 0, "y": 1}
        self.assertEqual(options(world, "x", hardware, 4)["outcome"], "no_slot")
        self.assertEqual(options(world, "x", hardware, 3)["outcome"], "replace")
        hardware["x"] = 1
        self.assertEqual(options(world, "x", hardware, 3)["outcome"], "retime")


if __name__ == "__main__":
    unittest.main()
