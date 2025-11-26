const state = {
  tasks: [],
  analysisId: null,
  lastAnalysis: null,
  feedback: new Set(),
};

const elements = {
  form: document.getElementById('task-form'),
  tasksTable: document.getElementById('tasks-table'),
  bulkInput: document.getElementById('bulk-json'),
  strategySelect: document.getElementById('strategy-select'),
  analyzeButton: document.getElementById('analyze-btn'),
  suggestButton: document.getElementById('suggest-btn'),
  statusArea: document.getElementById('status-area'),
  resultsGrid: document.getElementById('results-grid'),
  taskTemplate: document.getElementById('task-row-template'),
  resultTemplate: document.getElementById('result-card-template'),
  resetButton: document.getElementById('reset-btn'),
  loadSampleButton: document.getElementById('load-sample-btn'),
  importButton: document.getElementById('bulk-import-btn'),
  refreshButton: document.getElementById('refresh-btn'),
  clearDbButton: document.getElementById('clear-db-btn'),
  stats: {
    total: document.getElementById('stat-total'),
    totalSub: document.getElementById('stat-total-sub'),
    urgent: document.getElementById('stat-urgent'),
    urgentSub: document.getElementById('stat-urgent-sub'),
    importance: document.getElementById('stat-importance'),
    importanceSub: document.getElementById('stat-importance-sub'),
    quick: document.getElementById('stat-quick'),
    quickSub: document.getElementById('stat-quick-sub'),
  },
  analysisMeta: document.getElementById('analysis-meta'),
  graphGrid: document.getElementById('graph-grid'),
  graphStatus: document.getElementById('graph-status'),
  matrixGrid: document.getElementById('matrix-grid'),
};

const API_ENDPOINTS = {
  tasks: '/api/persisted-tasks/',
  analyze: '/api/tasks/analyze/',
  suggest: '/api/tasks/suggest/',
  feedback: '/api/tasks/feedback/',
};

function getCookie(name) {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) {
    return parts.pop().split(';').shift();
  }
  return null;
}

const SAMPLE_TASKS = [
  {
    task_id: 'TASK-101',
    title: 'Fix login bug',
    due_date: new Date().toISOString().slice(0, 10),
    estimated_hours: 3,
    importance: 9,
    dependencies: [],
  },
  {
    task_id: 'TASK-102',
    title: 'Draft product brief',
    due_date: null,
    estimated_hours: 5,
    importance: 7,
    dependencies: ['TASK-101'],
  },
  {
    task_id: 'TASK-103',
    title: 'Prepare sprint demo',
    due_date: getFutureDate(2),
    estimated_hours: 2,
    importance: 8,
    dependencies: ['TASK-101'],
  },
  {
    task_id: 'TASK-104',
    title: 'Update onboarding docs',
    due_date: getFutureDate(10),
    estimated_hours: 4,
    importance: 6,
    dependencies: [],
  },
];

function getFutureDate(offsetDays) {
  const date = new Date();
  date.setDate(date.getDate() + offsetDays);
  return date.toISOString().slice(0, 10);
}

function setStatus(message, tone = 'neutral') {
  if (!elements.statusArea) return;
  elements.statusArea.textContent = message;
  elements.statusArea.className = `status-area ${tone}`;
}

function serializeForm(form) {
  const formData = new FormData(form);
  const data = Object.fromEntries(formData.entries());
  return {
    task_id: data.task_id.trim(),
    title: data.title.trim(),
    due_date: data.due_date ? data.due_date : null,
    estimated_hours: Number(data.estimated_hours),
    importance: Number(data.importance),
    dependencies: data.dependencies
      ? data.dependencies.split(',').map((item) => item.trim()).filter(Boolean)
      : [],
  };
}

