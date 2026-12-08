# 《制权》ZHIQUAN · 官网

二次元现代战争 · 战术小队即时指挥。

**线上地址：https://flominfloden.github.io/zhiquan/**
**仓库：https://github.com/flominfloden/zhiquan**

纯静态官网，零依赖、零构建。改文案 = 改 HTML，改配色 = 改 CSS 变量，推上去自动上线。

## 30 秒跑起来

```powershell
cd D:\file\dsh-system\ringfall-site
node tools/serve.mjs 4321
```

浏览器打开 http://127.0.0.1:4321

## 有问题看哪个文件

| 问题 | 看这个 |
|---|---|
| 部署状态、权限设置、怎么写回私有 | [GitHub部署与权限设置.md](GitHub部署与权限设置.md) |
| 改文案 / 换图 / 填干员立绘 / 自检清单 | [维护手册.md](维护手册.md) |
| 以后要不要买域名、买哪个 | [域名与网址.md](域名与网址.md) |
| 备用免费网址（Cloudflare / is-a.dev） | [free-domain/免费网址上线指南.md](free-domain/免费网址上线指南.md) |
| 换网址（canonical / robots / sitemap / 页脚一起改） | `node tools/set-domain.mjs 域名` |
| 查看或切换仓库可见性与 Pages | `node --use-system-ca tools/github-settings.mjs status` |

## 目录

```
index.html            页面结构与全部文案
assets/css/style.css  样式，顶部 :root 是全部设计参数
assets/js/main.js     入场动画 + 预约表单校验
assets/fonts/         Anton / JetBrains Mono / Barlow Condensed
assets/img/           战术图版、部队徽记、分享图
tools/                预览服务器、换域名、切权限、生成图版、截图自检
```

## 更新流程

```powershell
git add -A
git commit -m "update: 说明改了什么"
git push
```

推到 `main` 后 GitHub Actions 自动发布，约 1 分钟生效。

## 设计说明

- 冷调军事简报：冷黑底 `#0A0C10` + 骨白 `#EAE7E0` + 唯一强调色军规琥珀 `#F4C13D`
- 全站直角、细线分隔、HUD 角落标记、等高线与雷达图版
- 英文与数字用 Anton，标签与编号用 JetBrains Mono，中文走系统字体（不联网也有字）
- 全部图版由 `tools/genart.py` 程序化绘制，可重复生成、无版权风险
