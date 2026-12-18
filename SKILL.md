---
name: weekly-skill
description: "科研系列图的素材复用与风格统一（G01）。当 /input/case.json 与 task.md 要求为一组科研插图统一对象画法、图标、配色、字体，增补或替换其中图稿，并交付可编辑 SVG、PNG 预览、可复用的素材对应关系/样式配置和 result.json 时使用。Locks one Style Contract plus one canonical Asset Registry, renders every figure through a deterministic two-tone vector composer with supplied-asset reuse, then independently audits palette, typography, files and output contract."
---

# G01｜系列图的素材与风格统一：一份契约、一套资产、整组一致

本 Skill 把「已有/待增补的科研图稿 + 指定对象 + 可用素材 + 参考风格 + 输出合同」转换为**同一视觉系统的系列图**。核心不是每张图各自写一段提示词，而是把**内容**与**样式**分开：

- **Style Contract**（`work/style_contract.json`）：整组图唯一的配色、字体、线宽、圆角、箭头、图标语汇。只定义一次，所有图共用。
- **Asset Registry**（`work/asset_registry.json`）：指定对象 → 规范素材 id → 文件/哈希/来源 → 出现在哪些图。同类对象只有一个规范 id；新增/替换图复用已有 id，不重画近似替代品。
- **Figure Specs**（`work/figures/<figure_id>.figure.json`）：每张图只写科学内容与版面：节点文字、素材 id、语义角色、连接、分组、注释。
- **实际产物**：由确定性的 `scripts/g01.py` 从上述三者同时生成**可编辑 SVG + 同场景 PNG**；不是只有建议或提示词。脚本还可选用生图/改图工具，但只用于产出新的、孤立的规范素材，再把该素材登记复用。

**最高优先级**：实际 `/input/case.json`、`/input/task.md`、其中的 `output_contract` 及运行环境 > 本说明和模板。任何示例、默认色、默认 1600×1000 画布、文件路径，只要与真实案例冲突，一律改到符合真实案例。

---

## 1. 开始前：30 秒认路

运行环境约定：输入 `/input/case.json`（及同目录素材/参考图）和 `/input/task.md`；工作目录 `/app/work`；结果目录 `/app/output`；Skill 挂载在 `/skills/weekly-skill`。先确定技能目录：

```bash
export SKILL_DIR=/skills/weekly-skill
[ -f "$SKILL_DIR/scripts/g01.py" ] || export SKILL_DIR=/app/submission
mkdir -p /app/work /app/output
PYTHONDONTWRITEBYTECODE=1 python3 -B "$SKILL_DIR/scripts/g01.py" intake --input /input --work /app/work
```

然后**完整读取** `/app/work/case_brief.md`，并回看原始 `/input/case.json` 的关键段（brief 是索引，不替代原文）。在脑中/工作笔记里先回答：

1. `case_id` 是什么？案例要求交付**哪些图**（锚点/已有图、待替换图、新增图）？每张图的 `figure_id`/输出文件名是什么？
2. `output_contract` 逐字要求哪些输出文件、目录、格式、尺寸、`result.json` 哪些字段及类型？
3. 每张图指定了哪些对象、各多少个（节点数、计量数、箭头数、亚基/通路组分）？哪些对象必须用给定素材？素材文件在哪、哪些图共享同一对象？
4. 明确给出的样式规则是什么（背景、画布、调色板、字体、线型、图标风格、方向/布局须保留）？参考图/锚点图是哪一个？有没有“替换时沿用已确认样式”的规则？
5. 哪些科学内容必须原样保留（文字标签、单位、上下标、分区、方向、顺序、激活/抑制语义）？哪些是待新增内容？

若输入目录结构/契约字段与这里不同，以真实字段为准。不要因本项目叫 G01 就假设官方 `case.json` 的 schema 与自测样例相同；**从真实文件提取事实**。

---

## 2. 五条硬规则（先于任何美观考虑）

