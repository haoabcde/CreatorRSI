---
name: cheat-on-content
description: CreatorRSI 创作工作流，支持视频、公众号和小红书。历史播放数据分析、下一条选题、验证剪辑建议、收藏镜头和教程可直接使用。原有评分、盲预测、发布登记和复盘沿用 cheat-* 技能。
argument-hint: "[draft-path] [--format video|article|xhs]"
allowed-tools: Bash(*), Read, Write, Edit, Grep, Glob, Skill, mcp__llm-chat__chat
---

# CreatorRSI

先区分两种任务。

- 根据已发布视频的数据选题、分析成片、核对上次的建议，或收藏和学习视频风格，直接使用 [creator-rsi](skills/creator-rsi/SKILL.md)。无需初始化，不要求已有预测，不写校准池。
- 要做正式的发布前评分、盲预测、发布登记和校准时，按下文的 `cheat-*` 流程执行。旧版入口名 `cheat-on-content` 继续兼容。

## Codex compatibility

Codex 没有 Claude Code 的 slash-command harness。安装到 Codex 后，按自然语言触发同一套路由即可：

- `初始化 cheat-on-content` → 读取并执行 `skills/cheat-init/SKILL.md`
- `打分这篇 scripts/foo.md` → 读取并执行 `skills/cheat-score/SKILL.md`
- `启动预测 scripts/foo.md` → 读取并执行 `skills/cheat-predict/SKILL.md`
- `拍了 ...` / `已发布 ...` / `复盘 ...` / `升级 rubric` / `状态` → 分别读取对应 `skills/cheat-*/SKILL.md`

执行时遵循本文件的三条原则和路由表；不要依赖 `/cheat-*` 命令是否存在。Claude Code 专用 hook（`.claude/settings.json`）仍只在 Claude Code 里自动触发；Codex 中需要用户主动说 `状态` 查看 buffer、待复盘和候选池。

---

## 三条不可妥协原则

任何一条被违反，整个校准循环退化为"凭直觉的自我安慰"。如果用户要求打破其中任何一条，**拒绝执行并说明原因**。

1. **盲预测（Blind prediction）**：预测必须在看到任何实际数据**之前**写完。一旦写完，`## 预测` 段是 immutable——只能往 `## 复盘` 段追加。完整规范：[shared-references/blind-prediction-protocol.md](shared-references/blind-prediction-protocol.md)。**hooks/prediction-immutability.sh 在 harness 层强制执行**。

2. **升级 = 全量重打（Bump = full re-score）**：rubric 升级时，校准池所有有实绩数据的样本必须用新公式重打分；新排序与实际表现排序若在 ≥4/5 样本上不一致，升级被拒；升级必须经跨模型独立审核。完整规范：[shared-references/bump-validation-protocol.md](shared-references/bump-validation-protocol.md)。

3. **rubric 是工作台，不是博物馆**：被新数据推翻或被吸收为正式维度的观察，**删掉**。绝不留"我曾经以为 X，但其实..."的考古层。git history 才是档案。完整规范：[shared-references/observation-lifecycle.md](shared-references/observation-lifecycle.md)。

---

## 格式类型

本系统在原有视频基础上，扩展支持三种内容格式：

| 格式 | 标识 | 产物目录 | rubric |
|---|---|---|---|
| 视频 | `video` | `videos/` | `starter-rubrics/opinion-video*.md` |
| 公众号长文 | `article` | `articles/` | `starter-rubrics/wechat-article*.md` |
| 小红书图文 | `xhs` | `xhs/` | `starter-rubrics/xhs-post*.md` |

**格式指定方式**：
1. 命令参数：`打分这篇 scripts/xxx.md --format=xhs`
2. 默认格式：`.cheat-state.json` 的 `default_format` 字段
3. `/cheat-init` 时选择

**硬性格式门槛**：除 `/cheat-init` 和 `creator-rsi` 外，所有动作在读取 rubric、写 state、创建产物目录或选择 adapter 前，必须先解析出唯一 `format`。

