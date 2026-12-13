// Indiana Special Education Guide: Node server for Railway (or any Node host).
// Serves the app from ./public and answers POST /api/ask with the Claude API.
// No dependencies: needs Node 20+ for built-in fetch.
'use strict';
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
require('./public/rag.js');
const R = globalThis.SpedRAG;

const PORT = process.env.PORT || 3000;
const KEY = process.env.ANTHROPIC_API_KEY;
const MODEL = process.env.MODEL || 'claude-sonnet-5-5';          // answers
const FAST_MODEL = process.env.FAST_MODEL || 'claude-haiku-5-5'; // follow-up questions and scope check
const RATE_LIMIT = Number(process.env.RATE_LIMIT_PER_MIN || 10); // questions per visitor per minute
const API_VERSION = process.env.ANTHROPIC_VERSION || '2026-10-21';   // current Claude API version
const PUBLIC = path.join(__dirname, 'public');

const KB = JSON.parse(fs.readFileSync(path.join(PUBLIC, 'kb.json'), 'utf8'));
const IX = R.buildIndex(KB.chunks);

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json; charset=utf-8', '.css': 'text/css', '.png': 'image/png', '.svg': 'image/svg+xml', '.ico': 'image/x-icon' };
const SECURITY = {
  'x-content-type-options': 'nosniff',
  'referrer-policy': 'strict-origin-when-cross-origin',
  'x-frame-options': 'DENY',
  'content-security-policy': "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'"
};

function send(res, status, body, type = 'application/json; charset=utf-8', extra = {}) {
  res.writeHead(status, { 'content-type': type, ...SECURITY, ...extra });
  res.end(typeof body === 'string' || Buffer.isBuffer(body) ? body : JSON.stringify(body));
}

// --- simple in-memory rate limit (fine for one Railway instance) ---
const hits = new Map();
function limited(ip) {
  const now = Date.now(), list = (hits.get(ip) || []).filter(t => now - t < 60000);
  list.push(now); hits.set(ip, list);
  return list.length > RATE_LIMIT;
}
setInterval(() => { const now = Date.now(); for (const [ip, l] of hits) if (!l.some(t => now - t < 60000)) hits.delete(ip); }, 60000).unref();

async function ask(body) {
  const q = String(body?.q || '').trim().slice(0, 1000);
  const role = ['parent', 'teacher', 'administrator'].includes(body?.role) ? body.role : 'parent';
  const stage = body?.stage === 'clarify' ? 'clarify' : 'answer';
  const history = (Array.isArray(body?.history) ? body.history : []).slice(-3)
    .map(h => ({ q: String(h?.q || '').slice(0, 600), a: String(h?.a || '').slice(0, 1200) }));
  const clar = (Array.isArray(body?.clar) ? body.clar : []).slice(0, 3)
    .map(c => ({ q: String(c?.q || '').slice(0, 200), a: String(c?.a || '').slice(0, 100) }));
  if (!q) return [400, { error: 'empty question' }];

  const ctx = R.retrieve(IX, q + ' ' + (history.at(-1)?.q || ''), 12);
  if (!ctx.length) return [200, stage === 'clarify' ? { in_scope: false, questions: [] } : { covered: false, answer: [], next_steps: [], sources: [] }];

  const system = stage === 'clarify' ? R.CLARIFY : R.SYSTEM;
  const content = stage === 'clarify' ? R.clarifyMessage(q, role, ctx) : R.userMessage(q, role, ctx, KB, history, clar);
  const call = async (extra) => fetch('https://api.anthropic.com/v1/messages', {
    method: 'POST',
    signal: AbortSignal.timeout(90000),
    headers: { 'x-api-key': KEY, 'anthropic-version': API_VERSION, 'content-type': 'application/json' },
    body: JSON.stringify({
      model: stage === 'clarify' ? FAST_MODEL : MODEL,
      // Generous limits: newer models may reason before answering, and a cut-off reply can't be parsed.
      max_tokens: stage === 'clarify' ? 2000 : 6000,
      // No temperature/top_p/top_k: API version 2026-10-21 rejects them with a 400.
      system,
      messages: [{ role: 'user', content: content + (extra || '') }]
    })
  });

  let r = await call();
  const fail = async (r) => {
    let type = '', msg = '';
    try { const e = await r.json(); type = e?.error?.type || ''; msg = e?.error?.message || ''; } catch {}
    console.error(`Anthropic API error ${r.status} ${type}: ${msg}`);
    const detail = r.status === 401 ? 'bad_key' : r.status === 403 ? 'key_forbidden' : r.status === 404 ? 'bad_model'
      : r.status === 429 ? 'api_rate_limit' : /credit|billing|balance/i.test(msg) ? 'no_credit' : r.status === 529 ? 'api_overloaded' : 'api_error_' + r.status;
    return [r.status === 429 ? 429 : 502, { error: 'upstream', detail, message: String(msg).slice(0, 300) }];
  };
  if (!r.ok) return fail(r);

  const readText = data => (data.content || []).filter(b => b.type === 'text').map(b => b.text).join('');
  let data = await r.json(), text = readText(data);
  const tryParse = t => { try { return stage === 'clarify' ? R.parseClarify(t) : R.parse(t); } catch { return null; } };
  let out = tryParse(text);
  if (!out) {
    // One retry with a firmer format reminder.
    console.error(`Unreadable reply (stop_reason=${data.stop_reason}, blocks=${(data.content || []).map(b => b.type).join(',')}, chars=${text.length}); retrying`);
    r = await call('\n\nIMPORTANT: Reply with the JSON object only. No preamble, no markdown, no code fences.');
    if (!r.ok) return fail(r);
    data = await r.json(); text = readText(data); out = tryParse(text);
  }
  if (!out) {
    const diag = `stop_reason=${data.stop_reason}; blocks=${(data.content || []).map(b => b.type).join(',') || 'none'}; text_chars=${text.length}`;
    console.error('Unreadable reply after retry: ' + diag);
    return [502, { error: 'upstream', detail: 'unparseable', message: diag }];
  }
  if (stage === 'clarify') return [200, out];
  const ok = new Set(ctx.map(k => k.id));
  out.sources = out.sources.filter(id => ok.has(id)); // only passages that were actually sent
  return [200, out];
}

