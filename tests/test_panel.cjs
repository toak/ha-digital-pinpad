/* Browser smoke test of the admin panel using a simulated HA WebSocket.
 * Run with: CHROMIUM_PATH=/usr/bin/chromium node tests/test_panel.cjs
 * Requires Playwright and Chromium (development only). */
const assert=require("node:assert/strict");
const path=require("node:path");
const { chromium }=require("playwright");
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||undefined, args:["--no-sandbox"]});
  try {
    for(const width of [320,390,720,768,1140,1440]){
    const page=await browser.newPage({viewport:{width,height:844}});
    page.on("pageerror", e=>{throw e;});
    page.on("dialog", dialog=>dialog.accept());
    await page.setContent('<html><body style="margin:0"><digital-pinpad-panel></digital-pinpad-panel></body></html>');
    await page.addScriptTag({path:path.join(__dirname,"../custom_components/digital_pinpad/panel.js")});
    await page.evaluate(()=>{
      const now=Date.now()/1000;
      const component=document.querySelector("digital-pinpad-panel");
      const data={security:{policy:{recoverable:true,retention:90,interval:90,recent_login:false,startup_hold:false},revision:3,
        warnings:["No subnet restriction"],grants:[{id:"1",flags:["Never expires","Unlimited openings"]}]},enabled:true,url:"https://door.example.test:8787",qr:"iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZsAAAAASUVORK5CYII=",max_days:30,default_opener:"lock.front",openers:[{id:"lock.front",name:"Entrance"},{id:"cover.garage",name:"Garage"}],
        guests:[{id:"1",name:"Family",expires:null,remaining:null,recoverable:true,openers:["lock.front"],opener_configured:true},
          {id:"2",name:"Visitors",expires:now+172800,remaining:8,recoverable:false,openers:["cover.garage"],opener_configured:true},
          {id:"3",name:"<img src=x onerror=alert(1)>",expires:now+86400,remaining:1,recoverable:true,openers:["lock.removed"],opener_configured:false}],
        activity:[{time:now,action:"created",name:"Family"}]};
      const calls=[];window.calls=calls;
      window.panel=component;
      window.mockHass={user:{is_admin:true},locale:{language:"en"},callWS:async(msg)=>{
        calls.push(msg);
        if(msg.action==="audit")return {events:[{time:now,action:"reviewed",guest_id:"1"}]};
        if(msg.action==="set_policy")data.security.policy=msg.policy;
        if(msg.action==="get")return structuredClone(data);
        if(msg.action==="share")return {...data.guests.find(g=>g.id===msg.guest_id),pin:"012345"};
        if(msg.action==="reveal")return {pin:"012345"};
        if(msg.action==="create"){data.guests.push({id:"4",name:msg.name,expires:null,remaining:null,recoverable:true,openers:msg.openers,opener_configured:true});return {guest_id:"4",pin:msg.pin||"654321"};}
        if(msg.action==="set_openers"){const g=data.guests.find(g=>g.id===msg.guest_id);g.openers=msg.openers;g.opener_configured=true;}
        if(msg.action==="edit")data.guests.find(g=>g.id===msg.guest_id).name=msg.name;
        if(msg.action==="set_paused")data.guests.find(g=>g.id===msg.guest_id).paused=msg.paused;
        if(msg.action==="revoke")data.guests=data.guests.filter(g=>g.id!==msg.guest_id);
        if(msg.action==="revoke_all")data.guests=[];
        if(msg.action==="set_opener_name"){const o=data.openers.find(o=>o.id===msg.opener);o.name=msg.name;o.alias=msg.name;}
        if(msg.action==="set_enabled")data.enabled=msg.enabled;
        return {};
      }};
      component.hass=window.mockHass;
    });
    await page.evaluate(exercisePanel);
    await page.close();
    }
    console.log("Admin panel browser smoke test passed.");
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});

