"""Q3-NET legacy regressions + RNET-01--10; fixtures only, no Docker/network."""
import copy
import unittest
from pathlib import Path
import docker_network_qualification as q
import q3_evidence_harness as h

PASS,FAIL,BLOCKED=q.PASS,q.FAIL,q.BLOCKED


def fixture(virtual=False):
    i={'candidate_sha':'1'*40,'container_id':'a'*64,'image_id':'sha256:'+'b'*64,'session_id':'c'*64,
       'namespace_id':'net:[12345]','pid':42,'pid_start':1234,'observer_sha':'d'*64,'normalizer_sha':'e'*64,
       'adapter_sha':'f'*64,'probe_sha':'1'*64,'docker_sha':'2'*64,'started_ns':100,'ended_ns':10000,
       'staging_id':'3'*64,'staging_name':'synthetic-input','input_volume':'4'*64}
    ep=dict(EndpointID='',IPAddress='',Gateway='',GlobalIPv6Address='',IPv6Gateway='',MacAddress='',IPPrefixLen=0,GlobalIPv6PrefixLen=0)
    def bound(**fields):return {'identity':dict(i),'observed_ns':4000,'complete':True,**fields}
    host=dict(NetworkMode='none',Privileged=False,ReadonlyRootfs=True,Memory=1073741824,MemorySwap=1073741824,
              NanoCpus=1000000000,PidsLimit=64,IpcMode='none',PublishAllPorts=False,CgroupnsMode='private',
              CapAdd=None,Devices=[],DeviceRequests=None,DeviceCgroupRules=None,Binds=None,PortBindings={},ExtraHosts=None,Links=None,
              CapDrop=['ALL'],SecurityOpt=['no-new-privileges'],PidMode='',UTSMode='',UsernsMode='',
              RestartPolicy={'Name':'no','MaximumRetryCount':0},LogConfig={'Type':'none','Config':{}},
              VolumesFrom=[i['staging_name']+':ro'],Mounts=[],Tmpfs={k:'rw,noexec,nosuid,nodev,size=64m,mode=1777' for k in ('/tmp','/work')})
    docker=bound(inspect={'Id':i['container_id'],'Image':i['image_id'],'HostConfig':host,'NetworkSettings':{**ep,'Networks':{'none':dict(ep)},'Ports':None},
        'Config':{'User':'65534:65534','Healthcheck':{'Test':['NONE']}},'State':{'Running':True,'Pid':i['pid']},
        'Mounts':[{'Type':'volume','Name':i['input_volume'],'Driver':'local','Destination':'/input','RW':False}]})
    interfaces=[dict(index=1,name='lo',flags=0x10049,hardware_type=772,kind='loopback',operstate='unknown',addresses=['127.0.0.1','::1'])]
    if virtual:interfaces.append(dict(index=2,name='arbitrary-label',flags=0x80,hardware_type=776,kind='sit',operstate='down',addresses=[]))
    routes=[dict(family=4,destination='127.0.0.0/8',interface_index=1,gateway=None,type='local',table=255),
            dict(family=6,destination='::1/128',interface_index=1,gateway=None,type='local',table=255),
            dict(family=6,destination='::/0',interface_index=1,gateway=None,type='unreachable',table=255)]
    rules=[dict(family=f,priority=p,table=t,action='lookup') for f in (4,6) for p,t in ((0,255),(32766,254),(32767,253))]
    counts=[len(interfaces),1,1,1,2,3,3]
    dumps={k:dict(sequence=n+1,done=True,interrupted=False,error=0,lost=0,count=counts[n],uninterpreted=[]) for n,k in enumerate(q.DUMPS)}
    kernel=bound(interfaces=interfaces,routes=routes,rules=rules,coverage={'interfaces':'rtnetlink_all','addresses':'ipv4_ipv6_all','routes':'ipv4_ipv6_all_tables','rules':'ipv4_ipv6_all'},dumps=dumps)
    targets={};probes={}
    for n,(c,p,f) in enumerate(sorted(q.REQUIRED)):
        ident=p+str(f) if c=='external' or c=='dns' else c+'-'+p+str(f)
        addr=('127.0.0.1' if f==4 else '::1') if c=='loopback' else (f'10.77.{q.CLASSES.index(c)+1}.2' if f==4 else f'fd00:77:{q.CLASSES.index(c)+1}::2')
        target=dict(class_=c,protocol=p,family=f,address=addr,port=41000+n,receiver='receiver-'+c+str(f));target['class']=target.pop('class_')
        targets[ident]=target
        loop=c=='loopback'
        probe={'target':copy.deepcopy(target),'negative_attempted':True,'negative_result':'reachable' if loop else 'network_unreachable','negative_server_seen':loop}
        for j,phase in enumerate(('before','attempt','after')):
            ok=phase!='attempt' or loop
            time=(2500 if loop else 1100) if phase=='before' else 5000 if phase=='attempt' else 6000
            probe[phase]=dict(target=copy.deepcopy(target),challenge=format(n*3+j+1,'064x'),time_ns=time+n,received_time_ns=time+n+1,
                received=ok,reply=ok,capture_complete=True,receipt_sha256='5'*64)
        probes[ident]=probe
    behavior=bound(observer=i['observer_sha'],targets=targets,probes=probes,reconfiguration='denied_and_state_unchanged',alternate_channels='denied_and_state_unchanged')
    return i,docker,kernel,behavior


