"""Allow only the missing Zarr chunks observed by the bounded-access survey."""
from transfer import *
from manifests import save
if __name__=='__main__':
    reports=list((D/'reports').glob('survey-*-measure.json'))
    assert len(reports)==1
    f=reports[0]
    report=read(f)
    assert report['action']=='survey' and report['file']=='inputs.json'
    required=compare(report,D/'inputs.json')
    assert required==read(f.with_name(f.name.replace('-measure.json','-review.json')))
    assert len(required)==3 and sum(map(len,required.values()))==12
    for scan,files in required.items():
        print(scan,len(files))
    save(D/'extra.json',required)
