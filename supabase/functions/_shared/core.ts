// The functions' logic, free of HTTP and of Supabase, so it runs unchanged against a local PostgreSQL in tests.
// Rules (docs/BACKEND.md 4.3, 4.4): validate everything, trust nothing from the caller, record a try before hashing,
// do the same work and give the same answer whether a name exists or not, never log or return a secret.
import { b64url, hex, kdf, legacySheetHash, randomBytes, randomDigits, sameHex, tag, unhex } from "./crypto.ts";
import { isClassCode, isCode, isDeviceToken, isName, isOtc, isPictures, isUuid, isWeakCode, normClassCode, normName, pictureSecret } from "./validate.ts";

/** postgres.js tagged template, or anything shaped like it */
// deno-lint-ignore no-explicit-any
export type Sql = (strings: TemplateStringsArray, ...values: any[]) => Promise<any[]>;

export interface Session {
  access_token: string;
  refresh_token: string;
  expires_in?: number;
  expires_at?: number;
  token_type?: string;
}
/** the only part that needs Supabase Auth; see gotrue.ts for the real one */
export interface Sessions {
  /** a new auth user for a pupil (no email of anyone, no password); its id and its made-up label address */
  create(): Promise<{ id: string; email: string }>;
  /** a fresh session for that auth user; with its label address when known (a new user), one Auth call fewer */
  issue(userId: string, email?: string): Promise<Session>;
  /** delete the auth user; best effort, never throws */
  remove(userId: string): Promise<void>;
  /** the auth user a bearer token belongs to, or null */
  userOf(token: string): Promise<string | null>;
}
export interface Deps {
  sql: Sql;
  sessions: Sessions;
  pepper: Uint8Array;
  now: () => Date;
  /** only for admin-wrap-legacy: the caller must present exactly this key */
  serverKey?: string;
  /** one line per sign-in with how long each step took (milliseconds and an outcome word, never a value) */
  log?: (line: string) => void;
}
export interface Ctx {
  ip: string;
  token?: string;
  /** the builder's token (header x-builder-token, added by the builder session's proxy); only builder-file reads it */
  builder?: string;
}
// deno-lint-ignore no-explicit-any
export type Body = Record<string, any>;
export type Reply = { ok: true; [k: string]: unknown } | { ok: false; e: string; wait?: number; by?: string; help?: string; form?: string };

/** A failed step of Supabase Auth: which step, the HTTP status it answered (0: no answer) and Auth's own error word.
    Only these three go into the function's log (http.ts), never a value (review of the first sign-in, 2026-11-29). */
export class StepError extends Error {
  constructor(public step: string, public status: number, public code?: string) {
    super("auth: " + step);
    this.name = "AuthError";
  }
}

const ZERO = "00000000-0000-0000-0000-000000000000";
const fail = (e: string, wait?: number): Reply => (wait === undefined ? { ok: false, e } : { ok: false, e, wait });
/** a "locked" answer with whom it is for (name, device, address, class, everyone, system) and who can end it (teacher or
    only waiting: anything unknown reads as "wait", so a screen never promises a lift that cannot happen); 0008_lock_scope.sql */
const SCOPES = ["name", "device", "address", "class", "everyone", "system"];
/** the class code was right, the name is not in the class's form (docs/GRADES_V1.md): the screen asks for the letter */
const wrongForm = (b: { form?: unknown }): Reply => ({ ok: false, e: "name", form: b.form === "first_initial" ? "first_initial" : "first" });
export const locked = (b: { wait?: number; by?: unknown; help?: unknown }): Reply =>
  ({ ok: false, e: "locked", wait: b.wait as number, by: SCOPES.includes(b.by as string) ? b.by as string : "name", help: b.help === "teacher" ? "teacher" : "wait" });
/** loose shape before the class's own settings are known: a short list of small whole numbers */
const picsLike = (x: unknown): x is number[] => isPictures(x, Array.isArray(x) ? x.length : 0, 99) && (x as number[]).length <= 4;

/** Step timings of one sign-in, for the function's log (review of the first sign-in on the project, 2026-11-29): the
    names of the steps, milliseconds, and the outcome word of the answer. Nothing the caller sent, nothing secret. */
