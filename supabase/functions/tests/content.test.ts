// The content engine's Edge Functions (../_shared/content.ts) against the local PostgreSQL, with an in-memory Storage.
// Run with: python3 tests/functions.py (from the repo root). Every name and file here is made up.
import { builderFile, clean, type ContentDeps, contentSweep, magicOk, requestSubmit, requestUpload, sha256bytes, type Store } from "../_shared/content.ts";
import type { Reply } from "../_shared/core.ts";
import { storageApi } from "../_shared/storage.ts";
import { clock, deps, eq, MIN, ok, sql } from "./helpers.ts";

const T = (name: string, fn: () => Promise<void>) => Deno.test({ name, fn, sanitizeResources: false, sanitizeOps: false });

// an in-memory bucket: object name -> bytes; signed URLs are plain strings that say what they are for
const objects = new Map<string, Uint8Array>();
const calls: string[] = [];
const store: Store = {
  signUpload: (p) => { calls.push("signUpload " + p); return Promise.resolve("upload:" + p); },
  copy: (a, b) => { const x = objects.get(a); if (!x || objects.has(b)) return Promise.resolve(false); objects.set(b, x.slice()); return Promise.resolve(true); }, // never overwrites, as Storage
  read: (p) => Promise.resolve(objects.get(p)?.slice() ?? null),
  signRead: (p, s) => Promise.resolve(objects.has(p) ? `read:${p}:${s}` : null),
  list: (prefix, limit = 100) => Promise.resolve([...objects.keys()].filter((k) => k.startsWith(prefix)).map((k) => k.slice(prefix.length)).slice(0, limit)),
  remove: (ps) => { for (const p of ps) objects.delete(p); return Promise.resolve(); },
};
const d: ContentDeps = { ...deps, store };
const under = (prefix: string) => [...objects.keys()].filter((k) => k.startsWith(prefix)).sort();
const e = (r: Reply) => (r.ok ? "ok" : r.e);
const sweepNow = async (x: ContentDeps = d) => { await sql`update private.settings set last_sweep_at = null`; return await contentSweep(x, {}, { ip: "x" }) as Record<string, any>; };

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
  // this file opens more requests than a teacher may in a day; the caps themselves are tested in tests/db.py
  await sql`update private.settings set req_day_cap = 50, req_month_cap = 500`;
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

T("request-submit: an id in capitals is the same request; its files land under the lower-case prefixes the sweep knows", async () => {
  const r = await requestUpload(d, body([{ n: 1, type: "image/png", bytes: PNG.length }]), tok(teacher)) as Record<string, any>;
  const id = r.request_id as string;
  objects.set(`incoming/${id}/1`, PNG);
  const s = await requestSubmit(d, { request_id: id.toUpperCase() }, tok(teacher)) as Record<string, any>;
  eq([s.ok, under(`checked/${id}/`), [...objects.keys()].filter((k) => k.includes(id.toUpperCase()))], [true, [`checked/${id}/1`], []],
     "checked/<id>/1 in lower case, nothing under the capitals");
});

T("request-submit: a retry after an earlier try already copied the file checks that copy (copy never overwrites)", async () => {
  const r = await requestUpload(d, body([{ n: 1, type: "application/pdf", bytes: PDF.length }, { n: 2, type: "image/png", bytes: PNG.length }]), tok(teacher)) as Record<string, any>;
  const id = r.request_id as string;
  objects.set(`incoming/${id}/1`, PDF);
  objects.set(`incoming/${id}/2`, PNG);
  objects.set(`checked/${id}/1`, PDF.slice());                       // the first try stopped after its copy
  objects.set(`checked/${id}/2`, JPG.slice(0, PNG.length));          // and a copy that is not what it says is still refused
  const s = await requestSubmit(d, { request_id: id }, tok(teacher)) as Record<string, any>;
  eq([s.ok, s.files, under(`checked/${id}/`)], [true, [{ n: 1, ok: true }, { n: 2, ok: false, e: "type" }], [`checked/${id}/1`]], "the PDF kept, the bad copy removed");
});

