# Vector DB Evaluation

本文档记录 v0.4 对 Chroma 和 LanceDB 的轻量评估结论. 当前项目优先保持本地 CLI 简洁性, 因此 v0.4 不把向量数据库加入必需依赖.

## 当前选择

Paper Pilot 现在使用文件型本地索引:

```text
data/search_index/ARXIV_ID.json
```

该索引保存论文正文切片, 来源正文路径和 chunk 编号. `ask` 和 `ask-date` 会优先使用已有索引, 没有索引时回退到本地正文切片检索.

## Chroma

官方文档显示, Chroma 可通过 `chromadb` 安装, 支持 collection, documents, query, 并提供 persistent client 或 client-server mode 用于持久化和服务化场景.

适合后续接入的场景:

- 需要 embedding 语义召回, 而不仅是关键词重叠.
- 需要 collection 级元数据过滤.
- 论文数量增长到文件 JSON 索引查询不够用.

暂不作为必需依赖的原因:

- 当前 v0.4 验收目标是本地可追溯检索, 不要求 embedding 模型或远程服务.
- 引入 Chroma 会增加安装体积和数据迁移复杂度.
- 现有文件索引已经满足单篇和按日期跨多篇问答的最小闭环.

参考:

- https://docs.trychroma.com/docs/overview/getting-started

## LanceDB

官方文档显示, LanceDB OSS 是嵌入式库, 支持本地目录连接, 表结构, 向量搜索, metadata/filter, indexing, full-text search 和 hybrid search.

适合后续接入的场景:

- 需要同时管理文本, metadata, embedding 和更多结构化字段.
- 需要本地 embedded 到生产规模迁移路径.
- 后续 v0.4+ 需要 hybrid search 或更强过滤能力.

暂不作为必需依赖的原因:

- 当前数据规模和功能面还不需要表引擎.
- 项目尚未引入 embedding 生成链路.
- 本地 JSON 索引更容易审计, 备份和调试.

参考:

- https://docs.lancedb.com/
- https://docs.lancedb.com/quickstart

## 后续接入原则

- Chroma 或 LanceDB 只能作为可选 extra dependency, 不能破坏默认安装.
- 默认后端继续是 `data/search_index/*.json`.
- 可选后端必须保持 `RetrievedChunk` 输出结构, 确保 `Sources:` 仍可追溯到 arXiv ID 或本地正文路径.
- 任何后端切换都必须新增 pytest, 且不默认联网检索.
