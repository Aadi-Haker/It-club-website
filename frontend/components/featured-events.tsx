"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { legacyUrl } from "@/lib/legacy-url";
import { publicEventsSchema } from "@/lib/schemas";

async function fetchEvents() {
  const response = await api.get<unknown>("/api/public/events?limit=3");
  return publicEventsSchema.parse(response.data);
}

export function FeaturedEvents() {
  const query = useQuery({ queryKey: ["public-events", "featured"], queryFn: fetchEvents });

  if (query.isPending) {
    return <p aria-live="polite" className="content-state">Loading published events…</p>;
  }

  if (query.isError) {
    return (
      <div aria-live="polite" className="content-state">
        <p>Published events could not be loaded.</p>
        <button className="text-button" onClick={() => void query.refetch()} type="button">
          Try again
        </button>
      </div>
    );
  }

  const events = query.data.filter((event) => event.status === "published");

  if (events.length === 0) {
    return <p className="content-state">There are no published upcoming events yet.</p>;
  }

  return (
    <div className="feature-grid">
      {events.map((event) => (
        <article className="feature-card" key={event.id}>
          <span className="eyebrow">{event.registration_open ? "Registration open" : "Registration closed"}</span>
          <h3>{event.title}</h3>
          {event.date && <p className="event-date">{event.date}</p>}
          {event.description && <p>{event.description}</p>}
          <a className="feature-action" href={legacyUrl("/events.html")}>
            View event schedule <span aria-hidden="true">→</span>
          </a>
        </article>
      ))}
    </div>
  );
}