function readBody(req, max = 16384) {
  return new Promise((resolve, reject) => {
    let size = 0; const chunks = [];
    req.on('data', c => { size += c.length; if (size > max) { reject(new Error('too large')); req.destroy(); } else chunks.push(c); });
    req.on('end', () => resolve(Buffer.concat(chunks).toString('utf8')));
    req.on('error', reject);
  });
}

const server = http.createServer(async (req, res) => {
  try {
    const url = new URL(req.url, 'http://localhost');
    if (url.pathname === '/healthz') return send(res, 200, { ok: true, api_key_set: Boolean(KEY), model: MODEL, fast_model: FAST_MODEL, api_version: API_VERSION });

    if (url.pathname === '/api/ask') {
      if (req.method !== 'POST') return send(res, 405, { error: 'method' });
      // Block calls from other websites. Sec-Fetch-Site is set by the browser and survives Railway's proxy.
      if (req.headers['sec-fetch-site'] === 'cross-site') return send(res, 403, { error: 'forbidden', detail: 'cross_site' });
      const ip = String(req.headers['x-forwarded-for'] || req.socket.remoteAddress || 'anon').split(',')[0].trim();
      if (limited(ip)) return send(res, 429, { error: 'rate_limited' });
      if (!KEY) return send(res, 503, { error: 'config', detail: 'no_key' });
      let body; try { body = JSON.parse(await readBody(req)); } catch { return send(res, 400, { error: 'bad request' }); }
      let status, out;
      try { [status, out] = await ask(body); }   // questions are never logged or stored
      catch (e) { console.error('Could not reach the Claude API:', e.name, e.message); [status, out] = [502, { error: 'upstream', detail: e.name === 'TimeoutError' ? 'api_timeout' : 'api_unreachable' }]; }
      return send(res, status, out, undefined, { 'cache-control': 'no-store' });
    }

    if (req.method !== 'GET' && req.method !== 'HEAD') return send(res, 405, { error: 'method' });
    let file = path.normalize(decodeURIComponent(url.pathname)).replace(/^([/\\])+/, '');
    if (!file) file = 'index.html';
    const full = path.join(PUBLIC, file);
    if (!full.startsWith(PUBLIC + path.sep) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) return send(res, 404, 'Not found', 'text/plain');
    const ext = path.extname(full);
    send(res, 200, fs.readFileSync(full), TYPES[ext] || 'application/octet-stream', { 'cache-control': ext === '.html' ? 'no-cache' : 'public, max-age=3600' });
  } catch (e) {
    console.error(e);
    if (!res.headersSent) send(res, 500, { error: 'server' });
  }
});

if (require.main === module) {
  server.listen(PORT, () => console.log(`Indiana special education guide on port ${PORT}${KEY ? '' : ' (warning: ANTHROPIC_API_KEY not set)'}`));
}
module.exports = { server, ask };
