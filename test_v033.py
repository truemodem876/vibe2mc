import unittest
from lighting import color_at

class LightingDirectionTests(unittest.TestCase):
    def test_rainbow_moves_right(self):
        # A feature at x travels right by dx after dt, not left.
        x, dx, t = .25, .2, .37
        dt = dx*.66*2.5
        self.assertEqual(color_at(0,x,t),color_at(0,x+dx,t+dt))
        self.assertNotEqual(color_at(0,x,t),color_at(0,x-dx,t+dt))

    def test_wipe_left_to_right(self):
        old=color_at(3,.5,0); new=color_at(3,.5,.55)
        self.assertNotEqual(old,new)
        for f in (.25,.5,.75):
            self.assertEqual(color_at(3,0,.55*f),new)
            self.assertEqual(color_at(3,1,.55*f),old)
        self.assertEqual(color_at(3,.25,.55*.5),new)
        self.assertEqual(color_at(3,.75,.55*.5),old)
        mid=color_at(3,.5,.55*.5)
        self.assertNotIn(mid,(old,new))

    def test_wipe_no_jump_at_cycle_boundary(self):
        for n in range(1,13):
            for x in (0,.5,1):
                before=color_at(3,x,n*.55-1e-6)
                after=color_at(3,x,n*.55+1e-6)
                self.assertLessEqual(max(abs(a-b) for a,b in zip(before,after)),1)

    def test_wipe_other_end_starts_old(self):
        for x in (0,.1,.5,.9,1):
            self.assertEqual(color_at(3,x,0),color_at(3,.5,0))
