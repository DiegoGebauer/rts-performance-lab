"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { deleteProfile, requestMessage, saveProfile, type Profile } from "../lib/api";

export function ProfileForm({ initial }: { initial: Profile }) {
  const router = useRouter();
  const [profile, setProfile] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function update(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault();
    const form = event?.currentTarget;
    setBusy(true);
    setError("");
    try {
      if (form) {
        setProfile(await saveProfile(String(new FormData(form).get("profile"))));
        form.reset();
      } else {
        await deleteProfile();
        setProfile({ configured: false, masked: null, remembered: false });
      }
      router.refresh();
    } catch (cause) {
      setError(requestMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  return <form className="profile-form" autoComplete="off" onSubmit={update}>
    <p role="status">{profile.remembered ? "Perfil recordado desde una partida" : profile.configured ? `Perfil configurado · ${profile.masked ?? "—"}` : "Perfil sin configurar"}</p>
    <label htmlFor="profile">Profile ID</label>
    <input id="profile" name="profile" type="password" inputMode="numeric" pattern="[0-9]{1,12}" maxLength={12}
      aria-describedby="profile-format" required />
    <small id="profile-format" className="muted">Entre 1 y 12 dígitos.</small>
    <div className="controls">
      <button className="button button-primary" disabled={busy}>Guardar perfil</button>
      {profile.configured && <button className="button" type="button" disabled={busy} onClick={() => update()}>Quitar perfil</button>}
    </div>
    {error && <p role="alert">{error}</p>}
  </form>;
}
