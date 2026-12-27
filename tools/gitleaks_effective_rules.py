"""NZ412/NZ414 offline parser + immutable symbolic invocation manifest ONLY.

Pinned official v8.30.1 TOML and source: config/gitleaks.toml
256f64790ea6d954f0041024be2938089ae1e7a7, config/config.go
74fd3d2bdee201bb910cd290893d26632533d0a5, report/sarif.go
e86cd7efaa6838b75f603714a87e20c8a6612ca9, report/constants.go
7772950c01423a0bc397e06e9460b8dacced7fd9, cmd/root.go
61a163efffe66c02f07fbcb8cee5189d1d43bbac, sources/git.go
0b9872f0939073d87d048fa08b1eb2e6f67ed73f. The SARIF reporter's actual
semanticVersion is the hard-coded v8.0.0, NOT executable version attestation.

No executable invocation, path resolution, environment read, file I/O,
network, raw report export, scheduler, process or verified launch authority.
Manifest arguments/environment use closed symbolic slots for a separately
reviewed future trusted resolver; they are NOT executable paths or a launch
API. Every artifact pin, fixture inventory and host witness is hypothetical
trusted synthetic evidence; real identity, default/config precedence, Git
semantics, rule execution, containment, egress and cleanup remain HOLD.
Never dereference SARIF URLs. Parse exact known reporter JSON, not generic
SARIF. Discard arbitrary private fields immediately; IDs use only independent
approved benign fixture commit/path/rule/line tuple, not scanner fingerprints.
"""
from dataclasses import dataclass, asdict, fields
import hashlib
import json
import math
import re
import tomllib

VERSION="8.30.1"
CONFIG_SHA256="e163e53b9e7e8a8511e77271e2b323ed057759542a6d988258afe3a1fa329caf"
CONFIG_BYTES=97731
EXE_SHA256="17157e2ee8b76fc8b1d8bee607a250e34b8a8023c8bc81822d4b5ee4d78fcb7c"
EXE_BYTES=22575104
EMPTY_SHA256=hashlib.sha256(b"").hexdigest()
RULE_COUNT=222
RULE_ID_SHA256="a9658f4a8415de198728c0acf252261fc5f86f59e6992e5f9321fc79c0a4a9cf"
ORDERED_RULE_ID_SHA256=RULE_ID_SHA256
RULE_DESCRIPTION_SHA256="76d54dd44f6db50c0ae0e032730a032c0bb976c9b11b6f56f8bc74575f4443df"
MAX_CONFIG=100*1024
MAX_STDOUT=1024*1024
MAX_STDERR=64*1024
MAX_DEPTH=16
MAX_RULES=512
MAX_RESULTS=1000
MAX_FILES=64
MAX_TEXT=1024*1024
MAX_COMMITS=8
SCHEMA_URI="https://json.schemastore.org/sarif-2.1.0.json"
INFORMATION_URI="https://github.com/gitleaks/gitleaks"
SARIF_REPORTED_VERSION="v8.0.0"
REASONS=frozenset(("CONFIG_PIN","CONFIG_SCHEMA","RULE_INVENTORY","MANIFEST",
    "FIXTURE","LIMIT","REPORT_SCHEMA","REPORT_INVENTORY","REPORT_FINDINGS",
    "EXIT_MISMATCH","STDERR","HOST_EVIDENCE_REQUIRED","HOST_BINDING","HOST_UNKNOWN",
    "SYNTHETIC_MATCH"))

# Exact contract: no path/argument interpolation, no shell. These slots are
# intentionally symbolic, not a way to select or resolve native paths.
FIXED_ARGV=("@PINNED_EXE@","git","--config","@PINNED_TOML@",
    "--gitleaks-ignore-path","@PINNED_EMPTY_IGNORE_FILE@",
    "--ignore-gitleaks-allow","--redact=100","--no-banner","--no-color",
    "--log-level","info","--report-format","sarif","--report-path","-",
    "--exit-code","42","--timeout","60","--max-target-megabytes","0",
    "--max-decode-depth","5","--max-archive-depth","0","@FIXED_REPO@")
