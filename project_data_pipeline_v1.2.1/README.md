# project_data Pipeline 1.2.1

1.2.1 在 1.2.0 的基础上增加了运行期注释维护、优化和运行日志。

## 新增与优化

- `add-annotation-matrix` / `update-annotation-matrix`
- `update-module-completeness`
- KEGG 多注释支持 `K02037;;K02038` 和 `K02037+K02038`
- 注释更新自动建立 `protein_id` 覆盖索引
- 注释更新只扫描一次 `protein` 表
- `WITHOUT ROWID` 临时表，减少临时数据库和索引开销
- 避免 `annotation_hit_id` 生成时的额外全量排序
- 所有 CLI 命令自动写入运行日志

## 运行日志

更新命令默认写入：

```text
<package-root>/logs/<command>_<timestamp>_<pid>.log
```

`build` 和 `audit-row-data` 默认写入：

```text
<workspace>/logs/
```

可通过 `WEBDB_LOG_DIR` 改变日志目录。日志包含命令参数、版本、完整控制台输出、开始和结束时间、耗时、状态及异常堆栈。命令结束后会打印：

```text
Log file: ...
```

## 注释矩阵

```powershell
python run_pipeline.py update-annotation-matrix `
  --package-root F:/data/project_data `
  --mapping-file F:/data/kegg.tsv `
  --annotation-type kegg
```

映射文件为两列。`kegg` 类型会自动将 `+` 转为多个注释。

## Module 完整度

```powershell
python run_pipeline.py update-module-completeness `
  --package-root F:/data/project_data `
  --matrix-file F:/data/completeness_matrix.tsv
```

该命令只更新完整度 Parquet、`matrix_file` 和 manifest。未登记在 `module_annotation` 的额外列会被报告并忽略。

## 验证

发布包测试：

```text
45 passed, 1 skipped, 4 subtests passed
```

详细维护说明见 [annotation_matrix_commands.md](annotation_matrix_commands.md)。
