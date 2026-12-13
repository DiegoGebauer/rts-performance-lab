"""Consulta, prepara y activa catálogos locales del esquema 4."""

import argparse
from contextlib import ExitStack
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

if __package__:
    from .import_assets import fetch, run
else:
    from import_assets import fetch, run

from rtslab.config import load as load_config
from rtslab.knowledge import aoe2techtree as tt, catalog as c, extended, gates, halfon


def _sources(entry):
    return {tt.SOURCE: dict(repo=tt.REPO, commit=entry["commit"]), "halfon": entry["supplemental"]["halfon"]}


def _registered(build):
    entry = c.registry().get(str(build))
    if not entry or "halfon" not in entry.get("supplemental", {}):
        raise ValueError(f"El build {build} no tiene ambas fuentes registradas.")
    return entry


def _root(dest, build, *, staging=False):
    root = Path(dest) / "knowledge"
    return (root / "_staging" if staging else root) / str(build)


def _checkout(stack, path, pinned, paths, *, download):
    if path is None:
        if not download:
            raise ValueError("Indica ambos checkouts locales o autoriza la descarga con --download.")
        path = Path(stack.enter_context(TemporaryDirectory(prefix="rtslab-knowledge-")))
        fetch(path, pinned["commit"], paths, repo=pinned["repo"])
    path = Path(path).resolve()
    git_root = Path(run("git", "rev-parse", "--show-toplevel", cwd=path)).resolve()
    if (git_root != path or run("git", "rev-parse", "HEAD", cwd=path) != pinned["commit"]
            or run("git", "status", "--porcelain", "--untracked-files=all", cwd=path)):
        raise ValueError("Cada fuente debe ser un checkout limpio del commit fijado.")
    return path


def _verify_inputs(path, provenance):
    # Un archivo ignorado o marcado assume-unchanged tampoco pertenece al commit fijado.
    for name, digest in provenance["files"].items():
        tracked = subprocess.run(["git", "show", f"HEAD:{name}"], cwd=path, check=True, capture_output=True).stdout
        actual = (path / name).read_bytes()
        # Git en Windows puede materializar texto con CRLF según la configuración del checkout.
        if c.sha256(actual) != digest or (actual != tracked and actual.replace(b"\r\n", b"\n") != tracked):
            raise ValueError(f"El archivo {name} difiere del commit fijado.")
    if "data/data.json" in provenance["files"]:
        trees = run("git", "ls-tree", "-r", "--name-only", "HEAD", "--", "data/trees", cwd=path).splitlines()
        if any(name.endswith(".json") and name.count("/") == 2 and name not in provenance["files"] for name in trees):
            raise ValueError("Faltan árboles del commit fijado en el checkout.")


def _candidate(dest, build):
    root = _root(dest, build, staging=True)
    return c.pointed_catalog(root, root / "candidate.json", build=build)


def _errors(results):
    return any(gate["level"] == "error" for gate in results)


def stage(dest, build, entry, src, halfon_src, *, download=False):
    pinned = _sources(entry)
    if not download and (src is None or halfon_src is None):
        raise ValueError("Indica ambos checkouts locales o autoriza la descarga con --download.")
    with ExitStack() as stack:
        primary = _checkout(stack, src, pinned[tt.SOURCE], ("data/trees", "data/locales/en"), download=download)
        secondary = _checkout(stack, halfon_src, pinned["halfon"], ("data",), download=download)
        data, provenance = extended.build(primary, secondary, build, entry)
        repeated, second_provenance = extended.build(primary, secondary, build, entry)
        _verify_inputs(primary, provenance["sources"][tt.SOURCE])
        _verify_inputs(secondary, provenance["sources"]["halfon"])
    digest = c.sha256(c.catalog_bytes(data))
    if digest != c.sha256(c.catalog_bytes(repeated)) or provenance != second_provenance:
        raise ValueError("Las dos generaciones no son reproducibles.")
    root = _root(dest, build, staging=True)
    name = c.catalog_dir(dest, build, entry["source"], entry["commit"], c.EXTENDED_SCHEMA).name
    path = root / f"{name}-{digest[:12]}"
    c.publish(path, data, provenance)
    ref = dict(folder=path.name, catalog_sha256=digest)
    candidate = c.load_folder(path, expected_hash=digest)
    previous, _ = c.load(build, dest)
    results = gates.run(candidate, previous)
    c.atomic_json(path / "gates.json", results)
    c.atomic_json(root / "candidate.json", ref)
    return dict(folder=path.relative_to(dest).as_posix(), candidate=candidate.id,
                gates=results, bonus_coverage=candidate.data["bonus_coverage"])


