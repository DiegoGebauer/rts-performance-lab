import { permanentRedirect } from "next/navigation";
import { matchPath } from "../../../lib/api";

type Props = {
  params: Promise<{ id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
};

export function legacyRoute(destination: string) {
  return async function RedirectPage({ params, searchParams }: Props) {
    const [{ id }, query] = await Promise.all([params, searchParams]);
    const search = new URLSearchParams();
    for (const [key, value] of Object.entries(query)) {
      for (const entry of Array.isArray(value) ? value : value === undefined ? [] : [value]) {
        search.append(key, entry);
      }
    }
    const suffix = destination ? "/" + destination : "";
    permanentRedirect(matchPath(id) + suffix + (search.size ? "?" + search : ""));
  };
}
