[English](README.md) | 简体中文

# G01 系列图风格锁定器（Series-Style-Lock）——科研系列图的可复现素材复用与风格统一

一个纯文本、可复用的 **Agent Skill**，面向 Agentic Science Playground 赛题 **`challenge-c6011c12` / G01「系列图的素材与风格统一」**。它把一组已有或待增补的科研图稿、指定对象、给定素材、参考样式和交付合同，变成同一视觉系统下的系列图：同一种对象在不同图中保持同一种画法、同一语义色、同一字体和连线语法；新增或替换图稿时继续沿用已经确认的素材与样式规则。

本仓库就是 **Skill 包本身**，不预置任何官方答案，也不含二进制图片；实际图稿、可复用配置和 `result.json` 在评测运行时由真实 `/input/case.json` 驱动生成。

## 设计思路

让生图模型逐张重画，风格一致只能靠运气。本 Skill 把**科学内容**、**视觉样式**和**可复用素材**彻底分开：

| 层次 | 运行时产物 | 职责 |
|---|---|---|
| 样式权威 | `work/style_contract.json` | 整组唯一且冻结的调色板、语义角色→颜色、字体栈、字号标尺、线宽、圆角、箭头语法 |
| 素材权威 | `work/asset_registry.json` | 语义对象 → 规范素材 id → 给定文件/新生成文件/内置矢量后备 → 哈希 → 复用该素材的图 |
| 内容 | `work/figures/<figure_id>.figure.json` | 标签、素材 id、语义 role、节点、区室、激活/抑制连接、注释与版面坐标 |
| 实际产物 | `output/figures/<figure_id>.svg` + `.png` | 从**同一场景描述**渲染的可编辑矢量图与位图预览 |
| 复用契约 | 复制到输出的 `style_contract.json`、`asset_registry.json`、`result.json` | 机器可读的样式配置、对象对应关系与如实状态 |

图描述这个**内容 schema 刻意不包含最终颜色或字体**：SVG 与 PNG 两个后端都只从冻结的 Style Contract 解析视觉令牌。这样“风格漂移”在结构上就很难发生，而不是靠提示词里一句“请保持一致”。

## 核心能力

- **只读 intake**：读取 `/input/case.json`、`task.md` 与全部输入文件，生成字段索引、PNG/SVG 尺寸、SHA-256 清单，并把真实 `output_contract` **逐字**写入人类/模型可读的工作简报。
- **冻结 Style Contract**：内置干净的 pub-clean 默认档，支持语义实体角色（`metabolite`、`enzyme`、`ion`、`hormone` 等）及证据溯源字段；可生成 Style Card 和给生图模型复用的统一 prompt suffix。
- **规范 Asset Registry**：登记给定素材并校验哈希；相对 work 目录保存可移植路径；支持一次生成的新素材、内置后备图标；对未登记引用或被篡改的规范素材直接报错，不静默替换。
- **双输出确定性渲染器**（`scripts/g01_render.py`）：
  - 仅用 Python 标准库生成独立、文字可编辑的 **SVG**；
  - 可选通过 Pillow 从同一场景做超采样抗锯齿的 **PNG**；
  - 光栅字体感知契约：Pillow 后端优先加载冻结契约指定的已安装字族（如 Verdana、Arial、Times New Roman、Georgia、Calibri、微软雅黑、Noto、DejaVu），仅在该字面缺字时按实际字形回退（CJK、上标、符号）；
  - 圆角卡片、胶囊、圆、椭圆、菱形、六边形、纯图标/图片/文字节点、区室面板、注释、自动换行矢量文字；
  - 正交/直线/曲线/显式拐点连线，激活箭头、抑制 T 杠、虚线边、带底色光晕的边标签；
  - 41 个原创两段式内置后备图标，SVG 与 Pillow 共用同一套图元定义；
  - 全新图可用简单网格自动排布，复现既有版面优先显式像素坐标。
- **混合生图协议**：仅当确实缺少的具象素材必须借助生成模型时，按 Style Card 一次只生成一个孤立对象，登记 id 后跨图复用，并在 `generation_ledger.json` 如实记录工具/提示/参考/输出/种子等实际信息；关键科学标签与连接仍留在确定性矢量层。绝不编造未发生的模型调用。
- **独立审计**（`scripts/g01_audit.py`）：检查每个 SVG 的矢量填充/描边是否属于契约调色板闭包、每段文字的字体栈是否属于契约、XML/viewBox/画布尺寸、无脚本/外链/事件属性；验证 PNG 格式/尺寸、素材文件存在与 SHA-256、图 spec 引用全部已登记、`result.json` 的 `case_id` 以及从实际合同检测到的必需字段/文件，并输出机器可读报告。
- **结构性复用**：新增一张图 = 新增一个只引用既有契约/资产 id 的 spec；整组换风格/替换图 = 改一次上游契约或 spec，重渲受影响图并重新审计。

## 使用方法

评测时本包挂载在 `/skills/weekly-skill`，输入为 `/input/case.json`、`/input/task.md`，工作目录 `/app/work`，结果目录 `/app/output`。完整操作规程见 [`SKILL.md`](SKILL.md)。