FIXED_ENV=(
    ("PATH","@PINNED_GIT_BIN_DIR@"),("HOME","@ISOLATED_HOME@"),
    ("USERPROFILE","@ISOLATED_HOME@"),("TEMP","@ISOLATED_TEMP@"),
    ("TMP","@ISOLATED_TEMP@"),("GIT_CONFIG_NOSYSTEM","1"),
    ("GIT_CONFIG_GLOBAL","@PINNED_EMPTY_GIT_GLOBAL_CONFIG@"),
    ("GIT_CONFIG_COUNT","0"),("GIT_TERMINAL_PROMPT","0"),
    ("GIT_OPTIONAL_LOCKS","0"),("GIT_NO_REPLACE_OBJECTS","1"),
)
FIXED_CWD="@FIXED_CWD@"


class Hold(ValueError):
    """Fixed sanitized refusal, never embeds provided text or parse errors."""
    def __init__(self,reason):
        self.reason=reason if type(reason) is str and reason in REASONS else "REPORT_SCHEMA"
        super().__init__(self.reason)


def require(ok,reason):
    if not ok:raise Hold(reason)


def integer(x,lo,hi):return type(x) is int and lo<=x<=hi


def hx(x,n):return (type(x) is str and len(x)==n and x!="0"*n
                      and re.fullmatch(r"[a-f0-9]+",x) is not None)


def rid(x):return type(x) is str and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}",x) is not None


def text(x,cap,*,nonempty=False):
    if type(x) is not str or len(x)>cap or (nonempty and not x):return False
    try:return len(x.encode("utf-8","strict"))<=cap and "\x00" not in x
    except UnicodeError:return False


