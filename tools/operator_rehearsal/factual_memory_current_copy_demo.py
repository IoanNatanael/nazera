"""Fixed synthetic current-source copy; never disaster restoration."""
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import json
import os
import sqlite3
import sys
import tempfile


def main():
    if (sys.argv[1:] not in (['--check'],['--confirm-current-copy']) or os.name!='posix'
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or 'RSA_DATA' in os.environ):
        print('HOLD_CURRENT_COPY',file=sys.stderr);return 3
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    import factual_memory_export_fixture as export
    import factual_memory_restore_gate_fixture as gate
    from factual_store_fixture import put
    from factual_catalog_fixture import SCHEMA
    from factual_record_codec import FactualRecord
    class Owner(gate.CurrentCloneOwner):
        def __init__(self,state):
            self.state=state;self.check=None;self.clone=None
        def approved_check(self):return self.check
        def approved_clone(self):return self.clone
        def observe_selection(self):return replace(self.state)
        def observe_current_inventory(self):
            return gate.read_current_inventory(self.state.source,self.state.checkpoint_version)
    try:
        p='a'*32
        with tempfile.TemporaryDirectory(prefix='nz665-current-copy-',dir='/tmp') as temp:
            with closing(sqlite3.connect(Path(temp)/'source.sqlite')) as source,closing(sqlite3.connect(':memory:')) as target:
                for db in (source,target):db.execute(SCHEMA)
                record=FactualRecord('1'*32,1,'project:'+p,'pin','mașină roșie cu jante aurii','USER_REPORTED',10,1,None,'active')
                old=replace(record,source_message_id='2'*32,value='exemplu de uitat')
                for r in (record,old,replace(old,value='',revision=2,timestamp=2,status='deleted')):
                    if put(source,r,scope=r.scope,enabled=True,stop=False)!='STORED':raise ValueError('HOLD')
                source.execute('PRAGMA query_only=ON');target.execute('PRAGMA query_only=ON')
                selection=export.Selection(source,(p,),p,1,'c'*32,True,False,())
                state=gate.GateSelection(selection,target,1)
                owner=Owner(state)
                # Independent original inventory is captured before producing backup bytes.
                witness=gate.read_current_inventory(selection,1)
                raw,_,_=export._read(selection)
                owner.check=gate.CheckPermit('1'*32,state,witness,sha256(raw).hexdigest(),True)
                checked=gate.check_restore(owner,owner.check,raw)
                if checked.status!=gate.MATCH:raise ValueError('HOLD')
                print(checked.status+' | RESTORE_HOLD | TARGET_EMPTY')
                if sys.argv[1]=='--confirm-current-copy':
                    owner.clone=gate.ClonePermit('2'*32,owner.check,checked,True)
                    result=gate.clone_current_fixture(owner,owner.clone,raw)
                    if result.status!='CLONED_CURRENT_FIXTURE' or export._read(replace(selection,connection=target))[0]!=raw:
                        raise ValueError('HOLD')
                    print(json.dumps({'status':result.status,'active':result.active,'tombstones':result.tombstones,
                        'sha256':result.sha256,'operational_authority':False,'disaster_restore':'HOLD'},sort_keys=True))
        print('TEMP_REMOVED | NO_PERSISTENT_TARGET')
        return 0
    except Exception:
        print('HOLD_CURRENT_COPY',file=sys.stderr);return 3


if __name__=='__main__':raise SystemExit(main())
