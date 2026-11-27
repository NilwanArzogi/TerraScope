const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "";

export interface ApiSuccess<T> {
  success: true;
  data: T;
  meta?: Record<string, unknown>;
}

export interface ApiFailure {
  success: false;
  error: { code: string; message: string; details?: unknown };
}

export type ApiResponse<T> = ApiSuccess<T> | ApiFailure;

export async function apiGet<T>(path: string, signal?: AbortSignal): Promise<ApiResponse<T>> {
  const response = await fetch(`${API_BASE_URL}${path}`, { signal });
  return (await response.json()) as ApiResponse<T>;
}
