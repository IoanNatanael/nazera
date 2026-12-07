"""Independent offline session recorder and bounded observation state machine.

The adapter, collector and controlled service observers are separate trusted
inputs. This module cannot start Docker or network services. The target-PC
adapter and observation barrier must be qualified before operational use.
"""
from q3_evidence_harness import PHASES,RAW_FILES,MAX_RAW,digest,encode,strict_json,qualify_offline
from docker_network_qualification import _binding
import time

class SessionRecorder:
    def __init__(self,approved_plan,approved_sha,identity,*,clock=time.monotonic,stop=lambda:False,seconds=120):
        if digest(approved_plan)!=approved_sha or not _binding(identity):raise ValueError('unapproved session')
        if type(seconds) is not int or not 1<=seconds<=180:raise ValueError('bounded session deadline required')
        plan=strict_json(approved_plan)
        for k in ('candidate_sha','session_id','image_id','observer_sha','normalizer_sha','adapter_sha','probe_sha','docker_sha'):
            if plan.get(k)!=identity[k]:raise ValueError('session identity mismatch')
        self.plan=bytes(approved_plan);self.plan_sha=approved_sha;self.identity=dict(identity)
        self.clock=clock;self.stop=stop;self.deadline=clock()+seconds
        self.events=[];self.raw={};self.aborted=False

    def _active(self):
        if self.aborted or self.stop() or self.clock()>=self.deadline:
            self.aborted=True;raise RuntimeError('session aborted or expired')

    def advance(self,phase,observed_ns,container_id=None):
        self._active();index=len(self.events)
        if index>=len(PHASES) or PHASES[index]!=phase:raise ValueError('unexpected phase')
        if type(observed_ns) is not int or not self.identity['started_ns']<=observed_ns<=self.identity['ended_ns'] or (self.events and observed_ns<=self.events[-1]['time_ns']):raise ValueError('invalid phase time')
        expected=self.identity['staging_id'] if phase.startswith('staging_') else self.identity['container_id'] if phase in ('runtime_started','runtime_removed','namespace_before','namespace_after','negative_attempts') else None
        if container_id!=expected:raise ValueError('phase identity mismatch')
        self.events.append(dict(phase=phase,time_ns=observed_ns,container_id=container_id))

    def record(self,name,raw):
        self._active()
        if name not in RAW_FILES or name in self.raw or not isinstance(raw,bytes) or len(raw)>MAX_RAW:raise ValueError('invalid/duplicate evidence')
        strict_json(raw) # no defaults or normalization before retaining raw bytes
        self.raw[name]=raw

    def seal(self):
        self._active()
        if len(self.events)!=len(PHASES) or set(self.raw)!=set(RAW_FILES):raise ValueError('incomplete session')
        raw_events=strict_json(self.raw['docker-events.json'])
        if raw_events.get('events')!=self.events:raise ValueError('event recorder mismatch')
        manifest=encode({'schema':1,'identity':self.identity,'plan_sha256':self.plan_sha,'raw_sha256':{k:digest(v) for k,v in self.raw.items()}})
        # The independent observer retains and approves this manifest hash.
        # Returning it does not establish independence of the calling adapter.
        return manifest,digest(manifest),dict(self.raw)
