// Edge Function request-submit. The logic is in ../_shared/content.ts (requestSubmit); this file only wires it to HTTP.
import { requestSubmit } from "../_shared/content.ts";
import { contentDeps, ORIGINS } from "../_shared/deps.ts";
import { handler } from "../_shared/http.ts";

Deno.serve(handler(requestSubmit, contentDeps, ORIGINS));