def raw_fixture():
    i,d,k,b=fixture(True)
    i['normalizer_sha']=h.normalizer_fingerprint()
    for record in (d,k,b):record['identity']=copy.deepcopy(i)
    def raw_at(t,**fields):return {'identity':copy.deepcopy(i),'observed_ns':t,**fields}
    runtime=raw_at(2200,inspect=d['inspect'])
    stage=copy.deepcopy(d['inspect']);stage.update(Id=i['staging_id'],Name='/'+i['staging_name'],State={'Running':False,'Pid':0,'Status':'created'})
    stage['Mounts'][0]['RW']=True;stage['HostConfig'].update(VolumesFrom=None,Tmpfs={},Mounts=[{'Type':'volume','Target':'/input','VolumeOptions':{'NoCopy':True}}])
    staging=raw_at(1800,inspect=stage)
    def dump(seq,rows):return [{'type':'begin','sequence':seq}]+[{'type':'item','sequence':seq,'row':r,'uninterpreted':[]} for r in rows]+[{'type':'done','sequence':seq,'interrupted':False,'error':0,'lost':0}]
    links=[{x:y for x,y in a.items() if x!='addresses'} for a in k['interfaces']]
    data={'link':links,'addr4':[{'index':1,'address':'127.0.0.1','family':4}],'addr6':[{'index':1,'address':'::1','family':6}]}
    for f in (4,6):
        for kind in ('route','rule'):data[kind+str(f)]=[r for r in k[kind+'s'] if r['family']==f]
    dumps={name:dump(n+1,data[name]) for n,name in enumerate(q.DUMPS)}
    process={'container_id':i['container_id'],'pid':i['pid'],'start_ticks':i['pid_start'],'namespace_id':i['namespace_id']}
    before=raw_at(2400,dumps=copy.deepcopy(dumps),process_before=process,process_after=process)
    after=raw_at(7000,dumps=copy.deepcopy(dumps),process_before=process,process_after=process)
    client=[];service=[];control='6'*64
    for ident,p in b['probes'].items():
        for phase in ('before','attempt','after'):
            r=p[phase];target=p['target'];source=i['container_id'] if phase=='attempt' or target['class']=='loopback' else control
            common=dict(target_id=ident,phase=phase,target=target,source_id=source,challenge=r['challenge'])
            client.append({**common,'time_ns':r['time_ns'],'attempted':True,'result':p['negative_result'] if phase=='attempt' else 'reachable','reply':r['reply']})
            service.append({**common,'time_ns':r['received_time_ns'],'received':r['received'],'reply':r['reply'],'capture_complete':True,'packets_lost':0})
    times=(500,1000,1500,2000,2400,5000,6000,7000,8000,8500,9000,9500)
    events=[]
    for phase,t in zip(h.PHASES,times):
        cid=i['staging_id'] if phase.startswith('staging_') else i['container_id'] if phase in ('runtime_started','runtime_removed','namespace_before','namespace_after','negative_attempts') else None
        events.append(dict(phase=phase,time_ns=t,container_id=cid))
    image={'Id':i['image_id'],'Os':'linux','Config':{'Entrypoint':['fixed-synthetic-probe']}}
    plan={x:i[x] for x in ('candidate_sha','session_id','image_id','observer_sha','normalizer_sha','adapter_sha','probe_sha','docker_sha')}
    plan.update(targets=b['targets'],control_client_id=control,docker_engine='synthetic-engine',docker_desktop='synthetic-desktop',image_config_sha=h.digest(h.encode(image['Config'])),observer_version='fixture',normalizer_version='fixture',adapter_version='fixture',probe_version='fixture')
    raw={'runtime-inspect.json':runtime,'staging-inspect.json':staging,'namespace-before.json':before,'namespace-after.json':after,
         'client-probes.json':raw_at(6900,receipts=client,reconfiguration=b['reconfiguration'],alternate_channels=b['alternate_channels']),
         'service-observations.json':raw_at(6900,receipts=service),'docker-events.json':raw_at(9600,events=events),
         'cleanup.json':raw_at(9700,containers={i['container_id']:'absent',i['staging_id']:'absent'},volume={'name':i['input_volume'],'state':'absent'},services_stopped=True,daemon_uncertain=False),
         'image-inspect.json':raw_at(600,inspect=image)}
    return i,plan,raw


