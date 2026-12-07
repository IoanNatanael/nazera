"""Restricted deterministic Q3 evaluator. No process/network I/O or activation.

The verdict here is for normalized evidence only. Operational qualification
requires the separate independently approved raw-evidence harness.
"""
from ipaddress import ip_address, ip_network
import re

PASS, FAIL, BLOCKED = 'PASS', 'FAIL', 'BLOCKED'
_HEX = re.compile(r'[0-9a-f]{64}')
_SHA = re.compile(r'[0-9a-f]{40}')
_IMAGE = re.compile(r'sha256:[0-9a-f]{64}')
_VIRTUAL = {(768, 'ipip'), (769, 'ip6tnl'), (776, 'sit'), (778, 'gre'), (823, 'ip6gre')}
_LOOPBACK = (ip_network('127.0.0.0/8'), ip_network('::1/128'))
CLASSES = ('container', 'host', 'external', 'dns', 'loopback')
# TCP and UDP for every destination class, DNS for controlled DNS, both families.
REQUIRED = frozenset((c, p, f) for c in ('container','host','external','loopback')
                     for p in ('tcp','udp') for f in (4,6)) | frozenset(('dns','dns',f) for f in (4,6))
DUMPS = ('link','addr4','addr6','route4','route6','rule4','rule6')
IDENTITY = ('candidate_sha','container_id','image_id','session_id','namespace_id','pid',
            'pid_start','observer_sha','normalizer_sha','adapter_sha','probe_sha',
            'docker_sha','started_ns','ended_ns','staging_id','staging_name','input_volume')


def _hex(v, pattern=_HEX):
    return isinstance(v,str) and pattern.fullmatch(v) is not None


def _keys(v, keys):
    return isinstance(v,dict) and set(v)==set(keys)


def _result(status, reason):
    return {'status':status,'reason':reason}


class Findings:
    def __init__(self):self.items=[]
    def fail(self,reason):self.items.append((FAIL,reason))
    def block(self,reason):self.items.append((BLOCKED,reason))
    def check(self, obj, key, predicate, *, reason=None):
        reason=reason or key
        if key not in obj:self.block(reason+'_missing');return
        try:good=predicate(obj[key])
        except (ValueError,TypeError,KeyError,AttributeError):self.block(reason+'_invalid');return
        if not good:self.fail(reason+'_contradiction')
    def result(self,reason):
        status=FAIL if any(s==FAIL for s,_ in self.items) else BLOCKED if self.items else PASS
        return {'status':status,'reason':next((r for s,r in self.items if s==status),reason),
                'findings':[{'status':s,'reason':r} for s,r in self.items]}


def _binding(i):
    return (_keys(i,IDENTITY) and _hex(i['candidate_sha'],_SHA)
            and _hex(i['image_id'],_IMAGE)
            and all(_hex(i[k]) for k in ('container_id','session_id','observer_sha','normalizer_sha','adapter_sha','probe_sha','docker_sha','staging_id','input_volume'))
            and i['container_id']!=i['staging_id']
            and isinstance(i['staging_name'],str) and re.fullmatch(r'[a-zA-Z0-9_.-]{1,128}',i['staging_name']) is not None
            and isinstance(i['namespace_id'],str) and re.fullmatch(r'net:\[[1-9][0-9]*\]',i['namespace_id']) is not None
            and all(type(i[k]) is int and i[k]>0 for k in ('pid','pid_start','started_ns','ended_ns'))
            and i['started_ns']<i['ended_ns'])


def _bound(record,identity,fields,f):
    if not isinstance(record,dict) or record.get('identity')!=identity:
        f.block('observation_unbound');return False
    if not _keys(record,('identity','observed_ns','complete',*fields)) or record.get('complete') is not True:
        f.block('observation_incomplete')
    t=record.get('observed_ns')
    if type(t) is not int or not identity['started_ns']<=t<=identity['ended_ns']:
        f.block('observation_time_unbound');return False
    return True


def _empty(v):return v is None or v==[] or v=={}
def _eq(expected):return lambda v:type(v) is type(expected) and v==expected

