# 字段说明

## official_repos.csv

每行一个官方仓库，是衍生树的根节点。

| 字段 | 说明 |
| :-- | :-- |
| brand | 品牌 |
| account | 官方账号 |
| repo | 仓库名 |
| created_at | 建仓时间（UTC） |
| last_modified | 最后修改时间（UTC） |
| pipeline_tag | Hub 上标注的任务类型，空值表示未标注 |
| library | 模型所用的库 |
| model_type | config 中的 model_type |
| architectures | config 中的模型架构，多个用 `|` 分隔 |
| params | safetensors 记录的参数总量 |
| gated | 是否需要申请才能下载 |
| downloads | 累计下载量 |
| downloads_30d | 最近 30 天下载量 |
| likes | 点赞数 |
| base_models | 该仓库自己声明的父模型，格式为 `关系:仓库名`，多个用 `|` 分隔 |

## derivatives/{品牌}.csv

每个品牌一个文件，每行一条父子关系（边），包括直接衍生（`parent_depth` 为 0）和间接衍生（`parent_depth` 大于等于 1）。所有文件字段相同。仓库名中形如 Hugging Face 访问令牌的部分已替换为 `hf_REDACTED`。

| 字段 | 说明 |
| :-- | :-- |
| id | 子模型仓库名 |
| parent | 父模型仓库名 |
| relation | 子模型与父模型的关系：finetune（微调）、adapter（适配器）、quantized（量化）、merge（合并） |
| depth | 子模型的层数：离最近的官方仓库隔几层，1 为直接衍生；子模型本身是官方仓库时为 0 |
| parent_depth | 父模型的层数，0 表示父模型是官方仓库 |
| root | 子模型所在树的根，即离它最近的官方仓库 |
| brand | 根所属的品牌 |
| child_is_official | 子模型本身是否也是官方仓库（1 是，0 否） |
| author | 子模型的作者账号 |
| created_at | 子模型的建仓时间（UTC） |
| downloads | 子模型的累计下载量 |
| downloads_30d | 子模型最近 30 天的下载量 |
| likes | 子模型的点赞数 |
| pipeline_tag | 子模型的任务类型 |
| library | 子模型所用的库 |
| n_parents | 子模型声明的父模型个数 |
| datasets | 子模型声明的训练数据集，多个用 `|` 分隔 |
