// Shared HTTP client for the frontend.
//
// Every request goes through buildRequestInit so the default headers
// (Content-Type for JSON bodies, Authorization when logged in) are MERGED with
// any headers a caller passes, never replaced by them. Previously the old
// api() helper spread `...options` after building headers, so a caller that
// passed its own `headers` silently dropped Content-Type, and the backend
// rejected PATCH /carts/items/{id} with 422.
(function (root) {
  "use strict";

  class ApiError extends Error {
    constructor(message, status, body) {
      super(message);
      this.name = "ApiError";
      this.status = status;
      this.body = body;
    }
  }

  function hasHeader(headers, name) {
    const wanted = name.toLowerCase();
    return Object.keys(headers).some((key) => key.toLowerCase() === wanted);
  }

  function buildRequestInit(options = {}, token = null) {
    const headers = { ...(options.headers || {}) };

    if (options.body !== undefined && !hasHeader(headers, "content-type")) {
      headers["Content-Type"] = "application/json";
    }
    if (token && !hasHeader(headers, "authorization")) {
      headers.Authorization = `Bearer ${token}`;
    }

    return { ...options, headers };
  }

  // Turn a FastAPI error body into one readable sentence.
  function errorMessage(body, status) {
    const detail = body && typeof body === "object" ? body.detail : body;

    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    if (Array.isArray(detail) && detail.length) {
      return detail
        .map((entry) => (entry && entry.msg ? entry.msg : String(entry)))
        .join("; ");
    }
    return `Request failed (${status})`;
  }

  function storedToken() {
    try {
      return root.localStorage ? root.localStorage.getItem("token") : null;
    } catch {
      return null;
    }
  }

  async function api(path, options = {}) {
    const response = await root.fetch(
      path,
      buildRequestInit(options, storedToken()),
    );

    const contentType = response.headers.get("content-type") || "";
    const body = contentType.includes("application/json")
      ? await response.json()
      : await response.text();

    if (!response.ok) {
      throw new ApiError(errorMessage(body, response.status), response.status, body);
    }

    return body;
  }

  const FoodApi = { ApiError, api, buildRequestInit, errorMessage };
  root.FoodApi = FoodApi;

  if (typeof module !== "undefined" && module.exports) {
    module.exports = FoodApi;
  }
})(typeof window !== "undefined" ? window : globalThis);