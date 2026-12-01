// Dependency-free DOM contract test; not a browser rendering test.
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
class Node {
 constructor(tag,text=""){this.tag=tag;this.textContent=text;this.children=[];this.attributes={};this.dataset={};this.value="";this.className="";this.disabled=false;}
 append(...nodes){this.children.push(...nodes)}
 replaceChildren(...nodes){this.children=nodes}
 prepend(...nodes){this.children.unshift(...nodes)}
 setAttribute(k,v){this.attributes[k]=v}
 addEventListener(k,v){this["on"+k]=v}
 scrollIntoView(){this.scrolled=true}
 get lastChild(){const n=this.children.at(-1);if(n)n.remove=()=>this.children.pop();return n}
}
const ids=new Map(), get=s=>{if(!ids.has(s))ids.set(s,new Node(s));return ids.get(s)};
const modes=["time","rights","flow","broker","receipt","effects"].map(mode=>Object.assign(new Node("button"),{dataset:{mode}}));
const reports=["sr006a","sr007a","ldoc001c","sr005a","ldoc001b","sr004a","ldoc001a","sr003b","sr001","sr","ldocpre","book10","r5005","book3","r5004","book2","r5003","r5002","r5001","workspace","r4012","r4011","demo4011","r4010","r4009","r4008","r4007","r4006","book8","r4005","adapter","r4004","abi","r4003","r4002","r4001","r1002","r2003","baseline","r2002","r2001","r1001"].map(doc=>Object.assign(new Node("button"),{dataset:{doc}}));
const document={querySelector:get,querySelectorAll:s=>s==="[data-mode]"?modes:reports,createElement:t=>new Node(t),createTextNode:t=>new Node("#text",t),createDocumentFragment:()=>new Node("#fragment")};
const docs=JSON.parse(fs.readFileSync(process.argv[3],"utf8"));assert.equal(docs.length,53);
const ctx=vm.createContext({document,URL,fetch:async url=>{assert.equal(url,"/library.json");return {ok:true,json:async()=>docs}}});
vm.runInContext(fs.readFileSync(process.argv[2],"utf8"),ctx);
await new Promise(r=>setImmediate(r));
let tests=0;
const pass=name=>{console.log("PASS",name);tests++};
const press=i=>{let b=get("#controls").children[i];assert.ok(!b.disabled,b.textContent);b.onclick()};
const result=()=>get("#result").textContent;
press(0);press(1);press(2);press(4);assert.match(result(),/устаревшее поколение/);pass("ABA stale commit rejected");
get("#reset").onclick();press(0);press(3);press(4);assert.match(result(),/право отозвано/);pass("revoked commit rejected");
get("#reset").onclick();press(0);press(4);assert.match(result(),/зафиксирована/);pass("valid commit");
modes[1].onclick();press(0);press(1);press(4);assert.match(result(),/разрешено/);press(2);assert.match(result(),/Отказ/);press(3);press(4);assert.match(result(),/Отказ/);press(5);assert.match(result(),/Разрешено/);pass("delegation, widening denial and independent access");
modes[2].onclick();press(0);press(1);press(2);assert.match(result(),/Разрешено/);press(3);assert.match(result(),/Отказ/);press(4);press(2);assert.match(result(),/Отказ/);pass("information flow and tightened policy");
modes[3].onclick();press(1);assert.match(result(),/Разрешено/);press(0);press(1);assert.match(result(),/чужой UID/);press(0);press(4);press(1);assert.match(result(),/право отозвано/);press(2);assert.match(result(),/Отказ/);press(3);assert.match(result(),/Отказ/);pass("broker identity and authority distinction");
modes[4].onclick();press(0);press(1);assert.match(result(),/COMMITTED\|2/);press(2);assert.match(result(),/Отказ/);press(3);press(1);assert.match(result(),/COMMITTED\|2/);press(4);press(1);assert.match(result(),/право отозвано/);pass("receipt replay, checkout and revocation");
modes[5].onclick();press(1);assert.match(result(),/Отказ/);press(0);press(1);press(4);assert.match(result(),/Исход неизвестен/);press(5);press(2);assert.match(result(),/Отказ/);get("#reset").onclick();press(0);press(1);press(0);press(0);press(2);assert.match(result(),/Отказ/);pass("effect uncertainty and policy epoch");
assert.equal(get("#doc-list").children.length,53);assert.match(get("#doc-source").href,/01-why\.md$/);pass("library loaded");
get("#search").value="R2-003";get("#search").oninput();assert.ok(get("#doc-list").children.length>0&&get("#doc-list").children.length<53);pass("document search");
reports[0].onclick();assert.match(get("#doc-source").href,/SR-006A\.md$/);assert.ok(get("#library").scrolled);assert.equal(get("#doc-list").children.length,53);pass("journal navigation");
get("#search").value="absolutely-no-match-999";get("#search").oninput();assert.equal(get("#doc-count").textContent,"Документов: 0");pass("empty search");
console.log(tests+" groups PASS");
