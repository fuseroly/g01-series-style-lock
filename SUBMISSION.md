# SUBMISSION — G01「系列图的素材与风格统一」

## 好任务：为科研系列图建立可长期复用的素材与风格规则

**面向哪类任务。** 本作品面向论文、研究汇报、基金答辩或教材中常见的「一组相互关联的科研示意图」：它们共享同类对象（如葡萄糖、GLUT2、ATP、K⁺ 通道、胰岛素），包含多个区室/阶段/面板，需要成套交付；现在要统一画法、图标、配色、字体，并且以后新增一张图或替换其中一张时，整套图仍保持同一视觉语言，而不是重新“碰运气”生成。典型的是细胞信号通路、代谢流程、机制图、材料/器件层级、实验流程与分组概念图等由图形节点、素材图标、分区和带方向连接构成的系列图。

**典型输入。** `/input/case.json` 与 `task.md` 给出一组已有/待增补图稿、各图的科学含义与对象清单、指定必须使用的素材及数量、参考图/锚点图或显式样式要求、需要保留的文字/布局方向/节点关系，以及本案例的 `output_contract`。输入可能是矢量、位图、SVG 图标或仅文字化说明；图的数量、对象数量、增补或替换哪张、样式约束均随案例变化。

**期望产出。** 对每个要求交付的图，产出真实存在、可编辑的矢量 `SVG` 与 `PNG` 预览（若合同要求其他格式/命名则遵循合同）；同时产出可继续复用的**素材对应关系**（语义对象→规范素材 id→来源/哈希→用于哪些图）和**样式配置**（一份冻结的 Style Contract）；`/app/output/result.json` 含真实 `case_id` 并满足实际案例 `output_contract` 的必需字段，如实记录状态、路径、证据与限制。配置和结果不是“顺便写的说明”，而是下一次新增/替换图时直接读取执行的权威输入。

**明确不处理的情况。** Skill 不负责发明或猜测科学内容（机制、计量、标签、因果方向必须由输入/源图给出），不做论文写作、数据分析或实验设计；不把“顶刊风格/去 AI 味”当唯一标准，也不以绚丽插画牺牲科学准确与一致性；不训练或微调模型；不保证在完全没有 Pillow、SVG 栅格器或生图工具的限制环境下产出它做不到的位图/艺术效果，遇到时会如实降级报告。确定性矢量合成器面向示意/机制/流程/分区/图标类科研图，不试图替代精细手绘肖像或照片级插画；后者只走文档限定的混合/栅格路径。

**为什么值得做。** 系列图的一致性在生产中非常真实且高频：同类对象在不同图里画法不同、配色漂移、字体不一，增补或替换一张就要手工重调一整套。仅仅给生图模型写“保持风格一致”既不可验证也无法跨次复用。把风格变成**冻结的机器可读令牌**、把素材变成**带哈希和语义映射的规范资产**、把内容从样式中剥离，能让一致性可执行、可检查、可继承；这是比单次生成漂亮图更有复用价值的科研基础设施。

## 好作品：一份冻结契约 + 一个规范素材登记表 + 内容与样式分离的双输出合成器

### 1. 入口与文件分工

- **`SKILL.md`（唯一运行时入口）**：定义最高优先级（真实 `case.json`/`task.md`/`output_contract` 永远高于 Skill 默认值）、五条硬规则（内容忠实、给定素材必用、样式只从契约来、必须生成真实文件、如实报告）、从认路到最终审计的 8 步流程、极简图描述速查、常见失败处置表与结束清单。它不依赖某个固定官方 `case.json` schema：先读真实输入，再用工具与规范工作。
- **`scripts/g01.py`**：零第三方依赖 CLI。
  - `intake`：只读盘点输入文件（路径、类型、大小、SHA-256、位图尺寸/SVG viewBox），解析 `case.json`/`task.md`，输出 `work/intake.json` 与逐字包含真实 `output_contract` 的 `work/case_brief.md`。
  - `init`：生成 `work/style_contract.json`（默认未锁定）、空 `asset_registry.json`、`figures/`、`generated/`、`generation_ledger.json`；已有编辑默认不被覆盖。
  - `register-asset`：以稳定语义 id 登记给定/生成/派生素材或显式内置后备图标，记录相对路径、SHA-256、字节数、`semantic_object`、别名、来源、用于哪些图与备注。
  - `stylecard`：从契约生成人类/执行 Agent/生图模型共用的 Style Card（调色板、角色、字体、线宽、几何、连接语法、复用规则、统一 prompt suffix）。
  - `render`：读一个 Figure Spec + 同一契约 + 登记表，输出 SVG 与 PNG，更新 `render_manifest.json`。
  - `audit`：独立重读契约、登记表、specs、成品与 `result.json`，输出机器/人读报告，有 error 即非零退出。
  - `check-package`：检查平台提交载荷的纯文本类型、UTF-8、≤50 文件、单文件 ≤500 KB、总 ≤2 MB、无符号链接/二进制签名/常见凭证模式及 `SKILL.md` YAML frontmatter。Git 仓库为卫生跟踪的 `.gitignore` 是版本控制元数据，不属于提交载荷：工具会跳过它并给出提示，制作上传目录时排除它（实际提交诊断中，包含该无扩展名文件会被本题严格校验器/Worker 在启动阶段拒绝；去掉后即进入正常评测队列）。
