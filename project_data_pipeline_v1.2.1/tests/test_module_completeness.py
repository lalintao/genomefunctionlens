import json
import sqlite3
from unittest.mock import patch

import pandas as pd
import pytest

from webdb_pipeline.cli import build_parser, main
from webdb_pipeline.module_completeness import update_module_completeness


@pytest.fixture
def package(tmp_path):
    root = tmp_path / "project_data"
    (root / "database").mkdir(parents=True)
    (root / "backend_ready").mkdir()
    matrix_dir = root / "processed" / "module_completeness"
    matrix_dir.mkdir(parents=True)
    matrix_path = matrix_dir / "module_completeness.parquet"
    pd.DataFrame(
        {"M00001": [10, 20, 30], "M00002": [1.0, 2.0, 3.0]}
    ).to_parquet(matrix_path, index=False)

    with sqlite3.connect(root / "database" / "web_database.sqlite") as db:
        db.executescript(
            """
            CREATE TABLE genome(
                genome_id INTEGER,
                genome_name TEXT,
                genome_accession TEXT,
                genome_database TEXT
            );
            INSERT INTO genome VALUES
                (0, 'a', 'A', 'fixture'),
                (1, 'b', 'B', 'fixture'),
                (2, 'c', 'C', 'fixture');
            CREATE TABLE module_annotation(annotation_id INTEGER, annotation_value TEXT);
            INSERT INTO module_annotation VALUES (1, 'M00001'), (2, 'M00002');
            CREATE TABLE matrix_file(
                matrix_kind TEXT,
                genome_database TEXT,
                annotation_type TEXT,
                matrix_path TEXT,
                matrix_format TEXT,
                row_count INTEGER,
                column_count INTEGER,
                value_type TEXT
            );
            INSERT INTO matrix_file VALUES(
                'module_completeness', 'fixture', 'module',
                'processed/module_completeness/module_completeness.parquet',
                'parquet_wide_row_ordered', 3, 2, 'percent_0_100_external'
            );
            """
        )
    manifest = {
        "genome_database": "fixture",
        "matrices": [
            {
                "matrix_kind": "module_completeness",
                "genome_database": "fixture",
                "annotation_type": "module",
                "matrix_path": "processed/module_completeness/module_completeness.parquet",
                "matrix_format": "parquet_wide_row_ordered",
                "row_count": 3,
                "column_count": 2,
                "value_type": "percent_0_100_external",
            }
        ],
    }
    (root / "backend_ready" / "manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    return root


def source_file(package, text):
    path = package.parent / "completeness_matrix.tsv"
    path.write_text(text, encoding="utf-8")
    return path


def test_update_module_completeness_matrix_and_metadata(package):
    source = source_file(
        package,
        "accession\tM00001\tM00002\tM00003\n"
        "c\t33.3\t66.6\t1\n"
        "a\t11.1\t22.2\t2\n"
        "b\t44.4\t55.5\t3\n",
    )

    result = update_module_completeness(package_root=package, matrix_file=source)

    matrix = pd.read_parquet(
        package
        / "processed"
        / "module_completeness"
        / "module_completeness.parquet"
    )
    assert list(matrix.columns) == ["M00001", "M00002"]
    assert matrix["M00001"].tolist() == [11.1, 44.4, 33.3]
    assert matrix["M00002"].tolist() == [22.2, 55.5, 66.6]
    assert result["ignored_source_columns"] == ["M00003"]
    assert result["row_count"] == 3
    assert result["column_count"] == 2

    with sqlite3.connect(package / "database" / "web_database.sqlite") as db:
        assert db.execute(
            """
            SELECT row_count, column_count
            FROM matrix_file
            WHERE matrix_kind='module_completeness' AND annotation_type='module'
            """
        ).fetchone() == (3, 2)

    manifest = json.loads(
        (package / "backend_ready" / "manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["matrices"][0]["row_count"] == 3
    assert manifest["matrices"][0]["column_count"] == 2
    assert manifest["module_completeness_updates"]["module"] == {
        "source_rows": 3,
        "matched_by": "genome_name",
        "ignored_source_columns": ["M00003"],
    }


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (
            "accession\tM00001\n"
            "a\t10\n"
            "b\t20\n"
            "c\t30\n",
            "missing registered Module columns",
        ),
        (
            "accession\tM00001\tM00002\n"
            "a\t10\t20\n"
            "a\t30\t40\n"
            "c\t50\t60\n",
            "duplicate source accessions",
        ),
        (
            "accession\tM00001\tM00002\n"
            "a\t101\t20\n"
            "b\t30\t40\n"
            "c\t50\t60\n",
            "between 0 and 100",
        ),
    ],
)
def test_update_module_completeness_rejects_invalid_input(package, content, message):
    with pytest.raises(ValueError, match=message):
        update_module_completeness(
            package_root=package,
            matrix_file=source_file(package, content),
        )


def test_publication_failure_restores_matrix_and_manifest(package):
    source = source_file(
        package,
        "accession\tM00001\tM00002\n"
        "a\t11\t22\n"
        "b\t33\t44\n"
        "c\t55\t66\n",
    )
    matrix_path = (
        package
        / "processed"
        / "module_completeness"
        / "module_completeness.parquet"
    )
    manifest_path = package / "backend_ready" / "manifest.json"
    before_matrix = matrix_path.read_bytes()
    before_manifest = manifest_path.read_bytes()
    import os

    original = os.replace

    def fail_manifest(src, dst):
        if str(dst).endswith("manifest.json"):
            raise OSError("publication failed")
        return original(src, dst)

    with patch(
        "webdb_pipeline.module_completeness.os.replace",
        side_effect=fail_manifest,
    ):
        with pytest.raises(OSError, match="publication failed"):
            update_module_completeness(package_root=package, matrix_file=source)

    assert matrix_path.read_bytes() == before_matrix
    assert manifest_path.read_bytes() == before_manifest


def test_module_completeness_cli_arguments():
    args = build_parser().parse_args(
        [
            "update-module-completeness",
            "--package-root",
            "project_data",
            "--matrix-file",
            "completeness.tsv",
        ]
    )
    assert str(args.package_root) == "project_data"
    assert str(args.matrix_file) == "completeness.tsv"


def test_module_completeness_cli_writes_log(package):
    source = source_file(
        package,
        "accession\tM00001\tM00002\n"
        "a\t11\t22\n"
        "b\t33\t44\n"
        "c\t55\t66\n",
    )

    main(
        [
            "update-module-completeness",
            "--package-root",
            str(package),
            "--matrix-file",
            str(source),
        ]
    )

    logs = list((package / "logs").glob("update-module-completeness_*.log"))
    assert len(logs) == 1
    content = logs[0].read_text(encoding="utf-8")
    assert "status: success" in content
    assert '"operation": "update-module-completeness"' in content
