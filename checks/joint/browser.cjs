/* Run against the unmodified HTML over an anonymous local Chrome debugging pipe. */
'use strict';
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const os = require('node:os');
const { pathToFileURL } = require('node:url');

const [file, out] = process.argv.slice(2);
if (!file || !out) throw Error('node checks/joint/browser.cjs path/to/index.html output-dir');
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

  await waitFor(
    'document.readyState==="complete" && document.querySelector("#drawing svg,svg#drawing")!==null',
  );
  await evaluate('document.fonts.ready.then(()=>true)');
  await evaluate('window.E=id=>document.getElementById(id); window.C=id=>E(id).click(); true');
  for (const width of [1440, 1024, 390, 320]) {
    await send('Emulation.setDeviceMetricsOverride', {
      width,
      height: width < 500 ? 844 : 980,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await pause(200);
    await evaluate('C("press");C("trial2");C("inspectCase");true');
    assert.ok(
      await evaluate(
        'E("challenge").getAttribute("aria-pressed")==="true" && E("trial1").getAttribute("aria-pressed")==="true"',
      ),
    );
    await evaluate('C("reveal");C("alternate");true');
    assert.ok(await evaluate('E("trial3").getAttribute("aria-pressed")==="true" && E("grade").hidden'));
    for (const task of ['lift', 'press', 'challenge']) {
      await evaluate('C("' + task + '");true');
      for (let trial = 0; trial < 4; trial++) {
        await evaluate(
          'C("trial' + trial + '"); E("time").value="135"; E("time").dispatchEvent(new Event("input")); true',
        );
        assert.ok(await evaluate('E("grade").hidden && E("model").options.length>=2'));
        if (task === 'lift' && trial === 3 && [390, 1440].includes(width)) await capture('lift' + width);
        await evaluate(
          'E("model").selectedIndex=1;E("model").dispatchEvent(new Event("change")); C("reveal");C("mj");true',
        );
        assert.ok(await evaluate('!E("grade").hidden && E("metrics").children.length>1'));
        assert.ok(
          await evaluate('document.documentElement.scrollWidth<=window.innerWidth+1'),
          'overflow ' + width,
        );
        if (task === 'challenge' && trial === 1 && [1440, 390].includes(width))
          await capture('challenge' + width);
        await evaluate('C("box");C("reveal");true');
      }
    }
    console.log('Verified all inputs and reveals', width);
  }
  await evaluate('E("time").value="0";E("time").dispatchEvent(new Event("input"));C("play");true');
  await waitFor('Number(E("time").value)>3');
  if (fs.existsSync(path.join(path.dirname(file), 'physical.html'))) {
    await evaluate('document.querySelector("a[href=\\"physical.html\\"]").click();true');
    await waitFor('document.getElementById("pick")?.options.length===179');
    await evaluate('document.fonts.ready.then(()=>true)');
    assert.ok(await evaluate('document.getElementById("v2").textContent==="?"'));
    await evaluate('document.getElementById("reveal").click();true');
    assert.ok(await evaluate('document.getElementById("interpret").textContent.includes("false pass")'));
    for (const width of [390, 1080]) {
      await send('Emulation.setDeviceMetricsOverride', {
        width,
        height: 910,
        deviceScaleFactor: 1,
        mobile: false,
      });
      await pause(160);
      assert.ok(await evaluate('document.documentElement.scrollWidth<=window.innerWidth+1'));
      await capture('physical' + width);
    }
    assert.ok(
      await evaluate(`Array.from(document.getElementById("pick").options,(o,i)=>{
      const n=document.getElementById("pick");n.selectedIndex=i;n.dispatchEvent(new Event("change"));
      if(document.getElementById("v2").textContent!=="?")return false;
      document.getElementById("reveal").click();
      return document.getElementById("v2").textContent.endsWith("°")}).every(Boolean)`),
    );
    console.log('Verified every recorded change');
  }
  assert.deepEqual(errors, []);
  assert.deepEqual(external, []);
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
