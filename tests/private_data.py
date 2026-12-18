"""Único acceso de las pruebas a datos privados: grabaciones y resultados en data/, config.local.toml y research/_local.

Bloqueado por defecto, con dos capas:
1. Puerta explícita. Las pruebas con partidas reales piden aquí sus rutas. Sin RTSLAB_ALLOW_PRIVATE_RECORDINGS=1
   reciben listas vacías o se omiten, sin listar ni abrir nada. La mera presencia de archivos en data/raw no basta.
2. Bloqueo en tiempo de ejecución. Al importar este módulo se instala un audit hook de Python (sys.addaudithook)
   que hace fallar con PermissionError cualquier apertura o listado de esas rutas sin la variable, también si lo
   intenta código de la app que la prueba ejecuta de forma indirecta.

Es una protección contra accesos accidentales, no un sandbox: no cubre extensiones nativas que abran archivos
sin pasar por Python, subprocesos ni código que la desactive a propósito.

En POSIX, el evento open omite el descriptor del directorio padre. Para los hijos abiertos directamente por
shutil._rmtree_safe_fd usamos la ruta que conserva shutil si el descriptor identifica a su padre. La ruta
resultante pasa por el mismo bloqueo y no se concede acceso de lectura a datos privados. Si falta la función
interna se conserva el chequeo habitual. La comprobación de identidad es puntual y queda expuesta a cambios
concurrentes de rutas. Los open con dir_fd de otros llamadores conservan el chequeo habitual contra el cwd.
El evento shutil.rmtree bloquea el borrado de una ruta privada y de sus ancestros, incluida la raíz protegida,
antes de listar o borrar entradas. Una ruta relativa de rmtree con dir_fd requiere que se verifique su base.

La variable solo la define el usuario, para una ejecución concreta. run_tests.bat la borra y los encargos a
agentes no la definen. tests/test_private_guard.py comprueba que ninguna otra prueba acceda directamente.
"""
import os
import shutil
import sys
import unittest
from pathlib import Path

ENV = "RTSLAB_ALLOW_PRIVATE_RECORDINGS"
BLOCKED = f"datos privados bloqueados: solo con {ENV}=1 en una ejecución autorizada"
ROOT = Path(__file__).resolve().parents[1]
# Subcarpetas públicas de data/: catálogo importado de aoe2techtree y muestras de SAGE.
PUBLIC = ("knowledge", "external")
# glob ignora los errores de os.scandir: sus propios eventos hacen que el bloqueo sea visible y no una lista vacía.
_EVENTS = frozenset({"open", "os.scandir", "os.listdir", "pathlib.Path.glob", "pathlib.Path.rglob",
                     "glob.glob", "shutil.rmtree"})
_RMTREE_FD_CODE = getattr(getattr(shutil, "_rmtree_safe_fd", None), "__code__", None)
_UNVERIFIED_FD = "ruta relativa con directorio padre sin verificar"
_guarded: list[tuple[str, str]] = []   # (ruta normalizada, etiqueta sin datos personales)
_exempt: list[str] = []
attempts: list[tuple[str, str]] = []   # intentos bloqueados (evento, etiqueta), para las pruebas del guardián


def allowed() -> bool:
    return os.environ.get(ENV) == "1"


def reason(missing: str) -> str:
    """Motivo de omisión: bloqueo si falta la autorización; si no, el dato que falta."""
    return missing if allowed() else BLOCKED


def config() -> dict:
    """Configuración local (rutas y profile IDs). Sin autorización omite la prueba sin leer nada."""
    if not allowed():
        raise unittest.SkipTest(BLOCKED)
    from rtslab import config as C
    return C.load()


def raw_dir() -> Path:
    return config()["data_dir"] / "raw"


def processed_path(name: str) -> Path:
    return config()["data_dir"] / "processed" / name


def profile_ids() -> list:
    return config()["my_profile_ids"]


