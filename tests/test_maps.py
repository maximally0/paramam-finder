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
    def test_primary_and_browser(self):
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
