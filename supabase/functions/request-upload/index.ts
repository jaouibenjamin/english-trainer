// Edge Function request-upload. The logic is in ../_shared/content.ts (requestUpload); this file only wires it to HTTP.
import { requestUpload } from "../_shared/content.ts";
import { contentDeps, ORIGINS } from "../_shared/deps.ts";
import { handler } from "../_shared/http.ts";

Deno.serve(handler(requestUpload, contentDeps, ORIGINS));
