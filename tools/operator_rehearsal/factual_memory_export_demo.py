"""Fixed synthetic export demonstration; never opens a profile or output path."""
from contextlib import closing
from dataclasses import replace
import json
import os
from pathlib import Path
import sqlite3
import sys

ROOT=Path(__file__).resolve().parents[2]


def main():
    if (sys.argv[1:] not in (['--preview'],['--confirm-fixture-export'])
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or 'RSA_DATA' in os.environ):
        print('HOLD_EXPORT_FIXTURE',file=sys.stderr);return 3
    sys.path.insert(0,str(ROOT))
    import factual_memory_export_fixture as x
    from factual_store_fixture import put
    from factual_record_codec import FactualRecord
    from factual_catalog_fixture import SCHEMA
    class Owner(x.ExportFixtureOwner):
        def __init__(self,state):
            self.state=state;self.preview=x.PreviewPermit('1'*32,state,True);self.approval=None
        def observe_selection(self):return replace(self.state)
        def approved_preview(self):return self.preview
        def approved_export(self):return self.approval
    try:
        p,q='a'*32,'b'*32
        with closing(sqlite3.connect(':memory:')) as db:
            db.execute(SCHEMA)
            a=FactualRecord('1'*32,1,'project:'+p,'pin','mașină roșie cu jante aurii','USER_REPORTED',10,1,None,'active')
            b=replace(a,source_message_id='2'*32,value='exemplu de uitat')
            other=replace(a,scope='project:'+q,value='mașină verde')
            for rec in (a,b,replace(b,revision=2,timestamp=2,value='',status='deleted'),other):
                if put(db,rec,scope=rec.scope,enabled=True,stop=False)!='STORED':
                    raise ValueError('HOLD')
            db.execute('PRAGMA query_only=ON')
            owner=Owner(x.Selection(db,(p,q),p,1,'c'*32,True,False,()))
            preview=x.prepare_export(owner,owner.preview)
            if type(preview) is not x.ExportPreview:
                raise ValueError('HOLD')
            if sys.argv[1]=='--preview':
                print(json.dumps({'status':preview.status,'active':preview.active,
                    'tombstones':preview.tombstones,'size':preview.size,
                    'sha256':preview.sha256,'filename':preview.filename,
                    'operational_authority':False},sort_keys=True))
                return 0
            # Explicit fixed synthetic confirmation mode only. No path chosen,
            # no real record access or implied permission from preview.
            owner.approval=x.ExportPermit('2'*32,owner.preview,preview,True)
            result=x.confirm_export(owner,owner.approval)
            if result.status!='EXPORTED_BYTES' or result.sha256!=preview.sha256:
                raise ValueError('HOLD')
        sys.stdout.buffer.write(result.raw)
        return 0
    except Exception:
        print('HOLD_EXPORT_FIXTURE',file=sys.stderr);return 3


if __name__=='__main__':raise SystemExit(main())
