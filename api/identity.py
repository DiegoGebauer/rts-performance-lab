import hmac

from .schemas import Identity, Profile


def participant_hash(salt: bytes, profile_id: str) -> str:
    # HMAC usa una clave local, de modo que el hash por sí solo no permite probar IDs candidatos.
    return hmac.digest(salt, profile_id.encode("ascii"), "sha256").hex()


def profile_view(profile_id: str | None, *, remembered: bool = False) -> Profile:
    if remembered:
        return Profile(configured=True, masked=None, remembered=True)
    if profile_id is None:
        return Profile(configured=False, masked=None)
    visible = min(3, len(profile_id) - 1)
    return Profile(configured=True, masked="…" + (profile_id[-visible:] if visible else ""))


def resolve_identity(manual: int | None, candidates: list[int], *, configured: bool,
                     recorder: int | None) -> Identity:
    if manual is not None:
        return Identity(state="manual", me=manual, note=None, recorder=recorder)
    if not configured:
        if recorder is not None:
            return Identity(state="recorder", me=recorder, note="Perspectiva de la grabación por confirmar.",
                            recorder=recorder)
        note = "Elige tu participante."
    elif len(candidates) == 1:
        return Identity(state="profile", me=candidates[0], note=None, recorder=recorder)
    elif candidates:
        note = "Más de un participante coincide."
    else:
        note = "Tu perfil no aparece en esta partida."
    return Identity(state="unknown", me=None, note=note, recorder=recorder)