def canonical(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf-8")


def digest(obj):return hashlib.sha256(canonical(obj)).hexdigest()


def keys(obj,exact,reason="REPORT_SCHEMA"):
    require(type(obj) is dict and set(obj)==set(exact),reason)


@dataclass(frozen=True,slots=True)
class Rule:
    rule_id:str
    description:str


@dataclass(frozen=True,slots=True)
class ConfigInventory:
    config_sha256:str
    config_bytes:int
    ordered_rules:tuple[Rule,...]
    ordered_ids_sha256:str
    sorted_ids_sha256:str
    descriptions_sha256:str


def _allowlist(obj,*,global_scope=False):
    # Exact approved tagged config shape. Existing allowlists are part of
    # pinned semantics, not proof of total scan coverage. No new suppressions.
    allowed={"description","paths","regexes","stopwords"} if global_scope else {
        "description","paths","regexes","stopwords","condition","regexTarget"}
    require(type(obj) is dict and bool(obj) and set(obj)<=allowed,"CONFIG_SCHEMA")
    for k,v in obj.items():
        if k in ("paths","regexes","stopwords"):
            require(type(v) is list and len(v)<=2048 and all(text(x,4096,nonempty=True) for x in v),"CONFIG_SCHEMA")
        elif k=="condition":
            require(type(v) is str and v=="AND","CONFIG_SCHEMA")
        elif k=="regexTarget":
            require(type(v) is str and v in ("match","line"),"CONFIG_SCHEMA")
        else:require(text(v,4096,nonempty=True),"CONFIG_SCHEMA")


def _parse_declared(raw):
    """Strict syntax/closed shape helper, never an alternative to exact pin."""
    require(type(raw) is bytes and 0<len(raw)<=MAX_CONFIG,"LIMIT")
    try:
        cfg=tomllib.loads(raw.decode("utf-8","strict"))
        keys(cfg,("title","minVersion","allowlist","rules"),"CONFIG_SCHEMA")
        require(cfg["title"]=="gitleaks config" and cfg["minVersion"]=="v8.25.0","CONFIG_SCHEMA")
        _allowlist(cfg["allowlist"],global_scope=True)
        rs=cfg["rules"];require(type(rs) is list and len(rs)==RULE_COUNT,"RULE_INVENTORY")
        allowed={"id","description","regex","keywords","entropy","allowlists","path","secretGroup"}
        ids=set();ordered=[]
        for r in rs:
            require(type(r) is dict and {"id","description"}<=set(r)<=allowed,"CONFIG_SCHEMA")
            require(rid(r["id"]) and text(r["description"],1024,nonempty=True),"CONFIG_SCHEMA")
            require(r["id"] not in ids,"RULE_INVENTORY")
            require("regex" in r or "path" in r,"CONFIG_SCHEMA")
            for k,v in r.items():
                if k in ("regex","path"):require(text(v,4096,nonempty=True),"CONFIG_SCHEMA")
                elif k=="keywords":
                    require(type(v) is list and len(v)<=64 and all(text(x,256,nonempty=True) for x in v),"CONFIG_SCHEMA")
                elif k=="entropy":
                    require(type(v) in (int,float) and math.isfinite(v) and 0<=v<=8,"CONFIG_SCHEMA")
                elif k=="secretGroup":require(integer(v,0,64),"CONFIG_SCHEMA")
                elif k=="allowlists":
                    require(type(v) is list and 1<=len(v)<=32,"CONFIG_SCHEMA")
                    for a in v:_allowlist(a)
            ids.add(r["id"]);ordered.append(Rule(r["id"],r["description"]))
        return tuple(ordered)
    except Hold:raise
    except (ValueError,TypeError,UnicodeError,OverflowError,RecursionError):
        raise Hold("CONFIG_SCHEMA") from None


def _inventory_rules(value):
    require(type(value) is ConfigInventory and type(value.config_sha256) is str
        and value.config_sha256==CONFIG_SHA256 and integer(value.config_bytes,CONFIG_BYTES,CONFIG_BYTES)
        and type(value.ordered_rules) is tuple and len(value.ordered_rules)==RULE_COUNT
        and type(value.ordered_ids_sha256) is str and value.ordered_ids_sha256==ORDERED_RULE_ID_SHA256
        and type(value.sorted_ids_sha256) is str and value.sorted_ids_sha256==RULE_ID_SHA256
        and type(value.descriptions_sha256) is str and value.descriptions_sha256==RULE_DESCRIPTION_SHA256,
        "RULE_INVENTORY")
    for r in value.ordered_rules:
        require(type(r) is Rule and rid(r.rule_id) and text(r.description,1024,nonempty=True),"RULE_INVENTORY")
    ids=[r.rule_id for r in value.ordered_rules]
    require(len(set(ids))==RULE_COUNT and digest(ids)==ORDERED_RULE_ID_SHA256
        and digest(sorted(ids))==RULE_ID_SHA256
        and digest([[r.rule_id,r.description] for r in value.ordered_rules])==RULE_DESCRIPTION_SHA256,
        "RULE_INVENTORY")


def validate_config(raw):
    """Actual exact tagged bytes + strict stdlib TOML, never evaluate regexes."""
    require(type(raw) is bytes and len(raw)<=MAX_CONFIG,"LIMIT")
    require(len(raw)==CONFIG_BYTES and hashlib.sha256(raw).hexdigest()==CONFIG_SHA256,"CONFIG_PIN")
    rules=_parse_declared(raw)
    ids=[r.rule_id for r in rules]
    result=ConfigInventory(CONFIG_SHA256,len(raw),rules,digest(ids),digest(sorted(ids)),
                            digest([[r.rule_id,r.description] for r in rules]))
    _inventory_rules(result)
    return result


@dataclass(frozen=True,slots=True)
class ArtifactPin:
    sha256:str
    size:int
    object_id:str  # opaque independently observed handle/object reference


@dataclass(frozen=True,slots=True)
class TrustedPins:
    schema:int
    scope:str
    config:ConfigInventory
    executable:ArtifactPin
    toml:ArtifactPin
    empty_ignore:ArtifactPin
    empty_git_config:ArtifactPin
    git:ArtifactPin
    bootstrap:ArtifactPin
    dependencies_sha256:str
    staging_sha256:str


@dataclass(frozen=True,slots=True)
class CommitPin:
    commit_sha:str
    tree_sha:str


@dataclass(frozen=True,slots=True)
class FilePin:
    commit_sha:str
    path:str
    content_sha256:str
    size:int
    lines:int


@dataclass(frozen=True,slots=True)
class ExpectedFinding:
    commit_sha:str
    path:str
    rule_id:str
    start_line:int
    end_line:int
    start_column:int
    end_column:int


@dataclass(frozen=True,slots=True)
class NegativeSentinel:
    commit_sha:str
    path:str
    line:int


@dataclass(frozen=True,slots=True)
class FixtureInventory:
    schema:int
    scope:str
    fixture_id:str
    repository_id:str
    run_id:str
    inventory_sha256:str
    commits:tuple[CommitPin,...]
    files:tuple[FilePin,...]
    findings:tuple[ExpectedFinding,...]
    negatives:tuple[NegativeSentinel,...]


@dataclass(frozen=True,slots=True)
class InvocationManifest:
    schema:int
    pins:TrustedPins
    fixture:FixtureInventory
    argv:tuple[str,...]
    environment:tuple[tuple[str,str],...]
    cwd:str
    shell:bool
    wall_seconds:int
    job_bytes:int
    processes:int
    stdout_cap:int
    stderr_cap:int
    manifest_sha256:str
    operational_authority:bool=False


def _artifact(p,size=None,sha=None,empty=False):
    require(type(p) is ArtifactPin and hx(p.sha256,64) and hx(p.object_id,32)
            and integer(p.size,0 if empty else 1,512*1024**2),"MANIFEST")
    if size is not None:require(p.size==size,"MANIFEST")
    if sha is not None:require(p.sha256==sha,"MANIFEST")


def _pins(p):
    require(type(p) is TrustedPins and integer(p.schema,1,1) and type(p.scope) is str
            and p.scope=="SYNTHETIC_FIXTURE_ONLY" and hx(p.dependencies_sha256,64)
            and hx(p.staging_sha256,64),"MANIFEST")
    _inventory_rules(p.config)
    _artifact(p.executable,EXE_BYTES,EXE_SHA256)
    _artifact(p.toml,CONFIG_BYTES,CONFIG_SHA256)
    _artifact(p.empty_ignore,0,EMPTY_SHA256,empty=True)
    _artifact(p.empty_git_config,0,EMPTY_SHA256,empty=True)
    _artifact(p.git);_artifact(p.bootstrap)
    require(len({x.object_id for x in (p.executable,p.toml,p.empty_ignore,
                                      p.empty_git_config,p.git,p.bootstrap)})==6,"MANIFEST")


def _path(x):
    # Only independently approved plain-text synthetic fixture relative paths;
    # no percent-escaping, drive, URL, traversal, backslash, colon or hidden
    # Git/config files. This is data for matching, never a path to open.
    if not text(x,128,nonempty=True):return False
    parts=x.split("/")
    return (len(parts)>=2 and parts[0]=="fixture" and parts[-1].endswith(".txt")
        and all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*",p) is not None
                for p in parts))


