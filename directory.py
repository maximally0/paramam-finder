"""Build the optional India index. Only the build environment needs DuckDB."""
import json
import sqlite3
from pathlib import Path
import sys
import duckdb
from finder import key,region
from importer import STATE_NAMES

CODES='JK HP PB CH UR HR DL RJ UP BR SK AR NL MN MZ TR ML AS WB JH OR CG MP GJ DD DN MH AP KA GA LD KL TN PY AN TS AP LA'.split()
REGIONS=dict(zip(CODES,STATE_NAMES,strict=True))
REGIONS.update(UT='Uttarakhand',UK='Uttarakhand',OD='Odisha',CT='Chhattisgarh',TG='Telangana')

def build(files,output):
    db=sqlite3.connect(output)
    db.executescript("""PRAGMA journal_mode=off;PRAGMA synchronous=off; PRAGMA cache_size=-85000;
    CREATE TABLE IF NOT EXISTS places(k TEXT,city TEXT,region TEXT,address TEXT,tel TEXT,site TEXT,id TEXT);
    CREATE TABLE IF NOT EXISTS cities(k TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS imports(filename TEXT PRIMARY KEY);
    """)
    for file in files:
        if db.execute('SELECT 1 FROM imports WHERE filename=?',(file,)).fetchone():continue
        con=duckdb.connect(config={'threads':3,'memory_limit':'600MB'})
        raw=con.execute("""SELECT org,coalesce(city,''),coalesce(region,''),coalesce(street,''),coalesce(pin,''),coalesce(tel,''),coalesce(site,''),id FROM read_parquet(?) WHERE licenses=['CDLA-Permissive-2.0'] AND org IS NOT NULL""",[file])
        with db:
            while blocks:=raw.fetchmany(25000):
                batch=[]
                for org,c,s,street,pin,t,w,i in blocks:
                    s=REGIONS.get(s.removeprefix('IN-'),s)
                    a=', '.join(v for v in [street,c,s,pin] if v)
                    k=key(org)
                    if len(k)>2:batch.append((k,c,s,a,t,w,i))
                db.executemany('INSERT INTO places VALUES (?,?,?,?,?,?,?)',batch)
            db.execute('INSERT INTO imports VALUES(?)',(file,))
        con.close()
        print('Indexed',file,flush=True)
    with db:
        db.execute('CREATE INDEX IF NOT EXISTS byname ON places(k)')
        db.executemany('INSERT OR IGNORE INTO cities VALUES(?)',[(region(c),) for c, in db.execute("SELECT city FROM places WHERE city!='' GROUP BY city HAVING count(*)>=20")])
        print(db.execute('select count(*),count(distinct k) from places').fetchone(),flush=True)
    db.close()

if __name__=='__main__':build(sys.argv[1:],'india.sqlite')
