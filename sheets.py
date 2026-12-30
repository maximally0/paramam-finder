"""Workbook boundary. Only the named fields leave the import preview."""
import csv
import io
import re
import zipfile

import openpyxl
from openpyxl.styles import Font, PatternFill

FIELDS = {
    'name': ('companyname','company','businessname','clientname','partyname','customername','tradename','legalname','firmname','nameofparty','name'),
    'city': ('city','town','district'),
    'state': ('state','statename'),
    'gst': ('gstin','gstno','gstnumber','gst','gstinuin'),
    'website': ('website','websiteurl','companywebsite','url','domain'),
}
GST = re.compile(r'\b\d{2}[a-z]{5}\d{4}[a-z][a-z\d]Z[a-z\d]\b',re.I)

def clean(row):
    r={k:str(row.get(k) or '').strip()[:280] for k in FIELDS}
    for key in ('name','city','state'):
        m=GST.search(r[key])
        if m:
            r['gst']=m.group()
            r[key]=GST.sub('',r[key]).strip(' ,')
    if not r['name'] or len(r['name'])<2 or not any(c.isalpha() for c in r['name']):
        raise ValueError('Enter a business name. A GSTIN alone cannot identify a contact.')
    if any('@' in r[k] or re.search(r'\d{9}',r[k]) for k in ('name','city','state')):
        raise ValueError('Remove phone numbers and emails from the business name and location.')
    return r

def export(rows):
    book=openpyxl.Workbook()
    sheet=book.active
    sheet.title='Contacts'
    sheet.append(['Company name','City','State','GSTIN','Website','Status','Mobile candidate',
                  'Address','Email','Source','URL or place ID','Notes','Source checks','Maps listing','Listed phone','Other branches'])
    for row in rows:
        sheet.append([str(row.get(k) or '') for k in ('name','city','state','gst','website','status','mobile','address','email','source','link','note')]+[' | '.join(row.get('steps',[])),row.get('listing',''),row.get('listed_phone',''),row.get('other_phones','')])
    for i,row in enumerate(sheet,1):
        for cell in row:
            cell.data_type='s'
            if i==1:
                cell.font=Font(bold=True,color='FFFFFF')
                cell.fill=PatternFill('solid',fgColor='102039')
    sheet.freeze_panes='B2'
    sheet.auto_filter.ref=sheet.dimensions
    for k,w in zip('ABCDEFGHIJKLMNOP',[42,19,18,20,30,18,23,60,32,25,55,48,68,45,24,70]):
        sheet.column_dimensions[k].width=w
    b=io.BytesIO()
    book.save(b)
    return b.getvalue()
