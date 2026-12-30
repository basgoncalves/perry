"""Gesture logic driven with synthetic hands (no camera, no MediaPipe)."""
import unittest
from perry.handmouse import Gestures, View, ring_look


def hand(cx=0.5, cy=0.5, index_ext=1.0, pinch=1.0, fist=False):
    """21 landmarks of an upright open hand around (cx, cy); palm size 0.2.
    index_ext: index tip distance from its knuckle in palm units.
    pinch: thumb tip ↔ index tip distance in palm units."""
    P = 0.2
    lm = [(cx, cy + 0.1)] * 21
    lm = list(lm)
    lm[0] = (cx, cy + 0.1)                 # wrist
    lm[9] = (cx, cy - 0.1)                 # middle knuckle → palm = 0.2
    lm[5] = (cx - 0.04, cy - 0.09)         # index knuckle (cursor anchor)
    lm[17] = (cx + 0.06, cy - 0.06)
    if fist:
        for t in (8, 12, 16, 20):
            lm[t] = (cx, cy + 0.05)
        lm[4] = (cx - 0.05, cy)
        return lm
    lm[8] = (lm[5][0], lm[5][1] - index_ext * P)      # index tip straight up
    lm[6] = (lm[5][0], lm[5][1] - 0.4 * P)
    lm[12] = (cx, cy - 0.1 - P)
    lm[16] = (cx + 0.03, cy - 0.1 - 0.9 * P)
    lm[20] = (cx + 0.06, cy - 0.06 - 0.7 * P)
    lm[4] = (lm[8][0] - pinch * P, lm[8][1])           # thumb tip
    return lm


def kinds(evs):
    return [e[0] for e in evs if e[0] != "move"]


class GestureTests(unittest.TestCase):
    def setUp(self):
        self.g = Gestures(1920, 1080)

    def test_cursor_follows_and_is_mirrored(self):
        a = [e for e in self.g.feed(hand(0.3, 0.5), 0.0) if e[0] == "move"][0]
        for i in range(30):
            b = [e for e in self.g.feed(hand(0.7, 0.5), 0.05 * (i + 1)) if e[0] == "move"][0]
        self.assertLess(b[1], a[1], "hand moving right in the camera image moves the cursor left of a mirror")

    def test_index_tap_clicks_and_two_taps_double_click(self):
        g, t = self.g, 0.0
        g.feed(hand(), t)
        self.assertEqual(kinds(g.feed(hand(index_ext=0.3), t + 0.10)), [])
        self.assertEqual(kinds(g.feed(hand(index_ext=1.0), t + 0.25)), ["click"])
        g.feed(hand(index_ext=0.3), t + 0.40)
        self.assertEqual(kinds(g.feed(hand(index_ext=1.0), t + 0.55)), ["double"])

    def test_slow_bend_is_not_a_click(self):
        g = self.g
        g.feed(hand(), 0.0)
        g.feed(hand(index_ext=0.3), 0.1)
        self.assertEqual(kinds(g.feed(hand(index_ext=1.0), 1.5)), [])

    def test_cursor_holds_still_during_a_tap(self):
        g = self.g
        g.feed(hand(0.5, 0.5), 0.0)
        evs = g.feed(hand(0.52, 0.5, index_ext=0.3), 0.1)
        self.assertFalse(any(e[0] == "move" for e in evs))

    def test_pinch_holds_the_button_and_drags(self):
        g = self.g
        g.feed(hand(), 0.0)
        self.assertEqual(kinds(g.feed(hand(pinch=0.1), 0.1)), ["down"])
        evs = g.feed(hand(0.6, 0.5, pinch=0.1), 0.2)
        self.assertEqual(kinds(evs), [])
        self.assertTrue(any(e[0] == "move" for e in evs), "cursor keeps following while holding")
        self.assertEqual(kinds(g.feed(hand(0.6, 0.5, pinch=0.35), 0.3)), [], "hysteresis: half-open still holds")
        self.assertEqual(kinds(g.feed(hand(0.6, 0.5, pinch=0.8), 0.4)), ["up"])

    def test_pinch_is_not_also_a_click(self):
        g = self.g
        g.feed(hand(), 0.0)
        g.feed(hand(index_ext=0.3, pinch=0.1), 0.1)
        self.assertNotIn("click", kinds(g.feed(hand(pinch=1.0), 0.2)))

    def test_losing_the_hand_releases_a_hold(self):
        g = self.g
        g.feed(hand(), 0.0)
        g.feed(hand(pinch=0.1), 0.1)
        self.assertEqual(kinds(g.lost()), ["up"])

    def test_fist_pauses_and_resumes(self):
        g = self.g
        g.feed(hand(), 0.0)
        g.feed(hand(fist=True), 0.1)
        self.assertEqual(g.feed(hand(fist=True), 0.8), [("pause", True)])
        self.assertEqual(g.feed(hand(), 0.9), [], "paused: no cursor moves")
        g.feed(hand(fist=True), 1.0)
        self.assertEqual(g.feed(hand(fist=True), 1.7), [("pause", False)])

    def test_ring_shows_what_the_hand_is_doing(self):
        far = ring_look(View(state="tracking", pinch=1.0), 5.0)
        near = ring_look(View(state="tracking", pinch=0.35), 5.0)
        self.assertGreater(far[1], near[1], "the ring closes as the fingers do")
        self.assertNotEqual(ring_look(View(state="holding"), 5.0)[0], far[0])
        self.assertIn("hand", ring_look(View(state="lost"), 5.0)[2])
        v = View(state="tracking", note="click", note_until=6.0)
        self.assertEqual(ring_look(v, 5.0)[2], "click")
        self.assertEqual(ring_look(v, 7.0)[2], "")


if __name__ == "__main__":
    unittest.main()
