// Smoke test with a fake Claude API: node test/smoke.js
process.env.ANTHROPIC_API_KEY = 'test';
process.env.PORT = 0;
const realFetch = globalThis.fetch;
let sent, headers, messyOnce = false, calls = 0;
globalThis.fetch = async (url, init) => {
  if (!String(url).includes('anthropic.com')) return realFetch(url, init);
  sent = JSON.parse(init.body); headers = init.headers;
  calls++;
  if (messyOnce) { messyOnce = false; return new Response(JSON.stringify({ stop_reason: 'max_tokens', content: [{ type: 'thinking', thinking: '...' }, { type: 'text', text: '{"subject":"Cut off mid' }] })); }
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
  check('answer gets 12 passages + follow-ups', (sent.messages[0].content.match(/^\[[a-z0-9]+-\d{4}\]/gm) || []).length === 12 && sent.messages[0].content.includes('FOLLOW-UP ANSWERS'));
  messyOnce = true; calls = 0;
  const m = await (await post({ stage: 'answer', q: 'My child keeps getting sent home early', role: 'parent' })).json();
  check('cut-off reply is retried and recovers', m.answer?.[0] === 'Test answer.' && calls === 2 && sent.max_tokens === 6000);
  const o = await (await post({ stage: 'clarify', q: 'zzqx blorp', role: 'parent' })).json();
  check('no-match is out of scope', o.in_scope === false);
  const x = await realFetch(base + '/api/ask', { method: 'POST', headers: { 'sec-fetch-site': 'cross-site' }, body: '{}' });
  check('blocks other sites', x.status === 403);
  const y = await post({ stage: 'clarify', q: 'evaluation timeline', role: 'parent' });
  check('proxied same-site request allowed', y.status === 200);
  const h = await (await realFetch(base + '/healthz')).json();
  check('health reports key status', h.api_key_set === true);
  const R = globalThis.SpedRAG, KB = require('../public/kb.json'), IX = R.buildIndex(KB.chunks);
  const fed = q => R.retrieve(IX, q, 12).filter(k => KB.sources[k.src].group === 'FED');
  const at = R.retrieve(IX, 'Does the school have to provide an assistive technology device in the IEP?', 12);
  check('AT question pulls federal AT guidance', fed('Does the school have to provide an assistive technology device in the IEP?').some(k => k.src === 'AT'));
  check('AT question still leads with Article 7', at[0].src === 'A7' && at.filter(k => k.src === 'A7').length >= 5);
  check('FBA consent question pulls FBA guidance', fed('Is parental consent required before an FBA?').some(k => k.src === 'FBA'));
  check('restraint question pulls the 2025 letter', fed('Can my child be restrained or put in seclusion at school?').some(k => k.src === 'SR'));
  check('monitoring question pulls OSEP Q&A', fed('How long does the state give a district to correct noncompliance after a finding?').some(k => k.src === 'GSQA'));
  check('off-topic federal guidance stays out', fed('My child keeps getting sent home early').length === 0 && fed('How many days does the school have to complete an initial evaluation?').length <= 1);
  check('uses API version 2026-10-21', headers['anthropic-version'] === '2026-10-21');
  server.close();
});
