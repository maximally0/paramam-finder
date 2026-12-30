import unittest
import threading
from unittest.mock import patch
import jobs,maps_source

row=dict(name='Example Textiles Private Limited',city='Panchkula',state='Haryana',maps=True,online=False)
hit=dict(title='Example Textiles',phone='+91 98765 43210',address='Panchkula, Haryana')

class MapsTests(unittest.TestCase):
    def test_city_and_identity(self):
        self.assertIsNone(maps_source.choose(row,[dict(hit,title='Other Textiles')]))
        other=maps_source.choose(row,[dict(hit,address='Delhi')])
        self.assertFalse(other['local'])
        self.assertEqual(other['mobile'],'9876543210')
    def test_other_phone(self):
        result=maps_source.choose(row,[dict(hit,phone='011 2332 0000')])
        self.assertFalse(result['mobile'])
        self.assertTrue(result['listed_phone'])
    def test_conflicting_numbers(self):
        result=maps_source.choose(row,[hit,dict(hit,phone='+91 98765 43211')])
        self.assertEqual(result['status'],'Review')
        self.assertIn('43211',result['other_phones'])
    @patch('maps_source.browser_ready',return_value=True)
    def test_primary_and_browser(self,ready):
        with patch('maps_source.search',side_effect=[([], '',0),([hit],'',0)]) as fake,patch('finder.lookup') as offline:
            r=jobs.perform(row,lambda _:None,threading.Event())
            self.assertEqual(r['mobile'],'9876543210')
            self.assertEqual(r['source'],'Google Maps')
            self.assertTrue(fake.call_args.kwargs['detailed'])
            offline.assert_not_called()
    def test_verification(self):
        with patch('maps_source.search',return_value=([], 'captcha',0)) as fake:
            r=jobs.perform(row,lambda _:None,threading.Event())
            self.assertEqual(r['status'],'Retry')
            self.assertEqual(fake.call_count,1)

class QueuePacing(unittest.TestCase):
    def test_bulk_and_restart(self):
        from pathlib import Path
        import tempfile,time
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'test.db'
            q=jobs.Queue(path,lambda *a:dict(status='No match'))
            ids=q.add([dict(row,name='Demo Firm '+str(i)) for i in range(2000)],False,True)
            self.assertEqual(len(ids),2000)
            q.run()
            for _ in range(80):
                if q.snapshot(q.revision)['waiting']:break
                time.sleep(.02)
            self.assertGreater(q.snapshot()['waiting'],55)
            q.close()
            q=jobs.Queue(path,lambda *a:dict(status='No match'))
            q.set_rate(30)
            q.run()
            time.sleep(.1)
            snap=q.snapshot()
            q.close()
            self.assertGreater(snap['waiting'],25)
            self.assertEqual(sum(x['status']=='Queued' for x in snap['rows']),1999)

    def test_reject_unbounded_rate(self):
        q=jobs.Queue(':memory:')
        with self.assertRaises(ValueError):q.set_rate(0)
        q.close()
