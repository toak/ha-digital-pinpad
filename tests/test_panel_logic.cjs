/* Dependency-free JS smoke test using a minimal web component document stub. */
const assert=require("node:assert/strict");
const fs=require("node:fs");const path=require("node:path");const vm=require("node:vm");
let Panel;
class HTMLElement {
  constructor(){this.isConnected=true;}
  attachShadow(){this.shadowRoot={innerHTML:"",querySelector:()=>null,querySelectorAll:()=>[]};}
}
const ctx={HTMLElement,customElements:{get:()=>undefined,define:(name,cls)=>{Panel=cls;}},
  document:{hidden:false,addEventListener:()=>{},removeEventListener:()=>{}},
  setTimeout:()=>1,clearTimeout:()=>{},console,window:{confirm:()=>true}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../custom_components/digital_pinpad/panel.js"),"utf8"),ctx);
(async()=>{
  const panel=new Panel();
  const data={enabled:true,url:"https://door.example.test:8787",qr:"fake",max_days:30,default_opener:"lock.front",openers:[{id:"lock.front",name:"Front"},{id:"cover.garage",name:"Garage"}],
    guests:[{id:"id",name:"<script>alert(1)</script>",expires:null,remaining:null,recoverable:true,openers:["lock.front"],opener_configured:true}],activity:[{time:1798070400,action:"invalid_pin",name:"Unknown or inactive PIN"}]};
  const calls=[];
  panel._hass={user:{is_admin:true},callWS:async(msg)=>{calls.push(msg);
    if(msg.action==="get")return structuredClone(data);
    if(msg.action==="reveal")return {pin:"012345"};
    if(msg.action==="create"){data.guests.push({id:"new",name:msg.name,expires:null,remaining:null,recoverable:true,openers:msg.openers,opener_configured:true});return {pin:"654321",guest_id:"new"};}
    if(msg.action==="set_openers"){const g=data.guests.find(g=>g.id===msg.guest_id);g.openers=msg.openers;g.opener_configured=true;}
    if(msg.action==="set_opener_name"){const o=data.openers.find(o=>o.id===msg.opener);o.name=msg.name;o.alias=msg.name;}
        if(msg.action==="set_enabled")data.enabled=msg.enabled;
    if(msg.action==="revoke")data.guests=data.guests.filter(g=>g.id!==msg.guest_id);
    if(msg.action==="revoke_all")data.guests=[];
    return {};
  }};
  await panel._load();
  const html=()=>panel.shadowRoot.innerHTML;
  assert.ok(html().includes("Guest PINs"));
  assert.ok(!html().includes("<form"));
  assert.equal((html().match(/data-action="tab"/g)||[]).length,4);
  panel._action("tab","activity");
  assert.ok(html().includes("Invalid PIN"));
  assert.ok(html().includes("Unknown or inactive PIN"));
  assert.ok(html().includes('class="event-mark invalid"'));
  panel._action("tab","pins");
  assert.ok(html().includes("&lt;script&gt;alert(1)&lt;/script&gt;"));
  assert.ok(!html().includes("<script>alert(1)</script>"));
  assert.ok(!html().includes("012345"));
  panel._action("details","id");
  await panel._action("reveal","id"); assert.ok(html().includes("012345"));
  assert.ok(html().includes('data-action="share"'));
  panel.data.wifi="Home";panel.data.timezone="Europe/Vienna";
  const guest=panel.data.guests[0];
  const invitation=panel._invitation(guest);
  assert.ok(invitation.includes("Home") && invitation.includes("012345") && invitation.includes(data.url));
  assert.equal(panel._invitation({...guest,id:"different"}),"");
  ctx.navigator={userAgent:"iPhone"};
  ctx.window.isSecureContext=false;
  await panel._action("share","id");
  assert.ok(html().includes("over HTTPS")&&html().includes('class="manual-share"'));
  assert.ok(html().includes("PIN · 012345"));
  panel._action("hide");assert.ok(!html().includes("012345"));
  assert.equal(panel._invitation(guest),"");
  panel._action("edit","id");
  assert.ok(html().includes('name="replace_pin"'));
  assert.ok(html().includes('autocomplete="new-password" required disabled'));
  assert.ok(html().includes('name="starts"'));
  assert.ok(html().includes('name="notify_usage"'));
  assert.ok(html().includes('name="greet"'));
  panel.dirty=true;
  ctx.window.confirm=()=>false;
  panel._action("cancel-edit");
  assert.equal(panel.modal.kind,"edit");
  ctx.window.confirm=()=>true;
  panel._action("cancel-edit");
  assert.equal(panel.modal,null);
  panel._action("openers","id");
  panel.filters={guest:"id",opener:"lock.front",action:"opening_requested"};
  assert.ok(panel._matches({guest_id:"id",opener:"lock.front",action:"opening_requested"}));
  assert.ok(!panel._matches({guest_id:"other",opener:"lock.front",action:"opening_requested"}));
  panel.filters={};
  assert.ok(html().includes('value="lock.front" checked'));
  await panel._changeOpeners("id",["lock.front","cover.garage"]);
  assert.equal(JSON.stringify(panel.data.guests[0].openers),JSON.stringify(["lock.front","cover.garage"]));
  assert.equal(panel.modal.kind,"details");
  assert.ok(html().includes("Front, Garage"));
  panel._action("close");
  assert.equal(calls.find(c=>c.action==="set_openers").confirm,true);
  await panel._action("toggle");assert.equal(panel.data.enabled,false);
  await panel._mutate("create",{name:"Guest",days:7,uses:0,pin:"654321",openers:["cover.garage"]},"Created");
  assert.ok(html().includes("654321"));assert.equal(panel.data.guests.length,2); assert.equal(panel.data.guests[1].openers[0],"cover.garage");
  assert.ok(html().includes('data-action="share" data-id="new"'));
  const shares=[];
  ctx.navigator={share:async ({text})=>shares.push(text)};
  await panel._action("share","id");
  assert.equal(shares.length,0);
  await panel._action("share","new");
  assert.equal(shares.length,1);
  assert.ok(shares[0].includes("654321")&&shares[0].includes("Garage")&&shares[0].includes(data.url));
  assert.ok(!shares[0].includes("012345"));
  ctx.navigator={userAgent:"iPhone",share:async()=>{throw {name:"AbortError"}}};
  await panel._action("share","new");
  assert.ok(!html().includes('class="manual-share"'));
  ctx.navigator.canShare=()=>false;
  await panel._action("share","new");
  assert.ok(html().includes('class="manual-share"')&&html().includes('mdi:export-variant'));
  panel._action("hide");assert.ok(!html().includes("654321"));
  assert.ok(!html().includes('class="manual-share"'));
  await panel._action("share","new");
  assert.equal(shares.length,1);
  panel._action("tab","settings");
  await panel._mutate("set_opener_name",{opener:"lock.front",name:"Haustüre"},"Saved");assert.ok(html().includes("Haustüre"));
  await panel._action("revoke","new");assert.equal(panel.data.guests.length,1);
  await panel._action("revoke-all");assert.equal(panel.data.guests.length,0);
  panel.hass={user:{is_admin:false}};
  assert.ok(html().includes("Administrator access required"));
  assert.equal(panel.data,null);
  console.log("Admin panel JS logic smoke test passed.");
})().catch(e=>{console.error(e);process.exit(1);});
