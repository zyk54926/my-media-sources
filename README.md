# Daily Source Hub 1.1 · 电视直播与影视订阅

打包及网络抽检日期为 2026 年 12 月 22 日（北京时间）。网站尚未上传。此包包含静态成品、Python 源码、自动维护工作流和基线数据。仅含索引与配置，不含视频文件、可执行影视插件或账号。

## 三分钟试用

1. 完整解压，双击 **dist/index.html**。网页可在本机查看频道、搜索地区、筛选检测结果、下载分组清单。离线预览中的复制按钮和二维码指向预计部署地址。
2. 电视先在 VLC 或 IPTV 播放器里打开 **dist/tv/sampled.m3u**。要找更多频道，再换成 **dist/live.m3u**。同名多条是不同线路，按序试播。播放器可能把同名项折叠。
3. 影视仓或 FongMi 支持本地导入时选 **dist/videos.json**。如果只支持配置网址，完成 Pages 部署后粘贴网站上的「影视订阅」地址。只支持单仓时试 **dist/video/list-tested.json**。
4. 手机使用已部署的网站时直接复制订阅地址。扫描二维码得到的是文件 URL。电视端可在配置界面输入同一 URL，具体菜单以所用版本为准。

## 文件选择

| 文件（相对于 dist） | 本次收录 | 用途 |
|---|---:|---|
| tv/sampled.m3u | 49 条线路，48 个频道 | 首选。打包时对单个媒体片段至少成功解码一帧 |
| tv/checked.m3u | 88 条线路，77 个频道 | 本次返回 HLS 播放清单，含上面 49 条 |
| live.m3u 或 tv/all.m3u | 262 条线路，166 个频道 | 覆盖优先，包含 174 条本次未确认线路 |
| tv/cctv.m3u | 22 个频道，56 条线路 | 含 CCTV-1 至 17、5+、4K、8K、CGTN 与 CGTN 纪录 |
| tv/satellite.m3u | 37 个频道，94 条线路 | 省级和地区卫视 |
| tv/local.m3u | 107 个频道，112 条线路 | 地方台，按地区标注 |
| videos.json | 3 份远程单仓配置 | 与原订阅相同的 urls 数组，每项含 name、url |
| video/list-tested.json | 6 个站点 | 打包时获取过非空片单的独立单仓快照 |
| video/backup.json | 上次部署的多仓 | 首次构建使用种子配置 |
| video/status.json、data/status.json、data/changes.json | 运行信息 | 仓库状态、频道记录、增减差异 |

各档清单互相重叠，选一份即可。打包时的 49 条是历史抽检记录，后续定时刷新检查 HLS 清单，不会反复下载并解码视频。地区、运营商、IPv4/IPv6、第三方调整及缓存都可能影响实播。片段解码不证明内容与台名一致、持续播放正常或影片能完整播放。参见 CHECKS.md。

## 上传 GitHub Pages

**已有 my-media-sources 仓库先备份。** 用现有仓库部署会让同一路径 videos.json 对外返回本次选定的 3 仓。旧 15 条已留在 reference/videos-original.json，不自动并入。若原站还发布其他文件，需在切换工作流前把需要保留的静态资产放入 web/。构建仅部署 dist，未合并的旧路径不会自动继续发布。建议先用新仓库预览。

### 方式 A · 仅发布静态成品

按预设仓库 zyk54926/my-media-sources 构建。进入 dist 上传里面的文件及子目录到发布根目录。Settings → Pages → Deploy from a branch，选择 main 和 /(root)。这样不含自动更新。若换仓库或域名，需按下方命令指定实际根 URL 重新生成二维码，或用方式 B。网页在检测到域名不符时会暂停展示二维码。

### 方式 B · 自动更新

1. 使用 main 分支。在 Settings → Pages → Source 选择 **GitHub Actions**。仓库须允许 Actions 写入专用的 hub-state 分支和部署 Pages。请勿复用已存放其他内容的同名分支。
2. 把解压后项目文件夹的内容放入仓库根目录，不要套外层文件夹。必须包括 .github/workflows/pages.yml、web、config、seed、reference、incoming、scripts、sourcehub、tests 和 requirements.txt。dist 可省略。建议使用 GitHub Desktop 提交，网页拖放可能漏掉点号开头的文件。如果没有工作流，使用 Add file → Create new file 并按上述路径单独粘贴 YAML。
3. Actions → Source Hub → Run workflow。选 offline 可按本包种子数据发布，选 refresh 会同步网络资源。提交 main 默认触发 refresh。若页面尚未启用导致首次部署失败，启用后手动重跑即可。
4. 等待 Actions 成功，到 Settings → Pages 查看实际网站。在首页复制链接测试。GitHub 默认的项目站点域名由工作流自动计算。使用自定义域名时，需将工作流里的 BASE 改为实际 HTTPS 根地址，保留末尾斜杠。
5. 待至少两次成功部署后，可选 rollback 恢复上一版。它会暂停定时运行，下一次推送 main 或手动正常构建会恢复。回滚恢复发布文件及当时记录，不改变 main 的源文件，也无法令第三方上游退回历史内容。先修正出错的配置，再恢复更新。

