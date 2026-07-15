# RailResearcher Milestone 1 设计说明

## 范围

Milestone 1 在保持 GPT Researcher 默认行为不变的前提下，实现一个最小可运行的轨道交通领域规划闭环。本阶段增加领域与研究意图类型、接入 `ResearchConductor` 的铁路领域 Planner，以及可用于生产环境的异步 OpenAlex Retriever。结构化证据提取、学术证据报告和后端响应扩展不属于本阶段。

## 向后兼容

- `GPTResearcher` 接受可选参数 `research_domain`，默认值为 `general`。
- 通用领域研究继续调用现有的 `plan_research_outline()`。
- 保留对现有同步 Retriever 的支持，同时允许检索适配层等待异步 Retriever。
- 不修改现有报告类型、响应结构或默认 Retriever 配置。

## 领域状态与模型

在 `gpt_researcher/utils/enum.py` 中定义 `ResearchDomain`，包含 `general` 和 `railway_fault_diagnosis`；同时定义需求指定的五种 `ResearchIntent`。

`GPTResearcher` 将可选领域参数规范化为 `ResearchDomain`。不支持的值通过枚举构造过程直接报错，避免静默启用错误模式。实例初始化以下状态：

- `research_domain`
- `research_intent`
- `expected_evidence_fields`

后两项仅在铁路领域规划完成后赋值。证据存储和提取留到 Milestone 2。

在 `gpt_researcher/domains/railway/models.py` 中定义 Pydantic 模型 `ResearchPlan`，包含经过校验的研究意图、5～8 个非空子问题，以及非空的预期证据字段名。

## Railway Planner

`gpt_researcher/domains/railway/planner.py` 接收用户问题、初始检索结果、现有配置、费用回调和 LLM 关键字参数。它通过项目已有的战略 LLM 调用链发送铁路领域结构化输出提示词，并使用 `ResearchPlan` 校验返回的 JSON。

`gpt_researcher/domains/railway/prompts.py` 中的提示词说明五种研究意图及其证据重点，禁止补充来源不支持的事实，并要求生成 5～8 个聚焦的检索子问题。

当 LLM 调用、JSON 解析或 Pydantic 校验失败时，Planner 返回确定性的安全降级计划。降级逻辑使用范围受控的轨道交通领域关键词识别硬件调研和方法分析问题，其他情况归为文献综述。它只生成与意图对应的查询和字段，不生成事实性结论。

`ResearchConductor.plan_research()` 保留现有的初始检索过程。在铁路领域模式下，它把检索结果传给 Railway Planner，将返回的意图和证据字段保存到 researcher，并返回子问题；其他模式继续执行原有通用 Planner 分支。

## OpenAlex Retriever

升级仓库中已经注册的 `OpenAlexSearch`，不创建重复实现。Retriever 使用 `httpx.AsyncClient`，默认超时为 10 秒，设置明确的 User-Agent，并对超时、传输错误、HTTP 429 和临时性 5xx 错误最多尝试三次。如果响应包含 `Retry-After`，则遵循该值；否则使用短时且有上限的退避。永久性请求错误、响应格式错误或重试耗尽时返回空列表。

每条结果包含：

- `title`、`href` 和 `body`
- `authors`、`year`、`doi`、`venue` 和 `citation_count`
- `source_type="academic_paper"`
- `retriever="openalex"`

缺失元数据保持为 `None` 或空列表。链接优先使用 DOI 或论文落地页，其次使用 OpenAlex work URL。Retriever 重建摘要倒排索引并规范化空白字符，随后依次按规范化 DOI、规范化 URL 和规范化标题去重。

`get_search_results()` 检查 `search()` 的返回值是否可等待，并在需要时执行 `await`。该局部适配既保留全部同步 Retriever，又让 OpenAlex 满足异步接口要求。

## 错误处理

- Planner 失败时降级为有效的确定性铁路研究计划，不中断研究流程。
- OpenAlex 失败时降级为空结果，不生成虚假元数据。
- 无效的 `research_domain` 在 Agent 构造时失败，不会静默启用错误模式。
- 测试不调用真实 API 或付费大模型。

## 测试

所有生产代码修改之前先编写测试，并确认测试因功能尚未实现而按预期失败。

Planner 测试覆盖硬件调研意图、方法分析意图、5～8 个子问题约束、规划状态写回、失败降级，以及通用模式仍调用原 Planner。

OpenAlex 测试覆盖正常字段映射、空结果、超时重试耗尽、429 重试、字段缺失、DOI 去重、标题去重，以及通过 `get_search_results()` 使用异步 Retriever。

聚焦测试通过后，再运行相关的现有 ResearchConductor 与 Retriever 测试。Milestone 1 测试失败时不开始 Milestone 2。

## 预计文件变更

- 修改 `gpt_researcher/utils/enum.py`
- 修改 `gpt_researcher/agent.py`
- 修改 `gpt_researcher/skills/researcher.py`
- 修改 `gpt_researcher/actions/query_processing.py`
- 修改 `gpt_researcher/retrievers/openalex/openalex.py`
- 新建 `gpt_researcher/domains/__init__.py`
- 新建 `gpt_researcher/domains/railway/__init__.py`
- 新建 `gpt_researcher/domains/railway/models.py`
- 新建 `gpt_researcher/domains/railway/prompts.py`
- 新建 `gpt_researcher/domains/railway/planner.py`
- 在 `tests/` 下新建聚焦测试

## 延后实现

Milestone 1 不增加 `ResearchSource`、`PaperEvidence`、`EvidenceExtractor`、学术证据报告、结构化证据 API 响应、使用示例或环境配置。这些内容分别留到 Milestone 2 和 Milestone 3。
