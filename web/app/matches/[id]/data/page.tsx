import { MethodologyPage } from "../../../../components/obsidian/data";
import { getVersion } from "../../../../lib/api";

export default async function Page() {
  return <MethodologyPage version={await getVersion().catch(() => null)} />;
}
