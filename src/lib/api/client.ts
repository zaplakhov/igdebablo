export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

export function buildApiUrl(endpoint: string): string {
  return `${API_BASE_URL}${endpoint}`;
}

export async function apiFetch(endpoint: string, options: RequestInit = {}): Promise<Response> {
  return fetch(buildApiUrl(endpoint), {
    ...options,
    credentials: 'include',
  });
}

export async function readJson<T>(response: Response): Promise<T> {
  const text = await response.text();

  if (!text) {
    return undefined as T;
  }

  return JSON.parse(text) as T;
}

async function throwApiError(response: Response): Promise<never> {
  const error = await response.json().catch(() => ({ detail: response.statusText }));
  throw new ApiError(error.detail || `HTTP error! status: ${response.status}`, response.status, error.code);
}

export async function request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  };

  const response = await apiFetch(endpoint, {
    ...options,
    headers,
  });

  if (!response.ok) {
    await throwApiError(response);
  }

  return readJson<T>(response);
}
