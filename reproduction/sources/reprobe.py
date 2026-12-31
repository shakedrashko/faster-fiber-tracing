"""Only repeat authorized data probes that exposed a missing block before the new timing series."""
from transfer import *
def runcheck(path):
    m=re.fullmatch(r'inputs-scan(\d+)\.json',path.name)
    assert m
    fields,cases=inputs(path)
    keys='gaps-'+m[1]+'.json'
    assert keys in fields['stamp']
    jobs=read(D/keys)['probe']
    assert jobs and sorted(jobs)==jobs
    folder=D/('probe-'+sha(path)[:12]+'-'+str(time.time_ns()))
    folder.mkdir()
    dest=D/('rechecked-'+sha(path)[:12]+'.json')
    assert not dest.exists()
    rows=[]
    fail=[]
    for j,(site,mode) in enumerate(jobs):
        scan,z,c=cases[site]
        data=fields['scrolls'][scan]
        row=one(folder,j,z,site,mode,-1,scan,data,c)
        missing=validate(row,data,c,folder/row['part'])
        if missing:fail.append([site,mode,missing])
        rows.append(row)
    rp.write(dest,dict(file=path.name,action='reprobe',pins=identity(path),code=integrity(),keys=keys,rows=rows,complete=True,fail=fail))
    print('missing',fail,flush=True)
if __name__=='__main__':
    assert __debug__
    runcheck(D/sys.argv[1])
