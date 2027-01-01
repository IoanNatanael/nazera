'use strict';
// Test-host bootstrap only. Actual protected Python presentation tests emit
// fresh whole HTML/HTTP captures; no static substitute, listener or browser.
// The existing Node DOM VM remains isolated: no process/network API injected.
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const {spawnSync}=require('node:child_process');

const ROOT=path.resolve(__dirname,'..');
const CASES=Object.freeze({
  tree:[
    ['test_project_file_tree_presentation.FileTreePresentationTests.test_p01_actual_page_and_three_http_bodies',['sub.json','empty.json']],
    ['test_project_file_tree_presentation.FileTreePresentationTests.test_p02_actual_beta_page_and_body',[]]],
  text:[
    ['test_project_file_text_preview_presentation.TextPresentationTests.test_p01_alpha_actual_page_and_text',['sub.json','empty.json','text-root.json','text-sub.json']],
    ['test_project_file_text_preview_presentation.TextPresentationTests.test_p02_beta_actual_page_and_text',['text-root.json']],
    ['test_project_file_text_preview_presentation.TextPresentationTests.test_p03_limit_actual_page_and_text',['text-root.json']]],
  // Existing sibling accepts these explicit capture directories unchanged.
  import:[
    ['test_project_file_import_presentation.ImportPresentationTests.test_p01_alpha_actual_page_and_three_wires',[]],
    ['test_project_file_import_presentation.ImportPresentationTests.test_p02_beta_actual_page_and_three_wires',[]],
    ['test_project_file_import_presentation.ImportPresentationTests.test_p03_actual_link_loss_page_and_partial_read',[]]]
});
const COMMON=['page.html','projects.json','project.json','conversations.json','history.json',
  'peer-project.json','peer-conversations.json','peer-history.json','root.json'];
const IMPORT=['page.html','preview.http','confirm.http','reconcile.http'];
const BOOTSTRAP=String.raw`
import os,sys,stat,unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
root,selector=sys.argv[1:]
assert os.name=="posix" and os.geteuid()!=0 and (3,12)<=sys.version_info[:2]<=(3,14)
assert sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
private=Path(os.environ["TMPDIR"])
assert private.is_absolute() and private.resolve()==private and stat.S_IMODE(private.stat().st_mode)==0o700
assert os.environ["HOME"]==str(private)
os.umask(0o077)
sys.path[:0]=[root+"/tools/operator_rehearsal",root,root+"/tests"]
from local_director_v2_walkthrough import _deny_effects,_denied
sys.addaudithook(_deny_effects)
# Existing tests explicitly inject synthetic workspace and export boundary.
# Deny every ambient profile fallback and live registry lookup.
import storage_paths,export_guard
assert storage_paths._session_paths is None
with ExitStack() as stack:
    for name in ("session_paths","user_data_root","workspace_data","migrate_workspace"):
        stack.enter_context(patch.object(storage_paths,name,side_effect=_denied))
    stack.enter_context(patch.object(export_guard,"known_secrets",side_effect=_denied))
    suite=unittest.defaultTestLoader.loadTestsFromName(selector)
    assert suite.countTestCases()==1
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    assert result.testsRun==1 and result.wasSuccessful() and not result.skipped
    assert storage_paths._session_paths is None
assert (private.parent/"returned").is_dir()
print("PASS_ACTUAL_PROJECT_FILE_UI_CAPTURE")
`;
function required(kind,caseSpec){return [...(kind==='import'?IMPORT:COMMON),...caseSpec[1]];}
function check(folder,names){
  assert(typeof folder==='string'&&folder.length,'explicit capture path required');
  assert(fs.lstatSync(folder).isDirectory(),'ordinary capture directory required');
  // The text/tree readers also accept optional sibling files: bound those
  // too when supplied, so explicit args cannot silently load an oversized
  // or symlinked optional capture. No substitute data is generated.
  const optional=['sub.json','empty.json','text-root.json','text-sub.json'];
  const all=new Set([...names,...optional.filter(n=>fs.existsSync(path.join(folder,n)))]);
  for(const name of all){
    const file=path.join(folder,name),s=fs.lstatSync(file);
    assert(s.isFile()&&s.size>0&&s.size<=512*1024,'missing or unbounded capture: '+name);
  }
  return folder;
}
function captureFolders(kind,args=process.argv.slice(2)){
  assert(Object.hasOwn(CASES,kind),'unknown fixed capture suite');
  const cases=CASES[kind];
  if(args.length){
    assert.equal(args.length,cases.length,'supply all explicit capture directories or none');
    return args.map((folder,i)=>check(folder,required(kind,cases[i])));
  }
  assert(process.platform==='linux'&&process.getuid()!==0,
    'automatic capture requires Linux non-root CPython 3.12–3.14; otherwise provide actual captures explicitly');
  const base=fs.mkdtempSync('/tmp/nazera-project-file-ui-');
  assert.equal(fs.statSync(base).mode&0o777,0o700);
  let complete=false;
  try{
    const returned=cases.map(([selector,extra],i)=>{
      const parent=path.join(base,String(i)),tmp=path.join(parent,'tmp');
      fs.mkdirSync(parent,{mode:0o700});fs.mkdirSync(tmp,{mode:0o700});
      const run=spawnSync('python3',['-I','-S','-B','-c',BOOTSTRAP,ROOT,selector],{
        cwd:tmp,env:{PATH:process.env.PATH,HOME:tmp,TMPDIR:tmp,XDG_CONFIG_HOME:tmp,XDG_DATA_HOME:tmp,XDG_CACHE_HOME:tmp,
          NAZERA_SESSION_POLICY:'restricted',LANG:'C.UTF-8',LC_ALL:'C.UTF-8',TZ:'UTC'},
        encoding:'utf8',timeout:90000,maxBuffer:256*1024,stdio:['ignore','pipe','pipe']});
      assert(!run.error,'actual fixture capture child did not complete');
      assert.equal(run.status,0,'actual fixture capture failed: '+selector+'\n'+run.stderr);
      assert(run.stdout.endsWith('PASS_ACTUAL_PROJECT_FILE_UI_CAPTURE\n'),'capture success marker missing');
      const folder=path.join(parent,'returned');check(folder,required(kind,[selector,extra]));
      return folder;
    });
    complete=true;
    process.once('exit',()=>fs.rmSync(base,{recursive:true,force:true}));
    return returned;
  }finally{if(!complete)fs.rmSync(base,{recursive:true,force:true});}
}
module.exports={captureFolders};
