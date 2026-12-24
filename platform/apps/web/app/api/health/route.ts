import { ApiHealthResponseSchema, parseWebServerEnvironment } from "@itclub/shared";
import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

export function GET() {
  parseWebServerEnvironment(process.env);

  const response = ApiHealthResponseSchema.parse({
    status: "ok",
    service: "itclub-platform-web",
  });

  return NextResponse.json(response, {
    headers: { "Cache-Control": "no-store" },
  });
}