T("request-submit: Storage failing on the sweep after the answer: the submit is recorded and the prefix stays queued", async () => {
  const r = await requestUpload(d, body([{ n: 1, type: "image/png", bytes: PNG.length }]), tok(teacher)) as Record<string, any>;
  const id = r.request_id as string;
  objects.set(`incoming/${id}/1`, PNG);
  const broken: ContentDeps = { ...d, store: { ...store, list: () => Promise.reject(new Error("storage")) } };
  const s = await requestSubmit(broken, { request_id: id }, tok(teacher)) as Record<string, any>;
  const q = (await sql`select count(*)::int as n from private.content_sweep where prefix = ${`incoming/${id}/`}`)[0].n;
  eq([s.ok, s.status, q], [true, "new", 1], "ok, and incoming/<id>/ is still in the queue for content-sweep");
  await sweepNow();
  eq([under(`incoming/${id}/`), (await sql`select incoming_swept from private.content_requests where id = ${id}`)[0].incoming_swept], [[], true], "the next sweep empties it");
});

T("content-sweep: a prefix Storage fails on is left for the next run; the others are swept", async () => {
  const a = await requestUpload(d, body([{ n: 1, type: "image/png", bytes: PNG.length }]), tok(teacher)) as Record<string, any>;
  const b2 = await requestUpload(d, body([{ n: 1, type: "image/png", bytes: PNG.length }]), tok(teacher)) as Record<string, any>;
  for (const x of [a, b2]) await sql`insert into private.content_sweep (prefix, request_id) values (${`incoming/${x.request_id}/`}, ${x.request_id}) on conflict do nothing`;
  objects.set(`incoming/${a.request_id}/1`, PNG);
  objects.set(`incoming/${b2.request_id}/1`, PNG);
  const bad = `incoming/${a.request_id}/`;
  const flaky: ContentDeps = { ...d, store: { ...store, list: (p, l) => (p === bad ? Promise.reject(new Error("storage")) : store.list(p, l)) } };
  const r = await sweepNow(flaky);
  eq([r.ok, r.left >= 1, under(bad).length, under(`incoming/${b2.request_id}/`)], [true, true, 1, []], "one left, the other emptied");
  await sweepNow();
  eq(under(bad), [], "and the next run empties it");
});

T("clean: format characters go too (soft hyphen, Arabic letter mark, tags, variation selectors), Hebrew and English stay", () => {
  eq(clean("יחי\u00adדה\u061c 3 p.\u200d20 \u{e0041}\u{e0042}a\ufe0fb\u034fc\u2066x\u2069"), "יחי דה 3 p. 20 a b c x", "every invisible character is a space, then collapsed");
  eq([clean("Unit 3, עמ׳ 20"), clean(7), clean(null)], ["Unit 3, עמ׳ 20", null, ""], "plain text unchanged; a number is not text; nothing is empty");
  return Promise.resolve();
});

// made-up keys in the two shapes the code tells apart, built from pieces at run time (docs/LESSONS.md entry 15)
const NEW_KEY = ["sb", "secret", "made", "up"].join("_");
const JWT_KEY = "ey" + "J" + "made.up.jwt";

