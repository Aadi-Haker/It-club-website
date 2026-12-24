"use client";

import { useQuery } from "@tanstack/react-query";
import { ApiError, api } from "@/lib/api";
import { homeContentSchema } from "@/lib/schemas";

async function fetchHomeContent() {
  try {
    const response = await api.get<unknown>("/api/public/content/home");
    return homeContentSchema.parse(response.data);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

export function HomeContent() {
  const query = useQuery({ queryKey: ["public-content", "home"], queryFn: fetchHomeContent });

  if (query.isPending) {
    return <p aria-live="polite" className="content-state">Loading published updates…</p>;
  }

  if (query.isError) {
    return (
      <div aria-live="polite" className="content-state">
        <p>Published updates could not be loaded.</p>
        <button className="text-button" onClick={() => void query.refetch()} type="button">
          Try again
        </button>
      </div>
    );
  }

  const message =
    query.data?.summary ??
    query.data?.description ??
    query.data?.announcement ??
    query.data?.message;

  if (!message) {
    return <p className="content-state">There are no published updates yet.</p>;
  }

  return (
    <article className="announcement-card">
      <span className="eyebrow">Published update</span>
      {query.data?.title && <h3>{query.data.title}</h3>}
      <p>{message}</p>
    </article>
  );
}