function formatDate(value) {
  if (!value) return 'No due date';
  const date = new Date(value);
  return date.toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

function isUrgent(dueDate) {
  if (!dueDate) return false;
  const today = new Date();
  const date = new Date(dueDate);
  const diff = (date - today) / (1000 * 60 * 60 * 24);
  return diff < 2;
}

function renderTasks() {
  const container = elements.tasksTable;
  container.innerHTML = '';
  if (!state.tasks.length) {
    container.innerHTML = '<p class="hint">No tasks saved yet.</p>';
    return;
  }

  state.tasks.forEach((task) => {
    const node = elements.taskTemplate.content.cloneNode(true);
    node.querySelector('h4').textContent = `${task.task_id} · ${task.title}`;
    node.querySelector('.meta').textContent = [
      task.due_date ? `Due ${formatDate(task.due_date)}` : 'No due date',
      `${task.estimated_hours}h effort`,
      `Importance ${task.importance}`,
      task.dependencies.length
        ? `Depends on ${task.dependencies.join(', ')}`
        : 'No dependencies',
    ].join(' • ');
    node.querySelector('.badge').textContent = task.due_date
      ? isUrgent(task.due_date)
        ? 'Urgent'
        : 'Scheduled'
      : 'Backlog';
    node.querySelector('button').addEventListener('click', () =>
      deleteTask(task.id)
    );
    container.appendChild(node);
  });
}

function updateStats() {
  const total = state.tasks.length;
  const urgent = state.tasks.filter((task) => isUrgent(task.due_date)).length;
  const quickWins = state.tasks.filter((task) => task.estimated_hours < 3).length;
  const avgImportance = total
    ? (state.tasks.reduce((acc, task) => acc + task.importance, 0) / total).toFixed(1)
    : 0;

  elements.stats.total.textContent = total;
  elements.stats.totalSub.textContent = total
    ? `${total} task${total > 1 ? 's' : ''} ready to prioritize`
    : 'Add your first task to begin';

  elements.stats.urgent.textContent = urgent;
  elements.stats.urgentSub.textContent = urgent
    ? `${urgent} task${urgent > 1 ? 's' : ''} need attention`
    : 'None in the danger zone';

  elements.stats.quick.textContent = quickWins;
  elements.stats.quickSub.textContent = quickWins
    ? `${quickWins} quick win${quickWins > 1 ? 's' : ''} detected`
    : 'Ideal time to tackle bigger work';

  elements.stats.importance.textContent = avgImportance;
  elements.stats.importanceSub.textContent = total
    ? 'Average importance of your backlog'
    : 'Awaiting data';
}

function buildDependentsMap(tasks) {
  const map = {};
  tasks.forEach((task) => {
    map[task.task_id] = [];
  });
  tasks.forEach((task) => {
    (task.dependencies || []).forEach((dep) => {
      if (!map[dep]) {
        map[dep] = [];
      }
      map[dep].push(task.task_id);
    });
  });
  return map;
}

function analyzeCycles(tasks) {
  const adjacency = {};
  tasks.forEach((task) => {
    adjacency[task.task_id] = task.dependencies || [];
  });
  const visiting = new Set();
  const visited = new Set();
  const cycleNodes = new Set();
  const cycles = [];
  const stack = [];

  function dfs(node) {
    visiting.add(node);
    stack.push(node);
    for (const dep of adjacency[node] || []) {
      if (!adjacency[dep]) {
        continue;
      }
      if (visiting.has(dep)) {
        const cycleStart = stack.indexOf(dep);
        const cyclePath = stack.slice(cycleStart).concat(dep);
        cyclePath.forEach((n) => cycleNodes.add(n));
        cycles.push(cyclePath);
        continue;
      }
      if (!visited.has(dep)) {
        dfs(dep);
      }
    }
    stack.pop();
    visiting.delete(node);
    visited.add(node);
  }

  Object.keys(adjacency).forEach((node) => {
    if (!visited.has(node)) {
      dfs(node);
    }
  });

  return { cycleNodes, cycles };
}

function renderDependencyGraph(tasks) {
  const container = elements.graphGrid;
  const statusEl = elements.graphStatus;
  if (!container || !statusEl) return;

  container.innerHTML = '';
  if (!tasks.length) {
    statusEl.textContent = 'No tasks yet—add some to visualize dependencies.';
    return;
  }

  const dependentsMap = buildDependentsMap(tasks);
  const { cycleNodes, cycles } = analyzeCycles(tasks);

  if (cycles.length) {
    const cycleList = cycles.map((cycle) => cycle.join(' → ')).join(' | ');
    statusEl.innerHTML = `<span style="color: var(--danger); font-weight: 600;">Cycle detected:</span> ${cycleList}`;
  } else {
    statusEl.textContent = 'No cycles detected. Ready for smooth execution.';
  }

  tasks.forEach((task) => {
    const article = document.createElement('article');
    article.className = `graph-node${cycleNodes.has(task.task_id) ? ' cycle' : ''}`;

    const header = document.createElement('header');
    const title = document.createElement('h4');
    title.textContent = task.task_id;
    const badge = document.createElement('span');
    badge.className = 'badge';
    badge.textContent = cycleNodes.has(task.task_id) ? 'In cycle' : 'Healthy';
    header.appendChild(title);
    header.appendChild(badge);

    const list = document.createElement('ul');
    const dependencies = task.dependencies || [];
    const depsText = dependencies.length
      ? `Depends on ${dependencies.join(', ')}`
      : 'No direct dependencies';
    const dependents = dependentsMap[task.task_id] || [];
    const blockersText = dependents.length
      ? `Unblocks ${dependents.join(', ')}`
      : 'No downstream blockers';
    list.innerHTML = `<li>${depsText}</li><li>${blockersText}</li>`;

    article.appendChild(header);
    article.appendChild(list);
    container.appendChild(article);
  });
}

async function fetchTasks(showStatus = false) {
  try {
    if (showStatus) setStatus('Refreshing tasks...', 'neutral');
    const response = await fetch(API_ENDPOINTS.tasks);
    if (!response.ok) throw new Error('Unable to fetch persisted tasks.');
    state.tasks = await response.json();
    renderTasks();
    updateStats();
    renderDependencyGraph(state.tasks);
    renderMatrix(state.tasks);
    if (showStatus) setStatus('Tasks synced with database.', 'success');
  } catch (error) {
    setStatus(error.message, 'error');
  }
}

async function persistTask(task) {
  const response = await fetch(API_ENDPOINTS.tasks, {
    method: 'POST',
    headers: buildHeaders(),
    body: JSON.stringify(task),
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(
      payload.dependencies || payload.task_id || payload.detail || 'Could not save task.'
    );
  }
  return payload;
}

async function deleteTask(id) {
  try {
    const response = await fetch(`${API_ENDPOINTS.tasks}${id}/`, {
      method: 'DELETE',
      headers: buildHeaders(),
    });
    if (!response.ok) throw new Error('Unable to delete task.');
    await fetchTasks();
    setStatus('Task deleted.', 'success');
  } catch (error) {
    setStatus(error.message, 'error');
  }
}

async function deleteAllTasks() {
  if (!state.tasks.length) {
    setStatus('No tasks to delete.', 'neutral');
    return;
  }
  try {
    setStatus('Deleting all tasks...', 'neutral');
    const snapshot = [...state.tasks];
    for (const task of snapshot) {
      await fetch(`${API_ENDPOINTS.tasks}${task.id}/`, {
        method: 'DELETE',
        headers: buildHeaders(),
      });
    }
    state.tasks = [];
    renderTasks();
    updateStats();
    renderDependencyGraph(state.tasks);
    renderMatrix(state.tasks);
    setStatus('All tasks removed from the database.', 'success');
  } catch (error) {
    setStatus(error.message, 'error');
  }
}

function buildHeaders() {
  return {
    'Content-Type': 'application/json',
    ...(getCookie('csrftoken') ? { 'X-CSRFToken': getCookie('csrftoken') } : {}),
  };
}

async function analyzeTasks() {
  if (!state.tasks.length) {
    setStatus('Add tasks to the database before analyzing.', 'error');
    return;
  }
  setStatus('Analyzing tasks...', 'neutral');
  try {
    const payload = await postJSON(API_ENDPOINTS.analyze, {
      strategy: elements.strategySelect.value,
      tasks: state.tasks.map((task) => ({
        task_id: task.task_id,
        title: task.title,
        due_date: task.due_date,
        estimated_hours: task.estimated_hours,
        importance: task.importance,
        dependencies: task.dependencies,
      })),
    });
    state.analysisId = payload.analysis_id;
    state.feedback = new Set();
    state.lastAnalysis = {
      strategy: payload.strategy,
      generated_at: new Date().toISOString(),
    };
    renderResults(payload.tasks);
    renderAnalysisMeta();
    setStatus(
      `Analysis complete using ${payload.strategy.replace('_', ' ')}.`,
      'success'
    );
  } catch (error) {
    setStatus(error.message, 'error');
  }
}

async function fetchSuggestions() {
  if (!state.analysisId) {
    setStatus('Analyze tasks first to receive suggestions.', 'error');
    return;
  }

  setStatus('Finding top tasks...', 'neutral');
  try {
    const response = await fetch(
      `${API_ENDPOINTS.suggest}?analysis_id=${state.analysisId}`
    );
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.detail || 'Unable to fetch suggestions.');
    }
    renderResults(payload.tasks);
    state.lastAnalysis = {
      strategy: 'Top suggestions',
      generated_at: payload.generated_at,
    };
    renderAnalysisMeta();
    setStatus('Here are your top 3 tasks for today.', 'success');
  } catch (error) {
    setStatus(error.message, 'error');
  }
}

