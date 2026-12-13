/**
 * Lightweight fetch wrapper that automatically injects X-Demo-User from active auth state
 * and normalizes Backend AppError JSON ({ errorCode, message, details }).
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

let activeDemoUserId = 'u-sv-req';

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
  if (!headers.has('Content-Type') && options.body) {
    headers.set('Content-Type', 'application/json');
  }
  if (!headers.has('X-Demo-User')) {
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
    throw new ApiError(
      res.status,
      String(errObj.errorCode || 'HTTP_ERROR'),
      String(errObj.message || errObj.detail || `Request failed (${res.status})`),
      (errObj.details as Record<string, unknown>) || {},
    );
  }

  return data as T;
}
