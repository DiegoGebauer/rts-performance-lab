"""Comprueba las restricciones de Codex sobre su worktree y solo entonces delega.

Uso: python scripts/codex_preflight.py                              solo comprueba; no invoca ningún modelo
     python scripts/codex_preflight.py <modelo> <esfuerzo> <spec>   comprueba y, solo si todo pasa, delega
El worktree es siempre ../<repo>-codex; el encargo, un .md de docs/tasks/. Ver docs/agent_workflow.md.

No crea denegaciones de lectura: si una ruta privada no tiene la suya (ACL de Windows para CodexSandboxUsers), se detiene.
"""
import io, json, os, re, shutil, socket, subprocess, sys, tempfile, time, tomllib
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1]
WORKTREE = MAIN.parent / f"{MAIN.name}-codex"
PROFILE = "rtslab"
# xhigh, max, ultra y Persistent mode no están autorizados para ningún modelo (decisión del usuario, 2026-12-18).
ALLOWED = {"gpt-6-luna": ("low", "medium"), "gpt-6.2-sol": ("medium", "high"), "gpt-6.3-astra": ("medium", "high")}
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


def exec_args(restrictions, model, effort, events=False):
    # events=True añade --json: los eventos permiten registrar uso y esfuerzo sin cambiar ninguna restricción.
    return ["exec", "--strict-config", "--ignore-rules", "-C", str(WORKTREE), "-m", model,
            "-c", f'model_reasoning_effort="{effort}"', *restrictions, *(["--json"] if events else []), "-"]


def session_facts(thread_id):
    """Modelo y esfuerzo efectivos y uso total de la sesión, leídos del registro local de Codex de ESTA delegación.

    Solo se extraen esos campos (nunca el contenido de la conversación) y solo del archivo cuyo nombre lleva el id del hilo."""
    root = Path.home() / ".codex" / "sessions"
    found = next(iter(root.rglob(f"rollout-*{thread_id}.jsonl")), None) if thread_id and root.is_dir() else None
    if not found:
        return None
    models, total = set(), None
    try:
        with found.open(encoding="utf8", errors="replace") as lines:
            for line in lines:
                if '"turn_context"' not in line and '"token_count"' not in line:
                    continue
                try:
                    payload = json.loads(line).get("payload") or {}
                except ValueError:
                    continue
                if "model" in payload and "effort" in payload:
                    models.add((payload["model"], payload["effort"]))
                info = payload.get("info") if payload.get("type") == "token_count" else None
                if isinstance(info, dict) and isinstance(info.get("total_token_usage"), dict):
                    total = info["total_token_usage"]  # acumulado de la sesión: se queda con el último
    except OSError:
        return None
    return {"efectivos": sorted(models), "total": total}


def decode(raw):
    """Salida de Codex como texto: UTF-8 y, si Windows la entregó en la página de códigos local, cp1252; nunca falla."""
    try:
        return raw.decode("utf8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def delegate(restrictions, model, effort, spec):
    """Lanza Codex, reenvía su salida y añade una línea REGISTRO con lo que Codex informa (nada se estima ni se convierte a cuota)."""
    out = sys.stdout
    if isinstance(out, io.TextIOWrapper):  # redirigida a un archivo, la consola de Windows usa cp1252 y fallaba al imprimir tildes
        out.reconfigure(encoding="utf8", errors="replace")
    start = time.monotonic()
    run = subprocess.run(codex_cmd(*exec_args(restrictions, model, effort, events=True)), input=spec.read_bytes(),
                         stdout=subprocess.PIPE, env=clean_env())
    completed, thread = [], None
    for line in decode(run.stdout).splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            event = None
        if isinstance(event, dict):
            if event.get("type") == "thread.started":
                thread = event.get("thread_id")
            elif event.get("type") == "turn.completed" and isinstance(event.get("usage"), dict):
                completed.append(event["usage"])
        print(line)
    # El uso de turn.completed es ACUMULADO (en una sesión de un turno coincide con total_token_usage del registro de Codex):
    # sumar los turnos lo contaría dos veces, así que se informa el último.
    usage = completed[-1] if completed else None
    facts = session_facts(thread)
    record = {"modelo_solicitado": model, "esfuerzo_solicitado": effort, "segundos": round(time.monotonic() - start, 1),
              "codigo_salida": run.returncode, "uso_informado_por_codex": usage or "no informado",
              "turnos_completados": len(completed)}
    if facts and facts["efectivos"]:
        record["efectivo"] = [{"modelo": m, "esfuerzo": e} for m, e in facts["efectivos"]]
        record["efectivo_coincide_con_lo_solicitado"] = facts["efectivos"] == [(model, effort)]
    else:
        record["efectivo"] = "no observable"
    if usage and facts and facts["total"]:
        record["uso_coincide_con_el_registro_de_codex"] = all(facts["total"].get(k) == v for k, v in usage.items())
    print("REGISTRO " + json.dumps(record, ensure_ascii=False))
    return run.returncode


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


def catalog_status():
    """{modelo: esfuerzos de ALLOWED que el catálogo local de Codex no ofrece}; None si no se puede leer. No llama a ningún modelo."""
    run = codex("debug", "models")
    try:
        catalog = {m["slug"]: {x["effort"] for x in m.get("supported_reasoning_levels", [])} for m in json.loads(run.stdout)["models"]}
    except (ValueError, KeyError, TypeError):
        return None
    return {model: [e for e in efforts if e not in catalog.get(model, set())] for model, efforts in ALLOWED.items()}


def catalog_results(status, model=None, effort=None):
    """Solo el par que se va a delegar puede bloquear; un modelo no disponible que no se usa es un aviso, no un fallo."""
    if status is None:
        return ({"catálogo de Codex legible": False} if model else {}), ["no se pudo leer el catálogo de Codex; sus modelos no se verificaron"]
    results, warnings = {}, []
    if model:
        results[f"{model} {effort} existe en el catálogo de Codex"] = effort not in status.get(model, [effort])
    for name, missing in status.items():
        if missing and not (name == model and missing == [effort]):
            warnings.append(f"{name}: el catálogo no ofrece {', '.join(missing)}; no bloquea las demás delegaciones")
    return results, warnings


def check(restrictions, model=None, effort=None):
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
    # El encargo vacío no valida el modelo ni el esfuerzo: se comprueban contra el catálogo local de Codex (sin llamar a ningún modelo).
    extra, warnings = catalog_results(catalog_status(), model, effort)
    results.update(extra)

    for name, ok in results.items():
        print(("OK    " if ok else "FALLA ") + name)
    for warning in warnings:
        print("AVISO " + warning)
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
    if not check(restrictions, model or None, effort or None):
        sys.exit("Preflight fallido: no se delega.")
    if argv:
        sys.exit(delegate(restrictions, model, effort, spec))


if __name__ == "__main__":
    main(sys.argv[1:])
