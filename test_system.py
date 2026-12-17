import os
import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
import app
from core import aggregate,update,recommend,equal,exercise
from models import EXAMPLES,diagnose


class MathTests(unittest.TestCase):
    def test_weighted(self):
        p=aggregate([[.6,.3,.1],[.4,.4,.2],[.5,.3,.2]],[.5,.3,.2])
        for a,b in zip(p,[.52,.33,.15]):
            self.assertAlmostEqual(a,b)

    def test_order(self):
        for seq,expected in [('000111',93.9),('111000',51.2),('010101',84.4)]:
            m=[100]
            for bit in seq:
                m=update(m,target=0) if bit=='1' else update(m,[1])
            self.assertAlmostEqual(m[0],expected)

    def test_history(self):
        m=update(update([80,90,100],[.5,.5,0]),[0,.5,.5])
        self.assertEqual(m,[72,72.9,90])
        self.assertAlmostEqual(update(update(m,target=1),[0,1,0])[1],69.16)
        self.assertEqual(recommend(m,[[.5,.5,0],[0,.5,.5]],10,.5)["counts"],[3,5,2])

    def test_edges(self):
        self.assertEqual(recommend([60,80,90],[[.4,.3,.3]],10,.5)["counts"],[5,3,2])
        self.assertEqual(recommend([100,100],[],3,.5)["counts"],[2,1])
        self.assertEqual(recommend([100,100],[[0,1]],4,1)["counts"],[0,4])
        self.assertEqual(recommend([50,100],[],4,0)["counts"],[4,0])
        for n in range(1,21):
            for alpha in [0,.1,.5,1]:
                self.assertEqual(sum(recommend([95,80],[[.8,.2]],n,alpha)["counts"]),n)

    def test_reject(self):
        for values in [[0,0],[-1,2],[float("nan"),1]]:
            with self.assertRaises(ValueError):
                aggregate([values],[1])
        for x in ['1/0','1e100','1+2','']:
            with self.assertRaises(ValueError):
                equal(x,"0")
        self.assertTrue(equal("0.25","1/4"))

    def test_generation(self):
        stems=set()
        for i in range(1,101):
            for k in range(6):
                item=exercise(k,i)
                self.assertNotIn(item["stem"],stems)
                stems.add(item["stem"])
                self.assertTrue(equal(item["key"],item["key"]))


class SystemTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(app,"DB",Path(tmp.name)/"test.db"))
        self.enterContext(patch.dict(os.environ,{},clear=True))
        app.init()
        self.s=app.api(dict(action="state",code="S1"))

    def post(self,action,**kw):
        self.s=app.api(dict(kw,action=action,code="S1",rev=self.s["rev"]))

    def test_workflow(self):
        self.post("analyze",**EXAMPLES[0])
        self.assertEqual(self.s["history"],[])
        self.post("confirm")
        self.assertEqual(self.s["scores"][:2],[94,86])
        self.post("generate",n=1,alpha=.5)
        self.assertEqual(self.s["preview"]["batch"],0)
        self.assertNotIn("key",self.s["queue"][0])
        self.post("solve",answer="15")
        self.assertEqual(self.s["scores"][:2],[94,93])
        self.assertEqual(self.s["queue"],[])
        self.post("generate",n=1)
        self.post("solve",answer="-100")
        self.assertEqual(self.s["preview"]["batch"],1)

    def test_profile_feedback_and_stale(self):
        self.post("feedback",ratings=[1,2,3],comment="测试")
        self.assertFalse(app.api(dict(code="S2",action="state"))["feedback"])
        with self.assertRaises(ValueError):
            app.api(dict(code="S1",action="generate",rev=0))

    def test_manual(self):
        self.post("analyze",stem="1+1",answer="3",key="2",work="猜")
        self.assertIsNone(self.s["draft"]["p"])
        self.post("confirm",p=[0,0,0,0,2,0],issue="算错")
        self.post("analyze",stem="1+1",answer="2",work="加法",key="2")
        self.post("confirm")
        self.assertEqual(self.s["scores"][4],80)

    def test_models(self):
        os.environ.update(EA_URL="https://example.invalid",EA_1_MODEL="a",EA_2_MODEL="b",EA_3_MODEL="c",EA_2_WEIGHT="3")
        def fake(req,timeout):
            m=json.loads(req.data)["model"]
            if m=="c":
                raise TimeoutError
            obj=dict(issue="错误",solution="解法",key="5",p=[int(m=="a"),int(m=="b"),0,0,0,0])
            return BytesIO(json.dumps(dict(choices=[dict(message=dict(content=json.dumps(obj)))])).encode())
        with patch("urllib.request.urlopen",fake):
            self.post("analyze",**EXAMPLES[0])
        self.assertEqual(self.s["draft"]["p"][:2],[.25,.75])
        self.assertEqual(self.s["draft"]["calls"][2]["status"],"网络出错或超时")

    def test_no_reference(self):
        with self.assertRaises(ValueError):
            diagnose(dict(stem="题",work="思路",answer="7",key=""))
