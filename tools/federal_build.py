"""Add U.S. Department of Education guidance to public/kb.json.

Reads the text files in sources/federal/ (made with `pdftotext -nopgbrk`),
splits each document into passages by question, myth, or section heading,
and replaces any earlier federal passages in kb.json. Safe to rerun.

    python3 tools/federal_build.py
"""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'sources', 'federal')
KB = os.path.join(ROOT, 'public', 'kb.json')

SOURCES = {
    'GSQA': {
        'name': 'U.S. Dept. of Education, State General Supervision Responsibilities under Parts B and C of IDEA (OSEP QA 23-01, July 24, 2023)',
        'short': 'OSEP general supervision Q&A (2023)',
        'note': 'Federal guidance on how states must monitor, find and correct noncompliance, make annual determinations, and enforce IDEA. Nonbinding except where it restates IDEA or its regulations.',
        'url': 'https://sites.ed.gov/idea/idea-files/guidance-on-state-general-supervision-responsibilities-under-parts-b-and-c-of-idea-july-24-2023/',
        'group': 'FED'},
    'GSDCL': {
        'name': 'U.S. Dept. of Education, Dear Colleague Letter on General Supervision (OSEP DCL 23-01, July 24, 2023)',
        'short': 'OSEP general supervision letter (2023)',
        'note': 'Cover letter for OSEP QA 23-01.',
        'url': 'https://sites.ed.gov/idea/idea-files/guidance-on-state-general-supervision-responsibilities-under-parts-b-and-c-of-idea-july-24-2023/',
        'group': 'FED'},
    'FBA': {
        'name': 'U.S. Dept. of Education (OSERS and OESE), Using Functional Behavioral Assessments to Create Supportive Learning Environments (November 2024)',
        'short': 'Federal FBA guidance (2024)',
        'note': 'Federal guidance on functional behavioral assessments and behavior plans, including when IDEA requires parental consent. Nonbinding significant guidance.',
        'url': 'https://sites.ed.gov/idea/files/Functional-Behavioral-Assessments-11-19-2024.pdf',
        'group': 'FED'},
    'AT': {
        'name': 'U.S. Dept. of Education, Myths and Facts Surrounding Assistive Technology Devices and Services (January 2024)',
        'short': 'Federal assistive technology guidance (2024)',
        'note': 'Federal guidance on IDEA assistive technology requirements under Parts B and C.',
        'url': 'https://sites.ed.gov/idea/files/Myths-and-Facts-Surrounding-Assistive-Technology-Devices-01-22-2024.pdf',
        'group': 'FED'},
    'SR': {
        'name': 'U.S. Secretary of Education Miguel Cardona, Letter on Restraint and Seclusion (January 8, 2025)',
        'short': 'Federal restraint and seclusion letter (2025)',
        'note': 'Policy letter urging states and schools to end seclusion and reduce restraint. It states the Department\'s position; it does not set legal requirements.',
        'url': 'https://sites.ed.gov/idea/files/Secretary-Cardona-Seclusion-and-Restraints-Policy-Letter-01-08-2025.pdf',
        'group': 'FED'},
}


def read(name):
    lines = open(os.path.join(SRC, name), encoding='utf-8').read().split('\n')
    keep = []
    for l in lines:
        s = l.strip()
        if not s or re.fullmatch(r'\d{1,3}|[ivx]{1,5}|•', s):
            continue
        squashed = s.replace(' ', '').upper()
        if squashed.startswith(('STATEGENERALSUPERVISIONRESPONSIBILITIESUNDERPARTSBANDCOFTHEIDEA',
                                'USINGFUNCTIONALBEHAVIORALASSESSMENTSTOCREATESUPPORTIVELEARNINGENVIRONMENTS',
                                'MYTHSANDFACTSSURROUNDINGASSISTIVETECHNOLOGYDEVICESANDSERVICES')) and len(s) < 140:
            continue
        keep.append(s)
    t = ' '.join(keep)
    t = t.replace('• ', '- ')
    # footnote markers left in the running text, such as "evaluation. 15 The"
    t = re.sub(r'(?<=[.,;:)”"]) \d{1,2}(?= [A-Z(])', '', t)
    t = re.sub(r'(?<=[a-z]) \d{1,2}(?= [A-Z][a-z])', '', t)
    return re.sub(r'\s+', ' ', t).strip()


