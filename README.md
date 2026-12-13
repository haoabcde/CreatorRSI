# CreatorRSI

**让 AI 也复盘自己的建议。**

上次，AI 建议你把成片效果放到前两秒。你照做了，划走的人少了，看完的人也少了。下一条还要这么剪吗？

CreatorRSI 是给创作者用的开源 AI 助手，支持 Codex 和 Claude Code。它把过去的作品、这次做的改动和发布后的反馈放在一起，帮你选下一条拍什么，找出值得回看的片段，再检查上一次的建议是否还值得用。

[看一份完整复盘](examples/loop/review.md) · [用自己的播放记录](docs/video-review.md) · [收藏镜头和教程](skills/creator-rsi/SKILL.md) · [原有创作流程](SKILL.md)

## 一条建议的前后

下面是五条**虚构视频**中的一次试验。拍摄前约好，先放布光前后对比，目标是让 2 秒跳出率至少降低 5 个百分点，同时完播率最多下降 3 个百分点。

| 发布后 72 小时 | 此前两条同类视频的中位数 | 这次 | 判断 |
| --- | ---: | ---: | --- |
| 2 秒跳出率 | 48% | 39% | 少了 9 个百分点，达到目标 |
| 完播率 | 28% | 21% | 少了 7 个百分点，超出可接受范围 |

**下一条继续拍布光，先暂停照搬这个开头。** 下一期可以回答观众的问题「怎么保留桌面上的光斑？」剪之前，先回看上一期揭晓效果后的演示，检查是否重复。只有汇总数字时，还无法确定观众在哪一秒离开，或哪次剪辑造成了变化。

如果目标换成涨粉，同一批样本会推荐声音处理。这个方向每千次播放新增关注的中位数是 5 人，桌面布光是 3 人。

这就是项目名里 **RSI（Recursive Self-Improvement，递归自我改进）** 的含义。每轮复盘既检查作品，也检查 AI 上轮给的建议。改变的是下一轮能用的判断依据，模型权重保持不变。

## 一分钟试跑

只需 Python 3.9 或更高版本。下面的命令在本地读取示例，直接输出 Markdown，无需登录平台、安装依赖或配置模型密钥。

```sh
git clone https://github.com/haoabcde/CreatorRSI.git
cd CreatorRSI
python3 skills/creator-rsi/review.py examples/loop/videos.csv --plans examples/loop/plans.json
```

把目标换成每千次播放带来的新增关注，看看推荐有什么变化。

```sh
python3 skills/creator-rsi/review.py examples/loop/videos.csv --plans examples/loop/plans.json --goal 每千播放新增关注
```

用自己的数据时，参考 [CSV 样例](examples/loop/videos.csv) 和[字段说明](docs/video-review.md)。以前发过的视频也能直接分析。没有事先记录的建议就省略 `--plans`。

## 在 Codex 或 Claude Code 里用

在仓库里打开对话，让 Agent 先读 [CreatorRSI 技能](skills/creator-rsi/SKILL.md)。可以直接这样说。

> 这是我最近十条视频的后台导出。目标是涨粉。下条最值得拍什么？给我两条以前发过的视频作依据。

> 对照成片和留存曲线，找一处最值得重剪的地方。写清时间码、那一刻发生了什么、下次怎么验证。

> 我喜欢这个视频第 8 秒字幕被路人挡住的效果。帮我拆做法，找能跟着练的中文教程，放进风格库。

> 上次你让我先放结果。我照做了。看看这次的数据，告诉我这条建议还该不该留。

脚本负责分组、计算和核对结果。Agent 结合你提供的素材、文稿、评论和参考片给出创作建议。看不到成片或留存曲线时，它应标明还缺什么证据。

## 先把喜欢的镜头存下来

只有一句描述也能开始。每种做法对应一份 Markdown 笔记，可以慢慢补上参考原帖、关键帧、教程、练习和试做结果。

```sh
python3 skills/creator-rsi/styles.py save wall-text '被行人挡住的字幕' --note '第 8 秒，字像贴在墙上' --tags 字幕 遮挡 跟踪
python3 skills/creator-rsi/styles.py find 遮挡
```

保存时可用 `--source` 附上参考链接，用 `--tutorial` 附上教程。打开本地的 `.creator-rsi/styles/index.html` 就能搜索和筛选。手动改过笔记后，运行 `python3 skills/creator-rsi/styles.py build` 刷新。资料默认保存在运行命令的目录。这个仓库已忽略 `.creator-rsi/`。在其他项目中使用时，记得把这行也加进对应的 `.gitignore`。

## 原来的功能还在

CreatorRSI 由原仓库 `cheat-content-hub` 更名而来，基于 [XBuilderLAB/cheat-on-content](https://github.com/XBuilderLAB/cheat-on-content) 扩展。原有的短视频、公众号和小红书图文流程继续可用。旧项目可以沿用自己的目录、`.cheat-state.json` 和 `cheat-*` 命令。

| 想做的事 | 入口 |
| --- | --- |
| 从真实经历或热点整理选题 | [cheat-seed](skills/cheat-seed/SKILL.md) · [cheat-trends](skills/cheat-trends/SKILL.md) |
| 从候选池选稿，或看历史视频适合延续什么方向 | [cheat-recommend](skills/cheat-recommend/SKILL.md) · [creator-rsi](skills/creator-rsi/SKILL.md) |
| 发布前评分、独立预测，发布后核对 | [cheat-score](skills/cheat-score/SKILL.md) · [cheat-predict](skills/cheat-predict/SKILL.md) · [cheat-retro](skills/cheat-retro/SKILL.md) |
| 用历史样本检验评分规则的变化 | [cheat-bump](skills/cheat-bump/SKILL.md) |

需要跨项目调用时，可用 `bash install.sh --all` 为 Claude Code 和 Codex 建立用户级技能链接。也可单选 `--claude` 或 `--codex`。在单独的内容目录里说「初始化」，再开始完整的发布与预测流程。卸载用 `bash uninstall.sh --all`。只试跑上面的两个脚本可跳过安装和初始化。

## 接下来做什么

- 让已授权的[平台适配器](adapters/perf-data/)把新数据直接送到同一份复盘里，减少手动整理 CSV 的工作。
- 把逐秒留存与对应版本的镜头、字幕和声音对齐，点进报告就能回看片段。
- 追踪同一条建议在不同作品上的结果，让反复失败的建议退出推荐，并能查看调整原因。

当前分析从用户提供的本地记录开始，按平台、账号和观察窗口拆开。没有默认后台任务，也不会自动登录或发布。示例中的判断只适用于这批虚构数据。

[MIT 许可](LICENSE)
