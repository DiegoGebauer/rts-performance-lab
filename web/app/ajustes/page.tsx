import { getProfile, requestMessage } from "../../lib/api";
import { ProfileForm } from "../../components/profile";

export const dynamic = "force-dynamic";
export const metadata = { title: "Ajustes" };

export default async function Settings() {
  let profile;
  let error = "";
  try {
    profile = await getProfile();
  } catch (cause) {
    error = requestMessage(cause);
  }
  return <section className="page-heading settings">
    <h1>Ajustes</h1>
    <p>Se guarda solo en este equipo y sirve para reconocer tu participante. No verifica tu identidad.</p>
    {profile ? <ProfileForm initial={profile} /> : <p role="alert" className="notice">{error}</p>}
  </section>;
}
