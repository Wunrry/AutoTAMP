# AutoTAMP 研究笔记

## 1. 为什么现在沿着 AutoTAMP 往前走

结合 `Next_Steps_Decision_Note.md` 的判断，AutoTAMP 之所以值得现在系统投入，不是因为它比 SmallFact 更容易马上出结果，而是因为它更像一个能长成主项目的方向：

1. 它有更明确的实验室合作背景，老师支持度更高。
2. 它把 LLM、形式化约束、规划求解器放在一个完整闭环里，问题设定比单个 toy supervisor 更自然。
3. 它更容易衔接“语言 -> 形式逻辑 -> 可执行计划”这条正式研究线，而不是停留在单一系统模仿。

如果用一句话概括，这条线真正研究的不是“让 LLM 直接给轨迹”，而是：

**如何让 LLM 生成形式化任务描述，并在语法检查、求解器反馈、语义检查的闭环中逐步修正，最终落到可执行计划。**

这比继续在 SmallFact 上刷一个更高分数，更接近一个独立研究问题。

## 2. 我对本地 AutoTAMP 代码的理解

### 2.1 方法主线

本地代码已经把 AutoTAMP 的核心流程写出来了，主链路是：

1. `AutoTAMP/autotamp_single_agent.py`
   负责选 domain、是否打开 syntactic / semantic check、读指令文件、循环调用 `NL2action(...)`。
2. `AutoTAMP/env_and_optimize_single_agent.py`
   里面的 `NL2action(...)` 是核心入口。
3. `NL2action(...)` 的内部流程大致是：
   - 根据环境构造可用房间/区域，把它们映射成 `prop_i`。
   - 第一次提示：把自然语言改写成 lifted sentence + AP 映射。
   - 第二次提示：把 lifted sentence 变成 pre-order STL。
   - 做 syntactic check loop，必要时让 LLM 修正格式。
   - 把 `imply` / `negation` 等符号展开成规划器可处理的形式。
   - 调用 `test(...)`，通过 `PWLPlan.plan(...)` 做 MILP 轨迹规划。
   - 如果打开 semantic check，再把生成轨迹抽成 state-time 序列，回喂给 LLM 继续修正 STL。
4. `AutoTAMP/llm_task_plan.py`
   这是 end-to-end 基线，直接让 LLM 输出 waypoint，不经过显式 STL 和 checker。

所以 AutoTAMP 真正值得研究的模块，不是底层优化器本身，而是中间这一段：

**NL grounding -> STL translation -> syntax filter -> planner feedback -> semantic revision**

### 2.2 代码层面的真实研究对象

当前代码说明，AutoTAMP 最有研究价值的地方并不是“LLM 会不会规划”，而是下面三个问题：

1. LLM 把自然语言翻译成形式逻辑时，错误主要发生在哪里。
2. checker 到底有没有显著提高最终可执行率和语义一致性。
3. 与 end-to-end 直接出轨迹的方法相比，中间显式引入 STL 和 checker 是否真的更稳。

换句话说，这个项目最自然的研究角度不是再发明一个 planner，而是把“translator + checker”这条线做扎实。

## 3. AutoTAMP 和我现在积累的关系

虽然 SmallFact 和 AutoTAMP 表面上差别很大，但它们底层其实有一个共同主线：

1. SmallFact 里，AI 试图近似 formal controller 的控制动作。
2. AutoTAMP 里，AI 试图生成 formal task specification，再交给 planner 落地。

两者都不是纯黑盒决策，而是：

**AI 负责产生一个形式化对象，符号系统负责验证或执行。**

这意味着我现在切到 AutoTAMP 并不是完全换脑子，而是把“AI x formal methods”从 DES supervisor surrogate，转到“语言到时序逻辑再到运动规划”的问题上。

因此我最自然的切入点不是直接去做更大、更炫的场景，而是：

1. 拆清楚 translator 和 checker 的边界。
2. 做失败类型分析。
3. 做 ablation，验证 syntactic / semantic checker 的真实价值。
4. 把复现链路先修到可稳定运行。

