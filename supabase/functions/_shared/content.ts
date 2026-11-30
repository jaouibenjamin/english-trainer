// The content engine's Edge Functions (docs/CONTENT_ENGINE.md; the database side is 0015 and 0019). The storage work
// is behind Store, so the tests use an in-memory one and production storage.ts (the Storage API with the server key).
//   request-upload   a teacher opens a request: private.request_open, then one signed upload URL per file (no upsert)
//   request-submit   each upload is copied to checked/ and THE COPY is checked: its size against the declared one, its
//                    type by its first bytes, its sha256; incoming/ is then emptied; private.request_submit records it
//   builder-file     the builder (its token in the x-builder-token header) gets a 5-minute read URL of one checked file,
//                    after its sha256 is checked again
//   content-sweep    the queue of private.content_maintenance: each prefix emptied through the Storage API, and marked
//                    done only when a second listing finds it empty. Public key, at most once in 10 minutes.
import type { Body, Ctx, Deps, Reply } from "./core.ts";
import { hex } from "./crypto.ts";
import { isUuid } from "./validate.ts";

export interface Store {
  /** a signed URL to PUT one object at path (Storage's own life: 2 hours), never overwriting one */
  signUpload(path: string): Promise<string>;
  /** copy from -> to inside the bucket; false when from is not there */
  copy(from: string, to: string): Promise<boolean>;
  /** the object's bytes, or null when it is not there; throws when Storage fails (never null for an error) */
  read(path: string): Promise<Uint8Array | null>;
  /** a signed URL to GET the object for `seconds` */
  signRead(path: string, seconds: number): Promise<string | null>;
  /** the object names under a prefix (at most `limit`) */
  list(prefix: string, limit?: number): Promise<string[]>;
  remove(paths: string[]): Promise<void>;
}
export interface ContentDeps extends Deps {
  store: Store;
}

const fail = (e: string): Reply => ({ ok: false, e });
const TYPES = ["application/pdf", "image/jpeg", "image/png"];

/** what a teacher typed, as text only: no control or format characters (zero-width, direction, soft hyphen, tags),
    no variation selectors or joiners, NFC, one space between words.
    null when it is not text. */
export function clean(x: unknown): string | null {
  if (x === undefined || x === null) return "";
  if (typeof x !== "string") return null;
  return x.normalize("NFC").replace(/[\p{Cc}\p{Cf}\u034f\u180b-\u180f\ufe00-\ufe0f\u{e0100}-\u{e01ef}]/gu, " ")
    .replace(/\s+/g, " ").trim();
}

const realDate = (s: unknown): s is string => {
  if (typeof s !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(s)) return false;
  const d = new Date(s + "T12:00:00Z");
  return !isNaN(d.getTime()) && d.toISOString().slice(0, 10) === s;
};

/** the file is what it says it is, by its first bytes */
export function magicOk(type: string, b: Uint8Array): boolean {
  const starts = (...m: number[]) => b.length >= m.length && m.every((v, i) => b[i] === v);
  if (type === "application/pdf") return starts(0x25, 0x50, 0x44, 0x46, 0x2d); // %PDF-
  if (type === "image/png") return starts(0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a);
  if (type === "image/jpeg") return starts(0xff, 0xd8, 0xff);
  return false;
}

export async function sha256bytes(b: Uint8Array): Promise<string> {
  return hex(new Uint8Array(await crypto.subtle.digest("SHA-256", b as BufferSource)));
}

async function teacherOf(d: Deps, ctx: Ctx): Promise<string | null> {
  return ctx.token ? await d.sessions.userOf(ctx.token) : null;
}

export async function requestUpload(d: ContentDeps, b: Body, ctx: Ctx): Promise<Reply> {
  const teacher = await teacherOf(d, ctx);
  if (!teacher) return fail("forbidden");
  const s = b.scope;
  if (!s || typeof s !== "object" || !["class", "grade"].includes(s.kind) || !isUuid(s.id) || typeof b.subject !== "string"
      || b.subject.length > 10 || !realDate(b.week) || !Array.isArray(b.files) || b.files.length > 10) return fail("input");
  const pages = clean(b.pages), note = clean(b.note);
  if (pages === null || note === null || pages.length > 200 || note.length > 500) return fail("input");
  // only these three keys go on, as the client sent them: the database checks every one (0015 request_open)
  const files = b.files.map((f: Body) => (f && typeof f === "object" ? { n: f.n, type: f.type, bytes: f.bytes } : {}));
  const r = (await d.sql`select private.request_open(${teacher}::uuid, ${s.kind}, ${s.id}::uuid, ${b.subject}, ${b.week}::date,
    ${pages}, ${note}, ${JSON.stringify(files)}::text::jsonb, ${d.now().toISOString()}::timestamptz) as v`)[0].v;
  if (!r.ok) return fail(r.e);
  const uploads = [];
  for (const p of r.paths) uploads.push({ n: p.n, url: await d.store.signUpload(p.path) });
  return { ok: true, request_id: r.request_id, uploads };
}

