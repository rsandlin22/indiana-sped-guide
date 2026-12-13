// Smoke test with a fake Claude API: node test/smoke.js
process.env.ANTHROPIC_API_KEY = 'test';
process.env.PORT = 0;
const realFetch = globalThis.fetch;
let sent, headers;
globalThis.fetch = async (url, init) => {
  if (!String(url).includes('anthropic.com')) return realFetch(url, init);
  sent = JSON.parse(init.body); headers = init.headers;
  const t = sent.system.startsWith('You screen')
    ? '{"in_scope":true,"questions":[{"q":"Does your child have an IEP?","options":["Yes","No"]}]}'
    : '{"subject":"Test","answer":["Test answer."],"next_steps":["Step"],"sources":["FAKE"],"covered":true}';
  return new Response(JSON.stringify({ content: [{ type: 'text', text: t }] }));
};
const { server } = require('../server.js');
server.listen(0, async () => {
  const base = 'http://127.0.0.1:' + server.address().port;
  const post = b => realFetch(base + '/api/ask', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(b) });
  const check = (name, ok) => { console.log((ok ? 'PASS ' : 'FAIL ') + name); if (!ok) process.exitCode = 1; };
  check('home page', (await realFetch(base + '/')).status === 200);
  check('health', (await realFetch(base + '/healthz')).status === 200);
  check('no path traversal', (await realFetch(base + '/..%2fserver.js')).status === 404);
  const c = await (await post({ stage: 'clarify', q: 'My child keeps getting sent home early', role: 'parent' })).json();
  check('clarify returns follow-ups', c.questions?.length === 1 && sent.model.includes('haiku'));
  check('no sampling params sent', !('temperature' in sent) && !('top_p' in sent) && !('top_k' in sent));
  const a = await (await post({ stage: 'answer', q: 'My child keeps getting sent home early', role: 'teacher', clar: [{ q: 'IEP?', a: 'Yes' }] })).json();
  check('answer drops unknown sources', a.answer?.[0] === 'Test answer.' && a.sources.length === 0);
  check('answer gets 12 passages + follow-ups', (sent.messages[0].content.match(/^\[(a7|ntc|nops)-/gm) || []).length === 12 && sent.messages[0].content.includes('FOLLOW-UP ANSWERS'));
  const o = await (await post({ stage: 'clarify', q: 'zzqx blorp', role: 'parent' })).json();
  check('no-match is out of scope', o.in_scope === false);
  const x = await realFetch(base + '/api/ask', { method: 'POST', headers: { 'sec-fetch-site': 'cross-site' }, body: '{}' });
  check('blocks other sites', x.status === 403);
  const y = await post({ stage: 'clarify', q: 'evaluation timeline', role: 'parent' });
  check('proxied same-site request allowed', y.status === 200);
  const h = await (await realFetch(base + '/healthz')).json();
  check('health reports key status', h.api_key_set === true);
  check('uses API version 2026-10-21', headers['anthropic-version'] === '2026-10-21');
  server.close();
});
