/**
 * Lightweight fetch wrapper that automatically injects Authorization Bearer JWT
 * (when logged in) or falls back to X-Demo-User in demo mode, and normalizes
 * Backend AppError JSON ({ errorCode, message, details }).
 */

export class ApiError extends Error {
  status: number;
  errorCode: string;
  details: Record<string, unknown>;

  constructor(
    status: number,
    errorCode: string,
    message: string,
    details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.errorCode = errorCode;
    this.details = details;
  }
}

const TOKEN_STORAGE_KEY = 'officehub_access_token';
let activeDemoUserId = 'u-sv-req';
let memoryToken: string | null = null;

export function setAuthToken(token: string | null): void {
  memoryToken = token;
  try {
    if (token) {
      sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    }
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // Ignore storage errors in restricted contexts
  }
}

export function getAuthToken(): string | null {
  if (memoryToken) return memoryToken;
  try {
    const stored = sessionStorage.getItem(TOKEN_STORAGE_KEY);
    if (stored) {
      memoryToken = stored;
      return stored;
    }
  } catch {
    // Ignore storage errors
  }
  return null;
}

export function clearAuthToken(): void {
  setAuthToken(null);
}

export function setActiveDemoUserHeader(userId: string): void {
  activeDemoUserId = userId || 'u-sv-req';
}

export function getActiveDemoUserHeader(): string {
  return activeDemoUserId;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has('Content-Type') && options.body && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json');
  }

  const token = getAuthToken();
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  } else if (!headers.has('X-Demo-User')) {
    headers.set('X-Demo-User', activeDemoUserId);
  }

  const res = await fetch(path, {
    ...options,
    headers,
  });

  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { message: text };
    }
  }

  if (!res.ok) {
    const errObj = (data && typeof data === 'object' ? data : {}) as Record<string, unknown>;
    const detail = errObj.detail;
    const msg =
      typeof errObj.message === 'string'
        ? errObj.message
        : typeof detail === 'string'
          ? detail
          : detail && typeof detail === 'object' && 'message' in detail
            ? String((detail as Record<string, unknown>).message)
            : `Request failed (${res.status})`;
    throw new ApiError(
      res.status,
      String(errObj.errorCode || 'HTTP_ERROR'),
      msg,
      (errObj.details as Record<string, unknown>) || {},
    );
  }

  return data as T;
}
