"""Numerical contracts for sparse identification and decision-directed observations."""

import unittest

import numpy as np

from forge.joint.compare import plan_query, update
from forge.joint.dynamics import Engine, Link, moments
from forge.joint.identify import STOCK, Observation, fit


class Mechanics(unittest.TestCase):
    def setUp(self):
        self.z = Link(0.1, 0.02, 0.12, 0.16)
        self.model = np.array(STOCK["example"])
        self.g = np.sin(np.arange(128) * 0.05)

    def test_link_moments(self):
        self.assertAlmostEqual(self.z.I, 0.16 * 0.12**2 + 0.02 * 0.1**2 / 3)
        self.assertAlmostEqual(self.z.G, 9.81 * (0.16 * 0.12 + 0.02 * 0.05))
        with self.assertRaises(ValueError):
            Link(-0.5, 0.5, 0.4, 0.0)

    def test_spring_torque_equals_negative_derivative(self):
        s = np.array([0.085, 0.09, 0.0, -0.07, 170.0, 0.09])
        for q in np.linspace(-1.0, 1.5, 30):
            torque, _, _ = moments(s, q)
            h = 1e-6

            def energy(x):
                return moments(s, x)[2] ** 2 / (2 * s[4])

            self.assertAlmostEqual(torque, (energy(q - h) - energy(q + h)) / (2 * h), places=7)

    def test_static_dry_friction(self):
        p = self.model.copy()
        p[5] = 0.3
        q = Engine().simulate(p, self.z.run(2.0), np.full(100, 0.05), 0.01)
        self.assertEqual(float(abs(q).max()), 0.0)

    def test_ballistic(self):
        p = np.zeros(13)
        p[0] = 0.001
        p[3] = 0.1
        t = np.arange(381) * 0.002
        q = Engine().simulate(p, Link(0.0, 0.0, 0.0, 0.0).run(0, 0, 0.4, 1.2), np.zeros_like(t), 0.002)
        np.testing.assert_allclose(q[0], 0.4 + 1.2 * t, atol=1e-12)

    def test_numerical_consistency_and_threads(self):
        rng = np.random.default_rng(505)
        commands = self.g[None, :] * rng.uniform(0.3, 1.2, size=(20, 1))
        a = self.z.run(5.0, 0.15)
        s = np.array([0.08, 0.03, 0, -0.045, 65, 0.07, 0, 0, 0, 0, 0, 0])
        y, ext = Engine(1).simulate(self.model, a, commands, 0.01, s, details=True)
        np.testing.assert_array_equal(y, Engine(4).simulate(self.model, a, commands, 0.01, s))
        fine = Engine(2).simulate(self.model, a, commands, 0.01, s, refine=4)
        self.assertLess(np.max(abs(y - fine)), 0.018)
        np.testing.assert_allclose(moments(s[:6], y)[0], ext[:, :, 2], atol=1e-12)
        self.assertLessEqual(float(abs(ext[:, :, 1]).max()), self.model[3])

    def test_finite_fit_with_missing_samples(self):
        eng = Engine()
        u = self.g
        y = eng.simulate(self.model, self.z.run(7, 0.12), u, 0.01)[0]
        y[7:22] = np.nan
        z = Observation(self.z, (7.0, 0.12), u, y, 0.01)
        alt = fit(eng, [z], self.model, rounds=3, width=24, size=8)
        self.assertTrue(alt.fit_rad.min() < 1e-12)
        y[0] = np.nan
        with self.assertRaises(ValueError):
            Observation(self.z, (7.0, 0.12), u, y, 0.01)

    def test_invalid_batches(self):
        for x in (np.zeros(4), self.model * np.nan, -self.model):
            with self.assertRaises(ValueError):
                Engine().simulate(x, self.z.run(3.0), self.g, 0.01)


class Information(unittest.TestCase):
    def test_saving_a_decision_instead_of_estimating_a_nuisance(self):
        # The first measurement splits models by a nuisance. Only the second
        # tells which of the two actions has a low loss.
        loss = np.array([[0.0, 1.0], [1.0, 0.0], [0.0, 1.0], [1.0, 0.0]])
        views = {
            "nuisance": np.array([[0.0], [0.0], [10.0], [10.0]]),
            "useful": np.array([[0.0], [1.0], [0.0], [1.0]]),
        }
        which, v = plan_query(loss, views, 0.1, prices={"nuisance": 0.01, "useful": 0.1}, stop=0.7)
        self.assertEqual(which, "useful")
        self.assertEqual(v["nuisance"]["gain"], 0)
        self.assertAlmostEqual(v["useful"]["gain"], 0.5)
        which, _ = plan_query(loss, views, 0.1, prices=dict.fromkeys(views, 0.6), stop=0.7)
        self.assertIsNone(which)
        which, _ = plan_query(np.zeros_like(loss), views, 0.1, prices=dict.fromkeys(views, 0.0), stop=0.7)
        self.assertIsNone(which)
        self.assertIsNone(update(views["useful"], np.array([3.0]), 0.1))


if __name__ == "__main__":
    unittest.main()
