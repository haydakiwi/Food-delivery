// Run with: node --test frontend/tests/
const test = require("node:test");
const assert = require("node:assert/strict");

const { ApiError, api, buildRequestInit, errorMessage } = require("../api.js");

function fakeResponse(status, body) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get: () => "application/json" },
    json: async () => body,
    text: async () => JSON.stringify(body),
  };
}

// Regression: caller-supplied headers used to replace the defaults, so
// PATCH /carts/items/{id} was sent without Content-Type and got a 422.
test("caller headers are merged with Content-Type, not replacing it", () => {
  const init = buildRequestInit(
    {
      method: "PATCH",
      headers: { Authorization: "Bearer abc" },
      body: JSON.stringify({ quantity: 2 }),
    },
    null,
  );

  assert.equal(init.headers["Content-Type"], "application/json");
  assert.equal(init.headers.Authorization, "Bearer abc");
  assert.equal(init.method, "PATCH");
});

test("saved token is added when the caller sends no Authorization", () => {
  const init = buildRequestInit({ method: "DELETE" }, "tok123");
  assert.equal(init.headers.Authorization, "Bearer tok123");
  assert.equal(init.headers["Content-Type"], undefined); // no body, no JSON header
});

test("a caller's own Content-Type is kept (case-insensitive)", () => {
  const init = buildRequestInit(
    { body: "x", headers: { "content-type": "text/plain" } },
    null,
  );
  assert.equal(init.headers["content-type"], "text/plain");
  assert.equal(init.headers["Content-Type"], undefined);
});

test("errorMessage reads FastAPI string and validation details", () => {
  assert.equal(errorMessage({ detail: "Cart is empty" }, 409), "Cart is empty");
  assert.equal(
    errorMessage({ detail: [{ msg: "Field required" }, { msg: "Too big" }] }, 422),
    "Field required; Too big",
  );
  assert.equal(errorMessage({}, 500), "Request failed (500)");
});

test("api() sends merged headers and throws ApiError on failure", async () => {
  const calls = [];
  globalThis.localStorage = { getItem: () => "saved-token" };
  globalThis.fetch = async (path, init) => {
    calls.push({ path, init });
    return fakeResponse(422, { detail: [{ msg: "Input should be a valid dictionary" }] });
  };

  await assert.rejects(
    api("/carts/items/item_001", {
      method: "PATCH",
      body: JSON.stringify({ quantity: 3 }),
    }),
    (error) => {
      assert.ok(error instanceof ApiError);
      assert.equal(error.status, 422);
      assert.equal(error.message, "Input should be a valid dictionary");
      return true;
    },
  );

  assert.equal(calls[0].init.headers["Content-Type"], "application/json");
  assert.equal(calls[0].init.headers.Authorization, "Bearer saved-token");

  delete globalThis.fetch;
  delete globalThis.localStorage;
});