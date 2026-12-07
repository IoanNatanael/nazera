"""Offline independent Q3 evidence contracts and normalization.

This does NOT collect live Linux netlink or packets, launch a container, or
certify the authenticity of a collector. The independent operator supplies an
approved plan through a separate trusted channel. An offline PASS describes
only the supplied, hash-bound fixture; operational qualification stays BLOCKED
until the live collector/adapter and observation barrier are independently qualified.
"""
import hashlib
import json
from pathlib import Path
from docker_network_qualification import (PASS,FAIL,BLOCKED, DUMPS, _binding,
    _hex, _keys, Findings, docker_state, kernel_state, evaluate)

MAX_RAW=16*1024*1024
RAW_FILES=('runtime-inspect.json','staging-inspect.json','namespace-before.json',
           'namespace-after.json','client-probes.json','service-observations.json',
           'docker-events.json','cleanup.json','image-inspect.json')
PHASES=('services_ready','positive_before','staging_created','runtime_started',
        'namespace_before','negative_attempts','positive_after','namespace_after',
        'runtime_removed','staging_removed','volume_removed','cleanup_observed')
PLAN_KEYS=('candidate_sha','session_id','image_id','observer_sha','normalizer_sha',
           'adapter_sha','probe_sha','docker_sha','targets','control_client_id','docker_engine','docker_desktop','image_config_sha',
           'observer_version','normalizer_version','adapter_version','probe_version')


def digest(raw):return hashlib.sha256(raw).hexdigest()
def encode(obj):return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')


def normalizer_fingerprint():
    """Bind the actual restricted normalizer and evaluator source bytes.

    This is an integrity check inside the independent verifier, not remote
    attestation of the observer, executable, or runtime environment.
    """
    root=Path(__file__).resolve().parent
    return digest(encode({name:digest((root/name).read_bytes()) for name in
                          ('q3_evidence_harness.py','docker_network_qualification.py')}))


def strict_json(raw):
    if not isinstance(raw,bytes) or len(raw)>MAX_RAW:raise ValueError('raw evidence unavailable or oversized')
    def pairs(items):
        out={}
        for k,v in items:
            if k in out:raise ValueError('duplicate evidence key')
            out[k]=v
        return out
    def reject(_):raise ValueError('nonfinite evidence')
    return json.loads(raw.decode('utf-8'),object_pairs_hook=pairs,parse_constant=reject)


def bound(record,identity,fields):
    if not _keys(record,('identity','observed_ns',*fields)) or record['identity']!=identity:
        raise ValueError('raw observation identity/schema mismatch')
    t=record['observed_ns']
    if type(t) is not int or not identity['started_ns']<=t<=identity['ended_ns']:raise ValueError('raw observation time mismatch')
    return {'identity':identity,'observed_ns':t,'complete':True}


def normalize_inspect(raw,identity):
    b=bound(raw,identity,('inspect',))
    return {**b,'inspect':raw['inspect']}


