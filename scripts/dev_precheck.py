"""Comprobación previa de solo lectura antes de empezar una tarea. Ver docs/agent_workflow.md.

Complementa a `codex_preflight.py`, no lo sustituye ni lo debilita: el preflight sigue siendo obligatorio para delegar.
Solo comprueba lo que se le pide; sin banderas revisa únicamente el estado Git del repositorio principal.

  --worktree        el worktree de Codex existe, está limpio y en una rama
  --core            entorno `.venv` del repositorio principal
  --web             entorno `.venv-web` y `web/node_modules` (del worktree si se pasa --worktree)
  --servers         puertos 3000 (web), 8000 (API) y 8100 (API simulada) libres
  --ports N [N...]  puertos concretos libres
  --spec RUTA       encargo de docs/tasks/ con plan aprobado declarado; con --model y --effort, par admitido por el preflight

Solo lee: estado Git, existencia de carpetas, conexiones locales a puertos y el encargo indicado. No lee datos privados,
no modifica archivos, no detiene procesos y no instala nada. Código de salida 1 si algún punto falla.
"""
import argparse, importlib.util, re, socket, subprocess, sys
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1]
SERVER_PORTS = (3000, 8000, 8100)
OK, WARN, FAIL = "OK    ", "AVISO ", "FALLA "


def worktree_of(main: Path) -> Path:
    return main.parent / f"{main.name}-codex"


def git_lines(repo: Path, *args: str) -> list[str] | None:
    try:
        out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.splitlines() if out.returncode == 0 else None


def check_git(repo: Path, label: str, must_be_clean: bool) -> list[tuple[str, str]]:
    if not repo.is_dir():
        return [(FAIL, f"{label}: la carpeta no existe")]
    branch = git_lines(repo, "rev-parse", "--abbrev-ref", "HEAD")
    changes = git_lines(repo, "status", "--porcelain")
    if branch is None or changes is None:
        return [(FAIL, f"{label}: no es un repositorio Git legible")]
    rows = [(OK if branch[0] != "HEAD" else WARN, f"{label}: rama {branch[0]}" + (" (HEAD desacoplado)" if branch[0] == "HEAD" else ""))]
    if changes:
        rows.append((FAIL if must_be_clean else WARN, f"{label}: {len(changes)} cambio(s) sin confirmar"))
    else:
        rows.append((OK, f"{label}: limpio"))
    return rows


def check_envs(main: Path, tree: Path, core: bool, web: bool) -> list[tuple[str, str]]:
    needed = []
    if core:
        needed.append((main / ".venv" / "Scripts" / "python.exe", ".venv (repositorio principal)"))
    if web:
        needed.append((main / ".venv-web" / "Scripts" / "python.exe", ".venv-web (repositorio principal)"))
        needed.append((tree / "web" / "node_modules", f"web/node_modules ({'worktree' if tree != main else 'repositorio principal'})"))
    return [(OK if path.exists() else FAIL, f"entorno {label}" + ("" if path.exists() else ": falta")) for path, label in needed]


def port_busy(port: int) -> bool:
    for host in ("127.0.0.1", "::1"):
        family = socket.AF_INET6 if ":" in host else socket.AF_INET
        with socket.socket(family, socket.SOCK_STREAM) as probe:
            probe.settimeout(0.3)
            if probe.connect_ex((host, port)) == 0:
                return True
    return False


def port_owner(port: int) -> str:
    """PID y nombre del proceso que escucha en el puerto, si Windows lo informa; solo para avisar, nunca para detenerlo."""
    try:
        net = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, timeout=15).stdout
        pid = next((m.group(1) for line in net.splitlines() if (m := re.search(rf":{port}\s+\S+\s+LISTENING\s+(\d+)", line))), "")
        if not pid:
            return ""
        task = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=15).stdout
        name = task.split(",")[0].strip('"') if task.strip().startswith('"') else "?"
        return f" (PID {pid}, {name})"
    except (OSError, subprocess.TimeoutExpired):
        return ""