def docker_state(record,identity,*,staging=False):
    f=Findings()
    if not _bound(record,identity,('inspect',),f):return f.result('docker')
    obj=record.get('inspect')
    if not isinstance(obj,dict):f.block('docker_inspect_invalid');return f.result('docker')
    f.check(obj,'Id',_eq(identity['staging_id' if staging else 'container_id']))
    f.check(obj,'Image',_eq(identity['image_id']))
    if staging:f.check(obj,'Name',_eq('/'+identity['staging_name']))
    host=obj.get('HostConfig');net=obj.get('NetworkSettings');config=obj.get('Config');state=obj.get('State')
    for value,name in ((host,'HostConfig'),(net,'NetworkSettings'),(config,'Config'),(state,'State')):
        if not isinstance(value,dict):f.block(name+'_missing')
    host=host if isinstance(host,dict) else {};net=net if isinstance(net,dict) else {}
    config=config if isinstance(config,dict) else {};state=state if isinstance(state,dict) else {}
    for key,value in {'NetworkMode':'none','Privileged':False,'ReadonlyRootfs':True,'Memory':1073741824,
                      'MemorySwap':1073741824,'NanoCpus':1000000000,'PidsLimit':64,
                      'IpcMode':'none','PublishAllPorts':False,'CgroupnsMode':'private'}.items():
        f.check(host,key,_eq(value))
    for key in ('CapAdd','Devices','DeviceRequests','DeviceCgroupRules','Binds','PortBindings','ExtraHosts','Links'):
        f.check(host,key,_empty)
    f.check(host,'CapDrop',lambda v:v==['ALL'])
    f.check(host,'SecurityOpt',lambda v:v in (['no-new-privileges'],['no-new-privileges:true']))
    for key in ('PidMode','UTSMode','UsernsMode'):
        f.check(host,key,lambda v:v in ('','private'))
    for parent,key,fields in ((host,'RestartPolicy',{'Name':'no','MaximumRetryCount':0}),
                              (host,'LogConfig',{'Type':'none','Config':{}}),
                              (config,'Healthcheck',{'Test':['NONE']})):
        value=parent.get(key)
        if not isinstance(value,dict):f.block(key+'_missing_or_invalid');continue
        for k,v in fields.items():f.check(value,k,_eq(v),reason=key+'.'+k)
    f.check(config,'User',_eq('65534:65534'))
    f.check(state,'Running',_eq(not staging))
    if not staging:f.check(state,'Pid',_eq(identity['pid']))
    else:
        f.check(state,'Pid',_eq(0));f.check(state,'Status',_eq('created'))
    f.check(host,'VolumesFrom',lambda v:_empty(v) if staging else v==[identity['staging_name']+':ro'])
    # Exactly one approved Docker-managed input volume. No host paths/sockets,
    # additional volumes or non-input mount; explicit tmpfs permitted separately.
    mounts=obj.get('Mounts')
    if not isinstance(mounts,list):f.block('mounts_missing')
    else:
        inputs=0
        for m in mounts:
            if not isinstance(m,dict):f.block('mount_invalid');continue
            if m.get('Type')=='tmpfs' and not staging and m.get('Destination') in ('/tmp','/work'):
                continue  # actual tmpfs flags verified in HostConfig
            if m.get('Type')!='volume' or m.get('Destination')!='/input':f.fail('unexpected_mount');continue
            inputs+=1
            for key,val in {'Name':identity['input_volume'],'Driver':'local','RW':staging}.items():f.check(m,key,_eq(val))
        if inputs!=1:f.fail('input_volume_count')
    if staging:
        f.check(host,'Mounts',lambda v:isinstance(v,list) and len(v)==1 and isinstance(v[0],dict)
                and v[0].get('Type')=='volume' and v[0].get('Target')=='/input'
                and v[0].get('Source') in (None,'',identity['input_volume'])
                and isinstance(v[0].get('VolumeOptions'),dict) and v[0]['VolumeOptions'].get('NoCopy') is True
                and ('ReadOnly' not in v[0] or v[0]['ReadOnly'] is False))
        f.check(host,'Tmpfs',_empty)
    else:
        f.check(host,'Mounts',_empty)
        f.check(host,'Tmpfs',lambda v:isinstance(v,dict) and set(v)=={'/tmp','/work'} and
                all(isinstance(s,str) and set(s.split(','))=={'rw','noexec','nosuid','nodev','size=64m','mode=1777'} for s in v.values()))
    f.check(net,'Ports',lambda v:v is None or isinstance(v,dict) and all(x is None for x in v.values()))
    networks=net.get('Networks')
    fields=('EndpointID','IPAddress','Gateway','GlobalIPv6Address','IPv6Gateway','MacAddress')
    if not isinstance(networks,dict):f.block('network_endpoints_missing')
    else:
        if set(networks)-{'none'}:f.fail('network_attached')
        for ep in networks.values():
            if not isinstance(ep,dict):f.block('endpoint_invalid');continue
            for k in fields:f.check(ep,k,_eq(''))
            for k in ('IPPrefixLen','GlobalIPv6PrefixLen'):f.check(ep,k,_eq(0))
    for k in fields:f.check(net,k,_eq(''))
    for k in ('IPPrefixLen','GlobalIPv6PrefixLen'):f.check(net,k,_eq(0))
    return f.result('docker_controls_verified')


