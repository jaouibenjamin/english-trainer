// The content engine's Edge Functions (../_shared/content.ts) against the local PostgreSQL, with an in-memory Storage.
// Run with: python3 tests/functions.py (from the repo root). Every name and file here is made up.
import { builderFile, type ContentDeps, contentSweep, magicOk, requestSubmit, requestUpload, sha256bytes, type Store } from "../_shared/content.ts";
import type { Reply } from "../_shared/core.ts";
import { clock, deps, eq, MIN, ok, sql } from "./helpers.ts";

const T = (name: string, fn: () => Promise<void>) => Deno.test({ name, fn, sanitizeResources: false, sanitizeOps: false });

// an in-memory bucket: object name -> bytes; signed URLs are plain strings that say what they are for
const objects = new Map<string, Uint8Array>();
const calls: string[] = [];
const store: Store = {
  signUpload: (p) => { calls.push("signUpload " + p); return Promise.resolve("upload:" + p); },
  copy: (a, b) => { const x = objects.get(a); if (x) objects.set(b, x.slice()); return Promise.resolve(!!x); },
  read: (p) => Promise.resolve(objects.get(p)?.slice() ?? null),
  signRead: (p, s) => Promise.resolve(objects.has(p) ? `read:${p}:${s}` : null),
  list: (prefix, limit = 100) => Promise.resolve([...objects.keys()].filter((k) => k.startsWith(prefix)).map((k) => k.slice(prefix.length)).slice(0, limit)),
  remove: (ps) => { for (const p of ps) objects.delete(p); return Promise.resolve(); },
};
const d: ContentDeps = { ...deps, store };
const under = (prefix: string) => [...objects.keys()].filter((k) => k.startsWith(prefix)).sort();
const e = (r: Reply) => (r.ok ? "ok" : r.e);

const PDF = new TextEncoder().encode("%PDF-1.7\n% made-up page\n");
const PNG = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 1, 2, 3, 4]);
const JPG = new Uint8Array([0xff, 0xd8, 0xff, 0xe0, 9, 9, 9, 9, 9, 9, 9, 9]);

let teacher = "", stranger = "", classId = "", gradeId = "", week = "";
const tok = (u: string) => ({ ip: "203.0.113.7", token: "t:" + u });

T("content: setup: a grade, a class, its teacher and a stranger (made up)", async () => {
  const school = (await sql`insert into private.schools (name) values ('test school, content') returning id`)[0].id;
  gradeId = (await sql`insert into private.grades (school_id, label, school_year) values (${school}, 'ש׳', 2026) returning id`)[0].id;
  classId = (await sql`insert into public.classes (name, grade_id, name_form) values ('ש׳1', ${gradeId}, 'first') returning id`)[0].id;
  [teacher, stranger] = (await sql`insert into auth.users (email) values ('content-t@test.invalid'), ('content-s@test.invalid') returning id`).map((r) => r.id);
  await sql`insert into public.teachers values (${teacher}, ${classId})`;
  // the clock's day in the school's zone, and the Sunday that starts its week
  week = (await sql`select to_char(d - extract(dow from d)::int, 'YYYY-MM-DD') as w from (select (${new Date(clock.ms).toISOString()}::timestamptz at time zone s.tz)::date d from private.settings s) x`)[0].w;
});

const body = (files: unknown[], o: Record<string, unknown> = {}) => ({ scope: { kind: "class", id: classId }, subject: "en", week, pages: "Unit 3, p.20", note: "", files, ...o });

T("request-upload: only her session; bad input refused before the database; one upload URL per file", async () => {
  eq(e(await requestUpload(d, body([]), { ip: "x" })), "forbidden", "no session");
  eq(e(await requestUpload(d, body([]), tok(stranger))), "scope", "a stranger: not her class");
  for (const [what, b] of [["a week that is no date", body([], { week: "2027-02-30" })], ["a scope with no id", body([], { scope: { kind: "class" } })],
                           ["pages that are not text", body([], { pages: 7 })], ["too many files", body(Array.from({ length: 11 }, (_, i) => ({ n: i + 1 })))]] as const)
    eq(e(await requestUpload(d, b, tok(teacher))), "input", what);
  const r = await requestUpload(d, body([{ n: 1, type: "application/pdf", bytes: PDF.length }, { n: 2, type: "image/png", bytes: PNG.length }],
                                       { note: "  see‮ the\u0000 list ​ " }), tok(teacher)) as Record<string, any>;
  ok(r.ok && r.uploads.length === 2 && r.uploads[0].url === `upload:incoming/${r.request_id}/1`, "two signed upload URLs, for incoming/<id>/<n>");
  eq((await sql`select note from private.content_requests where id = ${r.request_id}`)[0].note, "see the list", "her note as text only: no direction, control or zero-width characters");
});