## 4. 当前代码给出的现实判断

### 4.1 这个方向可以研究，但当前仓库还不算“可稳定复现”

我已经对本地代码和环境做了静态检查，当前最直接的阻塞是：

| 项目 | 当前情况 | 影响 |
|------|----------|------|
| `gurobipy` | 当前环境缺失 | planner 无法运行 |
| `openai` | 当前环境缺失 | LLM 翻译与检查无法运行 |
| `pypoman` | 当前环境缺失 | 可视化与部分几何处理受影响 |
| OpenAI 调用方式 | 代码仍依赖旧版 `openai==0.27.x` 风格 | 现代 SDK/模型无法直接复用 |
| API key | `openai_func.py` 仍是硬编码占位符 | 不能直接跑实验 |
| 路径配置 | `autotamp_single_agent.py` / `llm_task_plan.py` 中是占位目录 | 需要先本地化配置 |

也就是说，当前最先要做的研究动作不是“比较模型”，而是：

**先把 AutoTAMP 这条实验链恢复成可运行、可诊断、可做 ablation 的状态。**

### 4.2 当前代码还有几个明显的研究风险

1. 大量 `except: pass` 会吞掉失败原因，后续做 failure taxonomy 会很痛苦。
2. syntactic / semantic checker 的输出目前没有结构化日志，难以系统统计错误类型。
3. 语义检查依赖 LLM 对轨迹状态序列的再解释，这一步本身就可能引入新的 hallucination。
4. 目前 domain 只有少量固定环境，benchmark 规模还不够支撑很强的结论。

所以短期最重要的不是扩展到多机器人，而是把单机器人版本的 failure mode 搞明白。

## 5. 我认为最值得切入的研究问题

如果沿着 AutoTAMP 方向继续做，我认为最值得优先压的不是“大而全”，而是下面三个问题。

### 问题 A：checker 到底有没有真实价值

这是最核心的问题。

当前代码天然支持三种设置：

1. 不开 checker
2. 只开 syntactic checker
3. syntactic + semantic 都开

这正好可以形成论文式 ablation。真正该问的是：

1. syntactic checker 能提升多少形式合法率。
2. semantic checker 能提升多少任务满足率。
3. checker 带来的额外 token / 时间开销是否值得。

这比简单展示一个成功案例更有研究含金量。

### 问题 B：错误主要出在哪一层

需要把失败拆成至少四类：

1. grounding error：房间/颜色/功能映射错了。
2. logical translation error：时序关系翻错了。
3. planner infeasibility：逻辑本身不可满足，或与几何环境冲突。
4. checker failure：checker 没能纠正错误，甚至把结果越改越差。

只要把这四类错误分清，后面无论是写报告还是和老师讨论，都会比“成功率多少”更有信息量。

### 问题 C：translation-first 是否比 end-to-end 更稳

仓库里已经有 `llm_task_plan.py` 这个 end-to-end baseline，因此最自然的问题就是：

1. 直接让 LLM 生成 waypoint，在哪些指令类型下更脆弱。
2. AutoTAMP 这种“先逻辑、后规划”的方案，在哪些组合约束下更稳。
3. 代价是不是更慢，以及慢多少。

这个比较非常值得做，因为它直接决定 AutoTAMP 的方法论价值。

## 6. 我现在不建议优先做的事

为避免方向一开始就发散，下面几件事暂时不建议优先：

1. 先别急着上多机器人。当前单机器人版本的 translator/checker 还没被系统分析清楚。
2. 先别急着换很多新模型。现在的第一矛盾是复现和错误分解，不是模型 zoo。
3. 先别把重点放在画更好看的轨迹图。图只是结果展示，不是核心研究问题。
4. 先别把主要精力放在新 domain 扩展。先把 `chip` 跑通并做 ablation，更扎实。

## 7. 未来两周最合理的推进方式

