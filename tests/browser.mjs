// Run from the Experiments checkout. Keep the ephemeral private URL off the command line.
import {withBrowser as pipe} from "../../World.GOV/scripts/BrowserPipe.mjs";
import {spawn} from "node:child_process";
import {once} from "node:events";
import {mkdtemp,readFile,rm} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {setTimeout as delay} from "node:timers/promises";
import assert from "node:assert/strict";
const url=process.env.LAB_URL;
// Windows Edge may relaunch without inherited pipe handles.
async function withBrowser(executable,events,check,deadline){
  if(process.platform!=="win32")return pipe(executable,events,check,deadline);
  const dir=await mkdtemp(join(tmpdir(),"wg-lab-"));
  const child=spawn(executable,["--headless=new","--no-first-run","--disable-background-networking",
    "--remote-debugging-port=0","--user-data-dir="+dir],{windowsHide:true,stdio:"ignore"});
  const timeout=setTimeout(()=>child.kill(),deadline);
  let socket,send;
  try{
    let address;
    for(let i=0;i<100&&!address;i++){
      await delay(100);
      address=await readFile(join(dir,"DevToolsActivePort"),"utf8").catch(()=>"");
    }
    const [port,path]=address.trim().split(/\r?\n/);
    assert.match(port,/^\d+$/);
    socket=new WebSocket("ws://127.0.0.1:"+port+path);
    await once(socket,"open");
    let id=0;
    const pending=new Map();
    socket.onmessage=event=>{
      const m=JSON.parse(event.data), item=pending.get(m.id);
      if(!item)return;
      clearTimeout(item.timer);
      pending.delete(m.id);
      if(m.error)item.reject(Error(m.error.message));else item.resolve(m.result);
    };
    send=(method,params={},sessionId)=>new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>reject(Error(method)),10000);
      pending.set(++id,{resolve,reject,timer});
      socket.send(JSON.stringify({id,method,params,sessionId}));
    });
    await check(send);
  }finally{
    if(send)await send("Browser.close").catch(()=>child.kill());else child.kill();
    socket?.close();
    clearTimeout(timeout);
    await delay(500);
    await rm(dir,{recursive:true,force:true,maxRetries:6,retryDelay:300});
  }
}
assert.match(url,/^http:\/\/127\.0\.0\.1:\d+\/#[-_a-zA-Z0-9]+$/);
await withBrowser(process.argv[2],()=>{},async send=>{
  let tab,session;
  async function run(expression){
    const x=await send("Runtime.evaluate",{expression,returnByValue:true},session);
    assert.ok(!x.exceptionDetails,expression);
    return x.result.value;
  }
  async function wait(expression){
    for(let i=0;i<200;i++){
      if(await run(expression)) return;
      await delay(200);
    }
    throw Error(expression+" / "+await run("document.getElementById('error')?.innerText+' '+document.getElementById('counts')?.innerText"));
  }
  async function open(){
    tab=(await send("Target.createTarget",{url:"about:blank"})).targetId;
    session=(await send("Target.attachToTarget",{targetId:tab,flatten:true})).sessionId;
    await send("Page.navigate",{url},session);
    await wait("document.getElementById('template')?.options.length===4");
  }
  async function start(){
    await run("$('validate').click()");
    await wait("!$('run').disabled");
    await run("$('run').click()");
    await wait("$('jobs').querySelector('.job button')?.textContent==='Cancel'");
  }
  await open();
  await send("Emulation.setDeviceMetricsOverride",{width:375,height:760,deviceScaleFactor:1,mobile:true},session);
  assert.ok(await run("document.documentElement.scrollWidth<=375"));
  assert.ok(await run("[...document.querySelectorAll('input,select,textarea')].every(x=>x.labels.length)"));
  await run("$('template').focus()");
  await send("Input.dispatchKeyEvent",{type:"keyDown",key:"Tab",windowsVirtualKeyCode:9},session);
  assert.equal(await run("document.activeElement.tagName"),"TEXTAREA");
  await start();
  const key=await run("state.jobs[0].id");
  await send("Target.closeTarget",{targetId:tab});
  await open();
  await wait("state.jobs[0].id==='"+key+"'&&state.jobs[0].steps>0");
  await run("$('jobs').querySelector('button').click()");
  await wait("state.jobs[0].status==='Cancelled'");
  await run("$('template').value='Closure';$('template').onchange()");
  await start();
  await wait("state.jobs[0].status==='Completed'");
  await run("$('jobs').querySelector('button').click()");
  await wait("!!$('viewer').querySelector('input[type=range]')");
  for(const mode of ["verify","replay"]){
    await run("$('viewer').querySelectorAll('button')["+(mode==="verify"?0:1)+"].click()");
    await wait("state.jobs[0].mode==='"+mode+"'&&state.jobs[0].status==='Completed'&&!$('viewer').querySelector('button').disabled");
  }
  await wait("$('viewer').innerText.includes('Prepare local draft')");
  await run("[...$('viewer').querySelectorAll('button')].find(x=>x.textContent==='Prepare local draft').click()");
  await wait("$('viewer').innerText.includes('Review exact files')");
  await run("$('history').click()");
  await wait("$('viewer').querySelector('select')?.options.length===60");
  await run("const slider=$('viewer').querySelector('input');slider.focus()");
  await send("Input.dispatchKeyEvent",{type:"keyDown",key:"ArrowRight",windowsVirtualKeyCode:39},session);
  await wait("slider.value==='2'");
  console.log("Workbench browser journey passed");
},120000);
