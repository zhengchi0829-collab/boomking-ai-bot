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


class ScanTests(unittest.TestCase):
    def test_pair(self):
        import os,scan
        from unittest.mock import patch
        with patch.dict(os.environ,TG_WEBHOOK_SECRET='mock'):
            value='Bearer '+scan.key(123)
            self.assertEqual(scan.allowed_user(value,{123}),123)
            self.assertIsNone(scan.allowed_user(value,{124}))
            self.assertIsNone(scan.allowed_user('wrong',{123}))
    def test_scans(self):
        import scan
        lab=Lab()
        d=dict(room='750',today='345.89%',month='96.06%',amount='54,704.00',total='43,603,091.20',turns=['12','58','82'],grid={'501':'75.04%'})
        self.assertIn('+249.83',scan.report(lab.db,1,d,'A'))
        self.assertFalse(scan.report(lab.db,1,d,'A',True))
        self.assertNotIn('345.89',lab.dispatch(1,'/history 501')[0])
        self.assertNotIn('345.89',lab.dispatch(2,'/history 750')[0])
        self.assertIn('345.89',lab.dispatch(1,'/trend 750')[0])
        lab.dispatch(1,'/forget')
        self.assertIn('尚無',lab.dispatch(1,'/history')[0])
if __name__=="__main__": unittest.main()