```bash
export SKILL_DIR=/skills/weekly-skill
mkdir -p /app/work /app/output

# 1. 只读盘点 + 简报（原始 case 文件始终优先）
python3 -B "$SKILL_DIR/scripts/g01.py" intake --input /input --work /app/work

# 2. 初始化；随后按真实案例编辑 style_contract.json，再设 locked=true
python3 -B "$SKILL_DIR/scripts/g01.py" init --input /input --work /app/work

# 3. 每个规范给定素材只登记一次（实际数量/路径按案例）
python3 -B "$SKILL_DIR/scripts/g01.py" register-asset --work /app/work \
  --id atp --file /input/assets/atp.png --kind provided --semantic-object "ATP"

# 4. 阅读 references/FIGURE_SPEC.md 后编写 work/figures/<figure_id>.figure.json
#    可选：生成人读/生图共用 Style Card
python3 -B "$SKILL_DIR/scripts/g01.py" stylecard --work /app/work

# 5. 逐图渲染并实际查看 PNG
python3 -B "$SKILL_DIR/scripts/g01.py" render --work /app/work --input /input \
  --spec /app/work/figures/fig1.figure.json \
  --out-svg /app/output/figures/fig1.svg --out-png /app/output/figures/fig1.png

# 6. 将 style_contract.json、asset_registry.json 复制到合同位置，
#    写真实 /app/output/result.json（模板见 references/OUTPUT_AND_AUDIT.md），然后：
python3 -B "$SKILL_DIR/scripts/g01.py" audit --work /app/work --output /app/output --input /input
```

当工作目录是 `/app/work` 时，`render` 默认把图写到 `/app/output/figures/<figure_id>.svg|.png`；若合同规定其他相对路径，用 `--out-dir` / `--out-svg` / `--out-png` 精确落位。

环境要求：Python 3.10+ 可运行 CLI（本机在 Windows / Python 3.15 验证）；Pillow 可选——纯 SVG、intake、登记、Style Card、审计、包检查均不依赖第三方库，但本地栅格化 PNG 需要 Pillow。

### 本地自测（不使用任何官方数据）

```bash
python -B scripts/selftest.py
python -B scripts/g01.py check-package --dir .
```

回归测试只用 `examples/mini_series/` 下明确标注为作者自编、虚构的教学样例系列：在临时目录渲染两张图；另造一个合成“给定 PNG 素材”，按 SHA-256 登记后在两个节点原样复用并嵌入；生成满足示意合同的 `result.json`；独立审计通过；再做两个负向测试——向 SVG 注入不属于调色板的颜色，以及篡改给定素材字节，确认都会被拒绝。

## 目录说明

```text
.
├── SKILL.md                       # 运行时入口：完整流程、硬规则、失败处置、结束清单
├── SUBMISSION.md                  # 竞赛必交说明：好任务 / 好作品 / 好效果
├── README.md / README.zh-CN.md    # 英文主文档 / 简体中文文档
├── LICENSE                        # MIT
├── .gitignore
├── references/
│   ├── FIGURE_SPEC.md             # 图描述完整 schema、形状、连线、内置图标
│   └── OUTPUT_AND_AUDIT.md        # 输出合同、result.json 写法、审计语义
├── resources/
│   └── default_style_contract.json
├── scripts/
│   ├── g01.py                     # CLI：intake/init/register-asset/stylecard/render/audit/check-package
│   ├── g01_common.py              # JSON、颜色、哈希等公共工具
│   ├── g01_icons.py               # 41 个原创两段式矢量图标定义
│   ├── g01_render.py              # 单一场景描述 → SVG + Pillow PNG
│   ├── g01_audit.py               # 独立确定性审计器
│   └── selftest.py                # 离线回归自测
└── examples/mini_series/          # 虚构示意系列（输入 + 工作模板）
    ├── input/{case.json,task.md}
    └── work/{style_contract.json,asset_registry.json,style_card.md,generation_ledger.json,figures/*.json}
```

运行时的 `intake.json`、`case_brief.md`、`render_manifest.json`、`audit_report.json` 与最终 `output/` 目录在容器内生成，不提交进本仓库。

## 合规与诚实边界

- **纯文本 Skill 提交载荷**：上传平台的文件均为 UTF-8 文本且类型合法（或无扩展名的 `LICENSE`）；无 PNG/JPEG/PDF/Office 二进制、符号链接、缓存或凭证。Git 仓库为卫生另跟踪 `.gitignore`，但它属于版本控制元数据：`check-package` 会跳过，且制作平台干净上传目录时明确排除（部分严格校验器会拒绝 `LICENSE` 之外的无扩展名文件）。`check-package` 强制检查上传载荷文件数 ≤50、单文件 ≤500 KB、总计 ≤2 MB，并扫描常见凭证模式。
- **不编造结果**：本仓库不声称获得任何官方分数。本地验证只针对自编样例；评测时以真实 `/input/case.json` 及其 `output_contract` 为准。
- **如实状态**：`result.json` 只根据实际生成的文件和检查填写；缺失素材、工具不可用或内容不确定须如实报告，不伪造生图调用或通过记录。
- **科学忠实优先**：Skill 不自行发明科学内容，只提供合成器与操作规程；执行 Agent 必须把案例的对象、标签、数量/方向、区室和样式要求准确写入并逐图查看结果。
- **已知边界**：确定性合成器主要面向由图标、给定图片、几何形状、面板、箭头构成的示意/机制/流程/分区类图；高度手绘的插画需要文档中的混合/位图路径和实际可用的生图工具；外部 SVG 素材要在本地 PNG 中栅格化需要 SVG 栅格器（如 CairoSVG），但 SVG 输出本身已正确内嵌。审计与 `SUBMISSION.md` 对限制如实说明。