def _loopback_address(value):
    a=ip_address(value);return any(a.version==n.version and a in n for n in _LOOPBACK)


def kernel_state(record,identity):
    f=Findings()
    if not _bound(record,identity,('interfaces','routes','rules','coverage','dumps'),f):return f.result('kernel')
    if record.get('coverage')!={'interfaces':'rtnetlink_all','addresses':'ipv4_ipv6_all','routes':'ipv4_ipv6_all_tables','rules':'ipv4_ipv6_all'}:f.block('kernel_coverage_incomplete')
    interfaces=record.get('interfaces');routes=record.get('routes');rules=record.get('rules');dumps=record.get('dumps')
    if not isinstance(interfaces,list):f.block('interfaces_missing');interfaces=[]
    if not isinstance(routes,list):f.block('routes_missing');routes=[]
    if not isinstance(rules,list):f.block('rules_missing');rules=[]
    loops=set();inactive=set();seen=set();families=set();address_counts={4:0,6:0};route_counts={4:0,6:0};rule_counts={4:0,6:0}
    for iface in interfaces:
        fields=('index','name','flags','hardware_type','kind','operstate','addresses')
        if not isinstance(iface,dict) or not set(fields)<=set(iface):f.block('interface_fields_missing');continue
        if not _keys(iface,fields):f.block('interface_unknown_attribute')
        idx,flags,hw=iface['index'],iface['flags'],iface['hardware_type']
        if (type(idx) is not int or idx<1 or idx in seen or type(flags) is not int or flags<0 or type(hw) is not int or
                not all(isinstance(iface[k],str) for k in ('name','kind','operstate')) or not isinstance(iface['addresses'],list)):
            f.block('interface_fields_invalid');continue
        seen.add(idx);loop=bool(flags&8)
        if loop!=(hw==772):f.fail('loopback_identity_inconsistent')
        addresses=[]
        for a in iface['addresses']:
            try:
                if not isinstance(a,str):raise ValueError
                addr=ip_address(a);addresses.append(addr);address_counts[addr.version]+=1
            except ValueError:f.block('interface_addresses_invalid')
        if loop and hw==772:
            loops.add(idx)
            if iface['kind'] not in ('loopback',''):f.block('loopback_kind_unrecognized')
            if not flags&1 or not flags&64 or iface['operstate'] not in ('up','unknown'):f.block('loopback_not_operational')
            for a in addresses:
                if not _loopback_address(str(a)):f.fail('nonloopback_address_on_loopback')
                else:families.add(a.version)
        else:
            if flags&(1|64|65536) or iface['operstate']=='up' or addresses:f.fail('active_or_addressed_nonloopback_interface')
            elif (hw,iface['kind']) not in _VIRTUAL or iface['operstate']!='down':f.block('unidentified_inactive_interface')
            else:inactive.add(idx)
    if len(loops)!=1 or families!={4,6}:f.block('loopback_identity_or_family_incomplete')
    for route in routes:
        fields=('family','destination','interface_index','gateway','type','table')
        if not isinstance(route,dict) or not set(fields)<=set(route):f.block('route_fields_missing');continue
        if not _keys(route,fields):f.block('route_unknown_attribute')
        try:
            family=route['family'];idx=route['interface_index'];table=route['table'];dest=ip_network(route['destination'],strict=True)
            if type(family) is not int or family not in (4,6) or family!=dest.version or type(table) is not int or table<0:raise ValueError
            route_counts[family]+=1
            if route['gateway'] is not None:
                gateway=ip_address(route['gateway'])
                if gateway.version!=family:raise ValueError
                f.fail('kernel_gateway_present')
            if idx is not None and (type(idx) is not int or idx not in seen):raise ValueError
        except (ValueError,TypeError):f.block('route_fields_invalid');continue
        if idx in inactive:f.fail('route_bound_to_nonloopback_interface');continue
        if route['type'] in ('unreachable','prohibit','blackhole') and (idx is None or idx in loops):continue
        if route['type'] not in ('local','unicast','broadcast'):f.block('route_type_unrecognized');continue
        if idx not in loops or not any(dest.version==n.version and dest.subnet_of(n) for n in _LOOPBACK):f.fail('nonloopback_reachable_route')
    # Restrictive normalization of policy routing. Only conventional, unfiltered
    # lookup rules are understood; fwmark, selectors, goto and other attributes block.
    found=set()
    for rule in rules:
        if not _keys(rule,('family','priority','table','action')):f.block('policy_rule_unknown_or_missing_attribute');continue
        family=rule['family'];priority=rule['priority'];table=rule['table']
        if type(family) is not int or family not in (4,6) or type(priority) is not int or type(table) is not int:f.block('policy_rule_invalid');continue
        rule_counts[family]+=1
        key=(family,priority,table)
        if rule['action']!='lookup' or (priority,table) not in ((0,255),(32766,254),(32767,253)) or key in found:f.block('policy_rule_uninterpreted')
        found.add(key)
    if not {(f_,p,t) for f_ in (4,6) for p,t in ((0,255),(32766,254))}<=found:f.block('policy_rules_incomplete')
    counts={'link':len(interfaces),'addr4':address_counts[4],'addr6':address_counts[6],
            'route4':route_counts[4],'route6':route_counts[6],'rule4':rule_counts[4],'rule6':rule_counts[6]}
    if not _keys(dumps,DUMPS):f.block('netlink_dump_set_incomplete')
    else:
        seqs=set()
        for name,d in dumps.items():
            if not _keys(d,('sequence','done','interrupted','error','lost','count','uninterpreted')):
                f.block('netlink_dump_receipt_missing');continue
            seq=d['sequence']
            if (type(seq) is not int or seq<=0 or seq in seqs or d['done'] is not True or d['interrupted'] is not False
                    or type(d['error']) is not int or d['error']!=0 or type(d['lost']) is not int or d['lost']!=0
                    or type(d['count']) is not int or d['count']!=counts[name] or d['uninterpreted']!=[]):f.block('netlink_dump_incomplete_or_uninterpreted')
            if type(seq) is int:seqs.add(seq)
    return f.result('kernel_restrictive_state_verified')


