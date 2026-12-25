"use strict";
const $ = id => document.getElementById(id);
const token = location.hash.slice(1) || sessionStorage.getItem("lab");
if (location.hash) {
  sessionStorage.setItem("lab", token);
  window.history.replaceState(null, "", "/");
}
const pretty = value => JSON.stringify(value, null, 2);
const el = (tag, text, props = {}) => Object.assign(document.createElement(tag), {textContent:text}, props);
function action(label, fn) {
  return el("button", label, {onclick: () => attempt(fn)});
}
function select(items, value, change) {
  const box = el("select", "");
  items.forEach(item => box.add(new Option(item,item)));
  box.value = value;
  box.onchange = () => change(box.value);
  return box;
}
function labeled(text, field) {
  const label = el("label",text);
  label.append(field);
  return label;
}
function details(label, value) {
  const node = el("details","");
  node.append(el("summary", label), el("pre", pretty(value)));
  return node;
}
async function api(path, body=null) {
  const r = await fetch("/"+path, {method:"POST", headers:{"Content-Type":"application/json","X-Lab":token},
                                  body:JSON.stringify(body)});
  if (!r.ok) throw Error(r.status===403 ? "Open the private link from the current Workbench terminal." :
    "Request rejected. Check values, seed separation, evidence, compatibility and queue capacity.");
  return r.json();
}
async function attempt(fn) {
  $("error").textContent="";
  try {await fn()} catch(e) {$("error").textContent=e.message}
}
function save(name, value) {
  const a = el("a","",{download:name,href:URL.createObjectURL(new Blob([value],{type:"application/octet-stream"}))});
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
let state, plan, selected, signature, approved;
function draft() {
  approved = null;
  $("valid").textContent="Draft";
  $("run").disabled=true;
  $("raw").value=pretty(plan);
  const d=plan.definition, base=d.version===3 ? state.catalog.Dispatch.definition : d;
  const n=d.version===1 ? 1 : base.heldOut.length*state.arms[d.version].length;
  $("work").textContent=n+" evaluation episodes per pass × "+plan.repeats+" pass(es) · "+
    base.steps+" steps maximum each · "+base.seconds+" s per pass. "+
    (d.version===1?"No training.":"Up to 40 training paths per pass. All arms run. Repeats check exact agreement.")+
    " Private destination .local/workbench/.local/runs/w…";
}
function configure(input) {
  plan=structuredClone(input);
  const d=plan.definition, v=d.version, fields=$("fields");
  $("template").value=Object.keys(state.catalog).find(k=>pretty(state.catalog[k])===pretty(plan))||"";
  fields.replaceChildren();
  function field(obj,key,label,type="text") {
    const area=type==="textarea", list=type==="list";
    const node=el(area?"textarea":"input","",{value:list?obj[key].join(", "):obj[key]});
    if(!area) node.type=list?"text":type;
    node.oninput=()=>{
      obj[key]=list?node.value.split(",").map(x=>/^\d+$/.test(x.trim())?Number(x):null):
        type==="number"?node.valueAsNumber:node.value;
      draft();
    };
    return labeled(label,node);
  }
  function choice(obj,key,label,options) {
    return labeled(label,select(options,obj[key],val=>{obj[key]=val;draft()}));
  }
  function pair(...nodes) {
    const line=el("div","",{className:"split"});
    line.append(...nodes);
    fields.append(line);
  }
  fields.append(field(plan,"question","Question","textarea"),field(plan,"hypothesis","Hypothesis","textarea"));
  if(v===3) fields.append(el("p","Reference council · MOT + DOJ · fixed dispatch definition"),details("Bound conditions",state.catalog.Dispatch.definition));
  if(v===1) fields.append(choice(d.hyperparameters,"scenario","Reference scenario",state.actions.scenario),
    field(d,"seed","Episode seed","number"),field(d.hyperparameters,"dispatchIndex","Ordered dispatch index","number"));
  if(v===2) {
    fields.append(choice(d,"agency","Reference schedule",state.actions.schedule));
    pair(field(d,"train","Training seed","number"),field(d,"random","Policy RNG seed","number"));
    fields.append(field(d,"heldOut","Held-out seeds · 1–3 separated by commas","list"));
  }
  if(v!==3) pair(field(d,"steps","Step limit","number"),field(d,"seconds","Wall limit · s","number"));
  if(v!==1) {
    const arms=state.arms[v];
    fields.append(labeled("Baseline",select(arms,plan.baseline,val=>{
      const old=plan.baseline;
      plan.baseline=val;
      plan.candidates=plan.candidates.map(x=>x===val?old:x);
      configure(plan);
    })));
    const group=el("fieldset","");
    group.append(el("legend","Paired comparison arms"));
    for(const arm of arms.filter(a=>a!==plan.baseline)) {
      const check=el("input","",{type:"checkbox",checked:plan.candidates.includes(arm)});
      check.onchange=()=>{
        plan.candidates=check.checked?[...plan.candidates,arm]:plan.candidates.filter(x=>x!==arm);
        draft();
      };
      const label=el("label",arm);label.prepend(check);group.append(label);
    }
    fields.append(group);
  }
  pair(choice(plan,"metric","Primary metric",Object.keys(state.units).filter(k=>v!==1||state.units[k]!=="points")),
       field(plan,"repeats","Passes · 1–3","number"));
  draft();
}
$("raw").oninput=()=>{approved=null;$("run").disabled=true;$("valid").textContent="Import edited JSON first"};
$("load").onclick=()=>attempt(async()=>configure(await api("validate",JSON.parse($("raw").value))));
$("save").onclick=()=>save("plan.json",pretty(plan));
$("validate").onclick=()=>attempt(async()=>{
  const text=pretty(plan);
  if($("raw").value!==text) throw Error("Import the edited JSON first.");
  const validated=await api("validate",plan);
  if(text!==pretty(plan)||text!==$("raw").value)return;
  approved=validated;
  $("valid").textContent="Validated configuration";
  $("run").disabled=false;
});
$("run").onclick=()=>attempt(async()=>{
  $("run").disabled=true;
  if(!approved)return;
  await api("run",approved);
  $("valid").textContent="Queued";
  await refresh();
});
function table(headers,rows) {
  const box=el("div","",{className:"scroll",tabIndex:0}), t=el("table","");
  const head=t.createTHead().insertRow();
  headers.forEach(h=>head.append(el("th",h,{scope:"col"})));
  const body=t.createTBody();
  for(const [name,...values] of rows){
    const row=body.insertRow();row.append(el("th",name,{scope:"row"}));
    for(const value of values)row.insertCell().append(value);
  }
  box.append(t);return box;
}
function playback(target,trials) {
  const panel=el("div",""), caption=el("p",""),frame=el("pre","");
  const range=el("input","",{type:"range",min:1});
  let trial;
  function show() {
    caption.textContent="Step "+range.value+" / "+range.max+" · "+trial.stop;
    frame.textContent=pretty({...trial.frames[range.value-1],after:trial.frames[range.value]?.before||
      (+range.value===trial.frames.length?trial.state:undefined)});
  }
  function choose(i) {
    trial=trials[i];range.max=trial.frames.length;range.value=1;show();
  }
  const box=select(trials.map((t,i)=>[i+1,t.group,t.arm,t.seed,t.stop].filter(Boolean).join(" · ")),"",()=>choose(box.selectedIndex));
  box.selectedIndex=0;
  range.oninput=show;
  panel.append(el("h3","Recorded actions"),labeled("Trial",box),labeled("Operation",range),caption,frame);
  choose(0);target.append(panel);
}
const viewer=$("viewer");
$("history").onclick=()=>attempt(async()=>{
  const h=await api("history");
  selected=null;
  viewer.replaceChildren(el("h2",h.revision),el("p","Manifest selection · file digest matched. Historical evidence only. Six deadlocks, zero solved. Hosted delivery unconfirmed."));
  const {registrations,...meta}=h;
  viewer.append(details("Original provenance",meta));
  playback(viewer,registrations.flatMap(g=>g.trials.map(t=>({...t,group:g.name}))));
  viewer.scrollIntoView();
});
const fmt=x=>Number(x.toFixed(3));
async function inspect(id,scroll=true) {
  const data=await api("inspect",id),e=data.evidence,p=e.plan;
  selected=id;
  const job=state.jobs.find(j=>j.id===id);
  viewer.replaceChildren(el("h2",job.title),el("p",p.question),el("p",p.hypothesis));
  const controls=el("div","",{className:"buttons"});
  const checks=data.checks;
  for(const [op,label] of [["verify","Verify execution"],["replay","Replay actions"]]){
    const button=action(label,async()=>{await api(op,id);await refresh()});
    button.disabled=!data.compatible||state.jobs.some(j=>j.parent===id&&active(j));
    controls.append(button);
  }
  viewer.append(el("p",["File digest matched",data.compatible?"Compatible":"Incompatible installation",
    checks.verify?"Verified":"Execution verification outstanding",checks.replay?"Replay-verified":"Replay outstanding"].join(" · "),{className:"notice"}),
    controls,details("Provenance, plan and SDK metadata",{...e,metadata:data.metadata}),
    action("Export effective plan",()=>save("paired-v1.json",pretty(p))),
    action("Reuse as draft",()=>{configure(p);$("template").focus()}),el("p",state.limitations));
  const chart=el("div","");
  function draw(metric) {
    const rows=data.comparisons[metric];
    const values=rows.flatMap(r=>r.values);
    const min=Math.min(0,...values),max=Math.max(1,...values);
    chart.replaceChildren(table(["Arm","n","Seed values","Mean","Median","SD","Paired Δ","Δ by seed"],rows.map(r=>
      [r.arm,r.n,r.values.join(", "),fmt(r.mean),fmt(r.median),fmt(r.spread),fmt(r.difference),r.delta.join(", ")])));
    chart.append(el("p","One dot per seed, in plan order · "+min+" to "+max+" "+state.units[metric]));
    for(const r of rows){
      const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
      svg.setAttribute("viewBox","0 0 400 30");
      svg.setAttribute("aria-hidden","true");
      const x=v=>6+388*(v-min)/(max-min);
      function mark(tag,attrs){
        const node=document.createElementNS(svg.namespaceURI,tag);
        for(const [k,v] of Object.entries(attrs))node.setAttribute(k,v);
        svg.append(node);
      }
      mark("line",{x1:6,x2:394,y1:15,y2:15,stroke:"#cbd8db"});
      mark("line",{x1:x(0),x2:x(0),y1:0,y2:30,stroke:"#102b43"});
      r.values.forEach((v,i)=>mark("circle",{cx:x(v),cy:15+(i-(r.n-1)/2)*10,r:4,fill:"#096e63"}));
      chart.append(el("strong",r.arm+" · mean "+fmt(r.mean)),svg);
    }
  }
  viewer.append(el("h3","Paired outcomes"),el("p","Δ against "+p.baseline+" · population SD · seeds in plan order. Only arms within this run are compared."),
    labeled("Metric and unit",select(Object.keys(data.comparisons).map(k=>k+" · "+state.units[k]),p.metric+" · "+state.units[p.metric],x=>draw(x.split(" ")[0]))),chart);
  draw(p.metric);
  viewer.append(el("h3","All evaluation trials"),table(["Strategy","Seed","Stop","Reward","Reported","Solved","Spent"],data.trials.map(t=>
    [t.arm,t.seed,t.stop,t.metrics.official??"—",t.metrics.reported,t.metrics.solved,t.metrics.spent])),
    el("p","Reward in official points · reported and solved in cases · expenditure in budget units."));
  playback(viewer,data.trials);
  viewer.append(el("h3","Publication review"));
  if(checks.verify&&checks.replay&&data.compatible&&e.code===state.code) {
    const zone=el("div","");
    async function prepare(review,stored=false) {
      const pack=await api(stored?"pack":review?"candidate":"draft",id);
      zone.replaceChildren(el("p",pack.status),details("Review exact files",pack.files));
      for(const [name,text] of Object.entries(pack.files))zone.append(action("Save "+name,()=>save(name,text)));
      if(!review&&e.revision&&!pack.files["manifest.json"]){
        const confirm=el("input","",{type:"checkbox"});
        zone.append(labeled("I checked methods, actual replay, negative results, attribution, rights and public disclosure.",confirm),
          action("Prepare candidate",()=>{if(!confirm.checked)throw Error("Complete review first.");return prepare(true)}));
      }
    }
    viewer.append(action("Prepare local draft",()=>prepare(false)),zone);
    if(job.pack)viewer.append(action("Open saved files",()=>prepare(false,true)));
  } else viewer.append(el("p","Requires compatible study code, exact verification and action replay."));
  if(scroll)viewer.scrollIntoView();
}
function active(j){return ["Running","Pending"].includes(j.status)}
function render() {
  const counts={};
  for(const j of state.jobs)counts[j.status]=(counts[j.status]||0)+1;
  $("counts").textContent=Object.entries(counts).map(([k,v])=>v+" "+k).join(" · ")||"No jobs yet. One worker, four queue slots.";
  const list=$("jobs"), focus=document.activeElement.id;
  const open=new Set([...list.querySelectorAll("details[open]")].map(x=>x.id));
  list.replaceChildren();
  for(const j of state.jobs) {
    const row=el("article","",{className:"job"}), text=el("div","");
    const latency=j.choiceMicros||[];
    text.append(el("b",j.title+" / "+j.mode+" · "+j.status),el("span",new Date(j.created*1000).toLocaleString()+
      " · "+j.episodes+" episodes · "+j.steps+" steps"+(j.elapsed?" · "+j.elapsed+" s":"")));
    if(j.metrics)text.append(el("p","Latest episode · "+Object.entries(j.metrics).map(([k,v])=>k+" "+v).join(" · ")));
    if(j.reason)text.append(el("p",j.reason,{className:"bad"}));
    if(j.preparation)text.append(el("p",j.preparation));
    if(j.mode==="run"&&j.status==="Completed"){
      const label=[];
      for(const op of ["verify","replay"]){
        const check=state.jobs.find(c=>c.parent===j.id&&c.mode===op);
        if(check?.status==="Completed")label.push(op==="verify"?"Verified":"Replay-verified");
      }
      text.append(el("p",label.join(" · ")||"Execution only · verification outstanding"));
    }
    const logs=details("Log · "+j.id.slice(0,9),{...j,choiceMicros:undefined,
      meanObservationToStepMicroseconds:latency.length?fmt(latency.reduce((a,b)=>a+b)/latency.length):null});
    logs.id="log"+j.id;logs.open=open.has(logs.id);
    text.append(logs);row.append(text);
    if(active(j)||j.status==="Completed"){
      const button=active(j)?action("Cancel",async()=>{await api("cancel",j.id);await refresh()}):
        action("Inspect",()=>inspect(j.parent||j.id));
      button.id="job"+j.id;row.append(button);
    }
    list.append(row);
  }
  if(focus.startsWith("job"))$(focus)?.focus({preventScroll:true});
}
async function refresh(){
  const next=await api("state");
  if(!state){
    $("connection").textContent="SDK connected · reference 1/1/1 · "+next.actions.scenario.length+" scenarios · "+next.actions.schedule.length+" schedules · show pins";
    $("machine").textContent=pretty({...next,jobs:undefined,catalog:undefined});
    for(const name of Object.keys(next.catalog))$("template").add(new Option(name,name));
    $("template").onchange=()=>configure(state.catalog[$("template").value]);
    $("template").value="Service gap · paired";
    state=next; $("template").onchange();
  }
  const changed=selected&&next.jobs.some(j=>j.parent===selected&&state.jobs.find(x=>x.id===j.id)?.status!==j.status);
  state=next;
  const sig=JSON.stringify(next.jobs);
  if(sig!==signature){signature=sig;render()}
  if(changed)await inspect(selected,false);
}
async function poll(){
  try{await refresh()}catch(e){$("error").textContent=e.message}
  setTimeout(poll,1500);
}
poll();
