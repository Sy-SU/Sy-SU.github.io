# XCPCIO 多场静态外榜

三个入口共用官方 `@xcpcio/board-app@0.104.1`。选手打开页面时只读取 GitHub Pages 静态文件。旧地址 [`/board/`](https://sy-su.github.io/board/) 跳转至武汉新生赛，保留提交列表、封榜历史等参数和 URL 片段。

| 比赛 | 数据与维护 |
|---|---|
| [2026 武汉地区联合程序设计新生赛](https://sy-su.github.io/board/2026whfpc/) | DOMjudge `dj-1`。用 Actions 手动拉取和发布 |
| [华中农业大学第十五届程序设计竞赛](https://sy-su.github.io/board/2026hzaupc/) | [Gym 106456](https://codeforces.com/gym/106456/standings)，91 支队伍，1635 条提交 |
| [华中农业大学第十四届程序设计竞赛](https://sy-su.github.io/board/2025hzaupc/) | [Gym 105838](https://codeforces.com/gym/105838/standings)，88 支队伍，1572 条提交 |

## 更新武汉新生赛

打开 [Update archived scoreboard](https://github.com/Sy-SU/Sy-SU.github.io/actions/workflows/board-update.yml)，选择 Run workflow 和分支 `main`。仓库 Actions Secrets 需有 `DOMJUDGE_USERNAME`、`DOMJUDGE_PASSWORD` 和 `BOARD_ARCHIVE_KEY`。账号使用正式比赛的只读 API 用户，密钥为 Base64 编码的 32 字节随机值，另做安全备份。仓库、构建产物和日志里都不要存放这些值。

- `update` 直接请求 `https://oj.codetraining.cn/api/v4/contests/dj-1` 及关联资源。仅在比赛结束并通过时间检查后刷新公开封榜数据。DOMjudge 实际解榜后锁定原封榜版，保存 AES-256-GCM 加密的最终成绩。此操作不会首次公开最终成绩。
- `publish-final` 由负责人明确选择。优先刷新数据，校验密钥、比赛 ID、结束时间和对应的封榜哈希，首次公开 `final.json` 后默认显示终榜。[保留的封榜版](https://sy-su.github.io/board/2026whfpc/?version=frozen) 仍可查看。公开的文件会进入 Git 历史。
- OJ 停机时原有静态榜仍然可用。仅当以前已经成功解榜归档并留有匹配密文时，旧脚本才可能在网络错误时离线发布。没有密文就无法恢复掩盖的判题。`key-check.json` 和 `archives/storage-check.json` 是校验样本和记录，不含成绩。
- 普通 Pages 部署在清单存在时只构建已有数据。归档 workflow 对特定脚本变更的 push 仅做试读，手动执行才会保存数据和触发对应部署。更新武汉新生赛不会改写华农历史数据。

## 数据与构建

`board/config.json` 的 `base_path=/board/` 是整个栏目和旧归档的前缀。`board/contests.json` 记录默认目录与审核通过的历史快照 SHA-256。`board/scripts/build.py` 逐场生成独立配置、资源和清单。渲染时只在构建副本中加入校徽 URL、重定位横幅并重算展示文件的哈希，保留原始 `source_sha256` 与密文绑定。校徽通过 XCPCIO 原生 `organizations[].logo.url` 显示。

- `board/data/` 存武汉新生赛公开快照与图片，`board/archives/final.enc.json` 是未来可选的加密备份。只有 manifest 指定的公开快照可以进入站点。`board/logos/` 存本场学校校徽。
- `board/history/<目录名>.json` 存已公开的华农比赛终榜，`board/history/<目录名>/logos/` 存当届 PDF 原始校徽。新增数据必须复核来源、比赛 ID、时间、分组、每题颜色、学校、团队、得分和罚时，再在 `contests.json` 写入文件 SHA-256。原始 PDF、私有导出、未核实的数据不要提交。
- 华农历史榜按 [Codeforces 公开提交接口](https://codeforces.com/apiHelp/methods#contest.status) 的现场导入选手 `author.ghost=true` 和 `participantId` 归组，使用 `relativeTimeSeconds` 排序，避免混入练习与赛后虚拟参赛。按现场 PDF 校对中文名、学校、气球颜色与校徽。成绩遵循 Codeforces 记录。未区分具体错误类型的 `REJECTED` 原样保留。只纳入有提交者，零过题保留。
- 武汉新生赛的 `contest_state.py` 前端补丁同样用于历史站点。到点未解榜仍显示 `FROZEN`，仅提交页显示 `HH:MM:SS`，排名表和首过统计使用分钟。升级 XCPCIO 时须重新核对 JS 模块和完整性哈希。

```bash
python3 -m pip install -r board/requirements.txt
python3 -B -m unittest discover -s board/tests
python3 -B board/scripts/build.py --output dist/board
python3 -m http.server 8080 --bind 127.0.0.1 --directory dist
```

静态构建可追加 `--package /path/to/board-app-0.104.1.tgz` 使用本地包。完整站点先执行现有首页的 `npm ci`、`npm test` 和 `npm run build`，再构建榜单，仅部署 `dist/`。
