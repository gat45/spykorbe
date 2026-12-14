import subprocess
import unittest
from unittest.mock import patch
from spykorbe.body.capture_gate import capture_once, verify_script

GATE = b'status=0 cpu_min_max=1632MHz zones_valides=64 cpu=41700C npu=41100C gpu=41800C mem=6476MiB\nREFUS: etat non comparable\n'

class TestCapture(unittest.TestCase):
    def test_hash_refuses(self):
        with self.assertRaises(ValueError): verify_script(b'unreviewed')
    @patch('spykorbe.body.capture_gate.verify_script',side_effect=lambda x:x)
    def test_refusal_is_measurement(self,check):
        def runner(args,**kw):
            self.assertEqual(args,['adb','-s','serial','shell','-T','sh','-s'])
            self.assertEqual(kw['input'],b'test'); self.assertEqual(kw['timeout'],5)
            return subprocess.CompletedProcess(args,1,GATE,b'')
        sample,event=capture_once(b'test','serial','alias',5000,runner)
        self.assertTrue(event['ok']); self.assertFalse(sample['gate_reported_ok']); self.assertEqual(sample['values']['cpu_temp'],41.7)
        self.assertEqual(sample['observed_ms'],sample['capture']['end_ms']); self.assertNotIn('serial',str(sample))
    @patch('spykorbe.body.capture_gate.verify_script',side_effect=lambda x:x)
    def test_failures(self,check):
        for rc,stdout in [(0,GATE),(2,GATE),(1,b'invalid')]:
            sample,event=capture_once(b'test','serial','alias',5000,lambda args,**kw:subprocess.CompletedProcess(args,rc,stdout,b''))
            self.assertIsNone(sample); self.assertFalse(event['ok'])
        def timeout(*args,**kw): raise subprocess.TimeoutExpired('adb',5)
        sample,event=capture_once(b'test','serial','alias',5000,timeout)
        self.assertIsNone(sample); self.assertFalse(event['ok'])

if __name__=='__main__': unittest.main()
