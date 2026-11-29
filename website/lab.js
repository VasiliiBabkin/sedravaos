"use strict";
const q=s=>document.querySelector(s), el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n};
const model={
 time:{title:"История не возвращает права",desc:"Начните транзакцию, измените или восстановите состояние, отзовите право. Проверьте, что устаревшая запись отклоняется.",init:()=>({version:1,head:"A",live:true,tx:null}),view:s=>[["Содержимое",s.head],["Поколение",s.version],["Право записи",s.live?"Действует":"Отозвано",s.live?"good":"bad"],["Транзакция",s.tx===null?"Нет":"Ожидает gen "+s.tx]],actions:[
 ["Начать транзакцию",s=>s.live&&s.tx===null,s=>{s.tx=s.version;return ["Транзакция открыта при gen "+s.version,true]}],
 ["Внешняя запись B",()=>true,s=>{s.head="B";s.version++;return ["Другая программа опубликовала B",true]}],
 ["Восстановить A",()=>true,s=>{s.head="A";s.version++;return ["Восстановлено A, поколение увеличено; права неизменны",true]}],
 ["Отозвать право",s=>s.live,s=>{s.live=false;return ["Право отозвано",true]}],
 ["Зафиксировать C",s=>s.tx!==null,s=>{const ok=s.live&&s.tx===s.version;const reason=!s.live?"право отозвано":"устаревшее поколение";s.tx=null;if(ok){s.head="C";s.version++;return ["Транзакция зафиксирована",true]}return ["Отказ: "+reason,false]}]
 ]},
 rights:{title:"Делегирование и каскадный отзыв",desc:"У владельца есть READ и DELEGATE. Создайте цепочку разрешений, попробуйте расширить права и отозвать исходное разрешение. Независимое разрешение сохраняется.",init:()=>({root:true,child:false,grand:false}),view:s=>[["Исходное право",s.root?"Активно":"Отозвано",s.root?"good":"bad"],["Получатель",s.child?(s.root?"READ + DELEGATE":"Отозвано"):"Не выдано"],["Потомок",s.grand?(s.root?"READ":"Отозвано"):"Не выдано"],["Независимый доступ","READ · активен","good"]],actions:[
 ["Делегировать",s=>s.root&&!s.child,s=>{s.child=true;return ["Выдано READ + DELEGATE",true]}],
 ["Делегировать потомку",s=>s.root&&s.child&&!s.grand,s=>{s.grand=true;return ["Выдано READ",true]}],
 ["Запросить WRITE",()=>true,()=>["Отказ: исходное право не содержит WRITE",false]],
 ["Отозвать исходное",s=>s.root,s=>{s.root=false;return ["Отозваны права всей цепочки",true]}],
 ["Чтение потомком",()=>true,s=>[s.root&&s.grand?"Чтение разрешено":"Отказ: нет действующего разрешения",s.root&&s.grand]],
 ["Независимое чтение",()=>true,()=>["Разрешено: независимая цепочка полномочий",true]]
 ]},
 flow:{title:"Читать не значит передавать",desc:"Метка конфиденциальности наследуется результатом вычислений. Попробуйте отправить его наружу. Это исследовательская модель будущего контроля потоков, не реализованная защита.",init:()=>({read:false,derived:false,restricted:false}),view:s=>[["Источник",s.read?"CONFIDENTIAL":"Не прочитан"],["Производный объект",s.derived?"CONFIDENTIAL":"Не создан"],["Политика",s.restricted?"Локально запрещено":"Локально разрешено"],["Внешняя передача","Запрещена","bad"]],actions:[
 ["Прочитать секрет",s=>!s.read,s=>{s.read=true;return ["Вычисление прочитало защищённые данные",true]}],
 ["Создать результат",s=>s.read&&!s.derived,s=>{s.derived=true;return ["Метка CONFIDENTIAL перенесена на результат",true]}],
 ["Сохранить локально",s=>s.derived,s=>[s.restricted?"Отказ: политика ужесточена":"Разрешено: доверенное хранилище",!s.restricted]],
 ["Отправить наружу",s=>s.derived,()=>["Отказ: получатель не допускает CONFIDENTIAL",false]],
 ["Ужесточить политику",s=>!s.restricted,s=>{s.restricted=true;return ["Локальная передача теперь тоже запрещена",true]}]
 ]},
 broker:{title:"Идентичность не заменяет полномочия",desc:"Учебная модель R4-001: локальный посредник сначала проверяет UID клиента, затем его дескриптор и запрошенную операцию. Полной изоляции приложений пока нет.",init:()=>({uid:"Разрешённый UID",valid:true}),view:s=>[["Клиент",s.uid],["Дескриптор",s.valid?"Действует":"Отозван",s.valid?"good":"bad"],["Прямой доступ к БД","Запрещён","bad"],["Интерфейс","Локальный посредник"]],actions:[
 ["Сменить UID",()=>true,s=>{s.uid=s.uid==="Разрешённый UID"?"Чужой UID":"Разрешённый UID";return ["Клиент: "+s.uid,true]}],
 ["Прочитать объект",()=>true,s=>{const ok=s.uid==="Разрешённый UID"&&s.valid;return [ok?"Разрешено: UID и полномочие проверены":s.uid!=="Разрешённый UID"?"Отказ: чужой UID":"Отказ: право отозвано",ok]}],
 ["Административная команда",()=>true,()=>["Отказ: операция вне интерфейса",false]],
 ["Открыть БД напрямую",()=>true,()=>["Отказ: отдельный владелец базы",false]],
 ["Отозвать полномочие",s=>s.valid,s=>{s.valid=false;return ["Администратор отозвал право",true]}]
 ]},
 receipt:{title:"Ответ потерян, транзакция сохранена",desc:"Учебная модель R4-003. Повтор точного запроса с тем же ID возвращает квитанцию, пока право действует. Это не гарантия внешних эффектов.",init:()=>({gen:1,receipt:null,live:true,lost:false}),view:s=>[["Поколение",s.gen],["Квитанция",s.receipt===null?"Нет":"COMMITTED|"+s.receipt],["Ответ",s.lost?"Потерян":"Доступен"],["Право записи",s.live?"Действует":"Отозвано",s.live?"good":"bad"]],actions:[
 ["Записать, потерять ответ",s=>s.live&&s.receipt===null,s=>{s.gen++;s.receipt=s.gen;s.lost=true;return ["Изменения и квитанция зафиксированы, ответ потерян",true]}],
 ["Повторить тот же запрос",s=>s.receipt!==null,s=>{if(!s.live)return ["Отказ: право отозвано",false];s.lost=false;return ["Прежняя квитанция: COMMITTED|"+s.receipt,true]}],
 ["Изменить запрос с тем же ID",s=>s.receipt!==null,()=>["Отказ: ID уже связан с другим запросом",false]],
 ["Восстановить данные",()=>true,s=>{s.gen++;return ["Поколение изменилось, квитанция сохранена",true]}],
 ["Отозвать право",s=>s.live,s=>{s.live=false;return ["Право отозвано",true]}]
 ]},
 effects:{title:"Внешнее действие нельзя отменить историей",desc:"Учебная модель R4-006: после фиксации намерения авария может оставить неопределённый исход. Повтор запрещён даже после восстановления данных.",init:()=>({phase:"PROPOSED",enabled:false,epoch:0,approved:-1,live:true,writes:0,gen:1}),view:s=>[["Журнал",s.phase],["Политика",s.enabled?"Разрешена":"Закрыта",s.enabled?"good":"bad"],["Полномочие",s.live?"Действует":"Отозвано"],["Записи приёмника",s.writes],["Поколение данных",s.gen]],actions:[
 ["Переключить политику",()=>true,s=>{s.enabled=!s.enabled;s.epoch++;return ["Политика изменена; старые одобрения недействительны",true]}],
 ["Одобрить предложение",()=>true,s=>{if(!s.enabled||!s.live||s.phase!=="PROPOSED")return ["Отказ: нет действующего разрешения",false];s.phase="APPROVED";s.approved=s.epoch;return ["Одобрено оператором",true]}],
 ["Выполнить",()=>true,s=>{if(s.phase!=="APPROVED"||!s.enabled||!s.live||s.approved!==s.epoch)return ["Отказ: запуск не разрешён",false];s.writes++;s.phase="CONFIRMED";return ["Действие подтверждено",true]}],
 ["Авария до внешней записи",()=>true,s=>{if(s.phase!=="APPROVED"||!s.enabled||!s.live||s.approved!==s.epoch)return ["Отказ: запуск не разрешён",false];s.phase="IN_FLIGHT_OR_UNKNOWN";return ["Исход неизвестен; повтор запрещён",false]}],
 ["Авария после внешней записи",()=>true,s=>{if(s.phase!=="APPROVED"||!s.enabled||!s.live||s.approved!==s.epoch)return ["Отказ: запуск не разрешён",false];s.writes++;s.phase="IN_FLIGHT_OR_UNKNOWN";return ["Исход неизвестен; повтор запрещён",false]}],
 ["Восстановить данные",()=>true,s=>{s.gen++;return ["Данные восстановлены, журнал эффектов не изменён",true]}],
 ["Отозвать право",s=>s.live,s=>{s.live=false;return ["Право отозвано; уже начатое действие не отменяется",true]}]
 ]}
};
let mode="time",state,events=0;function render(){const m=model[mode];q("#lab-title").textContent=m.title;q("#lab-description").textContent=m.desc;q("#lab-type").textContent="МОДЕЛЬ / "+({time:"01",rights:"02",flow:"03",broker:"04",receipt:"05",effects:"06"}[mode]);const v=q("#visual");v.className="visual-grid";v.replaceChildren(...m.view(state).map(([label,value,cls])=>{const box=el("div",undefined,"stat");box.append(el("small",label),el("strong",String(value),cls));return box}));const c=q("#controls");c.replaceChildren(...m.actions.map(([label,enabled,act])=>{const b=el("button",label);b.disabled=!enabled(state);b.onclick=()=>{const [msg,ok]=act(state);const r=q("#result");r.textContent=msg;r.className="result"+(ok?"":" bad");const li=el("li");li.append(el("span",String(++events).padStart(2,"0")),document.createTextNode(msg));q("#log").prepend(li);while(q("#log").children.length>30)q("#log").lastChild.remove();render()};return b}))}
function reset(next=mode){mode=next;state=model[mode].init();events=0;q("#log").replaceChildren();q("#result").className="result";q("#result").textContent="Готово к эксперименту";document.querySelectorAll("[data-mode]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.mode===mode)));render()}
document.querySelectorAll("[data-mode]").forEach(b=>b.addEventListener("click",()=>reset(b.dataset.mode)));q("#reset").onclick=()=>reset();reset();
const repo="https://github.com/VasiliiBabkin/sedravaos/blob/main/";let docs=[],selected="book1";
function inline(node,line,path){const re=/(`[^`]+`|\*\*[^*]+\*\*|\[[^\]]+\]\([^)]+\))/g;let last=0;for(const m of line.matchAll(re)){node.append(document.createTextNode(line.slice(last,m.index)));const t=m[0];if(t.startsWith("`"))node.append(el("code",t.slice(1,-1)));else if(t.startsWith("**"))node.append(el("strong",t.slice(2,-2)));else{const a=t.match(/^\[([^\]]+)\]\(([^)]+)\)$/);let url;try{url=new URL(a[2],repo+path)}catch{}if(url&&url.protocol==="https:"){const link=el("a",a[1]);link.href=url.href;node.append(link)}else node.append(document.createTextNode(a[1]))}last=m.index+t.length}node.append(document.createTextNode(line.slice(last)))}
function renderMarkdown(md,path){const frag=document.createDocumentFragment();let code=null,list=null;for(const line of md.split("\n")){if(line.startsWith("```")){if(code){frag.append(el("pre",code.join("\n")));code=null}else{code=[]}list=null;continue}if(code){code.push(line);continue}if(!line.trim()){list=null;continue}const h=line.match(/^(#{1,6})\s+(.*)$/);if(h){const n=el("h"+Math.min(h[1].length,3));inline(n,h[2],path);frag.append(n);list=null;continue}const l=line.match(/^(?:[-*] |\d+\. )(.*)$/);if(l){if(!list){list=el("ul");frag.append(list)}const li=el("li");inline(li,l[1],path);list.append(li);continue}list=null;const p=el("p");inline(p,line,path);frag.append(p)}if(code)frag.append(el("pre",code.join("\n")));return frag}
function choose(id,scroll=false){const d=docs.find(x=>x.id===id);if(!d)return;selected=id;q("#doc-kind").textContent=d.kind;q("#doc-source").href=repo+d.path;q("#document").replaceChildren(renderMarkdown(d.text,d.path));q("#document").scrollTop=0;filter();if(scroll)q("#library").scrollIntoView({behavior:"smooth",block:"start"})}
function filter(){const term=q("#search").value.trim().toLocaleLowerCase("ru");const found=docs.filter(d=>(d.title+" "+d.text).toLocaleLowerCase("ru").includes(term));q("#doc-list").replaceChildren(...found.map(d=>{const b=el("button",d.title);b.setAttribute("aria-current",String(d.id===selected));b.onclick=()=>choose(d.id);return b}));q("#doc-count").textContent="Документов: "+found.length;if(!found.length)q("#doc-list").append(el("p","Ничего не найдено","muted"))}
q("#search").addEventListener("input",filter);document.querySelectorAll("[data-doc]").forEach(b=>b.onclick=()=>{q("#search").value="";choose(b.dataset.doc,true)});
fetch("/library.json").then(r=>{if(!r.ok)throw Error("library");return r.json()}).then(data=>{docs=data;choose(selected)}).catch(()=>{q("#document").replaceChildren(el("p","Библиотека недоступна. Оригиналы можно прочитать в репозитории."))});
