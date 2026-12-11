import { spawn } from 'node:child_process';
import { createInterface } from 'node:readline';
import { homedir } from 'node:os';
import { isAbsolute, join, resolve } from 'node:path';

const allowedId = /^[\w-]{1,128}$/;
const APP_SERVER_VERSION = '0.9.15';

function turnMetadata(meta) {
  const value = meta?.['x-codex-turn-metadata'];
  if (value && typeof value === 'object') return value;
  if (typeof value !== 'string' || value.length > 32_768) return {};
  try { return JSON.parse(value); } catch { return {}; }
}

async function withAppServer(operation) {
  return new Promise(resolve => {
    const child = spawn('codex', [
      'app-server', '--listen', 'stdio://', '-c', 'analytics.enabled=false'
    ], { stdio: ['pipe', 'pipe', 'ignore'] });
    const stream = createInterface({ input: child.stdout });
    const pending = new Map();
    let id = 0;
    let finished = false;

    const finish = result => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      stream.close();
      child.stdin.end();
      child.kill();
      resolve(result);
    };
    const timer = setTimeout(() => finish(null), 15_000);
    child.on('error', () => finish(null));
    child.on('exit', () => finish(null));
    child.stdin.on('error', () => finish(null));
    stream.on('line', line => {
      try {
        const reply = JSON.parse(line);
        if (!pending.has(reply.id)) return;
        pending.get(reply.id)(reply.result ?? null);
        pending.delete(reply.id);
      } catch {
        // Ignore logging lines and unsolicited notifications.
      }
    });

    function request(method, params) {
      return new Promise(answer => {
        const requestId = ++id;
        pending.set(requestId, answer);
        child.stdin.write(JSON.stringify({ id: requestId, method, params }) + '\n');
      });
    }
    request('initialize', {
      clientInfo: { name: 'worktree-overview', version: APP_SERVER_VERSION },
      capabilities: { experimentalApi: true }
    })
      .then(async initialized => {
        if (!initialized || finished) return null;
        child.stdin.write('{"method":"initialized"}\n');
        return operation(request);
      })
      .then(finish, () => finish(null));
  });
}

export function hostThreadId(meta) {
  const turn = turnMetadata(meta);
  return [meta?.thread_id, meta?.threadId, meta?.['openai/thread_id'], meta?.['codex/thread_id'], turn.thread_id, turn.threadId]
    .find(id => typeof id === 'string' && allowedId.test(id));
}

export function hostProjectId(meta) {
  const turn = turnMetadata(meta);
  const candidates = [
    meta?.projectId, meta?.project_id, meta?.['openai/project_id'], meta?.['codex/project_id'],
    meta?.project?.id, meta?.context?.projectId, meta?.context?.project_id,
    turn.project_id, turn.projectId, turn.project?.id
  ];
  return candidates.find(id => typeof id === 'string' && allowedId.test(id));
}

function absolutePath(candidate) {
  if (typeof candidate !== 'string' || !candidate || candidate.length > 4096) return undefined;
  const path = candidate.startsWith('~/') ? join(homedir(), candidate.slice(2)) : candidate;
  return isAbsolute(path) ? resolve(path) : undefined;
}

export function hostDirectory(meta) {
  const turn = turnMetadata(meta);
  const candidates = [
    meta?.cwd, meta?.workingDirectory, meta?.working_directory,
    meta?.projectPath, meta?.project_path, meta?.workspacePath, meta?.workspace_path,
    meta?.project?.path, meta?.workspace?.path,
    meta?.context?.cwd, meta?.context?.project?.path, meta?.context?.workspace?.path,
    meta?.['openai/project_path'], meta?.['openai/workspace_path'],
    turn.cwd, turn.working_directory, turn.project?.path, turn.workspace?.path
  ];
  for (const candidate of candidates) {
    const path = absolutePath(candidate);
    if (path) return path;
  }

  // Codex turn metadata represents Git workspaces as a map keyed by their absolute roots.
  const workspaces = turn.workspaces;
  if (workspaces && typeof workspaces === 'object' && !Array.isArray(workspaces)) {
    const roots = [...new Set(Object.keys(workspaces).map(absolutePath).filter(Boolean))];
    if (roots.length === 1) return roots[0];
  }
  return undefined;
}

function backingProjectId(project) {
  const value = project?.metadata?.['codex.chatGptBacking'];
  if (typeof value !== 'string' || value.length > 4096) return undefined;
  try {
    const parsed = JSON.parse(value);
    return typeof parsed?.projectId === 'string' ? parsed.projectId : undefined;
  } catch { return undefined; }
}

async function projectRoot(request, projectId) {
  if (!projectId) return undefined;
  const reply = await request('project/list', {});
  const projects = Array.isArray(reply?.data) ? reply.data
    : Array.isArray(reply?.projects) ? reply.projects : [];
  const direct = projects.filter(project => project?.id === projectId);
  const matches = direct.length ? direct : projects.filter(project => backingProjectId(project) === projectId);
  if (matches.length !== 1) return undefined;
  const roots = matches[0]?.roots;
  const paths = [...new Set((Array.isArray(roots) ? roots : [])
    .map(root => absolutePath(root?.path)).filter(Boolean))];
  return paths.length === 1 ? paths[0] : undefined;
}

export async function currentThread(threadId, meta) {
  if (!threadId && !hostProjectId(meta)) return null;
  return withAppServer(async request => {
    const reply = threadId ? await request('thread/read', { threadId, includeTurns: false }) : null;
    const thread = reply?.thread;
    const projectId = typeof thread?.projectId === 'string' ? thread.projectId : hostProjectId(meta);
    const cwd = (typeof thread?.cwd === 'string' && thread.cwd) || hostDirectory(meta) || await projectRoot(request, projectId) || '';
    if (!cwd && !threadId && !projectId) return null;
    return {
      id: threadId,
      cwd,
      projectId,
      name: typeof thread?.name === 'string' && thread.name ? thread.name : '当前聊天',
      updated: typeof thread?.updatedAt === 'number' ? thread.updatedAt : null
    };
  });
}

export async function listChats() {
  return withAppServer(async request => {
    const chats = [];
    let cursor;
    const pageLimit = 20;
    for (let page = 0; page < pageLimit; page += 1) {
      const reply = await request('thread/list', {
        ...(cursor ? { cursor } : {}),
        limit: 100,
        sortKey: 'updated_at',
        sourceKinds: ['cli', 'vscode', 'appServer'],
        useStateDbOnly: true
      });
      if (!Array.isArray(reply?.data)) return null;
      for (const thread of reply.data) {
        if (!allowedId.test(thread.id) || typeof thread.cwd !== 'string') continue;
        chats.push({
          id: thread.id, cwd: thread.cwd,
          name: typeof thread.name === 'string' && thread.name ? thread.name : '未命名聊天',
          updated: typeof thread.updatedAt === 'number' ? thread.updatedAt : null
        });
      }
      cursor = typeof reply.nextCursor === 'string' ? reply.nextCursor : null;
      if (!cursor) return { chats, complete: true };
    }
    return { chats, complete: false };
  });
}