function priorityChip(score) {
  if (score >= 80) return { label: 'High priority', className: 'high' };
  if (score >= 60) return { label: 'Medium priority', className: 'medium' };
  return { label: 'Quick win', className: 'low' };
}

function renderResults(results = []) {
  const container = elements.resultsGrid;
  container.innerHTML = '';

  if (!results.length) {
    container.innerHTML =
      '<p class="hint">No analysis results yet. Submit tasks to see insights.</p>';
    return;
  }

  results.forEach((entry) => {
    const node = elements.resultTemplate.content.cloneNode(true);
    node.querySelector('h3').textContent = `${entry.task_id} · ${entry.title}`;
    node.querySelector('.score').textContent = `Score: ${entry.score}`;
    const chipMeta = priorityChip(entry.score);
    const chipEl = node.querySelector('.chip');
    chipEl.textContent = chipMeta.label;
    chipEl.classList.add(chipMeta.className);

    const details = node.querySelector('.result-card__details');
    const items = [
      entry.due_date ? `Due ${formatDate(entry.due_date)}` : 'No due date provided',
      `${entry.estimated_hours}h effort`,
      `Importance ${entry.importance}/10`,
      entry.dependencies.length
        ? `Blocks: ${entry.dependencies.join(', ')}`
        : 'No dependencies',
    ];
    items.forEach((text) => {
      const li = document.createElement('li');
      li.textContent = text;
      details.appendChild(li);
    });

    node.querySelector('.explanation').textContent = entry.explanation;

    const signals = node.querySelector('.result-card__signals');
    const metrics = [
      { label: 'Urgency', value: entry.urgency_component ?? 0 },
      { label: 'Importance', value: entry.importance_component ?? 0 },
      { label: 'Effort', value: entry.effort_component ?? 0 },
      { label: 'Dependencies', value: entry.dependency_component ?? 0 },
    ];
    metrics.forEach((metric) => {
      const span = document.createElement('span');
      span.className = 'pill';
      span.textContent = `${metric.label} ${(metric.value * 100).toFixed(0)}%`;
      signals.appendChild(span);
    });

    const actionButtons = node.querySelectorAll('[data-feedback]');
    actionButtons.forEach((button) => {
      const helpful = button.dataset.feedback === 'helpful';
      button.addEventListener('click', () =>
        submitFeedback(entry.task_id, helpful, button)
      );
    });

    container.appendChild(node);
  });
}