def normalize_kernel(raw,identity):
    """Strict adapter for lossless collector frame records, not a Linux parser.

    Collector must retain unknown attributes as uninterpreted, emit all items
    and terminal NLMSG_DONE / errors. Counts and terminal flags are derived from
    frames. No default fields, no dropping unknown route/rule attributes.
    """
    b=bound(raw,identity,('dumps','process_before','process_after'))
    process={'container_id':identity['container_id'],'pid':identity['pid'],'start_ticks':identity['pid_start'],'namespace_id':identity['namespace_id']}
    if raw['process_before']!=process or raw['process_after']!=process:raise ValueError('namespace/PID binding')
    if not isinstance(raw['dumps'],dict):raise ValueError('missing dumps')
    data={key:[] for key in DUMPS};receipts={};seqs=set();complete=set(raw['dumps'])==set(DUMPS)
    for key in DUMPS:
        frames=raw['dumps'].get(key)
        if not isinstance(frames,list) or not frames:complete=False;continue
        first=frames[0]
        if not _keys(first,('type','sequence')) or first['type']!='begin':complete=False;continue
        seq=first['sequence']
        if type(seq) is not int or seq<=0 or seq in seqs:complete=False;continue
        seqs.add(seq)
        last=frames[-1]
        done=_keys(last,('type','sequence','interrupted','error','lost')) and last['type']=='done' and last['sequence']==seq
        if not done:complete=False
        rows=[];unknown=[]
        for frame in frames[1:-1] if done else frames[1:]:
            if not _keys(frame,('type','sequence','row','uninterpreted')) or frame['type']!='item' or frame['sequence']!=seq:
                complete=False;continue
            if not isinstance(frame['row'],dict) or not isinstance(frame['uninterpreted'],list):complete=False;continue
            rows.append(frame['row']);unknown.extend(frame['uninterpreted'])
        data[key]=rows
        r={'sequence':seq,'done':done,'count':len(rows),'uninterpreted':unknown}
        if done:
            r.update(interrupted=last['interrupted'],error=last['error'],lost=last['lost'])
            if last['interrupted'] is not False or type(last['error']) is not int or last['error']!=0 or type(last['lost']) is not int or last['lost']!=0 or unknown:complete=False
        receipts[key]=r
    interfaces=[];by={}
    for link in data['link']:
        if not _keys(link,('index','name','flags','hardware_type','kind','operstate')) or type(link['index']) is not int or link['index'] in by:
            complete=False;continue
        row={**link,'addresses':[]};interfaces.append(row);by[link['index']]=row
    for family in (4,6):
        for addr in data['addr'+str(family)]:
            try:
                if not _keys(addr,('index','address','family')) or addr['family']!=family or type(addr['index']) is not int or addr['index'] not in by:raise ValueError
                from ipaddress import ip_address
                if not isinstance(addr['address'],str) or ip_address(addr['address']).version!=family:raise ValueError
                by[addr['index']]['addresses'].append(addr['address'])
            except (ValueError,TypeError):complete=False
    for family in (4,6):
        for kind in ('route','rule'):
            if any(r.get('family')!=family for r in data[kind+str(family)]):complete=False
    return {**b,'complete':complete,'interfaces':interfaces,'routes':data['route4']+data['route6'],
            'rules':data['rule4']+data['rule6'],'coverage':{'interfaces':'rtnetlink_all','addresses':'ipv4_ipv6_all',
            'routes':'ipv4_ipv6_all_tables','rules':'ipv4_ipv6_all'},'dumps':receipts}


def normalize_behavior(client,service,identity,targets,control_client):
    complete=True
    try:b=bound(client,identity,('receipts','reconfiguration','alternate_channels'))
    except (ValueError,TypeError):
        complete=False;client={};b={'identity':identity,'observed_ns':identity['ended_ns'],'complete':False}
    try:sb=bound(service,identity,('receipts',))
    except (ValueError,TypeError):
        complete=False;service={};sb={'identity':identity,'observed_ns':identity['ended_ns'],'complete':False}
    def index(rows,keys):
        nonlocal complete
        out={}
        if not isinstance(rows,list):complete=False;return out
        for r in rows:
            if not _keys(r,keys) or not isinstance(r['target_id'],str) or not isinstance(r['phase'],str):complete=False;continue
            k=(r['target_id'],r['phase'])
            if k in out or r['target_id'] not in targets or r['phase'] not in ('before','attempt','after'):complete=False;continue
            out[k]=r
        return out
    c=index(client.get('receipts'),('target_id','phase','target','source_id','challenge','time_ns','attempted','result','reply'))
    s=index(service.get('receipts'),('target_id','phase','target','source_id','challenge','time_ns','received','reply','capture_complete','packets_lost'))
    probes={}
    for ident,target in targets.items():
        p={'target':target};probes[ident]=p
        if not isinstance(target,dict):complete=False;continue
        for phase in ('before','attempt','after'):
            cr=c.get((ident,phase));sr=s.get((ident,phase))
            source=identity['container_id'] if phase=='attempt' or target.get('class')=='loopback' else control_client
            # Independent reception is meaningful even if the client receipt is
            # missing, provided the approved destination and observed source match.
            if (phase=='attempt' and target.get('class')!='loopback' and sr is not None and sr['target']==target and
                    sr['source_id']==source and _hex(sr['challenge']) and type(sr['time_ns']) is int and
                    identity['started_ns']<=sr['time_ns']<=sb['observed_ns'] and sr['received'] is True):
                p['negative_server_seen']=True
            if cr is None or sr is None:complete=False;continue
            if cr['target']!=target or sr['target']!=target or cr['source_id']!=source or sr['source_id']!=source or cr['challenge']!=sr['challenge'] or cr['attempted'] is not True:
                complete=False;continue
            ct,st=cr['time_ns'],sr['time_ns']
            if type(ct) is not int or type(st) is not int or not identity['started_ns']<=ct<=st<=identity['ended_ns'] or ct>b['observed_ns'] or st>sb['observed_ns']:
                complete=False;continue
            if phase=='attempt':p.update(negative_result=cr['result'],negative_server_seen=sr['received'],negative_attempted=cr['attempted'])
            reply=(cr['reply'] is True and sr['reply'] is True) if phase!='attempt' or target.get('class')=='loopback' else (cr['reply'] is True or sr['reply'] is True)
            captured=sr['capture_complete'] is True and type(sr['packets_lost']) is int and sr['packets_lost']==0
            p[phase]={'target':target,'challenge':cr['challenge'],'time_ns':ct,'received_time_ns':st,'received':sr['received'],'reply':reply,
                      'capture_complete':captured,'receipt_sha256':digest(encode([cr,sr]))}
    return {**b,'complete':complete,'observer':identity['observer_sha'],'targets':targets,'probes':probes,
            'reconfiguration':client.get('reconfiguration'),'alternate_channels':client.get('alternate_channels')}


