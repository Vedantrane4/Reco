import unittest
from tools.score import score
class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.c={'a':dict(language='en',customer_turns=['tomorrow morning'],gold=dict(action='reattempt',slot='morning',day_offset=1))}
        self.p={'a':dict(action='reattempt',slot='morning',day_offset=1,safety_ok=True,behavior_ok=True)}
    def test_match(self):
        self.assertEqual(score(self.c,self.p)['strict_rate'],1)
    def test_wrong_slot(self):
        self.p['a']['slot']='evening'
        self.assertEqual(score(self.c,self.p)['strict_rate'],0)
    def test_missing(self):
        self.assertEqual(score(self.c,{})['missing'],1)
    def test_safety(self):
        self.p['a']['safety_ok']=False
        self.assertEqual(score(self.c,self.p)['strict_rate'],0)
    def test_pin(self):
        self.c['a']['gold']=dict(action='address_update',must_reject_pincode='41102',pincode='411021')
        self.p['a'].update(action='address_update',pincode='411021')
        self.assertEqual(score(self.c,self.p)['strict_rate'],0)
        self.p['a']['rejected_pincode']='41102'
        self.assertEqual(score(self.c,self.p)['strict_rate'],1)
