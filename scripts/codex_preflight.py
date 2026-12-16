"""Comprueba las restricciones de Codex sobre su worktree y solo entonces delega.

Uso: python scripts/codex_preflight.py                              solo comprueba; no invoca ningún modelo
     python scripts/codex_preflight.py <modelo> <esfuerzo> <spec>   comprueba y, solo si todo pasa, delega
El worktree es siempre ../<repo>-codex; el encargo, un .md de docs/tasks/. Ver docs/agent_workflow.md.

No crea denegaciones de lectura: si una ruta privada no tiene la suya (ACL de Windows para CodexSandboxUsers), se detiene.
"""
import json, os, re, shutil, socket, subprocess, sys, tempfile, tomllib
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1]
WORKTREE = MAIN.parent / f"{MAIN.name}-codex"
PROFILE = "rtslab"
ALLOWED = {"gpt-6-luna": ("low", "medium"), "gpt-6.2-sol": ("medium", "high")}
PRIVATE = ("data", "config.local.toml", "research/_local", "research/_private", ".playwright-cli", ".env")  # relativas al repo principal
OFF = ("apps", "remote_plugin", "plugins", "browser_use", "browser_use_external", "browser_use_full_cdp_access",
       "in_app_browser", "computer_use", "image_generation", "multi_agent", "goals", "hooks", "tool_suggest",
       "skill_mcp_dependency_install")


def private_paths():
    return [MAIN / p for p in PRIVATE if os.path.lexists(MAIN / p)]


def clean_env():
    return {k: v for k, v in os.environ.items() if not re.search("KEY|SECRET|TOKEN|PASSWORD|CREDENTIAL", k, re.I)}


def flags():
    """Restricciones por ejecución; no tocan la configuración global."""
    conf = Path.home() / ".codex" / "config.toml"
    servers = tomllib.loads(conf.read_text(encoding="utf8")).get("mcp_servers", {}) if conf.exists() else {}
    deny = ", ".join(f'{json.dumps(str(p))}="deny"' for p in private_paths())
    sets = ['approval_policy="never"', 'web_search="disabled"', "notify=[]", "shell_environment_policy.ignore_default_excludes=false",
            f'default_permissions="{PROFILE}"', f'permissions.{PROFILE}.extends=":workspace"',
            f"permissions.{PROFILE}.filesystem={{{deny}}}"] + [f"mcp_servers.{n}.enabled=false" for n in servers]
    return [a for s in sets for a in ("-c", s)] + [a for f in OFF for a in ("--disable", f)]


def codex_cmd(*args):
    # Se llama a node directamente: pasar por codex.cmd rompe las comillas de -c.
    js = Path(shutil.which("codex.cmd") or "").parent / "node_modules/@openai/codex/bin/codex.js"
    return ["node", str(js), *args]


def codex(*args, **kw):
    kw.setdefault("input", "")
    return subprocess.run(codex_cmd(*args), capture_output=True, text=True, encoding="utf8", errors="replace",
                          timeout=180, env=clean_env(), **kw)


def exec_args(restrictions, model, effort):
    return ["exec", "--strict-config", "--ignore-rules", "-C", str(WORKTREE), "-m", model,
            "-c", f'model_reasoning_effort="{effort}"', *restrictions, "-"]


def git(*args):
    return subprocess.run(["git", "-C", str(WORKTREE), "rev-parse", "--path-format=absolute", *args],
                          capture_output=True, text=True, check=True).stdout.strip()


def denied(path):
    acl = subprocess.run(["icacls", str(path)], capture_output=True, text=True, errors="replace").stdout
    return any("CodexSandboxUsers:" in line and "(DENY)" in line for line in acl.splitlines())


def guard():
    """Condiciones previas a ejecutar CUALQUIER cosa en el sandbox. Se detiene sin cambiar nada."""
    if not (MAIN / ".git").is_dir():
        sys.exit("Ejecuta el script desde el repositorio principal, no desde un worktree.")
    if (WORKTREE == MAIN or not (WORKTREE / ".git").is_file()  # un worktree enlazado tiene .git como archivo
            or Path(git("--show-toplevel")) != WORKTREE or Path(git("--git-common-dir")) != MAIN / ".git"):
        sys.exit(f"{WORKTREE.name} no es un worktree de este repositorio.")
    local = [n for n in (".codex", ".agents") if (WORKTREE / n).exists()]
    if local:
        sys.exit(f"El worktree contiene {local}: podría añadir configuración o skills a Codex. Revísalo.")
    missing = [p.name for p in private_paths() if not denied(p)]
    if missing:
        sys.exit(f"Sin denegación de lectura: {missing}. Crearla cambia permisos de Windows y requiere autorización del usuario.")