def fuzzy(h):
    """Regex for a heading that pdftotext may print with stray spaces (small caps)."""
    return r'\s*'.join(re.escape(c) for c in h if not c.isspace())


def between(t, start, end=None, nth=1):
    ms = list(re.finditer(fuzzy(start), t, re.I))
    a = ms[nth - 1].start()
    if end is None:
        return t[a:]
    b = re.search(fuzzy(end), t[a + 1:], re.I)
    return t[a:a + 1 + b.start()] if b else t[a:]


def split_long(c, maxw=380):
    w = c['text'].split()
    if len(w) <= maxw:
        return [c]
    sents = re.split(r'(?<=[.;:])\s+(?=\(?[A-Z0-9-])', c['text'])
    out, cur = [], []
    for s in sents:
        if cur and len(' '.join(cur + [s]).split()) > maxw:
            out.append(' '.join(cur)); cur = []
        cur.append(s)
    if cur:
        out.append(' '.join(cur))
    return [dict(c, text=x, title=c['title'] + (f' (part {i + 1} of {len(out)})' if len(out) > 1 else '')) for i, x in enumerate(out)]


def chunk(src, sec, title, cite, text):
    text = text.strip(' -')
    return split_long({'src': src, 'sec': sec, 'title': title, 'cite': cite, 'text': text}) if len(text.split()) >= 12 else []


chunks = []

# --- OSEP QA 23-01: one passage per question ---
t = read('gs-qa.txt')
intro = between(t, 'The U.S. Department of Education’s (Department) Office of Special Education', 'TABLE OF CONTENTS')
chunks += chunk('GSQA', 'Introduction', 'About this guidance: what it covers and what it supersedes', 'OSEP QA 23-01', intro)
body = between(t, 'A. STATE GENERAL SUPERVISION RESPONSIBILITIES Question A-1:', nth=1)
parts = re.split(r'(?=Question [A-E]-\d+:)', body)
majors = {'A': 'State general supervision responsibilities', 'B': 'Identification and correction of noncompliance',
          'C': 'State Performance Plan / Annual Performance Report', 'D': 'State annual determinations',
          'E': 'State enforcement through determinations and other methods'}
for p in parts:
    m = re.match(r'Question ([A-E]-\d+):\s*(.*?)\s*Answer:\s*(.*)', p, re.S)
    if not m:
        continue
    qid, q, ans = m.groups()
    ans = re.sub(r'\b[A-E]\. [A-Z][A-Z ,/&()-]{10,}$', '', ans).strip()  # trailing heading of the next section
    summary = re.search(r'\bSUMMARY\b', ans)
    if summary:
        chunks += chunk('GSQA', 'Summary', 'Summary: OSEP’s expectations for state general supervision', 'OSEP QA 23-01', ans[summary.end():])
        ans = ans[:summary.start()]
    for h in ['INTEGRATED MONITORING ACTIVITIES', 'THE SPP/APR', 'DATA ON PROCESSES AND RESULTS', 'FISCAL MANAGEMENT',
              'EFFECTIVE DISPUTE RESOLUTION', 'PRIORITY AREAS', 'GENERAL REQUIREMENTS', 'IDENTIFICATION OF NONCOMPLIANCE',
              'CORRECTION OF NONCOMPLIANCE', 'LONGSTANDING NONCOMPLIANCE', 'RECORD KEEPING']:
        ans = re.sub(r'\s' + re.escape(h) + r'\s*$', '', ans)
    chunks += chunk('GSQA', majors[qid[0]], f'Question {qid}: {q.strip()}', f'OSEP QA 23-01, Q. {qid}', ans)

# --- OSEP DCL 23-01 ---
t = read('gs-dcl.txt')
chunks += chunk('GSDCL', 'Dear Colleague letter', 'Why OSEP issued updated general supervision guidance', 'OSEP DCL 23-01',
                between(t, 'Dear Colleague:', 'Sincerely'))

# --- FBA guidance: the letter, then each section ---
t = read('fba.txt')
chunks += chunk('FBA', 'Dear Colleague letter', 'Why the Department encourages wider use of FBAs (cover letter)', 'FBA Guidance (Nov. 2024), letter',
                between(t, 'Dear Colleague,', 'Sincerely'))
