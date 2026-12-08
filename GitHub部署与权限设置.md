# 部署到 GitHub 并锁住编辑权限

当前状态：本地仓库已经建好并完成首次提交（`main` 分支，31 个文件），
`.github/workflows/deploy-pages.yml`（自动发布到 GitHub Pages）已经放进去，
`tools/publish-github.mjs`（一键建仓库 + 推送 + 开 Pages + 加保护）已经写好并做过语法检查。

**只差一步：GitHub 账号授权。** 这台机器上没有 gh CLI、没有 SSH key、也没有已保存的 GitHub 凭据，
所以建仓库这一步必须用你的账号。下面两条路选一条。

---

## 0. 先弄清一件事：三种组合的取舍

| 组合 | 源码私密 | 托管免费 | 说明 |
|---|---|---|---|
| **私有仓库 + Cloudflare Pages** | 是 | 是 | **推荐**。Cloudflare 连私有仓库部署，源码只有你能看，站点公开访问 |
| 私有仓库 + GitHub Pages | 是 | 否 | GitHub Pages 发布私有仓库需要 **GitHub Pro**（$4/月） |
| 公开仓库 + GitHub Pages | 否 | 是 | 免费，源码所有人可见，但**只有你（和被你邀请的人）能改** |

你说的"源代码仅我本人可以编辑"这两种理解都要满足，所以默认走**私有仓库**。
如果不想花钱，用第二列的组合：**私有仓库 + Cloudflare Pages**（免费且源码私密）。

> 注意：无论哪种，"网站本身"都是公开可访问的，私有仓库保护的是**源码**，不是网页。

---

## 方案一（推荐，免费）：私有仓库 + 一键脚本推送

### 1.1 生成 token

1. 打开 `https://github.com/settings/tokens/new`
2. `Note` 填 `ringfall-deploy`
3. `Expiration` 选 **7 days**（用完就废，最安全）
4. 勾选权限：`repo`（经典 token 就勾这一个；细粒度 token 需要 Contents / Administration / Pages 的写权限）
5. 拉到底 `Generate token`，复制那串 `ghp_...`（**只显示一次**）

### 1.2 在项目目录跑一条命令

```powershell
cd D:\file\dsh-system\ringfall-site
$env:GH_TOKEN = "粘贴你的token"
node tools/publish-github.mjs
```

脚本会自动做完四件事，并打印仓库地址、源码可见性、预览地址：

1. 建一个**私有**仓库（默认名 `ringfall-site`）
2. 把本地 `main` 推上去（token 不会留在 `.git/config` 里）
3. 尝试启用 GitHub Pages（工作流模式）
4. 给 `main` 加分支保护：**禁止强制推送、禁止删除分支**

想改仓库名或要公开仓库：

```powershell
node tools/publish-github.mjs my-site          # 私有仓库，名字 my-site
node tools/publish-github.mjs my-site public   # 公开仓库
```

### 1.3 把 Cloudflare Pages 接上私有仓库（免费拿到正式网址）

1. Cloudflare 后台 → `Workers & Pages` → `Create` → `Pages` → **`Connect to Git`**
2. 授权 GitHub，选你的私有仓库 `ringfall-site`
3. 构建设置：**Framework preset 选 None，Build command 留空，Build output directory 填 `/`**
4. `Save and Deploy`，等 1 分钟
5. 进项目 → `Custom domains` → 填想要的网址（如 `ringfall-site.pages.dev`）
6. 之后每次 `git push`，Cloudflare 自动重新部署

这样：源码在你的私有仓库里，只有你能改；网站由 Cloudflare 免费托管。

---

## 方案二：私有仓库 + GitHub Pages（需要 GitHub Pro）

已经有一键脚本跑完第 1.2 步的话，剩下的手动点两下：

1. 仓库 → `Settings` → `Pages` → `Source` 选 **`GitHub Actions`**
2. 仓库 → `Actions` 页签，确认 `Deploy site to GitHub Pages` 是绿勾
3. 网址：`https://你的用户名.github.io/ringfall-site/`

> 免费账号在私有仓库上做这一步会报 "Your plan does not support GitHub Pages for private repositories"，
> 这种情况回到方案一即可，不用升级。

---

## 方案三：公开仓库 + GitHub Pages（完全免费）

如果你不介意源码公开（只有你能改）：

```powershell
cd D:\file\dsh-system\ringfall-site
$env:GH_TOKEN = "粘贴你的token"
node tools/publish-github.mjs ringfall-site public
```

