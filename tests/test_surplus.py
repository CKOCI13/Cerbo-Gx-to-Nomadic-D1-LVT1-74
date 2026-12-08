"""Tests for this version's additions (upgraded LVT1: 2/0 cable, 200 A breaker, two 250 A
alternators):

  * automatic = surplus: boost only the spare 12 V power, so a little solar doesn't drain the
    12 V chassis batteries in an on/off loop (seen on the van on 2026-12-08: the D1 boosted
    about 275 W while the solar gave about 100 W, and stopped and started again);
  * the 12 V cable limit (lv_current_max) enforced on every limit and on the D1's own readings;
  * the [automatic] thresholds read from config.ini and checked.
"""

import os
import tempfile
import unittest
from unittest import mock

from support import driver, nc, load_config

OFF, BUCK, BOOST = nc.DIRECTION_OFF, nc.DIRECTION_BUCK, nc.DIRECTION_BOOST


def run(automatic, seconds, engine=False, solar=0.0, load=2.0, lv=12.9, hv=51.2, phase=180.0,
        dt=0.05):
    """Controller against the pretend D1 on a pretend clock. Returns (sim, controller, samples)
    with samples of (seconds, 12 V volts, 12 V amps from the D1, sent direction, sent limit)."""
    cfg = load_config()
    cfg['control']['automatic'] = automatic
    c = driver.Controller(cfg, os.path.join(tempfile.mkdtemp(), 's.json'))
    sim = driver.SimulatedD1(engine=engine, solar=solar, load=load)
    sim.lv, sim.hv, sim.PHASE = lv, hv, phase
    clock = [sim._start]

    class Telemetry:
        def fresh(self, can_id):
            return nc.decode_electric(sim._frame(nc.ID_ELECTRIC, clock[0]))
    c.telemetry = Telemetry()
    samples = []
    with mock.patch.object(driver.time, 'monotonic', lambda: clock[0]):
        while clock[0] < sim._start + seconds:
            clock[0] += dt
            frame = c.frame()
            if frame is not None:
                sim.ctrl, sim.ctrl_time = nc.decode_ctrl(frame), clock[0]
            sim.step(clock[0])
            snap = c.snapshot()
            samples.append((clock[0] - sim._start, sim.lv, sim.lv_i, snap['sent_direction'],
                            snap['sent_current_limit']))
    return sim, c, samples


def changes(samples):
    return sum(1 for a, b in zip(samples, samples[1:]) if a[3] != b[3])


class ParkedWithLittleSunTest(unittest.TestCase):
    """About 10 A of solar, 2 A of 12 V loads: roughly 100 W spare, like the van on 2026-12-08."""

    @classmethod
    def setUpClass(cls):
        cls.surplus = run('surplus', 2400, solar=10.0)[2]
        cls.limited = run('limited', 2400, solar=10.0)[2]

    def test_the_old_rules_loop_and_drag_the_12_volt_side_down(self):
        # What the D1's own rules do (and automatic = limited, which follows them)
        # (the pretend D1 then sits at its 12.3 V floor; the real one was seen stopping and
        # starting): either way the 12 V side is dragged down while the sun shines
        late = [s[1] for s in self.limited if s[0] > 1200]
        self.assertLess(min(late), 12.6)
        self.assertLess(sum(late) / len(late), 12.9)
        self.assertTrue(any(s[2] < -100 for s in self.limited))   # boosting far more than the sun

    def test_surplus_boosts_once_the_chassis_batteries_are_charged(self):
        first = next(i for i, s in enumerate(self.surplus) if s[3] == BOOST)
        self.assertGreaterEqual(self.surplus[first][1], 13.9)      # solar filled them first

    def test_surplus_never_drags_the_12_volt_side_down(self):
        first = next(i for i, s in enumerate(self.surplus) if s[3] == BOOST)
        self.assertGreater(min(s[1] for s in self.surplus[first:]), 13.3)

    def test_surplus_moves_about_the_spare_power_and_no_more(self):
        late = [s for s in self.surplus if s[0] > 1800]
        mean_12v = -sum(s[2] for s in late) / len(late)
        self.assertGreater(mean_12v, 3)     # it does move the spare
        self.assertLess(mean_12v, 13)       # about the 8 A spare, not the 140 A the old rules pull

    def test_surplus_does_not_start_and_stop_over_and_over(self):
        self.assertLessEqual(changes(self.surplus), 3)


