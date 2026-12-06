"use strict";
const $ = id => document.getElementById(id);
const departments = {"Sales":"Продажи","Research & Development":"Разработка","Human Resources":"HR"};
const roles = {"Sales Executive":"Менеджер по продажам","Research Scientist":"Исследователь","Laboratory Technician":"Лаборант","Manufacturing Director":"Руководитель производства","Healthcare Representative":"Медицинский представитель","Manager":"Руководитель","Sales Representative":"Торговый представитель","Research Director":"Директор исследований","Human Resources":"HR-специалист"};
const key = "people-signal-company-october-v1";
let saved = {};
try { saved = JSON.parse(localStorage.getItem(key) || "{}") || {}; } catch { $("message").textContent = "Не удалось прочитать сохранённые заметки."; }
let employees = [], filtered = [], page = 0, selected = null;
const size = 12;
let sortKey = "signals", sortDirection = -1;
const collator = new Intl.Collator("ru", {numeric:true});
function sortValue(p) {
  switch (sortKey) {
    case "name": return p.FullName;
    case "department": return departments[p.Department];
    case "priority": return level(p);
    case "status": return state(p.EmployeeNumber).status;
    default: return signals(p).length;
  }
}
const statuses = ["Новый","В работе","Проверено","Без сигналов"];
function state(id) { const p = employees.find(p=>p.EmployeeNumber===id); const s = saved[id] || p?.review; if (p && missingFields(p).length && s?.status === "Без сигналов") return {...s, status:"Новый"}; return s && statuses.includes(s.status) ? s : {status:"Новый",note:""}; }
function validScore(v) { return (typeof v === "number" || (typeof v === "string" && v.trim() !== "")) && Number.isInteger(Number(v)) && Number(v) >= 1 && Number(v) <= 4; }
function missingFields(p) { return [["OverTime", "Сверхурочная работа", v => v === "Yes" || v === "No"], ["JobSatisfaction", "Удовлетворённость", validScore], ["WorkLifeBalance", "Баланс работы и жизни", validScore]].filter(([field,,valid]) => !valid(p[field])).map(([,name]) => name); }
function signals(p) { return [p.OverTime === "Yes" && "Сверхурочная работа",validScore(p.JobSatisfaction) && Number(p.JobSatisfaction)<=2 && "Низкая удовлетворённость",validScore(p.WorkLifeBalance) && Number(p.WorkLifeBalance)<=2 && "Низкий баланс работы и жизни"].filter(Boolean); }
function level(p) { return missingFields(p).length ? -1 : Math.min(signals(p).length,2); }
function label(p) { return level(p) === -1 ? "Нет данных" : ["Без сигналов","Обычный","Повышенный"][level(p)]; }
function scoreText(v) { return validScore(v) ? escapeHTML(v) + " из 4" : "Нет данных"; }
function escapeHTML(value) { return String(value).replace(/[&<>"']/g, c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }
function render() {
  const signaled=employees.filter(p=>signals(p).length);
  const reviewed=signaled.filter(p=>state(p.EmployeeNumber).status==="Проверено").length;
  $("month-summary").textContent="За октябрь: "+signaled.length+" сотрудников с сигналами. Проверено "+reviewed+" из "+signaled.length+" ("+(signaled.length ? Math.round(reviewed/signaled.length*100) : 0)+"%). В работе — "+signaled.filter(p=>state(p.EmployeeNumber).status==="В работе").length+".";

  filtered=employees.filter(p=>
    p.FullName.toLocaleLowerCase("ru").replaceAll("ё","е").includes($("search").value.trim().toLocaleLowerCase("ru").replaceAll("ё","е")) &&
    (!$("department").value || p.Department===$("department").value) &&
    (!$("level").value || String(level(p))===$("level").value) &&
    (!$("status").value || state(p.EmployeeNumber).status===$("status").value)
    ).sort((a,b)=>{
    const left=sortValue(a), right=sortValue(b);
    const comparison=typeof left==="number" ? left-right : collator.compare(left,right);
    return comparison*sortDirection || collator.compare(a.FullName,b.FullName);
  });
  document.querySelectorAll("[data-sort]").forEach(button=>{
    const active=button.dataset.sort===sortKey;
    button.closest("th").setAttribute("aria-sort",active ? (sortDirection===1 ? "ascending" : "descending") : "none");
    button.querySelector("span").textContent=active ? (sortDirection===1 ? "↑" : "↓") : "↕";
  });
  $("department-bars").innerHTML=Object.entries(departments).map(([key,name])=>{
    const members=filtered.filter(p=>p.Department===key);
    if(!members.length) return "";
    const rated=members.filter(p=>validScore(p.JobSatisfaction));
    if(!rated.length) return '<div class="department-row"><div class="department-label">'+name+'</div><p class="muted">Нет данных об удовлетворённости</p></div>';
    const mean=rated.reduce((sum,p)=>sum+Number(p.JobSatisfaction),0)/rated.length;
    const value=mean.toLocaleString("ru",{minimumFractionDigits:2,maximumFractionDigits:2});
    return '<div class="department-row"><div class="department-label">'+name+'<small>'+rated.length+' из '+members.length+' сотрудников с данными</small></div><div class="bar-track" role="img" aria-label="'+name+': '+value+' из 4, сотрудников: '+members.length+'"><div class="bar-fill" style="width:'+mean/4*100+'%"></div></div><strong>'+value+' <small>/ 4</small></strong></div>';
  }).join("") || '<p class="muted">Нет сотрудников для расчёта. Измените фильтры.</p>';
  page=Math.min(page,Math.max(0,Math.ceil(filtered.length/size)-1));
  $("total").textContent=filtered.length.toLocaleString("ru");
  $("priority").textContent=filtered.filter(p=>level(p)===2).length;
  $("new").textContent=filtered.filter(p=>signals(p).length && state(p.EmployeeNumber).status==="Новый").length;
  $("progress").textContent=filtered.filter(p=>state(p.EmployeeNumber).status==="В работе").length;
  $("count").textContent=filtered.length+" профилей";
  $("rows").innerHTML=filtered.slice(page*size,(page+1)*size).map(p=>'<tr class="'+(selected===p.EmployeeNumber?'selected':'')+'"><td><button class="person" data-id="'+p.EmployeeNumber+'">'+escapeHTML(p.FullName)+'</button><small>'+escapeHTML(roles[p.JobRole]||p.JobRole)+'</small></td><td>'+departments[p.Department]+'</td><td><span class="badge b'+level(p)+'">'+label(p)+'</span></td><td>'+signals(p).length+'<small>'+(missingFields(p).length ? ('Не хватает данных: '+missingFields(p).map(escapeHTML).join(', ')+(signals(p).length ? '<br>'+signals(p).map(escapeHTML).join('<br>') : '')) : signals(p).length ? signals(p).map(escapeHTML).join('<br>') : 'Отклонений по правилам нет')+'</small></td><td>'+state(p.EmployeeNumber).status+'</td></tr>').join("") || '<tr><td colspan="5">По выбранным фильтрам сотрудников нет. Измените условия поиска.</td></tr>';
  $("prev").disabled=page===0; $("next").disabled=(page+1)*size>=filtered.length;
  $("page").textContent=filtered.length ? (page*size+1)+"–"+Math.min((page+1)*size,filtered.length)+" из "+filtered.length : "0 профилей";
}
function profile(id) {
  selected=id;
  const p=employees.find(p=>p.EmployeeNumber===id), s=state(id), history=p.kpi;
  let chart='<p class="muted">История KPI отсутствует.</p>';
  if(history.length) {
    const values=history.map(h=>h.value), low=Math.min(...values,90)-3, high=Math.max(...values,110)+3;
    const points=values.map((v,i)=>(10+i*260/Math.max(1,values.length-1))+","+(98-(v-low)/(high-low)*85)).join(" ");
    chart='<svg viewBox="0 0 280 110" role="img" aria-label="Демонстрационная динамика выполнения KPI"><polyline fill="none" stroke="#278877" stroke-width="2.5" points="'+points+'"/></svg><div class="chart-labels">'+history.map(h=>'<span>'+h.month.slice(8)+'.10</span>').join("")+'</div><p class="muted">'+values.map(v=>v.toFixed(1)+'%').join(' · ')+'</p>';
  }
  $("profile").innerHTML='<button id="close-profile" class="close-profile">Закрыть карточку</button><span class="eyebrow">ПРОФИЛЬ</span><h3>'+escapeHTML(p.FullName)+'</h3><p class="muted">'+departments[p.Department]+' · '+escapeHTML(roles[p.JobRole]||p.JobRole)+'</p><span class="badge b'+level(p)+'">'+label(p)+(level(p) < 0 ? '' : ' приоритет')+'</span><dl class="facts"><div><dt>Стаж в компании</dt><dd>'+p.YearsAtCompany+' г.</dd></div><div><dt>На текущей роли</dt><dd>'+p.YearsInCurrentRole+' г.</dd></div><div><dt>Удовлетворённость</dt><dd>'+scoreText(p.JobSatisfaction)+'</dd></div><div><dt>Работа и жизнь</dt><dd>'+scoreText(p.WorkLifeBalance)+'</dd></div></dl><h4>Что проверить</h4><ul>'+signals(p).map(t=>'<li>'+t+'</li>').join("")+'</ul>'+(missingFields(p).length ? '<p class="muted">Приоритет не определён. Не хватает данных: '+missingFields(p).map(escapeHTML).join(', ')+'. Сигналы показаны только по доступным данным; итоговый приоритет не определён.</p>' : !signals(p).length ? '<p class="muted">Сигналы по заданным правилам отсутствуют.</p>' : '')+'<details><summary>KPI · демонстрационные данные</summary><p class="muted">Доступно для примера; KPI не входит в расчёт сигналов и не доказывает риск ухода.</p>'+chart+'</details><h4>Результат проверки</h4><label>Статус<select id="review-status">'+statuses.map(t=>'<option'+(s.status===t?' selected':'')+'>'+t+'</option>').join("")+'</select></label><label>Заметка и следующий шаг<textarea id="note" placeholder="Например, уточнить нагрузку у руководителя">'+escapeHTML(s.note||"")+'</textarea></label><button id="save">Сохранить результат</button><p class="muted">Сохраняется только в этом браузере.</p>';
  $("profile").classList.add("opened");
  $("close-profile").onclick=()=>{$("profile").classList.remove("opened");};
  $("save").onclick=()=>{
    if (missingFields(p).length && $("review-status").value === "Без сигналов") { $("message").textContent="При неполных данных нельзя выбрать статус «Без сигналов»."; return; }
    const updated={...saved,[id]:{status:$("review-status").value,note:$("note").value}};
    try { localStorage.setItem(key,JSON.stringify(updated)); saved=updated; $("message").textContent="Результат проверки: "+p.FullName+" — сохранён."; render(); }
    catch { $("message").textContent="Браузер запретил сохранение. Скопируйте заметку перед закрытием страницы."; }
  };
  render();
}
document.querySelectorAll("[data-sort]").forEach(button=>button.addEventListener("click",()=>{
  const nextKey=button.dataset.sort;
  sortDirection=sortKey===nextKey ? -sortDirection : (["priority","signals"].includes(nextKey) ? -1 : 1);
  sortKey=nextKey;
  page=0;
  render();
}));
$("rows").onclick=e=>{ const button=e.target.closest("[data-id]"); if(button) profile(button.dataset.id); };
for(const id of ["search","department","level","status"]) $(id).addEventListener("input",()=>{page=0;render();});
$("prev").onclick=()=>{page--;render();}; $("next").onclick=()=>{page++;render();};
$("export").onclick=()=>{
  const rows=[["ФИО","Подразделение","Должность","Приоритет по правилам","Число сигналов","Статус"],...filtered.map(p=>[p.FullName,departments[p.Department],roles[p.JobRole]||p.JobRole,label(p),signals(p).length,state(p.EmployeeNumber).status])];
  const csv=String.fromCharCode(65279)+rows.map(r=>r.map(v=>'"'+String(v).replace(/"/g,'""')+'"').join(";")).join(String.fromCharCode(13,10));
  const blob=new Blob([csv],{type:"text/csv;charset=utf-8"});
  const url=URL.createObjectURL(blob), a=document.createElement("a"); a.href=url;a.download="hr-review.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
};
fetch("company-demo.json").then(r=>{if(!r.ok)throw Error();return r.json();}).then(data=>{
  employees=data;
  Object.keys(departments).forEach(d=>{const o=document.createElement("option");o.value=d;o.textContent=departments[d];$("department").append(o);});
  render();
}).catch(()=>{$("rows").innerHTML='<tr><td colspan="5">Не удалось загрузить профили. Проверьте локальный сервер и обновите страницу.</td></tr>';$("export").disabled=true;});
