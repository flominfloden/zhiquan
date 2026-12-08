/**
 * GitHub 仓库设置助手：可见性 / Pages / 分支保护
 *
 * 用法：
 *   node --use-system-ca tools/github-settings.mjs status    # 只看当前状态（只读，安全）
 *   node --use-system-ca tools/github-settings.mjs public    # 改成公开 + 开 Pages + 加保护
 *   node --use-system-ca tools/github-settings.mjs private   # 改回私有（Pages 会关掉，免费计划不支持）
 *
 * 凭据来源：本机 git 凭据管理器里已保存的 GitHub 账号（无需再粘贴 token）
 */
import { spawnSync } from 'node:child_process';

const OWNER = 'flominfloden';
const REPO = 'zhiquan';
const mode = (process.argv[2] || 'status').toLowerCase();

function getToken() {
  const r = spawnSync('git', ['credential', 'fill'], {
    input: 'protocol=https\nhost=github.com\n\n',
    encoding: 'utf8'
  });
  for (const line of (r.stdout || '').split('\n')) {
    if (line.startsWith('password=')) return line.slice(9).trim();
  }
  return null;
}

const token = getToken();
if (!token) {
  console.error('找不到 GitHub 凭据。先在命令行执行一次 git push 并登录，或设置 GH_TOKEN 环境变量。');
  process.exit(1);
}

async function api(method, endpoint, body) {
  const res = await fetch('https://api.github.com' + endpoint, {
    method,
    headers: {
      Authorization: `Bearer ${process.env.GH_TOKEN || token}`,
      Accept: 'application/vnd.github+json',
      'User-Agent': 'zhiquan-settings',
      ...(body ? { 'Content-Type': 'application/json' } : {})
    },
    body: body ? JSON.stringify(body) : undefined
  });
  const text = await res.text();
  let json = null;
  try {
    json = text ? JSON.parse(text) : null;
  } catch {
    json = { raw: text.slice(0, 200) };
  }
  return { status: res.status, ok: res.ok, json };
}

const repo = await api('GET', `/repos/${OWNER}/${REPO}`);
if (!repo.ok) {
  console.error(`读不到仓库 ${OWNER}/${REPO}：${repo.status} ${repo.json?.message || ''}`);
  process.exit(1);
}

async function report() {
  const pages = await api('GET', `/repos/${OWNER}/${REPO}/pages`);
  let prot = await api('GET', `/repos/${OWNER}/${REPO}/branches/main/protection`);
  const collab = await api('GET', `/repos/${OWNER}/${REPO}/collaborators`);
  console.log('仓库      :', `${OWNER}/${REPO}`);
  console.log('可见性    :', repo.json.private ? '私有（源码只有你能看）' : '公开（源码所有人可见）');
  console.log('协作者    :', collab.ok ? collab.json.map((c) => c.login).join(', ') || '无' : '读取失败');
  console.log('GitHub Pages:', pages.ok ? pages.json.html_url : `未启用（${pages.status}）`);
  console.log('main 保护 :', prot.ok ? '已开启（禁止强推 / 禁止删除）' : `未开启（${prot.status}）`);
  console.log('网址      :', `https://${OWNER}.github.io/${REPO}/`);
}

if (mode === 'status') {
  await report();
  process.exit(0);
}

const makePublic = mode === 'public';
console.log(`把仓库改为${makePublic ? '公开' : '私有'}…`);
const vis = await api('PATCH', `/repos/${OWNER}/${REPO}`, { private: !makePublic });
console.log('  可见性:', vis.ok ? '完成' : `失败 ${vis.status} ${vis.json?.message || ''}`);
if (!vis.ok) process.exit(1);

// 公开后才能用 Pages 与分支保护（免费计划限制）
if (makePublic) {
  let pages = await api('POST', `/repos/${OWNER}/${REPO}/pages`, { build_type: 'workflow' });
  if (pages.status === 409) pages = await api('PUT', `/repos/${OWNER}/${REPO}/pages`, { build_type: 'workflow' });
  console.log('  Pages :', pages.ok ? '已启用（工作流发布）' : `失败 ${pages.status} ${JSON.stringify(pages.json).slice(0, 160)}`);

  const prot = await api('PUT', `/repos/${OWNER}/${REPO}/branches/main/protection`, {
    required_status_checks: null,
    enforce_admins: false,
    required_pull_request_reviews: null,
    restrictions: null,
    allow_force_pushes: false,
    allow_deletions: false
  });
  console.log('  分支保护:', prot.ok ? '已开启（禁止强推 / 禁止删除）' : `失败 ${prot.status} ${prot.json?.message || ''}`);
  console.log('\n下一步：到 GitHub 仓库的 Actions 页签看部署是否成功，约 1 分钟。');
} else {
  const pages = await api('DELETE', `/repos/${OWNER}/${REPO}/pages`);
  console.log('  Pages :', pages.ok || pages.status === 404 ? '已关闭' : `失败 ${pages.status}`);
  console.log('\n私有仓库无法免费使用 GitHub Pages。要对外发布，用 Cloudflare Pages 连这个私有仓库。');
}

console.log('');
await report();