T("storage.ts: the key as a bearer only when it is a JWT; a timeout on every call; a listing with a name that is no file number fails", async () => {
  const real = globalThis.fetch;
  const seen: { auth: string | null; apikey: string | null; signal: boolean }[] = [];
  let answer: unknown = [{ name: "1" }, { name: "2" }];
  globalThis.fetch = ((_u: string, init: RequestInit) => {
    const h = new Headers(init.headers);
    seen.push({ auth: h.get("authorization"), apikey: h.get("apikey"), signal: init.signal instanceof AbortSignal });
    return Promise.resolve(new Response(JSON.stringify(answer), { status: 200 }));
  }) as typeof fetch;
  try {
    eq(await storageApi("https://x.test", NEW_KEY).list("incoming/a/"), ["1", "2"], "file numbers listed");
    eq(seen.at(-1), { auth: null, apikey: NEW_KEY, signal: true }, "a new secret key: apikey only, and a timeout");
    await storageApi("https://x.test", JWT_KEY).list("incoming/a/");
    eq(seen.at(-1)?.auth, "Bearer " + JWT_KEY, "a JWT key: also as the bearer");
    for (const bad of [[{ name: "1" }, { name: ".emptyFolderPlaceholder" }], [{ name: "1" }, { id: null }], [{ name: "1/x" }]]) {
      answer = bad;
      let threw = false;
      try { await storageApi("https://x.test", NEW_KEY).list("incoming/a/"); } catch { threw = true; }
      ok(threw, "a listing with " + JSON.stringify(bad) + " fails, never reads as empty");
    }
  } finally {
    globalThis.fetch = real;
  }
});

T("storage.ts read: null only when Storage says not found; 503, 429 and 403 throw", async () => {
  const real = globalThis.fetch;
  let status = 200, reply = "";
  globalThis.fetch = (() => Promise.resolve(new Response(reply, { status }))) as typeof fetch;
  try {
    const st = storageApi("https://x.test", NEW_KEY);
    for (const [s, r] of [[404, '{"error":"not_found"}'], [400, '{"statusCode":"404","error":"not_found","message":"Object not found"}']] as const) {
      status = s; reply = r;
      eq(await st.read("checked/a/1"), null, `${s}: not there`);
    }
    for (const [s, r] of [[503, "busy"], [429, '{"error":"too many"}'], [403, '{"error":"Unauthorized"}'], [400, '{"error":"InvalidKey"}']] as const) {
      status = s; reply = r;
      let threw = false;
      try { await st.read("checked/a/1"); } catch { threw = true; }
      ok(threw, `${s}: an error, never "not there"`);
    }
  } finally {
    globalThis.fetch = real;
  }
});

T("request-submit: Storage failing on reading a copy: the submit fails whole, and no copy is removed", async () => {
  const r = await requestUpload(d, body([{ n: 1, type: "image/png", bytes: PNG.length }, { n: 2, type: "image/png", bytes: PNG.length }]), tok(teacher)) as Record<string, any>;
  const id = r.request_id as string;
  objects.set(`incoming/${id}/1`, PNG);
  objects.set(`incoming/${id}/2`, PNG);
  objects.set(`checked/${id}/1`, PNG.slice());                  // a copy an earlier run made and judged good
  const removed: string[] = [];
  const outage: ContentDeps = { ...d, store: { ...store, read: () => Promise.reject(new Error("storage 503")),
                                              remove: (ps) => { removed.push(...ps); return store.remove(ps); } } };
  let threw = false;
  try { await requestSubmit(outage, { request_id: id }, tok(teacher)); } catch { threw = true; }
  eq([threw, removed, under(`checked/${id}/`).length, (await sql`select status from private.content_requests where id = ${id}`)[0].status],
     [true, [], 1, "draft"], "an error at the first file: the earlier good copy stays, nothing removed, still a draft");
  const s = await requestSubmit(d, { request_id: id }, tok(teacher)) as Record<string, any>;
  eq([s.ok, s.files], [true, [{ n: 1, ok: true }, { n: 2, ok: true }]], "and the retry, once Storage answers, keeps both");
});

T("magicOk: the three types by their first bytes, nothing else", () => {
  eq([magicOk("application/pdf", PDF), magicOk("image/png", PNG), magicOk("image/jpeg", JPG), magicOk("image/png", JPG), magicOk("image/gif", PNG), magicOk("application/pdf", new Uint8Array())],
     [true, true, true, false, false, false], "magic bytes");
  return Promise.resolve();
});
