import { createInterface } from 'node:readline';
import { relative, isAbsolute } from 'node:path';
import { snapshot, commitFiles, mergeEvidence, removeWorktree } from './repository.mjs';
import { hostThreadId, hostProjectId, hostDirectory, currentThread, listChats } from './chats.mjs';
import { panelHtml } from './panel.mjs';

const uri = 'ui://worktree-overview/panel.html';
const mimeType = 'text/html;profile=mcp-app';
const directoryInput = { type: 'string', minLength: 1, maxLength: 4096 };
const worktreePathInput = { type: 'string', minLength: 1, maxLength: 4096 };
const resource = { uri, name: 'Worktree Overview / 工作区总览', mimeType };
const tools = [
  {
    name: 'open_worktree_overview', title: 'Worktree Overview',
    description: 'Open the local Git worktree overview beside a Codex conversation.',
    inputSchema: { type: 'object', properties: {}, additionalProperties: false },
    annotations: { readOnlyHint: true, destructiveHint: false, openWorldHint: false },
    _meta: {
      ui: { resourceUri: uri, visibility: ['app'] },
      'openai/ui': { entrypoints: [{ type: 'thread' }] }
    }
  },
  {
    name: 'read_worktree_overview', title: 'Read worktrees',
    description: 'Read a Git overview for the confirmed local directory.',
    inputSchema: {
      type: 'object',
      properties: {
        directory: directoryInput, suggestedDirectory: directoryInput,
        branchRef: { type: 'string', maxLength: 512 },
        offset: { type: 'integer', minimum: 0, maximum: 1000000 }
      },
      additionalProperties: false
    },
    annotations: { readOnlyHint: true, destructiveHint: false, openWorldHint: false },
    _meta: { ui: { visibility: ['app'] } }
  },
  {
    name: 'read_commit_files', title: 'Read commit files',
    description: 'List changed file names in a selected commit from the overview.',
    inputSchema: {
      type: 'object',
      properties: { directory: directoryInput, commit: { type: 'string', pattern: '^[a-f0-9]{40,64}$' }, merge: { type: 'boolean' } },
      required: ['commit'],
      additionalProperties: false
    },
    annotations: { readOnlyHint: true, destructiveHint: false, openWorldHint: false },
    _meta: { ui: { visibility: ['app'] } }
  },
  {
    name: 'remove_worktree', title: 'Remove worktree',
    description: 'Remove one clean, non-primary, non-current local worktree after explicit confirmation in the Worktree Overview panel. Preserve its branch.',
    inputSchema: {
      type: 'object',
      properties: { directory: directoryInput, path: worktreePathInput },
      required: ['directory', 'path'],
      additionalProperties: false
    },
    annotations: { readOnlyHint: false, destructiveHint: true, openWorldHint: false },
    _meta: { ui: { visibility: ['app'] } }
  }
];

const context = new Map();
const recent = new Map();

function result(data) {
  return { content: [{ type: 'text', text: 'Worktree Overview' }], structuredContent: data };
}

function within(root, path) {
  const part = relative(root, path);
  return part === '' || (!isAbsolute(part) && part !== '..' && !part.startsWith('../'));
}

async function load(repo, activeDir, branchRef, offset, activeThread) {
  const data = await snapshot(repo, activeDir, branchRef, offset);
  const chatIndex = await listChats();
  const longestFirst = data.worktrees.slice().sort((a, b) => b.path.length - a.path.length);
  for (const tree of data.worktrees) {
    tree.chats = [];
  }
  for (const chat of chatIndex?.chats || []) {
    const owner = longestFirst.find(tree => within(tree.path, chat.cwd));
    owner?.chats.push({ id: chat.id, name: chat.name, updated: chat.updated });
  }
  const activeOwner = data.worktrees.find(tree => tree.active);
  if (activeOwner && activeThread?.id && !activeOwner.chats.some(chat => chat.id === activeThread.id)) {
    activeOwner.chats.push({ id: activeThread.id, name: activeThread.name, updated: activeThread.updated });
  }
  for (const tree of data.worktrees) {
    tree.chats.sort((a, b) => (b.updated || 0) - (a.updated || 0));
  }
  data.chatsAvailable = chatIndex !== null;
  data.chatsComplete = chatIndex?.complete ?? false;
  const known = recent.get(data.root) || new Set();
  for (const commit of data.commits) known.add(commit.id);
  recent.set(data.root, known);
  if (recent.size > 16) recent.delete(recent.keys().next().value);
  return data;
}