class DrivingTest(unittest.TestCase):
    """Engine off/on every 6 minutes; the alternator holds 14.2 V with up to 150 A. The pretend
    48 V battery starts low (46 V) so it keeps taking current."""

    @classmethod
    def setUpClass(cls):
        cls.sim, cls.c, cls.samples = run('surplus', 1500, engine=True, solar=0.0, load=15.0, hv=46.0,
                                          phase=360.0)

    def test_it_ramps_up_to_the_full_limit_with_the_alternator(self):
        self.assertEqual(max(s[4] or 0 for s in self.samples if s[3] == BOOST), 33)

    def test_the_12_volt_cable_stays_under_180_amps(self):
        self.assertLessEqual(max(abs(s[2]) for s in self.samples), 180)

    def test_it_bucks_when_the_engine_is_off_and_the_12_volt_side_drops(self):
        self.assertIn(BUCK, {s[3] for s in self.samples})

    def test_the_12_volt_side_never_drops_far(self):
        self.assertGreater(min(s[1] for s in self.samples), 12.2)

    def test_driving_is_recognised(self):
        sim, c, _ = run('surplus', 340, engine=True, solar=0.0, load=15.0, hv=46.0)
        # engine on from 180 s to 360 s
        self.assertTrue(c.auto.driving)
        self.assertIn('driving', c.snapshot()['auto_reason'])


class CableLimitTest(unittest.TestCase):
    def readings(self, lv, lv_current, hv=53.0, hv_current=0):
        return {'lv_voltage': lv, 'hv_voltage': hv, 'lv_current': lv_current,
                'hv_current': hv_current, 'temperature': 30}

    def test_over_the_cable_limit_switches_off(self):
        a = driver.AutoLogic(lv_current_max=175)
        t = 100.0
        while a.direction != BOOST:
            a.decide(self.readings(14.0, 0), t)
            t += 0.1
        for _ in range(15):                       # 1.5 s over: not yet
            a.decide(self.readings(13.8, -190), t)
            t += 0.1
        self.assertEqual(a.direction, BOOST)
        for _ in range(10):
            a.decide(self.readings(13.8, -190), t)
            t += 0.1
            if a.direction == OFF:
                break
        self.assertEqual(a.direction, OFF)
        self.assertIn('cable limit', a.reason)
        for _ in range(100):                      # and boost is paused
            a.decide(self.readings(14.0, 0), t)
            t += 0.1
        self.assertEqual(a.direction, OFF)

    def test_limits_over_the_cable_are_refused(self):
        for key, value in (('buck_current_limit_max', '179'), ('boost_current_limit_max', '34'),
                           ('lv_current_max', '201')):
            cfg = load_config()
            cfg['control'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                driver.Controller(cfg, os.path.join(tempfile.mkdtemp(), 's.json'))

    def test_buck_never_above_the_d1s_178_amps(self):
        cfg = load_config()
        cfg['control']['lv_current_max'] = '200'
        cfg['control']['buck_current_limit_max'] = '179'
        with self.assertRaises(ValueError):
            driver.Controller(cfg, os.path.join(tempfile.mkdtemp(), 's.json'))

    def test_boost_limit_for_the_cable(self):
        self.assertEqual(driver.boost_limit_for_cable(180), 33)
        self.assertEqual(driver.boost_limit_for_cable(175), 32)
        self.assertEqual(driver.boost_limit_for_cable(120), 21)

    def test_the_shipped_config_is_for_upgraded_wiring(self):
        c = load_config()['control']
        self.assertEqual(c.get('automatic'), 'surplus')
        self.assertEqual(c.getfloat('lv_current_max'), 180)


class ThresholdsTest(unittest.TestCase):
    def test_thresholds_come_from_config(self):
        cfg = load_config()
        cfg['automatic']['boost_from'] = '13.8'
        cfg['automatic']['surplus_target'] = '13.5'
        cfg['control']['automatic'] = 'surplus'
        c = driver.Controller(cfg, os.path.join(tempfile.mkdtemp(), 's.json'))
        self.assertEqual((c.auto.boost_from, c.auto.surplus_target), (13.8, 13.5))

    def test_thresholds_that_would_fight_are_refused(self):
        bad = [{'buck_below': '13.6'}, {'boost_stop_below': '12.6'}, {'buck_target': '13.5'},
               {'boost_from': '13.0'}, {'surplus_target': '14.1'}, {'surplus_stop_below': '12.4'},
               {'surplus_target_driving': '13.7'}, {'surplus_ramp_up': '0'},
               {'surplus_ramp_down': '0.1'}, {'confirm': '0'}]
        for change in bad:
            with self.subTest(change=change), self.assertRaises(ValueError):
                driver.SurplusLogic(change)


if __name__ == '__main__':
    unittest.main()