def _finding_shape(f,files,rule_ids):
    require(type(f) is ExpectedFinding and hx(f.commit_sha,40) and _path(f.path)
        and rid(f.rule_id) and f.rule_id in rule_ids,"FIXTURE")
    row=files.get((f.commit_sha,f.path))
    require(row is not None and integer(f.start_line,1,row.lines)
        and integer(f.end_line,f.start_line,row.lines)
        and integer(f.start_column,1,min(MAX_TEXT,row.size+1))
        and integer(f.end_column,1,min(MAX_TEXT,row.size+1))
        and (f.end_line!=f.start_line or f.end_column>=f.start_column),"FIXTURE")


def _finding_key(f):
    return (f.commit_sha,f.path,f.rule_id,f.start_line,f.end_line,f.start_column,f.end_column)


def _identity_key(f):
    return (f.commit_sha,f.path,f.rule_id,f.start_line)


def _fixture(value,config,*,require_positive=False):
    require(type(value) is FixtureInventory and integer(value.schema,1,1)
        and type(value.scope) is str and value.scope=="SYNTHETIC_FIXTURE_ONLY"
        and all(hx(x,32) for x in (value.fixture_id,value.repository_id,value.run_id))
        and hx(value.inventory_sha256,64)
        and type(value.commits) is tuple and 1<=len(value.commits)<=MAX_COMMITS
        and type(value.files) is tuple and 1<=len(value.files)<=MAX_FILES
        and type(value.findings) is tuple and len(value.findings)<=MAX_RESULTS
        and type(value.negatives) is tuple and 1<=len(value.negatives)<=MAX_FILES,"FIXTURE")
    if require_positive:require(bool(value.findings),"FIXTURE")
    commits=[]
    for c in value.commits:
        require(type(c) is CommitPin and hx(c.commit_sha,40) and hx(c.tree_sha,40),"FIXTURE")
        commits.append(c.commit_sha)
    require(commits==sorted(set(commits)),"FIXTURE")
    files={};total=0
    for f in value.files:
        require(type(f) is FilePin and hx(f.commit_sha,40) and f.commit_sha in commits
             and _path(f.path) and hx(f.content_sha256,64) and integer(f.size,0,MAX_TEXT)
             and integer(f.lines,0,f.size) and (f.size==0)==(f.lines==0),"FIXTURE")
        key=(f.commit_sha,f.path);require(key not in files,"FIXTURE")
        files[key]=f;total+=f.size
        require(total<=MAX_TEXT,"LIMIT")
    require(list(files)==sorted(files) and {x[0] for x in files}==set(commits),"FIXTURE")
    rule_ids={r.rule_id for r in config.ordered_rules}
    ids=[];ordered=[]
    for f in value.findings:
        _finding_shape(f,files,rule_ids);ids.append(_identity_key(f));ordered.append(_finding_key(f))
    require(len(set(ids))==len(ids) and ordered==sorted(ordered),"FIXTURE")
    negatives=[]
    for n in value.negatives:
        require(type(n) is NegativeSentinel and hx(n.commit_sha,40) and _path(n.path),"FIXTURE")
        row=files.get((n.commit_sha,n.path))
        require(row is not None and integer(n.line,1,row.lines),"FIXTURE")
        require(not any(f.commit_sha==n.commit_sha and f.path==n.path
                        and f.start_line<=n.line<=f.end_line for f in value.findings),"FIXTURE")
        negatives.append((n.commit_sha,n.path,n.line))
    require(negatives==sorted(set(negatives)),"FIXTURE")
    # Validate independent inventory reference only after bounded shape.
    obj=asdict(value);del obj["inventory_sha256"]
    require(digest(obj)==value.inventory_sha256,"FIXTURE")
    return files


