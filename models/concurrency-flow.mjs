import assert from "node:assert/strict";
// Two staged writers; two content states, generation 0..3; monotonic authority and policy.
const initial={head:0,generation:0,live:true,tx:[-1,-1],label:0,derived:0,policy:1,intent:-1,send:0,snapshot:-1,snapshotLabel:0};
function* edges(s,bug){
 for(let i=0;i<2;i++){
  if(s.live&&s.tx[i]===-1&&s.generation<3){const tx=[...s.tx];tx[i]=s.generation;yield [`begin ${i}`,{...s,tx}];}
  if(s.tx[i]>=0){
   const tx=[...s.tx];tx[i]=-2;
   yield [`abort ${i}`,{...s,tx}];
   if((s.live||bug==="cached-auth")&&(s.tx[i]===s.generation||bug==="stale-head")&&s.generation<3)
    yield [`commit ${i}`,{...s,head:1-s.head,generation:s.generation+1,tx}];
  }
 }
 if(s.live)yield ["revoke",{...s,live:false}];
 if(s.label===0)yield ["read-secret",{...s,label:1}];
 if(s.label===1&&s.derived===0)yield ["derive",{...s,derived:bug==="drop-label"?0:1}];
 if(s.snapshot<0)yield ["snapshot",{...s,snapshot:s.head,snapshotLabel:s.derived}];
 if(s.snapshot>=0&&s.generation<3)yield ["checkout",{...s,head:s.snapshot,generation:bug==="reuse-generation"?s.generation:s.generation+1,derived:bug==="restore-label"?s.snapshotLabel:Math.max(s.derived,s.snapshotLabel)}];
 if(s.policy===1)yield ["tighten",{...s,policy:0}];
 // Only a protected export is modelled. Policy 1 permits it; 0 denies.
 if(s.derived===1&&s.policy===1&&s.intent===-1&&s.live)yield ["approve",{...s,intent:1}];
 if(s.intent===1&&s.live&&(s.policy===1||bug==="cached-policy")&&s.send===0)
  yield ["dispatch",{...s,send:1,intent:2}];
}
function check(s,a,t){
 if(a.startsWith("commit")){
  const i=Number(a.at(-1));if(!s.live)return "revoked commit";
  if(s.tx[i]!==s.generation)return "stale commit";
 }
 if(a==="derive"&&t.derived<s.label)return "lost label";
 if(a==="checkout"&&t.generation!==s.generation+1)return "reused generation";
 if(a==="checkout"&&(t.live!==s.live||t.policy!==s.policy||t.derived<s.derived))return "checkout lost protection";
 if(a==="dispatch"&&(!s.live||!s.policy))return "unauthorized dispatch";
 return null;
}
function explore(bug="none"){
 const queue=[[initial,[]]],seen=new Set([JSON.stringify(initial)]);let transitions=0;
 for(let i=0;i<queue.length;i++){
  const [s,path]=queue[i];
  for(const [a,t] of edges(s,bug)){
   transitions++;const violation=check(s,a,t);if(violation)return {states:i+1,transitions,violation,path:[...path,a]};
   const key=JSON.stringify(t);if(!seen.has(key)){seen.add(key);queue.push([t,[...path,a]]);}
  }
 }
 return {states:queue.length,transitions,violation:null};
}
const mutants=["cached-auth","stale-head","drop-label","restore-label","cached-policy","reuse-generation"];
const results=Object.fromEntries(["none",...mutants].map(b=>[b,explore(b)]));
console.log(JSON.stringify(results,null,2));
assert.equal(results.none.violation,null);
for(const b of mutants)assert.ok(results[b].violation,b);
// This is a bounded sequential interleaving abstraction, not parallel code.
// Head is a content selector; generation advances on every publication including checkout.
// Bound generation to 3 to keep the search finite. Real generation must not wrap.
// One secret bit and one sink; no implicit flows or real I/O.