然后 `Settings` → `Pages` → `Source` 选 `GitHub Actions`，等 Actions 跑完即可。

---

## "仅我本人可以编辑"的完整设置清单

按顺序过一遍，全部做完才算锁死：

| # | 位置 | 设置 | 作用 |
|---|---|---|---|
| 1 | Settings → General → 底部 Danger Zone | **Visibility 设为 Private** | 别人连源码都看不到 |
| 2 | Settings → Collaborators and teams | **保持空**，不邀请任何人 | 除你之外没有任何人有写权限 |
| 3 | Settings → Branches → Add branch protection rule | 分支填 `main`，勾 **Do not allow force pushes** 和 **Do not allow deletions** | 防止自己失误把历史冲掉 |
| 4 | 同上 | `Require a pull request before merging` 建议**不勾**（单人开发会烦死自己） | 只有团队协作才需要 |
| 5 | Settings → Actions → General | `Fork pull request workflows` 保持默认（不勾 `Run workflows from fork pull requests`） | 防止别人的 PR 在你仓库里跑恶意脚本 |
| 6 | Settings → Webhooks / Deploy keys | **保持为空** | 外部服务拿不到写权限 |
| 7 | 账号 Settings → Password and authentication | **开启 2FA** | 账号被盗是唯一真正的失守方式 |
| 8 | Token 管理 | 只勾必要权限、设过期时间，用完删掉 | token 等于账号钥匙 |

补充两条容易被忽略的：

- **公开仓库被别人 fork 后，他们只能改自己那份副本**，改不了你的仓库，也推不进来；他们能做的只有提 PR，而 PR 要你点合并才会进。
- **网页本身是公开的**。想让网页也要密码才能看，得用 Cloudflare Access 之类的访问策略，普通 GitHub Pages 做不到。

---

## 日常更新流程（部署完以后）

```powershell
cd D:\file\dsh-system\ringfall-site

# 1. 改完文件，先本地看效果
node tools/serve.mjs 4321        # 浏览器打开 http://127.0.0.1:4321

# 2. 提交并推送（推上去后会自动重新部署）
git add -A
git commit -m "update: 换了首屏文案"
git push
```

第一次 `git push` 可能会要求登录：用户名填你的 GitHub 用户名，密码位置粘贴 **token**（不是账号密码）。
如果想免掉这个麻烦，装一次 Git Credential Manager 让它记住即可。

---

## 部署后验证清单

1. 仓库页顶部 `Actions` 页签里，最新一次 run 是**绿勾**（不是黄点或红叉）
2. 打开线上网址，首屏、图片、字体都正常
3. `Settings → Pages` 里显示的地址能打开
4. 手机浏览器也打开一次
5. 跑一次网址同步，让 canonical / sitemap 指向真地址：

```powershell
node tools/set-domain.mjs 你的用户名.github.io/ringfall-site
# 或 Cloudflare Pages 的地址
node tools/set-domain.mjs ringfall-site.pages.dev
```

---

## 常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| `git push` 报 401 / Authentication failed | token 过期、勾错权限，或把账号密码当 token 用了 | 重新生成 token，确认勾了 `repo` |
| push 报 403 "remote: Permission denied" | token 没有目标仓库的写权限 | 重新生成，仓库归属选对 |
| Actions 红叉：Pages 部署失败 | 私有仓库 + 免费账号不支持 Pages | 换方案一（Cloudflare Pages） |
| 网址打开是 404 | `Settings → Pages → Source` 没设成 `GitHub Actions` | 改过来再等一次 run |
| 网址打开样式全丢 | 用了子路径但资源写成了绝对路径 | 本站资源都是相对路径，正常情况下不会有这个问题 |
| 改了文件线上没变 | Actions 还没跑完，或浏览器缓存 | 看 Actions 页签状态，再 `Ctrl + F5` |
| 想撤销某次改动 | | `git revert <commit>` 后 push，Pages 会自动回滚 |

---

## 附：为什么本机没能直接推上去

| 检查项 | 结果 |
|---|---|
| `gh` CLI | 未安装 |
| `gh auth status` | 无登录 |
| `~/.ssh` 密钥 | 没有 |
| git credential helper | 未配置 |
| 本地 git 身份 | `q1502 <q150253@outlook.com>`（已配置，可以直接提交） |

所以：本地该做的都做完了（仓库、提交、工作流、脚本、忽略规则、换行符统一），
只等你给一次授权（token），或者你在 GitHub 网页上手动建一个空仓库，再执行：

```powershell
git remote add origin https://github.com/你的用户名/ringfall-site.git
git push -u origin main
```