def recordings() -> list[Path]:
    """Grabaciones de data/raw. Sin autorización, lista vacía y la carpeta ni se lista."""
    if not allowed():
        return []
    raw = raw_dir()
    return sorted(raw.glob("*.aoe2record")) if raw.is_dir() else []


def manifest() -> list[dict]:
    """Filas del manifiesto de data/raw. Sin autorización, lista vacía y el archivo ni se abre."""
    if not allowed():
        return []
    from rtslab.ingest import ingest as I
    return I.load_manifest(raw_dir() / "manifest.jsonl")


def isolate_local_config(root, add_cleanup) -> None:
    """Para pruebas que ejecutan código de la app que llama a config.load() (la app, los iconos por defecto):
    config.local.toml se busca en `root` y no hay carpeta de grabaciones. `add_cleanup`: self.addCleanup o
    unittest.addModuleCleanup."""
    from unittest import mock
    from rtslab import config as C
    for patcher in (mock.patch.object(C, "ROOT", Path(root)), mock.patch.dict(os.environ, {"RTSLAB_REPLAY_DIR": ""})):
        patcher.start()
        add_cleanup(patcher.stop)


def _norm(path) -> str:
    return os.path.normcase(os.path.abspath(path))


def protect(root):
    """Protege las rutas privadas bajo `root`. Devuelve una función que retira la protección añadida."""
    root = Path(root)
    added = [(_norm(root / "config.local.toml"), "config.local.toml"), (_norm(root / "data"), "data"),
             (_norm(root / "research" / "_local"), "research/_local")]
    exempt = [_norm(root / "data" / sub) for sub in PUBLIC]
    _guarded.extend(added)
    _exempt.extend(exempt)

    def undo():
        for item in added:
            _guarded.remove(item)
        for item in exempt:
            _exempt.remove(item)
    return undo


def _label(path: str):
    if any(path == e or path.startswith(e + os.sep) for e in _exempt):
        return None
    for guarded, label in _guarded:
        if path == guarded or path.startswith(guarded + os.sep):
            return label
    return None


def _same_directory(fd: int, path: str) -> bool:
    try:
        return os.path.samestat(os.fstat(fd), os.stat(path))
    except OSError:
        return False


def _rmtree_label(path: str):
    label = _label(path)
    if label:
        return label
    prefix = os.path.join(path, "")
    for guarded, label in _guarded:
        if guarded.startswith(prefix):
            return label
    return None


def _hook(event, args):
    if event not in _EVENTS or not args or not _guarded or allowed():
        return
    target = args[0]
    if target is None or isinstance(target, int):  # descriptor ya abierto o directorio actual implícito
        return
    try:
        path = os.fsdecode(target)
        normalized = _norm(path)
    except (TypeError, ValueError):
        return
    if event == "shutil.rmtree":
        dir_fd = args[1]
        if dir_fd is not None and not os.path.isabs(path) and not _same_directory(dir_fd, "."):
            label = _UNVERIFIED_FD
        else:
            label = _rmtree_label(normalized) or _rmtree_label(_norm(os.path.realpath(path)))
    else:
        label = _label(normalized)
        if event == "open" and _RMTREE_FD_CODE is not None and os.path.basename(path) == path:
            caller = sys._getframe(1)
            # orig_entry solo existe al recorrer un hijo. La ruta inicial se verifica en shutil.rmtree.
            if caller.f_code is _RMTREE_FD_CODE and caller.f_locals.get("orig_entry") is not None:
                full_path = caller.f_locals["path"]
                dir_fd = caller.f_locals["dirfd"]
                if _same_directory(dir_fd, os.path.dirname(full_path) or "."):
                    label = _label(_norm(full_path)) or _label(_norm(os.path.realpath(full_path)))
                else:
                    label = _UNVERIFIED_FD
    if label:
        attempts.append((event, label))
        raise PermissionError(f"{event} sobre {label} bloqueado en pruebas; {BLOCKED}")


protect(ROOT)
sys.addaudithook(_hook)  # no se puede retirar: queda inactivo con la autorización o sin rutas protegidas
