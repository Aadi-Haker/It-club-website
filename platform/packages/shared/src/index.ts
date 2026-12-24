import { z } from "zod";

export const ApiHealthResponseSchema = z.object({
  status: z.literal("ok"),
  service: z.string().min(1),
});

export const WebServerEnvironmentSchema = z.object({
  NODE_ENV: z.enum(["development", "test", "production"]).default("development"),
  SITE_ORIGIN: z.url().default("http://127.0.0.1:13000"),
  API_INTERNAL_ORIGIN: z.url().default("http://127.0.0.1:18080"),
});

export type ApiHealthResponse = z.infer<typeof ApiHealthResponseSchema>;
export type WebServerEnvironment = z.infer<typeof WebServerEnvironmentSchema>;

export function parseWebServerEnvironment(source: Record<string, string | undefined>) {
  return WebServerEnvironmentSchema.parse(source);
}