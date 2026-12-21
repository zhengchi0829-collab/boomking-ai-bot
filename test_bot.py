import random
import unittest
from bot import Lab,PROFILES,theory,process

class Tests(unittest.TestCase):
    def setUp(self):
        self.lab=Lab(rng=random.Random(42))
    def test_theory(self):
        for name in PROFILES:
            self.assertAlmostEqual(theory(name)[0],.96)
        self.assertLess(theory("平穩樣本")[1],theory("波動樣本")[1])
        self.assertLess(theory("波動樣本")[1],theory("高波動樣本")[1])
    def test_isolation(self):
        self.lab.dispatch(1,"profile:2")
        self.assertEqual(self.lab.profile(1),"高波動樣本")
        self.assertEqual(self.lab.profile(2),"平穩樣本")
        self.lab.dispatch(1,"/sim100")
        self.assertIn("100 局",self.lab.stats(1))
        self.assertIn("尚無",self.lab.stats(2))
    def test_reset(self):
        self.lab.dispatch(1,"/sim100")
        self.lab.dispatch(1,"reset:no")
        self.assertIn("100 局",self.lab.stats(1))
        self.lab.dispatch(1,"reset:yes")
        self.assertIn("尚無",self.lab.stats(1))
    def test_updates(self):
        sent=[]
        send=lambda method,payload: sent.append((method,payload))
        update={"update_id":1,"message":{"chat":{"id":1,"type":"private"},"from":{"id":1},"text":"/sim100"}}
        process(update,self.lab,{2},send)
        self.assertFalse(sent)
        process(update,self.lab,{1},send)
        process(update,self.lab,{1},send)
        self.assertEqual(len(sent),1)
        self.assertIn("100 局",self.lab.stats(1))
    def test_retry(self):
        update={"update_id":3,"message":{"chat":{"id":1,"type":"private"},"from":{"id":1},"text":"/sim100"}}
        pending={}
        def fail(*args): raise RuntimeError()
        with self.assertRaises(RuntimeError):
            process(update,self.lab,{1},fail,pending)
        process(update,self.lab,{1},lambda *args: None,pending)
        self.assertIn("100 局",self.lab.stats(1))
    def test_callback(self):
        sent=[]
        update={"update_id":4,"callback_query":{"id":"a","data":"profile:1","from":{"id":1},"message":{"chat":{"id":1,"type":"private"}}}}
        process(update,self.lab,{1},lambda m,p: sent.append(m))
        self.assertEqual(sent,["answerCallbackQuery","sendMessage"])
        self.assertEqual(self.lab.profile(1),"波動樣本")
if __name__=="__main__": unittest.main()
