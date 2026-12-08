/**
 * 一条命令换全站网址
 *
 * 用法:
 *   node tools/set-domain.mjs ringfall.gg
 *   node tools/set-domain.mjs ringfall-site.pages.dev
 *   node tools/set-domain.mjs <你的用户名>.github.io/ringfall-site    # GitHub Pages 子路径
 *   node tools/set-domain.mjs https://ringfall.gg                     # 带协议也行
 *
 * 会同时改：index.html 的 canonical 与页脚、robots.txt 的 Sitemap、sitemap.xml 的 loc
 */
import fs from 'node:fs/promises';
import path from 'node:path';
import url from 'node:url';

const ROOT = path.resolve(path.dirname(url.fileURLToPath(import.meta.url)), '..');

let raw = (process.argv[2] || '').trim().replace(/^https?:\/\//, '');
raw = raw.replace(/\/+$/, '');
raw = raw.replace(/\/index\.html$/, '');

// 允许 host 或 host/path 两种形式（GitHub Pages 项目页是子路径）
const m = raw.match(/^([a-z0-9.-]+\.[a-z]{2,})(\/[a-z0-9._~/-]*)?$/i);
if (!m) {
  console.error('用法: node tools/set-domain.mjs <域名或域名/路径>');
  console.error('例:   node tools/set-domain.mjs ringfall.gg');
  console.error('例:   node tools/set-domain.mjs q1502.github.io/ringfall-site');
  process.exit(1);
}

const host = m[1].toLowerCase();
const subPath = (m[2] || '').replace(/\/+$/, '');
const base = `https://${host}${subPath}`;
const origin = `https://${host}`;
const report = [];

async function patch(rel, rules) {
  const file = path.join(ROOT, rel);
  let text = await fs.readFile(file, 'utf8');
  let touched = 0;
  for (const [re, build] of rules) {
    text = text.replace(re, (...args) => {
      touched++;
      return build(...args);
    });
  }
  await fs.writeFile(file, text);
  report.push(`${rel}: ${touched} 处`);
}

await patch('index.html', [
  [/<link rel="canonical" href="[^"]*">/, () => `<link rel="canonical" href="${base}/">`],
  [/(域名\s*)[a-z0-9.-]+(\/[a-z0-9._~/-]*)?(?=[^a-z0-9._~/-]|$)/i, (mm, prefix) => `${prefix}${host}${subPath}`]
]);

await patch('robots.txt', [
  [/(Sitemap:\s*)\S+/, (mm, prefix) => `${prefix}${base}/sitemap.xml`]
]);

await patch('sitemap.xml', [
  [/(<loc>)[^<]*(<\/loc>)/, (mm, open, close) => `${open}${base}/${close}`]
]);

console.log(`已把全站网址设为 ${base}/`);
if (subPath) console.log(`（注意：这是子路径站点，路径是 ${subPath}/）`);
report.forEach((r) => console.log('  ' + r));

const check = await fs.readFile(path.join(ROOT, 'index.html'), 'utf8');
const canonical = check.match(/<link rel="canonical" href="[^"]*">/);
console.log('\n核对: ' + (canonical ? canonical[0] : 'canonical 行没找到，请手动检查'));
console.log('\norigin（DNS 用）: ' + origin);
console.log('还要手动做：在托管平台把域名绑到项目。');