### 第 1 周：把 AutoTAMP 变成“可诊断系统”

目标不是出漂亮结果，而是恢复实验链并固定问题边界。

具体动作：

1. 补齐依赖，确认 `gurobipy`、`openai`、`pypoman` 能工作。
2. 先在 `chip` domain 上复现实验，不扩到 `HouseWorld`。
3. 对每条指令记录四类状态：
   - 原始 NL
   - lifted NL / AP mapping
   - 初始 STL
   - checker 后 STL
4. 把失败原因单独记日志，而不是继续 `except: pass`。

第 1 周结束时，应该拿到的不是论文结论，而是：

1. 一份可运行环境清单。
2. 一份失败类型清单。
3. 一组最小可复现实验。

### 第 2 周：做最小研究型比较

在第 1 周可运行的基础上，做一个小而硬的比较：

1. `without-check`
2. `with-syntactic`
3. `with-syntactic-semantic`
4. `end-to-end`

建议指标至少包括：

1. syntactic validity rate
2. planning feasibility rate
3. instruction satisfaction rate
4. 平均纠错轮数
5. 平均总耗时

如果时间允许，再额外做一项 paraphrase robustness：

1. 对同一条 instruction 用现有 paraphrase 版本重复测试。
2. 看哪种方法对改写更稳。

这一步最有希望形成第一版真正有研究味道的材料。

## 8. 当前最合理的研究产出形式

如果现在就要给自己定一个阶段目标，我认为不是“把 AutoTAMP 完整重构”，而是先做出下面三份东西：

1. 一页方法理解：我对 AutoTAMP 机制的解释。
2. 一页复现与失败分析：它当前为什么还不稳定，错在哪里。
3. 一页最小实验对比：checker ablation + end-to-end baseline。

只要这三样出来，后面无论继续深挖 checker、迁移到更现代模型，还是和老师讨论正式切入点，都会更稳。

## 9. 现在的结论

我现在对 AutoTAMP 的判断是：

**这是一个值得认真推进的方向，但第一步不该是盲目扩展，而应先把“translator + checker”这条链路做成一个可复现、可拆解、可比较的小型研究系统。**

如果只压一个最优先任务，我会选：

**先在 `chip` 单机器人环境上做 checker ablation 和 failure taxonomy。**

这是当前最稳、最有信息量、也最容易向老师汇报的一步。

## 10. 当前最小实验结果

我已经在 `chip` 环境上用 `gpt-5.4` 跑了一轮最小诊断实验，输入是 `experiment_result/chip/instr_dir/myfile_sent1.txt` 里的 10 条 paraphrase 指令，比较三种设置：

1. `without-check`
2. `with-syntactic`
3. `with-syntactic-semantic`

对应结果目录：

1. `AutoTAMP/experiment_result/chip/diagnostic_20260422_191626_without-check`
2. `AutoTAMP/experiment_result/chip/diagnostic_20260422_191730_with-syntactic`
3. `AutoTAMP/experiment_result/chip/diagnostic_20260422_191755_with-syntactic-semantic`

### 10.1 结果摘要

| 模式 | 总样本 | API 成功返回 | RateLimitError | syntactic valid | planner solved |
|------|--------|--------------|----------------|-----------------|----------------|
| without-check | 10 | 7 | 3 | 6 | 0 |
| with-syntactic | 10 | 1 | 9 | 1 | 0 |
| with-syntactic-semantic | 10 | 5 | 5 | 5 | 0 |

时间上看：

1. `without-check` 平均总耗时约 `7.96s`
2. `with-syntactic` 平均总耗时约 `10.38s`
3. `with-syntactic-semantic` 平均总耗时约 `9.71s`

额外的 syntactic loop 大约带来 `1.5s` 左右附加开销。

### 10.2 目前暴露出的两个核心瓶颈

#### 瓶颈 A：API 速率限制已经开始影响 checker 对比

错误几乎全部是 `RateLimitError`。这意味着现在三组设置的“调用成功率”已经被 API 配额/限流污染，暂时不能直接拿来当方法优劣结论。

