// Edge Function builder-file. The logic is in ../_shared/content.ts (builderFile); this file only wires it to HTTP.
import { builderFile } from "../_shared/content.ts";
import { contentDeps, ORIGINS } from "../_shared/deps.ts";
import { handler } from "../_shared/http.ts";

Deno.serve(handler(builderFile, contentDeps, ORIGINS));
