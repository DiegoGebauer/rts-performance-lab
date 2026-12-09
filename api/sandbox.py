import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from pydantic import TypeAdapter

from .analysis_child import MEMORY_EXIT, START
from .errors import ApiError
from .schemas import MatchAnalysis, Unreadable
from .settings import OUTPUT_LIMIT, Settings
from .windows_job import WindowsJob

CHILD = Path(__file__).with_name("analysis_child.py").resolve()
RESULT = TypeAdapter(MatchAnalysis | Unreadable)
POLL_S = 0.025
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


def run_analysis(source: Path, work_dir: Path, settings: Settings, *, stub: Path | None = None
                 ) -> MatchAnalysis | Unreadable:
    output = work_dir / "analysis.json"
    memory = settings.analysis_memory_mb * 1024 * 1024
    command = [sys.executable, "-X", "utf8", "-P", "-E", "-B", "-s", str(CHILD),
               str(source), str(output), str(memory), str(OUTPUT_LIMIT)]
    if stub is not None:
        command.append(str(stub))
    env = {"TMP": str(work_dir), "TEMP": str(work_dir), "TMPDIR": str(work_dir)}
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    job = WindowsJob(memory) if os.name == "nt" else None
    try:
        deadline = time.monotonic() + settings.analysis_timeout_s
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
                    if (job is not None and job.memory_exceeded()) or status == MEMORY_EXIT or (
                            os.name == "nt" and status is not None and status & 0xFFFFFFFF in WINDOWS_MEMORY_STATUS):
                        raise ApiError("analysis_memory")
                    if status is not None:
                        if status != 0:
                            raise RuntimeError("Falló el subproceso.")
                        break
                    if time.monotonic() >= deadline:
                        raise ApiError("analysis_timeout")
                    if output.exists() and output.stat().st_size > OUTPUT_LIMIT:
                        raise RuntimeError("La salida del subproceso supera el límite.")
                    time.sleep(POLL_S)
            finally:
                stop_tree(process, assigned_job)
    finally:
        if job is not None:
            job.close()

    with output.open("rb") as result:
        data = result.read(OUTPUT_LIMIT + 1)
    if len(data) > OUTPUT_LIMIT:
        raise RuntimeError("La salida del subproceso supera el límite.")
    return RESULT.validate_json(data)
