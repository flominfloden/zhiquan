/**
 * 一键发布到 GitHub 并锁住权限
 *
 * 用法（PowerShell）:
 *   $env:GH_TOKEN = "ghp_你的token"
 *   node tools/publish-github.mjs
 *
 * 可选参数:
 *   node tools/publish-github.mjs my-repo        # 自定义仓库名
 *   node tools/publish-github.mjs my-repo public # 公开仓库（源码所有人可见）
 *
 * 这个脚本会做四件事：
 *   1. 建仓库（默认私有）
 *   2. 把当前目录首推到 main
 *   3. 打开 GitHub Pages（用仓库里的 Actions 工作流发布）
 *   4. 给 main 加分支保护：禁止强推、禁止删除（仅你是管理员）
 *
 * Token 需要的权限：repo（经典 token）或 Contents+Administration+Pages 的写权限（细粒度 token）
 */
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import url from 'node:url';

const ROOT = path.resolve(path.dirname(url.fileURLToPath(import.meta.url)), '..');
const TOKEN = process.env.GH_TOKEN || process.env.GITHUB_TOKEN || '';
const repoName = (process.argv[2] || path.basename(ROOT)).toLowerCase().replace(/[^a-z0-9._-]/g, '-');
const isPrivate = (process.argv[3] || 'private').toLowerCase() !== 'public';
const API = 'https://api.github.com';

if (!TOKEN) {
  console.log('还差一个 GitHub token。步骤：');
  console.log('  1. 打开 https://github.com/settings/tokens/new');
  console.log('  2. Note 填 ringfall-deploy，Expiration 选 7 days，勾选 repo（以及 workflow）');
  console.log('  3. Generate token 后复制，在 PowerShell 里执行：');
  console.log('       $env:GH_TOKEN = "粘贴token"');
  console.log('       node tools/publish-github.mjs');
  process.exit(1);
}

async function api(method, endpoint, body) {
  const res = await fetch(API + endpoint, {
    method,
    headers: {
      Authorization: `Bearer ${TOKEN}`,
      Accept: 'application/vnd.github+json',
      'X-GitHub-Api-Version': '2022-11-28',
      'User-Agent': 'ringfall-site-publisher',
      ...(body ? { 'Content-Type': 'application/json' } : {})
    },
    body: body ? JSON.stringify(body) : undefined
  });
  const text = await res.text();
  let json = null;
  try {
    json = text ? JSON.parse(text) : null;
  } catch {
    json = { raw: text };
  }
  return { status: res.status, ok: res.ok, json };
}

function git(args, opts = {}) {
  const r = spawnSync('git', args, { cwd: ROOT, stdio: opts.quiet ? 'pipe' : 'inherit', encoding: 'utf8' });
  if (r.status !== 0 && !opts.allowFail) {
    throw new Error(`git ${args.join(' ')} 失败: ${r.stderr || r.stdout || ''}`);
  }
  return r;
}

function step(n, text) {
  console.log(`\n[${n}] ${text}`);
}

// 0. 校验 token
step(0, '校验 token');
const me = await api('GET', '/user');
if (!me.ok) {
  console.error('token 无效或没有权限：', me.status, me.json?.message);
  process.exit(1);
}
const owner = me.json.login;
console.log(`    登录身份: ${owner}`);

// 1. 建仓库
step(1, `创建仓库 ${owner}/${repoName}（${isPrivate ? '私有' : '公开'}）`);
let created = await api('POST', '/user/repos', {
  name: repoName,
  private: isPrivate,
  description: 'RINGFALL 环陨 官网',
  has_issues: true,
  has_wiki: false,
  auto_init: false
});
if (created.status === 422) {
  const exist = await api('GET', `/repos/${owner}/${repoName}`);
  if (!exist.ok) {
    console.error('仓库已存在但读不到，检查名字是否被占用：', created.json?.message);
    process.exit(1);
  }
  console.log(`    仓库已存在，直接用: ${exist.json.html_url}`);
  if (exist.json.private !== isPrivate) {
    console.log(`    注意：现存仓库可见性是 ${exist.json.private ? '私有' : '公开'}，与本次要求不一致`);
  }
} else if (!created.ok) {
  console.error('创建失败：', created.status, created.json?.message);
  process.exit(1);
} else {
  console.log(`    已创建: ${created.json.html_url}`);
}

// 2. 本地提交 + 推送
step(2, '本地提交并推送到 main');
if (!fs.existsSync(path.join(ROOT, '.git'))) git(['init', '-b', 'main']);
git(['add', '-A']);
const hasCommit = spawnSync('git', ['rev-parse', '--verify', 'HEAD'], { cwd: ROOT }).status === 0;
if (!hasCommit) git(['commit', '-m', 'feat: RINGFALL 官网首版']);
else git(['commit', '-m', 'chore: 更新站点内容'], { allowFail: true });

const pushUrl = `https://x-access-token:${TOKEN}@github.com/${owner}/${repoName}.git`;
const push = git(['push', pushUrl, 'HEAD:main', '--force'], { allowFail: true, quiet: true });
if (push.status !== 0) {
  console.error('推送失败：\n' + (push.stderr || push.stdout));
  process.exit(1);
}
console.log('    已推送');

// 干净的 remote（不带 token）
spawnSync('git', ['remote', 'remove', 'origin'], { cwd: ROOT, stdio: 'ignore' });
git(['remote', 'add', 'origin', `https://github.com/${owner}/${repoName}.git`]);
git(['branch', '-M', 'main'], { allowFail: true, quiet: true });
console.log(`    remote: https://github.com/${owner}/${repoName}.git`);

// 3. 打开 Pages（工作流方式）
step(3, '打开 GitHub Pages（由 Actions 工作流发布）');
let pages = await api('POST', `/repos/${owner}/${repoName}/pages`, { build_type: 'workflow' });
if (pages.status === 409) {
  pages = await api('PUT', `/repos/${owner}/${repoName}/pages`, { build_type: 'workflow' });
}
if (pages.ok || pages.status === 201 || pages.status === 204) {
  console.log('    Pages 已启用');
} else {
  console.log(`    Pages 启用返回 ${pages.status}：${pages.json?.message || ''}`);
  console.log('    如果提示需要 Pro，说明私有仓库 + Pages 需要付费计划，改用 Cloudflare Pages 连私有仓库即可');
}

// 4. 分支保护
step(4, '给 main 加保护（禁止强推、禁止删除）');
const prot = await api('PUT', `/repos/${owner}/${repoName}/branches/main/protection`, {
  required_status_checks: null,
  enforce_admins: false,
  required_pull_request_reviews: null,
  restrictions: null,
  allow_force_pushes: false,
  allow_deletions: false
});
if (prot.ok) {
  console.log('    已加保护');
} else {
  console.log(`    返回 ${prot.status}：${prot.json?.message || ''}`);
  console.log('    私有仓库的分支保护可能需要 GitHub Pro；也可以到 Settings → Branches 手动加');
}

// 5. 汇总
step(5, '完成');
console.log(`    仓库:   https://github.com/${owner}/${repoName}`);
console.log(`    源码:   ${isPrivate ? '私有，只有你能看和改' : '公开，所有人能看，只有你能改'}`);
console.log(`    预览:   https://${owner}.github.io/${repoName}/`);
console.log('    首次部署要等 Actions 跑完（仓库顶部 Actions 页签），约 1 分钟');
console.log(`\n    绑定自定义域名后跑：node tools/set-domain.mjs ${owner}.github.io/${repoName}`);
