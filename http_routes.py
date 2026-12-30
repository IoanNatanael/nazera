"""One immutable interpretation of an HTTP request target.

Only origin-form, known method/route pairs and canonical file-segment encoding
are supported. File names are decoded exactly once, never used as route tokens.
"""
from dataclasses import dataclass
import re
from urllib.parse import quote,unquote

_GET={
    '/', '/style.css','/ui.js','/api/health','/api/security/status','/api/learning/status',
    '/api/intelligence/capacity','/api/ecosystem','/api/ecosystem/routes',
    '/api/intelligence/suite','/api/intelligence/status','/api/external',
    '/api/storage','/api/providers','/api/engineering/catalog',
    '/api/autonomous/options','/api/autonomous','/api/missions', '/api/projects','/api/projects/registration-slot',
}
_POST={
    '/api/security/pair',
    '/api/security/emergency-stop','/api/security/revoke','/api/security/crossref-approve',
    '/api/ecosystem/register','/api/ecosystem/safety','/api/ecosystem/authorize',
    '/api/ecosystem/call','/api/ecosystem/benchmark','/api/ecosystem/memory/add',
    '/api/ecosystem/memory/search','/api/ecosystem/memory/delete',
    '/api/ecosystem/data/fetch','/api/ecosystem/data/verify','/api/ecosystem/data/attach',
    '/api/intelligence/plan','/api/intelligence/run','/api/intelligence/import',
    '/api/intelligence/grade','/api/intelligence/recheck','/api/intelligence/approve',
    '/api/intelligence/revoke','/api/lab/test','/api/quotas/config',
    '/api/gemini/config','/api/gemini/forget','/api/gemini/discover',
    '/api/gemini/benchmark','/api/gemini/profile','/api/gemini/test',
    '/api/autonomous','/api/missions','/api/projects',
}
_DYNAMIC_GET=(
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/file-import/(0|[1-9][0-9]{0,18})/[a-f0-9]{32}/(preview|reconcile)',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/file-tree/(0|[1-9][0-9]{0,18})(/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}){0,5}',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/file-text/(0|[1-9][0-9]{0,18})(/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}){1,5}',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/pump-input',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/missions/[a-f0-9]{32}/pump-result',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/missions/[a-f0-9]{32}/pump-result/artifacts/(curve\.csv|curve\.svg|report\.md|verification\.json)',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/missions/[a-f0-9]{32}/research-result',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/missions/[a-f0-9]{32}/research-result/artifacts/(sources\.json|report\.md|verification\.json|fixture-response\.json)',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/missions/[a-f0-9]{32}/software-result',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/missions/[a-f0-9]{32}/software-result/artifacts/(validator\.py|test_validator\.py|README\.md|verification\.json)',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/missions/[a-f0-9]{32}/offline-demo',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/missions/[a-f0-9]{32}/offline-demo/artifacts/(parameters\.json|wind\.csv|report\.md)',
    r'/api/autonomous/[a-f0-9]{32}/budget-preview',
    r'/api/projects/[a-f0-9]{32}',
    r'/api/projects/[a-f0-9]{32}/conversations',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/draft',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/mission-preparation/[a-f0-9]{32}',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/context-preview',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/goal-preflight/(software|engineering|research)',
    r'/api/intelligence/result/[a-f0-9]{32}',
    r'/api/intelligence/export/(json|csv|md|blind)',
    r'/api/autonomous/[a-f0-9]{32}',
    r'/api/missions/[a-f0-9]{12}',
    r'/api/missions/[a-f0-9]{12}/prompt/[a-z0-9_-]{1,24}',
)
_DYNAMIC_POST=(
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/file-import/(0|[1-9][0-9]{0,18})/[a-f0-9]{32}/confirm',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/pump-input',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/missions/[a-f0-9]{32}/offline-demo',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/mission-preparation',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/messages',
    r'/api/projects/[a-f0-9]{32}/conversations/[a-f0-9]{32}/draft',
    r'/api/projects/[a-f0-9]{32}/conversations',
    r'/api/missions/[a-f0-9]{12}/(config|dataset|start|retry|revision-preview|revision-prepare|revision-start)',
    r'/api/missions/[a-f0-9]{12}/(params|answer)/[a-z0-9_-]{1,24}',
    r'/api/autonomous/[a-f0-9]{32}/(start|pause)',
    r'/api/external/(groq|nvidia|cohere|openrouter|cloudflare)/(config|bulk|forget|discover|authorize|probe)',
)
_FILE=re.compile(r'/api/(missions/[a-f0-9]{12}|autonomous/[a-f0-9]{32})/files/([^/]+)')
@dataclass(frozen=True)
class Route:
    path: str
    parts: tuple
    private: bool
    artifact: str|None=None
    reserve: int=10