- **`scripts/g01_render.py`**：核心合成器。一个 `Painter` 场景同时驱动 SVG 后端与 Pillow 后端：同样的圆角矩形、椭圆、多边形、折线、文字换行/居中/垂直排布、图标、嵌入素材、连线路径与箭头。内容 schema 不保存最终颜色/字体；`role_paint()` 把语义 role 解析成契约中的基色/浅底/描边/对比文字；所有绘制都走这套解析。支持卡片/矩形/胶囊/圆/椭圆/菱形/六边形/icon/image/text 节点，宽卡片自动左图右文或上图下文；面板/区室带色块与 chip；边支持激活箭头、抑制 T 杠、双向、无方向、正交/直线/二次曲线/显式拐点、虚线、边标签；文字按真实字体度量换行并在空间不足时按统一比例收缩；图标库 SVG/Pillow 同源。SVG 内嵌素材为 data URI，标签保持 `<text>` 可编辑。
- **`scripts/g01_icons.py`**：41 个原创、统一两段式线艺的通用科学图标（细胞、核、线粒体、DNA/RNA、蛋白、抗体、细菌、病毒、神经元、脑、心、肺、肝、肾、烧瓶、试管、培养皿、注射器、胶囊、液滴、分子、原子、叶片、膜、受体、离子通道、太阳、闪电、齿轮、网络、文档、数据库、图表、对勾、警告、灯泡、盾、靶、温度计、时钟），全部由同一组图元构成，仅作未指定对象的后备，绝不顶替给定素材。
- **`scripts/g01_common.py`**：JSON、路径、哈希、时间、颜色解析/混色/对比度、字体栈等工具。
- **`scripts/g01_audit.py`**：独立验证器（详见下）。
- **`resources/default_style_contract.json`**：经过设计的干净默认档（白底、无衬线体系、细线语义色、暖冷区分、圆角卡片），是可编辑起点而非写死输出。
- **`references/FIGURE_SPEC.md`、`references/OUTPUT_AND_AUDIT.md`**：图描述完整字段/几何/路由/图标表，及实际 `output_contract`→`result.json` 写法、审计项、负向测试习惯。让执行 Agent 不必从源码猜接口。
- **`examples/mini_series/`**：明确标注为虚构的作者自测夹具（输入 case/task、锁定后的演示契约、12 项资产登记、2 个 Figure Spec、Style Card、空 ledger），供本地回归和结构参考，不是官方答案，也不在正式评测时被当作结果提交。
- **`scripts/selftest.py`**：离线自测，在临时目录复制样例并执行真实 CLI 子进程，不污染提交包。

### 2. 主要步骤与判断规则

**判断规则总览：** 样式证据优先级为「明确案例规则/锚点参考图 > 给定规范素材的自身视觉语言 > 默认档」；对象颜色用语义 role 而不是每图硬编码；给定对象素材必须按原字节用，缺失才允许明确登记的后备；复现既有布局用显式像素坐标，新图可用网格；能确定性矢量合成就不把整张科学图交给模型；任何必须的修改改上游契约/spec/登记表后全量重渲，不改成品绕过审计。