async function call(name, args, meta) {
  const threadId = hostThreadId(meta);
  if (name === 'open_worktree_overview') {
    const thread = await currentThread(threadId, meta);
    const projectId = thread?.projectId || hostProjectId(meta);
    const cwd = thread?.cwd || hostDirectory(meta) || '';
    const activeThread = thread || (cwd ? { id: threadId, cwd, name: '当前聊天', updated: null } : null);
    if (threadId && activeThread) {
      context.set(threadId, activeThread);
      if (context.size > 32) context.delete(context.keys().next().value);
    } else if (threadId) {
      context.delete(threadId);
    }
    return result({
      cwd,
      ...(!cwd ? { notice: projectId
        ? 'Codex 已提供项目标识，但项目索引中没有唯一匹配的本机仓库。请在「仓库」中选择本机 Git 仓库。'
        : 'Codex 没有向插件提供当前目录或项目标识。请在「仓库」中选择本机 Git 仓库。' } : {})
    });
  }
  if (name === 'read_worktree_overview') {
    const fromHost = threadId ? context.get(threadId) || await currentThread(threadId) : null;
    const suggested = typeof args.suggestedDirectory === 'string' && args.suggestedDirectory.length <= 4096
      ? args.suggestedDirectory : null;
    const cwd = fromHost?.cwd || suggested;
    if (args.directory !== undefined && (typeof args.directory !== 'string' || args.directory.length > 4096)) {
      throw new Error('仓库路径无效。');
    }
    const directory = args.directory || cwd;
    if (!directory) {
      throw new Error('Codex 没有向插件提供当前目录或可匹配的项目标识。请在「仓库」中选择本机 Git 仓库。');
    }
    try {
      return result(await load(
        directory, cwd,
        typeof args.branchRef === 'string' ? args.branchRef : '',
        Number.isInteger(args.offset) ? args.offset : 0,
        fromHost
      ));
    } catch (error) {
      if (!args.directory) {
        throw new Error('当前聊天目录无法读取为本机 Git 仓库。请使用「仓库」选择一个本机 Git 仓库。');
      }
      throw error;
    }
  }
  if (name === 'read_commit_files') {
    if (!recent.get(args.directory)?.has(args.commit)) throw new Error('请先刷新仓库，再选择提交。');
    const [files, merges] = await Promise.all([
      commitFiles(args.directory, args.commit),
      args.merge === true ? mergeEvidence(args.directory, args.commit) : []
    ]);
    return result({ ...files, merges });
  }
  if (name === 'remove_worktree') {
    const fromHost = threadId ? context.get(threadId) || await currentThread(threadId) : null;
    if (typeof args.directory !== 'string' || args.directory.length > 4096 ||
        typeof args.path !== 'string' || args.path.length > 4096) {
      throw new Error('工作区路径无效。');
    }
    return result(await removeWorktree(args.directory, args.path, fromHost?.cwd || hostDirectory(meta) || ''));
  }
  throw new Error('未知工具。');
}

async function dispatch(message) {
  const { method, params = {} } = message;
  switch (method) {
    case 'initialize':
      return {
        protocolVersion: ['2025-03-26', '2025-06-18', '2025-11-25'].includes(params.protocolVersion)
          ? params.protocolVersion : '2025-11-25',
        capabilities: { tools: {}, resources: {}, extensions: { 'io.modelcontextprotocol/ui': {} } },
        serverInfo: { name: 'worktree-overview', title: 'Worktree Overview', version: '0.9.15' }
      };
    case 'ping': return {};
    case 'tools/list': return { tools };
    case 'resources/list': return { resources: [resource] };
    case 'resources/templates/list': return { resourceTemplates: [] };
    case 'prompts/list': return { prompts: [] };
    case 'resources/read':
      if (params.uri !== uri) throw new Error('未知页面。');
      return { contents: [{ ...resource, text: panelHtml(), _meta: { ui: { csp: {} } } }] };
    case 'tools/call':
      try {
        return await call(params.name, params.arguments || {}, params._meta);
      } catch (error) {
        const safe = typeof error.code === 'number' || error.killed
          ? 'Git 读取失败。仓库可能已移动，或者读取超时。' : error.message;
        return { isError: true, content: [{ type: 'text', text: safe || '读取失败。' }] };
      }
    default:
      return null;
  }
}

const input = createInterface({ input: process.stdin });
input.on('line', async line => {
  let message;
  try {
    message = JSON.parse(line);
  } catch {
    return;
  }
  if (message?.id === undefined) return;
  try {
    const data = await dispatch(message);
    const reply = data === null ? { error: { code: -32601, message: 'Method not found' } } : { result: data };
    process.stdout.write(JSON.stringify({ jsonrpc: '2.0', id: message.id, ...reply }) + '\n');
  } catch {
    process.stdout.write(JSON.stringify({ jsonrpc: '2.0', id: message.id, error: {
      code: -32603, message: 'Worktree 总览读取失败。'
    } }) + '\n');
  }
});