T("request-submit: the copy is checked (size, type by its bytes, sha256); incoming/ emptied; only her draft", async () => {
  const r = await requestUpload(d, body([{ n: 1, type: "application/pdf", bytes: PDF.length }, { n: 2, type: "image/png", bytes: PNG.length },
                                         { n: 3, type: "image/jpeg", bytes: 3 }]), tok(teacher)) as Record<string, any>;
  const id = r.request_id as string;
  objects.set(`incoming/${id}/1`, PDF);
  objects.set(`incoming/${id}/2`, JPG.slice(0, PNG.length));   // says PNG, is a JPEG
  objects.set(`incoming/${id}/3`, JPG);                          // bigger than declared
  eq(e(await requestSubmit(d, { request_id: id }, tok(stranger))), "forbidden", "a stranger cannot submit it");
  eq(under(`checked/${id}/`), [], "and nothing was copied for her");
  const s = await requestSubmit(d, { request_id: id }, tok(teacher)) as Record<string, any>;
  eq([s.ok, s.status, s.files], [true, "new", [{ n: 1, ok: true }, { n: 2, ok: false, e: "type" }, { n: 3, ok: false, e: "size" }]], "the PDF passes; a PNG that is a JPEG and a size that is not the declared one are refused");
  eq([under(`checked/${id}/`), under(`incoming/${id}/`)], [[`checked/${id}/1`], []], "only the good copy stays; incoming/ is empty");
  const row = (await sql`select f.sha256, r.incoming_swept from private.content_request_files f join private.content_requests r on r.id = f.request_id where f.request_id = ${id} and f.n = 1`)[0];
  eq([row.sha256, row.incoming_swept], [await sha256bytes(PDF), true], "the copy's sha256 recorded; the sweep of incoming/ confirmed");
  eq(e(await requestSubmit(d, { request_id: id }, tok(teacher))), "state", "only once");
});

T("request-submit: no file left and no pages: refused, the draft stays, nothing kept", async () => {
  const r = await requestUpload(d, body([{ n: 1, type: "image/png", bytes: PNG.length }], { pages: "" }), tok(teacher)) as Record<string, any>;
  const id = r.request_id as string;   // the upload never arrives
  const s = await requestSubmit(d, { request_id: id }, tok(teacher)) as Record<string, any>;
  eq([s.e, s.files, (await sql`select status from private.content_requests where id = ${id}`)[0].status, under(`checked/${id}/`)],
     ["empty", [{ n: 1, ok: false, e: "missing" }], "draft", []], "missing upload: empty, still a draft, no copy");
});

T("builder-file: the token in its header; a 5-minute read URL, only after the sha256 is checked again", async () => {
  const token = "builder-" + crypto.randomUUID() + crypto.randomUUID();
  await sql`update private.settings set builder_token_hash = encode(extensions.digest(${token}, 'sha256'), 'hex')`;
  // the builder takes the request through PostgREST, its token in the header (0019): the same here
  const next = await sql.begin(async (tx) => {
    await tx`select set_config('request.headers', ${JSON.stringify({ "x-builder-token": token })}, true)`;
    return (await tx`select public.builder_next(null) as v`)[0].v;
  });
  ok(next.ok && next.request, "builder_next with the token only in the header");
  const id = next.request.id as string;
  eq(e(await builderFile(d, { request_id: id, n: 1 }, { ip: "x", builder: "wrong-" + token })), "token", "a wrong token");
  eq(e(await builderFile(d, { request_id: id, n: 1 }, { ip: "x" })), "token", "no token");
  eq(e(await builderFile(d, { request_id: id, n: "1" }, { ip: "x", builder: token })), "input", "a file number that is not a number");
  const got = await builderFile(d, { request_id: id, n: 1 }, { ip: "x", builder: token }) as Record<string, any>;
  eq([got.ok, got.url, got.expires_in], [true, `read:checked/${id}/1:300`, 300], "a read URL for 300 seconds");
  eq(e(await builderFile(d, { request_id: id, n: 2 }, { ip: "x", builder: token })), "missing", "a refused file is not handed out");
  objects.set(`checked/${id}/1`, new TextEncoder().encode("%PDF-1.7\nchanged after the check"));
  eq(e(await builderFile(d, { request_id: id, n: 1 }, { ip: "x", builder: token })), "changed", "bytes that changed since the check are not handed out");
});

T("content-sweep: at most once in 10 minutes; empties each prefix of the queue and marks it done only when empty", async () => {
  const r = await requestUpload(d, body([{ n: 1, type: "image/png", bytes: PNG.length }]), tok(teacher)) as Record<string, any>;
  const id = r.request_id as string;
  objects.set(`incoming/${id}/1`, PNG);
  await requestSubmit(d, { request_id: id }, tok(teacher));
  await sql`update private.content_requests set status = 'declined', closed_at = ${new Date(clock.ms - 40 * 24 * 3600_000).toISOString()} where id = ${id}`;
  await sql`update private.settings set last_sweep_at = null`;
  const a = await contentSweep(d, {}, { ip: "x" }) as Record<string, any>;
  eq(e(await contentSweep(d, {}, { ip: "x" })), "wait", "a second call within 10 minutes does nothing");
  const row = (await sql`select purged_at is not null as p, pages from private.content_requests where id = ${id}`)[0];
  ok(a.ok && a.swept >= 2 && a.left === 0 && under(`checked/${id}/`).length === 0 && row.p && row.pages === "", "the declined request's files are gone, it is purged, its pages blanked");
  clock.ms += 11 * MIN;
  eq(e(await contentSweep(d, {}, { ip: "x" })), "ok", "after 10 minutes it runs again");
});

T("magicOk: the three types by their first bytes, nothing else", () => {
  eq([magicOk("application/pdf", PDF), magicOk("image/png", PNG), magicOk("image/jpeg", JPG), magicOk("image/png", JPG), magicOk("image/gif", PNG), magicOk("application/pdf", new Uint8Array())],
     [true, true, true, false, false, false], "magic bytes");
  return Promise.resolve();
});
