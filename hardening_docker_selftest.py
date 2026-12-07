"""Fixed local Docker qualification probe. No arbitrary program, AI, pulls or live profile.
Only an explicitly approved local Docker executable and immutable image may run.
A PASS covers this probe, not production candidate/evaluator qualification.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import uuid

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--docker-exe',required=True)
    parser.add_argument('--docker-sha256',required=True)
    parser.add_argument('--image-id',required=True)
    parser.add_argument('--host',required=True)
    args=parser.parse_args()
    exe=Path(args.docker_exe)
    if not exe.is_absolute() or exe.resolve(strict=True)!=exe or not exe.is_file():
        parser.error('Docker executable must be canonical, absolute and regular')
    with exe.open('rb') as handle:
        digest=hashlib.file_digest(handle,'sha256').hexdigest()
    if digest!=args.docker_sha256:
        parser.error('Docker executable identity mismatch')
    # Set isolation before importing any application storage or provider module.
    with tempfile.TemporaryDirectory(prefix='nazera-docker-qualification-') as td:
        root=Path(td).resolve()
        os.environ['RSA_DATA']=str(root/'profile')
        os.environ['NAZERA_LAB_IMAGE_ID']=args.image_id
        for key in list(os.environ):
            if key.upper().endswith(('_API_KEY','_TOKEN','_SECRET')):os.environ.pop(key)
        import python_lab as lab
        import execution_authority as authority
        if args.host not in lab.LOCAL_DOCKER_HOSTS or not lab.IMAGE_ID.fullmatch(args.image_id):
            parser.error('Explicit local daemon and full immutable image ID required')
        marker=uuid.uuid4().hex
        sentinel=root/'host-sentinel.txt'
        sentinel.write_text(marker,encoding='utf-8')
        code=(
            "import json,os,socket\nfrom pathlib import Path\n"
            "checks={'nonroot':os.getuid()!=0,'socket_absent':not Path('/var/run/docker.sock').exists(),"
            "'host_sentinel_absent':not Path("+repr(str(sentinel))+").exists(),"
            "'input_correct':(Path(os.environ['STUDIO_INPUT'])/'fixture.txt').read_text()=='synthetic'}\n"
            "for name,path in [('root_readonly','/qualification-write'),('input_readonly','/input/data/fixture.txt'),"
            "('runner_readonly','/opt/studio/runner.py')]:\n"
            " try: Path(path).write_text('qualification');checks[name]=False\n"
            " except OSError:checks[name]=True\n"
            "checks['no_nonloopback_interface']=set(n for _,n in socket.if_nameindex())=={'lo'}\n"
            "Path(os.environ['STUDIO_OUTPUT'],'checks.json').write_text(json.dumps(checks))\n"
        )
        program={'code':code,'tests':"assert True"}
        attempt=root/'probe'
        try:
            def effect():
                authority.tool_sink('lab','',{'program':program})
                return lab._run_impl(program,[('fixture.txt',b'synthetic')],attempt,checked=True,
                                     docker_executable=str(exe),expected_host=args.host)
            summary=authority.operator_call('lab',{'program':program},effect)
            checks=json.loads((attempt/'output'/'checks.json').read_text(encoding='utf-8'))
            checks['host_sentinel_unchanged']=sentinel.read_text(encoding='utf-8')==marker
            receipt=json.loads((attempt/'runtime.json').read_text(encoding='utf-8'))
            checks['containers_removed']=(receipt.get('cleanup')=='container_and_volume_absence_verified'
                                          and receipt.get('daemon_uncertain') is False)
            from docker_network_qualification import evaluate
            # Keep the original assertion as a diagnostic only. This legacy
            # probe has no independently bound inspect/kernel/behavior evidence.
            # It must never qualify network isolation on its own.
            network=evaluate()
            other={k:v for k,v in checks.items() if k!='no_nonloopback_interface'}
            fixed_ok=summary['success'] and len(checks)==10 and len(other)==9 and all(v is True for v in other.values())
            status='FAIL' if not fixed_ok else network['status']
            print(json.dumps({'status':status,'checks':checks,'network_qualification':network,'image_id':args.image_id,
                              'docker_sha256':digest,'production_lab_ready':lab.status()['ready'],
                              'qualification':'fixed probe only; volume and evaluator audit still required'}))
            return 0 if status=='PASS' else 1
        except Exception as exc:
            print(json.dumps({'status':'FAIL','error':type(exc).__name__,'production_lab_ready':False,
                              'cleanup_receipt':json.loads((attempt/'runtime.json').read_text(encoding='utf-8')) if (attempt/'runtime.json').exists() else None}))
            return 1

if __name__=='__main__':
    raise SystemExit(main())
