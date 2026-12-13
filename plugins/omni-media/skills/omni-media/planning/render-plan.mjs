import {createHash} from 'node:crypto';
import {existsSync, readFileSync, realpathSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';

const english = {
  revision: 'Revision', input: 'Input', output: 'Output', flow: 'Business Flow',
  strategy: 'Step-by-Step Strategies', work: 'What happens', handoff: 'Handoff',
  method: 'Method', evidence: 'Evidence', decision: 'Decision',
  exception: 'When information is missing', acceptance: 'Acceptance',
  open: 'Open decisions', scope: 'Implementation scope', verification: 'Validation plan',
  confirmation: 'Confirm this revision before generating the Skill.',
  delivered: 'Skill guide', history: 'History', reason: 'Why', validated: 'Validation',
  created: 'Created', baseline: 'Baseline', updated: 'Updated',
  template: 'Template', skillVersion: 'Skill version', deliveredFooter: 'This guide accompanies the delivered Skill.',
};
const chinese = {
  revision: '方案版本', input: '输入', output: '输出', flow: '业务流程',
  strategy: '逐步策略', work: '做什么', handoff: '交付给下一步',
  method: '怎么做', evidence: '依据', decision: '怎么判断',
  exception: '信息不足时', acceptance: '验收',
  open: '待确认事项', scope: '实施范围', verification: '验证计划',
  confirmation: '请确认这一版方案后，再生成 Skill。',
  delivered: 'Skill 使用说明', history: '历史记录', reason: '修改原因', validated: '验收结果',
  created: '创建', baseline: '补录基线', updated: '修改',
  template: '模板', skillVersion: 'Skill 版本', deliveredFooter: '本页随 Skill 一起交付。',
};
const flowFields = ['input', 'work', 'handoff'];
const strategyFields = ['method', 'evidence', 'decision', 'exception', 'acceptance'];

function knowledgeDesignText(plan) {
  if (!plan.knowledgeDesign) return '';
  const {mode, profile, wikiAccess, entry, strategyFiles} = plan.knowledgeDesign;
  return plan.language === 'zh-CN'
    ? `知识层：${mode} / ${profile}。企业 Wiki：${wikiAccess === 'user-authorized' ? '用户已授权' : '本次未请求'}。按需读取入口：${entry}。策略文件：${strategyFiles.join('、')}。`
    : `Knowledge layer: ${mode} / ${profile}. Enterprise Wiki: ${wikiAccess === 'user-authorized' ? 'user-authorized' : 'not requested'}. On-demand entry: ${entry}. Strategy files: ${strategyFiles.join(', ')}.`;
}

function nonempty(value, field) {
  if (typeof value !== 'string' || !value.trim()) throw new Error(field + ' must be nonempty text');
  return value.trim();
}

export function readPlan(path) {
  const contents = readFileSync(path, 'utf8');
  const plan = JSON.parse(contents);
  const required = ['language', 'title', 'summary', 'input', 'output', 'scope', 'verification'];
  for (const key of required) plan[key] = nonempty(plan[key], key);
  if (!/^[a-z]{2,3}(?:-[a-z0-9]{2,8})*$/i.test(plan.language)) throw new Error('Invalid language tag');
  if (!Number.isSafeInteger(plan.revision) || plan.revision < 1) throw new Error('Invalid revision');
  if (!['READY', 'BLOCKED', 'DELIVERED'].includes(plan.status)) throw new Error('Invalid review status');
  if (!Array.isArray(plan.steps) || !plan.steps.length) throw new Error('At least one step is required');
  for (const [index, step] of plan.steps.entries()) {
    for (const key of ['name', ...flowFields, ...strategyFields]) {
      step[key] = nonempty(step[key], 'steps[' + index + '].' + key);
    }
  }
  if (!Array.isArray(plan.openDecisions)) throw new Error('openDecisions must be an array');
  if (plan.knowledgeDesign !== undefined) {
    const {mode, profile, wikiAccess, entry, strategyFiles} = plan.knowledgeDesign ?? {};
    const relative = /^references\/(?:[\w-]+\/)*[\w-]+\.md$/u;
    if (!['hybrid', 'knowledge-compiled'].includes(mode) ||
        !['shareable', 'internal', 'platform', 'local'].includes(profile) ||
        !['not-requested', 'user-authorized'].includes(wikiAccess) ||
        typeof entry !== 'string' || !(entry === 'references/index.md' || relative.test(entry) && entry.startsWith('references/queries/')) ||
        !Array.isArray(strategyFiles) || !strategyFiles.length ||
        strategyFiles.some(file => typeof file !== 'string' || !/^references\/topics\/(?:[\w-]+\/)*[\w-]+\.md$/u.test(file))) {
      throw new Error('Invalid knowledgeDesign: declare the mode, profile, Wiki authorization, local entry, and strategy topics');
    }
  }
  plan.openDecisions = plan.openDecisions.map((item) => nonempty(item, 'openDecisions'));
  if (plan.status === 'BLOCKED' && !plan.openDecisions.length) throw new Error('A blocked plan must show what is needed');
  if (plan.status === 'DELIVERED') {
    if (plan.openDecisions.length) throw new Error('A delivered plan cannot include open decisions');
    if (plan.template?.name !== 'skill-flow-explainer' || !/^[a-f0-9]{64}$/.test(plan.template.sha256)) {
      throw new Error('A delivered plan must identify its original template');
    }
    nonempty(plan.template.version, 'template.version');
    if (!Array.isArray(plan.changeHistory) || !plan.changeHistory.length ||
        plan.changeHistory.at(-1).revision !== plan.revision) {
      throw new Error('Revision history must end at the delivered revision');
    }
    for (const [index, entry] of plan.changeHistory.entries()) {
      if (!Number.isSafeInteger(entry.revision) || entry.revision < 1 ||
          (index && plan.changeHistory[index - 1].revision + 1 !== entry.revision)) {
        throw new Error('Invalid revision history order');
      }
      if (!/^\d{4}-\d{2}-\d{2}$/.test(entry.date)) throw new Error('Invalid revision date');
      const allowedKinds = index === 0 ? ['created', 'baseline'] : ['updated'];
      entry.kind ??= index === 0 ? 'baseline' : 'updated';
      if (!allowedKinds.includes(entry.kind)) throw new Error('Invalid revision kind');
      for (const key of ['change', 'reason', 'validation']) nonempty(entry[key], key);
      if (entry.skillVersion !== undefined) nonempty(entry.skillVersion, 'skillVersion');
    }
  }
  return {...plan, sourceHash: createHash('sha256').update(contents).digest('hex')};
}

function labelsFor(plan) {
  const defaults = plan.language === 'zh-CN' ? chinese : english;
  const labels = {...defaults, ...plan.labels};
  if (!['zh-CN', 'en'].includes(plan.language)) {
    for (const key of Object.keys(defaults)) nonempty(plan.labels?.[key], 'labels.' + key);
  }
  for (const key of Object.keys(defaults)) labels[key] = nonempty(labels[key], 'labels.' + key);
  return labels;
}

const escape = (value) => String(value).replace(/[&<>"']/g, (character) => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
})[character]);
const markdownText = (value) => escape(value).replace(/[\\`*_\[\]()~|#!]/g, '\\$&');
const stepTitle = (step, index) => String(index + 1) + '. ' + step.name;
const revisionLabel = (plan, labels) => labels.revision + ' ' + plan.revision + ' · ' +
  (plan.status === 'DELIVERED' ? labels.delivered : plan.status);

function toMarkdown(plan, labels) {
  const lines = ['# ' + markdownText(plan.title), '', markdownText(revisionLabel(plan, labels)), '', markdownText(plan.summary), ''];
  const field = (item, key) => '**' + markdownText(labels[key]) + '** — ' + markdownText(item[key]);
  lines.push(field(plan, 'input'), '', field(plan, 'output'), '');
  if (plan.knowledgeDesign) lines.push(markdownText(knowledgeDesignText(plan)), '');
  for (const [heading, fields] of [['flow', flowFields], ['strategy', strategyFields]]) {
    lines.push('## ' + markdownText(labels[heading]), '');
    for (const [index, step] of plan.steps.entries()) {
      lines.push('### ' + stepTitle({name: markdownText(step.name)}, index), '');
      for (const key of fields) lines.push('- ' + field(step, key));
      lines.push('');
    }
  }
  if (plan.openDecisions.length) {
    lines.push('## ' + markdownText(labels.open), '');
    for (const decision of plan.openDecisions) lines.push('- ' + markdownText(decision));
    lines.push('');
  }
  lines.push(field(plan, 'scope'), '', field(plan, 'verification'), '');
  if (plan.status === 'DELIVERED') {
    lines.push('## ' + markdownText(labels.history), '');
    for (const entry of [...plan.changeHistory].reverse()) {
      lines.push('- **' + markdownText(labels.revision + ' ' + entry.revision + ' · ' + entry.date + ' · ' + labels[entry.kind]) + '** — ' +
        markdownText(entry.change), '  ' + field(entry, 'reason'), '  ' +
        field({validated: entry.validation}, 'validated'), '');
      if (entry.skillVersion) lines.push('  ' + field(entry, 'skillVersion'), '');
    }
    lines.push(markdownText(labels.deliveredFooter), '');
  } else {
    lines.push(markdownText(labels.confirmation), '');
  }
  return lines.join('\n');
}

function planningView(data) {
  const view = data.planning;
  const labels = view.labels;
  const english = view.language !== 'zh-CN';
  const set = (selector, text, root = document) => {
    root.querySelector(selector).textContent = text;
  };
  document.documentElement.lang = view.language;
  set('#header .meta .chip:last-child', view.history ? labels.delivered : english ? 'Plan review' : '规划审阅');
  set('#header .meta .chip:nth-child(2)', data.nodes.length + (english ? ' steps' : ' 个业务步骤'));
  set('#header details summary', english ? 'Plan content hash' : '方案内容标识');
  const columns = document.querySelectorAll('.columns span');
  columns[0].textContent = labels.flow;
  columns[2].textContent = labels.strategy;
  const search = document.querySelector('#search');
  if (english) {
    search.placeholder = 'Search strategies';
    search.setAttribute('aria-label', 'Search strategies');
    const selector = document.querySelector('#kind');
    selector.setAttribute('aria-label', 'Filter by type');
    const kinds = {'': 'All content', 策略: 'Strategy', 工具: 'Tool', 规则: 'Rule', 验收: 'Acceptance'};
    for (const option of selector.options) {
      option.value = option.value;
      option.textContent = kinds[option.value];
    }
  }
  set('#expand', english ? 'Expand all evidence' : '展开全部依据');
  set('#collapse', english ? 'Collapse evidence' : '收起依据');
  const ioLabels = document.querySelectorAll('#header .io b');
  ioLabels[0].textContent = labels.input;
  ioLabels[1].textContent = labels.output;
  const rows = document.querySelectorAll('#flow .row');
  for (const [index, row] of rows.entries()) {
    const business = row.querySelector('.business');
    const fieldLabels = business.querySelectorAll('label');
    fieldLabels[0].textContent = labels.input;
    fieldLabels[1].textContent = labels.handoff;
    const nodeNumber = String(index + 1).padStart(2, '0');
    set('.number', nodeNumber + (english ? ' / Step' : ' / 业务步骤'), business);
    const dependency = business.querySelector('.muted');
    if (dependency && english) dependency.textContent = 'Follows: ' + data.nodes[index - 1].title;
    const items = row.querySelectorAll('.item');
    for (const [itemIndex, item] of items.entries()) {
      item.querySelector('.basis').remove();
      const detail = item.querySelector('details');
      if (itemIndex === 0) {
        set('summary', labels.evidence, detail);
        const quote = document.createElement('blockquote');
        quote.textContent = view.evidence[index];
        detail.append(quote);
      } else {
        detail.remove();
      }
      if (english) item.querySelector('.tag').textContent = ['Strategy', 'Rule', 'Rule', 'Acceptance'][itemIndex];
    }
    if (english) set('.empty', 'No strategy entries match the current filter.', row);
  }
  if (data.limitations.length) set('#extra .notice h2', labels.open);
  const extra = document.querySelector('#extra');
  extra.querySelector('details').remove();
  const verification = document.createElement('section');
  verification.className = 'section';
  const heading = document.createElement('h2');
  heading.textContent = labels.verification;
  const details = document.createElement('p');
  details.textContent = view.verification;
  verification.append(heading, details);
  extra.append(verification);
  if (view.history) {
    const history = document.createElement('section');
    history.className = 'section';
    const title = document.createElement('h2');
    title.textContent = labels.history;
    history.append(title);
    for (const entry of [...view.history].reverse()) {
      const revision = document.createElement('details');
      const summary = document.createElement('summary');
      summary.textContent = labels.revision + ' ' + entry.revision + ' · ' + entry.date + ' · ' +
        labels[entry.kind] + ' — ' + entry.change;
      revision.append(summary);
      for (const [label, text] of [[labels.reason, entry.reason], [labels.validated, entry.validation],
        [labels.skillVersion, entry.skillVersion]]) {
        if (!text) continue;
        const line = document.createElement('p');
        line.textContent = label + ' — ' + text;
        revision.append(line);
      }
      history.append(revision);
    }
    const provenance = document.createElement('p');
    provenance.className = 'muted evidence-path';
    provenance.textContent = labels.template + ' — ' + view.template.name + ' ' + view.template.version +
      ' · SHA-256 ' + view.template.sha256;
    history.append(provenance);
    extra.append(history);
  }
  set('footer', view.history ? labels.deliveredFooter : labels.confirmation);
}

function toHtml(plan, labels, templatePath) {
  const template = readFileSync(templatePath, 'utf8');
  if (plan.template && createHash('sha256').update(template).digest('hex') !== plan.template.sha256) {
    throw new Error('TEMPLATE_HASH_MISMATCH: resolve the original template recorded in this plan');
  }
  const slot = '__REPORT_DATA__';
  const close = '</body></html>';
  const markers = ['id="report-data"', 'id="header"', 'id="flow"', 'id="extra"', 'id="search"', 'id="kind"', 'id="expand"', 'id="collapse"'];
  if (template.split(slot).length !== 2 || template.split(close).length !== 2 ||
      !markers.every((marker) => template.includes(marker))) {
    throw new Error('INCOMPATIBLE_TEMPLATE: use skill-flow-explainer report template v0.1.1 or a compatible revision');
  }
  const fields = [['method', '策略'], ['decision', '规则'], ['exception', '规则'], ['acceptance', '验收']];
  const nodes = plan.steps.map((step, index) => ({
    id: 'step-' + (index + 1),
    title: step.name,
    purpose: step.work,
    input: step.input,
    output: step.handoff,
    dependsOn: index === 0 ? [] : ['step-' + index],
    items: fields.map(([key, kind]) => ({
      kind, title: labels[key], text: step[key], basis: 'inferred', evidence: [],
    })),
  }));
  const data = {
    schemaVersion: 1,
    title: plan.title,
    skill: revisionLabel(plan, labels),
    summary: plan.summary,
    scope: [labels.scope + ' — ' + plan.scope, knowledgeDesignText(plan)].filter(Boolean).join('\n\n'),
    input: plan.input,
    output: plan.output,
    sourceHash: plan.sourceHash,
    nodes,
    branches: [],
    limitations: plan.openDecisions,
    files: [],
    planning: {
      language: plan.language, labels, evidence: plan.steps.map((step) => step.evidence),
      verification: plan.verification,
      ...(plan.status === 'DELIVERED' ? {history: plan.changeHistory, template: plan.template} : {}),
    },
  };
  const payload = JSON.stringify(data).replace(/</g, '\\u003c').replace(/\u2028/g, '\\u2028').replace(/\u2029/g, '\\u2029');
  const adapter = '<script>(' + planningView.toString() + ')(d);</script>';
  return template.replace(slot, () => payload).replace(close, () => adapter + close);
}

export function renderPlan(input, template) {
  const plan = readPlan(input);
  const labels = labelsFor(plan);
  return {html: toHtml(plan, labels, template), markdown: toMarkdown(plan, labels)};
}

if (process.argv[1] && existsSync(process.argv[1]) && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const [input, output, template, ...extra] = process.argv.slice(2);
    if (!input || !output || !template || extra.length) {
      throw new Error('Usage: node render-plan.mjs <plan.json> <new-plan.html> <skill-flow-explainer/assets/report.html>');
    }
    const rendered = renderPlan(input, template);
    writeFileSync(output, rendered.html, {flag: 'wx', mode: 0o600});
    process.stdout.write(rendered.markdown);
  } catch (error) {
    process.stderr.write(error.message + '\n');
    process.exitCode = 1;
  }
}