参考 https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages

## 日常添加

只在 incoming 目录放自己审查过、可以公开共享的内容。工作流不会运行输入里的脚本。未知格式和外部依赖可能会被拒绝。不要将私有密钥、Cookie、临时授权 URL 或个人数据放入公开仓库。即使最终没有发布，仓库及 hub-state 分支的历史记录仍可能公开。

- incoming/tv/ 支持常见 M3U、频道名和地址用半角逗号分隔的 TXT、分组行及每行一个播放网址。单个 HLS 媒体清单请登记原始 URL。
- incoming/video/ 支持 urls 多仓或不含执行扩展的 sites 单仓。自动接受的单仓限 HTTP XML/JSON（type 0/1）。本地单仓会被发布为独立配置，联网单仓按 URL 引用。不要把原清单盲目投入生产，先审查每项。
- incoming/books/ 接收 Legado 单个书源对象或书源数组，要求搜索、详情、目录和正文规则齐全。冲突或脚本类条目跳过并报告。初始 bookSource.json 为空。
- incoming/gkd/ 仅放一份已审查的完整订阅。支持 JSON5，发布为其兼容子集 JSON。更新时保持 id 并增加 version。初始无规则，不生成空 GKD 订阅。不会测试自动点击行为。
- incoming/auto/ 按内容尝试识别。复杂内容请分模块放置。

网络源编辑 incoming/urls.json。以下仅示范字段，替换网址并将 enabled 改成 true 后再使用。

```json
[
  {"category":"tv","name":"地区直播","url":"https://example.org/tv.m3u","enabled":false},
  {"category":"video","name":"单仓","url":"https://example.org/config.json","enabled":false},
  {"category":"video","name":"展开多仓","url":"https://example.org/depot.json","expand":true,"enabled":false}
]
```

## 自动检查及处理

- config/policy.json 控制检测。定时器在 .github/workflows/pages.yml 中，计划北京时间 11:23 和 23:23 运行，实际执行时间可能延迟。电视默认每轮探测最久未检查的 64 条地址。影视每轮检查远程配置文件及基础字段，不执行插件，也不逐片测试搜索和播放。日常同步以已登记的来源为限。
- timeoutSeconds 为单次请求超时，retry 为同一轮附加重试次数。每次完整检测只计一个周期。正常策略下，连续 3 个失败周期进入隔离，连续 2 个成功周期可恢复。pinned 和 disabled 接收完整 URL，后者优先。不要固定未经检查的地址。某一类当轮失败比例超过 30% 时冻结该轮自动隔离。主表为空或较上一版减少超过 30% 会阻止部署。3 个仓少 1 个会触发此保护，请确认变更后再调整 maxDrop。
- 订阅按来源重新生成，自动隔离与上游主动删条目是两种不同的情况。来源变更可能使线路退出列表。影视配置若新增危险依赖会被拦截或停止构建。无法由静态检查保证未来远程地址不会变化。
- 网站的更新与检测面板反映成功构建时的数据。失败任务未部署，因此要在 GitHub Actions 查看报错。未部署状态的计数不会写入 hub-state。首次部署前没有可回滚的前一版。
- 可关闭 syncFeeds，保留已缓存的电视列表。更改 seed/tv.json 后如已有历史状态，优先使用状态分支里的同步记录，额外频道建议直接用 incoming/tv/。

## 本地构建（可选，Python 3.12）

在完整工程根目录运行以下命令。无需开发环境也能直接使用 dist。

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python scripts/build.py --base https://zyk54926.github.io/my-media-sources/
python scripts/verify.py
```

在线刷新使用 python scripts/build.py --refresh 。本地如需持久化计数，在 verify 成功后执行 python scripts/remember.py。保存两版后可用 python scripts/build.py --rollback，再次运行 verify 检查恢复结果。不要上传 .runtime.json、.state 或缓存目录。