def _manifest(pins,fixture,*,require_positive):
    _pins(pins);_fixture(fixture,pins.config,require_positive=require_positive)
    record={"schema":1,"pins":asdict(pins),"fixture":asdict(fixture),
        "argv":FIXED_ARGV,"environment":FIXED_ENV,"cwd":FIXED_CWD,"shell":False,
        "wall_seconds":90,"job_bytes":512*1024**2,"processes":8,
        "stdout_cap":MAX_STDOUT,"stderr_cap":MAX_STDERR,"operational_authority":False}
    return InvocationManifest(1,pins,fixture,FIXED_ARGV,FIXED_ENV,FIXED_CWD,False,
                              90,512*1024**2,8,MAX_STDOUT,MAX_STDERR,digest(record))


def build_manifest(trusted_pins,fixture_inventory):
    """Fixed symbolic future invocation, no dispatch or physical qualification.
    A positive and negative sentinel are both mandatory for this manifest."""
    return _manifest(trusted_pins,fixture_inventory,require_positive=True)


def _manifest_check(m):
    require(type(m) is InvocationManifest and integer(m.schema,1,1)
        and type(m.argv) is tuple and len(m.argv)==len(FIXED_ARGV)
        and all(type(x) is str for x in m.argv) and m.argv==FIXED_ARGV
        and type(m.environment) is tuple and len(m.environment)==len(FIXED_ENV)
        and all(type(x) is tuple and len(x)==2 and all(type(y) is str for y in x)
                for x in m.environment) and m.environment==FIXED_ENV
        and type(m.cwd) is str and m.cwd==FIXED_CWD and m.shell is False
        and integer(m.wall_seconds,90,90) and integer(m.job_bytes,512*1024**2,512*1024**2)
        and integer(m.processes,8,8) and integer(m.stdout_cap,MAX_STDOUT,MAX_STDOUT)
        and integer(m.stderr_cap,MAX_STDERR,MAX_STDERR) and hx(m.manifest_sha256,64)
        and m.operational_authority is False,"MANIFEST")
    expected=_manifest(m.pins,m.fixture,require_positive=True)
    require(m==expected,"MANIFEST")


