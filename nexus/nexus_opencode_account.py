"""Optional automatic read-only Google metadata; never inference or billing writes."""
import hashlib
import json
import re
import subprocess
import time
import urllib.parse
import urllib.request

from aml import provider_budget
from nexus_provider_transport import Direct
from nexus_opencode_runtime import ProviderState


def _get(url, headers):
    req=urllib.request.Request(url,headers=headers)
    with urllib.request.build_opener(urllib.request.ProxyHandler({}),Direct()).open(req,timeout=5) as r:
        data=r.read(65537)
        if r.status!=200 or len(data)>65536:
            raise ValueError('metadata unavailable')
        return json.loads(data)


def _token(gcloud):
    return subprocess.check_output([str(gcloud),'auth','print-access-token','--quiet'],
        stderr=subprocess.DEVNULL,timeout=8).decode().strip()


class AccountReadiness:
    def __init__(self, raw, credential, authorized, gcloud, *, offline=False):
        self.raw,self.credential,self.authorized,self.gcloud=raw,credential,authorized,gcloud
        self.offline=offline
        self.cached=None
        self.key_hash=None

    def verify_send(self):
        # Never rely only on a cached account observation at send time.
        self.cached=None
        state=self()
        return state.free_only is True and not state.diagnostic and state.authenticated is True and state.model_verified is True

    def __call__(self):
        now=time.time()
        def unknown(code):
            return ProviderState(False,False,False,False,None,0,time.time()+1,
                quota_source='UNKNOWN',availability_source='NOT_OBSERVED',diagnostic=code)
        try:
            if self.offline:
                return unknown('ACCOUNT_METADATA_NOT_RUN_OFFLINE')
            if self.raw.get('metadata_authorized') is not True:
                return unknown('ACCOUNT_METADATA_NOT_AUTHORIZED')
            if not self.authorized():
                return unknown('HOST_AUTHORITY_REVOKED')
            project=self.raw['google_project_number']
            model=self.raw['model']
            key=self.credential()
            if not isinstance(project,str) or not re.fullmatch(r'[0-9]{6,20}',project) or not key or any(c in key for c in '\r\n'):
                return unknown('ACCOUNT_OR_KEY_INVALID')
            fingerprint=hashlib.sha256(key.encode()).hexdigest()
            if self.cached and self.key_hash==fingerprint and self.cached.expires>now:
                return self.cached
            token=_token(self.gcloud)
            if not token or any(c in token for c in '\r\n'):
                return unknown('ACCOUNT_OAUTH_UNAVAILABLE')
            headers={'Authorization':'Bearer '+token}
            match=_get('https://apikeys.googleapis.com/v2/keys:lookupKey?'+urllib.parse.urlencode({'keyString':key}),headers)
            parent='projects/'+project+'/locations/global'
            if match.get('parent')!=parent or not str(match.get('name','')).startswith(parent+'/keys/'):
                return unknown('KEY_PROJECT_MISMATCH')
            if not self.authorized():
                return unknown('HOST_AUTHORITY_REVOKED')
            billing=_get('https://cloudbilling.googleapis.com/v1/projects/'+project+'/billingInfo',headers)
            if (billing.get('billingEnabled') is not False or billing.get('billingAccountName')!=''
                    or not billing.get('projectId') or billing.get('name')!='projects/'+billing['projectId']+'/billingInfo'):
                return unknown('BILLING_LINKED_OR_UNKNOWN')
            if not self.authorized():
                return unknown('HOST_AUTHORITY_REVOKED')
            meta=_get('https://generativelanguage.googleapis.com/v1beta/models/'+model,{'x-goog-api-key':key})
            if meta.get('name')!='models/'+model or 'generateContent' not in meta.get('supportedGenerationMethods',[]):
                return unknown('MODEL_METADATA_UNVERIFIED')
            # This is local maximum allowance, not remaining provider quota.
            # Unlinked billing is observed; generation availability is not.
            cap=provider_budget.limits()['gemini'][provider_budget.PROBE_NAMES[model]]['rpd']
            if type(cap) is not int or cap<0 or not self.authorized() or self.credential()!=key:
                return unknown('LOCAL_CAP_OR_AUTHORITY_UNAVAILABLE')
            self.cached=ProviderState(True,True,True,True,cap,0,now+30,
                quota_source='LOCAL_CAP_ONLY',availability_source='MODEL_METADATA_ONLY')
            self.key_hash=fingerprint
            return self.cached
        except Exception:
            return unknown('ACCOUNT_METADATA_UNAVAILABLE')
