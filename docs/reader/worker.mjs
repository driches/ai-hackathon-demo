// Cloudflare reads this response header before it injects JavaScript Detections.
// Never copy a nonce from the request or apply one to the page's own scripts.
export default {
  async fetch(request, env) {
    // A conditional or partial response could pair a new policy with old HTML.
    const headers = new Headers(request.headers);
    for (const key of ["If-None-Match", "If-Modified-Since", "Range", "If-Range"]) {
      headers.delete(key);
    }
    const asset = await env.ASSETS.fetch(new Request(request, { headers }));
    if (!/^text\/html(?:;|$)/i.test(asset.headers.get("Content-Type") || "")) {
      return asset;
    }

    const response = new Response(asset.body, asset);
    const csp = response.headers.get("Content-Security-Policy");
    if (!csp) {
      return new Response("Missing site policy", { status: 500 });
    }
    const nonce = btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(18))));
    response.headers.set(
      "Content-Security-Policy",
      csp.replaceAll(/\bscript-src(?:-elem)? 'self'/g, `$& 'nonce-${nonce}'`),
    );
    response.headers.set("Cache-Control", "private, no-store");
    response.headers.delete("ETag");
    response.headers.delete("Last-Modified");
    return response;
  },
};
