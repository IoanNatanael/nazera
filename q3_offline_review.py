"""Read and review a fixed, independently prepared Q3 bundle without Docker.
The caller supplies separately trusted approval and manifest hashes. This is
not a collector and cannot emit operational PASS or activate Python Lab.
"""
import argparse
import json
from pathlib import Path
import stat
import sys
from q3_evidence_harness import RAW_FILES, MAX_RAW, qualify_offline


def read_bounded(path):
    path=Path(path)
    if path.is_symlink() or not path.is_file() or getattr(path.lstat(),'st_file_attributes',0)&1024:
        raise ValueError('evidence must be a regular non-linked file')
    with path.open('rb') as f:
        raw=f.read(MAX_RAW+1)
    if len(raw)>MAX_RAW:raise ValueError('evidence exceeds bound')
    return raw


def review(root,approval_path,approval_sha,manifest_sha):
    root=Path(root);raw_dir=root/'raw'
    for directory in (root,raw_dir):
        if directory.is_symlink() or not directory.is_dir() or getattr(directory.lstat(),'st_file_attributes',0)&1024:
            raise ValueError('evidence directory unavailable or linked')
    raw={}
    # Missing/invalid raw files remain missing evidence, not empty dumps.
    for name in RAW_FILES:
        try:raw[name]=read_bounded(raw_dir/name)
        except (OSError,ValueError):continue
    # Report unknown files to the inventory checker without reading their content.
    for path in raw_dir.iterdir():
        if path.name not in RAW_FILES:raw[path.name]=None
    return qualify_offline(read_bounded(approval_path),approval_sha,read_bounded(root/'manifest.json'),manifest_sha,raw)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('bundle',type=Path);p.add_argument('--approved-plan',type=Path,required=True)
    p.add_argument('--approved-plan-sha256',required=True);p.add_argument('--observer-manifest-sha256',required=True)
    a=p.parse_args(argv)
    try:result=review(a.bundle,a.approved_plan,a.approved_plan_sha256,a.observer_manifest_sha256)
    except (OSError,ValueError,TypeError,KeyError,RecursionError):
        result={'status':'BLOCKED','operational_status':'BLOCKED','production_lab_ready':False,'reason':'bundle_unavailable_or_invalid'}
    print(json.dumps(result,ensure_ascii=True,sort_keys=True,allow_nan=False))
    # Even consistent offline evidence cannot authorize operational use.
    return 2 if result['status']=='FAIL' else 1

if __name__=='__main__':sys.exit(main())
