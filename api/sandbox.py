import math
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from .analysis_child import MEMORY_EXIT, OUTPUT_EXIT, START
from .engine_schemas import Engine, EngineOutput, Failure
from .errors import ApiError
from .schemas import ChildAnalysis, Unreadable
from .settings import OUTPUT_LIMIT, Settings
from .transport import OutputError, decode_engine, decode_result
from .windows_job import WindowsJob

CHILD = Path(__file__).with_name("analysis_child.py").resolve()
POLL_S = 0.025
FILE_LIMIT_SIGNAL = getattr(signal, "SIGXFSZ", None)
CPU_LIMIT_SIGNAL = getattr(signal, "SIGXCPU", None)
WINDOWS_MEMORY_STATUS = {0xC0000017, 0xC000009A, 0xC000012D}


def stop_tree(process: subprocess.Popen, job: WindowsJob | None):
    if job is not None:
        # El último handle debe seguir abierto para consultar los procesos activos.
        if job.terminate():
            process.wait()
            job.wait_until_empty()
            return
        job.close()
    if os.name != "nt":
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    elif process.poll() is None:
        # También cubre un fallo al asignar el proceso al Job Object.
        process.kill()
    process.wait()


class EngineFailure(Exception):
    def __init__(self, reason: Failure):
        self.reason: Failure = reason
        super().__init__(reason)


def run_analysis(source: Path, work_dir: Path, settings: Settings, *, stub: Path | None = None
                 ) -> ChildAnalysis | Unreadable:
    return decode_result(_run_child(source, work_dir, settings.analysis_memory_mb, settings.analysis_timeout_s,
                                    [], stub))


def run_engine(engine: Engine, source: Path, work_dir: Path, settings: Settings, *, stub: Path | None = None
               ) -> EngineOutput:
    try:
        data = _run_child(source, work_dir, settings.analysis_memory_mb, settings.engine_timeout_s,
                          ["--engine", engine, str(settings.catalog_dir)], stub)
    except ApiError as exc:
        raise EngineFailure("engine_memory" if exc.detail.code == "analysis_memory" else "engine_timeout") from None
    except OutputError:
        raise EngineFailure("engine_output") from None
    except Exception:
        raise EngineFailure("engine_error") from None
    try:
        return decode_engine(data, engine)
    except MemoryError:
        raise EngineFailure("engine_memory") from None
    except Exception:
        raise EngineFailure("engine_output") from None


def _run_child(source: Path, work_dir: Path, memory_mb: int, timeout: float, options: list[str],
               stub: Path | None) -> bytes:
    output = work_dir / "analysis.json"
    memory = memory_mb * 1024 * 1024
    command = [sys.executable, "-X", "utf8", "-P", "-E", "-B", "-s", str(CHILD),
               str(source), str(output), str(memory), str(OUTPUT_LIMIT),
               str(math.ceil(timeout)), str(os.getpid()), *options]
    if stub is not None:
        command.append(str(stub))
    env = {"TMP": str(work_dir), "TEMP": str(work_dir), "TMPDIR": str(work_dir)}
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    job = WindowsJob(memory) if os.name == "nt" else None
    try:
        deadline = time.monotonic() + timeout
        with subprocess.Popen(
            command, cwd=work_dir, env=env, stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=os.name != "nt",
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        ) as process:
            assigned_job = None
            try:
                if job is not None:
                    job.assign(process.pid)
                    assigned_job = job
                assert process.stdin is not None
                process.stdin.write(START)
                process.stdin.close()
                while True:
                    status = process.poll()
                    # SIGKILL por sí solo no distingue el límite duro de otras causas.
                    if CPU_LIMIT_SIGNAL is not None and status == -CPU_LIMIT_SIGNAL:
                        raise ApiError("analysis_timeout")
                    if (job is not None and job.memory_exceeded()) or status == MEMORY_EXIT or (
                            os.name == "nt" and status is not None and status & 0xFFFFFFFF in WINDOWS_MEMORY_STATUS):
                        raise ApiError("analysis_memory")
                    if status == OUTPUT_EXIT or (
                            status is not None and FILE_LIMIT_SIGNAL is not None and status == -FILE_LIMIT_SIGNAL):
                        raise OutputError("La salida del subproceso supera el límite.")
                    if output.exists() and output.stat().st_size > OUTPUT_LIMIT:
                        raise OutputError("La salida del subproceso supera el límite.")
                    if status is not None:
                        if status != 0:
                            raise RuntimeError("Falló el subproceso.")
                        break
                    if time.monotonic() >= deadline:
                        raise ApiError("analysis_timeout")
                    time.sleep(POLL_S)
            finally:
                stop_tree(process, assigned_job)
    finally:
        if job is not None:
            job.close()

    try:
        with output.open("rb") as result:
            data = result.read(OUTPUT_LIMIT + 1)
    except FileNotFoundError:
        raise OutputError("Falta la salida del subproceso.") from None
    if len(data) > OUTPUT_LIMIT:
        raise OutputError("La salida del subproceso supera el límite.")
    return data
