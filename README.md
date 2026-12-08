# RINGFALL 环陨 · 官网

纯静态游戏官网，零依赖、零构建。改文案 = 改 HTML，改配色 = 改 CSS 变量。

## 30 秒跑起来

```powershell
cd D:\file\dsh-system\ringfall-site
node tools/serve.mjs 4321
```

浏览器打开 http://127.0.0.1:4321

## 三个最重要的问题，去哪找答案

| 问题 | 看这个文件 |
|---|---|
| 免费网址怎么上线（当前网址 ringfall-site.pages.dev） | [free-domain/免费网址上线指南.md](free-domain/免费网址上线指南.md) |
| 怎么改文案、换图、加区块、部署上线 | [维护手册.md](维护手册.md) |
| 以后要不要买付费域名、买哪个 | [域名与网址.md](域名与网址.md) |
| 想重画主视觉 / 重新截图自检 | `tools/genart.py`、`tools/shot.mjs` |
| 换域名（canonical、robots、sitemap、页脚一起改） | `node tools/set-domain.mjs 域名` |

## 目录

```
index.html            页面结构与全部文案
assets/css/style.css  样式，顶部 :root 是全部设计参数
assets/js/main.js     入场动画 + 订阅表单校验
assets/fonts/         自托管字体（Anton / JetBrains Mono / Barlow Condensed）
assets/img/           主视觉、图版、阵营徽记
tools/                本地服务器、素材生成、截图自检
```

## 部署

把 `index.html`、`favicon.svg`、`robots.txt`、`sitemap.xml`、`assets/` 上传到任意静态托管（Cloudflare Pages / Vercel / GitHub Pages / OSS）即可。
详细步骤见维护手册第 7 节。

## 设计说明

- 冷调工业极简：近黑底 `#0A0B0D` + 骨白 `#EDE9E1` + 唯一强调色余烬橙 `#E4471F`
- 全站直角（无圆角），细线分隔，粗颗粒胶片感图像
- 字体：英文大标题 Anton，小标签 JetBrains Mono，中文走系统字体（不联网也有字）
- 图像全部由 `tools/genart.py` 程序化绘制，可重复生成、无版权风险
