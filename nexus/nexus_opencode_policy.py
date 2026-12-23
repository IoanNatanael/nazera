"""Built-in standing LOCAL authority, invoked only by trusted host (M155)."""
import os
from pathlib import Path
import re
import subprocess
import time

from nexus_opencode_project import REPO, ALLOWED_REPOS, HEX, _valid_branch, valid_repo
from nexus_opencode_workspace import valid_source_branch

# Defense in depth, not a proof of absence of arbitrary encoded secrets.
SECRET = re.compile(rb'AIza[A-Za-z0-9_-]{35}|(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})|sk-[A-Za-z0-9_-]{30,}|-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----|AKIA[A-Z0-9]{16}')
BAD_NAME = re.compile(r'(?i)(?:^|/)(?:\.env(?:\.(?!example$|sample$|template$)[^/]+)?|id_(?:rsa|ed25519|ecdsa)|credentials\.json|service.account\.json|[^/]+\.(?:p12|pfx|key))$')
MAX_HISTORY = 256_000_000


class StandingPolicy:
    def __init__(self, raw, spec, roots, authorized, credential):
        self.raw, self.spec, self.roots = raw, spec, roots
        self.authorized, self.credential = authorized, credential

    def data(self, value):
        try:
            data = value.encode() if isinstance(value,str) else value
            key = self.credential().encode()
            return (self.authorized() and self.raw.get('project_export_authorized') is True
                    and isinstance(data,bytes) and len(data)<=2_500_000
                    and bool(key) and not SECRET.search(data) and key not in data)
        except Exception:
            return False

    def _allowed_repos(self):
        extra = self.raw.get('repos') if isinstance(self.raw.get('repos'), dict) else {}
        return {r for r in ({self.raw.get('repo')} | set(extra.keys())) if valid_repo(r)}

    def project(self):
        s=self.spec
        if not (self.authorized() and self.raw.get('repo') in ALLOWED_REPOS
                and self.raw.get('project_export_authorized') is True):
            return False
        if s is None:
            return True
        target_repo = s.get('repo') or self.raw.get('repo')
        delivery_ok = s['delivery']=='LOCAL' or (s['delivery']=='GIT' and self.raw.get('allow_git_delivery') is True)
        return (target_repo in self._allowed_repos() and delivery_ok
                and valid_source_branch(s['source_ref']) and _valid_branch(s['work_branch']))

    def refresh(self):
        return self.project() and self.raw.get('allow_refresh') is True

    def publish(self):
        return self.project() and self.raw.get('allow_git_delivery') is True

    def candidate(self, root, base, head):
        try:
            root = Path(root)
            if (not self.publish() or self.spec is None or not HEX.fullmatch(base) or not HEX.fullmatch(head)
                    or root.is_symlink() or root.resolve().parent != self.roots['workspace_root']
                    or not re.fullmatch(r'[0-9a-f]{64}', root.name)):
                return False
            env = {'PATH': os.defpath, 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull,
                   'GIT_TERMINAL_PROMPT': '0', 'GIT_NO_REPLACE_OBJECTS': '1'}
            def git(*args):
                if not self.authorized():
                    raise ValueError('revoked')
                return subprocess.check_output(['git', '-c', 'core.hooksPath=' + os.devnull, *args],
                    cwd=root, env=env, stderr=subprocess.DEVNULL, timeout=25)
            names = git('diff', '--name-only', '-z', f'{base}..{head}')
            if len(names) > MAX_HISTORY or any(BAD_NAME.search(n.decode('utf-8', 'replace').strip('\n')) for n in names.split(b'\0') if n):
                return False
            diff = git('diff', f'{base}..{head}')
            key = self.credential().encode()
            return (len(diff) <= MAX_HISTORY and self.authorized() and not SECRET.search(diff)
                    and bool(key) and key not in diff)
        except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
            return False

    def clone(self, root, base):
        """Verify trusted clone identity and scan all accessible Git objects.

        Full project/history export is a one-time operator clearance. Scan is
        bounded and fails closed on unknown object types, size or credential hits.
        No Git operation against an untrusted model-mutated checkout.
        """
        try:
            root=Path(root)
            if (not self.project() or self.spec is None or not HEX.fullmatch(base)
                    or root.is_symlink() or root.resolve().parent!=self.roots['workspace_root']
                    or not re.fullmatch(r'[0-9a-f]{64}',root.name)
                    or self.spec['source_commit'] not in ('',base)):
                return False
            env={'PATH':os.defpath,'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':os.devnull,
                 'GIT_TERMINAL_PROMPT':'0','GIT_NO_REPLACE_OBJECTS':'1'}
            def git(*args):
                if not self.authorized():
                    raise ValueError('revoked')
                return subprocess.check_output(['git','-c','core.hooksPath='+os.devnull,*args],
                    cwd=root,env=env,stderr=subprocess.DEVNULL,timeout=25)
            if git('rev-parse','HEAD').decode().strip()!=base or git('branch','--show-current').decode().strip()!=self.spec['work_branch']:
                return False
            names=git('log','--all','--format=','--name-only','-z')
            if len(names)>MAX_HISTORY or any(BAD_NAME.search(n.decode('utf-8','replace').strip('\n')) for n in names.split(b'\0')):
                return False
            # Batch all objects, not just HEAD, since worker can inspect history.
            listing=git('cat-file','--batch-all-objects','--batch-check')
            total=0
            for row in listing.splitlines():
                oid,kind,size=row.split()
                if kind not in (b'blob',b'tree',b'commit',b'tag'):
                    return False
                total+=int(size)+128
                if total>MAX_HISTORY:
                    return False
            contents=git('cat-file','--batch-all-objects','--batch')
            key=self.credential().encode()
            return (len(contents)<=MAX_HISTORY and self.authorized() and not SECRET.search(contents)
                    and bool(key) and key not in contents)
        except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
            return False