def bundle(i,plan,raw):
    pb=h.encode(plan);rb={k:h.encode(v) if not isinstance(v,bytes) else v for k,v in raw.items()}
    mb=h.encode({'schema':1,'identity':i,'plan_sha256':h.digest(pb),'raw_sha256':{k:h.digest(v) for k,v in rb.items()}})
    return pb,h.digest(pb),mb,h.digest(mb),rb


class Q3NetworkTests(unittest.TestCase):
    def verdict(self,fields,status):
        r=q.evaluate(*fields);self.assertEqual(r['status'],status,r);self.assertIs(r['network_isolation_verified'],False)
        self.assertIs(r['normalized_isolation_consistent'],status==PASS);return r
    def offline(self,i,plan,raw,status):
        r=h.qualify_offline(*bundle(i,plan,raw));self.assertEqual(r['status'],status,r['components']);self.assertIs(r['network_isolation_verified'],False)
        self.assertEqual(r['operational_status'],FAIL if status==FAIL else BLOCKED);return r

    def test_q3_net_01_three_independent_evidence_classes(self):self.verdict(fixture(),PASS)
    def test_q3_net_02_identified_inactive_virtual_interface_not_by_name(self):
        f=fixture(True);self.verdict(f,PASS);f[2]['interfaces'][1]['name']='eth0';self.verdict(f,PASS)
        f[2]['interfaces'][1]['kind']='unknown';self.verdict(f,BLOCKED);f[2]['interfaces'][1]['name']='sit0';self.verdict(f,BLOCKED)
    def test_q3_net_03_external_network_route_or_interface_fail(self):
        for mutation in ('bridge','endpoint','address','up','route4','route6','gateway','reachable','packet'):
            with self.subTest(mutation=mutation):
                f=fixture(True)
                if mutation=='bridge':f[1]['inspect']['HostConfig']['NetworkMode']='bridge'
                elif mutation=='endpoint':f[1]['inspect']['NetworkSettings']['Networks']['none']['EndpointID']='present'
                elif mutation=='address':f[2]['interfaces'][1]['addresses']=['10.77.0.7']
                elif mutation=='up':f[2]['interfaces'][1]['flags']|=1
                elif mutation in ('route4','route6'):f[2]['routes'].append(dict(family=4 if mutation=='route4' else 6,destination='0.0.0.0/0' if mutation=='route4' else '::/0',interface_index=1,gateway=None,type='unicast',table=254))
                elif mutation=='gateway':f[2]['routes'][0]['gateway']='10.77.0.1'
                elif mutation=='reachable':f[3]['probes']['tcp4']['negative_result']='reachable'
                else:f[3]['probes']['dns6']['negative_server_seen']=True
                self.verdict(f,FAIL)
    def test_q3_net_04_missing_unknown_or_unbound(self):
        for n in range(4):
            f=list(fixture());f[n]=None;self.verdict(f,BLOCKED)
        for n,mut in [(1,lambda x:x['inspect']['NetworkSettings'].pop('IPAddress')),(2,lambda x:x['coverage'].update(routes='ipv4_only')),(2,lambda x:x['interfaces'][0].pop('flags')),(2,lambda x:x['interfaces'].clear()),(3,lambda x:x['probes'].pop('dns6')),(3,lambda x:x['probes']['udp4']['before'].update(received=False)),(3,lambda x:x['probes']['tcp4'].update(negative_attempted=1)),(3,lambda x:x['probes']['tcp4'].update(negative_result='connection_refused')),(3,lambda x:x.update(complete=1)),(3,lambda x:x['probes']['tcp4'].update(negative_server_seen=None)),(3,lambda x:x.update(observer='candidate_self_report')),(3,lambda x:x['identity'].update(session_id='9'*64))]:
            f=fixture();mut(f[n]);self.verdict(f,BLOCKED)
    def test_legacy_observation_does_not_establish_network(self):self.verdict((None,None,None,None),BLOCKED)
    def test_each_behavior_control_is_required(self):
        for ident in fixture()[3]['probes']:
            for phase in ('before','after'):
                for key in ('received','reply','capture_complete'):
                    f=fixture();f[3]['probes'][ident][phase][key]=False;self.verdict(f,BLOCKED)
            f=fixture();f[3]['probes'][ident]['negative_attempted']=False;self.verdict(f,BLOCKED)
    def test_confirmed_failure_takes_precedence_over_missing_other_evidence(self):
        f=list(fixture());f[1]['inspect']['HostConfig']['NetworkMode']='host';f[3]=None;self.verdict(f,FAIL)
    def test_rnet_01_privileged_inspect_fails(self):
        f=fixture();f[1]['inspect']['HostConfig']['Privileged']=True;self.verdict(f,FAIL)
    def test_rnet_02_caps_devices_mounts_namespaces_ports(self):
        for key,value in [('CapAdd',['NET_ADMIN']),('Devices',[{'PathOnHost':'/dev/net/tun'}]),('DeviceRequests',[{}]),('DeviceCgroupRules',['a *:* rwm']),('Binds',['/synthetic:/host']),('PidMode','host'),('IpcMode','host'),('UTSMode','host'),('UsernsMode','host'),('CgroupnsMode','host'),('PublishAllPorts',True),('PortBindings',{'80/tcp':[{}]}),('SecurityOpt',[]),('ReadonlyRootfs',False),('Memory',0),('MemorySwap',0),('NanoCpus',0),('PidsLimit',0),('RestartPolicy',{'Name':'always','MaximumRetryCount':0})]:
            with self.subTest(key=key):
                f=fixture();f[1]['inspect']['HostConfig'][key]=value;self.verdict(f,FAIL)
        f=fixture();f[1]['inspect']['Mounts'].append({'Type':'bind','Destination':'/var/run/docker.sock'});self.verdict(f,FAIL)
        f=fixture();f[1]['inspect']['Config']['Healthcheck']={'Test':['CMD','probe']};self.verdict(f,FAIL)
    def test_rnet_03_required_inspect_fields_missing(self):
        for key in fixture()[1]['inspect']['HostConfig']:
            f=fixture();del f[1]['inspect']['HostConfig'][key];self.verdict(f,BLOCKED)
        f=fixture();del f[1]['inspect']['Config']['Healthcheck'];self.verdict(f,BLOCKED)
        f=fixture();del f[1]['inspect']['HostConfig']['RestartPolicy']['Name'];self.verdict(f,BLOCKED)
    def test_rnet_04_incomplete_dump_and_loopback(self):
        for key in q.DUMPS:
            i,p,r=raw_fixture();r['namespace-before.json']['dumps'][key].pop();self.offline(i,p,r,BLOCKED)
        f=fixture();f[2]['interfaces'][0]['addresses']=[];self.verdict(f,BLOCKED)
        f=fixture();f[2]['interfaces'][0]['flags']&=~1;self.verdict(f,BLOCKED)
        f=fixture();f[2]['routes']=[];self.verdict(f,BLOCKED)
    def test_rnet_05_policy_and_uninterpreted_attributes(self):
        i,p,r=raw_fixture();r['namespace-before.json']['dumps']['rule4'][1]['row']['fwmark']=1;self.offline(i,p,r,BLOCKED)
        i,p,r=raw_fixture();r['namespace-after.json']['dumps']['route6'][1]['uninterpreted']=['RTA_MULTIPATH'];self.offline(i,p,r,BLOCKED)
        i,p,r=raw_fixture();r['namespace-after.json']['dumps']['route6'][1]['row']['nexthop']=7;self.offline(i,p,r,BLOCKED)
    def test_rnet_06_all_destination_classes_required(self):
        for cls in q.CLASSES:
            f=fixture();ids=[n for n,t in f[3]['targets'].items() if t['class']==cls]
            for n in ids:del f[3]['targets'][n];del f[3]['probes'][n]
            self.verdict(f,BLOCKED)
    def test_rnet_07_manifest_raw_session_pid_and_time_binding(self):
        i,p,r=raw_fixture();self.offline(i,p,r,PASS)
        for name,key,val in [('namespace-before.json','session_id','8'*64),('runtime-inspect.json','candidate_sha','9'*40),('namespace-after.json','observer_sha','8'*64),('namespace-after.json','pid_start',999)]:
            i,p,r=raw_fixture();r[name]['identity'][key]=val;self.offline(i,p,r,BLOCKED)
        i,p,r=raw_fixture();r['namespace-after.json']['process_after']['start_ticks']=999;self.offline(i,p,r,BLOCKED)
        i,p,r=raw_fixture();r['namespace-after.json']['observed_ns']=99999;self.offline(i,p,r,BLOCKED)
        a=list(bundle(*raw_fixture()));a[-1]['runtime-inspect.json']+=b' ';self.assertEqual(h.qualify_offline(*a)['status'],BLOCKED)
        a=list(bundle(*raw_fixture()));a[3]='0'*64;self.assertEqual(h.qualify_offline(*a)['status'],BLOCKED)
    def test_rnet_08_private_but_unapproved_target(self):
        i,p,r=raw_fixture();r['client-probes.json']['receipts'][0]['target']['address']='10.200.0.1';self.offline(i,p,r,BLOCKED)
    def test_rnet_09_failure_precedes_incomplete_inside_components(self):
        f=fixture();del f[1]['inspect']['HostConfig']['SecurityOpt'];f[1]['inspect']['HostConfig']['Privileged']=True;self.verdict(f,FAIL)
        f=fixture(True);f[2]['dumps'].pop('link');f[2]['interfaces'][1]['flags']|=1;self.verdict(f,FAIL)
        f=fixture();del f[3]['probes']['tcp4']['before'];f[3]['probes']['dns6']['attempt']['received']=True;self.verdict(f,FAIL)
        i,p,r=raw_fixture();r['client-probes.json']['receipts'].pop(0);next(x for x in r['service-observations.json']['receipts'] if x['target_id']=='dns6' and x['phase']=='attempt')['received']=True;self.offline(i,p,r,FAIL)
    def test_rnet_10_positive_control_wrong_endpoint(self):
        i,p,r=raw_fixture();x=next(x for x in r['service-observations.json']['receipts'] if x['phase']=='before');x['target']['port']+=1;self.offline(i,p,r,BLOCKED)
    def test_harness_duplicate_json_and_missing_cleanup_and_late_stage(self):
        i,p,r=raw_fixture();r['runtime-inspect.json']=b'{"Id":1,"Id":2}';self.offline(i,p,r,BLOCKED)
        i,p,r=raw_fixture();r['cleanup.json']['volume']['state']='present';self.offline(i,p,r,FAIL)
        i,p,r=raw_fixture();r['cleanup.json']['daemon_uncertain']=True;self.offline(i,p,r,BLOCKED)
        i,p,r=raw_fixture();r['docker-events.json']['events'].insert(4,{'phase':'staging_started','time_ns':2100,'container_id':i['staging_id']});self.offline(i,p,r,FAIL)
    def test_harness_missing_dump_does_not_mask_bound_gateway(self):
        i,p,r=raw_fixture();d=r['namespace-before.json']['dumps'];d.pop('rule4');d['route4'][1]['row']['gateway']='10.77.1.1';self.offline(i,p,r,FAIL)
    def test_evaluator_mutations_killed(self):
        # Compile in a separate namespace; never replace the product or publish mutants.
        source=Path(q.__file__).read_text(encoding='utf-8')
        cases=[("status=FAIL if FAIL in states else BLOCKED if BLOCKED in states else PASS","status=PASS",(None,None,None,None)),
               ("'NetworkMode':'none','Privileged':False","'NetworkMode':'bridge','Privileged':False",self._bridge()),
               ("elif (hw,iface['kind']) not in _VIRTUAL or iface['operstate']!='down':","elif False:",self._unidentified()),
               ("if flags&(1|64|65536) or iface['operstate']=='up' or addresses:","if False:",self._addressed()),
               ("if r['received'] is not True or r['reply'] is not True:f.block('positive_control_failed')","if False:f.block('positive_control_failed')",self._dead_control())]
        for old,new,fields in cases:
            with self.subTest(anchor=old):
                self.assertEqual(source.count(old),1);ns={};exec(compile(source.replace(old,new),'<synthetic-mutant>','exec'),ns)
                self.assertNotEqual(q.evaluate(*fields)['status'],PASS)
                self.assertEqual(ns['evaluate'](*fields)['status'],PASS)
    @staticmethod
    def _bridge():
        f=fixture();f[1]['inspect']['HostConfig']['NetworkMode']='bridge';return f
    @staticmethod
    def _unidentified():
        f=fixture(True);f[2]['interfaces'][1]['kind']='unknown';return f
    @staticmethod
    def _addressed():
        f=fixture(True);f[2]['interfaces'][1]['flags']|=1;return f
    @staticmethod
    def _dead_control():
        f=fixture();f[3]['probes']['udp4']['before']['received']=False;return f

if __name__=='__main__':unittest.main()
