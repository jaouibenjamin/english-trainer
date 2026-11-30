// Edge Function content-sweep. The logic is in ../_shared/content.ts (contentSweep); this file only wires it to HTTP.
import { contentSweep } from "../_shared/content.ts";
import { contentDeps, ORIGINS } from "../_shared/deps.ts";
import { handler } from "../_shared/http.ts";

Deno.serve(handler(contentSweep, contentDeps, ORIGINS));
