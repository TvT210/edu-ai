# 验证记录：接入 MiniMax 与 AI 批改（2027-01-01）

> 对应计划：`docs/plan/2027-01-01-接入MiniMax与AI批改.md`
> 接入层不绑厂商：协议 / 地址 / 模型 / 密钥都在 `config.yaml`；密钥只从环境变量读，不进仓库。

---

## 1. 实测结果

| 检查 | 结果 |
| --- | --- |
| MiniMax 国内端点 | `https://api.minimaxi.com/v1` → 200，模型 11 个 |
| 结构化输出 | `response_format=json_schema` **可用**；思考过程在 `reasoning_content`，`content` 干净 |
| AI 批改（正例） | 参考分 **8/8**，四条要点全命中，证据逐字来自作答，**耗时 3.6s，重试 0** |
| AI 批改（反例） | 顶点坐标写错 → **3/8**，顶点与最小值两条要点不命中并扣分 |
| 模型留痕 | `provider=minimax model=MiniMax-M3.1-Flash prompt=grading-subjective@v2 status=success` |
| 后端全量单测 | **233 passed / 5 skipped**（新增"结果要记下 provider 与模型名"一条） |

### 冒烟输出（节选）

```text
[提交] 批改任务 gtask-1aa1da41d7b145da（耗时 3.6s）
总分 8.0 / 8.0；降级=False
主观题 1：参考分 8.0，区间 [6.5, 8.0]，待复核=True
 ✓ 用配方或顶点公式求出顶点坐标 (2, -1)  证据「y = (x-2)^2 - 1，所以顶点是 (2, -1)」 3.0/3.0 · R-SUBJ-01 · 来源 ai
 ✓ 写出对称轴 x = 2                     证据「对称轴是 x = 2」 2.0/2.0 · R-SUBJ-01 · 来源 ai
 ✓ 说明最小值为 -1                      证据「最小值是 -1」 2.0/2.0 · R-SUBJ-01 · 来源 ai
 ✓ 过程书写规范、符号与单位正确          证据「把 y = x^2 - 4x + 3 配方：y = (x-2)^2 - 1」 1.0/1.0 · R-SUBJ-01 · 来源 ai

=== 反例：答错的同一题 ===
参考分 3.0 / 满分 8
 ✗ 用配方或顶点公式求出顶点坐标 (2, -1) —— 得分 0.0/3.0
 ✓ 写出对称轴 x = 2 —— 得分 2.0/2.0 证据「x = -b/(2a) = 2」
 ✗ 说明最小值为 -1 —— 得分 0.0/2.0
 ✓ 过程书写规范、符号与单位正确 —— 得分 1.0/1.0
```

---

## 2. 怎么配的

```yaml
# config.yaml（不入库）
default_provider: minimax
providers:
  - name: minimax                 # 批改这类结构化任务：快、首轮合规
    protocol: openai_compatible
    base_url: https://api.minimaxi.com/v1
    model: MiniMax-M3.1-Flash
    api_key: ${MINIMAX_API_KEY}    # 密钥只从环境变量读
    requires_key: true
  - name: minimax-m4              # 推理更强：出题、资料整理
    model: MiniMax-M4
    api_key: ${MINIMAX_API_KEY}
    requires_key: true
```

- PowerShell：`$env:MINIMAX_API_KEY = "你的 key"`；bash：`export MINIMAX_API_KEY=...`
- **缺 key 不会静默**：该 Provider 视为"没就绪"，系统退回 dev-mock，批改结果标 `degraded=true`
  并写明降级原因，界面显示"已降级"。
- 国际账号把 `base_url` 换成 `https://api.minimax.io/v1`（key 与地区要对应）。

---

## 3. 过程中修掉的四个真问题

| 问题 | 根因 | 处理 |
| --- | --- | --- |
| **提示词升版不生效**（库里的还是 v1） | 模板 id 用 `name:version` 截断到 32 字符，v1 与 v2 截断后相同 → 主键冲突；种子异常又被 `except: pass` 吞掉 | id 改成 `version:name` 再截断；种子失败改为 `logger.warning` 留痕 |
| **模型漏返 `point` 字段** → 每题都要修复重试（31.5s） | 推理模型认为要点文本是给定的、不必回写 | 要点原文改由**服务端从题目回填**，模型只回答"命中/证据/得分"；提示词升 v2 说明字段职责 |
| **模型输出里混入思考过程** | 部分 MiniMax 模型把 `<think>` 放进 `content` | provider 层统一剥离 `<think>` 标签 |
| **服务端不认 `json_schema` 会整个失败** | 只发 `json_schema` 一种格式 | 不支持时自动退回 `json_object` 重试一次 |

效果：**31.5s → 3.6s，重试 2 次 → 0 次**（同一道题、同一份答案）。

---

## 4. 遗留

1. **模型选型是实测结论，不是拍脑袋**：`M3.1-Flash` 结构化输出首轮就合规；`M4` 会漏 `point`（现在服务端回填后也能过，但仍多一轮修复）。
   若要换模型，改 `config.yaml` 的 `model` 即可，无需改代码。
2. **参考分永远是参考分**：AI 只给参考分，`pending_review` 恒为 true，正式成绩以教师复核为准；
   证据必须逐字来自学生作答，否则该要点按未命中（这条红线没放松）。
3. **成本与配额**：接了真实模型后调用会花钱；`limits` / `quota` 两套限流已就位
   （`rate_per_minute`、`daily_calls_per_user` 等），生产前按需设。
4. **密钥管理**：只从环境变量读，不写进 config.yaml、不入库；前端任何地方都不会拿到 key。