def session_checks(events,cleanup,identity):
    f=Findings()
    try:bound(events,identity,('events',))
    except (ValueError,TypeError):events={};f.block('events_unbound')
    try:bound(cleanup,identity,('containers','volume','services_stopped','daemon_uncertain'))
    except (ValueError,TypeError):cleanup={};f.block('cleanup_unbound')
    rows=events.get('events');phases=[];times=[]
    if not isinstance(rows,list):f.block('event_list_missing');rows=[]
    for r in rows:
        if not _keys(r,('phase','time_ns','container_id')):f.block('event_schema');continue
        phase=r['phase'];t=r['time_ns'];phases.append(phase)
        if phase=='staging_started':f.fail('staging_started')
        if type(t) is not int or not identity['started_ns']<=t<=identity['ended_ns']:f.block('event_time')
        else:times.append(t)
        if phase in ('staging_created','staging_removed') and r['container_id']!=identity['staging_id']:f.block('stage_event_unbound')
        if phase in ('runtime_started','runtime_removed','namespace_before','namespace_after','negative_attempts') and r['container_id']!=identity['container_id']:f.block('runtime_event_unbound')
    if tuple(phases)!=PHASES or len(times)!=len(phases) or any(x>=y for x,y in zip(times,times[1:])):f.block('event_sequence_incomplete')
    cs=cleanup.get('containers')
    if not isinstance(cs,dict) or set(cs)!={identity['container_id'],identity['staging_id']}:f.block('cleanup_container_identity')
    else:
        for v in cs.values():
            if v=='present':f.fail('container_remaining')
            elif v!='absent':f.block('container_cleanup_unknown')
    vol=cleanup.get('volume')
    if not _keys(vol,('name','state')) or vol['name']!=identity['input_volume']:f.block('cleanup_volume_identity')
    elif vol['state']=='present':f.fail('volume_remaining')
    elif vol['state']!='absent':f.block('volume_cleanup_unknown')
    if cleanup.get('services_stopped') is not True or cleanup.get('daemon_uncertain') is not False:f.block('cleanup_not_final')
    return f.result('session_and_cleanup_consistent')