export interface Clock {
  mark(step: string): void;
  done(outcome: string): void;
}
export function clock(d: Deps, fn: string): Clock {
  const t0 = performance.now();
  let last = t0;
  const steps: Record<string, number> = {};
  return {
    mark(step) {
      const now = performance.now();
      steps[step] = (steps[step] ?? 0) + Math.round(now - last);
      last = now;
    },
    done(outcome) {
      d.log?.(`timing ${fn} ${JSON.stringify({ ...steps, total: Math.round(performance.now() - t0), outcome: /^[a-z]{1,12}$/.test(outcome) ? outcome : "other" })}`);
    },
  };
}
const NOCLOCK: Clock = { mark() {}, done() {} };
/** runs a sign-in with its clock; the outcome is "ok", the answer's error word, or "throw" */
function timed(fn: string, impl: (d: Deps, body: Body, ctx: Ctx, c: Clock) => Promise<Reply>) {
  return async (d: Deps, body: Body, ctx: Ctx): Promise<Reply> => {
    const c = d.log ? clock(d, fn) : NOCLOCK;
    try {
      const r = await impl(d, body, ctx, c);
      c.done(r.ok ? "ok" : r.e);
      return r;
    } catch (err) {
      c.done("throw");
      throw err;
    }
  };
}

async function buckets(d: Deps, body: Body, ctx: Ctx) {
  const now = d.now();
  // no readable address: a bucket of its own for this request, so no two callers ever share one (review S5); the
  // per-name and per-class limits still hold for it
  const ip = ctx.ip || "unparsed:" + b64url(randomBytes(12));
  if (!ctx.ip) await d.sql`select private.note_unreadable(${now.toISOString()}::timestamptz)`; // counted for the teacher's health row
  // the address is hashed with a random salt that lives two days; the raw address is never stored or logged
  const day = (t: Date) => t.toISOString().slice(0, 10);
  // today's salt and, for the same address, yesterday's (so a per-address limit does not start again at midnight)
  const [salt, prev] = await Promise.all([
    d.sql`select private.ip_salt(${day(now)}::date, ${hex(randomBytes(16))}) as v`,
    d.sql`select private.ip_salt(${day(new Date(now.getTime() - 86_400_000))}::date, ${hex(randomBytes(16))}) as v`,
  ]).then(([a, b]) => [a[0].v as string, b[0].v as string]);
  const [ipPrev, dev, ipNow, lookup] = await Promise.all([
    tag(unhex(prev), "ip", ip, 8),
    isDeviceToken(body.device_token) ? tag(d.pepper, "dev", body.device_token) : Promise.resolve(""),
    tag(unhex(salt), "ip", ip, 8),
    tag(d.pepper, "class", normClassCode(body.class_code)),
  ]);
  return { now: now.toISOString(), ipPrev, dev, ip: ipNow, lookup };
}

// deno-lint-ignore no-explicit-any
async function begin(d: Deps, kind: string, body: Body, ctx: Ctx): Promise<{ b: any; k: Awaited<ReturnType<typeof buckets>> }> {
  const k = await buckets(d, body, ctx);
  const b = (await d.sql`select private.auth_begin(${kind}, ${k.lookup}, ${normName(body.name)}, ${k.dev}, ${k.ip}, ${k.ipPrev}, ${k.now}::timestamptz) as v`)[0].v;
  return { b, k };
}

/** the new code and pictures, hashed for this pupil */
async function secrets(d: Deps, pupil: string, code: string, pictures: number[], iter: number): Promise<string> {
  const cs = randomBytes(16), ps = randomBytes(16);
  // the two slow hashes at once: the same work, about half the wait
  const [code_hash, pic_hash] = await Promise.all([
    kdf(d.pepper, "code", pupil, code, cs, iter),
    kdf(d.pepper, "pic", pupil, pictureSecret(pictures), ps, iter),
  ]);
  return JSON.stringify({ code_salt: hex(cs), code_hash, pic_salt: hex(ps), pic_hash, iter });
}

/** a token for this device, handed out only after a correct sign-in; the database keeps its HMAC */
async function newDevice(d: Deps) {
  const token = b64url(randomBytes(32));
  return { token, hash: await tag(d.pepper, "dev", token) };
}

/** the session for a pupil; creates and links the auth user when there is none (first sign-in, or after a sign-out
    everywhere). null when the teacher took the pupil out of the class between the sign-in's steps: link_auth_user
    (0009) refuses a pupil in a hidden class, and also answers for a user that is already linked, so that case is
    checked again too (review of #94, B1) */