def check_ports(ports) -> list[tuple[str, str]]:
    rows = []
    for port in ports:
        if port_busy(port):
            rows.append((FAIL, f"puerto {port} ocupado{port_owner(port)}: no lo detengas si lo inició el usuario; pídele que lo cierre"))
        else:
            rows.append((OK, f"puerto {port} libre"))
    return rows


def allowed_pairs(main: Path):
    """Pares modelo/esfuerzo que admite el preflight; se lee de su propio código para no duplicarlos."""
    try:
        spec = importlib.util.spec_from_file_location("codex_preflight", main / "scripts" / "codex_preflight.py")
        if spec is None or spec.loader is None:
            return None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return dict(module.ALLOWED)
    except Exception:
        return None


def check_spec(main: Path, spec: Path, model: str | None, effort: str | None) -> list[tuple[str, str]]:
    tasks = (main / "docs" / "tasks").resolve()
    spec = spec.resolve()
    if spec.parent != tasks or spec.suffix != ".md" or not spec.is_file() or not spec.stat().st_size:
        return [(FAIL, "encargo: debe ser un .md no vacío de docs/tasks/")]
    text = spec.read_text(encoding="utf8", errors="replace")
    rows = [(OK, f"encargo: {spec.name}")]
    if re.search(r"plan\s+(ya\s+)?aprobado", text, re.I):
        rows.append((OK, "encargo: declara el plan aprobado (Codex no volverá a pedirlo)"))
    else:
        rows.append((FAIL, "encargo: no declara «plan aprobado»; Codex puede detenerse a pedir confirmación"))
    for label, rx in (("autorizaciones", r"autorizaci"), ("alcance o límites", r"alcance|l[ií]mites"), ("criterios de aceptación", r"criterios de aceptaci")):
        rows.append((OK, f"encargo: menciona {label}") if re.search(rx, text, re.I) else (WARN, f"encargo: no menciona {label}"))
    if model or effort:
        pairs = allowed_pairs(main)
        if pairs is None:
            rows.append((WARN, "modelo: no se pudo leer ALLOWED de codex_preflight.py"))
        elif effort in pairs.get(model or "", ()):
            rows.append((OK, f"modelo y esfuerzo admitidos: {model} {effort}"))
        else:
            rows.append((FAIL, f"modelo y esfuerzo no admitidos por el preflight: {model} {effort}; admitidos: {pairs}"))
    return rows


def run(main: Path, args) -> list[tuple[str, str]]:
    tree = worktree_of(main) if args.worktree else main
    rows = check_git(main, "repositorio principal", must_be_clean=False)
    if args.worktree:
        rows += check_git(tree, "worktree", must_be_clean=True)
    rows += check_envs(main, tree, args.core, args.web)
    ports = list(SERVER_PORTS) if args.servers else []
    ports += [p for p in (args.ports or []) if p not in ports]
    rows += check_ports(ports)
    if args.spec:
        rows += check_spec(main, Path(args.spec), args.model, args.effort)
    return rows


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Comprobación previa de solo lectura; no sustituye a codex_preflight.py.")
    p.add_argument("--worktree", action="store_true")
    p.add_argument("--core", action="store_true")
    p.add_argument("--web", action="store_true")
    p.add_argument("--servers", action="store_true")
    p.add_argument("--ports", type=int, nargs="+")
    p.add_argument("--spec")
    p.add_argument("--model")
    p.add_argument("--effort")
    return p


def main(argv) -> int:
    rows = run(MAIN, parser().parse_args(argv))
    for status, text in rows:
        print(status + text)
    failed = any(status == FAIL for status, _ in rows)
    print("Precheck fallido: corrige antes de empezar." if failed else "Precheck correcto. Para delegar, el preflight sigue siendo obligatorio.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
