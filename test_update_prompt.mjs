// Exercise the actual update UI logic with a small deterministic DOM/bridge fixture.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const src=fs.readFileSync(new URL('./frontend/app.mjs',import.meta.url),'utf8');
const code=src.slice(src.indexOf('let updatePanel='),src.indexOf('async function settings('));
assert.ok(code.includes('showUpdatePrompt'));
function fixture(){
  const nodes=new Map(),calls=[];
  class Node{
    constructor(){this.children=[];this.textContent='';this.open=false;this.hidden=false;this.isConnected=true;this.disabled=false;this.events={}}
    set id(id){nodes.set(id,this)}
    append(...kids){this.children.push(...kids)}
    replaceChildren(...kids){this.children=kids}
    addEventListener(name,fn){this.events[name]=fn}
    setAttribute(){}
    showModal(){this.open=true}
    close(){this.open=false}
  }
  const get=id=>{if(!nodes.has(id))nodes.set(id,new Node());return nodes.get(id)};
  const release={tag:'v0.7.2',name:'WH3LM_V0.7.2_Windows_x64.exe',size:26000000,notes:'更新内容',channel:'beta',page:'release'};
  let state={current:'0.7.1',settings:{auto:true,beta:true,last:0},state:'available',release,done:0,total:release.size,installable:true};
  const ctx=vm.createContext({$:get,demo:false,busy:false,document:{createElement:()=>new Node()},btn:(label,fn,cls)=>Object.assign(new Node(),{textContent:label,onclick:fn,className:cls}),act:(id,fn)=>get(id).onclick=fn,call:async(name,...args)=>{
    calls.push([name,...args]);
    if(name==='update_download')state.state='downloading';
    if(name==='update_ignore'){state.state='idle';state.release=null}
    return structuredClone(state);
  },setTimeout:()=>1,clearTimeout:()=>{},showError:err=>{throw err}});
  vm.runInContext(code,ctx);
  return {get,state,calls,eval:s=>vm.runInContext(s,ctx),button:t=>get('updateFoot').children.find(b=>b.textContent===t)};
}
{
  const f=fixture();
  f.eval('startupUpdate=true');await f.eval('refreshUpdate()');
  assert.equal(f.get('updatePrompt').open,true);assert.equal(f.get('updateNotice').hidden,false);
  assert.ok(f.get('updateBody').children.some(x=>x.textContent.includes('WH3LM_V0.7.2_Windows_x64.exe')));
  await f.button('下载更新').onclick();assert.equal(f.state.state,'downloading');
  f.state.done=13000000;await f.eval('refreshUpdate()');assert.equal(f.get('updatePercent').textContent,'50%');
  f.state.state='ready';await f.eval('refreshUpdate()');await f.button('安装并重启').onclick();
  assert.ok(f.calls.some(c=>c[0]==='update_install'));
  await f.button('稍后再说').onclick();await f.eval('refreshUpdate()');assert.equal(f.get('updatePrompt').open,false);
}
{
  const f=fixture();f.get('dialog').open=true;f.eval('startupUpdate=true');await f.eval('refreshUpdate()');
  assert.equal(f.get('updatePrompt').open,false);f.get('dialog').open=false;f.eval('busy=true');await f.eval('refreshUpdate()');
  assert.equal(f.get('updatePrompt').open,false);f.eval('busy=false');await f.eval('refreshUpdate()');assert.equal(f.get('updatePrompt').open,true);
  await f.button('忽略此版本').onclick();assert.equal(f.get('updatePrompt').open,false);assert.equal(f.get('updateNotice').hidden,true);
}
for(const status of ['current','error','idle']){
  const f=fixture();f.state.state=status;f.state.release=null;f.eval('startupUpdate=true');await f.eval('refreshUpdate()');
  assert.equal(f.get('updatePrompt').open,false);assert.equal(f.eval('startupUpdate'),false);
}
{
  const f=fixture();f.eval('startupUpdate=true');await f.eval('refreshUpdate()');
  f.get('updatePrompt').events.cancel();f.get('updatePrompt').close();await f.eval('refreshUpdate()');assert.equal(f.get('updatePrompt').open,false);
  await f.get('updateNotice').onclick();assert.equal(f.get('updatePrompt').open,true);
}
{
  const f=fixture();f.state.installable=false;f.eval('startupUpdate=true');await f.eval('refreshUpdate()');
  assert.ok(f.button('发布页面'));assert.equal(f.button('下载更新'),undefined);
}
console.log('Update prompt tests passed (startup, deferral, dismissal, download, restart, ignore, offline, source build).');