# Shared exact NZ556 portable token grammar. No URI decoding or case folding
# of a selected path. Keep this pure so parsing never imports a store/owner.
_FILE_TREE_TOKEN=re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}\Z",re.ASCII)
_FILE_TREE_DOS=frozenset(("CON","PRN","AUX","NUL","CONIN$","CONOUT$",
                         *(f"COM{i}" for i in range(10)),*(f"LPT{i}" for i in range(10))))

def file_tree_token(value):
    if (type(value) is not str or len(value)>100 or _FILE_TREE_TOKEN.fullmatch(value) is None
            or value.endswith(".") or value.split(".")[0].upper() in _FILE_TREE_DOS):
        raise ValueError("Invalid file tree token")
    return value

def file_tree_tokens(relative):
    if type(relative) is not str or len(relative)>512 or not relative.isascii():
        raise ValueError("Invalid file tree directory")
    if relative=="":return ()
    parts=relative.split("/")
    if not 1<=len(parts)<=5:raise ValueError("Invalid file tree directory")
    return tuple(file_tree_token(v) for v in parts)

def file_tree_revision(value):
    if type(value) is not str or re.fullmatch(r"0|[1-9][0-9]{0,18}",value) is None:
        raise ValueError("Invalid file tree revision")
    revision=int(value)
    if revision>2**63-1:raise ValueError("Invalid file tree revision")
    return revision

def parse(method,target):
    if (method not in ('GET','POST') or not isinstance(target,str) or len(target)>4096
            or not target.startswith('/') or '//' in target or '\\' in target
            or '#' in target or any(ord(c)<33 or ord(c)>126 for c in target)):
        raise ValueError('Invalid request target')
    path,sep,query=target.partition('?')
    reserve=10
    if sep:
        if method!='GET' or path!='/api/intelligence/capacity' or not re.fullmatch(r'reserve=(0|[1-9][0-9]?)',query):
            raise ValueError('Unsupported query')
        reserve=int(query[8:])
    match=_FILE.fullmatch(path) if method=='GET' else None
    artifact=None
    if match:
        artifact=unquote(match[2],encoding='utf-8',errors='strict')
        # encodeURIComponent compatibility; only this terminal parameter
        # can contain percent encoding, including encoded path separators.
        if quote(artifact,safe="!~*'()")!=match[2]:
            raise ValueError('Noncanonical artifact encoding')
        if (not artifact or '\\' in artifact or ':' in artifact or '%' in artifact
                or any(p in ('','.','..') for p in artifact.split('/'))
                or any(ord(c)<32 or ord(c)==127 for c in artifact)):
            raise ValueError('Invalid artifact name')
    elif path not in (_GET if method=='GET' else _POST) and not any(
            re.fullmatch(pattern,path) for pattern in (_DYNAMIC_GET if method=='GET' else _DYNAMIC_POST)):
        raise ValueError('Unsupported route')
    parts=tuple(path[1:].split('/'))
    if len(parts)>=7 and parts[:2]==("api","projects") and parts[3]=="conversations" and parts[5] in ("file-tree","file-text"):
        file_tree_revision(parts[6])
        tokens=file_tree_tokens("/".join(parts[7:]))
        if parts[5]=="file-text" and (not tokens or not tokens[-1].endswith((".txt",".md"))):
            raise ValueError("Invalid text preview filename")
    if len(parts)==9 and parts[5]=="file-import":file_tree_revision(parts[6])
    return Route(path,parts,path.startswith('/api/') and path not in ('/api/health','/api/security/pair'),artifact,reserve)
