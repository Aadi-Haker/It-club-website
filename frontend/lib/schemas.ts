import { z } from "zod";

export const homeContentSchema = z
  .object({
    title: z.string().max(160).optional(),
    summary: z.string().max(2000).optional(),
    description: z.string().max(2000).optional(),
    announcement: z.string().max(2000).optional(),
    message: z.string().max(2000).optional(),
  })
  .passthrough();

export const publicEventSchema = z.object({
  id: z.string().min(1).max(40),
  title: z.string().min(1).max(160),
  description: z.string().max(1000),
  date: z.string().max(80),
  location: z.string().max(120),
  status: z.enum(["published", "completed"]),
  registration_open: z.boolean(),
});

export const publicEventsSchema = z.array(publicEventSchema).max(50);

export type HomeContent = z.infer<typeof homeContentSchema>;
export type PublicEvent = z.infer<typeof publicEventSchema>;