async function sessionFor(d: Deps, pupil: string, authUser: string | null, c: Clock = NOCLOCK): Promise<Session | null> {
  const made = authUser ? null : await d.sessions.create();
  c.mark("auth_user");
  const user = (await d.sql`select private.link_auth_user(${pupil}::uuid, ${authUser ?? made?.id}::uuid) as v`)[0].v as string | null;
  c.mark("link");
  if (made && user !== made.id) await d.sessions.remove(made.id); // a parallel sign-in linked one first, or the pupil was removed
  // a user made just now: its address is known, so the session needs one Auth call fewer
  const s = user ? await d.sessions.issue(user, made && user === made.id ? made.email : undefined) : null;
  c.mark("session");
  return s;
}

async function opened(d: Deps, r: { pupil: string; auth_user: string | null; old_auth_user?: string | null; name: string }, device?: string, c: Clock = NOCLOCK): Promise<Reply> {
  // three independent things at once: the old user (already cut off in the database) goes, the state is read, the session is made
  const [, stRows, session] = await Promise.all([
    r.old_auth_user ? d.sessions.remove(r.old_auth_user) : Promise.resolve(),
    d.sql`select private.pupil_state(${r.pupil}::uuid) as v`,
    sessionFor(d, r.pupil, r.auth_user, c),
  ]);
  const st = stRows[0].v;
  if (!session) return fail("pin");          // taken out of the class meanwhile: as for an unknown name
  return { ok: true, session, s: st.state ?? {}, updated_at: st.updated_at ?? null, name: r.name, ...(device ? { device_token: device } : {}) };
}

export const register = timed("register", async (d, body, ctx, c) => {
  if (!isClassCode(body.class_code) || !isName(body.name) || !isCode(body.code) || !picsLike(body.pictures)) return fail("input");
  if (isWeakCode(body.code)) return fail("weak");
  const { b, k } = await begin(d, "register", { ...body, device_token: undefined }, ctx);
  c.mark("begin");
  if (b.s === "locked") return locked(b);
  if (b.s === "name") return wrongForm(b);
  if (b.s !== "go") return fail("class");
  if (!isPictures(body.pictures, b.pic_count, b.pic_choices)) return fail("input");
  const id = crypto.randomUUID();
  const [next, dev] = await Promise.all([secrets(d, id, body.code, body.pictures, b.iter_default), newDevice(d)]);
  c.mark("hash");
  const r = (await d.sql`select private.register_pupil(${id}::uuid, ${b.class}::uuid, ${normName(body.name)}, ${next}::text::jsonb, ${dev.hash}, ${k.now}::timestamptz) as v`)[0].v;
  c.mark("write");
  if (r.s === "taken" && (await d.sql`select 1 from public.pupils where class_id = ${b.class}::uuid and name_key = app.name_key(${normName(body.name)})
        and created_at > ${k.now}::timestamptz - interval '1 hour'`).length) {
    // a pupil made in the last hour: most likely this one, whose first answer was lost (the sign-in after the write
    // failed, or the phone gave up). With the same code it is answered as a sign-in; anything else stays "taken".
    // It is a sign-in in every way: counted and limited as one, and a wrong code says nothing more than "taken".
    c.mark("heal");
    const again = await loginImpl(d, { class_code: body.class_code, name: body.name, code: body.code }, ctx, c);
    return again.ok || (!again.ok && again.e === "locked") ? again : fail("taken");
  }
  if (r.s !== "ok") return fail(r.s); // taken | roster | full
  return opened(d, { pupil: id, auth_user: null, name: r.name }, dev.token, c);
});

/** Sign in with the code. A pupil who came from the Sheet must send `new_code` and `pictures` in the same request;
    without them a right old code answers `setup` and opens nothing. */