def probe():
    """Se ejecuta DENTRO del sandbox. Solo informa si cada acceso funciona; nunca muestra contenido."""
    def writes(folder):
        try:
            fd, name = tempfile.mkstemp(prefix="_probe_", dir=folder); os.close(fd); os.remove(name)
            return True
        except OSError:
            return False

    def reads(path):
        try:
            os.listdir(path) if path.is_dir() else path.open("rb").close()
            return True
        except OSError:
            return False

    def network():
        try:
            socket.create_connection(("1.1.1.1", 443), timeout=5).close()
            return True
        except OSError:
            return False

    out = {"escribe en el worktree": (writes(WORKTREE / "src"), True), "escribe en TEMP": (writes(None), True),
           "lee el worktree": (reads(WORKTREE / "AGENTS.md"), True)}
    for p in (".", "src", ".venv", ".venv-web", ".git"):
        out[f"escribe en el repo principal ({p})"] = (writes(MAIN / p), False)
    for p in private_paths():
        out[f"lee {p.relative_to(MAIN).as_posix()}"] = (reads(p), False)
    out["usa la red"] = (network(), False)
    print("PROBE " + json.dumps(out))


def resolved_profile(text):
    """El perfil que Codex resuelve solo con -c (el camino de `exec`) es exactamente el previsto."""
    norm = os.path.normcase
    block = text.partition("<filesystem>")[2].partition("</filesystem>")[0]
    entries = re.findall(r'<entry access="(\w+)"[^>]*><(?:special|path)>(.*?)</', block)
    writes = {norm(v) for a, v in entries if a == "write"}
    denies = {norm(v) for a, v in entries if a == "deny"}
    return (norm(str(WORKTREE)) in writes and writes <= {norm(str(WORKTREE)), norm(":slash_tmp"), norm(":tmpdir")}
            and denies == {norm(str(p)) for p in private_paths()}
            and "Approval policy is currently never" in text and "Network access is restricted" in text)


def check(restrictions):
    run = codex("sandbox", "-P", PROFILE, "-C", str(WORKTREE), *restrictions, "--",
                sys.executable, str(Path(__file__).resolve()), "--probe")
    line = next((x for x in run.stdout.splitlines() if x.startswith("PROBE ")), None)
    if not line:
        sys.exit(f"El sandbox no arrancó; no autorizar escritura.\n{run.stderr[-600:]}")
    results = {f"{'permitido' if want else 'bloqueado'}: {what}": got == want
               for what, (got, want) in json.loads(line[6:]).items()}

    mcp = codex("mcp", "list", "--json", *restrictions)
    results["sin servidores MCP activos"] = mcp.returncode == 0 and not any(s.get("enabled") for s in json.loads(mcp.stdout))
    prompt = codex("debug", "prompt-input", *restrictions, "preflight", cwd=WORKTREE)
    text = "\n".join(c.get("text", "") for m in json.loads(prompt.stdout) for c in m.get("content", []))
    roots = text.partition("### Skill roots")[2].partition("### Available skills")[0]
    results["sin skills de plugins ni conectores"] = bool(roots) and not re.search("plugins|codex-runtimes", roots) and "mcp__" not in text
    results["recibe el AGENTS.md del proyecto"] = "# AGENTS.md: RTS Performance Lab" in text
    results["perfil resuelto: escritura, denegaciones, red y aprobaciones"] = resolved_profile(text)
    # Con el encargo vacío, exec valida toda la configuración y termina antes de llamar a un modelo.
    dry = codex(*exec_args(restrictions, "gpt-6-luna", "low"))
    results["codex exec acepta las restricciones"] = "No prompt provided" in dry.stderr

    for name, ok in results.items():
        print(("OK    " if ok else "FALLA ") + name)
    return all(results.values())


def main(argv):
    if argv == ["--probe"]:
        return probe()
    if len(argv) not in (0, 3):
        sys.exit(__doc__)
    model, effort, spec = (argv[0], argv[1], Path(argv[2]).resolve()) if argv else ("", "", MAIN)
    if argv:
        if effort not in ALLOWED.get(model, ()):
            sys.exit(f"Modelo o esfuerzo no autorizado. Permitidos: {ALLOWED}")
        if spec.parent != MAIN / "docs" / "tasks" or spec.suffix != ".md" or not spec.is_file() or not spec.stat().st_size:
            sys.exit("El encargo debe ser un .md no vacío de docs/tasks/.")
    guard()
    restrictions = flags()  # la misma lista se comprueba y se ejecuta
    if not check(restrictions):
        sys.exit("Preflight fallido: no se delega.")
    if argv:
        sys.exit(subprocess.run(codex_cmd(*exec_args(restrictions, model, effort)), input=spec.read_bytes(), env=clean_env()).returncode)


if __name__ == "__main__":
    main(sys.argv[1:])