解析顺序：显式 `--format` → prediction header 的 `Format` → 输入路径前缀（`videos/` / `articles/` / `xhs/`）→ `.cheat-state.json.default_format` → legacy `content_form` 推断。仍无法唯一确定时，必须询问用户，禁止默认乱选 `video` / `article` / `xhs`。

选定格式后，状态读写统一走 `formats.<format>`；legacy flat state 只作为老项目兼容 fallback，不作为新写入位置。

---

## 路由表（触发词 → 子 skill）

> **格式感知**：以下路由中，cheat-score / cheat-predict / cheat-retro / cheat-bump 会根据格式自动选择对应 rubric。cheat-shoot 仅对 video 格式有效。

| 用户说 | 调用 | 前置条件 |
|---|---|---|
| "根据播放数据推荐下一条" / "复盘旧片" / "查上次建议" / "收藏风格、找教程" | `creator-rsi` | 不要求频道状态或事前预测 |
| "初始化" / "init" / "首次使用" | `/cheat-init` | 无（这是入口） |
| "找对标" / "学这个账号" / "拆这几个对标视频" / "learn from" / "导入对标账号" | `/cheat-learn-from` | 已 init；cold-start 强烈建议；后续可随时 --append / --replace |
| "找选题" / "我不知道拍什么" / "seed" / "找前 5 个选题" | `/cheat-seed` | 已 init（cold-start 用户专用一次性种子动作） |
| "打分这篇 [path]" / "score this [path]" | `/cheat-score` | rubric_notes.md 存在 |
| "启动预测" / "start prediction" / "给这稿子打分并预测" | `/cheat-predict` | 已 init + 有最终稿 |
| "拍了 X" / "shot it" / "录完了" | `/cheat-shoot` | 对应预测已写（buffer +1） |
| "已发布" / "I shipped it" / "发布链接是 X" | `/cheat-publish` | 对应预测文件存在（buffer -1） |
| "复盘" / "retro this" / "T+3d 数据来了" | `/cheat-retro` | 对应预测文件存在 + 已过 RETRO_WINDOW_DAYS |
| "构造受众画像" / "更新 persona" / "我的观众是谁" / "build persona" | `/cheat-persona` | 已 init；有复盘评论数据（或 benchmark seed） |
| "升级 rubric" / "bump rubric" / "更新公式" | `/cheat-bump` | 校准池 ≥ MIN_SAMPLES_FOR_BUMP |
| "推荐选题" / "next topic" | `/cheat-recommend` | candidates.md 存在且非空 |
| "抓热点" / "fetch trends" / "今天有什么可做的" | `/cheat-trends`（video）/ **aihot**（article/xhs）| trend-sources adapter 已配置（日常补充候选池） |
| "研究一下" / "深度调研" | 不适用（video）/ 自行调研（可用任意深度研究方式）（article/xhs）| 已 init |
| "写稿" / "帮我写" | 不适用（video）/ 自行写稿 + `shared-references/wechat-editorial-workflow.md`（article）/ `/cheat-seed --format=xhs`（xhs） | 有选题/素材 |
| "找配图" / "visual research" | 不适用（video）/ 自建配图 skill（article/xhs；说 "建配图 skill" 走引导流程）| 有草稿 |
| "状态" / "status" / "看板" | `/cheat-status` | 任意时刻可调 |
| "迁移" / "升级 state" / "schema 版本不对" / "migrate" | `/cheat-migrate` | 已 init；用户 git pull 拉了新版后；SessionStart hook 提示 schema mismatch 后 |

> cheat-shoot 仅对 video 格式有效。对 article/xhs 触发"拍了"时，提示"该格式无需拍摄登记"。

> 拍 vs 发分两个动作：buffer 警戒系统需要明确知道"拍了但没发"vs"已发"两种状态。详见 [shared-references/cadence-protocol.md](shared-references/cadence-protocol.md)。

**State detection**（仅用于需要频道状态的原有流程）：
1. 检查用户当前目录是否有 `.cheat-state.json` → 没有 → 强制路由到 `/cheat-init`
2. 解析 `--format`、prediction header 或 `.cheat-state.json.default_format` → 得到当前格式
3. 读取 `formats.<format>.calibration_samples` → 派生 confidence 等级；不再写 `mode`
4. 再路由到目标 skill