function renderAnalysisMeta() {
  if (!elements.analysisMeta) return;
  if (!state.lastAnalysis) {
    elements.analysisMeta.textContent = 'No analysis run yet.';
    return;
  }
  const { strategy, generated_at } = state.lastAnalysis;
  const timestamp = new Date(generated_at).toLocaleString();
  elements.analysisMeta.textContent = `Last run: ${strategy} • ${timestamp}`;
}

async function submitFeedback(taskId, helpful, button) {
  if (!state.analysisId) {
    setStatus('Run an analysis before leaving feedback.', 'error');
    return;
  }
  const key = `${state.analysisId}:${taskId}`;
  if (state.feedback.has(key)) {
    setStatus('Thanks! Feedback already recorded for this task.', 'neutral');
    return;
  }
  const actionGroup = button.closest('.result-card__actions');
  actionGroup?.querySelectorAll('button').forEach((btn) => (btn.disabled = true));
  try {
    const response = await fetch(API_ENDPOINTS.feedback, {
      method: 'POST',
      headers: buildHeaders(),
      body: JSON.stringify({
        analysis_id: state.analysisId,
        task_id: taskId,
        helpful,
      }),
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.detail || 'Unable to record feedback.');
    }
    state.feedback.add(key);
    setStatus(payload.detail || 'Feedback recorded.', 'success');
  } catch (error) {
    actionGroup?.querySelectorAll('button').forEach((btn) => (btn.disabled = false));
    setStatus(error.message, 'error');
  }
}

