'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {captureFolders}=require('./project_file_ui_capture.cjs');

test('partial explicit arguments fail rather than recapture or fabricate',()=>{
  assert.throws(()=>captureFolders('tree',['missing']),/supply all explicit/);
  assert.throws(()=>captureFolders('text',['missing','missing']),/supply all explicit/);
  assert.throws(()=>captureFolders('unknown',[]),/unknown fixed/);
});

test('fresh original Python capture can be reused as explicit argv; missing or oversized optional data fails',()=>{
  const dirs=captureFolders('tree',[]);
  assert.deepEqual(captureFolders('tree',dirs),dirs);
  const a=dirs[0],b=dirs[1];
  assert.match(fs.readFileSync(path.join(a,'page.html'),'utf8'),/data-project-file-tree-fixture="1"/);
  assert.equal(JSON.parse(fs.readFileSync(path.join(a,'root.json'),'utf8')).entries.length,4);
  assert.equal(JSON.parse(fs.readFileSync(path.join(b,'root.json'),'utf8')).entries.length,1);
  // Only test-created synthetic returned files are modified here. Explicit
  // capture validation must fail, not regenerate a replacement snapshot.
  fs.writeFileSync(path.join(b,'sub.json'),Buffer.alloc(512*1024+1));
  assert.throws(()=>captureFolders('tree',dirs),/unbounded capture/);
  fs.unlinkSync(path.join(b,'sub.json'));
  fs.unlinkSync(path.join(a,'page.html'));
  assert.throws(()=>captureFolders('tree',dirs),/ENOENT/);
});
