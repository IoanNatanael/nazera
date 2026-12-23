"""Host bridge for the existing M149 runtime. No independent executor or router."""
from dataclasses import asdict, replace
import hashlib
import base64
import json
import math
import os
from pathlib import Path
import re
import shutil
import select
import stat
import subprocess
import sys
import threading
import time

from aml.provider_budget import default_budget_path, PROBE_NAMES, ProbeBudget
from nexus_opencode_attempt import Attempt
from nexus_opencode_project import REPO, HEX, ID, Request, Result, RelayFailure, _valid_branch, valid_repo
from nexus_opencode_gemini_relay import gemini_relay
from nexus_opencode_runtime import HostConfig, ProviderState, run_task, readiness
from nexus_opencode_workspace import valid_source_branch, validate_path
from nexus_opencode_local_publish import github_publisher
from nexus_opencode_mirror import refresh_mirror
from nexus_redaction import redact_obj, redact_secrets

# A single supported metadata form embedded in the already validated mandate.
# It is not a permission grant. Host configuration independently authorizes it.
MARKER = "NEXUS_ENGINEERING:"
FIELDS = {"repo", "source_ref", "source_commit", "source_path", "source_blob",
          "work_branch", "delivery", "tests", "refresh_source"}
MAX_REPORT = 32000
# Trusted parent launch metadata; never taken from job/prompt fields.
_WINDOWS_LEDGER_BINDING = None


class HostBlocked(ValueError):
    def __init__(self, code, fallback=False):
        super().__init__(code)
        self.code, self.fallback = code, fallback


def blocked(code, fallback=False, *, effect="NONE", status="BLOCKED", **evidence):
    return Result(status, effect, fallback, code, evidence=evidence, version="2.0")


