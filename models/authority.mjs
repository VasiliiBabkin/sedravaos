import assert from 'node:assert/strict';
// Fixed slots: root (0), delegated child (1), grandchild (2), independent root (3).
// Masks: read=1, write=2, effect=4. -1 means not issued; 0 means issued then revoked.
const parents = [-1,0,1,-1], initial = {g:[7,-1,-1,1],h:0,s:-1,e:0,n:0};
const live = (s,i,mutant) => s.g[i]>0 && (parents[i]<0 || mutant==='skip-ancestor' || live(s,parents[i],mutant));
const can = (s,i,mask,mutant) => live(s,i,mutant) && (s.g[i]&mask)===mask;
function* edges(s,mutant){
  for(let i=1;i<=2;i++) if(s.g[i]===-1 && live(s,parents[i],mutant))
    for(let m=1;m<=7;m++) if(mutant==='widen' || (m&s.g[parents[i]])===m){const g=[...s.g];g[i]=m;yield [`grant ${i}:${m}`,{...s,g}];}
  for(let i=0;i<4;i++) if(s.g[i]>0){const g=[...s.g];g[i]=0;yield [`revoke ${i}`,{...s,g}];}
  for(let i=0;i<4;i++) if(can(s,i,2,mutant)&&s.h===0) yield [`write ${i}`,{...s,h:1}];
  if(s.s<0) yield ['snapshot',{...s,s:s.h,...(mutant==='rollback-authority'?{sg:[...s.g]}:{}),...(mutant==='rollback-effect'?{se:s.e}:{})}];
  if(s.s>=0) yield ['checkout',{...s,h:s.s,g:mutant==='rollback-authority'?s.sg:s.g,e:mutant==='rollback-effect'?s.se:s.e}];
  if(s.e===0 && can(s,0,4,mutant)) yield ['approve',{...s,e:1}];
  if(s.e===1 && can(s,0,4,mutant)) yield ['dispatch',{...s,e:2,n:s.n+1}];
  if(s.e===2){yield ['crash',{...s,e:3}];yield ['confirm',{...s,e:4}];}
  if(s.e===3 && mutant==='retry-unknown') yield ['retry',{...s,e:2,n:s.n+1}];
}
function check(s,a,t){
  if(a.startsWith('grant')){const i=Number(a[6]);if(!live(s,parents[i]) || (t.g[i]&s.g[parents[i]])!==t.g[i]) return 'attenuation';}
  if(a.startsWith('write')&&!can(s,Number(a[6]),2)) return 'unauthorized write';
  if(a==='checkout' && JSON.stringify(s.g)!==JSON.stringify(t.g)) return 'authority rollback';
  if(a==='checkout' && s.e!==t.e) return 'effect rollback';
  if(t.n>1) return 'duplicate dispatch';
  return null;
}
// Independent explicit-slot oracle for this fixed topology.
const oracle=(s,i,m)=>(s.g[i]>0&&(s.g[i]&m)===m)&& (i===1?s.g[0]>0:i===2?s.g[0]>0&&s.g[1]>0:true);
function explore(mutant='none'){
  const q=[[initial,[]]], seen=new Set([JSON.stringify(initial)]);let transitions=0;
  for(let k=0;k<q.length;k++){
    const [s,path]=q[k];
    for(let i=0;i<4;i++) for(const mask of [1,2,4]) if(can(s,i,mask,mutant)!==oracle(s,i,mask)) return {states:k+1,transitions,violation:'authority decision',path:[...path,`check ${i}:${mask}`]};
    for(const [a,t] of edges(s,mutant)){
      transitions++;const violation=check(s,a,t);if(violation)return {states:k+1,transitions,violation,path:[...path,a]};
      const key=JSON.stringify(t);if(!seen.has(key)){seen.add(key);q.push([t,[...path,a]]);}
    }
  }
  return {states:q.length,transitions,violation:null};
}
const results=Object.fromEntries(['none','widen','skip-ancestor','rollback-authority','rollback-effect','retry-unknown'].map(m=>[m,explore(m)]));
console.log(JSON.stringify(results,null,2));
assert.equal(results.none.violation,null);
for(const [m,r] of Object.entries(results)) if(m!=='none') assert.ok(r.violation,m);
assert.equal(can({...initial,g:[0,1,1,1]},3,1),true);
assert.equal(can({...initial,g:[0,1,1,1]},2,1),false);
// Bounded, sequential abstract model. No storage, timing, token theft, concurrency or real effect calls.