1. **认路**：`intake` 后完整阅读真实输入，确定 `case_id`、要交付哪些图、指定对象/素材/数量、保留内容与 `output_contract`。不把自编样例 schema 当官方 schema。
2. **冻结样式**：依证据填写默认契约的 `contract_id`、`case_id`、画布、色彩、语义角色、字体栈/标尺、线宽/圆角/边语法，写清 `provenance`，设 `locked:true`；生成 Style Card。
3. **登记素材**：给定文件逐个按语义 id 登记并记哈希/来源/关联图；同一对象不同原图画法收敛为同一规范 id；没有给定素材的指定对象再考虑明确标注的内置后备或一次生图新素材。登记了却没引用、引用了未登记都会被审计抓出。
4. **写内容 specs**：逐图把标题/节点文字与副标签、数量、角色、素材 id、分区、激活/抑制连接、方向、注释/单位/上下标写入 `work/figures/<figure_id>.figure.json`，并保留来源引用；锚点图的角色语义与资产 id 成为后续图必须沿用的规则。
5. **（可选）生图新素材**：仅当确有缺失具象对象且环境有生图工具时，以 Style Card 的统一 suffix/参考集一次生成一个无文字、白/透明底的孤立对象，选优保存、登记为 `generated`、写真实 ledger，之后仅按 id 复用。
6. **渲染与看图**：逐图产出 SVG+PNG；检查文字截断/溢出、箭头/T 杠可见与方向、标签压线、面板归属、角色色一致、科学内容逐项对账；有问题改上游重渲。
7. **写结果**：复制契约/登记表到合同声明位置，按真实 `output_contract` 写 `/app/output/result.json`（含真实 `case_id`、实际文件路径、图/角色/计数、配置与映射引用、如实状态与限制）。
8. **审计收口**：`audit` 退出 0 且无 error，读 `contract.raw` 与 warning，人工核对科学准确/美观，最后汇报真实完成情况。

### 3. 如何调用与复用到新案例

运行时命令序列（完整示例见 `SKILL.md` 与 `README.zh-CN.md`）：

```bash
python3 -B "$SKILL_DIR/scripts/g01.py" intake --input /input --work /app/work
python3 -B "$SKILL_DIR/scripts/g01.py" init --input /input --work /app/work
# 编辑 work/style_contract.json 并 locked=true
python3 -B "$SKILL_DIR/scripts/g01.py" register-asset --work /app/work --id <id> --file <path> --semantic-object "<对象>" ...
python3 -B "$SKILL_DIR/scripts/g01.py" stylecard --work /app/work
python3 -B "$SKILL_DIR/scripts/g01.py" render --work /app/work --input /input --spec /app/work/figures/<id>.figure.json
# 写 result.json、复制配置
python3 -B "$SKILL_DIR/scripts/g01.py" audit --work /app/work --output /app/output --input /input
```

- **新案例**：同一 Skill 换 `/input` 即可；`intake` 不假设固定 schema，契约与 specs 由执行 Agent 按真实输入生成，无需改脚本。
- **系列内新增一张图**：只新增一个 `*.figure.json`；引用同一 `style_contract.json` 和已有资产 id；若出现新对象，在 registry 增一个规范条目后两图共享。无需重写旧图。
- **替换/统一某一张图**：保留契约与 registry，按案例要求新增/更新该图 spec；若要求保留原科学内容/布局方向，则逐项转写并用锚点已确认的 role/素材画法；渲染时仍走同一后端，所以字体/线宽/箭头等自动一致。
- **整套改版**：只改一次契约（例如换主色或字体），`stylecard` 更新，重渲全部图，旧结果与新契约哈希都留在工作记录里可追溯。

### 4. 独立审计如何工作

`g01_audit.py` 不信任渲染器“自报通过”，而是重新解析成品：读冻结契约并校验 schema/hex/`locked`/`case_id`；读 registry 逐文件核对存在与 SHA-256；对每个 `work/figures/*.figure.json` 对应的 SVG 用 XML 解析，检查根尺寸/viewBox 等于契约画布、无 `script`/`foreignObject`/事件属性/外链、每个 `<text>` 显式带字体族且所有字体族都在契约字体栈集合、所有矢量 hex fill/stroke 都在调色板或由调色板浅化/加深得到的闭包里、确有文字元素；PNG 用 Pillow verify 并检查 PNG 格式与宽高；跨图统计字体栈；检查 spec 引用的每个 asset id 已登记；读取真实 `case.json` 与 `result.json`，核对 `case_id`、显式必需字段、声明的输出路径/通配文件，并将原始 `output_contract` 回显进 `work/audit_report.json` 供执行 Agent 对照。它诚实承认对异构合同字段的检测是启发式，因此要求同时人工读回显原文。测试也验证了它能抓住注入的 `#FF00FF` 越界矢量颜色，渲染器会拒绝被改写的给定素材字节。