def mandate(m):
    """Parse only one explicit JSON line, not arbitrary instructions or URLs."""
    if m.get("scope") != "LOCAL_AND_GIT":
        raise HostBlocked("SCOPE_NOT_LOCAL_ENGINEERING")
    prompt = m.get("prompt", "")
    rows = [s[len(MARKER):].strip() for s in prompt.splitlines()
            if s.startswith(MARKER)]
    if len(rows)>1:
        raise HostBlocked("COORDINATOR_SOURCE_CONTRACT_INVALID")
    if not rows:
        # Supported human-readable mandate fields, exact labels only. No
        # guessing from ambiguous prose, branch URLs or commit abbreviations.
        labels={
            "repo":"repo","repository":"repo",
            "source ref":"source_ref","source branch":"source_ref",
            "ramura sursa":"source_ref","ramura sursă":"source_ref",
            "source commit":"source_commit","commit sursa":"source_commit",
            "commit sursă":"source_commit","source path":"source_path",
            "fisier sursa":"source_path","fișier sursă":"source_path",
            "work branch":"work_branch","ramura autorizata":"work_branch",
            "ramura autorizată":"work_branch","delivery":"delivery",
            "livrare":"delivery","tests argv":"tests","refresh source":"refresh_source",
        }
        fields={}
        for line in prompt.splitlines():
            line=line.strip().lstrip("#-* ").replace("**","").replace(chr(96),"")
            label,sep,value=line.partition(":")
            key=labels.get(label.strip().casefold())
            if not sep or not key or not value.strip():
                continue
            if key in fields:
                raise HostBlocked("COORDINATOR_SOURCE_CONTRACT_INVALID")
            try:
                fields[key]=json.loads(value.strip()) if key in ("tests","refresh_source") else value.strip()
            except ValueError:
                raise HostBlocked("COORDINATOR_SOURCE_CONTRACT_INVALID") from None
        if "source_ref" not in fields:
            raise HostBlocked("COORDINATOR_SOURCE_CONTRACT_REQUIRED")
        # A prose label for authorized branch alone is not consent to publish.
        rows=[json.dumps(fields)]
    def unique(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError("duplicate key")
            out[k] = v
        return out
    try:
        data = json.loads(rows[0], object_pairs_hook=unique)
        if not isinstance(data, dict) or set(data) - FIELDS:
            raise ValueError("fields")
        repo = data.get("repo", REPO)
        ref = data.get("source_ref")
        commit = data.get("source_commit", "")
        path = data.get("source_path", "")
        blob = data.get("source_blob", "")
        delivery = data.get("delivery", "LOCAL")
        work = data.get("work_branch", "")
        tests = data.get("tests", [])
        refresh = data.get("refresh_source", False)
        if (not valid_repo(repo) or not valid_source_branch(ref) or (commit and not HEX.fullmatch(commit))
                or (blob and (not path or not HEX.fullmatch(blob)))
                or delivery not in ("LOCAL", "GIT") or type(refresh) is not bool
                or (refresh and not commit) or (delivery == "GIT" and not work)
                or not isinstance(tests, list) or len(tests) > 16
                or any(not isinstance(cmd, list) or not cmd or len(cmd)>32
                       or any(not isinstance(a,str) or not a or "\0" in a or len(a)>4096
                              for a in cmd) for cmd in tests)):
            raise ValueError("invalid mandate")
        if path:
            validate_path(path)
        # LOCAL uses an isolated destination, never an implicit remote ref.
        if not work:
            mid = m.get("id", "")
            if not ID.fullmatch(mid):
                raise ValueError("mission id")
            work = "candidate/nexus-local/" + mid.lower()
        if not _valid_branch(work):
            raise ValueError("protected destination")
        return dict(repo=repo, source_ref=ref, source_commit=commit, source_path=path,
                    source_blob=blob, work_branch=work, delivery=delivery,
                    tests=tests, refresh_source=refresh)
    except (ValueError, TypeError, KeyError):
        raise HostBlocked("COORDINATOR_SOURCE_CONTRACT_INVALID") from None


def _private_file(path):
    path = Path(path)
    if not path.is_absolute() or path.is_symlink() or not path.is_file():
        raise HostBlocked("HOST_TRUST_FILE_MISSING")
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o022:
        raise HostBlocked("HOST_TRUST_FILE_WRITABLE")
    if hasattr(os,"getuid") and info.st_uid not in (0, os.getuid()):
        raise HostBlocked("HOST_TRUST_FILE_OWNER")
    return path.resolve(strict=True)


def _json_file(path):
    p = _private_file(path)
    if p.stat().st_size > 65536:
        raise HostBlocked("HOST_CONFIG_INVALID")
    return p, json.loads(p.read_text(encoding="utf-8"))


def _digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class CombinedCancel:
    def __init__(self, *checks):
        self.checks = checks
    def is_set(self):
        try:
            return any(check() for check in self.checks)
        except Exception:
            return True


def _under(path, root):
    return path == root or path.is_relative_to(root)


def _host_config(config_path, spec, job, cancel, *, offline=False):
    """Build concrete M149 HostConfig from external, host-owned config.

    The external policy executable and readiness observation are trust inputs,
    not model-generated booleans. No automatic installation or provider probe.
    """
    path, raw = _json_file(config_path)
    if (not isinstance(raw,dict) or not valid_repo(raw.get("repo"))
            or raw.get("standing_project_authority") is not True
            or raw.get("free_only") is not True):
        raise HostBlocked("PROJECT_AUTHORITY_OR_FREE_ONLY_UNVERIFIED")
    target_repo = (spec or {}).get("repo") or raw["repo"]
    extra_repos = raw.get("repos") if isinstance(raw.get("repos"), dict) else {}
    if target_repo == raw["repo"]:
        mirror_path = (extra_repos.get(target_repo) or {}).get("mirror") or raw["mirror"]
    elif target_repo in extra_repos and isinstance(extra_repos[target_repo], dict) and extra_repos[target_repo].get("mirror"):
        mirror_path = extra_repos[target_repo]["mirror"]
    else:
        raise HostBlocked("PROJECT_REPO_NOT_CONFIGURED")
    initial = _digest(path)
    roots = {
        "mirror": Path(mirror_path).resolve(strict=True),
        "workspace_root": Path(raw["workspace_root"]).resolve(strict=True),
        "evidence_root": Path(raw["evidence_root"]).resolve(strict=True),
    }
    if any(not p.is_dir() for p in roots.values()):
        raise HostBlocked("HOST_PROJECT_PATHS_MISSING")
    if any(_under(a,b) or _under(b,a) for k,a in roots.items()
           for j,b in roots.items() if k != j):
        raise HostBlocked("HOST_PROJECT_PATHS_OVERLAP")
    def outside(p):
        return not any(_under(p, root) for root in roots.values())
    try:
        cli = _private_file(raw["cli"])
    except (HostBlocked, KeyError):
        raise HostBlocked("OPENCODE_CLI_UNAVAILABLE",True) from None
    builtin = raw.get("policy_mode")=="STANDING_LOCAL_V1"
    automatic = raw.get("provider_mode")=="ACCOUNT_METADATA_V1"
    if builtin:
        import nexus_opencode_policy as policy_module
        policy = _private_file(Path(policy_module.__file__).resolve())
    else:
        policy = _private_file(raw["policy_program"])
    observation = None
    account_module_path = gcloud = None
    if automatic:
        import nexus_opencode_account as account_module
        account_module_path = _private_file(Path(account_module.__file__).resolve())
        gcloud = _private_file(raw["gcloud"])
        if (_digest(account_module_path)!=raw["account_sha256"] or
                _digest(gcloud)!=raw["gcloud_sha256"] or not os.access(gcloud,os.X_OK)):
            raise HostBlocked("ACCOUNT_METADATA_INTEGRITY")
        if raw.get("billing_lock_confirmed") is not True:
            raise HostBlocked("DEDICATED_NONBILLABLE_PROJECT_REQUIRED")
    else:
        try:
            observation = _private_file(raw["provider_observation"])
        except (HostBlocked, KeyError):
            raise HostBlocked("PROVIDER_OBSERVATION_UNAVAILABLE") from None
    stop = Path(raw["stop_file"])
    pause = Path(raw["pause_file"])
    if not stop.is_absolute() or not pause.is_absolute():
        raise HostBlocked("EXTERNAL_STOP_CONFIG_INVALID")
    stop,pause=stop.resolve(),pause.resolve()
    keyfile = _private_file(raw["gemini_key_file"]) if raw.get("gemini_key_file") else None
    budget = Path(raw.get("budget_db") or default_budget_path()).resolve()
    if (not all(outside(p) for p in (path,cli,policy,observation,stop,pause,budget,account_module_path,gcloud) if p is not None)
            or (keyfile and not outside(keyfile))):
        raise HostBlocked("HOST_TRUST_BOUNDARY")
    if (_digest(cli) != raw["cli_sha256"] or _digest(policy) != raw["policy_sha256"]
            or not os.access(cli,os.X_OK) or (not builtin and not os.access(policy,os.X_OK))):
        raise HostBlocked("HOST_CLI_OR_POLICY_INTEGRITY")
    if spec is not None and (not Path("/usr/bin/bwrap").is_file() or os.name != "posix"):
        raise HostBlocked("ISOLATION_UNAVAILABLE", True)
    if spec is not None:
        try:
            actual_version=subprocess.check_output([str(cli),"--version"],
                env={"PATH":os.defpath},cwd=policy.parent,stderr=subprocess.DEVNULL,timeout=5).decode().strip()
        except (OSError,subprocess.SubprocessError):
            raise HostBlocked("OPENCODE_CLI_UNAVAILABLE",True) from None
        if actual_version!=raw["cli_version"]:
            raise HostBlocked("OPENCODE_VERSION_MISMATCH")
    default_model = raw["model"]
    allowed_models = raw.get("allowed_models")
    if allowed_models is None:
        allowed_set = {default_model}
    elif isinstance(allowed_models, list) and all(isinstance(x, str) and x in PROBE_NAMES for x in allowed_models):
        allowed_set = set(allowed_models) | {default_model}
    else:
        raise HostBlocked("HOST_CONFIG_INVALID")
    req_model = job.get("model")
    if req_model in (None, "", "default"):
        model = default_model
    elif req_model in allowed_set:
        model = req_model
    else:
        raise HostBlocked("EXPLICIT_MODEL_MISMATCH")
    cap = raw["max_calls"]
    expiry = min(float(raw["authority_expires"]), float(job["deadline"]))
    if not math.isfinite(expiry) or expiry<=time.time():
        raise HostBlocked("PROJECT_AUTHORITY_OR_DEADLINE_EXPIRED")
    if (model not in PROBE_NAMES or type(cap) is not int or not 1<=cap<=40):
        raise HostBlocked("HOST_CONFIG_INVALID")
    sources = raw.get("source_refs", ["*"])
    if not isinstance(sources,list) or (spec is not None and "*" not in sources and spec["source_ref"] not in sources):
        raise HostBlocked("SOURCE_NOT_AUTHORIZED")
    work_branch = spec["work_branch"] if spec is not None else ""
    prefixes = raw.get("work_branch_prefixes", [])
    if spec is not None and (not isinstance(prefixes,list) or not any(
            isinstance(p,str) and p.startswith(("candidate/", "lab/")) and p.endswith("/")
            and work_branch.startswith(p) for p in prefixes)):
        raise HostBlocked("WORK_BRANCH_NOT_AUTHORIZED")
    combined = CombinedCancel(cancel.is_set, stop.exists, pause.exists)
    from nexus_ledger_bridge import WindowsLedger, require_native_ledger
    try:
        quota_bridge = (WindowsLedger(_WINDOWS_LEDGER_BINDING,budget,combined,expiry,tuple(roots.values()))
                        if _WINDOWS_LEDGER_BINDING is not None else None)
        if quota_bridge is None:
            require_native_ledger(budget)
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        raise HostBlocked('WINDOWS_NATIVE_LEDGER_REQUIRED') from None
    def authorized():
        try:
            return (not combined.is_set() and time.time()<expiry
                    and _digest(_private_file(path))==initial
                    and _digest(_private_file(policy))==raw["policy_sha256"]
                    and (not automatic or (_digest(_private_file(account_module_path))==raw["account_sha256"]
                                           and _digest(_private_file(gcloud))==raw["gcloud_sha256"])))
        except Exception:
            return False
    def read_credential():
        if keyfile:
            p = _private_file(keyfile)
            if p.stat().st_mode & 0o077:
                return ""
            return p.read_text(encoding="utf-8").strip()
        return os.environ.get("GEMINI_API_KEY","").strip()
    bound_key = read_credential()
    def credential():
        return bound_key if read_credential()==bound_key else ""
    standing = policy_module.StandingPolicy(raw,spec,roots,authorized,credential) if builtin else None
    def checked_policy(action, *args, data=None):
        if not authorized():
            return False
        if standing is not None:
            if action in ("project","text"):
                return standing.project()
            if action=="refresh":
                return standing.refresh()
            if action=="clone":
                return standing.clone(*args)
            if action=="data":
                return standing.data(data)
            if action=="publish":
                return standing.publish()
            if action=="candidate":
                return standing.candidate(*args)
            return False  # no local grant for remote publication
        try:
            res = subprocess.run([str(policy), action, *map(str,args)],
                                 input=data, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, env={"PATH":os.defpath},
                                 cwd=policy.parent, timeout=5)
            return res.returncode==0 and authorized()
        except (OSError,subprocess.SubprocessError):
            return False
    if combined.is_set():
        raise HostBlocked("STOP_OR_PAUSE")
    if builtin and spec is not None and spec["delivery"]=="GIT" and raw.get("allow_git_delivery") is not True:
        raise HostBlocked("GIT_DELIVERY_REQUIRES_SCOPED_BROKER")
    if not (checked_policy("project",target_repo,spec["source_ref"],work_branch,spec["delivery"])
            if spec is not None else checked_policy("text",target_repo)):
        raise HostBlocked("PROJECT_POLICY_DENIED")
    if not credential():
        raise HostBlocked("MISSING_API_KEY")
    def legacy_provider_state():
        try:
            if not credential():
                raise ValueError("credential changed")
            _, obs = _json_file(observation)
            if obs.get("repo") != REPO or obs.get("model") != model:
                raise ValueError("observation scope")
            # Must be supplied by an independent trusted service, not by NEXUS
            # local token counts or a user/model assertion in the mandate.
            return ProviderState(obs["free_only"], obs["authenticated"],
                                 obs["model_verified"], obs["reachable"],
                                 obs["remaining"],obs["reserve"],float(obs["expires"]),
                                 float(obs.get("cooldown_until",0)))
        except Exception:
            return ProviderState(False,False,False,False,None,0,0)
    provider_state = (account_module.AccountReadiness(raw,credential,authorized,gcloud,offline=offline)
                      if automatic else legacy_provider_state)
    def askpass(name):
        p = _private_file(raw[name])
        if not outside(p) or not os.access(p,os.X_OK):
            raise HostBlocked("HOST_CREDENTIAL_SCOPE")
        return p
    read_askpass = None
    if spec is not None and spec["refresh_source"]:
        if raw.get("allow_refresh") is not True:
            raise HostBlocked("SOURCE_REFRESH_NOT_AUTHORIZED")
        read_askpass = askpass("read_askpass")
    def refresh():
        if read_askpass is None:
            return
        refresh_mirror(roots["mirror"],spec["source_ref"],spec["source_commit"],
                       askpass=read_askpass,
                       ready=lambda: checked_policy("refresh",target_repo,spec["source_ref"]),
                       deadline=expiry,cancel=combined,repo=target_repo)
    publish = None
    if spec is not None and spec["delivery"]=="GIT":
        if raw.get("allow_git_delivery") is not True:
            raise HostBlocked("GIT_DELIVERY_NOT_AUTHORIZED")
        publish = github_publisher(
            work_branch, askpass=askpass("write_askpass"),
            ready=lambda: checked_policy("publish",target_repo,work_branch),
            candidate_allowed=lambda root,base,head: checked_policy("candidate",root,base,head),
            allow_create=raw.get("allow_create_branch") is True,
            repo=target_repo)
    conf = HostConfig(roots["mirror"],roots["workspace_root"],roots["evidence_root"],
                      budget,cli,raw["cli_sha256"],raw["cli_version"],model,cap,expiry,
                      authorized,provider_state,
                      lambda root,base: checked_policy("clone",root,base),
                      lambda text: checked_policy("data",data=text.encode()),
                      credential,publish,work_branch,tuple(sources),
                      provider_state.verify_send if automatic else None,quota_bridge)
    return conf, combined, refresh


def _source_pin(conf,spec,cancel):
    if cancel.is_set():
        raise HostBlocked("STOP_OR_PAUSE")
    ref = "refs/heads/" + spec["source_ref"]
    try:
        bare = subprocess.check_output(["git","--git-dir",str(conf.mirror),"rev-parse","--is-bare-repository"],
                     env={"PATH":os.defpath,"GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":os.devnull},
                     stderr=subprocess.DEVNULL,timeout=10).decode().strip()
        if bare!="true":
            raise HostBlocked("BARE_MIRROR_REQUIRED")
        actual = subprocess.check_output(
            ["git","-c","core.hooksPath="+os.devnull,"--git-dir",str(conf.mirror),
             "show-ref","--verify","--hash",ref],env={"PATH":os.defpath,
             "GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":os.devnull},
            stderr=subprocess.DEVNULL,timeout=10).decode().strip()
    except (OSError,subprocess.SubprocessError):
        raise HostBlocked("SOURCE_REF_NOT_FOUND") from None
    if not HEX.fullmatch(actual) or (spec["source_commit"] and actual!=spec["source_commit"]):
        raise HostBlocked("SOURCE_MOVED")
    return actual


def _summary(conf,journal,result,workspace):
    """Bounded actual sanitized journal excerpts, not generated test assertions."""
    evidence = dict(result.evidence,attempt_key=journal.key,
                    evidence_path=str(journal.path),workspace_path=str(workspace))
    events = journal.path/"events.jsonl"
    snippets=[]
    if events.is_file():
        if events.stat().st_size > 8_000_000:
            evidence["report_excerpt"]="EVIDENCE_SIZE_LIMIT"
        else:
            raw=events.read_bytes()
            expected=result.evidence.get("events_sha256")
            if not expected or hashlib.sha256(raw).hexdigest()!=expected:
                return blocked("EVIDENCE_HASH_MISMATCH",effect="UNKNOWN",status="UNCERTAIN",
                               attempt_key=journal.key,evidence_path=str(journal.path),
                               workspace_path=str(workspace))
            for line in raw.splitlines():
                event=json.loads(line)
                if event.get("kind") in ("source","test","cli_exit","cli_output","delta","withheld"):
                    snippets.append(event)
            # Keep metadata for all tests, bounded text excerpts; exact full
            # sanitized journal remains available to the evidence consumer.
            out=[]
            remaining=MAX_REPORT
            for event in snippets:
                e=dict(event)
                body=e.pop("output",None)
                if isinstance(body,str):
                    cap=min(1500 if e.get("kind")=="cli_output" else 3500,max(0,remaining))
                    e["output_excerpt"]=body[:cap]
                    e["report_truncated"]=len(body)>cap
                    remaining-=cap
                out.append(e)
            evidence["observations"]=out
    return replace(result,evidence=evidence)


ELIGIBLE_NO_EFFECT = {"PROVIDER_UNAVAILABLE","QUOTA_COOLDOWN","DAILY_LIMIT",
                      "RPM_LIMIT","TPM_LIMIT","ISOLATION_UNAVAILABLE"}


def _request(job,conf,spec,workspace,pin):
    return Request(job["mission_id"],job["attempt_id"],spec.get("repo", REPO),workspace,spec["work_branch"],
                   job["prompt"],job["deadline"],conf.max_calls,
                   source_ref=spec["source_ref"],source_commit=pin,
                   source_path=spec["source_path"],source_blob=spec["source_blob"],
                   delivery=spec["delivery"],tests=tuple(tuple(c) for c in spec["tests"]))


def _text_response(reply):
    raw=base64.b64decode(reply["body"],validate=True)
    parts=[]
    done=False
    for line in raw.splitlines():
        if not line.startswith(b"data:"):
            continue
        data=line[5:].strip()
        if data==b"[DONE]":
            done=True
            continue
        obj=json.loads(data)
        for choice in obj.get("choices",[]):
            delta=choice.get("delta",{})
            if delta.get("tool_calls") or delta.get("function_call"):
                raise ValueError("unexpected tool call")
            value=delta.get("content")
            if isinstance(value,str):
                parts.append(value)
    answer="".join(parts).strip()
    if not done or not answer:
        raise ValueError("incomplete text stream")
    return answer


def _execute_text(job,conf,combined,config_path):
    """Same Gemini transport and quota guard, without CLI/tools or repo access."""
    journal=Attempt(conf.evidence_root,job["mission_id"],job["attempt_id"])
    ident={"mode":"TEXT","request_sha256":hashlib.sha256(json.dumps(
        job,sort_keys=True,ensure_ascii=False).encode()).hexdigest()}
    evidence={"attempt_key":journal.key,"evidence_path":str(journal.path),
              "delivery":"TEXT_ONLY","engineering_executed":False}
    if not journal.claim(ident):
        from nexus_opencode_recovery import recover
        return recover(job,config_path)
    state=conf.provider_state()
    evidence.update(quota_source=state.quota_source,availability_source=state.availability_source,
                    remote_remaining_verified=False)
    reason=readiness(conf,state)
    if combined.is_set():
        result=blocked("STOP_OR_PAUSE",status="CANCELLED",**evidence)
    elif reason:
        result=blocked(reason,reason in ELIGIBLE_NO_EFFECT,**evidence)
    else:
        def ready():
            current=conf.provider_state()
            return (conf.authorized() and current.expires>time.time()
                    and current.free_only is True and current.authenticated is True
                    and current.model_verified is True and current.reachable is True
                    and current.cooldown_until<=time.time()
                    and type(current.remaining) is int and type(current.reserve) is int
                    and 0<=current.reserve<current.remaining)
        relay=gemini_relay(budget=ProbeBudget(conf.budget_db) if conf.quota_bridge is None else None,mission_key=job["mission_id"],
                           model=conf.model,remaining=state.remaining,reserve=state.reserve,
                           cap=1,free_ready=ready,data_allowed=conf.data_allowed,
                           credential=conf.credential,cancel=combined,before_send=conf.provider_send_ready,ledger=conf.quota_bridge)
        try:
            response=relay({"model":conf.model,"stream":True,"messages":[
                {"role":"system","content":"Text only. No tools, repository, or actual execution. Do not claim any."},
                {"role":"user","content":job["prompt"]}]},conf.expires)
            answer=redact_secrets(_text_response(response))
            key=conf.credential()
            if key:
                answer=answer.replace(key,"[REDACTED]")
            if conf.data_allowed(answer) is not True:
                raise ValueError("response data policy")
            if answer.upper().startswith(("BLOCKED","UNCERTAIN","CLARIFY")):
                result=Result("FAILED","CONFIRMED",False,"TEXT_ONLY_PARTIAL",
                              conf.model,calls=1,evidence=dict(evidence,text=answer[:MAX_REPORT],
                              text_truncated=len(answer)>MAX_REPORT),version="2.0")
            else:
                result=Result("SUCCESS","CONFIRMED",False,"TEXT_ONLY_RESPONSE",
                              conf.model,calls=1,evidence=dict(evidence,text=answer[:MAX_REPORT],
                              text_truncated=len(answer)>MAX_REPORT),version="2.0")
        except RelayFailure as exc:
            if exc.diagnostic:
                evidence["provider_error"] = exc.diagnostic
            # Relay may already have reserved/sent; never retry based on a
            # provider error without independent no-effect evidence.
            result=Result("CANCELLED" if combined.is_set() else "UNCERTAIN","UNKNOWN",False,
                          exc.code,conf.model,calls=1,evidence=evidence,version="2.0")
        except Exception:
            result=blocked("TEXT_TRANSPORT_UNKNOWN",effect="UNKNOWN",status="UNCERTAIN",**evidence)
    try:
        journal.finish(result)
    except Exception:
        return blocked("ATTEMPT_RESULT_PERSISTENCE_FAILED",effect="UNKNOWN",status="UNCERTAIN",**evidence)
    return result


def execute_host(job,config_path,cancel):
    """Native Linux/WSL trusted runtime. Never infer readiness from model text."""
    try:
        if not ID.fullmatch(job["mission_id"]) or not ID.fullmatch(job["attempt_id"]):
            raise HostBlocked("INVALID_ATTEMPT")
        mode=job.get("mode","ENGINEERING")
        if mode not in ("ENGINEERING","TEXT"):
            raise HostBlocked("INVALID_EXECUTION_MODE")
        if mode=="TEXT":
            if MARKER in job["prompt"] or job["scope"] not in ("LOCAL_AND_GIT","REVIEW","DOCUMENTATION"):
                raise HostBlocked("TEXT_SCOPE_MISMATCH")
            spec=None
        else:
            spec=mandate(dict(id=job["mission_id"],scope=job["scope"],prompt=job["prompt"]))
        from nexus_opencode_recovery import recover
        # A durable existing attempt is historical evidence, not a new job.
        _, raw = _json_file(config_path)
        existing = Attempt(Path(raw["evidence_root"]),job["mission_id"],job["attempt_id"])
        if existing.path.exists() or existing.path.is_symlink():
            return recover(job,config_path)
        conf,combined,refresh=_host_config(config_path,spec,job,cancel)
        if combined.is_set():
            return blocked("STOP_OR_PAUSE",status="CANCELLED")
        if mode=="TEXT":
            return _execute_text(job,conf,combined,config_path)
        journal=Attempt(conf.evidence_root,job["mission_id"],job["attempt_id"])
        workspace=conf.workspace_root/journal.key
        if journal.path.exists():
            return recover(job,config_path)
        state=conf.provider_state()
        reason=readiness(conf,state)
        if reason:
            return blocked(reason,reason in ELIGIBLE_NO_EFFECT)
        # A mirror update is host-side read preparation, not a model action.
        # It is never performed for an already journaled attempt.
        refresh()
        pin=_source_pin(conf,spec,combined)
        req=_request(job,conf,spec,workspace,pin)
    except HostBlocked as exc:
        return blocked(exc.code,exc.fallback,status="CANCELLED" if exc.code=="STOP_OR_PAUSE" else "BLOCKED")
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        return blocked("HOST_CONFIG_OR_SOURCE_UNAVAILABLE")
    try:
        result=run_task(req,conf,combined)
        if result.reason_code=="ATTEMPT_ALREADY_RECORDED":
            return recover(job,config_path)
        return _summary(conf,journal,result,workspace)
    except Exception:
        return blocked("HOST_EXECUTION_OR_EVIDENCE_UNKNOWN",effect="UNKNOWN",status="UNCERTAIN",
                       attempt_key=journal.key,evidence_path=str(journal.path),
                       workspace_path=str(workspace))


def _wsl(job,config_path,cancel,*,recover_only=False):
    distro=os.environ.get("NEXUS_OPENCODE_WSL_DISTRO","Ubuntu")
    entry=os.environ.get("NEXUS_OPENCODE_WSL_ENTRY","")
    wsl=shutil.which("wsl.exe")
    if not wsl or not distro or not entry.startswith("/") or (config_path and not config_path.startswith("/")):
        return blocked("WSL_HOST_NOT_CONFIGURED",True)
    if cancel.is_set():
        return blocked("STOP_OR_PAUSE",status="CANCELLED")
    # Entry is a trusted host deployment path, never a path from the mission.
    # No shell interpolation, no credentials in job JSON or command line.
    try:
        argv=[wsl,"--distribution",distro,"--exec","/usr/bin/python3",
              "-B",entry,"--recover" if recover_only else "--host",config_path]
        if not recover_only:
            from nexus_ledger_bridge import windows_binding
            try:
                binding=windows_binding()
            except (OSError,ValueError):
                return blocked("WINDOWS_NATIVE_LEDGER_REQUIRED")
            argv.append(json.dumps(binding,ensure_ascii=True))
        proc=subprocess.Popen(argv,
                              stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    except OSError:
        return blocked("WSL_LAUNCH_UNAVAILABLE",True)
    transport_deadline=time.time()+20 if recover_only else job["deadline"]
    output=[]
    def read():
        try:
            output.append(proc.stdout.read(4_000_001))
        except OSError:
            pass
    reader=threading.Thread(target=read,daemon=True)
    reader.start()
    try:
        proc.stdin.write((json.dumps(job,ensure_ascii=False)+"\n").encode())
        proc.stdin.flush()
        stop_at=None
        while proc.poll() is None:
            if cancel.is_set() or time.time()>=transport_deadline:
                if stop_at is None:
                    proc.stdin.close()  # WSL host EOF watcher triggers cancel.
                    stop_at=time.monotonic()+10
                elif time.monotonic()>=stop_at:
                    proc.kill()
                    return blocked("WSL_STOP_UNCONFIRMED",effect="UNKNOWN",status="UNCERTAIN")
            time.sleep(.1)
        reader.join(timeout=3)
        if proc.returncode or not output or len(output[0])>4_000_000:
            return blocked("WSL_RESULT_UNVERIFIED",effect="UNKNOWN",status="UNCERTAIN")
        return Result(**json.loads(output[0]))
    except Exception:
        return blocked("WSL_TRANSPORT_UNKNOWN",effect="UNKNOWN",status="UNCERTAIN")
    finally:
        if proc.stdin and not proc.stdin.closed:
            proc.stdin.close()
        if proc.poll() is None:
            proc.kill()
        try:
            proc.wait(timeout=3)
        except subprocess.SubprocessError:
            pass
        proc.stdout.close()


def default_config():
    return str(Path.home()/".config"/"nexus"/"opencode-project.json")


def run_host(job,cancel):
    config=os.environ.get("NEXUS_OPENCODE_PROJECT_CONFIG", "")
    if os.name=="nt":
        return _wsl(job,config,cancel)
    config=config or default_config()
    if not Path(config).is_file():
        return blocked("PROJECT_HOST_CONFIG_MISSING")
    return execute_host(job,config,cancel)


def recover_host(job,cancel):
    """M152 entrypoint: read-only historical evidence; never dispatch or replay."""
    from nexus_opencode_recovery import recover
    if cancel.is_set():
        return blocked("RECOVERY_CANCELLED",effect="UNKNOWN",status="UNCERTAIN")
    config=os.environ.get("NEXUS_OPENCODE_PROJECT_CONFIG", "")
    if os.name=="nt":
        result=_wsl(job,config,cancel,recover_only=True)
        if result.fallback_safe or (result.effect=="NONE" and result.evidence.get("recovery")!="VERIFIED"):
            return blocked(result.reason_code,effect="UNKNOWN",status="UNCERTAIN")
        return result
    return recover(job,config or default_config())


def _read_host_job(fd):
    """One bounded newline-delimited job; no BufferedReader read-ahead."""
    raw = bytearray()
    end = time.monotonic() + 20
    os.set_blocking(fd, False)
    while len(raw) < 500001:
        remaining = end - time.monotonic()
        if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
            raise SystemExit(2)
        try:
            chunk = os.read(fd, min(65536, 500001-len(raw)))
        except BlockingIOError:
            continue
        if not chunk:
            raise SystemExit(2)
        raw.extend(chunk)
        newline = raw.find(b"\n")
        if newline >= 0:
            if newline + 1 > 500000:
                raise SystemExit(2)
            return json.loads(raw[:newline+1]), bool(raw[newline+1:])
    raise SystemExit(2)


def _watch_parent(fd, cancel, finished):
    # Parent sends exactly one job and keeps the pipe open. EOF or further
    # bytes revoke the attempt. No buffered I/O or unbounded blocking read.
    try:
        while not finished.is_set():
            if not select.select([fd], [], [], .1)[0]:
                continue
            try:
                os.read(fd, 1)
            except BlockingIOError:
                continue
            cancel.set()
            return
    except (OSError, ValueError):
        cancel.set()


def main():
    global _WINDOWS_LEDGER_BINDING
    if len(sys.argv) not in (3,4) or sys.argv[1] not in ("--host","--recover"):
        raise SystemExit(2)
    if len(sys.argv)==4:
        from nexus_ledger_bridge import is_wsl
        if sys.argv[1]!="--host" or not is_wsl():
            raise SystemExit(2)
        _WINDOWS_LEDGER_BINDING=json.loads(sys.argv[3])
    # This entrypoint runs on native POSIX/WSL, not the Windows parent.
    if os.name!="posix":
        raise SystemExit(2)
    fd=sys.stdin.fileno()
    job,extra=_read_host_job(fd)
    config=sys.argv[2] or default_config()
    if sys.argv[1]=="--recover":
        from nexus_opencode_recovery import recover
        print(json.dumps(asdict(recover(job,config)),ensure_ascii=False),flush=True)
        return
    cancel=threading.Event()
    finished=threading.Event()
    if extra:
        cancel.set()
    watcher=threading.Thread(target=_watch_parent,args=(fd,cancel,finished),daemon=True)
    watcher.start()
    try:
        result=execute_host(job,config,cancel)
    finally:
        finished.set()
        watcher.join(timeout=1)
    if watcher.is_alive():
        raise SystemExit(2)
    print(json.dumps(asdict(result),ensure_ascii=False),flush=True)


if __name__=="__main__":
    main()
