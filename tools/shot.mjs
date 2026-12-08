/**
 * 本地视觉验收脚本：用 headless Chrome 截图（无需 puppeteer）
 * 用法: node tools/shot.mjs <url> <width> <out.png> [fullPage:1|0] [height]
 */
import { spawn } from 'node:child_process';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';

const [, , url, widthArg, outArg, fullArg, heightArg, scrollSel] = process.argv;
const W = Number(widthArg || 1440);
const H = Number(heightArg || 900);
const fullPage = fullArg !== '0';
const out = outArg || 'shot.png';
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const PORT = 9333 + Math.floor(Math.random() * 400);
const profile = await fs.mkdtemp(path.join(os.tmpdir(), 'cdp-'));

const chrome = spawn(
  CHROME,
  [
    '--headless=new',
    `--remote-debugging-port=${PORT}`,
    `--user-data-dir=${profile}`,
    '--no-first-run',
    '--no-default-browser-check',
    '--hide-scrollbars',
    '--disable-gpu',
    '--force-device-scale-factor=1',
    '--allow-file-access-from-files',
    '--font-render-hinting=none',
    `--window-size=${W},${H}`,
    'about:blank'
  ],
  { stdio: 'ignore' }
);

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitForDevtools() {
  for (let i = 0; i < 100; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${PORT}/json/version`);
      if (r.ok) return r.json();
    } catch {}
    await sleep(150);
  }
  throw new Error('devtools not ready');
}

const version = await waitForDevtools();

const target = await (
  await fetch(`http://127.0.0.1:${PORT}/json/new?${encodeURIComponent('about:blank')}`, {
    method: 'PUT'
  })
).json();

const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((res, rej) => {
  ws.addEventListener('open', res, { once: true });
  ws.addEventListener('error', rej, { once: true });
});

let msgId = 0;
const pending = new Map();
const events = [];
ws.addEventListener('message', (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.id && pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id);
    pending.delete(msg.id);
    msg.error ? reject(new Error(JSON.stringify(msg.error))) : resolve(msg.result);
  } else if (msg.method) {
    events.push(msg);
  }
});

function send(method, params = {}) {
  const id = ++msgId;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
}

await send('Page.enable');
await send('Runtime.enable');
await send('Emulation.setDeviceMetricsOverride', {
  width: W,
  height: H,
  deviceScaleFactor: 1,
  mobile: W < 700
});
await send('Emulation.setEmulatedMedia', {
  features: [{ name: 'prefers-reduced-motion', value: 'reduce' }]
});
await send('Page.navigate', { url });
await sleep(400);
for (let i = 0; i < 60; i++) {
  const ready = await send('Runtime.evaluate', {
    expression: 'document.readyState === "complete" && !!document.body',
    returnByValue: true
  });
  if (ready.result.value) break;
  await sleep(200);
}
// 等字体与图片
await send('Runtime.evaluate', { expression: 'document.fonts ? document.fonts.ready.then(()=>1) : 1', awaitPromise: true });
// 截图时把懒加载图片全部强制加载，避免长图里出现空图框
await send('Runtime.evaluate', {
  expression: `(async () => {
    const imgs = [...document.images];
    imgs.forEach(i => { i.loading = 'eager'; });
    await Promise.all(imgs.map(i => i.complete ? 1 : new Promise(r => {
      i.addEventListener('load', r, { once: true });
      i.addEventListener('error', r, { once: true });
      i.src = i.src;
    })));
    return imgs.length;
  })()`,
  awaitPromise: true,
  returnByValue: true
});
await sleep(1400);

const diag = await send('Runtime.evaluate', {
  expression: `JSON.stringify([...document.images].map(i => ({
    src: i.currentSrc.split('/').pop(), nw: i.naturalWidth, nh: i.naturalHeight,
    complete: i.complete, rect: Math.round(i.getBoundingClientRect().width)
  })))`,
  returnByValue: true
});
console.log('IMAGES:', diag.result.value);

// 横向溢出审计：找出超出视口的元素
const overflow = await send('Runtime.evaluate', {
  expression: `(() => {
    const vw = document.documentElement.clientWidth;
    const out = [];
    document.querySelectorAll('body *').forEach(el => {
      const r = el.getBoundingClientRect();
      if (r.width > 0 && (r.right > vw + 1 || r.left < -1)) {
        out.push(el.tagName.toLowerCase() + '.' + (el.className || '').toString().split(' ')[0] +
          ' left=' + Math.round(r.left) + ' right=' + Math.round(r.right));
      }
    });
    return JSON.stringify({ vw, scrollX: Math.round(window.scrollX),
      docW: document.documentElement.scrollWidth, offenders: out.slice(0, 12) });
  })()`,
  returnByValue: true
});
console.log('OVERFLOW:', overflow.result.value);

let clip;
if (fullPage) {  const metrics = await send('Page.getLayoutMetrics');
  const cs = metrics.cssContentSize || metrics.contentSize;
  clip = { x: 0, y: 0, width: Math.ceil(cs.width), height: Math.ceil(cs.height), scale: 1 };
} else {
  clip = { x: 0, y: 0, width: W, height: H, scale: 1 };
}

if (scrollSel) {
  await send('Runtime.evaluate', {
    expression: `(() => { const el = document.querySelector(${JSON.stringify(scrollSel)});
      if (el) el.scrollIntoView({ block: 'start', behavior: 'instant' }); return !!el; })()`,
    returnByValue: true
  });
  await sleep(900);
}

const shot = await send('Page.captureScreenshot', {
  format: 'png',
  captureBeyondViewport: fullPage,
  clip: fullPage ? clip : undefined
});

await fs.writeFile(out, Buffer.from(shot.data, 'base64'));
console.log(`saved ${out} ${clip.width}x${clip.height}`);

// 收集控制台报错
const errors = events
  .filter((e) => e.method === 'Runtime.exceptionThrown' || e.method === 'Log.entryAdded')
  .map((e) => JSON.stringify(e.params).slice(0, 300));
if (errors.length) console.log('PAGE ERRORS:', errors.join('\n'));

ws.close();
chrome.kill();
await fs.rm(profile, { recursive: true, force: true }).catch(() => {});
process.exit(0);