## 好效果：实际做过的本地验证与仍存在的限制

**验证范围声明。** 截至提交，本题的公开数据资源条目（`case-0101-input` … `case-0104-input`、Wenyon `paper2arm-task-challenge-c6011c12-86d907f2@1`）在本机 Playground CLI 因 `bohr` 无 Vouch 会话无法下载，Playground 的公开 `/api/datasets` 列表中没有该条目、直接按旧 id 查询返回 404。因此**没有拿到官方公开样例，也没有官方测试集/官方分数**。以下全部是在**作者自编、明确标注为虚构的教学样例**上实际运行的本地结果，不冒充官方基准或排行榜成绩。

**实际验证 1：两图系列从同一契约渲染。** 自编 `examples/mini_series` 讲葡萄糖稳态：图 1 为 β 细胞葡萄糖刺激胰岛素分泌（8 节点、7 条边、2 个区室面板、1 条注释），图 2 为新加入同一系列的外周靶细胞胰岛素依赖葡萄糖摄取（8 节点、7 条边、2 面板、1 注释），图 2 复用图 1 已登记的 `glucose`、`insulin` 资产 id 与同一套语义角色，其他对象按同一体系新增一次后引用。`g01.py render` 实际输出两张 1600×1000 PNG 与独立 SVG，图片已人工打开查看：白底、同一无衬线标题体系、角色色（代谢物琥珀、转运体/受体蓝、酶青绿、能量/信号绿/紫、离子青、囊泡玫红）一致；圆角卡片、图标容器、箭头与 T 杠风格一致。第一轮自测实际发现并修正了三处问题：Pillow 字体探测的接口错误、PNG 中 Ca²⁺ 上标加号缺字形（改为按实际字形支持选择回退字体）、抑制 T 杠被节点描边遮住（移出边界）；修正后重新渲染并看图确认。参考图外的 SVG 字族与 PNG 的实际回退字体属正常后端差异，矢量输出保持契约字体名单。

**实际验证 2：给定位图登记、嵌入与复用。** `selftest.py` 在临时目录额外用 Pillow 合成一个带透明通道的“给定素材” PNG，仅登记一次（`provided_gold_hex`，记录 SHA-256、字节数、语义对象、相对路径 `../input/assets/provided_gold_hex.png`）；随后渲染第三张验证图，在该图两个不同节点以同一 id 复用。实际检查：渲染输出 `png_status=ok`、`raster_placeholders=[]`；SVG 内 `data-g01-asset="supplied_gold_hex"` 恰好出现两次且含 `data:image/png;base64,`；PNG 正常显示该素材；registry 哈希等于文件实测 SHA-256。证明「登记一次→多个节点/图原样复用」的闭环可运行，而不只是文字规则。

**实际验证 3：`result.json` 与独立审计。** 对上述临时输出按示意合同写真实 `result.json` 并复制配置，`audit` 读取输出合同后退出 0、`audit_report.json.ok=true`、`error_count=0`；检查了三张图的 SVG XML/调色板/字体栈/PNG 尺寸与登记引用。

**实际验证 4：负向测试。** 在临时副本中把 SVG 第一处 `fill="#FFFFFF"` 改为 `#FF00FF`，`audit` 退出 1 并在报告指出 `off-palette vector colours … #FF00FF`；恢复后重新通过。把已登记给定素材字节追加篡改，`render` 退出 3 并报 `failed sha256 check`；恢复原始字节并重渲后审计重新通过。说明审计与哈希护栏不是装饰。`check-package` 实际验证了最终包 UTF-8 文本类型、数量、大小与凭证扫描（最终结果见仓库本地运行）。

