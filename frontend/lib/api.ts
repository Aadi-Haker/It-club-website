import axios from "axios";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const apiBaseUrl = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:18000").replace(/\/+$/, "");

export const api = axios.create({
  baseURL: apiBaseUrl,
  timeout: 8000,
  withCredentials: true,
  headers: { Accept: "application/json" },
});

api.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (!axios.isAxiosError(error)) return Promise.reject(error);

    if (error.response?.status === 401 && typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent("itclub:unauthenticated"));
    }

    const body = error.response?.data as { detail?: unknown } | undefined;
    const message = typeof body?.detail === "string" ? body.detail : error.message;
    return Promise.reject(new ApiError(message || "The API request failed.", error.response?.status));
  },
);