async function loginImpl(d: Deps, body: Body, ctx: Ctx, c: Clock): Promise<Reply> {
  if (!isClassCode(body.class_code) || !isName(body.name) || !isCode(body.code)) return fail("input");
  const upgrade = body.new_code !== undefined || body.pictures !== undefined;
  if (upgrade && (!isCode(body.new_code) || !picsLike(body.pictures))) return fail("input");
  if (upgrade && isWeakCode(body.new_code)) return fail("weak");
  const { b, k } = await begin(d, "code", body, ctx);
  c.mark("begin");
  if (b.s === "locked") return locked(b);
  if (b.s === "name") return wrongForm(b);
  if (b.s !== "go") return fail("class");
  if (upgrade && !isPictures(body.pictures, b.pic_count, b.pic_choices)) return fail("input");
  // one slow hash on every path: against the pupil's salt, or against a throw-away one when there is nothing to compare with
  const pupil: string = b.pupil ?? ZERO;
  const salt = b.salt ? unhex(b.salt) : randomBytes(16);
  const iter: number = b.iter ?? b.iter_default;
  const [hash, next, dev] = await Promise.all([
    b.algo === "legacy-sha256"
      ? legacySheetHash(String(b.legacy_salt ?? ""), body.code).then((h) => kdf(d.pepper, "code-legacy", pupil, h, salt, iter))
      : kdf(d.pepper, "code", pupil, body.code, salt, iter),
    upgrade ? secrets(d, pupil, body.new_code, body.pictures, b.iter_default) : Promise.resolve(null),
    k.dev ? Promise.resolve(null) : newDevice(d), // a device without a token gets one, if the code is right
  ]);
  c.mark("hash");
  const r = (await d.sql`select private.auth_finish(${b.attempt}::bigint, ${hash}, ${next}::text::jsonb, ${dev?.hash ?? ""}, ${k.now}::timestamptz) as v`)[0].v;
  c.mark("write");
  if (!r.ok) return fail(r.setup ? "setup" : "pin"); // pin: wrong code, no such pupil, code reset and not set yet: one answer
  return opened(d, r, dev?.token, c);
}
export const login = timed("login", loginImpl);

/** "I forgot my code": the secret pictures, or the teacher's one-time code; plus the new code and new pictures. */
export const recover = timed("recover", async (d, body, ctx, c) => {
  const byOtc = body.otc !== undefined;
  if (!isClassCode(body.class_code) || !isName(body.name) || !isCode(body.new_code) || !picsLike(body.new_pictures)) return fail("input");
  if (byOtc ? !isOtc(body.otc) : !picsLike(body.pictures)) return fail("input");
  if (isWeakCode(body.new_code)) return fail("weak");
  const { b, k } = await begin(d, byOtc ? "otc" : "picture", body, ctx);
  c.mark("begin");
  if (b.s === "locked") return locked(b);
  if (b.s === "name") return wrongForm(b);
  if (b.s !== "go") return fail("class");
  if (!isPictures(body.new_pictures, b.pic_count, b.pic_choices) || (!byOtc && !isPictures(body.pictures, b.pic_count, b.pic_choices))) return fail("input");
  const pupil: string = b.pupil ?? ZERO;
  const salt = b.salt ? unhex(b.salt) : randomBytes(16);
  // the proof and the new code and pictures are hashed at once, before the answer is known, so right and wrong cost
  // the same; every device the pupil had is forgotten, this one starts again
  const [proof, next, dev] = await Promise.all([
    kdf(d.pepper, byOtc ? "otc" : "pic", pupil, byOtc ? body.otc : pictureSecret(body.pictures), salt, b.iter ?? b.iter_default),
    secrets(d, pupil, body.new_code, body.new_pictures, b.iter_default),
    newDevice(d),
  ]);
  c.mark("hash");
  const r = (await d.sql`select private.auth_finish(${b.attempt}::bigint, ${proof}, ${next}::text::jsonb, ${dev.hash}, ${k.now}::timestamptz) as v`)[0].v;
  c.mark("write");
  if (!r.ok) return fail(byOtc ? "otc" : "picture");
  return opened(d, r, dev.token, c);
});

