"""Distinguish differing geometry from a different serialization order.
Read real pages, not just the per-job digest tables. Never rewrite a page.
"""
import sys,json,collections,copy
from pathlib import Path as P
from hashlib import sha256
from numcodecs import Zstd
try:import msgpack
except ImportError:from pip._vendor import msgpack
from verify import ROOT as D,read,sha,require
import neighbors
def digest(b):return sha256(b).hexdigest()
def decode(d):
    p=msgpack.unpackb(Zstd().decode(d),raw=False)
    require(p['version']==2 and p['coordinate_units']=='base_voxels' and p['attribute_schema_version']==1,'schema')
    return p
def canonical(page):
    # This operation is only valid for the observed pages without cross-piece edges.
    pieces=[]
    for q in page['pieces']:
        require(q['links']==[-1,-1],'linked piece needs explicit graph correspondence')
        row={k:v for k,v in q.items() if k!='id'}
        pieces.append(msgpack.packb(row,use_bin_type=True))
    return sorted(pieces)
def inspect(file,cache=None):
    r=read(file)
    neighbors.review(r)
    by={}
    outcome={}
    changed={}
    for v in r['rows']:
        pages={}
        for k,h in v['pages'].items():
            if cache is None:
                path=file.parent/v['part']/'tiles'/k
            else:path=cache/(h+'.zst')
            b=path.read_bytes()
            require(digest(b)==h,'unexpected raw page')
            if h not in by:by[h]=decode(b)
            pages[k]=by[h]
        if v['probe']:continue
        mode=v['mode']
        start=next(t for t in r['rows'] if not t['probe'] and t['mode']=='base' and t['site']==v['site'])
        ref={}
        for k,h in start['pages'].items():
            if h not in by:
                path=file.parent/start['part']/'tiles'/k if cache is None else cache/(h+'.zst')
                b=path.read_bytes()
                require(digest(b)==h,'unexpected reference')
                by[h]=decode(b)
            ref[k]=by[h]
        require(set(pages)==set(ref),'page keys')
        q=outcome.setdefault(mode,dict(runs=0,identical=0,order_only=0,geometry_or_attributes=0))
        q['runs']+=1
        if start['pages']==v['pages']:
            q['identical']+=1
            continue
        different=False
        for k,p in pages.items():
            a=ref[k]
            if v['pages'][k]==start['pages'][k]:continue
            require({t:w for t,w in p.items() if t!='pieces'}=={t:w for t,w in a.items() if t!='pieces'},'header differs')
            rows=[item['id'] for item in p['pieces']]
            unchanged=canonical(p)==canonical(a)
            pair=start['pages'][k],v['pages'][k]
            def mapping(v):
                return [dict(id=z['id'],seed=z['seed_base'],points=len(z['points_base']),
                             other_fields=digest(msgpack.packb({k:t for k,t in z.items() if k!='id'},use_bin_type=True))) for z in v['pieces']]
            changes=dict(page=k,before=pair[0],after=pair[1],reference=mapping(a),actual=mapping(p),same_without_ids_and_order=unchanged)
            require(changed.setdefault(k,changes)==changes,'multiple changes to the same page')
            if not unchanged:different=True
        q['geometry_or_attributes' if different else 'order_only']+=1
    for mode,q in outcome.items():require(q['runs']==24,'comparison count')
    return dict(unique_payloads=len(by),modes=outcome,changes=changed,measurements=sha(file))
def main():
    if len(sys.argv)>1:
        print(json.dumps(inspect(P(sys.argv[1]).resolve()),sort_keys=True,indent=1))
    else:
        results={}
        for f in sorted((D/'neighbors').glob('neighbors-*.json')):
            r=inspect(f,D/'cache/neighbors')
            print(f.name,r['unique_payloads'],r['modes']['patch2'])
            results[f.name]=r
        require(len(results)==2,'both schedules')
        (D/'decoded.json').write_text(json.dumps(results,sort_keys=True,indent=1)+'\n',encoding='utf-8')
if __name__=='__main__':main()