body = between(t, 'WHAT IS A FUNCTIONAL BEHAVIORAL ASSESSMENT (FBA)?', 'LEGAL DISCLAIMER', nth=2)
heads = ['What is a Functional Behavioral Assessment (FBA)?',
         'What are Common Characteristics of an FBA and Behavioral Support or Intervention Plans (BSP/BIPs)?',
         'How Can an FBA Be Used to Inform Instructional Strategies?',
         'What Guiding Principles Support the Effective Development and Implementation of FBAs and BSP/BIPs?',
         'How Can FBAs Support Students with Disabilities?',
         'How Can an FBA Be Used as Part of an Evaluation under the IDEA?',
         'How Can an FBA Be Incorporated into the IEP Process?',
         'What Sources of Federal Funding Can Support the Use of FBAs and BSP/BIPs?',
         'How Can Funds under the Bipartisan Safer Communities Act Support the Development and Implementation of FBA?',
         'What Are Some of the Federal Technical Assistance Resources to Support SEAs, LEAs, Schools, Early Childhood Programs, Educators, and Families in Fostering Supportive Learning Environments?']
pos = []
for h in heads:
    m = re.search(fuzzy(h), body, re.I)
    if m:
        pos.append((m.start(), m.end(), h))
pos.sort()
for i, (a, b, h) in enumerate(pos):
    end = pos[i + 1][0] if i + 1 < len(pos) else len(body)
    chunks += chunk('FBA', 'Functional behavioral assessments', h, 'FBA Guidance (Nov. 2024)', body[b:end])

# --- Assistive technology Myths and Facts ---
t = read('at.txt')
chunks += chunk('AT', 'Definitions', 'What counts as an assistive technology device and an assistive technology service', 'AT Myths & Facts (Jan. 2024), definitions',
                between(t, 'This document is designed to increase understanding', 'CONTENTS'))
body = between(t, 'I. ASSISTIVE TECHNOLOGY REQUIREMENTS UNDER PART B', nth=2)
secs = [(r'^', 'Part B requirements'), (fuzzy('II. COMMON MYTHS AND FACTS ABOUT ASSISTIVE TECHNOLOGY DEVICES AND SERVICES'), 'AT devices and services'),
        (fuzzy('III. COMMON MYTHS AND FACTS ABOUT DEPLOYING'), 'Deploying AT'), (fuzzy('IV. ASSISTIVE TECHNOLOGY REQUIREMENTS UNDER PART C'), 'Part C (infants and toddlers)'),
        (fuzzy('V. COMMON MYTHS AND FACTS ABOUT ASSISTIVE TECHNOLOGY COSTS'), 'Costs and funding')]
for p in re.split(r'(?=MYTH \d+:)', body):
    m = re.match(r'MYTH (\d+):\s*(.*?)\s*FACT:\s*(.*)', p, re.S)
    if not m:
        continue
    n, myth, rest = m.groups()
    start = body.find(p)
    sec = [name for rx, name in secs if re.search(rx, body[:start + 1], re.I)][-1]
    for rx, _ in secs[1:]:
        rest = re.split(rx, rest, flags=re.I)[0]
    chunks += chunk('AT', sec, f'Myth {n}: {myth.strip()}', f'AT Myths & Facts (Jan. 2024), Myth {n}', 'FACT: ' + rest)

# --- Restraint and seclusion letter ---
t = read('sr.txt')
chunks += chunk('SR', 'Policy letter', 'U.S. Department of Education position on restraint and seclusion in schools', 'Sec. Cardona letter (Jan. 8, 2025)',
                between(t, 'As education leaders', 'Sincerely'))

counts = {}
for c in chunks:
    counts[c['src']] = counts.get(c['src'], 0) + 1
    c['id'] = f"{c['src'].lower()}-{counts[c['src']] - 1:04d}"

kb = json.load(open(KB, encoding='utf-8'))
kb['chunks'] = [c for c in kb['chunks'] if c['src'] not in SOURCES] + [{k: c[k] for k in ['id', 'src', 'sec', 'title', 'cite', 'text']} for c in chunks]
kb['sources'] = {k: v for k, v in kb['sources'].items() if k not in SOURCES}
kb['sources'].update(SOURCES)
kb['version'] = 'Article 7 (official IAC text, Dec 2026) · Procedural Safeguards (Aug 2025) · Navigating the Course (2019) · U.S. Dept. of Education guidance (2023–2025)'
json.dump(kb, open(KB, 'w', encoding='utf-8'), ensure_ascii=False)
print(counts, 'total', len(kb['chunks']), 'max words', max(len(c['text'].split()) for c in chunks))
