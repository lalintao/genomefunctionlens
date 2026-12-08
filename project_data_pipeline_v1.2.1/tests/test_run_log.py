import pytest

from webdb_pipeline.run_log import RunLog


def test_run_log_writes_output_and_success_status(tmp_path):
    log = RunLog(
        command="demo-command",
        log_root=tmp_path,
        argv=["demo-command", "--value", "1"],
        version="1.2.1",
    )

    with log:
        print("result: ok")

    content = log.log_path.read_text(encoding="utf-8")
    assert "command: demo-command" in content
    assert "arguments: ['demo-command', '--value', '1']" in content
    assert "result: ok" in content
    assert "status: success" in content
    assert "duration_seconds:" in content


def test_run_log_writes_failure_traceback(tmp_path):
    log = RunLog(
        command="failing-command",
        log_root=tmp_path,
        argv=["failing-command"],
        version="1.2.1",
    )

    with pytest.raises(RuntimeError, match="expected failure"):
        with log:
            raise RuntimeError("expected failure")

    content = log.log_path.read_text(encoding="utf-8")
    assert "status: failed" in content
    assert "error_type: RuntimeError" in content
    assert "error_message: expected failure" in content
    assert "Traceback (most recent call last)" in content