async function importBulkTasks() {
  if (!elements.bulkInput.value.trim()) {
    setStatus('Paste a JSON array first.', 'error');
    return;
  }
  try {
    const content = JSON.parse(elements.bulkInput.value);
    if (!Array.isArray(content)) {
      throw new Error('Bulk payload must be an array.');
    }
    for (const task of content) {
      await persistTask({
        task_id: task.task_id,
        title: task.title,
        due_date: task.due_date ?? null,
        estimated_hours: Number(task.estimated_hours),
        importance: Number(task.importance),
        dependencies: task.dependencies ?? [],
      });
    }
    await fetchTasks();
    setStatus(`Imported ${content.length} task(s).`, 'success');
  } catch (error) {
    setStatus(`Invalid JSON: ${error.message}`, 'error');
  }
}

async function loadSampleData() {
  try {
    await deleteAllTasks();
    for (const task of SAMPLE_TASKS) {
      await persistTask(task);
    }
    await fetchTasks();
    setStatus('Sample tasks loaded into the database.', 'success');
  } catch (error) {
    setStatus(error.message, 'error');
  }
}

async function resetWorkspace() {
  await deleteAllTasks();
  state.analysisId = null;
  state.lastAnalysis = null;
  state.feedback = new Set();
  elements.bulkInput.value = '';
  elements.resultsGrid.innerHTML = '';
  renderAnalysisMeta();
}

function renderMatrix(tasks) {
  const container = elements.matrixGrid;
  if (!container) return;
  container.innerHTML = '';
  const quadrants = {
    do: [],
    schedule: [],
    delegate: [],
    eliminate: [],
  };

  tasks.forEach((task) => {
    const urgent = isUrgent(task.due_date);
    if (urgent && task.importance >= 7) {
      quadrants.do.push(task);
    } else if (!urgent && task.importance >= 7) {
      quadrants.schedule.push(task);
    } else if (urgent && task.importance < 7) {
      quadrants.delegate.push(task);
    } else {
      quadrants.eliminate.push(task);
    }
  });

  const layout = [
    { key: 'do', title: 'Do (Urgent & Important)' },
    { key: 'delegate', title: 'Delegate (Urgent, Less Important)' },
    { key: 'schedule', title: 'Schedule (Important, Not Urgent)' },
    { key: 'eliminate', title: 'Defer (Not Urgent & Less Important)' },
  ];

  layout.forEach((slot) => {
    const cell = document.createElement('div');
    cell.className = `matrix-cell matrix-cell--${slot.key}`;
    const heading = document.createElement('h4');
    heading.textContent = slot.title;
    cell.appendChild(heading);

    const tags = document.createElement('div');
    tags.className = 'matrix-tags';
    if (!quadrants[slot.key].length) {
      const empty = document.createElement('span');
      empty.textContent = '—';
      tags.appendChild(empty);
    } else {
      quadrants[slot.key].forEach((task) => {
        const badge = document.createElement('span');
        badge.textContent = task.task_id;
        tags.appendChild(badge);
      });
    }

    cell.appendChild(tags);
    container.appendChild(cell);
  });
}

async function handleFormSubmit(event) {
  event.preventDefault();
  const task = serializeForm(elements.form);
  try {
    await persistTask(task);
    elements.form.reset();
    await fetchTasks();
    setStatus(`Saved ${task.task_id}.`, 'success');
  } catch (error) {
    setStatus(error.message, 'error');
  }
}

async function postJSON(url, body) {
  const response = await fetch(url, {
    method: 'POST',
    headers: buildHeaders(),
    body: JSON.stringify(body),
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.detail || 'Something went wrong.');
  }
  return payload;
}

async function initialize() {
  await fetchTasks();
  renderAnalysisMeta();

  elements.form.addEventListener('submit', handleFormSubmit);
  elements.analyzeButton.addEventListener('click', analyzeTasks);
  elements.suggestButton.addEventListener('click', fetchSuggestions);
  elements.importButton.addEventListener('click', importBulkTasks);
  elements.loadSampleButton.addEventListener('click', loadSampleData);
  elements.resetButton.addEventListener('click', resetWorkspace);
  elements.refreshButton.addEventListener('click', () => fetchTasks(true));
  elements.clearDbButton.addEventListener('click', deleteAllTasks);
}

document.addEventListener('DOMContentLoaded', initialize);

