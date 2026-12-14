"""Independent offline replay of the agent's own unittest suite (no host imports)."""
import sys, subprocess, hashlib, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from nexus_opencode import LAB,FILES,sandbox,linux

def validate(folder):
    assert folder.resolve().parent==LAB.resolve() and folder.name.startswith('run-')
    cmd=sandbox(45)
    hashes={}
    for name in FILES:
        f=folder/name
        if not f.exists(): continue
        if f.is_symlink() or f.resolve().parent!=folder.resolve() or not f.is_file(): raise ValueError(name)
        hashes[name]=hashlib.sha256(f.read_bytes()).hexdigest()
        cmd.extend(['--ro-bind',linux(f),'/work/'+name])
    result={'hashes':hashes}
    for key,args in [('compile',['-c',"compile(open('energy_monitor.py').read(),'energy_monitor.py','exec')"]),
                     ('agent_tests',['-m','unittest','-v','test_energy_monitor'])]:
        if key=='agent_tests' and 'test_energy_monitor.py' not in hashes: continue
        proc=subprocess.run(cmd+['/usr/bin/python3','-B',*args],capture_output=True,timeout=55)
        result[key]=dict(exit=proc.returncode,output=(proc.stdout+proc.stderr).decode(errors='replace')[-10000:])
    (folder/'verification.json').write_text(json.dumps(result,indent=2))
    print(folder.name,[(k,v['exit'],v['output'][-220:]) for k,v in result.items() if k!='hashes'])
if __name__=='__main__': validate(LAB/sys.argv[1])

