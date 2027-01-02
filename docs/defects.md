# 缺陷登记（Defects）

> 规则：**发现了就登记，不藏**。已修的写清处理方式与验证方式；未修的写清影响与计划。
> B 端发现的缺陷也追加到这里（追加在表尾，编号递增）。

## 已修复

| 编号 | 现象 | 影响 | 处理 | 验证 |
| --- | --- | --- | --- | --- |
| D-01 | 请求参数校验失败时返回 FastAPI 默认 `{"detail":[...]}` | 破坏统一响应体，前端按 `code` 判断会落空 | 增加 `RequestValidationError` 处理器，统一 `code=10001`（HTTP 422） | `test_tutor.py::test_validation_error_uses_unified_body` |
| D-02 | 分块器合并段落时重新拼接文本，块区间与原文错位 1 字符 | 引用定位点不准（依据可回溯受损） | `chunker@1.1.0` 改为按原文精确切片，区间保证 `原文[char_start:char_end] == 块文本` | `test_chunker.py` 三个用例 |
| D-03 | 本地旧库缺新列，上传直接 500（`OperationalError`） | 改了 ORM 就起不来 | 启动时 `ensure_columns()` 自动补列；生产走 Alembic | 实测：上传→共享→越权→软删→恢复全通 |
| D-04 | `alembic.ini` 里写中文注释，alembic 读取直接崩 | 迁移命令跑不起来 | `alembic.ini` 保持纯 ASCII（alembic 用系统 locale 读） | `alembic upgrade head` 跑通 |
| D-05 | 难度配比在小题数下过刚（要 1 道基础题、题库只有提高题 → 整卷失败） | 组卷不可用 | 改为"尽量满足"：某难度没题就从其他难度补齐，实际分布如实标注 `difficulty_actual` | `test_exam.py::test_compose_fills_other_difficulty_when_bucket_empty` |
| D-06 | 掌握度样本不足（只有 2 条记录）也照样给数 | 数字不可信 | 样本 < 5 条一律 `mastery=null`，全部不足返 60001 | `test_analytics.py::test_sample_insufficient_returns_60001` |
| D-07 | 演示脚本把 API 前缀拼了两遍，接口全 404 | 脚本不可用 | 修正调用路径 | `seed_demo.py --all` 实跑通过 |
| D-08 | 切题把"一、选择题（每题 3 分）"当成第一题 | 切题结果多一道假题 | 增加大题标题识别（整行是标题词才算） | `test_question_splitter.py::test_split_skips_section_headers` |
| D-09 | 切题后的草稿没有答案也能审过 | 无答案的题会进组卷 | 审题通过前必须补齐答案，否则拒审 | `test_question_splitter.py::test_review_requires_answer` |
| D-10 | 判分时分数/负数写法（如 `-6/2`、`3/4`）容易被题号或分隔符误伤 | 数值题判错 | 数值答案按数值解析，测试集 `obj-016`/`obj-017` 覆盖并复算 | `verify_grading_testset.py` 数值复算 |
| D-11 | 图片批改时模型把 `practice` 写成字符串数组（不是 `{title, hint}` 对象），Pydantic 校验失败 → **整次批改作废**，题目、分数、讲解全丢 | 真实图片批改 100% 失败（`模型输出连续 2 次未通过结构化校验`） | ①提示词升 `grading-image@v2`，把字段类型写死并给示例；②模型侧加形状兜底：`practice` 项收字符串/别名键，`suggestions` 对象压成一句话，整题退化成字符串时只留题干不给分 | `test_image_grading.py` 四个新用例 + 真机重跑：`8.0/14.0`，24.6s 出结果 |
| D-12 | `tests/local/test_voice_adapter.py` 在 Python 3.14 下 2 条用例报 `RuntimeError: Event loop is closed` | 后端全量测试红 2 条 | 模块级 fixture 里的 `httpx.AsyncClient` 跨事件循环复用；改为按用例在当前循环创建并关闭 `AsyncClient` | `py -m pytest -q`：389 passed, 18 skipped |
| D-13 | 前端 `pnpm test` 在本机报 `EPERM` 临时目录写失败并偶发漏收测试文件 | 测试结果不稳定 | 本机沙箱对 `%TEMP%` 的 vitest 缓存写入受限；设 `TMP`/`TEMP` 到项目内目录后全绿 | `TMP=$PWD/.tmp-test TEMP=$PWD/.tmp-test pnpm test`：26 文件 / 132 用例全通过 |
| D-14 | 判分测试集仅 30 客观 + 6 主观 | 判分一致率验证面偏窄（O-04） | 扩充到 100 客观 + 10 主观，覆盖 7 条规则；修正单位与主观样例分值自洽 | `tools/verify_grading_testset.py` 通过；`test_grading.py` 388 条相关断言通过 |
| D-15 | 缺 `GET /assignments` 作业列表接口（O-13） | 前端只能手填作业 ID | 契约 v0.1.17 新增接口，后端返回作业摘要（不含标准答案），前端加作业列表下拉并保留手填兜底 | `test_grading.py::test_list_assignments_filters_by_class_and_hides_answers`、`studentPages.test.tsx` |
| D-16 | `knowledge_mastery` 缓存表只写不读（O-17） | 看板每次实时算 | 契约 v0.1.17 新增 `GET /knowledge/mastery-cache`：缓存新鲜（含无新增事件校验）时直读，缺失/过期自动回算刷新 | `test_knowledge.py::test_mastery_cache_read_is_consistent_and_hits` |