**实际验证 5：独立执行验收（不同字段名 + 真实给定位图 + 自定义字体/配色）。** 在等待远端仓库时，另建一个完全不同的作者自编虚构夹具：光合作用两张系列图，`case.json` 使用与示例不同的字段结构（`figures[].id/status/required_objects/connections`、`style_guide`、嵌套 `output_contract.required_outputs`/`result_required_fields`），显式要求 Verdana 字族、暖白底与自定义 palette，并提供 10 个真实 RGBA PNG 给定素材（部分对象故意不提供素材）。让一个**独立执行子代理只阅读本包的 `SKILL.md` 与它指向的 references/工具**（不告知实现细节、不看制作过程）从 `/input` 类比的只读目录从零实操。实际结果：子代理完成 `intake → init → 修改并冻结契约 → register-asset → 自建 4 个缺失对象的规范图标并登记/写 ledger → 写 2 个 Figure Specs → render → 写合同要求的自定义文件名 style_profile.json/asset_mapping.json/result.json → audit`；两张 1600×1000 SVG+PNG 均实际生成。它登记并原样嵌入全部 10 个给定 PNG，最终 SVG 中给定素材共出现 13 次且每次解码字节与输入原文件相同；ATP/NADPH/叶绿体在两图复用；缺失素材的 photosystem II、ATP synthase、RuBP、3-PGA 由它自己写 Pillow 几何脚本一次性绘制、登记后复用（非生成模型，ledger 如实记录）。该子代理报告的 `g01.py audit` 为 PASS、errors=0/warnings=0，另行复核 46/46 通过；其产物在本地 `verification/independent_case/`（不在提交包内）。这次独立验收还实际发现了一个改进点：原 Pillow 字体选择只按通用候选列表，没有优先加载契约明确指定的 Verdana；我们随后修正 `g01_render.py` 为按契约字族映射真实字体文件、仅缺字时回退，并用子代理留下的同一 specs 重新渲染验证：拉丁文字实际使用 `verdanab.ttf`/`verdana.ttf`，CJK 用微软雅黑回退，PNG 更宽的字形与契约一致，重新渲染成功。此验收证明 Skill 不只对作者自己的样例/操作习惯有效，且文档足以让独立 Agent 完成较复杂的异构案例；它仍是自编虚构样例，不是官方测试分数。

**实际运行方式。** `python -B scripts/selftest.py` 全程在系统临时目录执行、结束后删除临时产物；`verification/` 下的本地演示输出不在提交包/仓库内。无需网络、Token 或官方数据。

**仍会失败/有限制的情况（如实列出）。**

1. **未在官方测试案例上运行**：真实案例的字段、参考图类型、图数、输出合同细节可能比自编样例复杂；本 Skill 通过不假设固定 schema、要求执行 Agent 读真实输入并手写 specs 来适配。若真实 `output_contract` 含复杂嵌套 JSON Schema/自定义字段，`audit` 的自动检测可能只给 warning，执行 Agent 必须照 `contract.raw` 与原文手工保证完整。
2. **科学内容不由工具自动理解**：本 Skill 不会从一张位图自动识别全部节点/边；执行 Agent 必须真正读输入/源图并转写。转写遗漏或误判箭头语义，工具无法替代人工科学对账。
3. **矢量合成器的表达边界**：强在示意/机制/流程/结构/分区/图标图；照片级细胞手绘、复杂解剖写实、连续曲线图/热图等并非其强项。此类需运行时确有图像工具/合适矢量素材走混合路径；缺少工具或合适素材时会受限并如实记录，而不是硬说完成。
4. **材质素材格式**：给定 PNG/JPG/透明 PNG 可在两个后端原样嵌入；外部 **SVG 素材**在 SVG 中作为 data URI 正确嵌入，但 Pillow 不能原生栅格化任意 SVG；若环境有 CairoSVG 会自动用于 PNG 预览，否则 PNG 对应位置显示占位并由审计给 warning/`png_status` 提示，需要运行时转换工具或装 CairoSVG。仅当环境连 Pillow 都没有时本地 PNG 不可生成，SVG 仍会写出但结果只能如实标 partial。
5. **字体与符号**：契约字体栈控制 SVG 矢量文字；PNG 后端优先加载契约指定的已安装字族（独立验收中 Verdana 生效），但运行容器必须真的装有该字体，否则会按通用无衬线/中文回退并在结果中如实说明；对某字体缺少的字符（如 Arial 缺 U+207A），工具按实际字形支持选同风格回退或仍可能缺字。若容器没有任何支持标签字符的字体，需安装字体或改用可用字族并人工看图确认。
6. **生图工具未在本机实际调用**：当前本地环境只有自编样例与 Pillow 矢量/位图合成验证，没有用外部生图模型产出新素材，因此混合生图协议只是明确的操作规范与 ledger 约束，未声称做过模型效果基准。未发生调用不会写入 ledger，也不虚报成功。
7. **自动排布只适合全新简图**：需要保留既有布局方向的复现/替换依赖显式坐标；复现准确度取决于执行 Agent 对源图坐标的估读，不能自动保证像素级还原。
