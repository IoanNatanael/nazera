"""Local/CI validation with temporary storage; never invokes native solvers or AI."""
import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
DOCS=('README.md','AGENTS.md','PROJECT_STATUS.md','VISION.md','ROADMAP.md','ARCHITECTURE.md',
      'CHANGELOG.md','VALIDATION.md','KNOWN_ISSUES.md','SECURITY.md','CONTRIBUTING.md','CODEX_RUNBOOK.md')
KEY_NAMES={'GEMINI_API_KEY','GOOGLE_API_KEY','GROQ_API_KEY','NVIDIA_API_KEY','NVIDIA_NIM_API_KEY',
           'OPENROUTER_API_KEY','COHERE_API_KEY','CLOUDFLARE_API_TOKEN','OPENAI_API_KEY','ANTHROPIC_API_KEY'}

def docs_check():
    errors=[]
    for name in DOCS:
        path=ROOT/name
        if not path.is_file():
            errors.append('Missing '+name);continue
        text=path.read_text(encoding='utf-8')
        for link in re.findall(r'\]\(([^)\s]+\.md)(?:#[^)\s]*)?\)',text):
            if '://' not in link and not (path.parent/link).is_file():
                errors.append(name+': missing link '+link)
    if errors:
        print('\n'.join(errors),file=sys.stderr)
        return 1
    print('PASS: documentation files and relative Markdown links')
    return 0

def test_env(root):
    env={k:v for k,v in os.environ.items() if k.upper() not in KEY_NAMES}
    env.update(RSA_DATA=str(root/'data'),LOCALAPPDATA=str(root),GEMINI_API_KEY='',PYTHONUTF8='1',PYTHONIOENCODING='utf-8',NAZERA_SESSION_POLICY='standard')
    return env

def run_offline():
    with tempfile.TemporaryDirectory(prefix='nazera-ci-') as td:
        env=test_env(Path(td))
        for args in (['-m','unittest','discover','-s','tests','-q'],['autonomous_selftest.py','--execute']):
            result=subprocess.run([sys.executable,'-B','-X','utf8',*args],cwd=ROOT,env=env,timeout=420)
            if result.returncode:return result.returncode
    return 0

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--docs-only',action='store_true')
    args=parser.parse_args()
    return docs_check() if args.docs_only else run_offline()

if __name__=='__main__':
    raise SystemExit(main())
