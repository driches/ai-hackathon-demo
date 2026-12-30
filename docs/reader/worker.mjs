// Automatic Web Analytics injection would also grant the beacon the bot nonce.
// Use the reviewed pins from _headers, with no nonce and no cross-origin reports.
function addAnalytics(response, policy, token) {
  const url = policy.match(/https:\/\/static\.cloudflareinsights\.com\/beacon\.min\.js\/v[0-9a-f]+/)?.[0];
  const digest = policy.match(/'(sha512-[A-Za-z0-9+/]{86}==)'/)?.[1];
  if (!url || !digest || !/^[0-9a-f]{32}$/.test(token)) return response;

  const config = JSON.stringify({ token, spa: 2, send: { to: "/cdn-cgi/rum" } });
  return new HTMLRewriter().on("body", {
    element(body) {
      body.append(
        `<script type="module" src="${url}" integrity="${digest}" crossorigin="anonymous" ` +
          `data-cf-beacon='${config}'></script>`,
        { html: true },
      );
    },
  }).transform(response);
}

// Cloudflare reads this response header before it injects JavaScript Detections.
// Never copy a nonce from the request or apply one to the page's own scripts.
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/nasa" || url.pathname === "/nasa/" || url.pathname === "/nasa/index.html") {
      url.pathname = "/ai-agents-document-tools-tutorial/";
      return Response.redirect(url.toString(), 301);
    }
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
    if (request.method === "GET" && response.status === 200 &&
        request.headers.get("Sec-Fetch-Dest") === "document") {
      return addAnalytics(response, csp, env.WEB_ANALYTICS_SITE_TOKEN);
    }
    return response;
  },
};