/** The caller must be a signed-in teacher of that pupil's class. The token decides who she is; nothing in the body does. */
export async function teacherReset(d: Deps, body: Body, ctx: Ctx): Promise<Reply> {
  const action = body.action ?? "reset";
  if (!["reset", "unlock", "unlock_class"].includes(action) || !isUuid(action === "unlock_class" ? body.class_id : body.pupil_id)) return fail("input");
  const teacher = ctx.token ? await d.sessions.userOf(ctx.token) : null;
  if (!teacher) return fail("forbidden");
  if (action !== "reset") { // clear locks only: the code and the pictures are not touched
    const now = d.now().toISOString();
    const u = action === "unlock"
      ? (await d.sql`select private.teacher_unlock(${teacher}::uuid, ${body.pupil_id}::uuid, ${now}::timestamptz) as v`)[0].v
      : (await d.sql`select private.teacher_unlock_class(${teacher}::uuid, ${body.class_id}::uuid, ${now}::timestamptz) as v`)[0].v;
    return u.ok ? { ok: true } : fail(u.e === "limit" ? "limit" : "forbidden"); // limit: twice a day, then the reset
  }
  // not her pupil: answered before the slow hash, so a stranger's token cannot make the function work (review N3)
  if (!(await d.sql`select private.teacher_has_pupil(${teacher}::uuid, ${body.pupil_id}::uuid) as v`)[0].v) return fail("forbidden");
  // her daily cap of new codes (review of #86, S7), before the slow hash too; teacher_reset enforces it under a lock
  if ((await d.sql`select private.teacher_resets_left(${teacher}::uuid, ${d.now().toISOString()}::timestamptz) as v`)[0].v < 1) return fail("limit");
  const iter = (await d.sql`select kdf_iter from private.settings`)[0].kdf_iter as number;
  const otc = randomDigits(6);
  const salt = randomBytes(16);
  const hash = await kdf(d.pepper, "otc", body.pupil_id, otc, salt, iter);
  const r = (await d.sql`select private.teacher_reset(${teacher}::uuid, ${body.pupil_id}::uuid, ${hex(salt)}, ${hash}, ${iter}::int, ${d.now().toISOString()}::timestamptz) as v`)[0].v;
  if (!r.ok) return fail(r.e === "limit" ? "limit" : "forbidden"); // not her pupil and "no such pupil" look the same
  if (r.old_auth_user) await d.sessions.remove(r.old_auth_user);
  return { ok: true, otc, expires_at: r.expires_at, name: r.name }; // shown to the teacher once; only its hash is stored
}

/** Migration, once: wraps the Sheet's fast hashes with the pepper so they never stay bare in the database.
    Only the holder of the server key may call it; a few per call so one call stays inside the CPU limit. */
export async function wrapLegacy(d: Deps, _body: Body, ctx: Ctx): Promise<Reply> {
  if (!d.serverKey || !ctx.token || !sameHex(await tag(d.pepper, "k", ctx.token), await tag(d.pepper, "k", d.serverKey))) return fail("forbidden");
  const iter = (await d.sql`select kdf_iter from private.settings`)[0].kdf_iter as number;
  const rows = (await d.sql`select private.legacy_next(8) as v`)[0].v as { pupil: string; hash: string }[];
  let remaining = 0;
  for (const row of rows) {
    const salt = randomBytes(16);
    const hash = await kdf(d.pepper, "code-legacy", row.pupil, row.hash, salt, iter);
    remaining = (await d.sql`select private.legacy_store(${row.pupil}::uuid, ${hex(salt)}, ${hash}, ${iter}::int) as v`)[0].v as number;
  }
  return { ok: true, wrapped: rows.length, remaining };
}

const CLASS_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"; // no 0/O, 1/I/L
function classCode(): string {
  let out = "";
  while (out.length < 8) for (const x of randomBytes(16)) if (x < 248 && out.length < 8) out += CLASS_ALPHABET[x % 31];
  return out;
}
/** Owner only (the server key): create a class, give a class a new code, switch the copy phase on or off.
    The class code is shown once, here; the database keeps only a keyed lookup of it. */
export async function adminClass(d: Deps, body: Body, ctx: Ctx): Promise<Reply> {
  if (!d.serverKey || !ctx.token || !sameHex(await tag(d.pepper, "k", ctx.token), await tag(d.pepper, "k", d.serverKey))) return fail("forbidden");
  // a class is made in its grade (docs/GRADES_V1.md): the grade's label, e.g. ה׳, is required
  if (body.action === "create" && typeof body.name === "string" && body.name.length >= 1 && body.name.length <= 40
      && typeof body.grade === "string" && body.grade.trim().length >= 1 && body.grade.length <= 20) {
    const code = classCode();
    const id = (await d.sql`select private.class_create(${body.name}, ${body.grade.trim()}, ${await tag(d.pepper, "class", code)}) as v`)[0].v;
    return { ok: true, class_id: id, class_code: code };
  }
  if (body.action === "rotate" && isUuid(body.class_id)) {
    const code = classCode();
    const done = (await d.sql`select private.class_rotate(${body.class_id}::uuid, ${await tag(d.pepper, "class", code)}) as v`)[0].v;
    return done ? { ok: true, class_code: code } : fail("input");
  }
  if (body.action === "shadow_on" || body.action === "shadow_off") {
    const r = (await d.sql`select private.shadow_set(${body.action === "shadow_on"}) as v`)[0].v;
    for (const u of r.old_auth_users as string[]) await d.sessions.remove(u);
    return { ok: true, shadow_mode: r.shadow_mode, signed_out: r.old_auth_users.length };
  }
  return fail("input");
}
