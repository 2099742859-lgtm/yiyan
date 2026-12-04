# 一言 · YIYAN

> 打开就有一句话。按空格，换一句。

纯静态的中文「一言」页面：**11,288 条句子**，12 个分类，零框架、零后端、可离线。
同时承担两个角色——**首页**（随机展示）与**说明页**（数据来源、结构、许可）。

在线地址：<https://2099742859-lgtm.github.io/yiyan/>

---

## 它是什么

一个安静的小页面。打开，屏幕上出现一句中文短句——小说里的一行、一首词、一句台词，或者某个陌生人写下的念头。按一下空格，换一句。

- **纯静态**：HTML + CSS + 原生 JS，没有构建步骤，没有 npm 依赖
- **可离线**：句子库随仓库分发，断网可用（只有「在线取一句」按钮需要网络）
- **懒加载**：首屏只用 8 句种子；点分类才拉对应分包；「全部」才拉 1.1 MB 全集
- **响应式 + 深浅色**：跟随系统，也可手动切换并记住

## 功能

| 功能 | 说明 |
|---|---|
| 随机展示 | 每次从当前分类池中随机取，避免与最近 24 句重复 |
| 分类切换 | 精选 / 全部 / 动画 / 漫画 / 游戏 / 文学 / 原创 / 网络 / 其他 / 影视 / 诗词 / 网易云 / 哲学 / 抖机灵 |
| 一键复制 | 复制「正文 + 出处」，带 `execCommand` 降级 |
| 在线补充 | 调 `v1.hitokoto.cn` 取一条新鲜句子，失败自动退回本地库 |
| 主题记忆 | 深色 / 浅色写入 `localStorage` |
| curl 可调 | `bash yiyan.sh d 3` 或直接 `curl .../rand/d/07.json`，终端里也能取句 |

### 快捷键

| 键 | 作用 |
|---|---|
| `Space` / `→` / `J` | 换一句 |
| `C` | 复制当前句子 |
| `O` | 在线取一句 |
| `T` | 切换深浅色 |

## 目录结构

```
.
├── index.html            # 首页 + 说明页（单页）
├── assets/
│   ├── style.css         # 全部样式，含主题变量
│   └── app.js            # 取句、懒加载、交互
├── api/
│   ├── index.html        # API 说明页
│   └── v1/
│       ├── index.json    # 元数据：分类、条数、长度区间
│       ├── all.json      # 全集（11,288 条，1.1 MB）
│       ├── yiyan.js      # 客户端 SDK（实现 c / n / min_length / encode）
│       ├── yiyan.sh      # curl 封装：bash yiyan.sh d 3
│       ├── sentences/    # 按分类分包 a–l
│       └── rand/         # 伪服务端随机池（每文件一条句子）
├── scripts/
│   └── gen_rand_pool.py  # 重采样随机池
├── .github/workflows/
│   └── refresh-pool.yml  # 每 6 小时自动换池
├── server/app.py         # 可选：自托管的 FastAPI 实现
└── LICENSE               # AGPL-3.0
```

## 数据格式

每条句子是一个四元组，体积优先，不存对象键名：

```json
["人生如逆旅，我亦是行人。", "临江仙·送钱穆父", "苏轼", "i"]
```

对应 `[文本, 出处, 作者, 分类]`。分类键与中文名的映射见 `api/v1/index.json`：

| 键 | 分类 | 条数 | 键 | 分类 | 条数 |
|---|---|---:|---|---|---:|
| `a` | 动画 | 1,492 | `g` | 其他 | 1,913 |
| `b` | 漫画 | 111 | `h` | 影视 | 198 |
| `c` | 游戏 | 1,210 | `i` | 诗词 | 760 |
| `d` | 文学 | 2,015 | `j` | 网易云 | 139 |
| `e` | 原创 | 1,491 | `k` | 哲学 | 307 |
| `f` | 网络 | 1,559 | `l` | 抖机灵 | 93 |

### 直接调用

不需要 key，静态文件就是接口：

```js
const rows = await (await fetch('https://2099742859-lgtm.github.io/yiyan/api/v1/all.json')).json();
const [text, from, who, cat] = rows[Math.floor(Math.random() * rows.length)];
```

## API 接口（静态）

线上说明页：<https://2099742859-lgtm.github.io/yiyan/api/>

全部数据就是静态 JSON，直接挂在 GitHub Pages 上——**无服务端、无鉴权、无速率限制**。
「服务器随机挑一条」这件事在 Pages 上不存在，所以随机、分类、长度筛选交给浏览器里的 `api/v1/yiyan.js` 完成。

### 端点

| 路径 | 说明 |
|---|---|
| `GET /api/v1/index.json` | 元数据：总数、12 个分类、各自条数与长度区间、数据版本 |
| `GET /api/v1/all.json` | 全集 11,288 条，1.1 MB，每条 `[文本, 出处, 作者, 分类]` |
| `GET /api/v1/sentences/{key}.json` | 按分类分包，`key` 取 `a`–`l` |
| `GET /api/v1/yiyan.js` | 客户端 SDK，实现 `c` / `n` / `min_length` / `encode` 参数 |

