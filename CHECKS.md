# 网络来源及验证范围 · 2026-12-22

电视清单来自四份公开索引。实际请求地址同 config/policy.json。对同一频道合并线路，最多保留三条，移除重复地址、明显带认证参数的链接及禁用项。归类依据是来源的标签和名称，未逐台核实节目内容。本次打包前再次获取了 4 份电视清单、3 份入选单仓及原多仓，均与采集时内容一致。网络响应可能由缓存提供，无法保证每个上游均在今天更新。

- https://github.com/liao-zc/iptv-live
- https://github.com/zilong7728/Collect-IPTV （拉取的 best_sorted.m3u8 标记生成于 2026-12-22 12:54:31 CST）
- https://github.com/iptv-org/iptv/blob/master/streams/cn.m3u
- https://github.com/BurningC4/Chinese-IPTV

| 分类 | 频道 | 线路 | 取得 HLS 清单 | 片段解码成功 |
|---|---:|---:|---:|---:|
| 央视及 CGTN | 22 | 56 | 25 | 4 |
| 卫视 | 37 | 94 | 11 | 7 |
| 地方 | 107 | 112 | 52 | 38 |
| 合计 | 166 | 262 | 88 | 49 |

抽检在单一云端网络执行。读取 HLS 清单和可取得的媒体片段，使用 ffprobe 确认视频流、FFmpeg 解码并取得一帧。每条线路的编解码类型及分辨率在 dist/data/status.json 的 tv 数据中。未取得片段不判定为永久失效。49 条对应 48 个频道，含 CCTV-9、CCTV-13、浙江卫视等。只保留 URL 和检查记录，不打包媒体内容。

## 影视仓

入选 https://github.com/hebijunge/tvbox-config 的 FongMi 目录下 video-recommended.json、video-1080p.json、video-720p.json。三个分组出自同一上游，非独立容灾节点。名称里的清晰度来自上游分组，未测量实际片源分辨率。

每仓 4 个站点，合计 12 个条目。按 API 地址去掉末尾斜杠后合并为 10 个接口。以原始地址和必要时附加的 ac=list 查询目录，6 个不同接口返回非空列表。响应清单在 reference/vod-checks.json，按原始 URL 记录，因此有一对路径尾斜杠变体。单仓快照在 reference/vod-1.json 至 vod-3.json，去重精选在 dist/video/list-tested.json。主多仓使用第三方原始地址，部署后远程内容可能变化。

原始 15 条来自 https://zyk54926.github.io/my-media-sources/videos.json 。原件在 reference/videos-original.json。另检查 https://github.com/larry-biu/tvbox-config 的多仓入口以及 https://github.com/Lightconer/tvbox-ysc-config 的部分配置。原有 15 条与另选 7 条的复核结果在 reference/review.json。因扩展依赖、请求未取得有效配置或结构不符，未直接进入主多仓。原始配置和候选链接仅用于对照，不建议未经审查直接导入。

## 验证边界

本机测试覆盖配置解析、列表与二维码文件检查、桌面及手机宽度预览、离线模拟发布、错误输入拦截和回滚。未在真实 GitHub 仓库部署，未在中国各省网络、电视盒子或 Android 客户端做端到端播放验证。默认的定时任务不执行视频解码。第三方公开链接并不代表已获转播、分发或商用许可，公开发布前请逐项核对，仅保留你有权使用和分享的资源。