export async function requestSubmit(d: ContentDeps, b: Body, ctx: Ctx): Promise<Reply> {
  const teacher = await teacherOf(d, ctx);
  if (!teacher) return fail("forbidden");
  if (!isUuid(b.request_id)) return fail("input");
  const id = (b.request_id as string).toLowerCase(); // as the database writes it: the paths and the sweep's prefixes
  // her draft's files (none for anyone else's request: then the database answers forbidden or state below)
  const files = await d.sql`select f.n, f.type, f.bytes, f.path from private.content_request_files f
    join private.content_requests r on r.id = f.request_id
    where r.id = ${id}::uuid and r.created_by = ${teacher}::uuid and r.status = 'draft' and f.deleted_at is null order by f.n`;
  const cap = (await d.sql`select req_file_bytes from private.settings`)[0].req_file_bytes as number;
  const checked: Body[] = [], out: Body[] = [];
  for (const f of files) {
    const dst = `checked/${id}/${f.n}`;
    let e = "", sha = "", size = 0;
    if (!TYPES.includes(f.type)) e = "missing";
    else {
      // a copy that fails because an earlier try of this submit made it (copy never overwrites): that copy is
      // checked like a new one; nobody holds an upload URL for checked/
      await d.store.copy(f.path, dst);
      const bytes = await d.store.read(dst); // throws when Storage fails: the whole submit is then retried
      if (!bytes) e = "missing";
      else {
        size = bytes.length;
        if (size !== f.bytes || size > cap) e = "size";
        else if (!magicOk(f.type, bytes)) e = "type";
        else sha = await sha256bytes(bytes);
        // removed only when its bytes were read and judged bad, never because it could not be read
        if (e) await d.store.remove([dst]);
      }
    }
    checked.push(e ? { n: f.n, ok: false } : { n: f.n, ok: true, sha256: sha, bytes: size });
    out.push(e ? { n: f.n, ok: false, e } : { n: f.n, ok: true });
  }
  const r = (await d.sql`select private.request_submit(${teacher}::uuid, ${id}::uuid, ${JSON.stringify(checked)}::text::jsonb) as v`)[0].v;
  // the uploads were never trusted: they go now, whatever the answer. If Storage fails here, the prefix stays in the
  // queue (request_submit put it there) and content-sweep empties it; the submit is recorded either way
  if (files.length) { try { await sweep(d, `incoming/${id}/`); } catch { /* queued */ } }
  if (!r.ok) {
    if (r.e === "empty") for (const c of checked) if (c.ok) await d.store.remove([`checked/${id}/${c.n}`]);
    return r.e === "empty" ? { ok: false, e: "empty", files: out } as Reply : fail(r.e);
  }
  return { ok: true, status: r.status, files: out };
}

export async function builderFile(d: ContentDeps, b: Body, ctx: Ctx): Promise<Reply> {
  if (!isUuid(b.request_id) || !Number.isInteger(b.n) || b.n < 1 || b.n > 10) return fail("input");
  const tok = typeof ctx.builder === "string" ? ctx.builder : "";
  if (!tok) return fail("token");
  if (!(await d.sql`select coalesce(private.builder_ok(${tok}), false) as v`)[0].v) return fail("token");
  const f = (await d.sql`select f.path, f.sha256, f.type from private.content_request_files f
    join private.content_requests r on r.id = f.request_id
    where r.id = ${b.request_id}::uuid and f.n = ${b.n} and f.checked and f.deleted_at is null and r.status in ('seen', 'building')`)[0];
  if (!f) return fail("missing");
  const bytes = await d.store.read(f.path);
  if (!bytes || (await sha256bytes(bytes)) !== f.sha256) return fail("changed"); // never hand out what was not checked
  const url = await d.store.signRead(f.path, 300);
  return url ? { ok: true, url, type: f.type, sha256: f.sha256, expires_in: 300 } : fail("server");
}

/** empty one prefix; true (and the queue told) when a second listing finds nothing */
async function sweep(d: ContentDeps, prefix: string): Promise<boolean> {
  for (let round = 0; round < 20; round++) {
    const names = await d.store.list(prefix, 100);
    if (!names.length) {
      await d.sql`select private.content_swept(${prefix})`;
      return true;
    }
    await d.store.remove(names.map((n) => prefix + n));
  }
  return false;
}

export async function contentSweep(d: ContentDeps, _b: Body, _ctx: Ctx): Promise<Reply> {
  if (!(await d.sql`select private.sweep_slot(${d.now().toISOString()}::timestamptz) as v`)[0].v) return fail("wait");
  const m = (await d.sql`select private.content_maintenance(${d.now().toISOString()}::timestamptz) as v`)[0].v;
  let done = 0, left = 0;
  for (const prefix of (m.sweep as string[]).slice(0, 200)) {
    let swept = false;
    try { swept = await sweep(d, prefix); } catch { /* left for the next run */ }
    swept ? done++ : left++;
  }
  return { ok: true, drafts_cancelled: m.drafts_cancelled, swept: done, left };
}
