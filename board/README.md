# XCPCIO 多场静态外榜

[`/board/`](https://sy-su.github.io/board/) 使用官方 `@xcpcio/board-app@0.104.1` 的 [ContestIndexView](https://github.com/xcpcio/xcpcio/blob/v0.104.1/packages/apps/board/src/components/ContestIndexView.vue)，可搜索比赛、按年份浏览。各榜右上角气球和页脚 Home 返回目录。旧的 `/board/?type=submissions`、`?version=frozen` 等带比赛参数的链接仍转到武汉新生赛，保留查询参数和 URL 片段。访客只读取 GitHub Pages 静态文件。

| 比赛 | 数据与维护 |
|---|---|
| [2026 武汉地区联合程序设计新生赛](https://sy-su.github.io/board/2026whfpc/) | DOMjudge `dj-1`。用 Actions 手动拉取和发布 |
| [华中农业大学第十五届程序设计竞赛](https://sy-su.github.io/board/2026hzaupc/) | [Gym 106456](https://codeforces.com/gym/106456/standings)，91 支队伍，1635 条提交 |
| ["智创未来杯" 2025 武汉地区联合新生赛](https://sy-su.github.io/board/2025whfpc/) | 终榜 PDF，368 人、13 题，仅展示最终排名 |
| [华中农业大学第十四届程序设计竞赛](https://sy-su.github.io/board/2025hzaupc/) | [Gym 105838](https://codeforces.com/gym/105838/standings)，88 支队伍，1572 条提交 |
| [2024 年"核桃杯"武汉地区 ACM 萌新赛](https://sy-su.github.io/board/2024whfpc/) | [Gym 105434](https://codeforces.com/gym/105434)，361 人、14 题、6500 条现场提交 |

## 2026 武汉新生赛终榜与滚榜

[终榜](https://sy-su.github.io/board/2026whfpc/) 默认展示比赛结束后的成绩。[封榜版](https://sy-su.github.io/board/2026whfpc/?version=frozen) 保留 17:30 的封榜状态。本次终榜来自赛后导出的 DOMjudge 事件流，按提交编号匹配原榜的 3,156 条提交，补全其中 615 条待判结果。297 名参赛者的成绩已与 ICPC Tools 滚榜逐题核对。此处的终榜发布独立于 DOMjudge 服务器的解榜状态。

本届外榜的一血与滚榜最快解题奖一致。每题以全场首个通过该题的正式选手为准，切换组别时不重新分配。打星选手正常计分、排名和统计通过次数。回放到正式选手首次通过之前，该题不显示一血。

在终榜或封榜的[工具](https://sy-su.github.io/board/2026whfpc/?type=utility)页点击「滚榜」，即可在当前标签页打开[独立滚榜页](https://sy-su.github.io/board/2026whfpc/resolver/)。回放从比赛封面开始，浏览器后退可返回原来的榜单视图。数据导出仍在「工具」页。

空格、鼠标左键、↓ 或 → 前进一步，鼠标右键、↑ 或 ← 后退一步。按住键不会连续翻页。刷新后回到封面。Judge Queue 按 2 倍速播放，Honorable Mention 名单按 4 倍速滚动，从第 108 名开始逐步揭榜。

`board/scripts/build.py` 将 `board/resolvers/2026whfpc/` 内的模板、脚本和回放数据合并为单个 `index.html`，可以离线打开。页面使用 [ICPC Tools 2.7.1470](https://github.com/icpctools/icpctools/tree/v2.7.1470) 的图形、动作采样与揭榜顺序，模板内保留 ICPC Software License。

**公开范围**　`replay.json` 已包含选手姓名、学校、封榜后判题结果和奖项，提交到公开仓库即可读取。它独立于外榜的 `publish-final` 流程，更新外榜快照不会更新回放。

## 两届武汉历史榜

- 2024 年 10 月 19 日 12:00 至 17:10（北京时间）。从 Codeforces 的现场导入记录提取提交，按实际延长的赛程保留最后 184 笔。排除练习、普通虚拟参赛和时间为 99999 秒的占位记录。使用终榜题色和晋级表分组，新生组 200 人、萌新组 160 人、打星组 1 人。
- 2024 年的 360 名普通选手按提交重算后，过题数和罚时均与 PDF 一致。特殊组「人类心智的荣耀」的 PDF 题格时间与 Gym 一致，PDF 总罚时为 505，按题格和标准罚时重算为 1585。外榜保留 Gym 原始提交，按 1585 分钟排名。
- 2025 年 12 月 20 日 12:00 至 17:00（北京时间）。按 PDF 终榜的顺序、并列名次、颜色和分组提取数据，参考报名表核对姓名和学校。377 行中过滤 9 行无提交记录，保留新生组 270 人、萌新组 83 人、打星组 15 人。其中 19 人零过题。共 1001 次通过、3459 次未通过。
- 2025 年快照设置 `standings_only: true`，`submissions` 为空。各队的 `standing.cells` 按题目顺序保存尝试次数、通过分钟和首过标识，空白格为 null。构建时核验各行的解题数和罚时。`web/final-table.js` 把这些汇总信息交给 XCPCIO 原生排名组件，保留分组与筛选，关闭逐次提交、回放和依赖时间线的功能。
- 武汉三届在目录中共用 WHFPC 标志。校徽通过组织 ID 复用本地资源。原始报名表、证件号码、联系方式和考点不得进入公开仓库或部署包。

## 更新武汉新生赛

打开 [Update archived scoreboard](https://github.com/Sy-SU/Sy-SU.github.io/actions/workflows/board-update.yml)，选择 Run workflow 和分支 `main`。仓库 Actions Secrets 需有 `DOMJUDGE_USERNAME`、`DOMJUDGE_PASSWORD` 和 `BOARD_ARCHIVE_KEY`。账号使用正式比赛的只读 API 用户，密钥为 Base64 编码的 32 字节随机值，另做安全备份。仓库、构建产物和日志里都不要存放这些值。

- `update` 直接请求 `https://oj.codetraining.cn/api/v4/contests/dj-1` 及关联资源。比赛详情、状态和横幅请求带有 `onlyActive=false`，比赛超过 Deactivate time 后仍可用 API Reader 读取，前提是比赛仍启用且 OJ 在线。仅在比赛结束并通过时间检查后刷新公开封榜数据。DOMjudge 实际解榜后锁定原封榜版，保存 AES-256-GCM 加密的最终成绩。此操作不会首次公开最终成绩。
- `publish-final` 由负责人明确选择。优先刷新数据，校验密钥、比赛 ID、结束时间和对应的封榜哈希，首次公开 `final.json` 后默认显示终榜。[保留的封榜版](https://sy-su.github.io/board/2026whfpc/?version=frozen) 仍可查看。公开的文件会进入 Git 历史。
- OJ 停机时原有静态榜仍然可用。仅当以前已经成功解榜归档并留有匹配密文时，旧脚本才可能在网络错误时离线发布。没有密文就无法恢复掩盖的判题。`key-check.json` 和 `archives/storage-check.json` 是校验样本和记录，不含成绩。
- 普通 Pages 部署在清单存在时只构建已有数据。归档 workflow 对特定脚本变更的 push 仅做试读，手动执行才会保存数据和触发对应部署。更新武汉新生赛不会改写华农历史数据。

## 数据与构建

`board/config.json` 的 `base_path=/board/` 是整个栏目和旧归档的前缀。`board/contests.json` 记录默认目录与审核通过的历史快照 SHA-256。`board/scripts/build.py` 逐场生成独立配置、资源和清单，再从已发布的展示文件生成 `data/index/contest_list.json`。年份目录只用于浏览，比赛永久地址为 `/board/<目录名>/`。展示副本重算哈希，保留源快照及 `source_sha256` 与密文的绑定。

- 两届华农校赛按全场非打星选手的顺序各发 5 金、10 银、15 铜。第十四届的 `observers` 与第十五届的 `guest` 映射到 XCPCIO 原生 `unofficial` 分组。第十四届显示「正式选手」和「打星选手」。分组查看保留同一时间点全场的奖牌归属，打星选手保留总榜名次，无奖牌。
- 校徽通过 XCPCIO 原生 `organizations[].logo.url` 显示。已有透明底的 PNG 保持原样。白底校徽通过 SVG 裁去外侧纸面，保留徽内白色文字。两届校赛华中科技大学均使用第十四届 PDF 的椭圆版。仓库中的原图不变。
- 目录将武汉新生赛标志和校徽放在等宽栏内，单场比赛保留完整横幅。两届校赛使用与 [XCPCIO 上海站正式组](https://board.xcpcio.com/icpc/51st/shanghai?group=official) 相同的原生奖牌配色。
- 公开快照都没有编程语言数据。`contest_state.py` 中的 `apply_statistics_tabs` 移除「语言」标签和单题的语言图表。支持统计的比赛会将旧的 `?type=statistics&tab=languages` 链接转到概览。若以后引入有语言数据的比赛，可按场次启用这项统计。

- `board/data/` 存武汉新生赛公开快照与图片，`board/archives/final.enc.json` 是未来可选的加密备份。只有 manifest 指定的公开快照可以进入站点。`board/logos/` 存本场学校校徽。
- `board/history/<目录名>.json` 存已公开的华农比赛终榜，`board/history/<目录名>/logos/` 存当届 PDF 原始校徽。新增数据必须复核来源、比赛 ID、时间、分组、每题颜色、学校、团队、得分和罚时，再在 `contests.json` 写入文件 SHA-256。原始 PDF、私有导出、未核实的数据不要提交。
- 华农历史榜按 [Codeforces 公开提交接口](https://codeforces.com/apiHelp/methods#contest.status) 的现场导入选手 `author.ghost=true` 和 `participantId` 归组，使用 `relativeTimeSeconds` 排序，避免混入练习与赛后虚拟参赛。按现场 PDF 校对中文名、学校、气球颜色与校徽。成绩遵循 Codeforces 记录。未区分具体错误类型的 `REJECTED` 原样保留。只纳入有提交者，零过题保留。
- 武汉新生赛的 `contest_state.py` 前端补丁同样用于历史站点。到点未解榜仍显示 `FROZEN`。提交页、题目和选手弹窗的 Submit Time 列及悬浮提示均按 `HH:MM:SS` 显示，舍去不足一秒的部分。排名表和首过统计仍使用分钟，原始时间戳保留小数供排序和回放使用。升级 XCPCIO 时须重新核对 JS 模块和完整性哈希。

```bash
python3 -m pip install -r board/requirements.txt
python3 -B -m unittest discover -s board/tests
python3 -B board/scripts/build.py --output dist/board
python3 -m http.server 8080 --bind 127.0.0.1 --directory dist
```

静态构建可追加 `--package /path/to/board-app-0.104.1.tgz` 使用本地包。完整站点先执行现有首页的 `npm ci`、`npm test` 和 `npm run build`，再构建榜单，仅部署 `dist/`。
