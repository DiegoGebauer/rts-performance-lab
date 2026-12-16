"""Revisión previa al push: solo lee objetos de Git aún no publicados; no recorre el disco.

Uso: python scripts/prepush_check.py [--range A..B] [--denylist ARCHIVO]
Sale con 1 si hay algo que revisar. Indica commit, archivo, línea y motivo; nunca muestra el contenido.
Es una ayuda: no reconoce toda cifra privada, así que los documentos nuevos se leen igualmente.
"""
import argparse
import re
import subprocess
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Opcional y fuera de Git: identificadores de partidas y nombres de grabaciones, uno por línea.
DENYLIST = ROOT / "data" / "private_eval" / "denylist.txt"
ALLOWED_EMAIL = ("@users.noreply.github.com", "noreply@anthropic.com")
IDENTIFIERS = {
    "ruta de usuario": re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+(?!<)", re.I),
    "SteamID": re.compile(r"7656119\d{10}"),
    "correo": re.compile(r"[\w.+-]+@(?!users\.noreply\.github\.com|anthropic\.com)[\w-]+\.(?!png|jpg|svg)[A-Za-z]{2,}"),
    "clave privada": re.compile(r"BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY"),
    "secreto": re.compile(r"(?i)\b(?:api[_-]?key|password|secret|token)\b\s*[=:]\s*['\"][^'\"]{8,}"),
}
PRIVATE_SOURCE = re.compile(r"(?i)\bpropi[ao]s?\b|grabaci[oó]n|mis partidas|muestra local|\bELO\b"
                            r"|\b\d+\s+(?:partidas|grabaciones|avances)\b|\bmediana\b|\bp(?:50|90)\b")
# Versiones, builds y fechas no son resultados.
NOT_A_RESULT = re.compile(r"\b(?:188329|175278|6[78]\.\d|20\d\d-\d\d-\d\d)\b")
LIST_NUMBER = re.compile(r"^\s*\d+\.\s")
PROSE = (".md", ".txt")
COMMENT = re.compile(r"^\s*(?:#|//|\*|\"\"\")")


def reasons(path: str, line: str, denylist: Sequence[str] = ()) -> list[str]:
    """Motivos para revisar una línea añadida; path vacío es el mensaje del commit."""
    found = [name for name, pattern in IDENTIFIERS.items() if pattern.search(line)]
    if any(term in line for term in denylist):
        found.append("término privado")
    prose = not path or path.lower().endswith(PROSE) or COMMENT.match(line)
    if prose and PRIVATE_SOURCE.search(line) and re.search(r"\d", NOT_A_RESULT.sub("", LIST_NUMBER.sub("", line))):
        found.append("posible cifra derivada de datos privados")
    return found


def added_lines(diff: str) -> Iterable[tuple[str, int, str | None]]:
    """(archivo, línea, texto) de cada línea añadida; texto None señala un binario."""
    path, number, in_hunk = "", 0, False
    for raw in diff.split("\n"):
        line = raw.rstrip("\r")
        if line.startswith("diff --git "):
            in_hunk = False
        elif line.startswith("Binary files "):
            target = line.removesuffix(" differ").rsplit(" and ", 1)[-1]
            if target != "/dev/null":
                yield target.removeprefix("b/"), 0, None
        elif not in_hunk and line.startswith("+++ "):
            path = line[4:].removeprefix("b/")
        elif line.startswith("@@"):
            match = re.search(r"\+(\d+)", line)
            number, in_hunk = int(match[1]) if match else 0, True
        elif in_hunk and line.startswith("+"):
            yield path, number, line[1:]
            number += 1


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), "-c", "core.quotepath=false", *args], capture_output=True,
                          text=True, encoding="utf8", errors="replace", check=True).stdout


def check(revisions: Sequence[str], denylist: Sequence[str]) -> list[str]:
    problems = []
    for commit in git("rev-list", *revisions).split():
        short = commit[:8]
        author, committer, *message = git("show", "-s", "--format=%ae%n%ce%n%B", commit).split("\n")
        if any(not email.endswith(ALLOWED_EMAIL) for email in (author, committer)):
            problems.append(f"{short} correo de autor o committer no permitido")
        for number, line in enumerate(message, 1):
            problems.extend(f"{short} mensaje:{number} {reason}" for reason in reasons("", line, denylist))
        diff = git("show", "--format=", "--no-color", "--unified=0", "--no-textconv", "--no-ext-diff",
                   "--diff-merges=first-parent", commit)
        for path, number, line in added_lines(diff):
            if line is None:
                problems.append(f"{short} {path} binario: comprobar que es sintético")
                continue
            problems.extend(f"{short} {path}:{number} {reason}" for reason in reasons(path, line, denylist))
    return list(dict.fromkeys(problems))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--range", help="rango A..B; por defecto, lo que aún no está en origin")
    parser.add_argument("--denylist", type=Path, default=DENYLIST)
    args = parser.parse_args(argv)
    if not args.range and git("rev-parse", "--abbrev-ref", "HEAD").strip() == "main":
        print("La rama main no se publica desde aquí.")
        return 1
    terms = []
    if args.denylist.is_file():
        terms = [term for term in args.denylist.read_text(encoding="utf8").split("\n") if len(term.strip()) >= 8]
        terms = [term.strip() for term in terms]
    else:
        print("Sin lista local de términos privados: no se comprueban identificadores de partidas.")
    problems = check([args.range] if args.range else ["HEAD", "--not", "--remotes=origin"], terms)
    for problem in problems:
        print(problem)
    print(f"{len(problems)} avisos. Revisa cada uno antes de publicar." if problems else "Sin avisos.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
