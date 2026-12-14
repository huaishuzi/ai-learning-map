# Studio 书包 v1

目录名为源文件完整 SHA-256。四个文件缺一不可。

| 文件 | 约定 |
|---|---|
| book.pdf | PDF 保留原版，EPUB 转固定版式。book.json 的 meta.pdf_sha256 对应此文件 |
| cover.jpg | 首页缩略图，必要时用书内真实封面页替换 |
| pages.json | UTF-8 字符串数组，每个物理页一项，空页保留空字符串 |
| book.json | schema 为 1。meta 保存 id、book、author、pages、outline、searchable、pdf_sha256、relation。entries、topics、areas、prior、examples 为数组 |

## 结构与知识

- entries 按物理页升序。number 用层级编号字符串如 2.3.1，父级先出现。pdf_page 从 1 开始。印刷页未知时 print_page 为 null。topic_id 指向唯一主题。书签缺失时每 20 页临时分段，不能宣称是原书章节。
- 自动版将一、二级书签生成主题，深层目录归入所属主题。meta.relation 为「阅读顺序」。每一行 prior[i] 是本主题之前的主题下标数组，从 0 开始。这只表示邻接。
- 精编时先读目录和有代表性的原文。按能独立解答的问题聚合知识点，将例题、练习、术语归入相关主题。核实跨章复现处，给 topics[i].refs 补充实际目录编号，首项为首选出处。also 填相关主题 ID。summary 是知识详情面板优先展示的文本，建议用一两句解释概念和适用条件，不用复制大段原文。keywords 是空格分隔的检索词。chapter 是顶层编号整数，area 为所属分区，areas 按出现顺序去重。各条目所属主题必须反向包含其编号。
- 只有在原文支持依赖关系时才建立前置边。先排前置再排后续，prior[i] 只含小于 i 的非负索引，允许空数组。所有边复核完才将 meta.relation 改成「知识关系」。若只做了阅读顺序，保留标识。不得复用 C 语言示例问答。
- 已使用的书包通过主题下标关联个人档案。不要重排、删除或改变已有下标的含义。需重新组织时使用独立测试库并先说明迁移风险。修订先写临时文件，调用 bookpack.validate(data, key) 校验后原子替换，保留可恢复副本。
