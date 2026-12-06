# GenomeFunctionLens Agent Test v1.3.0

This release contains two separate evaluation components:

1. `retrieval_1000/`: functional-target retrieval over 1,000 queries and
   2,570 grade-2 target annotations.
2. `full_flow_100/`: end-to-end taxon + function parameter preparation over
   100 natural-language requests.

The two components use different sample definitions and metrics and should not
be pooled into a single accuracy.

![GenomeFunctionLens agent test v1.3.0 performance](figures/agent_test_v1.3.0_performance.png)

## Retrieval 1,000

The original frozen RAG 1.3 candidate pool contained 1,003 queries. Three
records were exact duplicates in both query text and positive-target set and
were removed:

- `cog-r11-core-013`
- `module-r11-core-017`
- `pathway-r11-core-011`

The final set contains 1,000 unique queries and 2,570 grade-2 qrels. Query IDs
are preserved, and examples are numbered `AT13-R0001` through `AT13-R1000`.

Recall values are fractions in `results.csv` and percentages in `summary.csv`.
The first three strategies use Recall@20; reranking uses Recall@10.

| Dataset | Queries | BM25 R@20 (%) | Dense R@20 (%) | RRF R@20 (%) | Rerank R@10 (%) |
| --- | ---: | ---: | ---: | ---: | ---: |
| KEGG KO | 192 | 62.13 | 74.26 | 80.03 | 79.26 |
| COG | 186 | 66.95 | 91.85 | 94.23 | 93.42 |
| Pfam | 181 | 60.53 | 75.95 | 83.60 | 80.20 |
| Module | 226 | 66.07 | 85.11 | 89.83 | 86.49 |
| Pathway | 215 | 74.02 | 94.89 | 97.37 | 96.75 |
| Overall | 1,000 | 66.18 | 84.72 | 89.26 | 87.46 |

## End-to-End 100

The end-to-end suite required both a taxonomic scope and a functional target.
Examples are numbered `AT13-F0001` through `AT13-F0100`.

- Query-ready: 97/100
- Both target sets exact: 92/100
- Semantic clarification: 1
- Input authorization errors: 2
- Technical errors: 0

Macro precision/recall:

| Target type | Precision | Recall |
| --- | ---: | ---: |
| Taxon | 96.50% | 96.50% |
| Functional annotation | 95.35% | 95.83% |
| Joint pair | 94.85% | 95.33% |

## Files

| Path | Description |
| --- | --- |
| `retrieval_1000/examples.csv` | Numbered retrieval queries and positive targets |
| `retrieval_1000/qrels.jsonl` | Machine-readable relevance judgments |
| `retrieval_1000/results.csv` | Per-example retrieval metrics |
| `retrieval_1000/summary.json` | Full retrieval summary |
| `full_flow_100/examples.csv` | Numbered end-to-end requests |
| `full_flow_100/answer_key.jsonl` | Machine-readable expected targets |
| `full_flow_100/results.csv` | Per-example end-to-end metrics |
| `full_flow_100/summary.json` | Full end-to-end summary |
| `figures/agent_test_v1.3.0_performance.png` | Publication figure |
| `figures/agent_test_v1.3.0_performance.pdf` | Vector PDF figure |
| `figures/agent_test_v1.3.0_performance.svg` | Editable SVG figure |
| `manifest.json` | Release metadata and file checksums |
| `checksums.sha256` | SHA-256 checksums |

Raw Top20 ranking arrays and runtime logs are intentionally not included in
this release. The per-example result tables contain the reported metrics and
are sufficient to reproduce the summaries and figures.

## License

See [`../DATA_LICENSE.md`](../DATA_LICENSE.md) and
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