def _duplicate_free(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise Hold("REPORT_SCHEMA")
        out[k]=v
    return out


def _number(raw):
    require(len(raw)<=10,"REPORT_SCHEMA")
    return int(raw)


def _no_number(_):
    raise Hold("REPORT_SCHEMA")


def _depth(raw):
    # Bound nesting before JSON decoder (quotes and escapes respected).
    depth=0;quoted=False;escape=False
    for char in raw:
        if quoted:
            if escape:escape=False
            elif char==92:escape=True
            elif char==34:quoted=False
        elif char==34:quoted=True
        elif char in (91,123):
            depth+=1;require(depth<=MAX_DEPTH,"LIMIT")
        elif char in (93,125):
            depth-=1;require(depth>=0,"REPORT_SCHEMA")
    require(depth==0 and not quoted and not escape,"REPORT_SCHEMA")


def _json(raw):
    require(type(raw) is bytes and 0<len(raw)<=MAX_STDOUT,"LIMIT")
    try:
        _depth(raw)
        return json.loads(raw.decode("utf-8","strict"),object_pairs_hook=_duplicate_free,
                          parse_constant=_no_number,parse_float=_no_number,parse_int=_number)
    except Hold:raise
    except (ValueError,TypeError,UnicodeError,OverflowError,RecursionError):
        raise Hold("REPORT_SCHEMA") from None


def _report_inventory(run,config):
    keys(run,("tool","results"))
    keys(run["tool"],("driver",))
    driver=run["tool"]["driver"]
    keys(driver,("name","semanticVersion","informationUri","rules"))
    require(type(driver["name"]) is str and driver["name"]=="gitleaks"
        and type(driver["semanticVersion"]) is str and driver["semanticVersion"]==SARIF_REPORTED_VERSION
        and type(driver["informationUri"]) is str and driver["informationUri"]==INFORMATION_URI,"REPORT_INVENTORY")
    rules=driver["rules"]
    require(type(rules) is list and len(rules)<=MAX_RULES,"LIMIT")
    require(len(rules)==RULE_COUNT,"REPORT_INVENTORY")
    ids=[]
    for row,approved in zip(rules,config.ordered_rules):
        keys(row,("id","shortDescription"))
        keys(row["shortDescription"],("text",))
        require(rid(row["id"]) and text(row["shortDescription"]["text"],1024)
            and row["id"]==approved.rule_id and row["shortDescription"]["text"]==approved.description,
            "REPORT_INVENTORY")
        ids.append(row["id"])
    require(len(set(ids))==RULE_COUNT and digest(ids)==ORDERED_RULE_ID_SHA256
            and digest(sorted(ids))==RULE_ID_SHA256,"REPORT_INVENTORY")


def _match_result(row,files,rule_ids):
    keys(row,("message","ruleId","locations","partialFingerprints","properties"))
    keys(row["message"],("text",));require(text(row["message"]["text"],16384),"REPORT_SCHEMA")
    require(rid(row["ruleId"]) and row["ruleId"] in rule_ids,"REPORT_FINDINGS")
    locations=row["locations"]
    require(type(locations) is list and len(locations)==1,"REPORT_SCHEMA")
    keys(locations[0],("physicalLocation",))
    physical=locations[0]["physicalLocation"]
    keys(physical,("artifactLocation","region"))
    keys(physical["artifactLocation"],("uri",))
    region=physical["region"]
    keys(region,("startLine","endLine","startColumn","endColumn","snippet"))
    keys(region["snippet"],("text",));require(text(region["snippet"]["text"],16384),"REPORT_SCHEMA")
    fingerprints=row["partialFingerprints"]
    keys(fingerprints,("commitSha","email","author","date","commitMessage"))
    require(hx(fingerprints["commitSha"],40),"REPORT_FINDINGS")
    for k in ("email","author","date","commitMessage"):
        require(text(fingerprints[k],16384),"REPORT_SCHEMA")
    keys(row["properties"],("tags",))
    tags=row["properties"]["tags"]
    require(tags is None or (type(tags) is list and len(tags)<=64
                             and all(text(t,1024) for t in tags)),"REPORT_SCHEMA")
    # Discard snippets, message, tag and author/email/date/commitMessage text.
    # Only the commitSha and bounded location are used to match the trusted
    # inventory. No raw fields or fingerprints are output or hashed.
    result=ExpectedFinding(fingerprints["commitSha"],physical["artifactLocation"]["uri"],
        row["ruleId"],region["startLine"],region["endLine"],region["startColumn"],region["endColumn"])
    try:_finding_shape(result,files,rule_ids)
    except Hold:raise Hold("REPORT_FINDINGS") from None
    return _finding_key(result)


_TIME=r"(?:[1-9]|1[0-2]):[0-5][0-9](?:AM|PM)"
_DURATION=r"(?:[0-9]{1,6}(?:\.[0-9]{1,9})?(?:ns|µs|us|ms|s|m|h)){1,3}"
_BYTES=r"(?:0|[0-9]{1,10}(?:\.[0-9]{1,2})? (?:bytes|KB|MB|GB))"


def _stderr(raw,count,commits):
    # Strict source-supported console summary only. Expected leak warning is
    # normal for exit 42; any other warning/error/partial/unrecognized output
    # is HOLD. Format is a synthetic oracle, real binary format NOT verified.
    require(type(raw) is bytes and 0<len(raw)<=MAX_STDERR,"STDERR")
    require(raw.endswith(b"\n"),"STDERR")
    normalized=raw.replace(b"\r\n",b"\n")
    require(b"\r" not in normalized,"STDERR")
    try:lines=normalized.decode("utf-8","strict").split("\n")[:-1]
    except UnicodeError:raise Hold("STDERR") from None
    require(len(lines)==3 and all(len(line)<=512 for line in lines),"STDERR")
    require(re.fullmatch(_TIME+r" INF "+str(commits)+r" commits scanned\.",lines[0]) is not None,"STDERR")
    require(re.fullmatch(_TIME+r" INF scanned ~[0-9]{1,12} bytes \("+_BYTES+r"\) in "+_DURATION,lines[1]) is not None,"STDERR")
    terminal=r" WRN leaks found: "+str(count) if count else r" INF no leaks found"
    require(re.fullmatch(_TIME+terminal,lines[2]) is not None,"STDERR")


@dataclass(frozen=True,slots=True)
class FindingEvidence:
    local_id:str
    rule_id:str


@dataclass(frozen=True,slots=True)
class HostWitness:
    scope:str
    manifest_sha256:str
    fixture_sha256:str
    run_id:str
    execution_evidence_sha256:str
    cleanup_evidence_sha256:str
    egress_evidence_sha256:str
    coverage_evidence_sha256:str
    stdout_bytes:int
    stderr_bytes:int
    exit_code:int
    sanitized_sha256:str
    before_exe_id:str
    after_exe_id:str
    before_artifact_ids:tuple[str,...]
    after_artifact_ids:tuple[str,...]
    before_staging_sha256:str
    after_staging_sha256:str
    effective_rules_sha256:str
    immutable_inputs:bool|None
    exact_argv_environment:bool|None
    override_absent:bool|None
    source_ignore_absent:bool|None
    cwd_ignore_absent:bool|None
    baseline_absent:bool|None
    git_config_isolated:bool|None
    no_remote_or_alternates:bool|None
    no_hooks_submodules_attributes_external_diff:bool|None
    no_partial_or_reparse:bool|None
    no_credentials_or_proxy:bool|None
    full_fixture_observed:bool|None
    bounds_enforced:bool|None
    egress_before:bool|None
    egress_after:bool|None
    root_exit:bool|None
    descendants_idle:bool|None
    stdout_eof:bool|None
    stderr_eof:bool|None
    job_closed:bool|None
    stopped:bool|None
    timed_out:bool|None


@dataclass(frozen=True,slots=True)
class ReportEvidence:
    status:str
    reason:str
    parser_match:bool
    finding_count:int|None
    rule_inventory_sha256:str|None
    findings:tuple[FindingEvidence,...]
    operational_authority:bool=False
    real_execution_verified:bool=False


def _host(w,m,nout,nerr,exit_code,sanitized):
    require(w is not None,"HOST_EVIDENCE_REQUIRED")
    require(type(w) is HostWitness and type(w.scope) is str and w.scope=="SYNTHETIC_ONLY"
        and hx(w.manifest_sha256,64) and w.manifest_sha256==m.manifest_sha256
        and hx(w.fixture_sha256,64) and w.fixture_sha256==m.fixture.inventory_sha256
        and hx(w.run_id,32) and w.run_id==m.fixture.run_id
        and all(hx(x,64) for x in (w.execution_evidence_sha256,w.cleanup_evidence_sha256,
                                   w.egress_evidence_sha256,w.coverage_evidence_sha256))
        and len({w.execution_evidence_sha256,w.cleanup_evidence_sha256,
                 w.egress_evidence_sha256,w.coverage_evidence_sha256})==4
        and integer(w.stdout_bytes,nout,nout) and integer(w.stderr_bytes,nerr,nerr)
        and integer(w.exit_code,exit_code,exit_code)
        and hx(w.sanitized_sha256,64) and w.sanitized_sha256==sanitized
        and hx(w.before_exe_id,32) and hx(w.after_exe_id,32)
        and w.before_exe_id==w.after_exe_id==m.pins.executable.object_id,"HOST_BINDING")
    artifacts=tuple(x.object_id for x in (m.pins.executable,m.pins.toml,m.pins.empty_ignore,
             m.pins.empty_git_config,m.pins.git,m.pins.bootstrap))
    require(type(w.before_artifact_ids) is tuple and type(w.after_artifact_ids) is tuple
        and len(w.before_artifact_ids)==len(w.after_artifact_ids)==len(artifacts)
        and all(hx(x,32) for x in (*w.before_artifact_ids,*w.after_artifact_ids))
        and w.before_artifact_ids==w.after_artifact_ids==artifacts
        and hx(w.before_staging_sha256,64) and hx(w.after_staging_sha256,64)
        and w.before_staging_sha256==w.after_staging_sha256==m.pins.staging_sha256
        and hx(w.effective_rules_sha256,64) and w.effective_rules_sha256==CONFIG_SHA256,"HOST_BINDING")
    require(all(x is True for x in (w.immutable_inputs,w.exact_argv_environment,
        w.override_absent,w.source_ignore_absent,w.cwd_ignore_absent,w.baseline_absent,
        w.git_config_isolated,w.no_remote_or_alternates,w.no_hooks_submodules_attributes_external_diff,
        w.no_partial_or_reparse,w.no_credentials_or_proxy,w.full_fixture_observed,
        w.bounds_enforced,w.egress_before,w.egress_after,
        w.root_exit,w.descendants_idle,w.stdout_eof,w.stderr_eof,w.job_closed))
        and w.stopped is False and w.timed_out is False,"HOST_UNKNOWN")


def parse_report(bounded_bytes,exit_code,expected_inventory,expected_findings,
                 *,stderr_bytes=None,host_witness=None):
    """Exact NZ412 parser contract, plus optional independent synthetic witness.

    expected_inventory is either the fixed positive+negative InvocationManifest
    or a (TrustedPins, FixtureInventory) typed negative-only fixture pair for
    the exit-0 parser oracle; such a pair is NEVER an invocation manifest and
    cannot qualify host evidence. Expected findings must match the independent
    sealed fixture inventory, not data supplied by the report. A structurally
    matching report still HOLDs without cleanup/egress/EOF/etc. No raw echo.
    """
    parsed=False
    try:
        require(type(exit_code) is int and exit_code in (0,42),"EXIT_MISMATCH")
        m=expected_inventory
        if type(m) is InvocationManifest:
            _manifest_check(m);pins=m.pins;fixture=m.fixture
        else:
            require(type(m) is tuple and len(m)==2,"MANIFEST")
            pins,fixture=m
            _pins(pins);_fixture(fixture,pins.config)
            require(not fixture.findings,"MANIFEST")
            m=None
        files=_fixture(fixture,pins.config)
        require(type(expected_findings) is tuple and len(expected_findings)==len(fixture.findings),"FIXTURE")
        allowed={r.rule_id for r in pins.config.ordered_rules}
        for f in expected_findings:_finding_shape(f,files,allowed)
        require(expected_findings==fixture.findings,"FIXTURE")
        doc=_json(bounded_bytes)
        keys(doc,("$schema","version","runs"))
        require(type(doc["$schema"]) is str and doc["$schema"]==SCHEMA_URI
            and type(doc["version"]) is str and doc["version"]=="2.1.0","REPORT_SCHEMA")
        require(type(doc["runs"]) is list and len(doc["runs"])==1,"REPORT_SCHEMA")
        run=doc["runs"][0]
        _report_inventory(run,pins.config)
        results=run["results"]
        require(type(results) is list and len(results)<=MAX_RESULTS,"LIMIT")
        require((exit_code==0)==(len(results)==0),"EXIT_MISMATCH")
        observed=[_match_result(r,files,allowed) for r in results]
        expected=[_finding_key(f) for f in fixture.findings]
        require(len(observed)==len(set(observed)) and sorted(observed)==expected,"REPORT_FINDINGS")
        # From approved metadata only, never raw finding/fingerprint text.
        findings=tuple(FindingEvidence(digest(list(_identity_key(f)))[:32],f.rule_id)
                       for f in fixture.findings)
        require(len({f.local_id for f in findings})==len(findings),"REPORT_FINDINGS")
        parsed=True
        if stderr_bytes is None:
            raise Hold("HOST_EVIDENCE_REQUIRED")
        _stderr(stderr_bytes,len(findings),len(fixture.commits))
        if m is None:raise Hold("HOST_EVIDENCE_REQUIRED")
        safe_digest=digest({"fixture_sha256":fixture.inventory_sha256,
                            "rule_inventory_sha256":RULE_ID_SHA256,
                            "findings":[asdict(f) for f in findings]})
        _host(host_witness,m,len(bounded_bytes),len(stderr_bytes),exit_code,safe_digest)
        return ReportEvidence("SYNTHETIC_MATCH","SYNTHETIC_MATCH",True,len(findings),RULE_ID_SHA256,findings)
    except Hold as exc:
        return ReportEvidence("HOLD",exc.reason,parsed,None,None,())
    except (TypeError,ValueError,KeyError,UnicodeError,OverflowError,RecursionError):
        return ReportEvidence("HOLD","REPORT_SCHEMA",False,None,None,())