## 未解决（已知缺口）

| 编号 | 现象 | 影响 | 计划 | 归属 |
| --- | --- | --- | --- | --- |
| O-01 | 没有真实大模型与语音服务接口 | AI 质量与语音效果无法验收 | 已用本地参考服务（OpenAI 兼容 + 语音协议）覆盖真实 HTTP 链路；接真厂商只改 `config.yaml` | A |
| O-02 | 认证域未实现，当前用户靠 `X-Student-Id` / `X-Role` 请求头 | 权限判断是临时方案 | 认证落地后只改 `backend/app/core/auth.py` 一处 | 待定（契约 §1 未分主） |
| O-03 | PDF 只做纯文本抽取，没有版面还原 | 扫描件/多栏 PDF 的引用定位不准 | 已改用 pypdf `layout` 模式 + 真实页码；扫描件（OCR）与复杂多栏仍未做 | A |
| O-14 | 主观题降级规则分靠关键词匹配，命中判定偏粗 | 模型不可用时参考分只作参考 | 已标 `degraded=true` 且一律待教师复核；模型可用时走 AI 逐条命中 | A |
| O-15 | 导出件不含配图，docx 里 LaTeX 以源码形式保留（未转 Word 公式） | 打印卷面不规整 | Web 端渲染正常；转 OMML 与图转图片待下一轮 | A |
| O-16 | 知识点体系只覆盖数学（30 个知识点），物理/化学未建 | 理科其它学科暂时用不了知识矩阵 | 数据结构通用，加学科即可扩；前置与归因规则需按学科补 | A |
| O-06 | 试卷 PDF 导出未做（服务器无转换器） | 只能导 docx/md | 需要外部转换器或前端打印 | A |
| O-07 | 限流与配额是**单进程内**的 | 多实例部署时限流失效 | 多实例时换 Redis（限流器接口不变） | A |
| O-18 | `next build` 偶发 `Invariant: no direct app page entry found`（失败路由每次不同） | CI 可能偶发红 | 2027-01-01 本机重跑 `pnpm build` 一次通过（15 条业务路由），暂未复现，继续观察 | A |
| O-09 | 监护人知情同意未留痕 | 未成年人保护红线有一处缺口 | 随认证域一起做 | 待定 |
| O-10 | 敏感字段未加密 | 隐私红线有一处缺口 | 密钥不进库已做到；学生数据加密待评估 | A |
| O-11 | 声音克隆只有**参考服务**（按样本引用生成音色 id，不做真实克隆） | 克隆效果无法验收 | 已选定 **CosyVoice（Fun-CosyVoice 3.0，Apache-2.0）** 并写好适配器 `tools/voice_adapter_cosyvoice.py`（协议映射用桩上游验证过，无需 GPU）+ 部署文档 `deploy/voice-service.md`；**待在 GPU 机器上实测真实音质**；换引擎只换适配器 | A |
| O-12 | 克隆样本与音频文件明文落盘 | 声音是敏感生物特征 | 已有"仅本人可用 + 可删除"；加密存储与保留期待做（与 O-10 一起） | A |
| O-19 | 网盘 PDF 转文本后，数学题里的公式/根号/分式大面积丢失（如“经过点，但不经过原点”“则的长是”），题干不可独立理解 | 数学题暂不能直接用于 AI 解析（物理题文本完整度较好） | **已缓解/仍需 OCR**：`question_audit` 可检出漏公式（全库 1344 处命中）；AI 结构化整理只能规范已有符号、不编造缺失公式；根治需公式 OCR/版面还原（O-03） | A |
| O-20 | 原图按「题号锚点 y 坐标」绑定，多栏/同页多图时会串题：如题目 `4eee4344…` 被绑定 5 张其他题图片 | 解析卡片里“原题配图”可能不是本题的图 | **已改进**：新导入改为同页同栏优先绑定；`GET /questions/audit` 与 selfcheck 标记漏图/多图/未引用图（全库 FIGURE_BINDING 183、MISSING_FIGURE 134）；既有 629 题需重新导入才应用新绑定 | A |

## 复现方式

已修复项都能复跑：`backend\.venv\Scripts\python.exe -m pytest -q`；
契约/DDL/测试集一致性分别跑 `tools/verify_contract.py`、`tools/verify_ddl.py`、`tools/verify_grading_testset.py`。
