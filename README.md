# open-model-rebuild

**零兼容更新下的开源模型生态重建** (*Rebuilding Open-Weight Model Ecosystems Under Zero-Compatibility Updates*)

## 研究问题

基座模型每换一代，挂在旧权重上的微调、适配器（LoRA）和量化文件都无法直接复用于新权重，生态在成品层面归零重长。本项目研究：

1. 每代归零的开源模型生态由谁重建——分发基础设施层与应用互补层是否存在显著分化？
2. 一个模型家族上一代积累的生态优势能否传递给下一代，依靠哪些渠道传递（基础设施就绪度、配方复用、注意力或机构账号）？
3. 在动态演化的竞争集合内，模型家族如何争夺应用层新贡献者流入与下游应用挂载？

## 目录结构

- [`docs/proposal-v4.md`](docs/proposal-v4.md)：**最新版**研究计划书（Idea Proposal v4，引入「分发层 / 应用层」双层框架，基于 Pilot 下载量集中度审计改用 `likes` 门槛、二次衍生、HF Spaces 挂载与 OpenRouter 供应商覆盖度等跨代对齐指标）
- [`docs/proposal-v3.md`](docs/proposal-v3.md)：上一版研究计划书存档（Idea Proposal v3）
- [`docs/files/`](docs/files/)：Proposal 配图
