/**
 * Cloudflare Pages Function — Allowlisted CORS Proxy for OpenWorld Asset Library GitHub Releases GLBs.
 * Only proxies public read-only GLB files hosted under totokim222111/openworld-assets-* repositories.
 */
const ALLOWED_PREFIXES = [
  'https://github.com/totokim222111/openworld-assets-',
  'https://raw.githubusercontent.com/totokim222111/openworld-assets-',
];

export async function onRequest(context) {
  const { request } = context;

  if (request.method === 'OPTIONS') {
    return new Response(null, {
      status: 204,
      headers: {
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Methods': 'GET, HEAD, OPTIONS',
        'Access-Control-Allow-Headers': '*',
        'Access-Control-Max-Age': '86400',
      },
    });
  }

  if (request.method !== 'GET' && request.method !== 'HEAD') {
    return new Response('Method Not Allowed', { status: 405 });
  }

  const reqUrl = new URL(request.url);
  const target = reqUrl.searchParams.get('u') || '';
  if (!ALLOWED_PREFIXES.some((p) => target.startsWith(p))) {
    return new Response('Forbidden target URL', { status: 403 });
  }
  if (!target.toLowerCase().endsWith('.glb') && !target.toLowerCase().endsWith('.gltf') && !target.toLowerCase().endsWith('.png')) {
    return new Response('Unsupported file extension', { status: 400 });
  }

  const upstream = await fetch(target, {
    method: request.method,
    redirect: 'follow',
    headers: {
      'User-Agent': 'OpenWorldAssetLibrary-PagesProxy/1.0',
    },
  });

  if (!upstream.ok) {
    return new Response(`Upstream error ${upstream.status}`, { status: upstream.status });
  }

  const headers = new Headers();
  const ct = target.toLowerCase().endsWith('.png') ? 'image/png' : 'model/gltf-binary';
  headers.set('Content-Type', ct);
  headers.set('Access-Control-Allow-Origin', '*');
  headers.set('Cache-Control', 'public, max-age=86400');
  const clen = upstream.headers.get('Content-Length');
  if (clen) headers.set('Content-Length', clen);

  return new Response(upstream.body, {
    status: 200,
    headers,
  });
}