async function exercisePanel(){
  const p=window.panel, root=p.shadowRoot;
  const q=s=>root.querySelector(s), count=s=>root.querySelectorAll(s).length;
  const check=(ok,message)=>{if(!ok)throw Error(message+" at "+innerWidth);};
  const settle=()=>new Promise(resolve=>setTimeout(resolve,0));
  const act=(action,id)=>q('[data-action="'+action+'"]'+(id?'[data-id="'+id+'"]':'')).click();
  const fill=(selector,value,event="input")=>{
    const input=q(selector);
    input.value=value;
    input.dispatchEvent(new Event(event,{bubbles:true}));
  };
  const fit=stage=>{
    for(const node of [document.documentElement,p,q("main"),q("dialog"),q("dialog form")].filter(Boolean))
      check(node.scrollWidth<=node.clientWidth+1,stage+" overflow "+node.tagName+" "+node.scrollWidth+"/"+node.clientWidth);
  };
  const confirmations=[];
  let accept=true;
  const old=window.confirm;
  window.confirm=message=>{confirmations.push(message);return accept;};
  await settle();
  check(count(".guest")===3&&!q("form")&&!q("img"),"initial isolated list");
  fit("list");
  check(getComputedStyle(q(".headings")).display===(innerWidth<=720?"none":"grid"),"breakpoint");
  fill(".search input","family");
  check(count(".guest")===1,"search");
  fill(".search input","");
  fill("#status","Not configured","change");
  check(count(".guest")===1,"status");
  fill("#status","","change");
  act("sort","name");
  check(q(".row-main").dataset.id==="2","descending name");
  act("details","1");
  fit("detail");
  const shared=[];
  Object.defineProperty(navigator,"share",{configurable:true,value:async({text})=>shared.push(text)});
  Object.defineProperty(navigator,"canShare",{configurable:true,value:()=>true});
  act("share","1");await settle();
  check(shared.length===1&&shared[0].includes("012345")&&!root.innerHTML.includes("012345"),"masked sharing");
  act("reveal","1");await settle();
  check(q(".pin").textContent==="012345","revealed");
  act("hide","1");check(!root.innerHTML.includes("012345"),"hidden");
  act("openers","1");
  q('input[value="cover.garage"]').click();
  q("dialog [type=submit]").click();await settle();
  check(q(".opener-label").textContent.includes("Garage"),"assignment");
  act("edit","1");
  check(count("form")===1&&!q("#create-pin"),"single edit");
  fit("edit");
  check(q("[name=guest_access_code]").disabled,"replacement locked");
  fill("[name=guest_display_name]","Changed");
  accept=false;act("close");
  check(q("[name=guest_display_name]").value==="Changed","dirty close");
  accept=true;
  q("dialog [type=submit]").click();await settle();
  check(!("pin" in window.calls.find(m=>m.action==="edit")),"no unintended replacement");
  act("pause","1");await settle();
  check(q(".paused"),"paused");
  act("options","1");act("pause","1");await settle();
  check(!q(".paused"),"resumed");
  act("tab","activity");fit("activity");
  check(q(".event")&&!q(".guest"),"activity only");
  fill('[data-filter=action]',"created","change");
  check(q(".event"),"filter activity");
  act("tab","qr");fit("QR");
  check(q("img.qr")&&q("[download]")&&q('[href$="/qr"]'),"QR preview");
  act("tab","settings");fit("settings");
  const protection=q("#protection");
  protection.closest("details").open=true;
  fit("protection");
  protection.querySelector("[name=recoverable]").click();
  accept=false; protection.querySelector("button").click();
  check(!window.calls.some(m=>m.action==="set_policy"),"cancel erase");
  accept=true;protection.querySelector("button").click();await settle();
  const change=window.calls.find(m=>m.action==="set_policy");
  check(change.erase&&change.revision===3&&!change.policy.recoverable,"explicit erase");
  act("audit");await settle();
  check(q("#audit-results").textContent.includes("Review confirmed"),"audit");
  let exported;
  const oldCreate=URL.createObjectURL,oldClick=HTMLAnchorElement.prototype.click;
  URL.createObjectURL=blob=>{exported=blob;return "blob:test";};
  HTMLAnchorElement.prototype.click=()=>{};
  act("csv");await settle();
  URL.createObjectURL=oldCreate;HTMLAnchorElement.prototype.click=oldClick;
  const csv=await exported.text();
  check(csv.includes("time_utc,event,guest_id")&&csv.includes(",reviewed,1")&&!csv.includes("Family"),"minimal CSV");
  q("[data-action=finish_review]").closest("details").open=true;
  fit("review");
  act("finish_review");await settle();
  check(window.calls.some(m=>m.action==="finish_review"&&m.confirm),"confirmed review");
  act("toggle");await settle();
  check(q("[role=switch]").getAttribute("aria-checked")==="false","toggle");
  act("toggle");await settle();
  act("source","lock.front");
  check(count("form")===1&&q("select[name=source]"),"single status source");
  act("close");
  act("alias","lock.front");
  check(count("form")===1,"single alias");
  fill('[data-alias-opener="lock.front"] input',"Haustüre");
  q('[data-alias-opener="lock.front"] button').click();await settle();
  act("tab","pins");act("new");
  check(count("form")===1&&!q("details.advanced").open,"simple creation");
  fit("create");
  check(Math.abs(q("dialog").offsetWidth-(innerWidth<=720?innerWidth:560))<20,"modal sizing");
  q("summary").click();fit("advanced");
  const form=q("#create-pin");
  fill("[name=guest_display_name]","Test guest");
  q('input[value="cover.garage"]').click();
  fill("[name=guest_access_code]","001234");
  fill("[name=days]","7");
  p.hass={...window.mockHass};
  check(form===q("#create-pin")&&q("[name=guest_access_code]").value==="001234","draft preserved");
  accept=false;q("dialog [type=submit]").click();
  check(!window.calls.some(m=>m.action==="create"),"cancel");
  const review=confirmations[confirmations.length-1];
  check(review.includes("All openers")&&review.includes("Unlimited openings"),"warning");
  check(review.includes("Haustüre")&&review.includes("Garage")&&!review.includes("001234"),"review");
  accept=true;q("dialog [type=submit]").click();await settle();
  const created=window.calls.find(m=>m.action==="create");
  check(created.pin==="001234"&&created.days===7&&created.uses===0&&created.openers.length===2,"creation");
  check(q(".secret [data-action=share]")&&!q("dialog"),"share");
  fit("share");act("hide");
  act("options","4");act("revoke","4");await settle();
  check(count(".guest")===3,"revoke");
  act("tab","settings");q("details summary").click();act("revoke-all");await settle();
  act("tab","pins");check(!q(".guest"),"bulk revoke");
  p.hass={...window.mockHass,user:{is_admin:false}};
  check(!q("nav")&&!q("form")&&!q(".guest")&&p.data===null,"admin isolation");
  window.confirm=old;
}
