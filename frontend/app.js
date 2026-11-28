"use strict";
const $=id=>document.getElementById(id);
function el(tag,txt,cls){const n=document.createElement(tag);if(txt!==undefined)n.textContent=txt;if(cls)n.className=cls;return n;}
let current=null,tab="chart",history=[];
const fmt=n=>new Intl.NumberFormat("es-ES",{maximumFractionDigits:2}).format(n);
function button(label,fn){const b=el("button",label);b.type="button";b.addEventListener("click",fn);return b;}
function renderHistory(){ $("history").replaceChildren(...history.map(d=>button(d.question,()=>select(d,false))));}
function select(d,save=true){current=d;tab="chart";$("question").value="";$("chat").replaceChildren(el("div",d.question,"bubble user"),el("div","RESPUESTA SIMULADA\n"+d.answer,"bubble answer"));$("results").hidden=false;if(save){history.unshift(d);renderHistory();}renderTrace();renderView();}
function renderTrace(){ $("trace").replaceChildren(...traceFor(current).map(t=>{const d=el("details");d.append(el("summary",t.step+". "+t.tool),el("pre",JSON.stringify(t,null,2)));return d;}));}
function renderView(){document.querySelectorAll("[data-tab]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.tab===tab)));const v=$("view");v.replaceChildren();if(!current)return;const d=current;v.append(el("p","Datos ficticios · "+d.indicator+" ("+d.unit+")","muted"));
if(tab==="chart"){const max=Math.max(...d.rows.map(r=>r[1]),1);d.rows.forEach(([year,value])=>{const row=el("div",undefined,"barrow"),track=el("div",undefined,"track");const meter=el("meter");meter.min=0;meter.max=max;meter.value=value;meter.setAttribute("aria-label",year+": "+fmt(value)+" "+d.unit);meter.className="chart-meter";track.append(meter);row.append(el("span",year),track,el("strong",fmt(value)));v.append(row);});}
if(tab==="data"){const t=el("table"),head=el("thead"),hr=el("tr");["Periodo",d.indicator+" ("+d.unit+")"].forEach(x=>{const th=el("th",x);th.scope="col";hr.append(th);});head.append(hr);const body=el("tbody");d.rows.forEach(r=>{const tr=el("tr");tr.append(el("td",r[0]),el("td",fmt(r[1])));body.append(tr);});t.append(head,body);v.append(t);}
if(tab==="sources"){v.append(el("p","Operación de referencia: "+d.operation),el("p","No se ha consultado ninguna tabla oficial. DEMO-"+d.id+" es un identificador ficticio; los filtros y valores son ilustrativos."));const a=el("a","Consultar la web oficial del INE");a.href="https://www.ine.es/";v.append(a);}
if(tab==="log"){v.append(el("pre",traceFor(d).map(t=>"[SIMULADO] "+t.step+" · "+t.tool).join("\n")+"\nLlamadas reales: 0 · Coste real: 0 USD"));}}
function download(name,content,type){const url=URL.createObjectURL(new Blob([content],{type})),a=el("a");a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
$("csv").addEventListener("click",()=>{if(current)download("DEMO-FICTICIO-"+current.id+".csv","simulado;periodo;valor;unidad\n"+current.rows.map(r=>"true;"+r[0]+";"+r[1]+";"+current.unit).join("\n"),"text/csv;charset=utf-8");});
$("json").addEventListener("click",()=>{if(current)download("DEMO-FICTICIO-"+current.id+".json",JSON.stringify({simulated:true,demo:current,trace:traceFor(current)},null,2),"application/json");});
document.querySelectorAll("[data-tab]").forEach(b=>b.addEventListener("click",()=>{tab=b.dataset.tab;renderView();}));
$("examples").append(...DEMOS.map(d=>button(d.question,()=>select(d))));
$("reset").addEventListener("click",()=>{current=null;$("results").hidden=true;$("chat").replaceChildren(el("p","Selecciona un ejemplo para comenzar."));$("trace").replaceChildren(el("p","Selecciona una consulta."));$("question").value="";$("question").focus();});
$("ask").addEventListener("submit",e=>{e.preventDefault();const q=$("question").value.trim();if(!q)return;const d=DEMOS.find(x=>x.question.toLocaleLowerCase("es")===q.toLocaleLowerCase("es"));if(d){select(d);return;}current=null;$("results").hidden=true;$("trace").replaceChildren(el("p","No se realizaron llamadas."));$("chat").replaceChildren(el("div",q,"bubble user"),el("div","Esta pregunta no está disponible en la demo. En F1 no hay LLM ni MCP conectado. Selecciona uno de los ejemplos.","bubble answer"));});
