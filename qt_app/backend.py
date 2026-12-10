from __future__ import annotations

import json
import os
import signal
import time
from pathlib import Path
import sys

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, Signal

from core_modules.runtime_paths import application_root, resource_root


class ApiProcess(QObject):
    """Run the existing JSON API without a console window."""

    log = Signal(str)
    started = Signal()
    finished = Signal(dict)
    failed = Signal(str)
    runningChanged = Signal(bool)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self.process.started.connect(self._started)
        self.process.readyReadStandardError.connect(self._stderr)
        self.process.readyReadStandardOutput.connect(self._stdout)
        self.process.finished.connect(self._finished)
        self._stdout_buffer = bytearray()
        self.control_path: Path | None = None

    @property
    def running(self) -> bool:
        return self.process.state() != QProcess.ProcessState.NotRunning

    def start_request(self, request: dict) -> None:
        if self.running:
            raise RuntimeError("A backend task is already running.")
        self._stdout_buffer.clear()
        self.control_path = Path(request["output_dir"]) / ".solver_control.json"
        if getattr(sys, "frozen", False):
            program = application_root() / "AutoFoilCLI.exe"
            arguments = ["run", "--request", "-"]
        else:
            program = Path(sys.executable)
            arguments = [str(resource_root() / "portable_entry.py"), "run", "--request", "-"]
        self.process.setProgram(str(program))
        self.process.setArguments(arguments)
        self.process.setWorkingDirectory(str(resource_root()))
        self.process.start()
        if not self.process.waitForStarted(5000):
            raise RuntimeError(self.process.errorString())
        payload = json.dumps(request, ensure_ascii=False).encode("utf-8")
        self.process.write(payload)
        self.process.closeWriteChannel()

    def terminate(self) -> None:
        if self.running:
            self.process.terminate()
            if not self.process.waitForFinished(2500):
                self.process.kill()

    def send_control(self, command: str) -> bool:
        if not self.running or self.control_path is None:
            return False
        if not self.control_path.parent.is_dir():
            return False
        payload = {"command": command, "serial": time.time_ns()}
        temporary = self.control_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload), encoding="utf-8")
        temporary.replace(self.control_path)
        return True

    def _started(self) -> None:
        self.runningChanged.emit(True)
        self.started.emit()

    def _stderr(self) -> None:
        text = bytes(self.process.readAllStandardError()).decode("utf-8", errors="replace")
        if text:
            self.log.emit(text.rstrip())

    def _stdout(self) -> None:
        self._stdout_buffer.extend(bytes(self.process.readAllStandardOutput()))

    def _finished(self, exit_code: int, _status: QProcess.ExitStatus) -> None:
        self.runningChanged.emit(False)
        raw = bytes(self._stdout_buffer).decode("utf-8", errors="replace").strip()
        try:
            result = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            self.failed.emit(f"Backend returned invalid JSON (exit {exit_code}):\n{raw[-2000:]}")
            return
        if exit_code or not result.get("ok", False):
            error = result.get("error", {})
            self.failed.emit(error.get("message") or f"Backend failed with exit {exit_code}.")
        else:
            self.finished.emit(result)


class OptimizerProcess(QObject):
    """Stream the existing adjoint optimizer through Qt's event loop."""

    log = Signal(str)
    finished = Signal(int)
    runningChanged = Signal(bool)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.started.connect(lambda: self.runningChanged.emit(True))
        self.process.readyReadStandardOutput.connect(self._output)
        self.process.finished.connect(self._finished)
        self.canceled = False
        self._worker_log: Path | None = None
        self._log_offset = 0
        self._log_timer = QTimer(self)
        self._log_timer.setInterval(250)
        self._log_timer.timeout.connect(self._read_worker_log)

    @property
    def running(self) -> bool:
        return self.process.state() != QProcess.ProcessState.NotRunning

    def start(self, config_path: Path) -> None:
        if self.running:
            raise RuntimeError("An optimization task is already running.")
        self.canceled = False
        self._worker_log = config_path.with_suffix(".worker.log")
        self._log_offset = 0
        worker_args = ["--worker", "optimize", str(config_path), "--worker-log", str(self._worker_log)]
        if getattr(sys, "frozen", False):
            program = Path(sys.executable)
            arguments = worker_args
        else:
            program = Path(sys.executable)
            arguments = [
                str(resource_root() / "portable_entry.py"),
                *worker_args,
            ]
        env = QProcessEnvironment.systemEnvironment()
        env.insert("SU2_STUDIO_CONTAIN_WORKER", "1")
        self.process.setProcessEnvironment(env)
        self.process.setProgram(str(program))
        self.process.setArguments(arguments)
        self.process.setWorkingDirectory(str(resource_root()))
        self.process.start()
        if not self.process.waitForStarted(5000):
            raise RuntimeError(self.process.errorString())
        self._log_timer.start()

    def terminate(self) -> None:
        if self.running:
            self.canceled = True
            if os.name != "nt":
                try:
                    os.killpg(self.process.processId(), signal.SIGKILL)
                except ProcessLookupError:
                    pass
            self.process.kill()
            self.process.waitForFinished(3000)

    def _read_worker_log(self) -> None:
        if self._worker_log is None:
            return
        try:
            with self._worker_log.open("rb") as stream:
                stream.seek(self._log_offset)
                lines = stream.read()
        except OSError:
            return
        end = lines.rfind(b"\n") + 1
        if end:
            self._log_offset += end
            self.log.emit(lines[:end].decode("utf-8", errors="replace").rstrip())

    def _output(self) -> None:
        text = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        if text:
            self.log.emit(text.rstrip())

    def _finished(self, exit_code: int, _status: QProcess.ExitStatus) -> None:
        self._log_timer.stop()
        self._read_worker_log()
        self.runningChanged.emit(False)
        self.finished.emit(exit_code)
