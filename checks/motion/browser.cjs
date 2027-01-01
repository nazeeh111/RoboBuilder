/* Run against the unmodified HTML over an anonymous local Chrome debugging pipe. */
'use strict';
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const os = require('node:os');
const { pathToFileURL } = require('node:url');

const [file, out] = process.argv.slice(2);
if (!file || !out) throw Error('node checks/motion/browser.cjs path/to/index.html output-dir');
fs.mkdirSync(out, { recursive: true });
const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'rb-motion-'));
const chrome = spawn(
  process.env.CHROME ||
    (process.platform === 'darwin'
      ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
      : 'google-chrome'),
  [
    '--headless',
    '--disable-gpu',
    '--disable-background-networking',
    '--no-first-run',
    '--no-default-browser-check',
    '--user-data-dir=' + temp,
    '--remote-debugging-pipe',
    'about:blank',
  ],
  { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] },
);
const calls = new Map(),
  errors = [],
  external = [];
let n = 0,
  buffer = '',
  sessionId;
chrome.stdio[4].setEncoding('utf8');
chrome.stdio[4].on('data', (chunk) => {
  buffer += chunk;
  while (buffer.includes('\0')) {
    const end = buffer.indexOf('\0'),
      m = JSON.parse(buffer.slice(0, end));
    buffer = buffer.slice(end + 1);
    if (m.id && calls.has(m.id)) {
      const c = calls.get(m.id);
      calls.delete(m.id);
      clearTimeout(c.timer);
      if (m.error) c.reject(Error(m.error.message));
      else c.resolve(m.result);
    } else if (m.method === 'Runtime.exceptionThrown') {
      const e = m.params.exceptionDetails;
      errors.push((e.exception?.description || e.text).slice(0, 240));
    } else if (m.method === 'Network.requestWillBeSent' && /^https?:/.test(m.params.request.url)) {
      external.push(m.params.request.url.split('/')[2]);
    }
  }
});
chrome.on('exit', () => {
  for (const c of calls.values()) {
    clearTimeout(c.timer);
    c.reject(Error('Chrome exited'));
  }
  calls.clear();
});
function send(method, params = {}, session = sessionId) {
  return new Promise((resolve, reject) => {
    const id = ++n;
    const timer = setTimeout(() => {
      calls.delete(id);
      reject(Error('Chrome timeout ' + method));
    }, 120000);
    calls.set(id, { resolve, reject, timer });
    chrome.stdio[3].write(JSON.stringify({ id, method, params, sessionId: session }) + '\0');
  });
}
async function evaluate(expression) {
  const answer = await send('Runtime.evaluate', {
    expression,
    awaitPromise: true,
    returnByValue: true,
    userGesture: true,
  });
  if (answer.exceptionDetails)
    throw Error((answer.exceptionDetails.exception?.description || answer.exceptionDetails.text).slice(0, 430));
  return answer.result.value;
}
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function waitFor(status) {
  for (let turn = 0; turn < 200; turn++) {
    if (errors.length) throw Error(errors.join('\n'));
    if (await evaluate(status)) return;
    await pause(100);
  }
  throw Error('Timeout ' + status);
}
async function capture(title) {
  const img = await send('Page.captureScreenshot', { format: 'jpeg', quality: 83, fromSurface: true });
  fs.writeFileSync(path.join(out, title + '.jpg'), Buffer.from(img.data, 'base64'));
  if (process.env.RB_PREVIEW === '1') {
    for (let i = 0; i < img.data.length; i += 3400)
      console.log('PREVIEW', title, i / 3400, img.data.slice(i, i + 3400));
  }
}
async function download(name, tool = 'Desk') {
  const zip = await evaluate(
    '(async()=>{const b=new Uint8Array(await FieldKit.zip(await ' +
      tool +
      '.packet()).arrayBuffer());let s="";for(let i=0;i<b.length;i+=8192)s+=String.fromCharCode(...b.subarray(i,i+8192));return btoa(s);})()',
  );
  fs.writeFileSync(path.join(out, name + '.zip'), Buffer.from(zip, 'base64'));
}
async function main() {
  const { targetId } = await send('Target.createTarget', { url: 'about:blank' });
  sessionId = (await send('Target.attachToTarget', { targetId, flatten: true })).sessionId;
  await send('Page.enable');
  await send('Runtime.enable');
  await send('Network.enable');
  await send('Network.emulateNetworkConditions', {
    offline: true,
    latency: 0,
    downloadThroughput: 0,
    uploadThroughput: 0,
  });
  await send('Page.navigate', { url: pathToFileURL(path.resolve(file)).href });
  await waitFor('document.readyState==="complete"&&typeof Desk==="object"');
  await evaluate('document.fonts.ready.then(()=>true)');
  await evaluate(
    'window.E=(id)=>document.getElementById(id); window.pick=(id,v)=>{E(id).value=v;E(id).dispatchEvent(new Event("change"))};true',
  );
  await waitFor('E("clip").readyState>=2');
  for (const width of [1440, 900, 390, 320]) {
    await send('Emulation.setDeviceMetricsOverride', {
      width,
      height: 1000,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await evaluate('Desk.load(0);pick("strategy","auto");true');
    await waitFor('E("clip").readyState>=2');
    await pause(220);
    const state = await evaluate('Desk.inspect()');
    assert.equal(state.chosen, 'pair-96-8x24-d2@3500');
    assert.equal(state.frame, 15);
    if (width === 1440 || width === 390) await capture('deck-' + width);
    const after = await evaluate(String.raw`(async()=>{
      const ok=(v,key)=>{if(!v)throw Error(key)};
      function fits(when){ok(document.documentElement.scrollWidth<=innerWidth+1,when+' overflow '+document.documentElement.scrollWidth+' > '+innerWidth)}
      fits("initial");
      ok(E("title").textContent==="Reject this timer"&&E("timeline").textContent.includes("Rejected"),"a failed hold must lead");
      ok(E("riskText").textContent.includes("5 mm"),"recalibration must be visible");
      ok(!E("watchBrake").hidden,"second-observation link");
      E('watchBrake').click(); E("labEnd").click();
      ok(Lab.event().brake_ms===3250 && E("labStop").textContent.includes("3.25"),"single event");
      pick('exampleBrake','deck07');E('labEnd').click();
      ok(Lab.event().brake_ms===3500&&E("labScores").textContent.includes("38 / 48"),"different stop");
      pick('exampleBrake','timeout'); E('labEnd').click();
      ok(Lab.event().reason==='timeout',"timeout");
      ok(E("labScores").textContent.includes("16 / 16"),"stream comparison");
      E("pairTime").value=28;
      E("pairTime").dispatchEvent(new Event("input"));
      ok(E("timerState").textContent==="Lost support"&&E("liveState").textContent==="Brake fired","synchronized pair");
      fits("brake panel");
      E("lab").open=false; scrollTo(0,0);
      ok(E("riskTitle").textContent.includes("1/5 holds"),"reveal reference loss");
      ok(E("readings").textContent.includes("112"),"quantization warning");
      E("riskJump").click();
      ok(E("holds").open&&E("margins").querySelector("polyline")&&E("resultLine").textContent.includes("3.490"),"support track");
      pick("setting","3");
      ok(E("resultLine").textContent.includes("Held"),"slower setting");
      E("holds").open=false;scrollTo(0,0);
      E('end').click();ok(Desk.inspect().frame===48,"sample end");
      E('peak').click();ok(Desk.inspect().frame===26,"seek peak");
      E('cross').click();ok(Desk.inspect().frame===15,"seek 200 mm");
      E('compare').click();ok(!E('ghost'),"remove comparison");
      E('compare').click();ok(E('ghost'),"bring back comparison");
      pick('strategy','motion');ok(Desk.inspect().chosen==='pair-112-8x24-d3','rebuild');
      ok(E("task").textContent.includes('27 of 29'),'reuse');
      const count=document.querySelector('[data-stock="3703"]');
      count.value=0;count.dispatchEvent(new Event('change'));
      ok(Desk.inspect().action==='stop','block unsupported rebuild');
      E('resetStock').click();ok(Desk.inspect().action==='rebuild','reset stock');
      E('orig').click();ok(E('modelLabel').textContent.includes('96 mm'),'original');
      E('orig').click();
      document.querySelector('[data-view="steps"]').click();
      pick('assembly','4');E('slide').value=25;E('slide').dispatchEvent(new Event('input'));
      ok(!E('sweepRow').hidden&&E("pose").textContent.includes("mm"),'insertion');
      document.querySelector('[data-view="program"]').click();
      ok(E("task").textContent.includes("3.15 s"),"motor change");fits("program");
      Desk.load(1);ok(Desk.inspect().action==='stop','no old replacement');
      ok(!('design.json' in Desk.packet()),"no executable recommendation");
      pick('strategy','auto');
      ok(Desk.inspect().chosen==='pair-96-8x24-d2@3850'&&E('metrics').textContent.includes('45 mm'),'different rollback');
      ok(E("riskTitle").textContent.includes("0/5 holds"),"brake overrun");
      for(let i=2;i<6;i++){Desk.load(i);fits("case "+i);ok(Desk.inspect().chosen,"missing example repair "+i);}
      Desk.load(2);ok(Desk.inspect().chosen==='L80-large-4','wheel choice');
      ok(!E("clearance").hidden&&E("oldSection").querySelector("polyline")&&E("largeSection").querySelector("text"),"mechanical diagrams");
      E('contactTime').click();ok(Desk.inspect().frame>0,"jump to contact");
      ok(E("task").textContent.includes('27 of 31'),'wheel count');fits("wheel");
      E("upload").click();ok(E("importer").open,"import dialog");
      pick("surface","custom");ok(!E("custom").hidden,"custom drawing");
      ok(E("importer").scrollWidth<=E("importer").clientWidth+1,"dialog overflow");
      E("cancel").click();await new Promise(resolve=>setTimeout(resolve,100));
      return [innerWidth,document.documentElement.scrollWidth];
    })()`);
    console.log('Desk interactions', width, after);
    if (width === 1440) {
      await download('wheels');
      await evaluate('E("clearance").scrollIntoView(); true');
      await pause(180);
      await capture('gaps');
      await evaluate('E("lab").open=true;Lab.select("deck07");Lab.reach(31);E("lab").scrollIntoView();true');
      await pause(200);
      await capture('brake');
      await evaluate(
        'E("moviePair").scrollIntoView(); document.querySelectorAll("[data-instant]")[2].click();true',
      );
      await waitFor(
        'E("nominalFilm").readyState>=2&&E("timerFilm").readyState>=2&&!E("timerFilm").seeking&&!E("nominalFilm").seeking',
      );
      assert.equal(await evaluate('E("nominalFilm").currentTime===E("timerFilm").currentTime'), true);
      await capture('pair');
      await evaluate('E("lab").open=false;true');
      await evaluate('E("work").scrollIntoView(); true');
      await pause(330);
      await capture('wheels');
      await evaluate('scrollTo(0,0);Desk.load(0);pick("strategy","motion");true');
      await download('rails');
      await evaluate('Desk.load(1);true');
      await download('stop');
      await evaluate('pick("strategy","auto");true');
      await download('brake');
      await evaluate('Desk.load(0);true');
      await waitFor('E("clip").readyState>=2');
      // Use a Blob through the real import path, bypassing any fixture labels or saved samples.
      for (let replay = 0; replay < 3; replay++) {
        const item = await evaluate(String.raw`(async()=>{
        const db=JSON.parse(E("data").textContent),demo=db.examples[1];
        E("upload").click();
        await Desk.originalFile(new File(["{}"],"design.json"));
        if(!E("fileStatus").textContent.includes("No exact"))throw Error("mistaken design accepted");
        await Desk.originalFile(new File([db.programs[demo.setup.first].design],"design.json"));
        if(!E("fileStatus").textContent.includes("Matched")||!E("first").disabled)throw Error("original not matched");
        Desk.receive(new File([Uint8Array.from(atob(demo.video),v=>v.charCodeAt(0))],"anonymous.mp4",{type:'video/mp4'}));
        await new Promise((ok,bad)=>{E('preview').addEventListener('loadeddata',ok,{once:true});setTimeout(()=>bad(Error("decoder")),12000);});
        E("points").click();const rect=E("preview").getBoundingClientRect();
        for(const fraction of [.1875,.3125])E("preview").dispatchEvent(new MouseEvent('click',{clientX:rect.left+rect.width*fraction,clientY:rect.top+10}));
        if(Math.abs(+E("ppm").value-200)>6)throw Error('calibration');
        E('calReset').click();E('failed').checked=true;
        await Desk.read();
        if(E("importer").open)throw Error(E("progress").textContent);
        const r=Desk.inspect();
        return {chosen:r.chosen,deltas:r.track.flatMap((p,i)=>p===demo.x[i]?[]:[[i,p,demo.x[i]]]),points:r.track.length,origin:E("sim").textContent};
      })()`);
        console.log('Desk import', item);
        assert.equal(item.chosen, 'pair-96-8x24-d2@3850');
        assert.equal(item.points, 49);
        assert.deepEqual(item.deltas, []);
        assert.match(item.origin, /UNVERIFIED/);
        if (replay < 2) {
          await evaluate('Desk.load(0);true');
          await waitFor('E("clip").readyState>=2');
        }
      }
      // Use the actual video only. This clip faces left, with pre-roll and a non-default scale.
      const reversed = await evaluate(String.raw`(async()=>{
        Desk.load(5);
        const demo=JSON.parse(E("data").textContent).examples[5],cam=demo.setup.camera;
        E("upload").click();
        Desk.receive(new File([Uint8Array.from(atob(demo.video),v=>v.charCodeAt(0))],"no-label.mp4",{type:"video/mp4"}));
        await new Promise((ok,bad)=>{E("preview").addEventListener("loadeddata",ok,{once:true});setTimeout(()=>bad(Error("missing field preview")),12000)});
        E("origin").value=100*cam.origin_fraction;E("sign").value=cam.direction;E("ppm").value=cam.pixels_per_m;E("go").value=cam.go_s;
        E("failed").checked=true;await Desk.read();
        if(E("importer").open)throw Error(E("progress").textContent);
        const choice=Desk.inspect();
        return {key:choice.chosen,max:Math.max(...choice.track.map((v,i)=>Math.abs(v-demo.x[i]))),samples:choice.track.length};
      })()`);
      console.log('Desk mirror', reversed);
      assert.equal(reversed.key, 'K88-large-1');
      assert.equal(reversed.samples, 49);
      assert.ok(reversed.max <= 1);
    }
  }
  for (const width of [1440, 390, 320]) {
    await send('Emulation.setDeviceMetricsOverride', {
      width,
      height: 990,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await evaluate('scrollTo(0,0);E("workModes").children[1].click();true');
    await waitFor('Observe.ready()||E("markState").textContent==="No reading"');
    assert.ok(await evaluate('Observe.ready()'), await evaluate('E("markHelp").textContent'));
    const result = await evaluate(String.raw`(async()=>{
     const ok=(v,k)=>{if(!v)throw Error(k)};
     function fits(k){ok(document.documentElement.scrollWidth<=innerWidth+1,k+' overflow '+document.documentElement.scrollWidth+'/'+innerWidth)}
     fits("unmarked initial");
     if(innerWidth>1000){
       const frame=E("markImage");
       E("markReset").click();
       ok(E("markRun").disabled,'empty pair');
       const rect=frame.getBoundingClientRect();
       for(const [x,y] of Room.assets.unmarked.anchors)frame.dispatchEvent(new MouseEvent("click",{clientX:rect.left+x*rect.width/480,clientY:rect.top+y*rect.height/270}));
       ok(!E("markRun").disabled,'missing click');
       await Observe.run();
       const raw=Observe.output(), last=raw.measurements.findLastIndex(v=>v.points);
       ok(last>=16&&raw.physical_pass===null,'missing track '+last);
       ok(raw.measurements[0].origin==='manual'&&raw.measurements[1].origin==='tracked','bad provenance');
       const original=raw.measurements[15].points;
       await Observe.inspect(15);
       E("markReset").click();
       for(const [x,y] of original)frame.dispatchEvent(new MouseEvent("click",{clientX:rect.left+x*rect.width/480,clientY:rect.top+y*rect.height/270}));
       E("ay").value=(Number(E('ay').value)+.2);E('ay').dispatchEvent(new Event('change'));
       await Observe.run();
       ok(Observe.output().measurements[15].origin==='manual','failed to reanchor');
       await Observe.inspect(20);
     }
     fits("unmarked analysis");
     return {steps:Observe.output().measurements.filter(v=>v.points).length,px:E("markDelta").textContent};
   })()`);
    console.log('Desk motion', width, result);
    if (width !== 320) await capture('track-' + width);
    {
      const review = await evaluate(String.raw`(async()=>{
        const original=JSON.stringify(Observe.output().measurements);
        if(!E('markReverse').disabled)throw Error("tracked points must not authorize a second anchor");
        await Observe.reviewDemo();
        const after=Observe.output(),b=after.backward_check;
        if(JSON.stringify(after.measurements)!==original)throw Error('backward pass changed measurements');
        if(!b||b.start!==34||b.measurements.length<4||b.measurements.at(-1).origin!=='example clicks')throw Error('review unavailable '+E("markHelp").textContent);
        const jump=b.measurements.filter(v=>v.status!=='anchor'&&v.difference_px!==null).sort((a,b)=>b.difference_px-a.difference_px)[0];
        if(!jump||+E('markRange').value!==jump.frame||!E('reviewRead').textContent.includes('px'))throw Error('bad peak audit');
        for(const id of ['markReview','reviewStrip','reviewResults']){
         const node=E(id),par=node.closest('.markCard');
         if(node.scrollWidth>node.clientWidth+1||node.getBoundingClientRect().right>par.getBoundingClientRect().right+1)
           throw Error('truncated check '+id);
        }
        return [b.measurements.length,jump.frame,jump.difference_px];
      })()`);
      console.log('Desk backward', review);
      await capture(width === 1440 ? 'backward' : 'backward-' + width);
      await evaluate(String.raw`(async()=>{
        E('reviewClear').click();
        await Observe.inspect(24);
        if(Observe.output().backward_check!==null)throw Error('check not cleared');
        const seed=Observe.output().measurements[24].points;
        E('markReset').click();
        const rect=E('markImage').getBoundingClientRect();
        for(const [x,y] of seed)E("markImage").dispatchEvent(new MouseEvent("click",{clientX:rect.left+x*rect.width/480,clientY:rect.top+y*rect.height/270}));
        await Observe.review();
        const b=Observe.output().backward_check;
        if(b?.start!==24||b.measurements.at(-1).origin!=='manual')throw Error('manual anchor ignored');
        return true;
      })()`);
    }
    if ([320, 390, 1440].includes(width)) {
      const read = await evaluate(String.raw`(async()=>{
        await Observe.load();
        if(!E("pairCheck").disabled)throw Error("no anchor required");
        await Observe.run();
        const saved=JSON.stringify(Observe.output().measurements);
        await Observe.searchPair();
        const d=Observe.output(),s=d.search_check;
        if(!s||s.start!==0||s.measurements.length!==d.measurements.length||
           saved!==JSON.stringify(d.measurements)||s.totals.close<15||
           E("pairFind").hidden||document.documentElement.scrollWidth>innerWidth+1)
           throw Error("bad second search "+JSON.stringify([s?.totals,E("markHelp").textContent]));
        if(s.checks.length&&+E("markRange").value!==s.checks[0].inspect)throw Error("wrong queue");
        await Observe.inspect(20);
        E("pairTools").scrollIntoView({block:"center"});
        return s.totals;
      })()`);
      console.log('Desk pair search', width, read);
      if (width !== 320) await capture('search-' + width);
      await evaluate(String.raw`(async()=>{
        const before=JSON.stringify(Observe.output().measurements);
        E('pairClear').click();
        if(Observe.output().search_check||!E('pairFind').hidden||JSON.stringify(Observe.output().measurements)!==before)
          throw Error('search changed saved track');
        return true;
      })()`);
    }
    const event = await evaluate(String.raw`(async()=>{
     const ok=(v,k)=>{if(!v)throw Error(k)};
     const fits=k=>ok(document.documentElement.scrollWidth<=innerWidth+1,k+' overflow');
     E("workModes").children[2].click();
     Timing.select('measure');
     fits("time requested");
     const price=E('costCompare');
     ok(price.parentNode.matches('.comparePanel')&&price.clientWidth>price.parentNode.clientWidth*.82,'narrow comparison');
     ok(E('policyResults').scrollWidth<=E('policyResults').clientWidth+1,'cost label overflow');
     ok(Timing.inspect().action==="measure"&&!Timing.inspect().brake_ms&&!Timing.packet()["retry.jsonl"],"early action");
     E('timeReveal').click();ok(Timing.inspect().action==='event'&&Timing.inspect().brake_ms===2750&&Timing.packet()['retry.jsonl'],'wrong retry');
     Timing.select('drift');
     ok(Timing.inspect().action==='patch'&&Timing.inspect().brake_ms===2750&&E('timeEvidence').textContent.includes("Rejected"),"drift comparison");
     pick("timeMode","watch");
     ok(Timing.inspect().action==='measure'&&!Timing.packet()['design.json'],"command before a measurement");
     E('timeReveal').click();
     ok(Timing.inspect().action==='event'&&Timing.inspect().brake_ms===3500&&Timing.packet()['program.json'],"fresh retry");
     fits("time approved");
     E("syncJumps").children[1].click();
     ok(E('staticClock').textContent==='Brake fired'&&E('watchClock').textContent==='Waiting for line','sync timer');
     E("syncJumps").children[4].click();ok(E('watchClock').textContent==='Held 5 s','sync hold');
     Timing.select('early');ok(Timing.inspect().action==='patch'&&E('timeEvidence').textContent.includes("Rejected"),"show timer loss");
     Timing.select('lost');ok(Timing.inspect().action==='stop'&&Timing.inspect().brake_ms===null,"lost marker issued brake");
     E("timeBudget").value=0;E("timeBudget").dispatchEvent(new Event('input'));
     ok(E("preferred").textContent.startsWith("Watch every retry"),"free price");
     E("timeBudget").value=.10;E("timeBudget").dispatchEvent(new Event('input'));
     ok(E("preferred").textContent.startsWith("Ask selectively"),"priced camera");
     Timing.select('mine');fits("file entry");
     return Timing.inspect()
   })()`);
    assert.equal(event, null);
    if (width === 1440) {
      const info = await evaluate(String.raw`(async()=>{
       const m=Room.assets.timing;
       function place(id,filename,body){
         const dt=new DataTransfer();dt.items.add(new File([body],filename));E(id).files=dt.files;
         E(id).dispatchEvent(new Event(id==="retryDesign"?"input":"change",{bubbles:true}));
       }
       const example=m.samples.measure;
       place("retryDesign","design.json",m.designs.G104);
       E('retryCrest').value=example.crest_mm;
       const lines=xs=>xs.map((x,i)=>JSON.stringify({frame:i,x_5mm:x})).join('\n');
       place("timeFile","first.jsonl",lines(example.x));
       E("timeConfirm").checked=true;
       await Timing.analyze("time");
       if(Timing.inspect()?.action!=="measure")throw Error(E('timeLog').textContent);
       place("againFile","retry.jsonl",lines(example.retry));
       await Timing.analyze("again");
       if(Timing.inspect()?.action!=="event")throw Error(E('againLog').textContent);
       const pack=Timing.packet();
       E("retryCrest").value=444;E("retryCrest").dispatchEvent(new Event("input"));
       if(Timing.inspect()!==null||!E("timeRecord").hidden)throw Error('stale recommendation');
       place("retryDesign","unknown.json",m.designs.G104+" ");
       E("timeConfirm").checked=true;await Timing.analyze("time");
       if(Timing.inspect()!==null||!E("timeLog").textContent.includes("Unknown"))throw Error("unknown design");
       place("retryDesign","design.json",m.designs.G104);
       for(const [key,n] of [['arrival','time'],['trigger','again']]){
        const {video,camera}=m.films[key];
        place(n+"File",key+".mp4",Uint8Array.from(atob(video),q=>q.charCodeAt(0)));
        for(let i=0;i<120&&E(n+'Cal').hidden;i++)await new Promise(f=>setTimeout(f,100));
        if(E(n+'Cal').hidden)throw Error(E(n+"Log").textContent);
        E(n+'Scale').value=camera.pixels_per_m;E(n+'Zero').value=100*camera.origin_fraction;
        E(n+'Sign').value=camera.direction;E('retryCrest').value=camera.crest_mm;
        E('timeConfirm').checked=true;
        await Timing.analyze(n);
        const answer=Timing.inspect();
        if(answer?.action!==(n==='time'?'measure':'event'))throw Error(E(n+"Log").textContent+JSON.stringify(answer));
       }
       return [pack,Timing.inspect()];
     })()`);
      assert.equal(JSON.parse(info[0]['decision.json']).brake_ms, 2750);
      assert.equal(info[1].physical_pass, null);
      assert.equal(info[1].action, 'event');
      assert.equal(info[1].brake_ms, 2750);
      console.log('Desk timing import', info[1]);
      await download('timing', 'Timing');
      await evaluate('Timing.select("drift");pick("timeMode","watch");true');
      await download('waiting', 'Timing');
      await evaluate('E("timeReveal").click();true');
      await download('trigger', 'Timing');
      await evaluate('E("drift").scrollIntoView();E("syncJumps").children[4].click();true');
      await waitFor('E("adaptiveRun").readyState>=2&&!E("adaptiveRun").seeking&&!E("staticRun").seeking');
      await capture('comparison');
    }
    await evaluate('Timing.select("measure");scrollTo(0,0);true');
    if (width !== 320) await capture('retry-' + width);
    await evaluate('E("costCompare").parentNode.scrollIntoView({block:"end"});true');
    if (width !== 320) await capture('prices-' + width);
    const drawing = await evaluate(String.raw`(()=>{
      const ok=(v,k)=>{if(!v)throw Error(k)};
      E('workModes').children[3].click();scrollTo(0,0);
      for (const [test,expected] of Object.entries({pair:'ambiguous',short:'compare',edge:'uncertain',late:'late'})){
        document.querySelector('[data-ruler="'+test+'"]').click();
        ok(Ruler.inspect()?.status===expected,test+' returned '+E('drawWhy').textContent);
        ok(!!Ruler.packet()['comparison/design.json']===(test==='short'),test+' wrong target');
        ok(document.documentElement.scrollWidth<=innerWidth+1,test+' drawing overflow');
        ok([...document.querySelectorAll("#rampMatrix .dRow")].every(row=>row.scrollWidth<=row.clientWidth+1),test+' timer slots overflow');
      }
      Ruler.choose('pair');
      E('elevationChoices').querySelector('button').click();
      ok(Ruler.inspect().time_ms===2250&&!Ruler.inspect().stock_crossed,'wrong measured program');
      E('drawRise').value='123';E('drawRise').dispatchEvent(new Event("input"));
      ok(Ruler.inspect().status==='outside'&&!Ruler.packet()['comparison/program.json'],'bad course accepted');
      E('drawDistance').value='';E('drawDistance').dispatchEvent(new Event("input"));
      ok(!Ruler.inspect()&&E('drawSave').disabled,'stale drawing');
      Ruler.choose('pair');
      return Ruler.inspect().fits;
    })()`);
    assert.deepEqual(drawing, ['180', '200']);
    if (width === 1440) {
      await download('ambiguous', 'Ruler');
      await capture('ambiguous');
    }
    await evaluate('Ruler.choose("short");true');
    if (width !== 320) await capture('ramp-' + width);
    if (width === 1440) {
      await download('drawing', 'Ruler');
      await evaluate(
        'E("drawPanel").scrollIntoView({block:"center"});[...E("rampMatrix").querySelectorAll("button")].find(b=>b.dataset.key==="180/3050").click();true',
      );
      await capture('ramp-table');
    }
    await evaluate('scrollTo(0,0);E("workModes").children[4].click();true');
    await waitFor(
      'Landing.inspect()?.action==="watch" || !!E("wheelNotice").textContent.match(/cannot|Unable/) || E("wheelTitle").textContent==="Inspect both motor mounts"',
    );
    if (width !== 1440) await evaluate('Landing.demo().then(()=>true)');
    const wheelResult = await evaluate(String.raw`(async()=>{
     const ok=(v,s)=>{if(!v)throw Error(s+' · '+E("wheelNotice").textContent)};
     const check=()=>ok(document.documentElement.scrollWidth<=innerWidth+1,"wheel overflow "+document.documentElement.scrollWidth+" / "+innerWidth);
     let d=Landing.inspect();ok(d&&d.action==='watch'&&!d.ms,'a fresh view is required');
     ok(Landing.trace().first.nominal.frame===16 && Landing.trace().first.ms===2250,'wrong first frame');
     ok(!(await Landing.packet())['program.json'],'first event promoted');
     check();
     await Landing.demo('watch'); d=Landing.inspect();
     ok(d&&d.action==='patch'&&d.ms===2750&&d.stock_holds===3,'bad retry '+JSON.stringify(d)?.slice(0,110));
     ok(Landing.trace().retry.nominal.frame===21&&Landing.trace().retry.sensitive===0,'bad trigger');
     ok(!E('wheelCompare').hidden&&E('wheelStale').currentTime===E('wheelLive').currentTime,'lost pair');
     ok(E('wheelNotice').textContent==='','uncleared warning');
     check(); return [d.frame,d.ms,d.physical_pass];
    })()`);
    assert.deepEqual(wheelResult, ['B88', 2750, null]);
    if (width !== 320) await capture('landing-' + width);
    if (width === 1440) {
      await download('landing', 'Landing');
      await evaluate('E("wheelCompare").scrollIntoView({block:"center"});true');
      await capture('copy');
      const guard = await evaluate(String.raw`(async()=>{
       pick('wheelError','3');
       const e=Landing.inspect(),t=Landing.trace().retry;
       if(!e||e.action!=='remeasure'||!t.recheck.length||(await Landing.packet())['program.json'])throw Error('uncertainty gate '+JSON.stringify(e));
       return [t.sensitive,t.recheck];
      })()`);
      console.log('Click sensitivity', guard);
      await download('recheck', 'Landing');
      await evaluate('scrollTo(0,0);true');
      await capture('placement');
      const checks = await evaluate(String.raw`(async()=>{
       const ok=(v,s)=>{if(!v)throw Error(s+' · '+E('wheelNotice').textContent)};
       E('wheelAx').value='';E('wheelAx').dispatchEvent(new Event('input'));
       ok(!Landing.inspect()&&E('wheelPacket').disabled,'stale calibration');
       await Landing.demo('miss');ok(Landing.inspect()?.action==='inspect','missed time granted');
       E('wheelIntact').click();ok(Landing.inspect()?.action==='height','did not request a measurement');
       E('wheelRise').value='201';E('wheelRise').dispatchEvent(new Event('input'));
       ok(Landing.inspect()?.action==='height'&&!(await Landing.packet())['WHEELS.md'],'threshold ambiguity');
       E('wheelRise').value='211';E('wheelRise').dispatchEvent(new Event('input'));
       const kit=await Landing.packet();ok(kit['WHEELS.md']&&kit['revised/ASSEMBLY.md']&&!kit['program.json'],'unsupported wheel command');
       return Landing.inspect().action;
      })()`);
      assert.equal(checks, 'wheel');
      await download('missed', 'Landing');
      await capture('missed');
      const local = await evaluate(String.raw`(async()=>{
       const ok=(v,s)=>{if(!v)throw Error(s+' · '+E("wheelNotice").textContent)};
       const kit=Room.assets.passage,original=kit.books.B88.common['before.json'];
       const film=k=>new File([Uint8Array.from(atob(kit.films[k].video),x=>x.charCodeAt(0))],'private.mp4',{type:'video/mp4'});
       const enter=k=>{
        const p=kit.films[k].settings;
        ['Ax','Ay','Bx','By'].forEach((id,i)=>{E('wheel'+id).value=[...p.a,...p.b][i]});Landing.read();
       };
       await Landing.identify(new File([original+' '],'design.json'));
       ok(E('wheelFirst').disabled&&!Landing.inspect(),'altered design accepted');
       await Landing.identify(new File([original],'test.json'));
       E('wheelConfirmed').click();await Landing.imported('first',film('launch'));enter('launch');
       ok(Landing.inspect()?.action==='watch','bad local first');
       await Landing.imported('retry',film('launch'));
       ok(Landing.inspect()?.action==='watch'&&E('wheelNotice').textContent.includes('different'),'reused recording accepted');
       await Landing.imported('retry',film('watch'));enter('watch');
       ok(Landing.inspect()?.action==='patch'&&E('wheelCompare').hidden,'outcome leaked into local preview');
       const t=Landing.inspect().ms;
       E('wheelViewStart').click();E('wheelPlace').click();
       ok(!Landing.inspect()&&!Landing.trace().retry&&E('wheelPacket').disabled,'retry survived invalidation');
       await Landing.demo('miss');return t;
      })()`);
      assert.equal(local, 2750);
    } else await evaluate('Landing.demo("miss").then(()=>true)');
    if (width === 1440 || width === 390) {
      for (const [name, action, ms] of [
        ['P88', 'patch', 2750],
        ['P96', 'retain', 3050],
      ]) {
        const first = await evaluate("Landing.boundedDemo('" + name + "').then(()=>Landing.inspect())");
        assert.equal(first.action, 'watch');
        await evaluate('E("wheelContinue").click();true');
        await waitFor(
          'Landing.inspect()?.ms!==null&&Landing.inspect()?.ms!==undefined&&!E("wheelCompare").hidden&&E("wheelLive").readyState>=2',
        );
        await pause(260);
        const decision = await evaluate('Landing.inspect()');
        assert.equal(decision.action, action);
        assert.equal(decision.ms, ms);
        assert.equal(decision.physical_pass, null);
        assert.equal(
          await evaluate(
            '!E("wheelKit").hidden&&!E("wheelPacket").disabled&&!E("wheelNotice").textContent&&document.documentElement.scrollWidth<=innerWidth+1',
          ),
          true,
        );
        await evaluate('scrollTo(0,0);true');
        await capture(name.toLowerCase() + '-' + width);
        if (width === 1440) {
          await download(name, 'Landing');
          await evaluate(
            'E("wheelCompare").scrollIntoView({block:"center"});E("wheelPair").value="38";E("wheelPair").dispatchEvent(new Event("input"));true',
          );
          await waitFor(
            'E("wheelStale").currentTime===E("wheelLive").currentTime&&E("wheelPairTime").textContent.includes("4.750")',
          );
          await capture(name.toLowerCase() + '-pair');
          // A corrected calibration must not leave the old comparison clock on screen.
          await evaluate(String.raw`(async()=>{
            const x=E('wheelAx'), original=x.value;
            x.value=''; x.dispatchEvent(new Event('input'));
            if(!E('wheelCompare').hidden || Landing.inspect()) throw Error('stale pair');
            x.value=original; x.dispatchEvent(new Event('input'));
            await Landing.read();
            if(E('wheelCompare').hidden || E('wheelPair').value!=='32' ||
               !E('wheelPairTime').textContent.includes('4.000') || !Landing.inspect()) throw Error('comparison not restored');
            return true;
          })()`);
          const changed = await evaluate(
            'E("wheelViewStart").click();E("wheelPlace").click();!Landing.inspect()&&!Landing.trace().retry&&E("wheelKit").hidden&&E("wheelPacket").disabled',
          );
          assert.equal(changed, true);
        }
      }
    }
    await evaluate('Landing.demo("miss").then(()=>true)');
    await evaluate('E("workModes").children[5].click();E("chooseClear").click();scrollTo(0,0);true');
    const design = await evaluate(String.raw`(async()=>{
      const ok=(v,n)=>{if(!v)throw Error(n)};
      const fits=()=>ok(document.documentElement.scrollWidth<=innerWidth+1,'builder overflow '+document.documentElement.scrollWidth+' at '+innerWidth);
      const choose=n=>document.querySelector('[data-rise="'+n+'"]').click();
      ok(Commission.inspect()?.action==='measure'&&E('chooseKit').hidden,'premature build');
      fits();
      choose(179);ok(Commission.inspect().action==='stop'&&E('chooseKit').hidden,'ignored failed screen');fits();
      choose(218);ok(Commission.inspect().selected==='P88/early'&&!E('chooseKit').hidden,'wrong fixed choice');fits();
      ok(E('chooseShape').textContent.includes('414.3 mm to crest'),'incorrect horizontal datum');
      choose(237);ok(Commission.inspect().selected==='P88/camera','wrong camera choice');fits();
      ok(E('chooseShape').textContent.includes('398.1 mm to crest'),'stale crest');
      ok(Commission.packet()['kit.zip'] instanceof Uint8Array,'missing camera archive');
      E('chooseShelf').click();fits();
      const count=E('chooseItems').querySelector('input');count.value='0';count.dispatchEvent(new Event('input'));
      ok(Commission.inspect().action==='stop'&&E('chooseKit').hidden&&!Commission.packet()['kit.zip'],'missing inventory accepted');
      count.value='-1';count.dispatchEvent(new Event('input'));ok(!Commission.inspect()&&E('chooseSave').disabled,'bad inventory accepted');
      E('chooseFull').click();E('chooseUse').click();
      E('chooseCrest').value='400';E('chooseCrest').dispatchEvent(new Event('input'));
      ok(Commission.inspect().selected==='P88/camera','wrong joint filter');
      await Commission.match(new File(['{}'],'design.json'));ok(!Commission.inspect()&&E('chooseKit').hidden,'unknown file accepted');
      E('chooseForget').click();choose(218);scrollTo(0,0);
      return Commission.inspect().selected;
    })()`);
    assert.equal(design, 'P88/early');
    if ([1440, 390].includes(width)) await capture('choose-' + width);
    if (width === 1440) {
      await download('choose', 'Commission');
      const sha = await evaluate(
        '(async()=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",await Commission.kit().arrayBuffer())),v=>v.toString(16).padStart(2,"0")).join(""))()',
      );
      assert.equal(
        sha,
        require('node:crypto')
          .createHash('sha256')
          .update(fs.readFileSync('builds/repair/P88Fixed.zip'))
          .digest('hex'),
      );
      const installed = await evaluate(
        '(async()=>{const file=new File([Uint8Array.from(atob("' +
          require('node:child_process')
            .execFileSync('python3', [
              '-c',
              'import sys,zipfile; sys.stdout.buffer.write(zipfile.ZipFile("builds/repair/P96.zip").read("design.json"))',
            ])
            .toString('base64') +
          '"),c=>c.charCodeAt(0))],"design.json");await Commission.match(file);return Commission.inspect().selected})()',
      );
      assert.equal(installed, 'P96/camera');
      await download('installed', 'Commission');
      await evaluate('E("chooseForget").click();E("chooseClear").click();true');
      await capture('measure');
      await download('measure', 'Commission');
    }
    await evaluate('scrollTo(0,0);true');
    await evaluate('E("workModes").children[0].click();true');
  }
  if (process.argv[4]) {
    await send('Page.navigate', { url: pathToFileURL(path.resolve(process.argv[4])).href });
    await waitFor('document.readyState==="complete"&&document.querySelectorAll("#rows tr").length===38');
    await evaluate('document.fonts.ready.then(()=>true)');
    for (const width of [1440, 900, 390, 320]) {
      await send('Emulation.setDeviceMetricsOverride', {
        width,
        height: 1000,
        deviceScaleFactor: 1,
        mobile: false,
      });
      const info = await evaluate(String.raw`(()=>{
        const ok=(v,k)=>{if(!v)throw Error(k)};
        $('frame').value='both';filter='all';filterCases();jump('314/00/P88',3050);
        ok(document.documentElement.scrollWidth<=innerWidth+1,'inspection table overflow');
        ok($('title').textContent.includes('before braking')&&$('explain').textContent.includes('130 ms'),'late brake missing');
        ok($('goal').textContent==='2.430 s'&&$('fired').textContent==='3.230 s','wrong receipt');
        ok($('rows').querySelectorAll('td button').length===228&&$('rows').querySelectorAll('.guarded').length===38,'incomplete comparison');
        $('selected').click();ok(time===2750&&$('title').textContent.includes("Held")&&$('viol').disabled,'camera missed');
        $('direct').click();$('viol').click();
        ok($('instant').textContent==='3.100 s','wrong loss');
        for(const [name,n] of [['different',4],['single',8],['none',12]]){
         document.querySelector('[data-filter="'+name+'"]').click();
         ok(shown.length===n&&document.documentElement.scrollWidth<=innerWidth+1,'filter '+name);
        }
        $('frame').value='P96';filterCases();ok(shown.length===6,'wrong paired filter');
        jump('273/05/P96',3050);ok(!$('missing').hidden&&$('title').textContent.includes('solver'),'divergence hidden');
        jump('297/03/P96',2750);ok(!$('missing').hidden&&$('title').textContent.includes('short'),'wrong stalled case');
        $('frame').value='both';filter='all';filterCases();jump('314/00/P88',3050);
        scrollTo(0,0);return [keys.length,$('digest').textContent.length];
      })()`);
      assert.deepEqual(info, [38, 64]);
      if ([1440, 390].includes(width)) await capture('audit-' + width);
    }
    console.log('Timing audit covers 190 alternatives with separate solver failures.');
  }
  if (process.argv[5]) {
    await send('Page.navigate', { url: pathToFileURL(path.resolve(process.argv[5])).href });
    await waitFor('document.readyState==="complete"&&document.querySelectorAll("#tiles button").length===92');
    await evaluate('document.fonts.ready.then(()=>true)');
    for (const width of [1440, 900, 390, 320]) {
      await send('Emulation.setDeviceMetricsOverride', {
        width,
        height: 1000,
        deviceScaleFactor: 1,
        mobile: false,
      });
      for (const i of [1, 2, 3, 0]) {
        await evaluate("document.querySelectorAll('#views button')[" + i + '].click();true');
        await waitFor(
          '["l","r"].every(k=>$(k).readyState>=2&&!$(k).seeking&&Math.abs($(k).currentTime-(+$(\'clock\').value+0.5)/8)<0.001)',
        );
        assert.equal(await evaluate('document.documentElement.scrollWidth<=innerWidth+1'), true);
      }
      const result = await evaluate(String.raw`(()=>{
        const ok=(v,k)=>{if(!v)throw Error(k)};
        ok($('ls').textContent.includes("Did not hold")&&$('rs').textContent.includes('Research only'),'bad early case');
        ok($('results').textContent.includes('2.789')&&$('results').textContent.includes('2.439'),'lost actual times');
        for(const [key,count] of [['saved',23],['failed',16],['extra',28],['all',92]]){
          $('filter').value=key;$('filter').dispatchEvent(new Event('change'));
          ok($('tiles').children.length===count,'wrong group '+key);
        }
        $('tiles').firstElementChild.click();
        $('next').click();ok(+$('clock').value===32,'bad next');
        $('prev').click();ok(+$('clock').value===31,'bad previous');
        scrollTo(0,0);
        return Array.from($('bars').querySelectorAll('b'),b=>Number(b.textContent));
      })()`);
      assert.deepEqual(result, [30, 47, 51, 53, 76]);
      await waitFor('["l","r"].every(k=>$(k).readyState>=2&&!$(k).seeking)');
      if ([1440, 390].includes(width)) await capture('approach-' + width);
    }
    console.log('Verified all 92 camera records and synchronized comparisons');
  }
  if (process.argv[6]) {
    await send('Page.navigate', { url: pathToFileURL(path.resolve(process.argv[6])).href });
    await waitFor('document.readyState==="complete"&&document.querySelectorAll("#designs tr").length===23');
    await evaluate('document.fonts.ready.then(()=>true)');
    for (const width of [1440, 900, 390, 320]) {
      await send('Emulation.setDeviceMetricsOverride', {
        width,
        height: 1000,
        deviceScaleFactor: 1,
        mobile: false,
      });
      const info = await evaluate(String.raw`(()=>{
        const ok=(v,k)=>{if(!v)throw Error(k)};
        ok(db.results.probe==='supply60'&&$('model').options.length===7,'changed nomination');
        const choose=m=>{$('model').value=m;$('model').dispatchEvent(new Event('change'))};
        for(const v of $('model').options) {
          choose(v.value);
          ok($('matrix').children.length===4&&document.querySelectorAll('.virtual').length===2,'missing combinations');
          ok([...document.querySelectorAll('.virtual')].every(e=>e.textContent.includes('No physical trial')),'invented physical score');
          ok(document.documentElement.scrollWidth<=innerWidth+1,'rope overflow '+v.value+' '+innerWidth);
        }
        document.querySelector('[data-model=cord60]').click();
        ok($('model').value==='cord60'&&$('conflict').textContent.includes('0 crossings out of three'),'unresolved counterexample');
        ok($('matrix').children[1].textContent.includes('0 / 3 sim'),'cord intervention');
        document.querySelector('[data-model=both]').click();
        const total=$('totals').textContent;
        ok($('long').textContent.includes('11 right')&&$('long').textContent.includes('out of 23'),'longer comparison');
        ok(total.includes('10 / 22')&&total.includes('12 / 22'),'unpaired denominators');
        $('omit').value='steps';$('omit').dispatchEvent(new Event('change'));
        ok($('partial').textContent.includes('16 cases')&&$('partial').textContent.includes('9 right and the probe got 6 right'),'unpaired subset');
        $('omit').value='';$('omit').dispatchEvent(new Event('change'));
        for(const choice of $('witness').options){
          $('witness').value=choice.value;$('witness').dispatchEvent(new Event('change'));
          ok($('diagnosis').textContent.length>50&&$('totals').textContent===total,'diagnostic leak');
          ok(document.documentElement.scrollWidth<=innerWidth+1,'witness overflow');
        }
        ok($('matrix').children[1].textContent.includes('3 / 3 sim'),'motor intervention');
        $('time').value=83;$('time').dispatchEvent(new Event('input'));
        ok($('caption').textContent.startsWith('Image unavailable'),'invented observation');
        $('time').value=60;$('time').dispatchEvent(new Event('input'));
        ok(!$('caption').textContent.includes('unavailable'),'lost visible position');
        $('casesTitle').click();ok(document.documentElement.scrollWidth<=innerWidth+1,'table overflow');
        $('casesTitle').click();
        choose(db.results.probe);
        ok($('missing').textContent.includes('unresolved')&&$('recommend').textContent.includes('measurement'),'lost exclusion');
        scrollTo(0,0);
        return [$('totals').children.length,$('designs').children.length,$('chart').querySelectorAll('polyline').length];
      })()`);
      assert.deepEqual(info, [2, 23, 2]);
      if ([1440, 390].includes(width)) await capture('investigate-' + width);
    }
    console.log('Verified rope motion, two unbuilt combinations and 23 recorded comparisons.');
  }
  if (process.argv[7]) {
    await send('Page.navigate', { url: pathToFileURL(path.resolve(process.argv[7])).href });
    await waitFor('document.readyState==="complete"&&document.querySelector("img")?.naturalWidth>0');
    await evaluate('document.fonts.ready.then(()=>true)');
    for (const width of [1440, 900, 390, 320]) {
      await send('Emulation.setDeviceMetricsOverride', {
        width,
        height: 1000,
        deviceScaleFactor: 1,
        mobile: false,
      });
      await evaluate(String.raw`(()=>{
        const ok=(v,k)=>{if(!v) throw Error(k)};
        const details=document.querySelector('details');
        details.open=true;
        const links=[...document.links];
        ok(links.every(a=>a.protocol==='file:'&&a.textContent.trim()&&a.clientHeight>0),'missing offline link');
        ok(links.length>=20&&links[0].getAttribute('href')==='RepairDesk/index.html','wrong route');
        ok([...document.fonts].every(f=>f.status==='loaded'),'local type');
        ok(document.documentElement.scrollWidth<=innerWidth+1,'library overflow');
        details.open=false;scrollTo(0,0);
        return true;
      })()`);
      if ([1440, 390].includes(width)) await capture('offline-' + width);
    }
    console.log('Verified the extracted offline workshop.');
  }
  assert.deepEqual(errors, []);
  assert.deepEqual(external, []);
  console.log('Desk offline and responsive. No network requests.');
}
main()
  .catch((e) => {
    console.error(e);
    process.exitCode = 1;
  })
  .finally(async () => {
    try {
      await send('Browser.close', {}, null);
    } catch {}
    if (chrome.exitCode === null) await Promise.race([new Promise((r) => chrome.on('exit', r)), pause(2500)]);
    if (chrome.exitCode === null) chrome.kill();
    if (chrome.exitCode !== null) fs.rmSync(temp, { recursive: true, force: true });
  });
