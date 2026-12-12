# XCPCIO 静态历史榜单

地址：<https://sy-su.github.io/board/>。

正式数据仅在 **2026-12-12 18:30 之后且源站确认比赛结束** 才能发布。
此前只显示准备页，不将本地测试或正式比赛数据放进 Pages。

页面显示最近手动发布的榜单。比赛结束后，仍封榜的快照继续显示 `FROZEN`。
服务器持续保存公开快照，在源站实际解榜后锁定封榜快照，并用 AES-256-GCM 加密保存解榜结果。
若最初接入时已经解榜，则封榜版会按原封榜时间还原，并在元数据中标为 reconstructed。

这里的手动发布控制 GitHub Pages；原域名外榜仍按 DOMjudge 的实际解榜状态更新。

## 日常操作

在 GitHub Actions 打开工作流，点击 **Run workflow**，选择分支 **main** 和需要的操作。[Update archived scoreboard](https://github.com/Sy-SU/Sy-SU.github.io/actions/workflows/board-update.yml)

- **update** 更新封榜快照，同时备份源站已有的加密归档。
- **publish-final** 在 DOMjudge 实际解榜后手动发布最终成绩。部署完成后，原榜单地址直接显示最终成绩，原封榜快照仍可通过 `/board/?version=frozen` 查看。

操作会自动保存数据、构建官网与榜单、部署 Pages。只有仓库写入者可以触发更新。
浏览器不持有 GitHub Token、DOMjudge 账号或归档密钥。

## 一次性配置

仓库 **Settings → Secrets and variables → Actions** 中添加 Repository secret：
`BOARD_ARCHIVE_KEY`。值须与服务器 `/etc/xcpcio/pages-archive.env` 中的密钥一致。
本机备份在 `/root/workspace/.board-archive-key`，权限 0600，不提交 Git。
工作流通过一个不含比赛数据的加密样本验证密钥；不会在日志中输出密钥或解榜内容。

## 数据位置

- `data/frozen.json`：公开封榜数据。
- `data/final.json`：只有执行 publish-final 后才创建的公开解榜数据。
- `data/manifest.json`：两版数据的哈希、保存时间及发布状态。
- `data/assets/`：横幅等静态图片，随数据提交到仓库，页面不依赖原服务器。
- `archives/final.enc.json`：尚未发布时也可备份到公开仓库的加密归档；不进入 Pages 产物。
- `key-check.json`：不含成绩的密钥校验样本。
- `archives/storage-check.json`：工作流写入测试记录，不含比赛成绩或密钥。

加密归档的密钥不会进入代码、网页或 GitHub 构建产物。持有密钥的人可以解密该归档，
因此应长期备份密钥。解榜版一旦公开，就不能再保证成绩保密，Git 历史中也会保留公开数据。

## 构建与部署

构建使用固定的官方 `@xcpcio/board-app@0.104.1`，下载后校验 SHA-512；
所有 JS、CSS、排名引擎和图片都在 `/board/` 下。本页不用反向代理，也不需要 Pages 后端。

```bash
python -m pip install -r board/requirements.txt
python -m unittest discover -s board/tests -v
python board/scripts/update.py update
npm ci
npm run build
python board/scripts/build.py --output dist/board
```

主页构建继续使用原有 Vite 流程，榜单只写入 `dist/board`。
只把 `dist/` 上传为 Pages 产物；归档密文、服务配置及私有明文不复制进去。
源站退役后，只要已有加密归档和图片，就能用密钥从仓库中的备份发布解榜版。

服务器归档服务为 `xcpcio-pages-archive.service`；私有目录为
`/var/lib/xcpcio-pages-archive/private/`，公开源只提供封榜 JSON 和加密文件。
这个服务只读现有快照，不新增 DOMjudge 轮询，也不修改比赛状态。
