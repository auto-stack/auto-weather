# 主题采纳合同（theme-adoption）

> 来源：auto-os/PLAN-057（2026-11-04 work 候选 T-02）。宿主主合同：
> auto-os `docs/specs/shell/host-theme-policy-and-delivery.md`；
> 本批登记页：auto-os `docs/specs/apps/product-theme-batch-057.md`。

## 消费形态

- **固定快照**：`vendor/themes` = UI 管理渠道发布的官方主题包快照
  （`themes` 0.2.0，内容 digest
  `9fa07742dc68aa5377ae06cb2d966386002063f184c515b6c5dddf8a6bef838e`，
  per-file sha256 与源包校验同律）。快照不可二次编辑、非第二权威源；
  升级 = UI 发新快照替换 + 本仓重验。
- **pac 声明**：`dep themes { path: "vendor/themes" }`；`theme` 键保持
  缺省 = **follow 宿主**（宿主策略完整快照 > 本 design 默认 > legacy 回退）。
  本仓 pac 原本即无显式 theme 键（r8 起跟随注释），无退役项。
- **源内导入**：`use themes.themes: Auto`——缺此行包主题不入收集链，
  design/follow 候选按 C-11 未注册整帧拒绝（031 合同）。
- **design 默认**：dark_mode 位派生（默认 true=暗色，与原"不写死 theme"
  的 458 契约独立默认一致）；`dark_mode` 模型位语义沿 458 机制（family
  链激活时由已提交策略派生 mode 驱动，被拒候选的 legacy 翻转不得污染）；
  应用内 ToggleTheme/SetTheme/SetAccent 翻转链原样（变量名勿改契约）。

## 豁免与不变量

- 品牌 accent（indigo）为 App 命名空间固定值豁免；store
  `dark_mode`/`accent_color` 业务语义原样。
- 内容域豁免：天气数据/城市列表/预报内容不随主题被重染；AQI 级别色
  （emerald/amber 固定类）为语义着色豁免。
- 原完整适用业务门在采纳前后保持：`tests/vm_smoke.py`（T1-T16 真实 VM
  数据链）结果见批次页回填；vue 轨生成准入 receipt digest 实录
  （`gen/front/vue/.theme-inputs.json`）。

## 验证与测试设施（os-057 冻结工具链：auto.exe 8d1944dd5f66bc6d + auto-ui-tool da5ea1569500c232）

- `tests/vm_smoke.py` harness 适配（PLAN-057 T-02，检查不变量未动）：
  ①路径布局守卫——`_REPO_CLONE` 原式 `parents[2]` 只在 `.wt/lang-NNN`
  组树布局成立，独立 clone 越界 IndexError，加 try/except 回退；②
  `pick_free_port` 外置钉定优先——本机 9247..94xx 大段系统保留区间
  （bind 10013），`AUTOUI_MCP_PORT` 显式给钉直接采用（缺省行为不变）。
- 运行 env：`AUTO_LANG_ROOT`/`AUTO_WEB_ROOT`=主检出（links 冲突规避）、
  `AUTO_BIN`=os-057 组树 auto.exe、`AUTO_UI_TOOL_BIN`=组树工具。
