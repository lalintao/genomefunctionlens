from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

import pandas as pd

from .io_utils import write_parquet


_MATCH_COLUMNS = ("genome_name", "genome_accession", "leaf_label")


def update_module_completeness(*, package_root: Path, matrix_file: Path) -> dict[str, object]:
    package_root = package_root.resolve()
    matrix_file = matrix_file.resolve()
    sqlite_path = package_root / "database" / "web_database.sqlite"
    manifest_path = package_root / "backend_ready" / "manifest.json"
    if not sqlite_path.is_file() or not manifest_path.is_file():
        raise FileNotFoundError(
            "package-root must contain database/web_database.sqlite "
            "and backend_ready/manifest.json"
        )
    if not matrix_file.is_file():
        raise FileNotFoundError(matrix_file)

    with closing(sqlite3.connect(sqlite_path, timeout=30)) as conn:
        conn.execute("PRAGMA busy_timeout=30000")
        registry = conn.execute(
            """
            SELECT genome_database, matrix_path, matrix_format, row_count,
                   column_count, value_type
            FROM matrix_file
            WHERE matrix_kind='module_completeness' AND annotation_type='module'
            """
        ).fetchall()
        genomes = pd.read_sql_query(
            "SELECT genome_id, genome_name, genome_accession FROM genome "
            "ORDER BY genome_id",
            conn,
        )
        modules = [
            str(row[0])
            for row in conn.execute(
                "SELECT annotation_value FROM module_annotation ORDER BY annotation_id"
            )
        ]

    if len(registry) != 1:
        raise ValueError(
            "Expected exactly one module_completeness/module matrix registry row; "
            f"found={len(registry)}"
        )
    genome_database, matrix_relative, matrix_format, row_count, column_count, value_type = registry[0]
    matrix_path = (package_root / str(matrix_relative)).resolve()
    if package_root != matrix_path and package_root not in matrix_path.parents:
        raise ValueError(f"Module completeness matrix path is outside package: {matrix_path}")
    if not matrix_path.is_file():
        raise FileNotFoundError(matrix_path)

    genome_ids = genomes["genome_id"].astype(int).tolist()
    if not genome_ids or genome_ids != list(range(len(genome_ids))):
        raise ValueError("genome_id must be nonempty, dense and zero-based")
    if int(row_count) != len(genomes):
        raise ValueError(
            "Registered module completeness row count does not match genome table: "
            f"registry={row_count}, genomes={len(genomes)}"
        )
    if not modules:
        raise ValueError("module_annotation is empty")

    matrix, stats = _read_module_matrix(
        source_path=matrix_file,
        genomes=genomes,
        module_values=modules,
    )
    if matrix.shape != (len(genomes), len(modules)):
        raise ValueError(
            "Module completeness matrix shape does not match runtime dimensions: "
            f"expected={(len(genomes), len(modules))}, actual={matrix.shape}"
        )

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_matrices = manifest.get("matrices", [])
    manifest_rows = [
        item
        for item in manifest_matrices
        if item.get("matrix_kind") == "module_completeness"
        and item.get("annotation_type") == "module"
    ]
    if len(manifest_rows) != 1:
        raise ValueError(
            "Expected exactly one module completeness matrix in manifest; "
            f"found={len(manifest_rows)}"
        )

    old_manifest = manifest_path.read_bytes()
    with tempfile.TemporaryDirectory(prefix=".module-completeness-update-", dir=package_root) as scratch:
        scratch_path = Path(scratch)
        staged_matrix = scratch_path / "matrix.parquet"
        staged_manifest = scratch_path / "manifest.json"
        old_matrix = scratch_path / "old.parquet"
        write_parquet(matrix, staged_matrix)

        updated_manifest = json.loads(old_manifest)
        updated_row = next(
            item
            for item in updated_manifest["matrices"]
            if item.get("matrix_kind") == "module_completeness"
            and item.get("annotation_type") == "module"
        )
        updated_row.update(
            {
                "genome_database": str(genome_database),
                "matrix_path": str(matrix_relative).replace("\\", "/"),
                "matrix_format": str(matrix_format),
                "row_count": int(matrix.shape[0]),
                "column_count": int(matrix.shape[1]),
                "value_type": str(value_type),
            }
        )
        updated_manifest.setdefault("module_completeness_updates", {})["module"] = {
            "source_rows": int(stats["source_rows"]),
            "matched_by": str(stats["matched_by"]),
            "ignored_source_columns": list(stats["extra_columns"]),
        }
        staged_manifest.write_text(
            json.dumps(updated_manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

        installed = False
        with closing(sqlite3.connect(sqlite_path, timeout=30)) as conn:
            conn.execute("PRAGMA busy_timeout=30000")
            conn.execute("BEGIN IMMEDIATE")
            try:
                conn.execute(
                    """
                    UPDATE matrix_file
                    SET genome_database=?, matrix_path=?, matrix_format=?,
                        row_count=?, column_count=?, value_type=?
                    WHERE matrix_kind='module_completeness'
                      AND annotation_type='module'
                    """,
                    (
                        str(genome_database),
                        str(matrix_relative).replace("\\", "/"),
                        str(matrix_format),
                        int(matrix.shape[0]),
                        int(matrix.shape[1]),
                        str(value_type),
                    ),
                )
                os.replace(matrix_path, old_matrix)
                installed = True
                os.replace(staged_matrix, matrix_path)
                os.replace(staged_manifest, manifest_path)
                conn.commit()
            except BaseException:
                conn.rollback()
                if installed:
                    matrix_path.unlink(missing_ok=True)
                    if old_matrix.exists():
                        os.replace(old_matrix, matrix_path)
                    manifest_path.write_bytes(old_manifest)
                raise

    return {
        "operation": "update-module-completeness",
        "matrix_path": str(matrix_path),
        "row_count": int(matrix.shape[0]),
        "column_count": int(matrix.shape[1]),
        "matched_by": str(stats["matched_by"]),
        "source_rows": int(stats["source_rows"]),
        "ignored_source_columns": list(stats["extra_columns"]),
    }


def _read_module_matrix(
    *,
    source_path: Path,
    genomes: pd.DataFrame,
    module_values: list[str],
) -> tuple[pd.DataFrame, dict[str, object]]:
    source = pd.read_csv(source_path, sep="\t", dtype=str, keep_default_na=False)
    if source.empty or len(source.columns) < 2:
        raise ValueError(f"Module completeness matrix is empty or invalid: {source_path}")

    source_key = str(source.columns[0])
    source = source.rename(columns={source_key: "source_accession"})
    source["source_accession"] = source["source_accession"].astype(str).str.strip()
    if source["source_accession"].eq("").any():
        raise ValueError("Module completeness matrix has empty source accessions")
    duplicates = source.loc[
        source["source_accession"].duplicated(), "source_accession"
    ].unique().tolist()
    if duplicates:
        raise ValueError(
            "Module completeness matrix has duplicate source accessions. "
            f"Examples: {duplicates[:10]}"
        )

    source_values = set(source["source_accession"].astype(str))
    match_column, matched_by = _choose_match_column(genomes, source_values)
    if duplicate_match_values := genomes.loc[
        genomes[match_column].astype(str).duplicated(), match_column
    ].unique().tolist():
        raise ValueError(
            f"Runtime genome values are not unique for {match_column}: "
            f"{duplicate_match_values[:10]}"
        )

    missing_modules = [value for value in module_values if value not in source.columns]
    if missing_modules:
        raise ValueError(
            "Module completeness matrix is missing registered Module columns. "
            f"Examples: {missing_modules[:10]}"
        )
    extra_columns = [
        str(column) for column in source.columns[1:] if str(column) not in module_values
    ]

    for column in module_values:
        source[column] = pd.to_numeric(source[column], errors="raise")
        invalid = source[column].isna() | source[column].lt(0) | source[column].gt(100)
        if invalid.any():
            examples = source.loc[invalid, ["source_accession", column]].head(10).to_dict("records")
            raise ValueError(
                f"Module completeness values must be between 0 and 100: "
                f"column={column}, examples={examples}"
            )

    genome_values = genomes.loc[:, [match_column, "genome_id"]].copy()
    genome_values[match_column] = genome_values[match_column].astype(str)
    aligned = genome_values.merge(
        source[["source_accession", *module_values]],
        left_on=match_column,
        right_on="source_accession",
        how="left",
        validate="one_to_one",
    )
    if aligned["source_accession"].isna().any():
        missing = aligned.loc[aligned["source_accession"].isna(), match_column].head(10).tolist()
        raise ValueError(
            f"Module completeness matrix is missing runtime genomes: {missing}"
        )

    matrix = (
        aligned.sort_values("genome_id")
        .loc[:, module_values]
        .reset_index(drop=True)
    )
    return matrix, {
        "source_rows": int(len(source)),
        "matched_by": matched_by,
        "extra_columns": extra_columns,
    }


def _choose_match_column(
    genomes: pd.DataFrame,
    source_values: set[str],
) -> tuple[str, str]:
    scores: dict[str, int] = {}
    for candidate in _MATCH_COLUMNS:
        if candidate not in genomes.columns:
            continue
        values = set(genomes[candidate].astype(str))
        if values == source_values:
            return candidate, candidate
        scores[candidate] = len(values & source_values)
    best = max(scores, key=scores.get) if scores else "none"
    raise ValueError(
        "Module completeness accessions do not exactly match runtime genome identifiers. "
        f"Best match: {best}={scores.get(best, 0)}"
    )
