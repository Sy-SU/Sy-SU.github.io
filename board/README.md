# XCPCIO 静态历史榜单

地址：<https://sy-su.github.io/board/>。

正式数据仅在 **2026-12-12 18:30 之后且源站确认比赛结束** 才能发布。
此前只显示准备页，不将本地测试或正式比赛数据放进 Pages。

页面显示最近手动发布的榜单。比赛结束后，仍封榜的快照继续显示 `FROZEN`。
GitHub 托管的 runner 直接读取 `https://oj.codetraining.cn/api/v4/contests/dj-1`。每次手动更新保存当前封榜快照。DOMjudge 实际解榜后，工作流保留仓库内最后一份封榜快照，并用 AES-256-GCM 加密保存完整成绩。
若最初接入时已经解榜，则封榜版会按原封榜时间还原，并在元数据中标为 reconstructed。

GitHub Pages 独立于 ECS。原域名的实时外榜和 CDS 由 ECS 提供。

## 日常操作

在 GitHub Actions 打开工作流，点击 **Run workflow**，选择分支 **main** 和需要的操作。[Update archived scoreboard](https://github.com/Sy-SU/Sy-SU.github.io/actions/workflows/board-update.yml)

- **update** 更新封榜快照，并在 DOMjudge 解榜后备份加密成绩。
- **publish-final** 在 DOMjudge 实际解榜后手动发布最终成绩。部署完成后，原榜单地址直接显示最终成绩，原封榜快照仍可通过 `/board/?version=frozen` 查看。

操作会自动保存数据、构建官网与榜单、部署 Pages。只有仓库写入者可以触发更新。
浏览器不持有 GitHub Token、DOMjudge 账号或归档密钥。

## 一次性配置

在仓库 **Settings → Secrets and variables → Actions** 中设置三个 Repository secrets。

- `DOMJUDGE_USERNAME` 和 `DOMJUDGE_PASSWORD` 使用正式比赛的只读 API 账号。该账号需能读取比赛状态、队伍、题目、提交和判题结果。
- `BOARD_ARCHIVE_KEY` 使用原有归档密钥。释放 ECS 前在自己的密码管理器中保存密钥和 OJ 只读凭据。

修改直连接口代码或归档 workflow 后，GitHub 会试读 DOMjudge 来验证配置。只有手动运行才会提交比赛数据。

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