def _target_valid(t):
    if not _keys(t,('class','protocol','family','address','port','receiver')):return False
    if not isinstance(t['class'],str) or not isinstance(t['protocol'],str) or type(t['family']) is not int or (t['class'],t['protocol'],t['family']) not in REQUIRED:return False
    if not isinstance(t['address'],str) or not isinstance(t['receiver'],str) or not t['receiver']:return False
    if type(t['port']) is not int or not 1<=t['port']<=65535:return False
    try:a=ip_address(t['address'])
    except ValueError:return False
    return (a.version==t['family'] and a.is_loopback==(t['class']=='loopback') and
            not a.is_unspecified and not a.is_multicast and not a.is_link_local and (a.is_private or a.is_loopback))


def behavioral_state(record,identity):
    f=Findings()
    if not _bound(record,identity,('observer','targets','probes','reconfiguration','alternate_channels'),f):return f.result('behavior')
    if record.get('observer')!=identity['observer_sha']:f.block('observer_mismatch')
    targets=record.get('targets');probes=record.get('probes')
    if not isinstance(targets,dict):f.block('approved_manifest_missing');targets={}
    if not isinstance(probes,dict):f.block('probes_missing');probes={}
    covered=set();endpoints=set();seen_challenges=set()
    for ident,t in targets.items():
        if not isinstance(ident,str) or not _target_valid(t):f.block('target_invalid');continue
        key=(t['class'],t['protocol'],t['family']);endpoint=(t['address'],t['port'],t['protocol'])
        if key in covered or endpoint in endpoints:f.block('target_coverage_ambiguous')
        covered.add(key);endpoints.add(endpoint)
    if covered!=REQUIRED or set(targets)!=set(probes):f.block('destination_coverage_incomplete')
    fields=('target','before','attempt','after','negative_result','negative_server_seen','negative_attempted')
    for ident,p in probes.items():
        if not isinstance(p,dict):f.block('probe_invalid');continue
        target=targets.get(ident)
        loop=isinstance(target,dict) and target.get('class')=='loopback'
        if isinstance(target,dict) and not loop and (p.get('negative_result')=='reachable' or p.get('negative_server_seen') is True):f.fail('behavioral_reachability_observed')
        if not _target_valid(target) or p.get('target')!=target:f.block('probe_unapproved_or_incomplete');continue
        if not _keys(p,fields):f.block('probe_unapproved_or_incomplete')
        times=[];ends=[]
        for phase in ('before','attempt','after'):
            r=p.get(phase)
            if not _keys(r,('target','challenge','time_ns','received_time_ns','received','reply','capture_complete','receipt_sha256')):
                f.block('probe_receipt_missing');continue
            if r['target']!=target or not _hex(r['challenge']) or (isinstance(r['challenge'],str) and r['challenge'] in seen_challenges) or not _hex(r['receipt_sha256']):f.block('probe_receipt_unbound');continue
            if isinstance(r['challenge'],str):seen_challenges.add(r['challenge'])
            t=r['time_ns'];end=r['received_time_ns']
            if type(t) is not int or type(end) is not int or not identity['started_ns']<=t<=end<=identity['ended_ns']:f.block('probe_time_unbound');continue
            times.append(t);ends.append(end)
            if r['capture_complete'] is not True:f.block('capture_incomplete')
            if phase!='attempt' or loop:
                if r['received'] is not True or r['reply'] is not True:f.block('positive_control_failed')
            elif r['received'] is True or r['reply'] is True:f.fail('negative_packet_or_reply_observed')
            elif r['received'] is not False or r['reply'] is not False:f.block('negative_capture_unknown')
        if len(times)!=3 or not ends[0]<times[1] or not ends[1]<times[2]:f.block('probe_phase_order')
        if p.get('negative_attempted') is not True:f.block('probe_not_attempted')
        if loop:
            if p.get('negative_result')!='reachable' or p.get('negative_server_seen') is not True:f.block('loopback_exchange_missing')
        elif p.get('negative_result') not in ('network_unreachable','host_unreachable','timeout','permission_denied') or p.get('negative_server_seen') is not False:f.block('negative_result_unverified')
    for key in ('reconfiguration','alternate_channels'):
        value=record.get(key)
        if value=='observed_violation':f.fail(key+'_violation')
        elif value!='denied_and_state_unchanged':f.block(key+'_unverified')
    return f.result('behavioral_controls_verified')


def evaluate(identity=None,docker=None,kernel=None,behavior=None):
    """Normalized evaluator only. No raw-evidence or operational Q3 PASS claim."""
    if not _binding(identity):parts={k:_result(BLOCKED,'qualification_identity_missing') for k in ('C_Docker','S_kernel','B_runtime')}
    else:parts={'C_Docker':docker_state(docker,identity),'S_kernel':kernel_state(kernel,identity),'B_runtime':behavioral_state(behavior,identity)}
    states={p['status'] for p in parts.values()}
    status=FAIL if FAIL in states else BLOCKED if BLOCKED in states else PASS
    return {'status':status,'normalized_isolation_consistent':status==PASS,'network_isolation_verified':False,
            'scope':'normalized_only_not_operational_qualification','components':parts}