def activate(dest, build, entry):
    source, candidate = _candidate(dest, build)
    manifest = candidate.manifest
    pinned = _sources(entry)
    if (manifest["source"] != entry["source"] or manifest["commit"] != entry["commit"]
            or any(any(manifest["sources"][name].get(key) != value for key, value in pin.items())
                   for name, pin in pinned.items())):
        raise ValueError("Las fuentes del candidato no corresponden a los commits fijados.")
    stored = c.read_json(source / "gates.json")
    previous, _ = c.load(build, dest)
    results = gates.run(candidate, previous)
    if _errors(stored) or _errors(results):
        raise ValueError("El candidato tiene errores de calidad. Revisa gates.json y vuelve a preparar el candidato.")
    root = _root(dest, build)
    path = root / source.name
    digest = manifest["catalog_sha256"]
    body = c.catalog_bytes(candidate.data)
    if c.sha256(body) != digest:
        raise ValueError("La serialización del candidato no coincide con su hash.")
    c.publish(path, candidate.data, manifest, body=body)
    c.load_folder(path, expected_hash=digest)
    c.atomic_json(root / "active.json", dict(folder=path.name, catalog_sha256=digest))
    return candidate


def _comparison(dest, build):
    _, candidate = _candidate(dest, build)
    previous, state = c.load(build, dest)
    if state == "invalid":
        raise ValueError("El catálogo vigente es inválido.")
    if previous is None:
        data = dict(entities={kind: {} for kind in c.KINDS}, civs={})
    else:
        data = previous.data
    return dict(candidate=candidate.id, current=previous.id if previous else None,
                current_status=state, changes=c.diff(data, candidate.data))


def _status(dest, build):
    cat, state = c.load(build, dest)
    root = _root(dest, build, staging=True)
    candidate_status = "not_staged"
    candidate_id = candidate_folder = None
    if (root / "candidate.json").exists():
        try:
            path, candidate = _candidate(dest, build)
            candidate_status, candidate_id = "staged", candidate.id
            candidate_folder = path.relative_to(dest).as_posix()
        except (ValueError, OSError, KeyError, TypeError):
            candidate_status = "invalid"
    return dict(build=build, current_status=state, current=cat.id if cat else None,
                candidate_status=candidate_status, candidate=candidate_id, candidate_folder=candidate_folder)


def _check(builds):
    results = []
    for build in builds:
        for name, pin in _sources(_registered(build)).items():
            head = run("git", "ls-remote", "--exit-code", pin["repo"], "HEAD").split()[0]
            results.append(dict(build=build, source=name, pinned=pin["commit"], head=head,
                                status="same" if head == pin["commit"] else "different"))
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "stage", "diff", "activate", "deactivate", "status"):
        command = commands.add_parser(name)
        command.add_argument("--build", type=int, required=name not in ("check", "status"))
        command.add_argument("--dest", type=Path, default=argparse.SUPPRESS)
        if name == "stage":
            command.add_argument("--src", type=Path)
            command.add_argument("--halfon-src", type=Path)
            command.add_argument("--download", action="store_true")
            command.add_argument("--accept-personal-use", action="store_true", required=True)
        elif name == "activate":
            command.add_argument("--yes", action="store_true", required=True)
    args = parser.parse_args(argv)
    command, build = args.command, args.build
    exit_code = 0
    try:
        builds = [build] if build is not None else sorted(map(int, c.registry()))
        if command == "check":
            result = _check(builds)
        else:
            dest = args.dest if args.dest is not None else load_config()["data_dir"]
            if command == "status":
                result = [_status(dest, item) for item in builds]
            else:
                entry = _registered(build)
                if command == "stage":
                    result = stage(dest, build, entry, args.src, args.halfon_src, download=args.download)
                    exit_code = int(_errors(result["gates"]))
                elif command == "diff":
                    result = _comparison(dest, build)
                elif command == "activate":
                    result = dict(build=build, active=activate(dest, build, entry).id)
                else:
                    (_root(dest, build) / "active.json").unlink(missing_ok=True)
                    result = _status(dest, build)
        print(c.catalog_bytes(result).decode("utf8"))
        return exit_code
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError, c.CatalogExists) as error:
        print(f"Operación detenida. {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