所以当前阶段应把下面两件事分开看：

1. 方法逻辑是否更好。
2. 在当前代理接口下，调用预算是否足够支撑该方法。

#### 瓶颈 B：planner 端 0/10 成功

更关键的是，即使 LLM 成功返回，当前所有可进入 planner 的样本最终都是 `No solution found!`，也就是：

1. syntactic checker 确实能把一部分 STL 修到“形式合法”。
2. 但这些 STL 进入 MILP 规划后，仍然全部不可解。

因此当前最主要的研究发现不是“checker 成功了”，而是：

**现在的主失败点已经从“能不能输出一个合法 STL”转移到了“输出的 STL 是否与环境几何和任务语义一致，以至于 planner 真能求出轨迹”。**

### 10.3 现在能得出的谨慎结论

在当前最小实验下，我认为只能得出下面三个保守结论：

1. `gpt-5.4 + qproxy` 已经能把 AutoTAMP 主链路跑起来。
2. syntactic checker 对“前缀 STL 形式合法性”是有帮助的。
3. 当前真正的主瓶颈不是 syntax，而是 planner-feasibility，也就是 semantic grounding 质量还不够。

### 10.4 因此下一步该做什么

现在最值得继续的，不是直接扩大样本数，而是补下面三件事：

1. 把 failure taxonomy 细化为：API 限流 / syntax invalid / planner infeasible 三大类。
2. 对 planner infeasible 的样本做人工抽查，判断到底是 goals 太多、avoid 约束太强，还是 `until` / `globally` 的翻译方式本身有问题。
3. 减少一次实验中的 API 压力，先用小批量或加间隔的方式跑稳，再做更公平的 checker ablation。

## 11. 带节流与重试的补充实验

为减少 API 限流的污染，我又做了一轮更保守的最小实验：

1. 只跑前 6 条 paraphrase。
2. 指令之间 sleep `3s`。
3. 模式之间 sleep `10s`。
4. OpenAI 调用侧加入指数退避重试。

对应结果目录：

1. `AutoTAMP/experiment_result/chip/diagnostic_20260422_193507_without-check`
2. `AutoTAMP/experiment_result/chip/diagnostic_20260422_193720_with-syntactic`
3. `AutoTAMP/experiment_result/chip/diagnostic_20260422_193946_with-syntactic-semantic`

### 11.1 补充实验摘要

| 模式 | 总样本 | 完成调用 | 限流失败 | syntax invalid | planner infeasible | planner solved |
|------|--------|----------|----------|----------------|--------------------|----------------|
| without-check | 6 | 5 | 1 | 1 | 4 | 0 |
| with-syntactic | 6 | 5 | 1 | 0 | 5 | 0 |
| with-syntactic-semantic | 6 | 4 | 2 | 0 | 4 | 0 |

### 11.2 这轮实验更清楚地说明了什么

这轮结果比上一轮更干净，因为限流明显下降了，但核心结论没有变：

1. syntactic checker 确实把 `syntax invalid` 从 `1/6` 压到了 `0/6`。
2. semantic checker 没有把任何样本从 `planner infeasible` 变成 `planner solved`。
3. 所有进入 planner 的样本仍然都是 `No solution found!`。

因此当前最小研究实验已经足够支撑一个更明确的阶段判断：

**checker 的当前主要价值体现在“把表达修到形式合法”，但还没有实质改善“几何-语义一致的可规划性”。**

### 11.3 这意味着下一步重点该转向哪里

现在最值得投入的不是继续单纯跑更多 paraphrase，而是：

1. 选择 2 到 3 条代表性 `planner infeasible` 样本，做人工 failure dissection。
2. 检查 `until`、`globally not_enter(...)`、以及“visit all goals”这三类约束是否组合得过强。
3. 必要时设计更弱、更可规划的 chip 指令集，区分“翻译问题”和“任务本身不可解问题”。