### SDK 参数

| 参数 | 说明 |
|---|---|
| `c` | 分类 `a`–`l`，多个用 `\|` 或 `,` 分隔；省略为全部 |
| `n` | 条数，1–50，默认 1；>1 返回数组 |
| `min_length` / `max_length` | 字数区间，闭区间；`max_length` 省略或 0 不限 |
| `encode` | `json`（默认）/ `text` 纯文本 / `js` JSONP 风格字符串 |
| `callback` | `encode=js` 时的回调名，默认 `hitokoto` |

### 用法

```html
<script src="https://2099742859-lgtm.github.io/yiyan/api/v1/yiyan.js"></script>
<script>
  // 随机一句
  Yiyan.hitokoto().then(d => console.log(d.hitokoto, '——', d.from));

  // 诗词，8–20 字，一次 5 条
  Yiyan.hitokoto({ c: 'i', min_length: 8, max_length: 20, n: 5 })
       .then(list => list.forEach(x => console.log(x.hitokoto)));
</script>
```

```js
// Node 18+
const Yiyan = require('./api/v1/yiyan.js');
Yiyan.configure({ base: 'https://2099742859-lgtm.github.io/yiyan/api/v1/' });
Yiyan.hitokoto({ c: 'd' }).then(d => console.log(d.hitokoto));
```

```bash
# 纯静态文件，curl 直接拿
curl "https://2099742859-lgtm.github.io/yiyan/api/v1/index.json"
curl "https://2099742859-lgtm.github.io/yiyan/api/v1/sentences/d.json"
```

### 响应

```json
{
  "id": 2637983778,
  "hitokoto": "乾坤琉璃色，碧宇凝清光。",
  "type": "d",
  "from": "…",
  "from_who": null,
  "length": 12
}
```

`id` 由正文哈希得来，稳定不变，可用来去重。

### 伪服务端：curl 直接调

Pages 跑不了进程，那就把「随机」提前铺成文件。`api/v1/rand/` 下每个文件只装一条句子，**文件名就是随机槽位**，客户端 curl 时自己掷骰子：

```bash
# 全集随机一句
curl -s "https://2099742859-lgtm.github.io/yiyan/api/v1/rand/all/$(printf %02d $((RANDOM%64+1))).json"

# 文学类随机一句
curl -s "https://2099742859-lgtm.github.io/yiyan/api/v1/rand/d/$(printf %02d $((RANDOM%32+1))).json"

# 17–32 字随机一句
curl -s "https://2099742859-lgtm.github.io/yiyan/api/v1/rand/len/17-32/$(printf %02d $((RANDOM%16+1))).json"
```

或者用封装脚本：

```bash
curl -sSL https://2099742859-lgtm.github.io/yiyan/api/v1/yiyan.sh -o yiyan.sh
bash yiyan.sh            # 随机一句
bash yiyan.sh d          # 文学
bash yiyan.sh i 5        # 诗词 5 句
bash yiyan.sh len-17-32  # 17–32 字
```

| 池子 | 路径 | 槽位 |
|---|---|---|
| 全集 | `rand/all/{01..64}.json` | 64 |
| 分类 | `rand/{a..l}/{01..32}.json` | 32 × 12 |
| 长度 | `rand/len/{0-16,17-32,33-255}/{01..16}.json` | 16 × 3 |

共 497 个文件、83 KB。`.github/workflows/refresh-pool.yml` 每 6 小时用新种子重采样并自动提交，所以内容是活的，URL 格式不变。

**它不是真的服务端**：随机发生在你的 shell 里，GitHub 的 CDN 只是发一个躺好的文件；查询参数会被忽略，分类靠路径表达。好处是任意语言、任意终端、无需 SDK 和 key 就能 `curl` 出结果；代价是组合有限，想临时拼任意长度区间还是得自托管。

### 自托管真接口（可选）

```bash
cd server
pip3 install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 8000
# 交互文档 http://localhost:8000/docs
# curl "http://localhost:8000/hitokoto?c=d&n=5"
```

## 本地预览

因为用了 `fetch` 读本地 JSON，不能直接双击打开 `index.html`（`file://` 会被 CORS 拦），起个静态服务：

```bash
python3 -m http.server 8000
# 然后访问 http://localhost:8000
```

## 数据来源与许可

句子内容整合自开源项目 [**hitokoto-osc/sentences-bundle**](https://github.com/hitokoto-osc/sentences-bundle)，版本 `1.0.1390`。

处理方式：剥离展示无关字段 → 按分类拆包 → 压成四元组数组。**原文未做任何改写**，出处与作者保留原样，引用时请一并保留。

- 本仓库代码与整理后的数据：**AGPL-3.0**（与上游一致）
- 句子本身的著作权归原作者，站内展示仅作引用

## 更新数据

```bash
git clone --depth 1 https://github.com/hitokoto-osc/sentences-bundle.git /tmp/sb
# 重新跑一遍打包脚本，产出 api/v1/*.json，再提交
```

上游每次更新 `bundle_version`，本站 `api/v1/index.json` 里的 `data_version` 会同步标示当前数据版本。