1. **内容忠实**：不发明、删改、合并、换序科学对象或标签；不把抑制箭头画成激活箭头；不改变节点数/计量数、膜方向、通路上下游或区室归属。原文若是 “ATP↑” “Ca²⁺” “GLUT4” 就保留其语义与写法。无法确定的细节写入局限/`uncertainty`，不静默编造。
2. **给定素材必须用**：案例指定/提供的对象素材是该对象的唯一像素来源；用 `register-asset` 登记并按 id 引用，保留原字节（PNG/JPG 等以原样嵌入；不改色、不重绘）。内置图标只是未指定对象的后备，**绝不替代指定素材**。素材缺失就报告缺口、记录到结果，可按规则使用明确标注的后备并说明限制。
3. **样式只从契约来**：所有图共用同一个 `locked=true` 的 `style_contract.json`；不在单张图上临时换字体/调色板。新图/替换图沿用已确认的 `contract_id`、角色语义和已登记资产；需要改进时改契约并**重渲整组**。
4. **必须真的生成文件**：每张交付图有实际存在的 SVG+PNG（若合同要求其他格式，按合同补）；最终图在 `/app/output` 而非仅停留在 `/app/work`。只写 SVG 没生成 PNG、只有计划没有图，都不能算成功。
5. **如实报告**：`result.json` 的 `case_id`、路径、状态、检查结果必须对应实际文件。工具不可用、素材缺失、内容不确定、只完成部分图时明确说明；不伪造生图调用、基准分数或未做的验证。

---

## 3. 标准流程（按顺序，每步有可核查产物）

### Step 1｜认路完成：初始化工作区

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B "$SKILL_DIR/scripts/g01.py" init --input /input --work /app/work
```

产生默认契约（`locked:false`）、空资产登记表、`work/figures/`、`work/generated/`、`work/generation_ledger.json`。若已有本地编辑，`init` 默认保留，不覆盖你的工作。

### Step 2｜填并冻结 Style Contract（先定规则，后画图）

打开 `/app/work/style_contract.json`，按证据优先级确定令牌：

**明确规则/参考锚点图 > 指定素材自身的视觉语言 > 本 Skill 默认值**。在 `provenance.basis`、`provenance.reference_figures`、`provenance.explicit_case_rules` 写清来源与实际依据（不是形式）。若案例给出锚点图，先提取它的主色、字体气质、线宽/圆角/图形语法；若只说“用统一风格”，默认就是一套干净的 pub-clean 无衬线扁平风。

必须逐项确认/修改：

- `contract_id`：本系列唯一版本名（如 `g01-<case_id>-v1`）；`case_id`：真实输入 id；`locked`：填完校核后改为 `true`。锁定后才允许最终渲染/审计通过。
- `canvas`：整组统一的宽高（默认 `1600×1000` px）、背景令牌、外边距。若案例规定输出尺寸或参考图比例不同，改这里一次，全组一致。
- `colors`：调色板十六进制。默认给出背景/表面/墨色/文字/弱化文字/线色/8 个语义色。案例有明确色值就替换成准确值；有参考图就取其主要实色，不要把抗锯齿像素混出的杂色当主色。
- `roles`（可选但推荐）：把**对象语义类别**绑定到颜色，如 `"metabolite":{"base":"accent"}`、`"enzyme":{"base":"secondary"}`、`"ion":{"base":"cyan"}`、`"hormone":{"base":"signal"}`、`"vesicle":{"base":"rose"}`。同一类对象在每张图都用同一 role；role 还可显式给 `fill`/`stroke`/`text`。若案例按具体对象指定颜色，为那个对象/角色建映射，不要每张图临时覆盖。
- `typography`：`sans`/`serif`/`mono` 字体栈与 `default`；`size` 类型标尺及 `line_height`/`weights`。案例指定字体族就放在对应栈首位并设 `default`；中文/特殊符号保留 CJK 回退链。整组标题、节点主标签、副标签、边标签、注释只从这套栈取。
- `stroke`：`thin/default/emphasis/connector/icon` 线宽与 `linecap/linejoin`（默认圆头圆角）。
- `shape`：卡片/面板圆角、chip 圆角、节点内边距、图标最大容器、浅色底 tint 等。
- `edges`：连线宽、默认线色、箭头尺寸/半宽、抑制 T 杠半宽、虚线 `dash`、标签字号、曲率。

原则：颜色有角色、角色有意义；宁可少而统一，不要多而漂移。案例明确要求保留原图某颜色/字体时，把该准确值放入契约（如替换对应 palette token），而不是口头声称统一。完成后设 `"locked": true` 并保存。生成人读/生图用 Style Card：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B "$SKILL_DIR/scripts/g01.py" stylecard --work /app/work
```

