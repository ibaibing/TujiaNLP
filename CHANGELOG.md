# 变更日志

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循
[语义化版本](https://semver.org/lang/zh-CN/)。

## [0.7.1] - 2026-12-19

### 修复

- `normalize_ipa` 先折叠 `ʦ/ʨ` 等符号异体，再处理 `h` 送气，修复 `ʨh/ʦh`
  未被归一为 `tɕʰ/tsʰ`；同时不再把非 1–5 的调值上标噪声（如 `a⁶⁰`）当作声调处理。

## [0.7.0] - 2026-12-19

### 新增

- **统一输入/输出规范化层 `tujia_nlp.normalize`**：
  - `normalize_ipa()`：送气 `ph/th/kh/tsh/tɕh/tʂh` → `pʰ/tʰ/kʰ/tsʰ/tɕʰ/tʂʰ`、
    声调数字转上标/ASCII、拆分声母合并、符号异体（`ʦ/ʨ/ȵ` 等）折叠；
    默认保持声调与点位，不跨方言改写调值。
  - `detect_input_type()` / `prepare_input()`：识别 IPA / Ye / 中文 / 混合输入，
    返回规范文本、候选与改动记录；Ye 走 `ye.to_ipa`；中文谐音通过可选
    `homophone_map` 给出候选，不强行单解。
  - `NormalizedInput` 结果对象透传 `point` / `dialect`，并可 `to_dict()`。
- 新增 `tests/test_normalize.py`，覆盖送气归一、调值保留、方言校验、Ye 转换、
  混合输入与中文谐音候选。

## [0.6.0] - 2026-12-16

### 新增

- **共享词库层 `tujia_nlp.lexicon`**（原分散在 tujia-asr 与 tujia-llm 的词库逻辑上移，三个模型共用）：
  - `LexiconIndex` / `read_entries` / `is_southern_entry`：按 `w` 去重、shape/tone 索引；
    标注为南部的词条，非四调音节进入 `extra_shapes`（只按形状匹配、不进调候选），
    默认北部词表行为不变。
  - `tujia_nlp.lexicon.query`：`LexiconLookup`、`Entry`、`strip_tones`、
    `gloss_senses`、`query_senses`——中/土查词、释义归一与音节库存校验。
  - `tujia_nlp.lexicon.bizic`：bizic `dictionary.json.gz` 的只读投影
    （北部推断调系并归一到四调；南部保留原调；未标明/南北混合跳过；按来源数去重）。

### 变更

- `tujia_nlp.lexicon` 由单模块改为子包（`__init__.py` / `index.py` / `query.py` /
  `bizic.py`）；原有 `pack_*` 与包内数据路径不变。
- 顶层导出 `LexiconIndex`、`LexiconLookup`、`Entry`、`read_entries`、
  `is_southern_entry`、`strip_tones`、`gloss_senses`、`query_senses`。

## [0.5.0] - 2026-12-15

### 新增

- **方言调系 `tujia_nlp.dialects`**：收录 Zhou (2020) 的 `north`/`ts`/`fx`/`xr`/`xl`/`cb`/`cj`
  调系，提供 `ToneSystem`、`available_tone_systems()`、`inventory()`、
  `from_pack()`、`to_canonical()`；`tones.normalize/to_canonical/inventory`
  与 `ye.to_ipa/to_ye` 接受 `dialect` 参数，不传时行为与 0.4.0 相同。
- `syllable.parse_ipa_word()` 按音节解析带调 IPA，保留鼻化等音段区别并区分缺调和未知调值；
  新增 `dialect` 参数，按指定方言的调值集合校验。

### 修复

- `tones.normalize()` 不再让四调之外的调值（如 `²⁴`）从上标路径静默通过；
  默认路径恢复四调校验，方言调值需显式传 `dialect`。

## [0.4.0] - 2026-11-15

### 新增

- **词表包随包分发 `tujia_nlp.lexicon`**：`data/packs/*` 打进 wheel
  （此前只在 sdist 与源码树里），并新增 `pack_entries()` /
  `pack_lexicon_path()` / `pack_manifest()` / `pack_dir()`，供下游直接读取。
- `pack_entries(variety="north")` 可按方言过滤：北部 1,149 条、南部 471 条，
  供只用北部数据的识别器取默认词表。

### 变更

- `package-data` 增加 `data/packs/*/*`，安装后即可离线使用 `tujia-open-core`。

## [0.3.0] - 2026-11-12

### 新增

- **音节表模块 `tujia_nlp.inventory`**：封闭音节表（0.6.3，1,347 行）的读取、
  归一与查询；支持 `TUJIA_SYLLABARY` 覆盖内置快照。
- **语料音系模块 `tujia_nlp.corpus`**：Ye 声母/韵母表与声调标记的正反向映射，
  供 ASR/TTS/翻译前端共用。
- **数据层 `data/`**：
  - `data/inventory/`：`syllables-0.6.2.tsv`、`syllables-0.6.3.tsv`、`manifest.json`；
  - `data/packs/tujia-open-core/`：1,620 条可再分发的核心词形（346 概念），
    `tujia.pack/v1` 格式，CC-BY-4.0；
  - `data/schema/`：音节表与包索引契约；
  - `data/manifest.example.json`。
- **数据工具 `tools/lexicon/`**：`validate.py`（契约校验）、`package.py`（打
  `.tjpack`）、`build_open_core.py`（重建核心词表）。
- **文档**：`docs/lexicon.md`（数据层说明）、README 的 “Lexicon data” 与
  “开放核心词表” 章节、`Attribution` 署名段。

### 变更

- `__init__.py` 版本号升至 `0.3.0`，导出 `corpus` 与 `inventory`。
- `ye.py` 补全 IPA↔Ye 的边界处理与声调规则。
- `MANIFEST.in` 增加 `recursive-include data *`，sdist 携带数据层。
- `DATASET_LICENSE.md` 明确：原始语料不分发；`data/inventory/` 与
  `data/packs/tujia-open-core/` 按 CC-BY-4.0 分发并须署名。
- 中英 README 的许可段改为三分：代码 MIT / 原始语料不分发 / 本项目数据 CC-BY-4.0。

### 移除

- `dataset/raw_zenodo/`：原始语料副本、取数脚本与校验和。数据获取方式保留在
  README 的 Zenodo DOI 与引用格式中。

### 修复

- 音节表导出统一使用 LF 行尾。此前 csv 默认 `\r\n` 导致 `manifest.json` 的
  sha256 与实际文件长期不一致，`validate.py` 反复报错。
- 清理指向已合并数据仓库的死引用（含两个 schema 的 `$id`）。

### 验证

- `python3 tools/lexicon/validate.py data/inventory`：OK，1,347 音节，
  sha256 `d02e78ea…`。
- `pytest`：79 passed。
- 构建产物：`tujia_nlp-0.3.0-py3-none-any.whl`（36 KB）、
  `tujia_nlp-0.3.0.tar.gz`（96 KB）。词典与音节表都不单独发包，随 sdist 分发。
- 脱敏：本地路径、私有库名、页码、未授权字样均为 0；sdist 45 个文件复扫无命中。

### 兼容性

- `tujia-asr` 的 `postprocess` 依赖 `tujia_nlp.inventory`（0.3.0 新增），
  其依赖下限应从 `tujia-nlp>=0.2.0` 调整为 `>=0.3.0`。

## [0.2.0] - 2026-11-09

### 新增

- `tujia_nlp` 正字法包：IPA↔Ye、声调记法、音素归一。
- 词典条目与包清单的 JSON Schema。
- Zenodo 数据集的引用与获取说明。

### 说明

- 本版不含音节表与数据包；数据层自 0.3.0 起随源码树分发。