---

## 必须拒绝的请求

下列模式会**直接破坏**三条原则之一，无论用户怎么说，都拒绝执行：

- 「帮我预测一下，但我先告诉你播放量你来反推就行」 → 违反原则 #1。改用 `_redo.md` 路径记为 reconstructed
- 「能不能从 candidates 里直接挑 composite 最高的，不用解释理由」 → 拒绝。永远展示各维度评分和至少一个锚点对比
- 「跳过校准池重打，直接换公式」 → 违反原则 #2
- 「跳过外部模型审核，自己说了算」 → 仅当 `CROSS_MODEL_AUDIT=false` 显式设置且 state file 标记自审时允许
- 「删掉这份预测，我想重写」 → 违反原则 #1。预测是 immutable。如有正当理由重做，写新文件 `_redo.md`，原版必须保留
- 「凭你的感觉给我推荐选题，不用打分」 → 拒绝。本工具不做 gut-feel forecast——那是它诞生**之前**的状态
- 「把 rubric_notes.md 里所有历史观察都留着，加个时间戳分组就行」 → 违反原则 #3。git history 是档案，不是 markdown 文件
- 「能不能把 THRESHOLD 从 4/5 降到 3/5 让这次 bump 过」 → 拒绝。改 THRESHOLD 本身是元层级 bump，单独走流程
- 「cheat-shoot 这篇公众号」 → 拒绝。cheat-shoot 仅用于 video 格式。改用"已发布"
- 「跳过格式选择直接打分」 → 拒绝。必须明确格式才能选择正确 rubric

详细的拒绝场景在每个子 skill 的 `Refusals` 段。

---

## 项目目录结构（用户 repo）

skill 期望用户的项目布局如下。`/cheat-init` 会创建缺失项；**绝不在没确认的情况下覆盖**。

```
<user-content-project>/
├── .creator-rsi/                     # 可选的本地播放记录、建议和风格笔记
├── rubric_notes.md                    # 评分规则的真实来源
├── rubric-memo.md                     # bump / retro 观察证据，blind 硬禁读
├── WORKFLOW.md                        # 5 阶段流程文档（cheat-init 创建）
├── STATUS.md                          # 看板（cheat-status 维护）
├── .cheat-state.json                  # 状态文件，子 skill 共享上下文
├── .cheat-cache/                      # 不入版本控制
│   ├── usage.jsonl                    # 钩子被动记录的使用日志
│   └── trends-history.jsonl           # cheat-trends 的去重缓存
├── .claude/
│   └── settings.json                  # 含 prediction-immutability hook
├── benchmark.md                       # 对标账号信息（cheat-learn-from 维护）
├── audience.md                        # 受众画像（cheat-persona 派生；blind 硬禁读）
├── scripts/                           # 拍前的所有草稿（cheat-seed 写或用户写）
│   └── YYYY-MM-DD_<id>_<short>.md
├── predictions/                       # immutable 预测日志（hook 保护）
│   └── YYYY-MM-DD_<id>_<short>.md     # 与 scripts/ 同 id
├── videos/                            # 拍后才建（cheat-shoot 创建）
│   └── YYYY-MM-DD_<id>_<short>/
│       ├── script.md                  # 用户提供的最终拍摄稿（cheat-shoot 时询问"和 scripts/ 一致吗"）
│       └── report.md                  # T+3d 抓的数据 + 评论（cheat-retro 写）
├── articles/                          # 公众号产物（article 格式）
│   └── YYYY-MM-DD_<id>_<short>/
│       ├── draft.md                   # 长文终稿
│       ├── visual/                    # 自建配图 skill 产出
│       └── report.md                  # T+3d 复盘数据
├── xhs/                               # 小红书产物（xhs 格式）
│   └── YYYY-MM-DD_<id>_<short>/
│       ├── post.md                    # 小红书图文终稿
│       ├── images/                    # 配图
│       └── report.md                  # T+3d 复盘数据
├── samples/                           # 对标账号视频 / 转录（cheat-learn-from 创建）
│   └── <账号名>/<video-id>/{source.mp4 (可选), transcript.md, meta.md}
├── candidates.md                      # 选题池（可选）
└── content.db                         # 可选 SQLite，校准池规模化后启用
```

