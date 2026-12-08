# project_data Pipeline v1.2.1

发布日期：2026-12-09

## 主要更新

- 新增 `update-module-completeness`，可单独更新 KEGG Module 完整度矩阵，无需重建蛋白或注释。
- 注释更新支持 `add-annotation-matrix` 和 `update-annotation-matrix`，并增加覆盖索引、单次蛋白匹配和 `WITHOUT ROWID` 临时表优化。
- KEGG 多注释自动兼容 `K02037+K02038` 与 `K02037;;K02038` 两种写法。
- 所有 CLI 命令自动生成运行日志，记录参数、控制台输出、起止时间、耗时、成功或失败状态以及异常堆栈。
- Module 完整度更新只替换矩阵并同步 `matrix_file` 和 manifest；未登记的额外 Module 列会被报告并忽略。

## 验证

- 发布包测试：45 passed, 1 skipped, 4 subtests passed。
- 真实 KEGG 数据：6,543,376 条蛋白-KO 关系，5,818 个多 KO 蛋白，未匹配蛋白 0。
- 真实 Module 完整度：10,122 行、570 个已登记 Module，逐值差异 0.0。
- SQLite `quick_check`：ok。

## 运行日志

更新命令默认将日志写到：

```text
<package-root>/logs/
```

日志文件名格式：

```text
<command>_<timestamp>_<pid>.log
```

命令结束后终端会输出 `Log file: ...`。

## 下载

- `project_data_pipeline_v1.2.1.zip`
- `project_data_pipeline_v1.2.1.zip.sha256`

SHA256：`dee5116cb9d6150cd45eebf25563fc4961a26fa0c48cf09b2389d58de3b35aa6`
