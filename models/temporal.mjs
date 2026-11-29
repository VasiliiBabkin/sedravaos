// R0 bounded transition-system check; run with node models/temporal.mjs.
// This is an abstract model, not a storage or isolation implementation.
import assert from "node:assert/strict";

function explore(naive) {
  const start = {head:0,active:true,child:false,effect:"none",sent:0,snap:null};
  const q = [[start,[]]], seen = new Set([JSON.stringify(start)]);
  let count = 0;
  while (q.length) {
    const [s,path] = q.shift(); count++;
    const next = [];
    const add = (name,n) => next.push([name,n]);
    if (!s.snap) add("snapshot",{...s,snap:{head:s.head,active:s.active,child:s.child,effect:s.effect}});
    if (s.head===0) add("write",{...s,head:1});
    if (s.active&&!s.child) add("delegate",{...s,child:true});
    if (s.active) add("revoke",{...s,active:false});
    if (s.snap) add("checkout",naive?{...s,...s.snap}:{...s,head:s.snap.head});
    if (s.active&&s.effect==="none") add("approve",{...s,effect:"approved"});
    if (s.active&&s.effect==="approved"&&s.sent<2) add("dispatch",{...s,effect:"dispatching",sent:s.sent+1});
    if (s.effect==="dispatching") {
      add("crash",{...s,effect:"unknown"});
      add("confirm",{...s,effect:"confirmed"});
    }
    for (const [a,n] of next) {
      const p = [...path,a];
      if ((!s.active&&n.active)||n.sent>1||(a==="checkout"&&n.effect!==s.effect)) {
        return {states:count,violation:{path:p,before:s,after:n}};
      }
      const k = JSON.stringify(n);
      if (!seen.has(k)) {seen.add(k);q.push([n,p]);}
    }
  }
  return {states:count,violation:null};
}

const candidate = explore(false), naive = explore(true);
console.log(JSON.stringify({candidate,naive},null,2));
assert.equal(candidate.violation,null);
assert.deepEqual(naive.violation.path,["snapshot","revoke","checkout"]);
assert.equal(candidate.states,334);
// Limitations: one root grant, one possible child marker (no child operations),
// one snapshot and one effect. No concurrency, scope attenuation, storage,
// independent grants, or implementation-level checks. R0 is not complete.