---

## 文件清单

### 本 skill 包

```
CreatorRSI/
├── SKILL.md                           # 本文件（总协议 + 路由）
├── README.md                          # 项目介绍与快速上手
├── skills/                            # 子 skill 集
│   ├── creator-rsi/SKILL.md           # 视频反馈和风格学习
│   ├── cheat-init/SKILL.md            # ✅ 入口：onboarding 与脚手架
│   ├── cheat-learn-from/SKILL.md      # ✅ 对标账号导入（拆 pattern + 派生 base rubric 信号）
│   ├── cheat-seed/SKILL.md            # ✅ Cold-start 选题启动器（brainstorm + 可选 draft）
│   ├── cheat-score/SKILL.md           # ✅ 单稿打分（不写文件）
│   ├── cheat-predict/SKILL.md         # ✅ 盲预测 + immutable 日志
│   ├── cheat-shoot/SKILL.md           # ✅ 登记拍摄（buffer +1）
│   ├── cheat-publish/SKILL.md         # ✅ 发布元数据登记（buffer -1）
│   ├── cheat-retro/SKILL.md           # ✅ 数据回收 + 复盘
│   ├── cheat-persona/SKILL.md         # ✅ 受众画像派生（从复盘评论聚类）
│   ├── cheat-bump/SKILL.md            # ✅ rubric 升级（含跨模型审）
│   ├── cheat-recommend/SKILL.md       # ✅ 候选池排序推荐（按 buffer 颜色 + 1 稳 + 1 实验）
│   ├── cheat-trends/SKILL.md          # ✅ 热点抓取（日常补充候选池，多 adapter）
│   ├── cheat-status/SKILL.md          # ✅ 状态看板（含 buffer 警戒）
│   ├── cheat-migrate/SKILL.md         # ✅ schema 升级（老用户 git pull 后用）
│   ├── cheat-score-blind/SKILL.md     # ✅ Channel B 隔离打分 sub-agent（仅 Task tool 调用）
│   ├── aihot/SKILL.md                 # ✅ AI HOT 中文 AI 资讯
├── migrations/                        # schema 演进单一来源
│   ├── registry.md                    # ✅ LATEST_SCHEMA + 版本链表
│   └── <from>-to-<to>.md              # ✅ 每步迁移的 WHAT/WHY/HOW/Manual fallback
├── shared-references/                 # 跨 skill 共享协议
│   ├── blind-prediction-protocol.md   # ✅ 原则 #1
│   ├── bump-validation-protocol.md    # ✅ 原则 #2
│   ├── observation-lifecycle.md       # ✅ 原则 #3
│   ├── prediction-anatomy.md          # ✅ 一份合格预测的 7 个组件
│   ├── candidate-schema.md            # ✅ 候选项统一 schema
│   ├── cadence-protocol.md            # ✅ 节奏协议（buffer 警戒 + 选题策略）
│   ├── state-management.md            # ✅ .cheat-state.json 读写约定
│   ├── migration-protocol.md          # ✅ schema 演进哲学 + maintainer checklist
│   └── wechat-editorial-workflow.md   # ✅ 公众号成稿前置流程：参考拆解/封面/配图/复制 HTML
├── starter-rubrics/                   # 各内容形态的先验 rubric
│   ├── opinion-video.md               # ✅ 观点视频（中文，已校准 25+ 样本）
│   ├── opinion-video-zero.md          # ✅ v0 等权占位（cold-start）
│   ├── long-form-essay.md             # ⬜ 公众号 / Substack
│   ├── short-form-text.md             # ⬜ X thread / 微博长文
│   ├── wechat-article.md              # ✅ 公众号长文（v0 未校准，传播驱动）
│   ├── wechat-article-zero.md         # ✅ 公众号 cold-start 版
│   ├── xhs-post.md                    # ✅ 小红书图文（v0 未校准，收藏驱动）
│   └── xhs-post-zero.md              # ✅ 小红书 cold-start 版
├── templates/                         # skill 写进用户 repo 的文件骨架
│   ├── rubric_notes.template.md       # ✅
│   ├── prediction.template.md         # ✅ 统一版（所有阶段，含 confidence header）
│   ├── retro.template.md              # ✅
│   ├── candidates.template.md         # ✅
│   ├── candidates.template.json       # ✅
│   ├── script_patterns.template.md    # ✅ 写作 pattern 沉淀（含 benchmark 借鉴段说明）
│   ├── benchmark.template.md          # ✅ 对标账号 reference
│   ├── audience.template.md           # ✅ 受众画像骨架
│   ├── xhs-post.template.md           # ✅ 小红书标题 / 正文 / 排版骨架
│   ├── gitignore.template             # ✅ 初始化第 0 步安全门槛
│   ├── workflow.template.md           # ✅
│   ├── status.template.md             # ✅
│   └── content.db.schema.sql          # ✅
├── hooks/                             # harness 强制层
│   ├── prediction-immutability.json   # ✅ 阻塞型钩子（拦预测段编辑）
│   ├── prediction-immutability.sh     # ✅ 拦截脚本
│   ├── session-start.json             # ✅ SessionStart 自动报告 hook
│   ├── session-start.sh               # ✅ 状态报告渲染脚本
│   ├── meta-logging.json              # ✅ 被动记录配置
│   ├── log-event.sh                   # ✅ meta-logging 脚本
│   ├── content-guard.json             # ✅ 内容模板 / AI HOT 路由强制层
│   └── content-guard.sh               # ✅ content-guard 拦截脚本
├── tools/                             # 独立 CLI 脚本
│   ├── score-curve.py                 # ⬜ 预测精度收敛曲线
│   ├── diff_pct.py                    # ✅ cheat-shoot 改稿幅度计算
│   ├── diff_pct_test.sh               # ✅ diff_pct smoke test
│   ├── migrate_state.py                # ✅ schema 迁移链执行器（dry-run + 备份 + 原子写）
│   ├── workflow_audit.py              # ✅ 对抗性检查：草稿/预测/发布/复盘断链
│   ├── check_markdown_links.py         # ✅ 包内 Markdown 链接检查（跳过用户产物模板）
│   ├── md-to-sqlite.py                # ⬜ markdown → content.db 升级（批次 3）
│   ├── verify-package.sh              # ✅ 包结构 / 语法 / 安装列表一键验证
│   └── validate-bump.py               # ⬜ 校准池全量重打（批次 3）
├── adapters/                          # 数据源适配
│   ├── perf-data/                     # 复盘数据源（含 douyin-session）
│   ├── candidate-pool/                # 候选池数据源
│   ├── trend-sources/                 # 热点抓取源
│   └── script-extraction/             # 视频/音频转 script（含 whisper for cheat-learn-from）
└── examples/
    ├── reference-implementation/      # 视频分析脱敏快照（待）
    └── script_patterns.example.md     # script_patterns 全填示例（参考用，不复制）
```

✅ = 当前批次（v1 骨架）已完成 / ⬜ = 后续批次

---

## Tone & voice

写面向用户的文案（commit message / 复盘小结等）时，匹配项目的 **直白克制（reflective-irreverent）** voice：

- 直接说出失败：「composite 8.47 但实际只有 16.8w——rubric 高估了 SR」
- **不要**用模糊措辞软化：「这或许可能在某种程度上暗示...」——别这么写
- Cluely 风格的反叛 hook 只在 README 出现——**不要写进** `rubric_notes.md` 或预测日志

---

## 给开发者：扩展本 skill

- 新增内容形态 → 加 `starter-rubrics/<form>.md`
- 新增热点抓取源 → 加 `adapters/trend-sources/<name>.md`，符合 [candidate-schema.md](shared-references/candidate-schema.md) 输出契约
- 修改原则 → 改 `shared-references/<protocol>.md`，所有引用它的 skill 自动跟进
- 修改路由 → 改本文件的"路由表"段
- 子 skill 内部细节 → 直接改对应 `skills/cheat-*/SKILL.md`

完整开发指南见 README.md。
