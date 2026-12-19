from pathlib import Path
import subprocess,shutil,sys
files=['.github/workflows/learning.yml', '.github/workflows/intraday.yml', '.github/workflows/dashboard.yml', 'backend/intraday.py', 'backend/intelligence32.py', 'backend/v3.py', 'backend/adaptive_learning.py', 'backend/publish_dashboard.py', 'backend/news_intelligence.py', 'backend/tests/test_32.py', 'static-ui/src/Session.jsx', 'static-ui/src/Desk.jsx', 'static-ui/src/main.jsx', 'static-ui/src/style.css', 'FINPULSE-3.2.md']
def git(*args):
    return subprocess.check_output(['git',*args],text=True).strip()
src=Path(__file__).resolve().parent
dst=Path.cwd().resolve()
if src==dst or Path(git('rev-parse','--show-toplevel')).resolve()!=dst or git('branch','--show-current')!='main':
    sys.exit('Run from the root of your FinPulse main branch. Extract the ZIP separately.')
for rel in ['backend/cloud.py','backend/intraday.py','backend/funds.py','static-ui/src/Session.jsx','static-ui/package-lock.json']:
    if not (dst/rel).is_file():sys.exit('Missing FinPulse 3.1 file '+rel)
if git('diff','--cached','--name-only'):
    sys.exit('Review your already staged files before installing.')
for name in files:
    p=dst/name
    if not (src/name).is_file() or p.is_symlink() or p.resolve()!=p:
        sys.exit('Check extracted path '+name)
    if p.exists() and not git('ls-files','--',name):
        sys.exit('Back up existing untracked file '+name)
if git('status','--porcelain','--',*files):
    sys.exit('Save or commit your changes in patch files first.')
for name in files:
    p=dst/name
    p.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src/name,p)
git('add','--',*files)
print(git('diff','--cached','--stat'))
print('FinPulse 3.2 staged. Review before commit and push.')
