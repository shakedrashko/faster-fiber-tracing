"""Check the recorded reports. Replaying the native experiment is a separate, stronger test."""
import copy,json,hashlib,sys,re,unittest
from pathlib import Path as P
from verify import ROOT,require,sha,read,experiment,summarize,PIN
def packed(name):
    return ROOT/'readback'/name
def validate_import(f,data,rows):
    p=packed(f.name)
    if not p.is_file():return False
    result=read(p)
    require(result['pin']==PIN and result['complete'] and result['profile']==data['profile'],'input mismatch')
    require(result['driver']==sha(ROOT/'import_check.py') and result['observation']==sha(f),'readback sources')
    require(result['wgraph']=='9327fdc74831f7a5efb94b18dcae580ea0884619','wgraph.py')
    require(result['importer']=='de1388d9387450cee4e4d6f75b3487bdc1aceff1','importer.py')
    require(set(result['sites'])==set(rows),'incomplete import checks')
    for site,b in result['sites'].items():
        require(b['reference']['record']==b['candidate']['record'],'different readback')
        for version in ('reference','candidate'):
            v=b[version]
            rec=v['record']
            r=next(x for x in rows[site] if not x['probe'] and x['version']==version and x['workers']==1 and x['mode']=='main')
            require(v['part']==r['part'] and rec['packed']==r['pages'],'wrong source page')
            require(rec['vertices']==r['read']['vertices'] and rec['fibers']==r['read']['records'],'partial')
            require(rec['frame']=='20260411134726','volume')
            require(rec['z_range']==([19000,21000] if data['profile']=='long' else None),'z range')
            require(re.fullmatch('[0-9a-f]{64}',rec['geometry_and_attributes']),'digest')
    return True
def check_files():
    manifest=ROOT/'SHA256SUMS'
    if not manifest.is_file():return
    seen=set()
    for line in manifest.read_text().splitlines():
        h,n=line.split('  ',1)
        p=(ROOT/n).resolve()
        require(p.is_relative_to(ROOT) and n not in seen and sha(p)==h,'file '+n)
        seen.add(n)
    require({'README.md','verify.py','code/checks.json','check.py','import_check.py'}<=seen,'missing files')
    require({p.relative_to(ROOT).as_posix() for k in ['code','reports','readback'] for p in (ROOT/k).glob('*') if p.is_file()}<=seen,'extra evidence')
def review(folder=None,verbose=True):
    check_files()
    summaries={}
    for f in sorted((ROOT/'reports').glob('run-*.json')):
        data=read(f)
        rows=experiment(data,folder/f.stem if folder else None,flat=True)
        result=summarize(data,rows)
        result['import_verified']=validate_import(f,data,rows)
        summaries[f.name]=result
        if verbose:print(f.name,'cases',result['trials'],'paired import recorded',result['import_verified'])
    require(len(summaries)>0,'missing evidence')
    if (ROOT/'summary.json').exists():
        require(read(ROOT/'summary.json')==summaries,'summary mismatch')
    return summaries
class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=read(next((ROOT/'reports').glob('run-small-*.json')))
        experiment(cls.data)
    def reject(self,mutate):
        x=copy.deepcopy(self.data)
        mutate(x)
        with self.assertRaises(RuntimeError):experiment(x)
    def test_stopped(self):
        self.reject(lambda x:x.update(complete=False))
    def test_missing(self):
        self.reject(lambda x:x['rows'].pop(4))
    def test_probe(self):
        self.reject(lambda x:x['rows'][1]['opened'].append('unlisted/chunk'))
    def test_identity(self):
        self.reject(lambda x:x['source'].update({'driver.cpp':'0'*64}))
    def test_trace(self):
        self.reject(lambda x:x['rows'][3]['read']['config'].update(maximum_base=64000))
    def test_page(self):
        def changed(x):
            page=x['rows'][2]['pages']
            page[next(iter(page))]='0'*64
        self.reject(changed)
    def test_counter(self):
        self.reject(lambda x:x['rows'][2]['summary'].update(reverse_checks=1456123))
    def test_switch_control(self):
        self.reject(lambda x:x['rows'][2].update(mode='lazy'))
    def test_wrong_core(self):
        self.reject(lambda x:x['rows'][0]['read'].update(tiles=[[0,0,0]]))
    def test_audits_excluded(self):
        d=copy.deepcopy(self.data)
        old=summarize(d,experiment(d))
        for row in d['rows']:
            if not row['probe']:continue
            row['summary']['wall_seconds']=9000
            row['summary']['cpu_seconds']=8000
            row['elapsed']=9100
        self.assertEqual(summarize(d,experiment(d)),old)
if __name__=='__main__':
    review()
    unittest.main()
