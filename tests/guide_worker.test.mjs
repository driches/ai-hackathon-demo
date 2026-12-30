import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import worker from "../docs/reader/worker.mjs";

const url = "https://guide.example/ai-agents-document-tools-tutorial/";
const csp = "Content-Security-Policy";
const rules = readFileSync(new URL("../docs/reader/_headers", import.meta.url), "utf8");
const security = new Headers([...rules.matchAll(/^  ([\w-]+): (.+)$/gm)].map(m => m.slice(1)));
security.set("Content-Type", "text/html; charset=utf-8");
const html = '<script src="/ai-agents-document-tools-tutorial/reader.js"></script>';

test("HTML gets a fresh nonce for all three script directives and keeps both beacon pins", async () => {
  const seen = new Set();
  for (const [method, status] of [["GET", 200], ["GET", 200], ["HEAD", 200], ["GET", 404]]) {
    const headers = new Headers(security);
    headers.set("Cache-Control", "public, max-age=60");
    headers.set("ETag", '"old"');
    headers.set("Last-Modified", "Wed, 01 Jan 2025 00:00:00 GMT");
    const body = method === "HEAD" ? null : html;
    const ASSETS = { fetch: () => new Response(body, { status, headers }) };
    const response = await worker.fetch(new Request(url, { method }), { ASSETS });
    assert.equal(response.status, status);
    assert.equal(await response.text(), body ?? "");
    const policy = response.headers.get(csp);
    const styles = policy.split(/[;,]/).map(s => s.trim()).filter(s => s.startsWith("style-src"));
    assert.deepEqual(styles, ["style-src 'self'"]);
    assert.equal(policy.match(/'nonce-/g)?.length, 3);
    const matches = [...policy.matchAll(/([\w-]+) 'self' 'nonce-([A-Za-z0-9+/]{24})'/g)];
    const nonce = matches[0]?.[2];
    assert.deepEqual(matches.map(m => m.slice(1)), [
      ["script-src", nonce], ["script-src-elem", nonce], ["script-src-elem", nonce],
    ]);
    assert.ok(!seen.has(nonce));
    seen.add(nonce);

    // Only the nonce and cache policy should differ from the site's security headers.
    const normalized = new Headers(response.headers);
    normalized.set(csp, policy.replaceAll(` 'nonce-${nonce}'`, ""));
    assert.equal(normalized.get("Cache-Control"), "private, no-store");
    normalized.delete("Cache-Control");
    assert.deepEqual([...normalized], [...security]);
  }
});

test("conditional and partial requests fetch a complete document", async () => {
  const headers = {
    "If-None-Match": '"old"',
    "If-Modified-Since": "Wed, 01 Jan 2025 00:00:00 GMT",
    "Range": "bytes=0-20",
    "If-Range": '"old"',
    "Accept": "text/html",
  };
  const ASSETS = {
    fetch(incoming) {
      assert.deepEqual([...incoming.headers], [["accept", "text/html"]]);
      return new Response(html, { headers: security });
    },
  };
  const response = await worker.fetch(new Request(url, { headers }), { ASSETS });
  assert.equal(response.status, 200);
  assert.equal(await response.text(), html);
});

test("non-HTML assets pass through unchanged", async () => {
  const asset = Response.json([], { headers: { ETag: '"index"' } });
  const response = await worker.fetch(new Request(url), { ASSETS: { fetch: () => asset } });
  assert.equal(response, asset);
});

test("HTML without a policy fails closed", async () => {
  const asset = new Response(html, { headers: { "Content-Type": "text/html" } });
  const response = await worker.fetch(new Request(url), { ASSETS: { fetch: () => asset } });
  assert.equal(response.status, 500);
  assert.doesNotMatch(await response.text(), /<script/);
});

test("only document visits get one pinned analytics tag without a nonce", async (t) => {
  const tags = [];
  globalThis.HTMLRewriter = class {
    on(selector, handler) {
      assert.equal(selector, "body");
      handler.element({ append: tag => tags.push(tag) });
      return this;
    }
    transform(response) { return response; }
  };
  t.after(() => { delete globalThis.HTMLRewriter; });
  const token = "a".repeat(32);
  const request = new Request(url, { headers: { "Sec-Fetch-Dest": "document" } });
  const ASSETS = { fetch: () => new Response(html, { headers: security }) };
  const env = { ASSETS, WEB_ANALYTICS_SITE_TOKEN: token };
  await worker.fetch(new Request(url), env);
  await worker.fetch(request, { ASSETS });
  await worker.fetch(request, { ASSETS, WEB_ANALYTICS_SITE_TOKEN: "bad'input" });
  assert.equal(tags.length, 0);

  await worker.fetch(request, env);
  assert.equal(tags.length, 1);
  const [tag] = tags;
  const policy = security.get(csp);
  assert.doesNotMatch(tag, /nonce/i);
  assert.match(tag, /crossorigin="anonymous"/);
  assert.equal(tag.match(/src="([^"]+)"/)[1], policy.match(/https:\/\/[^ ]+/)[0]);
  assert.equal(tag.match(/integrity="([^"]+)"/)[1], policy.match(/'(sha512-[^']+)'/)[1]);
  const config = JSON.parse(tag.match(/data-cf-beacon='([^']+)'/)[1]);
  assert.equal(config.token, token);
  assert.equal(config.send.to, "/cdn-cgi/rum");
});

test("old chapter URLs are passed through to assets without redirects", async () => {
  const asset = new Response("Not found", { status: 404 });
  for (const path of ["/nasa/", "/retrieval/", "/retrieval/index.html", "/search.json"]) {
    const response = await worker.fetch(new Request(`https://guide.example${path}`), {
      ASSETS: { fetch: () => asset },
    });
    assert.equal(response, asset, path);
    assert.equal(response.status, 404, path);
    assert.equal(response.headers.get("Location"), null, path);
  }
});
