// The Storage API of the project, with the server key, for the private bucket `inbox` (0015). Used only by the
// content functions (content.ts). Every path is built by the database or by content.ts from a request id and a file
// number, never taken from a caller.
import type { Store } from "./content.ts";

const BUCKET = "inbox";
const enc = (path: string) => path.split("/").map(encodeURIComponent).join("/");

export function storageApi(url: string, key: string): Store {
  const base = url.replace(/\/+$/, "") + "/storage/v1";
  // the key is sent as apikey; as a bearer only when it is a JWT (the new sb_secret_ keys are not; as gotrue.ts)
  const h = (extra: Record<string, string> = {}) => ({ apikey: key, ...(key.startsWith("eyJ") ? { authorization: `Bearer ${key}` } : {}), ...extra });
  // every call gives up after 10 seconds: a Storage that hangs never holds the function to its own limit
  const call = (path: string, init: RequestInit = {}) => fetch(base + path, { ...init, signal: AbortSignal.timeout(10_000) });
  const json = async (r: Response) => { try { return await r.json(); } catch { return null; } };
  return {
    async signUpload(path) {
      // x-upsert false: the URL can create the object once and never overwrite it (review of #238)
      const r = await call(`/object/upload/sign/${BUCKET}/${enc(path)}`, { method: "POST", headers: h({ "x-upsert": "false" }) });
      const j = await json(r);
      if (!r.ok || typeof j?.url !== "string") throw Object.assign(new Error("storage"), { step: "signUpload", status: r.status });
      return base + j.url;
    },
    async copy(from, to) {
      const r = await call(`/object/copy`, { method: "POST", headers: h({ "content-type": "application/json" }),
        body: JSON.stringify({ bucketId: BUCKET, sourceKey: from, destinationKey: to }) });
      await r.body?.cancel();
      return r.ok;
    },
    async read(path) {
      const r = await call(`/object/authenticated/${BUCKET}/${enc(path)}`, { headers: h() });
      // null only when Storage says the object is not there (404, or 400 with "not_found"); any other failure throws,
      // so an outage is never read as a missing file and nothing is deleted for it (docs/LESSONS.md entry 22)
      if (!r.ok) {
        const j = r.status === 400 || r.status === 404 ? await json(r) : (await r.body?.cancel(), null);
        if (r.status === 404 || /not.?found/i.test(String(j?.error ?? "")) || String(j?.statusCode ?? "") === "404") return null;
        throw Object.assign(new Error("storage"), { step: "read", status: r.status });
      }
      return new Uint8Array(await r.arrayBuffer());
    },
    async signRead(path, seconds) {
      const r = await call(`/object/sign/${BUCKET}/${enc(path)}`, { method: "POST", headers: h({ "content-type": "application/json" }),
        body: JSON.stringify({ expiresIn: seconds }) });
      const j = await json(r);
      return r.ok && typeof j?.signedURL === "string" ? base + j.signedURL : null;
    },
    async list(prefix, limit = 100) {
      const r = await call(`/object/list/${BUCKET}`, { method: "POST", headers: h({ "content-type": "application/json" }),
        body: JSON.stringify({ prefix, limit, offset: 0 }) });
      const j = await json(r);
      if (!r.ok || !Array.isArray(j)) throw Object.assign(new Error("storage"), { step: "list", status: r.status });
      // only file numbers live under a prefix: anything else fails the call, so a sweep never reads it as empty
      const names = j.map((o: { name?: unknown }) => o?.name);
      if (!names.every((n: unknown) => typeof n === "string" && /^[0-9]{1,2}$/.test(n)))
        throw Object.assign(new Error("storage"), { step: "list", status: 0 });
      return names as string[];
    },
    async remove(paths) {
      if (!paths.length) return;
      const r = await call(`/object/${BUCKET}`, { method: "DELETE", headers: h({ "content-type": "application/json" }),
        body: JSON.stringify({ prefixes: paths }) });
      await r.body?.cancel();
      if (!r.ok) throw Object.assign(new Error("storage"), { step: "remove", status: r.status });
    },
  };
}
