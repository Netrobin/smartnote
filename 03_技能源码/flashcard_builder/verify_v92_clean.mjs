#!/usr/bin/env node
/**
 * SmartNote v9.2 纯净学生前台版 Node VM 全交互验测 + 前台黑话零命中硬校验 + 红线词扫描
 */
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const HTML_PATH = process.argv[2] || path.resolve(
  __dirname,
  '../../01_功能演示/错题卡_空间向量演示版.html'
);

const html = fs.readFileSync(HTML_PATH, 'utf8');
const titleMatch = html.match(/<title>([\s\S]*?)<\/title>/i);
const pageTitle = titleMatch ? titleMatch[1] : '';
const scriptMatch = html.match(/<script>\n?([\s\S]*)<\/script>/);
if (!scriptMatch) throw new Error('Cannot find <script> in HTML');
const scriptSrc = scriptMatch[1];

/* ==================== MINIMAL GENUINE DOM ENGINE ==================== */
function parseHtmlFragment(str, ownerDoc) {
  const root = new Elem('div', ownerDoc);
  const stack = [root];
  const voidTags = new Set(['img', 'input', 'br', 'hr', 'meta', 'link', 'circle', 'line', 'rect', 'path']);
  const tokenRe = /<(\/?)([a-zA-Z0-9_-]+)([^>]*)>|([^<]+)/g;
  let m;
  while ((m = tokenRe.exec(str)) !== null) {
    if (m[4] !== undefined) {
      const txt = m[4]
        .replace(/&lt;/g, '<').replace(/&gt;/g, '>')
        .replace(/&amp;/g, '&').replace(/&quot;/g, '"').replace(/&nbsp;/g, ' ');
      stack[stack.length - 1].childNodes.push({ nodeType: 3, textContent: txt });
      continue;
    }
    const isClose = m[1] === '/';
    const tag = m[2].toLowerCase();
    const attrStr = m[3] || '';
    if (isClose) {
      for (let i = stack.length - 1; i > 0; i--) {
        if (stack[i].tagName.toLowerCase() === tag) {
          stack.length = i;
          break;
        }
      }
      continue;
    }
    const el = new Elem(tag, ownerDoc);
    const attrRe = /([a-zA-Z0-9_:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?/g;
    let am;
    while ((am = attrRe.exec(attrStr)) !== null) {
      if (am[1] === '/') continue;
      const val = am[2] ?? am[3] ?? am[4] ?? '';
      el.setAttribute(am[1], val.replace(/&quot;/g, '"').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>'));
    }
    stack[stack.length - 1].appendChild(el);
    if (!voidTags.has(tag) && !attrStr.trim().endsWith('/')) {
      stack.push(el);
    }
  }
  return root.childNodes;
}

class ClassList {
  constructor(el) { this.el = el; }
  _set() {
    const raw = this.el.attrs.class || '';
    return new Set(raw.split(/\s+/).filter(Boolean));
  }
  _save(s) { this.el.attrs.class = Array.from(s).join(' '); }
  add(...cs) { const s = this._set(); cs.forEach(c => s.add(c)); this._save(s); }
  remove(...cs) { const s = this._set(); cs.forEach(c => s.delete(c)); this._save(s); }
  contains(c) { return this._set().has(c); }
  toggle(c, force) {
    const s = this._set();
    const has = s.has(c);
    const next = force === undefined ? !has : Boolean(force);
    if (next) s.add(c); else s.delete(c);
    this._save(s);
    return next;
  }
}

class Elem {
  constructor(tag, doc) {
    this.nodeType = 1;
    this.tagName = tag.toUpperCase();
    this.ownerDocument = doc;
    this.attrs = {};
    this.childNodes = [];
    this.parentNode = null;
    this.classList = new ClassList(this);
    this.onclick = null;
    this.onchange = null;
    this.onkeydown = null;
    this.listeners = {};
    this.scrollTop = 0;
    this.scrollHeight = 0;
    this._value = '';
  }
  get id() { return this.attrs.id || ''; }
  set id(v) { this.attrs.id = String(v); }
  get className() { return this.attrs.class || ''; }
  set className(v) { this.attrs.class = String(v); }
  get value() { return this._value; }
  set value(v) { this._value = String(v); }
  get children() { return this.childNodes.filter(n => n.nodeType === 1); }
  get textContent() {
    return this.childNodes.map(n => n.textContent || '').join('');
  }
  set textContent(v) {
    this.childNodes = [{ nodeType: 3, textContent: String(v == null ? '' : v) }];
  }
  set innerHTML(s) {
    this.childNodes = [];
    const nodes = parseHtmlFragment(String(s || ''), this.ownerDocument);
    nodes.forEach(n => {
      n.parentNode = this;
      this.childNodes.push(n);
    });
  }
  get innerHTML() { return this.textContent; }
  setAttribute(k, v) {
    this.attrs[k] = String(v);
    if (k === 'value') this._value = String(v);
  }
  removeAttribute(k) {
    delete this.attrs[k];
  }
  getAttribute(k) { return this.attrs[k] !== undefined ? this.attrs[k] : null; }
  hasAttribute(k) { return this.attrs[k] !== undefined; }
  appendChild(n) {
    if (n.parentNode) {
      const idx = n.parentNode.childNodes.indexOf(n);
      if (idx >= 0) n.parentNode.childNodes.splice(idx, 1);
    }
    n.parentNode = this;
    this.childNodes.push(n);
    return n;
  }
  insertBefore(n, ref) {
    if (n.parentNode) {
      const idx = n.parentNode.childNodes.indexOf(n);
      if (idx >= 0) n.parentNode.childNodes.splice(idx, 1);
    }
    n.parentNode = this;
    const rIdx = this.childNodes.indexOf(ref);
    if (rIdx < 0) this.childNodes.push(n);
    else this.childNodes.splice(rIdx, 0, n);
    return n;
  }
  addEventListener(ev, fn) {
    if (!this.listeners[ev]) this.listeners[ev] = [];
    this.listeners[ev].push(fn);
  }
  click() {
    if (typeof this.onclick === 'function') this.onclick({ target: this });
    (this.listeners.click || []).forEach(fn => fn({ target: this }));
    const summaryEl = this.closest('summary');
    if (summaryEl && summaryEl.parentNode && summaryEl.parentNode.tagName === 'DETAILS') {
      const det = summaryEl.parentNode;
      if (det.hasAttribute('open')) det.removeAttribute('open');
      else det.setAttribute('open', '');
      (det.listeners.toggle || []).forEach(fn => fn({ target: det }));
    }
  }
  matches(sel) {
    sel = sel.trim();
    if (sel.startsWith('#')) return this.id === sel.slice(1);
    if (sel.startsWith('.')) return this.classList.contains(sel.slice(1));
    const attrM = sel.match(/^\[([a-zA-Z0-9_-]+)(?:="([^"]*)")?\]$/);
    if (attrM) {
      const has = this.attrs[attrM[1]] !== undefined;
      return attrM[2] !== undefined ? this.attrs[attrM[1]] === attrM[2] : has;
    }
    return this.tagName.toLowerCase() === sel.toLowerCase();
  }
  closest(sel) {
    let cur = this;
    while (cur && cur.nodeType === 1) {
      if (cur.matches(sel)) return cur;
      cur = cur.parentNode;
    }
    return null;
  }
  querySelectorAll(selector) {
    const parts = selector.trim().split(/\s+/);
    const results = [];
    function walk(node, scopeMatched) {
      for (const ch of node.children) {
        if (parts.length === 1) {
          if (ch.matches(parts[0])) results.push(ch);
          walk(ch, false);
        } else if (parts.length === 2) {
          if (scopeMatched && ch.matches(parts[1])) results.push(ch);
          walk(ch, scopeMatched || ch.matches(parts[0]));
        }
      }
    }
    walk(this, parts.length === 2 && this.matches(parts[0]));
    return results;
  }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
}

class Doc {
  constructor() {
    this.body = new Elem('body', this);
    this.listeners = {};
    this.activeElement = null;
  }
  createElement(tag) { return new Elem(tag, this); }
  getElementById(id) { return this.body.querySelector('#' + id); }
  querySelectorAll(sel) { return this.body.querySelectorAll(sel); }
  querySelector(sel) { return this.body.querySelector(sel); }
  addEventListener(ev, fn) {
    if (!this.listeners[ev]) this.listeners[ev] = [];
    this.listeners[ev].push(fn);
  }
}

const doc = new Doc();
const bodyMatch = html.match(/<body>([\s\S]*?)<script>/);
if (!bodyMatch) throw new Error('Cannot extract body HTML');
doc.body.innerHTML = bodyMatch[1];

const storageMap = new Map();
const localStorageMock = {
  getItem: k => storageMap.has(k) ? storageMap.get(k) : null,
  setItem: (k, v) => storageMap.set(k, String(v)),
  removeItem: k => storageMap.delete(k),
};

const sandbox = {
  document: doc,
  window: { localStorage: localStorageMock, confirm: () => true },
  console,
  setTimeout,
  clearTimeout,
  fetch: async () => ({ ok: true, json: async () => ({ choices: [{ message: { content: 'mock-online-ok' } }] }) }),
};
sandbox.window.document = doc;
vm.createContext(sandbox);
vm.runInContext(scriptSrc, sandbox);

function assert(cond, msg) {
  if (!cond) throw new Error('ASSERT FAILED: ' + msg);
}

/* ==================== HARD STUDENT-VISIBLE DOM JARGON BLACKLIST ==================== */
const STRICT_JARGON = [
  { name: '波利亚', re: /波利亚/g },
  { name: '七星', re: /七星/g },
  { name: '微摩擦', re: /微摩擦/g },
  { name: 'Phase 2', re: /Phase\s*2/gi },
  { name: 'Fading', re: /Fading/gi },
  { name: '渐隐', re: /渐隐/g },
  { name: '脚手架', re: /脚手架/g },
  { name: '支架', re: /支架/g },
  { name: '组块', re: /组块/g },
  { name: '全消费', re: /全消费/g },
  { name: 'schema_version', re: /schema_version/gi },
  { name: 'v9.0', re: /v9\.0/gi },
  { name: 'v9.1', re: /v9\.1/gi },
  { name: 'v9.2', re: /v9\.2/gi },
  { name: 'critique_probe', re: /critique_probe/gi },
  { name: 'polya', re: /polya/gi },
  { name: '五态', re: /五态/g },
  { name: '闭环', re: /闭环/g },
  { name: '采分锚点', re: /采分锚点/g },
  { name: '错解判读', re: /错解判读/g },
  { name: '离线精编', re: /离线精编/g },
  { name: '在线大模型', re: /在线大模型/g },
  { name: 'S2(阶段)', re: /(?:^|[^A-Za-z0-9])S2(?:[^0-9A-Za-z]|$)/g },
  { name: 'S3(阶段)', re: /(?:^|[^A-Za-z0-9])S3(?:[^0-9A-Za-z]|$)/g },
  { name: 'S4(阶段)', re: /(?:^|[^A-Za-z0-9])S4(?:[^0-9A-Za-z]|$)/g },
];

// Card 24 is legitimately numbered "S1" (Strategy card 1: S1 · 几何法二面角：共同的第一步 / S1 几何二面角共步).
// Any OTHER S1 anywhere in visible DOM is strictly forbidden!
const ALLOW_S1_CARD_CODE_RE = /S1(?=\s*·\s*几何法二面角|\s+几何二面角共步)/g;
const FORBIDDEN_S1_RE = /(?:^|[^A-Za-z0-9])S1(?:[^0-9A-Za-z]|$)/g;

const jargonAudit = {
  snapshotsChecked: 0,
  totalHits: 0,
  allowedS1CardCodeSeen: 0,
  perTermHits: Object.fromEntries([...STRICT_JARGON.map(j => [j.name, 0]), ['S1(阶段)', 0]]),
};

function collectVisibleAttrsAndText(node, chunks) {
  if (node.nodeType === 3) {
    if (node.textContent) chunks.push(node.textContent);
    return;
  }
  if (node.attrs) {
    for (const k of ['placeholder', 'title']) {
      if (node.attrs[k]) chunks.push(node.attrs[k]);
    }
  }
  for (const ch of node.childNodes || []) {
    collectVisibleAttrsAndText(ch, chunks);
  }
}

function checkTextZeroJargon(label, rawText) {
  jargonAudit.snapshotsChecked++;
  const hits = [];
  for (const item of STRICT_JARGON) {
    const m = rawText.match(item.re);
    if (m && m.length) {
      jargonAudit.perTermHits[item.name] += m.length;
      jargonAudit.totalHits += m.length;
      hits.push(`${item.name}(${m.length})`);
    }
  }
  const allowedM = rawText.match(ALLOW_S1_CARD_CODE_RE);
  if (allowedM) jargonAudit.allowedS1CardCodeSeen += allowedM.length;
  const withoutCardCodeS1 = rawText.replace(ALLOW_S1_CARD_CODE_RE, '__CARD_CODE__');
  const badS1 = withoutCardCodeS1.match(FORBIDDEN_S1_RE);
  if (badS1 && badS1.length) {
    jargonAudit.perTermHits['S1(阶段)'] += badS1.length;
    jargonAudit.totalHits += badS1.length;
    hits.push(`S1(阶段:${badS1.length})`);
  }
  assert(hits.length === 0, `[${label}] Visible UI contains forbidden jargon: ${hits.join(', ')}`);
}

function checkCleanDom(label) {
  const txt = doc.body.textContent;
  const rawStar = txt.match(/\*\*[^*]+\*\*/);
  const rawTick = txt.match(/`[^`]+`/);
  assert(!rawStar, `[${label}] DOM contains raw ** markdown: ${rawStar && rawStar[0]}`);
  assert(!rawTick, `[${label}] DOM contains raw backtick markdown: ${rawTick && rawTick[0]}`);

  const chunks = [pageTitle];
  collectVisibleAttrsAndText(doc.body, chunks);
  checkTextZeroJargon(label, chunks.join('\n'));
}

const DATA = sandbox.DATA;
assert(DATA.length === 35, `Expected 35 cards, got ${DATA.length}`);

/* ==================== 1. WELCOME PAGE CHECK ==================== */
const stageTextHome = doc.getElementById('stageInner').textContent;
assert(stageTextHome.includes('高二数学 · 空间向量与立体几何'), 'Home missing clean title');
assert(stageTextHome.includes('人教 B 版选必一 · 第一章（35 题）'), 'Home missing clean subtitle');
assert(doc.getElementById('btnStartStudy'), 'Home missing CTA button');
assert(doc.getElementById('stageInner').querySelectorAll('.home-tip-row').length <= 3, 'Home should have at most 3 tips');
checkCleanDom('Home initial');

// Home warm-up option + self_explain
const homeOpts = doc.getElementById('tutorSide').querySelectorAll('[data-goidx]');
assert(homeOpts.length === 3, 'Home guide should have 3 options');
homeOpts[0].click();
const homeSe = doc.getElementById('selfExplainBox');
assert(homeSe, 'Home self_explain should appear on correct pick');
homeSe.querySelectorAll('[data-seidx]')[0].click();
assert(doc.getElementById('seReply').textContent.includes('理由准确'), 'Home self_explain reply failed');
// Home chips + offline reply check
doc.getElementById('dynamicAiChips').querySelectorAll('.ai-chip')[2].click();
checkCleanDom('Home after warm-up & chip');

/* ==================== 2. MICRO-FRICTION 2 & 4 + SOFT SYNC CHECK ==================== */
const q1Idx = DATA.findIndex(c => c.id.includes('Q1 '));
const q11Idx = DATA.findIndex(c => c.id.includes('Q11'));
const q12Idx = DATA.findIndex(c => c.id.includes('Q12'));
const q17Idx = DATA.findIndex(c => c.id.includes('Q17'));
const s1Idx = DATA.findIndex(c => c.id.includes('S1 · 几何法求二面角'));
const q20Idx = DATA.findIndex(c => c.id.includes('Q20(Ⅱ)'));
const p2Idx = DATA.findIndex(c => c.id.includes('P2 · 建系原点'));
const t2Idx = DATA.findIndex(c => c.id.includes('T2 · 向量法求二面角'));
const q10aIdx = DATA.findIndex(c => c.id.includes('题 10-甲'));
const q91Idx = DATA.findIndex(c => c.id.includes('题 9(1)'));
const p1Idx = DATA.findIndex(c => c.id.includes('P1 · 空间角三选一'));
const t1Idx = DATA.findIndex(c => c.id.includes('T1 · 空间角三选一'));
assert(
  [q1Idx, q11Idx, q12Idx, q17Idx, s1Idx, q20Idx, p2Idx, t2Idx, q10aIdx, q91Idx, p1Idx, t1Idx].every(i => i >= 0),
  'Missing expected representative cards'
);

// Explicit Q1 vs Q20(II) clean single-card checks (no spoiler, no false image hint, adaptive chip)
sandbox.openCard(q1Idx);
assert(doc.getElementById('stemKicker').textContent === '原题', 'Q1 (no img) stemKicker should be plain 原题');
assert(!doc.getElementById('stageInner').textContent.includes('点击图片可放大'), 'Q1 must not mention 点击图片可放大');
assert(!doc.getElementById('polyaPreCard').hasAttribute('open'), 'Q1 polyaPreCard must start collapsed');
assert(doc.getElementById('polyaPreCard').querySelector('summary').textContent.includes('审题卡住了？展开审题与起手提示'), 'Q1 collapsed summary copy mismatch');
assert(doc.getElementById('kpPrimaryTag') && doc.getElementById('kpRelPanel').hasAttribute('hidden'), 'Q1 related KP tags must start hidden');
const q1Chips = doc.getElementById('dynamicAiChips').querySelectorAll('.ai-chip').map(ch => ch.textContent);
assert(q1Chips[2] === '哪一步容易弄反符号？', `Q1 3rd chip should be 哪一步容易弄反符号？, got ${q1Chips[2]}`);

// Test Q20(II) manual unlock -> btnRevealAll -> Micro-friction 4 scoring gate -> manual compare button
sandbox.openCard(q20Idx);
assert(doc.getElementById('stemKicker').textContent === '原题（点击图片可放大）', 'Q20(II) (with img) should keep 点击图片可放大');
assert(!doc.getElementById('polyaPreCard').hasAttribute('open'), 'Q20(II) polyaPreCard must start collapsed');
const q20Chips = doc.getElementById('dynamicAiChips').querySelectorAll('.ai-chip').map(ch => ch.textContent);
assert(q20Chips[2] === '为什么这样建系或添辅助线？', `Q20(II) 3rd chip should be 为什么这样建系或添辅助线？, got ${q20Chips[2]}`);
assert(doc.getElementById('revealGateBox'), 'Q20(II) should start gated');
assert(doc.getElementById('revealGateBox').textContent.includes('先在右侧理一理思路，答完第 1 步这里会自动打开'), 'Gate guidance text mismatch');
assert(doc.getElementById('btnManualUnlockGate').textContent.includes('直接看推导'), 'Manual unlock button copy mismatch');
const promptGated = sandbox.buildTutorPrompt(DATA[q20Idx]);
assert(promptGated.includes('frictionGateOpen=false'), 'buildTutorPrompt should report frictionGateOpen=false when gated');

doc.getElementById('btnManualUnlockGate').click();
assert(!doc.getElementById('revealGateBox'), 'Manual unlock should open reveal gate');
assert(sandbox.STATE.cards[DATA[q20Idx].id].n === 1, 'Manual unlock should reveal Step 1');
assert(sandbox.STATE.cards[DATA[q20Idx].id].polyaStage === 'S2', 'Soft sync should advance Q20(II) to S2');
checkCleanDom('Q20(II) after manual unlock');

doc.getElementById('btnRevealAll').click();
assert(doc.getElementById('polyaS4Gate'), 'Q20(II) should gate polyaS4 before skeleton compare');
assert(doc.getElementById('scoringGateBox'), 'Q20(II) should gate scoringAnchor before skeleton compare');
assert(!doc.getElementById('scoringAnchorCard'), 'scoringAnchorCard should not be expanded before compare click');
const cmpBtn = doc.getElementById('btnCompareScoring');
assert(cmpBtn && cmpBtn.textContent.includes('展开得分要点与换法检验'), 'Missing compare scoring button');
checkCleanDom('Q20(II) scoring gated');

cmpBtn.click();
assert(doc.getElementById('polyaS4Card'), 'polyaS4Card should open after clicking compare button');
assert(doc.getElementById('scoringAnchorCard'), 'scoringAnchorCard should open after clicking compare button');
checkCleanDom('Q20(II) after scoring compare');

/* ==================== 3. CROSS-CARD STREAK AUTO-COLLAPSE TEST (3 CHAINS) ==================== */
sandbox.resetProgress();

function passS1S2Cleanly(cardIdx) {
  const c = DATA[cardIdx];
  sandbox.openCard(cardIdx);
  const steps = c.polya_steps;
  for (let s = 0; s < steps.length; s++) {
    const st = steps[s];
    if (st.stage !== 'S1' && st.stage !== 'S2') break;
    const okIdx = st.options.findIndex(o => o.ok);
    doc.getElementById('tutorSide').querySelectorAll('[data-goidx]')[okIdx].click();
    if (s < steps.length - 1 && (steps[s + 1].stage === 'S1' || steps[s + 1].stage === 'S2')) {
      doc.getElementById('btnPolyaNextStep').click();
    }
  }
}

// Chain A: block[0] = '几何法求二面角' -> Q11 (1st), Q17 (2nd), S1 (3rd -> Fading!)
passS1S2Cleanly(q11Idx);
assert(sandbox.STATE.blockStreak['几何法求二面角'] === 1, 'Q11 should set blockStreak=1');
assert(!sandbox.isFadingActive(DATA[q17Idx]), '2nd card Q17 should not fade yet');

passS1S2Cleanly(q17Idx);
assert(sandbox.STATE.blockStreak['几何法求二面角'] === 2, 'Q17 should set blockStreak=2');
assert(!sandbox.isFadingActive(DATA[q17Idx]), 'Q17 itself (rank 2) should remain non-faded');

sandbox.openCard(s1Idx);
assert(sandbox.isFadingActive(DATA[s1Idx]) === true, '3rd card S1 should trigger Fading');
assert(sandbox.STATE.cards[DATA[s1Idx].id].fadingActive === true, 'STATE should persist fadingActive=true');
const preS1 = doc.getElementById('polyaPreCard');
assert(preS1 && !preS1.hasAttribute('open'), 'Fading mode should auto-collapse polyaPreCard');
assert(preS1.classList.contains('fading-mode'), 'Fading mode should add .fading-mode class');
const fadeBadge = doc.getElementById('fadingBadge');
assert(fadeBadge && fadeBadge.textContent.includes('这类题你已连续做顺 2 道，审题提示已收起（点此查看）'), 'Fading badge copy mismatch');
const promptFading = sandbox.buildTutorPrompt(DATA[s1Idx]);
assert(promptFading.includes('fadingActive=true'), 'buildTutorPrompt should inject fadingActive=true');
checkCleanDom('S1 in auto-collapse mode');

// Chain B: block[0] = '向量法求二面角（判锐钝）' -> Q20(II) (1st), P2 (2nd), T2 (3rd -> Fading!)
passS1S2Cleanly(q20Idx);
assert(sandbox.STATE.blockStreak['向量法求二面角（判锐钝）'] === 1, 'Q20(II) should set blockStreak=1');
passS1S2Cleanly(p2Idx);
assert(sandbox.STATE.blockStreak['向量法求二面角（判锐钝）'] === 2, 'P2 should set blockStreak=2');
sandbox.openCard(t2Idx);
assert(sandbox.isFadingActive(DATA[t2Idx]) === true, '3rd card T2 should trigger Fading');
assert(!doc.getElementById('polyaPreCard').hasAttribute('open'), 'T2 polyaPreCard should auto-collapse');
checkCleanDom('T2 in auto-collapse mode');

// Chain C: block[0] = '向量法求异面直线角（用 cos）' -> 题 9(1) (1st), P1 (2nd), T1 (3rd -> Fading!)
passS1S2Cleanly(q91Idx);
assert(sandbox.STATE.blockStreak['向量法求异面直线角（用 cos）'] === 1, '题 9(1) should set blockStreak=1');
passS1S2Cleanly(p1Idx);
assert(sandbox.STATE.blockStreak['向量法求异面直线角（用 cos）'] === 2, 'P1 should set blockStreak=2');
sandbox.openCard(t1Idx);
assert(sandbox.isFadingActive(DATA[t1Idx]) === true, '3rd card T1 should trigger Fading');
assert(!doc.getElementById('polyaPreCard').hasAttribute('open'), 'T1 polyaPreCard should auto-collapse');
const promptT1Fading = sandbox.buildTutorPrompt(DATA[t1Idx]);
assert(promptT1Fading.includes('fadingActive=true') && promptT1Fading.includes('critique_probe 上下文'), 'T1 prompt missing fadingActive/critique_probe');
checkCleanDom('T1 in auto-collapse mode');

// Negative Fading Check: fallbackLevel > 0 MUST NOT increment blockStreak
sandbox.resetProgress();
sandbox.openCard(q11Idx);
const q11Wrong = DATA[q11Idx].polya_steps[0].options.findIndex(o => !o.ok);
doc.getElementById('tutorSide').querySelectorAll('[data-goidx]')[q11Wrong].click();
doc.getElementById('tutorSide').querySelectorAll('[data-goidx]')[q11Wrong].click();
const q11Ok0 = DATA[q11Idx].polya_steps[0].options.findIndex(o => o.ok);
doc.getElementById('tutorSide').querySelectorAll('[data-goidx]')[q11Ok0].click();
doc.getElementById('btnPolyaNextStep').click();
const q11Ok1 = DATA[q11Idx].polya_steps[1].options.findIndex(o => o.ok);
doc.getElementById('tutorSide').querySelectorAll('[data-goidx]')[q11Ok1].click();
assert(!sandbox.STATE.blockStreak['几何法求二面角'], 'Card with fallbackLevel>0 must NOT increment blockStreak');

/* ==================== 4. CRITIQUE PROBE INTERACTION TEST (5 REPRESENTATIVE CARDS) ==================== */
sandbox.resetProgress();
let critiqueTested = 0;
for (const idx of [q11Idx, q12Idx, q20Idx, q10aIdx, t1Idx]) {
  const c = DATA[idx];
  assert(c.critique_probe, `[${c.id}] Missing critique_probe`);
  sandbox.openCard(idx);
  const cpEl = doc.getElementById('critiqueProbeCard');
  assert(cpEl, `[${c.id}] Missing #critiqueProbeCard`);
  assert(!cpEl.hasAttribute('open'), `[${c.id}] critiqueProbeCard should be collapsed by default`);
  assert(cpEl.textContent.includes('帮同学找找错在哪'), `[${c.id}] critiqueProbeCard title should be student-friendly`);
  assert(cpEl.textContent.includes('典型失误片段'), `[${c.id}] critiqueProbeCard snippet should say 典型失误片段`);
  const wrongCpIdx = c.critique_probe.options.findIndex(o => !o.ok);
  const rightCpIdx = c.critique_probe.options.findIndex(o => o.ok);
  cpEl.querySelectorAll('[data-critique-idx]')[wrongCpIdx].click();
  assert(doc.getElementById('critiqueReply').textContent.includes('再核对边界'), `[${c.id}] Wrong critique option reply failed`);
  doc.getElementById('critiqueProbeCard').querySelectorAll('[data-critique-idx]')[rightCpIdx].click();
  assert(doc.getElementById('critiqueReply').textContent.includes('判读精准'), `[${c.id}] Right critique option reply failed`);
  assert(doc.getElementById('critiqueProbeCard').textContent.includes('已找准 ✓'), `[${c.id}] Missing passed pill on critique_probe`);
  checkCleanDom(`${c.id} critique_probe`);
  critiqueTested++;
}
assert(critiqueTested === 5, `Expected 5 critique_probe cards tested, got ${critiqueTested}`);

/* ==================== 5. ALL 35 CARDS FULL INTERACTIVE SWEEP + FULL DOM JARGON CHECK ==================== */
sandbox.resetProgress();
let totalGatedTested = 0;
let totalStepsWalked = 0;
let totalSeChecked = 0;
let totalL123Tested = 0;
let totalChipsTested = 0;
let totalScoringAutoOrBtn = 0;

let totalPreCollapsedTested = 0;
let totalKpCollapsedTested = 0;
let totalKickerVerified = 0;
const ALLOWED_S1S2_THIRD_CHIPS = new Set([
  '为什么这样建系或添辅助线？',
  '哪一步容易弄反符号？',
  '能换一种办法检查吗？',
]);

for (let i = 0; i < DATA.length; i++) {
  const c = DATA[i];
  sandbox.openCard(i);

  assert(c.thinking_scaffold.schema_version === '9.2', `[${c.id}] schema_version != 9.2`);
  assert(c.thinking_scaffold.discipline_key === 'math', `[${c.id}] discipline_key != math`);
  assert(c.thinking_scaffold.friction_flags.gate_solution_until_s2 === true, `[${c.id}] gate_solution_until_s2 != true`);

  // Verify stemKicker image-awareness
  const hasImg = /<img\b/i.test(c.front || '');
  const kickerTxt = doc.getElementById('stemKicker').textContent;
  if ((c.mode || 'solve') === 'solve') {
    if (hasImg) assert(kickerTxt === '原题（点击图片可放大）', `[${c.id}] solve card with img should show 点击图片可放大`);
    else assert(kickerTxt === '原题', `[${c.id}] solve card without img should show plain 原题, got ${kickerTxt}`);
  } else {
    assert(kickerTxt === '代表题对比与核心问题', `[${c.id}] non-solve card kicker mismatch`);
  }
  totalKickerVerified++;

  // Verify topbar single primary KP tag + collapsible related KP panel
  const kpPrimary = doc.getElementById('kpPrimaryTag');
  const kpToggleBtn = doc.getElementById('btnToggleRelKp');
  const kpRelPanel = doc.getElementById('kpRelPanel');
  assert(kpPrimary && kpPrimary.textContent.includes('知识点 '), `[${c.id}] Missing primary KP tag`);
  assert(kpToggleBtn && kpToggleBtn.textContent.includes('关联知识点'), `[${c.id}] Missing 关联知识点 toggle button`);
  assert(kpRelPanel && kpRelPanel.hasAttribute('hidden'), `[${c.id}] Related KP panel must be hidden by default`);
  kpToggleBtn.click();
  assert(!kpRelPanel.hasAttribute('hidden'), `[${c.id}] Clicking 关联知识点 should expand related tags`);
  assert(kpRelPanel.querySelectorAll('.tag').length >= 1, `[${c.id}] Expanded related KP panel should contain tags`);
  kpToggleBtn.click();
  assert(kpRelPanel.hasAttribute('hidden'), `[${c.id}] Clicking again should collapse related KP panel`);
  totalKpCollapsedTested++;

  // Verify Pre-reveal Card ALWAYS starts collapsed (zero spoiler) and expands on manual click
  const pre = doc.getElementById('polyaPreCard');
  assert(pre, `[${c.id}] Missing polyaPreCard`);
  assert(!pre.hasAttribute('open'), `[${c.id}] polyaPreCard MUST start collapsed by default`);
  const preSummary = pre.querySelector('summary');
  assert(preSummary && (preSummary.textContent.includes('审题卡住了？展开审题与起手提示') || preSummary.textContent.includes('审题提示已收起（点此查看）')),
    `[${c.id}] polyaPreCard collapsed summary copy mismatch`);
  assert(doc.getElementById('polyaPreToggleLbl').textContent.includes('展开'), `[${c.id}] Toggle label should say 展开 when collapsed`);
  preSummary.click();
  assert(pre.hasAttribute('open'), `[${c.id}] Manual click on summary should expand polyaPreCard`);
  assert(doc.getElementById('polyaPreToggleLbl').textContent.includes('收起'), `[${c.id}] Toggle label should say 收起 when expanded`);
  preSummary.click();
  assert(!pre.hasAttribute('open'), `[${c.id}] Second click on summary should collapse polyaPreCard`);
  totalPreCollapsedTested++;

  // Verify Micro-friction 2: default gated -> manual unlock -> reset re-gates
  assert(doc.getElementById('revealGateBox'), `[${c.id}] Should start gated`);
  assert(doc.getElementById('btnManualUnlockGate'), `[${c.id}] Missing manual unlock fallback`);
  doc.getElementById('btnManualUnlockGate').click();
  assert(!doc.getElementById('revealGateBox') && sandbox.STATE.cards[c.id].n >= 1, `[${c.id}] Manual unlock failed`);
  doc.getElementById('btnRevealReset').click();
  assert(doc.getElementById('revealGateBox'), `[${c.id}] Reset should restore micro-friction gate`);
  totalGatedTested++;

  const preTxt = doc.getElementById('polyaPreCard').textContent;
  assert(
    preTxt.includes('求什么') && preTxt.includes('C1') && preTxt.includes('隐含条件')
    && preTxt.includes('图上关键点') && preTxt.includes('倒推思路') && preTxt.includes('关键辅助'),
    `[${c.id}] polyaPreCard missing required sections`
  );
  checkCleanDom(`${c.id} gated pre-reveal`);

  // Walk every step on right sidebar
  const expectedSteps = c.polya_steps.length;
  const dots = doc.getElementById('polyaDotsBar').querySelectorAll('[data-stage-dot]');
  assert(dots.length === expectedSteps, `[${c.id}] Stage dots count mismatch`);

  for (let s = 0; s < expectedSteps; s++) {
    const step = c.polya_steps[s];
    const chips = doc.getElementById('dynamicAiChips').querySelectorAll('.ai-chip');
    const chipTexts = chips.map(ch => ch.textContent);
    assert(!chipTexts.includes('为什么引入这个辅助元素？'), `[${c.id}] Stiff chip 为什么引入这个辅助元素？ must be removed`);
    if (step.stage === 'S1' || step.stage === 'S2') {
      assert(chipTexts[0] === '卡住了，给一点提示' && chipTexts[1] === '哪个条件还没用上？' && ALLOWED_S1S2_THIRD_CHIPS.has(chipTexts[2]),
        `[${c.id}] Wrong S1/S2 chips: ${chipTexts.join(',')}`);
    } else {
      assert(chipTexts[0] === '核对这一步依据' && chipTexts[1] === '怎么 10 秒换法自检？' && chipTexts[2] === '有第二种解法或变式吗？',
        `[${c.id}] Wrong S3/S4 chips: ${chipTexts.join(',')}`);
    }

    // On first step of each card, test L1 -> L2 -> L3 stuck fallback routing + DOM jargon check
    if (s === 0) {
      const wrongIdx = step.options.findIndex(o => !o.ok);
      assert(wrongIdx >= 0, `[${c.id}] No wrong option on step 0`);
      doc.getElementById('tutorSide').querySelectorAll('[data-goidx]')[wrongIdx].click();
      doc.getElementById('tutorSide').querySelectorAll('[data-goidx]')[wrongIdx].click();
      let sb = doc.getElementById('stuckRouteBox');
      assert(sb && sb.textContent.includes('提示 1 / 3'), `[${c.id}] 2 wrong picks should auto-trigger L1`);
      checkCleanDom(`${c.id} stuck L1`);
      doc.getElementById('btnEscalateFallback').click();
      sb = doc.getElementById('stuckRouteBox');
      assert(sb && sb.textContent.includes('提示 2 / 3'), `[${c.id}] Escalate should reach L2`);
      checkCleanDom(`${c.id} stuck L2`);
      doc.getElementById('btnEscalateFallback').click();
      sb = doc.getElementById('stuckRouteBox');
      assert(sb && sb.textContent.includes('提示 3 / 3') && sb.textContent.includes('不直接给答案'), `[${c.id}] Escalate should reach L3`);
      checkCleanDom(`${c.id} stuck L3`);
      totalL123Tested++;
    }

    // Pick right option -> verify step 0 auto-unlocks derivation gate
    const okIdx = step.options.findIndex(o => o.ok);
    doc.getElementById('tutorSide').querySelectorAll('[data-goidx]')[okIdx].click();
    assert(doc.getElementById('tutorGuideReply').textContent.includes('高斯老师'), `[${c.id}] Missing reply on step ${s}`);
    if (s === 0) {
      assert(!doc.getElementById('revealGateBox'), `[${c.id}] Answering step 0 right should auto-unlock derivation gate`);
      assert(sandbox.STATE.cards[c.id].gateUnlocked === true && sandbox.STATE.cards[c.id].n >= 1,
        `[${c.id}] Auto-unlock should reveal Step 1`);
    }

    if (step.self_explain) {
      const seBox = doc.getElementById('selfExplainBox');
      assert(seBox, `[${c.id}] Missing selfExplainBox on step ${s}`);
      seBox.querySelectorAll('[data-seidx]')[step.self_explain.answer].click();
      assert(doc.getElementById('seReply').textContent.includes('理由准确'), `[${c.id}] self_explain reply failed`);
      totalSeChecked++;
    }

    // Click dynamic chips (2nd & 3rd) and check reply DOM cleanliness
    doc.getElementById('dynamicAiChips').querySelectorAll('.ai-chip')[1].click();
    doc.getElementById('dynamicAiChips').querySelectorAll('.ai-chip')[2].click();
    checkCleanDom(`${c.id} step ${s} after chips`);
    totalChipsTested += 2;

    totalStepsWalked++;
    if (s < expectedSteps - 1) {
      const nextBtn = doc.getElementById('btnPolyaNextStep');
      assert(nextBtn, `[${c.id}] Missing btnPolyaNextStep on step ${s}`);
      nextBtn.click();
    } else {
      assert(doc.getElementById('polyaDoneBadge'), `[${c.id}] Missing polyaDoneBadge on final step`);
    }
  }

  // Test center full reveal: pick cards show scoring compare button; others S4 auto-unlocked
  doc.getElementById('btnRevealAll').click();
  const hasS4 = c.polya_steps.some(st => st.stage === 'S4');
  if (!hasS4) {
    assert(doc.getElementById('btnCompareScoring'), `[${c.id}] Pick card should show scoring compare button`);
    doc.getElementById('btnCompareScoring').click();
  }
  assert(doc.getElementById('polyaS4Card'), `[${c.id}] Missing polyaS4Card`);
  assert(doc.getElementById('scoringAnchorCard'), `[${c.id}] Missing scoringAnchorCard`);
  assert(doc.getElementById('stageInner').querySelectorAll('.seg-s3-box').length >= 1, `[${c.id}] Missing step_checks box`);
  totalScoringAutoOrBtn++;
  checkCleanDom(`${c.id} full reveal`);
}

/* ==================== 6. ONLINE TOGGLE, SETTINGS SAVE & PROMPT v9.2 GUARDRAILS ==================== */
sandbox.openCard(q20Idx);
doc.getElementById('btnToggleAiCfg').click();
doc.getElementById('aiBase').value = 'https://api.example.test/v1/';
doc.getElementById('aiModel').value = 'deepseek-chat';
doc.getElementById('aiKey').value = 'demo-mock-key-123';
doc.getElementById('btnSaveAiCfg').click();
assert(doc.getElementById('btnToggleAiMode').textContent.includes('在线：deepseek-chat'), 'Save config did not immediately refresh mode-pill to online');
assert(doc.getElementById('btnToggleAiMode').classList.contains('online'), 'mode-pill missing .online class');
doc.getElementById('btnToggleAiMode').click();
assert(doc.getElementById('btnToggleAiMode').textContent.includes('本地导学（可切在线）'), 'Toggle to offline failed');
doc.getElementById('btnToggleAiMode').click();
assert(doc.getElementById('btnToggleAiMode').textContent.includes('在线：deepseek-chat'), 'Toggle back to online failed');

const promptQ20 = sandbox.buildTutorPrompt(DATA[q20Idx]);
for (const must of [
  'schema_version=9.2', 'frictionGateOpen=true', 'fadingActive=', 'critique_probe 上下文',
  'SocraticLM', 'Khanmigo', 'MathVerse', '报数自动切 S4 自检',
  '当前卡型 mode', '当前波利亚阶段 polyaStage', '连续卡壳次数 stuckStreak',
  '条件消费映射', 'visual_keypoints', 'alt_routes', 'self_check', 'alt_method'
]) {
  assert(promptQ20.includes(must), `buildTutorPrompt v9.2 missing required marker: ${must}`);
}

// Offline refusal, numeric guess, scoring query, default reply -> all checked for zero jargon!
doc.getElementById('btnToggleAiMode').click();
const refReply = sandbox.buildOfflineGaussReply(DATA[q20Idx], '直接给答案吧');
assert(refReply.includes('先不直接报答案'), 'Offline direct-answer refusal failed');
checkTextZeroJargon('Offline refusal reply', refReply);

const numReply = sandbox.buildOfflineGaussReply(DATA[q20Idx], '2/3');
assert(numReply.includes('先做 10 秒换法自检'), 'Offline numeric guess auto-self-check failed');
checkTextZeroJargon('Offline numeric guess reply', numReply);

for (const sampleQ of ['卡住了，给一点提示', '哪个条件还没用上？', '为什么这样建系或添辅助线？', '哪一步容易弄反符号？', '能换一种办法检查吗？', '核对这一步依据', '怎么 10 秒换法自检？', '有第二种解法或变式吗？', '得分要点是什么？', '第 1 步怎么看？', '随便问一句']) {
  const r = sandbox.buildOfflineGaussReply(DATA[q20Idx], sampleQ);
  checkTextZeroJargon(`Offline reply(${sampleQ})`, r);
}
checkTextZeroJargon('Offline home default reply', sandbox.buildOfflineGaussReply(null, '这一页怎么用更高效？'));

/* ==================== 7. OVERVIEW TAB & FILTERS ==================== */
sandbox.switchView('overview');
assert(doc.getElementById('overviewContent').querySelectorAll('.ov-card').length === 35, 'Overview should list 35 cards');
checkCleanDom('Overview all 35 cards');
doc.getElementById('overviewContent').querySelector('[data-ovm="transfer"]').click();
assert(doc.getElementById('overviewContent').querySelectorAll('.ov-card').length === 3, 'Overview transfer filter should list 3 cards');
checkCleanDom('Overview transfer filter');

/* ==================== 8. REDLINE FULL-TEXT SCAN (WITHOUT BASE64 PAYLOADS) ==================== */
const strippedHtml = html.replace(/data:image\/[a-z]+;base64,[A-Za-z0-9+/=]+/g, 'data:image/inline');
const W = (...codes) => codes.map(c => String.fromCharCode(c)).join('');
const BANNED = [
  W(0x9677,0x9631), W(0x5751), W(0x8BCA,0x65AD), W(0x4F60,0x53EF,0x80FD,0x4F1A),
  W(0x5E38,0x89C1,0x9519), W(0x8BEF,0x533A), W(0x5C0F,0x5FC3), W(0x522B,0x5FD8),
  W(0x5176,0x5B9E), W(0x5F88,0x7B80,0x5355), W(0x663E,0x7136),
];
const PREACH = [W(0x4F60,0x7B54,0x9519,0x4E86), W(0x4F60,0x592A,0x7C97,0x5FC3), W(0x61C2,0x4E86,0x5417)];
const LEAKS = ['ss'+'q', 'ss'+'y', 'Dav'+'id', 'Bru'+'ce', W(0x5317,0x5E08,0x5927), '/'+'Users'+'/', W(0x516C,0x5F00,0x6F14,0x793A)];

const redHits = [];
for (const w of BANNED) if (strippedHtml.includes(w)) redHits.push('banned:' + w);
for (const w of PREACH) if (strippedHtml.includes(w)) redHits.push('preach:' + w);
const lowStripped = strippedHtml.toLowerCase();
for (const w of LEAKS) if (lowStripped.includes(w.toLowerCase()) || strippedHtml.includes(w)) redHits.push('leak:' + w);
assert(redHits.length === 0, 'Redline word hits: ' + redHits.join(', '));

console.log('=== SmartNote v9.2 Clean Student UI Node VM Verification: ALL PASSED ===');
console.log(`  Cards tested: ${DATA.length} / 35`);
console.log(`  Anti-spoiler default-collapsed #polyaPreCard (all 35 collapsed on entry + manual expand): ${totalPreCollapsedTested} / 35`);
console.log(`  Topbar 1-primary KP + collapsible 关联知识点 toggle: ${totalKpCollapsedTested} / 35`);
console.log(`  Image-aware stemKicker (Q1 plain 原题, Q20(II) 点击图片可放大): ${totalKickerVerified} / 35`);
console.log(`  Derivation gate (default gated -> manual unlock -> reset -> step-0 auto-unlock): ${totalGatedTested} / 35`);
console.log(`  Scoring comparison gate (skeleton-first button & S4 auto-unlock): ${totalScoringAutoOrBtn} / 35`);
console.log(`  Cross-card 2-streak auto-collapse (3 chains: 几何法求二面角 / 向量法求二面角 / 异面直线角 + stuck non-credit): PASS`);
console.log(`  Critique probe interactive verification: ${critiqueTested} / 5 representative cards PASS`);
console.log(`  Guided steps walked: ${totalStepsWalked} (expected 96)`);
console.log(`  Self-explain micro-confirms verified: ${totalSeChecked} / 35`);
console.log(`  3-level stuck fallback chains verified: ${totalL123Tested} / 35`);
console.log(`  Dynamic chips tested across stages: ${totalChipsTested}`);
console.log(`  Online/Offline toggle + Settings refresh + buildTutorPrompt v9.2 (${promptQ20.length} chars): PASS`);
console.log(`  DOM raw ** / backtick residuals: 0`);
console.log(`  Redline scan (11 banned + 3 preach + 7 leak): 0 hits`);
console.log(`  Student-visible DOM jargon audit (${jargonAudit.snapshotsChecked} DOM & reply snapshots): ${jargonAudit.totalHits} hits (${STRICT_JARGON.length + 1} terms all 0; legitimate card-code "S1 · 几何法二面角" excluded ${jargonAudit.allowedS1CardCodeSeen}x)`);
