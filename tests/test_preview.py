import io
import sqlite3
import tempfile
import time
import threading
import unittest
from unittest.mock import patch
from pathlib import Path

import openpyxl
from bs4 import BeautifulSoup
import importer
import finder
import jobs
import sheets

R=dict(name='Sample Textiles',city='Panchkula',state='Haryana',website='',gst='06ABCDF1234H1Z0')
N='9876543210'

def stalled(pipe,row):
    time.sleep(15)

def inspect(s):
    t=importer.matrices(s.encode(),False)['CSV']
    cfg=importer.infer(t)
    return cfg,importer.build(t,cfg)['rows']

class Sheets(unittest.TestCase):
    def test_banner_and_summary(self):
        cfg,r=inspect('Performance,,,\nRank,Party,GSTIN,City\n1,Sample Textiles,06ABCDF1234H1Z0,Panchkula\n\nSummary\nState,Tax\nIndia,99')
        self.assertEqual(r,[R])
        self.assertEqual((cfg['start'],cfg['end']),(3,3))

    def test_unnamed(self):
        c,r=inspect('06ABCDF1234H1Z0;Panchkula;Sample Textiles;9876543210\n03ABCDF1234H1Z0;Ludhiana;Example Pharma;9876543211')
        self.assertEqual(r[0],dict(R,provided=N))
        self.assertEqual(r[1]['state'],'Punjab')

    def test_typos(self):
        c,r=inspect('GSG No.,Custmer Nme,CTY,Stat\n06 ABCDF 1234H1Z0,Sample Textiles,Panchkula,Haryana')
        self.assertEqual(r,[R])

    def test_ambiguous(self):
        c,r=inspect('Buyer,Name,GSTIN\nExample Co,Fred,03ABCDF1234H1Z0')
        self.assertIn('name',c['uncertain'])

    def test_repeated_and_empty(self):
        c,r=inspect('Company Name,City\nExample Corp,Delhi\n\nTest Shop,Mumbai\nCompany Name,City\nTotal,4')
        self.assertEqual(len(r),2)

    def test_excel(self):
        data=sheets.export([dict(R,name='=2+2'),dict(R)])
        book=openpyxl.load_workbook(io.BytesIO(data))
        self.assertEqual(book.active['A2'].data_type,'s')
        self.assertEqual(importer.matrices(data,True)['Contacts'][2][3],R['gst'])

    def test_pasted_row(self):
        self.assertEqual(importer.paste('1\t06ABCDF1234H1Z0\tSample Textiles\tHaryana\tPanchkula\t₹1,000'),R)
        self.assertEqual(importer.paste('Panchkula,Sample Textiles,06ABCDF1234H1Z0,Haryana'),R)

    def test_private_id(self):
        with self.assertRaises(ValueError):sheets.clean(dict(name=R['gst']))
        self.assertEqual(sheets.clean(dict(name=R['gst']+' Sample Textiles'))['name'],R['name'])

class Providers(unittest.TestCase):
    def test_phone(self):
        self.assertEqual(finder.mobile('+91 98765 43210'),N)
        self.assertFalse(finder.mobile('011 2332 0000'))

    def test_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'test.sqlite'
            db=sqlite3.connect(path)
            db.execute('create table places(k,city,region,address,tel,site,id)')
            db.execute("insert into places values('sampletextiles','Panchkula','Haryana','Panchkula',?,'','fixture')",(N,))
            db.commit()
            db.close()
            with patch('finder.search',side_effect=AssertionError('Unexpected web request')):
                self.assertEqual(finder.lookup(dict(R,online=True),db=path)['mobile'],N)
                self.assertEqual(finder.lookup(dict(R,city='Kolkata'),db=path)['status'],'No match')

    def test_site_fallback(self):
        page=BeautifulSoup('<title>Sample Textiles</title><a href="tel:+919876543210">Call</a> Panchkula','html.parser')
        with patch('finder.page',return_value=('https://example.org/',page)),patch('finder.offline',return_value=(None,'no directory')):
            data=finder.lookup(dict(R,online=True,website='https://example.org/'))
            self.assertEqual(data['mobile'],N)

    def test_second_engine(self):
        sample=BeautifulSoup('<title>Sample Books</title>Phone +91 98765 43210','html.parser')
        with patch('finder.page',return_value=('https://example.org/',sample)),patch('finder.offline',return_value=(None,'none')),patch('finder.search',side_effect=[([],'HTTP 429'),([('Sample Books','https://example.org/','')],'OK')]) as engine:
            data=finder.lookup(dict(R,name='Sample Books',online=True))
            self.assertEqual(engine.call_count,2)
            self.assertEqual(data['mobile'],N)
            self.assertFalse(any(R['gst'] in str(x) for x in engine.call_args_list))

    def test_no_match_or_failure(self):
        for hits,result in [([], 'Retry'),([('Other', 'https://example.org','')],'No match')]:
            with patch('finder.search',return_value=(hits,'empty')),patch('finder.offline',return_value=(None,'none')):
                self.assertEqual(finder.lookup(dict(R,name='Test Books',online=True))['status'],result)

    def test_local_host(self):
        with self.assertRaises(ValueError):finder.fetch('https://127.0.0.1/')
        with self.assertRaises(ValueError):finder.checked('file:///etc/hosts')

    def test_worker_timeout(self):
        data=jobs.isolated(R,lambda _:None,threading.Event(),timeout=.35,target=stalled)
        self.assertEqual(data['status'],'Retry')
        self.assertIn('time limit',data['note'])

class QueueTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.path=Path(self.t.name)/'jobs.sqlite'
        self.q=jobs.Queue(self.path,delay=0)

    def tearDown(self):
        self.q.close()
        self.t.cleanup()

    def test_bulk_restart(self):
        self.q.work=lambda r,step,cancel:dict(status='No match')
        items=[dict(R,name='Sample Trading '+str(i)) for i in range(2000)]
        self.assertEqual(len(self.q.add(items+items,False)),2000)
        self.q.run()
        self.q.thread.join(20)
        self.assertFalse(self.q.busy)
        self.q.close()
        self.q=jobs.Queue(self.path)
        data=self.q.snapshot()['rows']
        self.assertEqual(sum(x['status']=='No match' for x in data),2000)
        self.assertEqual(openpyxl.load_workbook(io.BytesIO(sheets.export(data)),read_only=True).active.max_row,2001)

    def test_recover(self):
        self.q.add([R],False)
        with self.q.db:self.q.db.execute("update jobs set status='Searching'")
        self.q.close()
        self.q=jobs.Queue(self.path)
        self.assertEqual(self.q.snapshot()['rows'][0]['status'],'Queued')

    def test_pause(self):
        def work(row,step,cancel):
            cancel.wait(2)
            return dict(status='Retry')
        self.q.work=work
        self.q.add([R],True)
        self.q.run()
        time.sleep(.08)
        self.q.action('pause',[])
        self.q.thread.join(1)
        self.assertFalse(self.q.busy)
        self.assertEqual(self.q.snapshot()['rows'][0]['status'],'Queued')

    def test_browser(self):
        self.q.work=lambda *args:dict(status='Retry',steps=['Yahoo · HTTP 429'])
        ids=self.q.add([R,dict(R,name='Second Ltd')],True)
        self.q.run()
        self.q.thread.join(3)
        self.assertIn('blocked',self.q.message)
        self.assertEqual(self.q.snapshot()['rows'][1]['status'],'Queued')
        self.q.manual(ids[0],N,'https://example.org',True)
        self.q.thread.join(3)
        self.q.action('approve',ids[:1])
        self.assertEqual(self.q.snapshot()['rows'][0]['status'],'Accepted')

    def test_local_gst_reuse(self):
        first=self.q.add([dict(R,provided=N)],False)
        self.q.run()
        self.q.thread.join(3)
        self.q.action('approve',first)
        self.q.add([dict(R,city='')],True)
        self.q.work=lambda *args:dict(status='Retry')
        self.q.run()
        self.q.thread.join(3)
        last=self.q.snapshot()['rows'][-1]
        self.assertEqual(last['source'],'Accepted contact')
        self.assertEqual(last['mobile'],N)

    def test_circuit_break(self):
        self.q.work=lambda *args:dict(status='Retry')
        self.q.add([dict(R,name='Sample Trading '+str(i)) for i in range(4)],True)
        self.q.run()
        self.q.thread.join(3)
        self.assertEqual(self.q.snapshot()['rows'][-1]['status'],'Queued')

