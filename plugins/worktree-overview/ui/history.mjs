export function mergeHistoryPages(previous, incoming) {
  const commits = new Map(previous.map(commit => [commit.id, commit]));
  const order = new Map(previous.map((commit, index) => [commit.id, index]));
  let nextOrder = order.size;

  for (const commit of incoming) {
    const existing = commits.get(commit.id);
    if (!existing || (existing.supplemental && !commit.supplemental)) {
      commits.set(commit.id, commit);
    }
    if (!order.has(commit.id)) order.set(commit.id, nextOrder++);
  }

  const byId = new Map(commits);
  const remainingChildren = new Map([...byId.keys()].map(id => [id, 0]));
  const parentsByChild = new Map();
  for (const commit of byId.values()) {
    const parents = [...new Set(commit.parents)].filter(id => byId.has(id));
    parentsByChild.set(commit.id, parents);
    for (const parent of parents) remainingChildren.set(parent, remainingChildren.get(parent) + 1);
  }

  const ready = [];
  function addReady(id) {
    const rank = order.get(id);
    let index = ready.length;
    ready.push(id);
    while (index > 0) {
      const parent = (index - 1) >>> 1;
      if (order.get(ready[parent]) <= rank) break;
      ready[index] = ready[parent];
      index = parent;
    }
    ready[index] = id;
  }

  function takeReady() {
    const first = ready[0];
    const last = ready.pop();
    if (ready.length) {
      let index = 0;
      while (true) {
        const left = index * 2 + 1;
        const right = left + 1;
        if (left >= ready.length) break;
        const child = right < ready.length && order.get(ready[right]) < order.get(ready[left]) ? right : left;
        if (order.get(last) <= order.get(ready[child])) break;
        ready[index] = ready[child];
        index = child;
      }
      ready[index] = last;
    }
    return first;
  }

  for (const [id, count] of remainingChildren) if (count === 0) addReady(id);
  const result = [];
  const visited = new Set();
  while (ready.length) {
    const id = takeReady();
    if (visited.has(id)) continue;
    visited.add(id);
    result.push(byId.get(id));
    for (const parent of parentsByChild.get(id) || []) {
      const count = remainingChildren.get(parent) - 1;
      remainingChildren.set(parent, count);
      if (count === 0) addReady(parent);
    }
  }

  // Git history is acyclic, but keep rendering deterministic if input data is malformed.
  for (const [id, commit] of byId) if (!visited.has(id)) result.push(commit);
  return result;
}