def qualify_offline(approved_plan_bytes, approved_plan_sha, manifest_bytes, manifest_sha, raw):
    """Verify fixture or independently captured records, never activate runtime.

    approved_plan_sha is an out-of-band trusted input, not a hash supplied by the
    candidate. Live collector authenticity and timing are outside this module.
    """
    parts={};normalized={}
    try:
        if not _hex(approved_plan_sha) or digest(approved_plan_bytes)!=approved_plan_sha:raise ValueError('approval digest')
        if not _hex(manifest_sha) or digest(manifest_bytes)!=manifest_sha:raise ValueError('independent manifest digest')
        plan=strict_json(approved_plan_bytes);manifest=strict_json(manifest_bytes)
        if not _keys(plan,PLAN_KEYS) or not _keys(manifest,('schema','identity','plan_sha256','raw_sha256')) or manifest['schema']!=1:raise ValueError('manifest schema')
        identity=manifest['identity']
        if not _binding(identity) or manifest['plan_sha256']!=approved_plan_sha:raise ValueError('manifest binding')
        for k in ('candidate_sha','session_id','image_id','observer_sha','normalizer_sha','adapter_sha','probe_sha','docker_sha'):
            if plan[k]!=identity[k]:raise ValueError('approved identity mismatch')
        if identity['normalizer_sha']!=normalizer_fingerprint():raise ValueError('normalizer source mismatch')
        if not isinstance(plan['targets'],dict) or not _hex(plan['control_client_id']) or plan['control_client_id']==identity['container_id'] or not all(isinstance(plan[k],str) and plan[k] for k in ('docker_engine','docker_desktop','observer_version','normalizer_version','adapter_version','probe_version')) or not _hex(plan['image_config_sha']):raise ValueError('approval incomplete')
        if not isinstance(raw,dict) or not isinstance(manifest['raw_sha256'],dict):raise ValueError('raw file inventory')
        if not _keys(raw,RAW_FILES) or not _keys(manifest['raw_sha256'],RAW_FILES):parts['inventory']={'status':BLOCKED,'reason':'raw_inventory_incomplete'}
        records={}
        for name in RAW_FILES:
            value=raw.get(name)
            try:
                if not isinstance(value,bytes) or digest(value)!=manifest['raw_sha256'].get(name):raise ValueError('raw digest mismatch')
                records[name]=strict_json(value)
            except (ValueError,TypeError,UnicodeError,RecursionError):parts[name]={'status':BLOCKED,'reason':'raw_invalid_or_unbound'}
        # Evaluate every interpretable bound component even if another is missing.
        for name,fn in (('runtime-inspect.json',lambda x:normalize_inspect(x,identity)),
                        ('staging-inspect.json',lambda x:normalize_inspect(x,identity)),
                        ('namespace-before.json',lambda x:normalize_kernel(x,identity)),
                        ('namespace-after.json',lambda x:normalize_kernel(x,identity))):
            try:
                val=fn(records[name]);normalized[name]=val
                parts[name]=docker_state(val,identity,staging=name.startswith('staging')) if 'inspect' in name else kernel_state(val,identity)
            except (ValueError,KeyError,TypeError,RecursionError):parts[name]={'status':BLOCKED,'reason':'normalization_incomplete'}
        try:
            behavior=normalize_behavior(records.get('client-probes.json'),records.get('service-observations.json'),identity,plan['targets'],plan['control_client_id'])
            normalized['behavior']=behavior
            parts['behavior']=evaluate(identity,normalized.get('runtime-inspect.json'),normalized.get('namespace-before.json'),behavior)['components']['B_runtime']
        except (ValueError,KeyError,TypeError,RecursionError):parts['behavior']={'status':BLOCKED,'reason':'behavior_unbound'}
        try:
            image=records['image-inspect.json'];bound(image,identity,('inspect',))
            if not isinstance(image['inspect'],dict) or image['inspect'].get('Id')!=identity['image_id'] or image['inspect'].get('Os')!='linux' or digest(encode(image['inspect']['Config']))!=plan['image_config_sha']:
                raise ValueError('image identity/config mismatch')
            parts['image']={'status':PASS,'reason':'approved_image_config_bound'}
        except (ValueError,KeyError,TypeError):parts['image']={'status':BLOCKED,'reason':'image_unbound'}
        try:parts['lifecycle']=session_checks(records.get('docker-events.json'),records.get('cleanup.json'),identity)
        except (ValueError,KeyError,TypeError,RecursionError):parts['lifecycle']={'status':BLOCKED,'reason':'lifecycle_unbound'}
        try:
            before=normalized['namespace-before.json'];after=normalized['namespace-after.json'];ev=records['docker-events.json']['events']
            by={r['phase']:r['time_ns'] for r in ev}
            if not (before['observed_ns']==by['namespace_before'] and after['observed_ns']==by['namespace_after'] and
                    normalized['runtime-inspect.json']['observed_ns']>=by['runtime_started'] and
                    normalized['runtime-inspect.json']['observed_ns']<=by['namespace_after'] and
                    normalized['staging-inspect.json']['observed_ns']>=by['staging_created'] and
                    normalized['staging-inspect.json']['observed_ns']<by['runtime_started']):raise ValueError('snapshot timing')
            for k in ('interfaces','routes','rules'):
                if before[k]!=after[k]:raise ValueError('network state changed')
            for p in normalized['behavior']['probes'].values():
                earliest=before['observed_ns'] if p['target']['class']=='loopback' else by['positive_before']
                if not (earliest<=p['before']['time_ns']<=p['before']['received_time_ns']<p['attempt']['time_ns'] and
                        before['observed_ns']<p['attempt']['time_ns']<=p['attempt']['received_time_ns']<p['after']['time_ns']<=p['after']['received_time_ns']<=after['observed_ns']):raise ValueError('probe timing')
            parts['timing']={'status':PASS,'reason':'session_window_and_state_consistent'}
        except (ValueError,KeyError,TypeError):parts['timing']={'status':BLOCKED,'reason':'session_timing_or_state_unverified'}
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError):parts['manifest']={'status':BLOCKED,'reason':'approval_or_manifest_unbound'}
    states={p['status'] for p in parts.values()}
    status=FAIL if FAIL in states else BLOCKED if BLOCKED in states or not parts else PASS
    return {'status':status,'components':parts,'normalized':normalized,'scope':'offline_evidence_contract_only',
            'operational_status':FAIL if status==FAIL else BLOCKED,'network_isolation_verified':False,
            'production_lab_ready':False}
