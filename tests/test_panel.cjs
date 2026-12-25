/* Browser smoke test of the admin panel using a simulated HA WebSocket.
 * Run with: CHROMIUM_PATH=/usr/bin/chromium node tests/test_panel.cjs
 * Requires Playwright and Chromium (development only). */
const assert=require("node:assert/strict");
const path=require("node:path");
const { chromium }=require("playwright");
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||undefined, args:["--no-sandbox"]});
  try {
    const page=await browser.newPage({viewport:{width:1140,height:1000}});
    page.on("pageerror", e=>{throw e;});
    page.on("dialog", dialog=>dialog.accept());
    await page.setContent('<html><body style="margin:0"><digital-pinpad-panel></digital-pinpad-panel></body></html>');
    await page.addScriptTag({path:path.join(__dirname,"../custom_components/digital_pinpad/panel.js")});
    await page.evaluate(()=>{
      const now=Date.now()/1000;
      const component=document.querySelector("digital-pinpad-panel");
      const data={enabled:true,url:"https://door.example.test:8787",qr:"iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZsAAAAASUVORK5CYII=",max_days:30,default_opener:"lock.front",openers:[{id:"lock.front",name:"Entrance"},{id:"cover.garage",name:"Garage"}],
        guests:[{id:"1",name:"Family",expires:null,remaining:null,recoverable:true,openers:["lock.front"],opener_configured:true},
          {id:"2",name:"Visitors",expires:now+172800,remaining:8,recoverable:false,openers:["cover.garage"],opener_configured:true},
          {id:"3",name:"<img src=x onerror=alert(1)>",expires:now+86400,remaining:1,recoverable:true,openers:["lock.removed"],opener_configured:false}],
        activity:[{time:now,action:"created",name:"Family"}]};
      const calls=[];window.calls=calls;
      window.panel=component;
      window.mockHass={user:{is_admin:true},locale:{language:"en"},callWS:async(msg)=>{
        calls.push(msg);
        if(msg.action==="get")return structuredClone(data);
        if(msg.action==="reveal")return {pin:"012345"};
        if(msg.action==="create"){data.guests.push({id:"4",name:msg.name,expires:null,remaining:null,recoverable:true,openers:msg.openers,opener_configured:true});return {guest_id:"4",pin:msg.pin||"654321"};}
        if(msg.action==="set_openers"){const g=data.guests.find(g=>g.id===msg.guest_id);g.openers=msg.openers;g.opener_configured=true;}
        if(msg.action==="revoke")data.guests=data.guests.filter(g=>g.id!==msg.guest_id);
        if(msg.action==="revoke_all")data.guests=[];
        if(msg.action==="set_opener_name"){const o=data.openers.find(o=>o.id===msg.opener);o.name=msg.name;o.alias=msg.name;}
        if(msg.action==="set_enabled")data.enabled=msg.enabled;
        return {};
      }};
      component.hass=window.mockHass;
    });
    const panel=page.locator("digital-pinpad-panel");
    await panel.getByRole("heading",{name:"Guest access"}).waitFor();
    assert.equal(await panel.locator(".guest").count(),3);
    assert.equal(await panel.locator("img").count(),1,"untrusted names must not generate HTML");
    assert.equal(await panel.getByText("012345",{exact:true}).count(),0);
    await panel.getByRole("button",{name:"Reveal PIN for Family"}).click();
    await panel.getByText("012345",{exact:true}).waitFor();
    await panel.getByRole("button",{name:"Hide PIN for Family"}).click();
    assert.equal(await panel.getByText("012345",{exact:true}).count(),0);
    await panel.getByRole("switch",{name:"PIN access"}).click();
    await panel.getByText("Disabled",{exact:true}).waitFor();
    await panel.locator('[data-guest-openers="1"]').getByLabel("Garage").check();
    await panel.locator('[data-guest-openers="1"]').getByRole("button",{name:"Save openers"}).click();
    await panel.getByText("Openers updated.",{exact:true}).waitFor();
    await panel.locator('[data-alias-opener="lock.front"] input').fill("Haustüre");
    await panel.locator('[data-alias-opener="lock.front"] button').click();
    await panel.getByText("Display name saved.",{exact:true}).waitFor();
    await panel.getByLabel("Guest name").fill("Test guest");
    await panel.locator("#create-pin").getByLabel("Garage").check();
    await panel.getByLabel("Six-digit PIN").fill("001234");
    await panel.getByLabel("Validity (days)").fill("7");
    await panel.getByLabel("Max. openings").fill("0");
    await panel.getByRole("button",{name:"Create PIN"}).click();
    await panel.getByText("001234",{exact:true}).waitFor();
    const create=await page.evaluate(()=>window.calls.find(c=>c.action==="create"));
    assert.deepEqual({name:create.name,pin:create.pin,days:create.days,uses:create.uses,openers:create.openers},{name:"Test guest",pin:"001234",days:7,uses:0,openers:["lock.front","cover.garage"]});
    await panel.getByRole("button",{name:"Hide",exact:true}).click();
    await panel.getByRole("button",{name:"Revoke PIN for Test guest"}).click();
    await panel.getByText("Guest access revoked.",{exact:true}).waitFor();
    assert.equal(await panel.locator(".guest").count(),3);
    await page.setViewportSize({width:390,height:844});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true,"mobile horizontal overflow");
    if(process.env.PANEL_SCREENSHOT)await page.screenshot({path:process.env.PANEL_SCREENSHOT,fullPage:true});
    await panel.getByRole("button",{name:"Revoke all"}).click();
    await panel.getByText("No active PINs. Create a PIN to grant access.").waitFor();
    await page.evaluate(()=>{window.panel.hass={...window.mockHass,user:{is_admin:false}};});
    await panel.getByRole("heading",{name:"Administrator access required"}).waitFor();
    assert.equal(await panel.locator(".guest").count(),0);
    console.log("Admin panel browser smoke test passed.");
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
