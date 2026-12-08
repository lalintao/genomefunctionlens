from __future__ import annotations

from datetime import datetime
import os
from pathlib import Path
import sys
import time
import traceback
from types import TracebackType
from typing import TextIO


class _TeeTextIO:
    def __init__(self, *targets: TextIO) -> None:
        self._targets = targets

    def write(self, value: str) -> int:
        for target in self._targets:
            target.write(value)
        return len(value)

    def flush(self) -> None:
        for target in self._targets:
            target.flush()

    def isatty(self) -> bool:
        return False

    @property
    def encoding(self) -> str:
        return self._targets[0].encoding or "utf-8"


class RunLog:
    def __init__(
        self,
        *,
        command: str,
        log_root: Path,
        argv: list[str],
        version: str,
    ) -> None:
        self.command = command
        self.log_root = log_root.resolve()
        self.argv = list(argv)
        self.version = version
        self.started_at = datetime.now().astimezone()
        self.started_clock = time.perf_counter()
        self.log_path = self._allocate_path()
        self._stream: TextIO | None = None
        self._original_stdout: TextIO | None = None
        self._original_stderr: TextIO | None = None

    def __enter__(self) -> RunLog:
        self.log_root.mkdir(parents=True, exist_ok=True)
        self._stream = self.log_path.open("x", encoding="utf-8", newline="\n")
        self._original_stdout = sys.stdout
        self._original_stderr = sys.stderr
        sys.stdout = _TeeTextIO(self._original_stdout, self._stream)
        sys.stderr = _TeeTextIO(self._original_stderr, self._stream)
        self._write_header()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        exc_traceback: TracebackType | None,
    ) -> bool:
        duration_seconds = time.perf_counter() - self.started_clock
        finished_at = datetime.now().astimezone()
        stream = self._stream
        if stream is not None:
            if exc_type is None:
                self._write_line("")
                self._write_line("status: success")
                self._write_line(f"finished_at: {finished_at.isoformat()}")
                self._write_line(f"duration_seconds: {duration_seconds:.3f}")
            elif issubclass(exc_type, SystemExit):
                exit_code = exc_value.code if isinstance(exc_value, SystemExit) else 1
                self._write_line("")
                self._write_line(f"status: exit_{exit_code}")
                self._write_line(f"finished_at: {finished_at.isoformat()}")
                self._write_line(f"duration_seconds: {duration_seconds:.3f}")
            else:
                self._write_line("")
                self._write_line("status: failed")
                self._write_line(f"finished_at: {finished_at.isoformat()}")
                self._write_line(f"duration_seconds: {duration_seconds:.3f}")
                self._write_line(f"error_type: {exc_type.__name__}")
                self._write_line(f"error_message: {exc_value}")
                self._write_line("traceback:")
                traceback.print_exception(
                    exc_type,
                    exc_value,
                    exc_traceback,
                    file=stream,
                )
            self._write_line(f"log_file: {self.log_path}")
            stream.flush()
            stream.close()
            self._stream = None

        if self._original_stdout is not None:
            sys.stdout = self._original_stdout
            self._original_stdout.write(f"\nLog file: {self.log_path}\n")
            self._original_stdout.flush()
        if self._original_stderr is not None:
            sys.stderr = self._original_stderr
        return False

    def _allocate_path(self) -> Path:
        stamp = self.started_at.strftime("%Y%m%d_%H%M%S")
        safe_command = "".join(
            character if character.isalnum() or character in {"-", "_"} else "_"
            for character in self.command
        )
        base_name = f"{safe_command}_{stamp}_{os.getpid()}"
        candidate = self.log_root / f"{base_name}.log"
        suffix = 1
        while candidate.exists():
            candidate = self.log_root / f"{base_name}_{suffix}.log"
            suffix += 1
        return candidate

    def _write_header(self) -> None:
        self._write_line("run_pipeline command log")
        self._write_line(f"version: {self.version}")
        self._write_line(f"command: {self.command}")
        self._write_line(f"started_at: {self.started_at.isoformat()}")
        self._write_line(f"working_directory: {Path.cwd()}")
        self._write_line(f"arguments: {self.argv!r}")
        self._write_line("")
        self._write_line("output:")

    def _write_line(self, value: str) -> None:
        if self._stream is None:
            return
        self._stream.write(value + "\n")
        self._stream.flush()