产出 `work/style_card.md`（令牌摘要 + 统一负面约束 + 给生图模型用的同一段 prompt suffix）。后续所有图/新素材都遵守它；若改了契约重新生成 card。

### Step 3｜建立规范 Asset Registry（对象—素材—图 的对应）

先把 `/input`（由 `intake.json` 的 `files`/`image_or_document_files`）里的图片/图标与 `case.json` 的对象说明逐个对照，列出映射草稿再登记。每确定一个**规范素材**运行一次（路径替换为真实文件）：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B "$SKILL_DIR/scripts/g01.py" register-asset \
  --work /app/work --id atp --file /input/assets/atp.png --kind provided \
  --semantic-object "ATP" --aliases "adenosine triphosphate" \
  --figures fig1,fig2 --usage "energy carrier node in both figures"
```

规则：

- `--id` 用稳定、语义清晰的小写 slug（如 `glut2_transporter`、`insulin`、`mitochondrion`）。**一个语义对象只有一个规范 id**；案例若给 asset 文件名/编号，以案例编号优先并写清 `semantic_object`、`aliases`。
- `file` 建议相对 `work/` 保存为可移植路径（工具自动计算），同时记录 `sha256` 与字节数。提供素材是只读事实，不要改其内容。渲染和审计都会校验哈希。
- `--kind` 区分 `provided`（给定）、`generated`（生图新产）、`derived`（从参考图合法裁切/提取）、`builtin`（无给定素材时的内置矢量后备）、`logo` 等；`--source`/`--notes`/`--origin-ref` 记录真实来源。
- `--figures` 写实际应出现/已复用的图 id；`--aliases` 写同义名称。语义映射最终来自事实与实际 spec 的引用，不能登记了却不用、或用了指定素材又另造替代。
- 若同一对象在不同原图中画法不一：选案例指定/锚点图的画法为规范，其他图统一引用该规范 id；在笔记或 `usage/notes` 记录哪些原图变体被收敛到它（不把变体当多个对象计数）。
- 若某指定对象没有提供素材：不要谎称有文件。先看内置图标是否有科学上足够准确的同义图形，可用 `register-asset --id <id> --builtin-icon <name> --kind fallback-icon --source builtin_icon ...` 明确登记为后备；没有合适图标时再走 Step 4 的生图新素材路径，并在 `result.json.limitations` 注明原素材缺失。

### Step 4｜只对“确实没有的小对象”使用生图工具产素材（可选混合路径）

**默认首选矢量/内置图标的确定性合成**，因为它能精确保证文字、拓扑、配色、字体一致。只有在某指定对象未被提供、内置图标又明显不能表达其形态（例如特定蛋白复合物/细胞器/器件的手绘图）且运行环境确有生图工具时，才生成**孤立素材**，不要把整张科学图的文字和连线交给模型自由发挥：

1. 读 `work/style_card.md` 的 palette、icon grammar 与 prompt suffix。
2. 如案例提供参考图/规范素材，把它作为风格参考一起传入；提示明确：只画一个对象、纯白或透明背景、居中留白、无文字/标签/水印，沿用同一平涂/两段式线艺与角色主色，不复制参考图构图。
3. 同系列所有新素材使用**同一段 suffix 与同一参考集**；每个对象只生成一次，选出最佳者存到 `/app/work/generated/<asset_id>.png`，然后 `register-asset --id <asset_id> --file /app/work/generated/<asset_id>.png --kind generated --source "<实际工具/模型名>" ...`。
4. 在 `/app/work/generation_ledger.json` 的 `entries` 追加真实记录：`asset_id`、`tool`、`model`（若可见）、`prompt`、`style_contract_id`、`style_refs`、`output`、`seed`/`attempt`（若工具暴露），不存在的字段留空并注明。**绝不编造未发生的调用。**
5. 此后所有图（含后续新增/替换图）只用这个登记 id，不再为同一对象重复生图。若生图不可用，优先在规范内用节点/面板/几何形状与已有素材组合表达；无法覆盖时如实记录缺失，不伪造。

对于“原图是复杂手绘插画、必须保留其艺术形态”的案例，可把上述思路扩展为：仅在确有图像编辑工具时，以原图为结构锁、以锚点风格为参考生成**整图位图**；随后仍必须满足输出合同（可用 `g01.py` 的 `image` 节点把该位图作为完整底图嵌入 SVG，再在矢量层叠加/保留可编辑标签），并把工具、参考图、种子写入 ledger。任何情况下都不得声称矢量图是手画的；输出实际是什么就报告什么。

### Step 5｜为每张交付图写 Figure Spec（内容 authored，样式 inherited）

先完整读 `references/FIGURE_SPEC.md`（字段/几何单位/全部形状与路由规则）。在 `/app/work/figures/<figure_id>.figure.json` 逐图编写。

- **逐图对账清单**：从原始说明/参考图提取：标题、所有节点（对象名、副标签、数量/计量）、每个节点的语义 role 与素材 id、所有连接（from/to、激活→箭头或抑制→T 杠、方向、标签）、分区/区室/阶段（panels）、需要保留的布局方向/相对位置、必要的图例/注释/单位/上标。写进 spec 后反向逐项核对输入；不要多画未给出的机制，也不要少画指定对象。
- **锚点图/已有图**：先忠实复现其科学内容与布局方向（必要时按案例要求统一到新样式）。其已确认的 role 语义/资产 id 成为全系列规范。
- **待替换/新增图**：只新增一个 `figure_id.figure.json`；继续引用同一契约与既有资产 id。若新图引入新对象，先在注册表登记一次，再在图中引用；不要另起配色、字体或重定义已确认对象画法。
- **坐标**：显式 `x/y/w/h` 像素最可控。留足标题/面板 chip/边标签空间；卡片宽扁用横向图标+文字，方形用纵向图标+文字；节点用 `role`（而不是硬编码 fill）保持全组一致。复杂区室用 `panels` 打底，再放节点；需要不同层级用 `z`。`icon`/`image` 用于无卡片背景的图形；`text` 用于纯文字注释。
- **连接**：默认 `kind:"arrow"` 表示激活/流向，`kind:"inhibition"` 表示抑制（T 杠），`kind:"none"` 只表示无方向关联；`route:"orthogonal"` 肘形、`"straight"` 直连、`"curved"` 弧线。若两条边会在同一节点同一点进出，改其中一条路由/位置，避免箭头叠在一起。短间隙少放边标签；长标签加 `label_at` 调位。
- **元数据**：`figure_id` 必须与合同要求的文件名 stem 一致；`series_role` 写 `anchor`/`new`/`replacement` 或案例实际角色；`source_refs` 指向实际输入字段/文件；`description` 说明内容。不要伪造不存在的来源。

可复制 `examples/mini_series/work/figures/*.figure.json` 作结构参考——它们只是自编示意，不可把其科学内容套到真实案例。

### Step 6｜逐图渲染并真正看图

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B "$SKILL_DIR/scripts/g01.py" render \
  --work /app/work --input /input \
  --spec /app/work/figures/fig1.figure.json \
  --out-svg /app/output/figures/fig1.svg --out-png /app/output/figures/fig1.png
```

不指定 `--out-*` 时默认写入 `work` 上一级的 `output/figures/<figure_id>.svg/.png`（容器里即 `/app/output/figures/`）；若 `output_contract` 要求别的位置/名字，用 `--out-dir` / `--out-svg` / `--out-png` 精确落位，并把实际路径写进 `result.json` 与必要的 manifest。`render` 把实际结果记到 `work/render_manifest.json`。

- SVG 只需 Python 标准库；PNG 需要 Pillow（一般环境可用）。若 `png_status` 不是 `ok` 或报告 `raster_placeholders`，先解决：安装/使用可用渲染器、把仅 SVG 的外部素材转成 PNG、或按合同要求的其他预览路径；不要把带占位符的 PNG 当成功交付。
- 每次打开实际 PNG 检查：文字是否被截断/溢出、图标是否清楚、箭头/T 杠是否可见且方向正确、标签是否压线、面板是否包住正确对象、角色颜色是否一致、整体是否专业清晰。没有视觉工具时至少用 XML/尺寸/审计与文本清单逐项核对，并如实说明检查方式。
- 发现版面/科学错误：改 `*.figure.json`（或统一改契约后重渲**全部**图），不要只改某张成品 SVG/PNG 的像素来绕过系统。若同一处错误已在两张图出现，修契约/模板而非逐图打补丁。
- 在 64 次请求/900 秒预算内：读输入→登记→写 specs→渲染→审计通常只需少量工具调用；不要对每张图反复试探生图。先小图验证再批量渲染。SVG 可作中间检查，最终必须按合同产出 PNG 等全部格式。

### Step 7｜封装可复用配置并写 `result.json`

1. 把 `work/style_contract.json`、`work/asset_registry.json`（可选 `work/style_card.md`）复制到 `/app/output` 或 `output_contract` 指定的位置。若合同要求其他配置文件名/结构，以合同为准并保留机器可读内容；必要时在其旁提供指向副本或在 result 中引用。
2. 在 `/app/output/result.json` 写**真实**结果：至少包含 `case_id` 和实际 `output_contract` 的每个字段/必需文件；推荐结构、类型注意与通用模板见 `references/OUTPUT_AND_AUDIT.md`。逐图列出实际 SVG/PNG 相对路径、角色/状态、节点/边数、`style_contract_id`；列出实际资产映射或指向 registry；`summary` 只写已做事实；任何缺失/不确定/工具限制写进对应字段（如 `limitations`/`uncertainty`，名称以合同为准）。

### Step 8｜独立审计，修到 PASS，再结束

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B "$SKILL_DIR/scripts/g01.py" audit \
  --work /app/work --output /app/output --input /input --report /app/work/audit_report.json
```

检查退出码 0 与 `audit_report.json.ok=true`；逐条读 `checks`/`figures`/`contract.raw`。失败则按错误修契约/spec/输出并重渲受影响的图，再次 audit，直到无 error（warning 尽量消除）。`audit` 检查：契约已冻结且合法、登记素材哈希、spec 引用全部已登记、SVG XML/尺寸、矢量颜色都在调色板闭包、字体都在契约字体栈、文本存在、无脚本/外链、PNG 真实可解且尺寸正确、`result.json` 的 `case_id` 与检测到的必需字段/文件。它**不**评判科学正确性或美观，所以最后再按下面清单人工核对原始输入。

---

## 4. 极简图描述速查（完整版读 `references/FIGURE_SPEC.md`）

```json
{"schema":"g01.figure_spec.v1","figure_id":"fig1","title":"可选标题",
 "panels":[{"x":70,"y":118,"w":1460,"h":162,"label":"区室名","role":"compartment"}],
 "nodes":[{"id":"n1","x":130,"y":180,"w":280,"h":90,"label":"主标签","sublabel":"副标签","asset":"规范id","role":"metabolite"}],
 "edges":[{"from":"n1","to":"n2","kind":"arrow","route":"orthogonal","label":"可选"}],
 "annotations":[{"text":"图例/注释","x":110,"y":858,"size":22,"color":"muted"}]}
```

- 节点形状：`card/rounded`（默认，圆角卡片，自动左图右文或上图下文）、`rect`、`pill`、`circle`、`ellipse`、`diamond`、`hexagon`、`icon`（无卡片底）、`image`（素材铺满）、`text`（纯文本）。`role` 用契约颜色角色；`asset` 必为已登记 id；`icon` 仅未指定对象后备。
- 边：`kind`=`arrow`/`inhibition`/`none`/`both`；`route`=`orthogonal`/`straight`/`curved` 或 `via:[[x,y],...]`；可带 `label`、`role/color`、`width`、`dashed`、`label_at`。
- 面板：区室/分组浅色圆角底+左上角 chip；`role` 选色、`dash` 可虚线。注释：`align`/`weight`/`max_width`/`box` 可选。
- 无显式坐标时可给顶层 `"layout":{"mode":"grid","cols":3,"x":120,"y":220,"w":320,"h":120,"gap_x":70,"gap_y":90}`，但复现已有布局优先显式像素。
- 内置后备图标（统一两段式矢量，SVG/PNG 同源）：`cell, nucleus, mitochondria, dna, rna, protein, antibody, bacterium, virus, neuron, brain, heart, lung, liver, kidney, flask, test_tube, petri_dish, syringe, pill, drop, molecule, atom, leaf, membrane, receptor, ion_channel, sun, bolt, gear, network, document, database, chart, check, warning, lightbulb, shield, target, thermometer, clock` 及常见别名（`mitochondrion`/`bacteria` 等）。**再次强调：指定对象有给定素材时必须用给定素材；内置只作后备。**

---

## 5. 常见失败与处置

| 现象 | 处置 |
|---|---|
| `intake` 找不到 `output_contract` 或字段很怪 | 读原始 `case.json`/`task.md`；把合同原文保存在 brief 中；`result.json` 按真实字段构造并保留通用字段；不要假设自测 schema 是官方 schema。 |
| 节点缺坐标报错 | 给每节点显式 `x/y/w/h` 或加 `layout`；复现图绝不要依赖随机摆放。 |
| `references unregistered asset` | 该素材未登记或 id 拼错：`register-asset` 登记指定对象，或把 node 的 `asset` 改成正确规范 id；绝不能改回 `icon` 悄悄绕过指定素材。 |
| `failed sha256 check` / 素材文件变化 | 恢复原始给定文件，或对确实不同的合法新素材用新 id 重新登记；不要删除 registry 的哈希字段来绕过。 |
| `off-palette vector colours` / `off-contract font` | 不要改审计或成品。把颜色改为契约 token/role（必要时更新契约并重渲全组），字体只用 `typography` 中的栈。 |
| PNG missing / `png_status` unavailable / placeholders | 先修复 Pillow 可用性/运行时转换；外部 SVG 素材转成 PNG 后删除旧登记或作为新 id 登记（记录 derived 来源）；重新渲染并核对。Pillow 完全不可用时至少 SVG 已生成，但 PNG 仍缺失须如实标 `partial`，不得伪造。 |
| 标签溢出/重叠/箭头挤在一起 | 调整节点宽高/位置、字体大小（遵守合同标尺）、边 `route`/`via`/`label_at`；整组同步的调整改契约。渲染后亲眼看 PNG。 |
| 素材太复杂，矢量卡片表达不了 | 保留必需科学对象与关系：可用 `image`/`icon` 节点嵌入给定素材，或用同一生图流程产出孤立新素材；必要时诚实说明局限。宁可结构化近似但准确标注，也不要把整图丢给模型产生错字/错连。 |
| `result.json` 审计报缺必需字段/文件 | 读 `audit_report.json.result.contract.raw` 与真实 `output_contract`，补齐结果字段并把声明文件真正生成在合同路径；不要只改结果字符串而文件不存在。 |

---

## 6. 结束前核对（全部打勾才回复完成）

- [ ] 实际读过 `task.md` 与 `case.json`；每张要求交付的图有唯一 `figure_id` 与有效 spec，未漏图/漏对象/漏关键连通关系。
- [ ] `style_contract.json` `locked=true`、`case_id` 正确、证据来源写实；全组同一 contract，没有单图样式漂移。
- [ ] 所有指定/复用素材已登记、原字节保留；同类对象同规范 id；没有用内置图标替代指定素材；登记映射与各图实际引用一致。
- [ ] `audit` 最终退出 0，无 error；`result.json`/配置已复制到真实输出路径，`case_id` 与合同字段齐全、状态诚实。
- [ ] 已实际查看或逐项核对最终 PNG/SVG：科学文字无截断、箭头/T 杠方向正确、所有对象可见、整组看起来像同一套图。
- [ ] 未把 API key、token、账号密码或本地绝对敏感路径写入交付包/结果；未伪造指标、官方分数或未执行的生图/检查。
- [ ] 最后向用户汇报：生成了哪些文件/图、`contract_id`、登记的规范资产及复用关系、audit 结果、任何真实限制或未决项。若仅部分完成，直接说明完成到哪一步和缺什么，不夸大。
