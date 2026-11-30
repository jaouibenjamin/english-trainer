// The Storage API of the project, with the server key, for the private bucket `inbox` (0015). Used only by the
// content functions (content.ts). Every path is built by the database or by content.ts from a request id and a file
// number, never taken from a caller.
import type { Store } from "./content.ts";

const BUCKET = "inbox";
const enc = (path: string) => path.split("/").map(encodeURIComponent).join("/");

export function storageApi(url: string, key: string): Store {
  const base = url.replace(/\/+$/, "") + "/storage/v1";
  const h = (extra: Record<string, string> = {}) => ({ authorization: `Bearer ${key}`, apikey: key, ...extra });
  const json = async (r: Response) => { try { return await r.json(); } catch { return null; } };
  return {
    async signUpload(path) {
      // x-upsert false: the URL can create the object once and never overwrite it (review of #238)
      const r = await fetch(`${base}/object/upload/sign/${BUCKET}/${enc(path)}`, { method: "POST", headers: h({ "x-upsert": "false" }) });
      const j = await json(r);
      if (!r.ok || typeof j?.url !== "string") throw Object.assign(new Error("storage"), { step: "signUpload", status: r.status });
      return base + j.url;
    },
    async copy(from, to) {
      const r = await fetch(`${base}/object/copy`, { method: "POST", headers: h({ "content-type": "application/json" }),
        body: JSON.stringify({ bucketId: BUCKET, sourceKey: from, destinationKey: to }) });
      await r.body?.cancel();
      return r.ok;
    },
    async read(path) {
      const r = await fetch(`${base}/object/authenticated/${BUCKET}/${enc(path)}`, { headers: h() });
      if (!r.ok) { await r.body?.cancel(); return null; }
      return new Uint8Array(await r.arrayBuffer());
    },
    async signRead(path, seconds) {
      const r = await fetch(`${base}/object/sign/${BUCKET}/${enc(path)}`, { method: "POST", headers: h({ "content-type": "application/json" }),
        body: JSON.stringify({ expiresIn: seconds }) });
      const j = await json(r);
      return r.ok && typeof j?.signedURL === "string" ? base + j.signedURL : null;
    },
    async list(prefix, limit = 100) {
      const r = await fetch(`${base}/object/list/${BUCKET}`, { method: "POST", headers: h({ "content-type": "application/json" }),
        body: JSON.stringify({ prefix, limit, offset: 0 }) });
      const j = await json(r);
      if (!r.ok || !Array.isArray(j)) throw Object.assign(new Error("storage"), { step: "list", status: r.status });
      return j.map((o: { name?: unknown }) => o?.name).filter((n: unknown): n is string => typeof n === "string" && /^[0-9]{1,2}$/.test(n));
    },
    async remove(paths) {
      if (!paths.length) return;
      const r = await fetch(`${base}/object/${BUCKET}`, { method: "DELETE", headers: h({ "content-type": "application/json" }),
        body: JSON.stringify({ prefixes: paths }) });
      await r.body?.cancel();
      if (!r.ok) throw Object.assign(new Error("storage"), { step: "remove", status: r.status });
    },
  };
}
