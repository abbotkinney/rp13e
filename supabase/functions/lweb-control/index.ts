import { handleLwebControl } from "./handler.ts";

const allowedOrigins = (Deno.env.get("LWEB_ALLOWED_ORIGINS") ?? "")
  .split(",").map((value) => value.trim()).filter(Boolean);

Deno.serve((req: Request) => handleLwebControl(req, allowedOrigins));
