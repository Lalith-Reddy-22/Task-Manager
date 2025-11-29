/**
 * Smart Task Analyzer - Frontend JavaScript
 * 
 * Features:
 * - Task form management & JSON input
 * - API communication with Django backend
 * - Eisenhower Matrix visualization
 * - Dependency Graph with circular detection
 * - Learning System with feedback
 * - Date Intelligence display
 */

// ===========================================
// State Management
// ===========================================

let tasks = [];
let taskIdCounter = 1;
let currentWeights = { urgency: 1.0, importance: 1.0, effort: 1.0, dependency: 1.0 };

// ===========================================
// DOM Elements
// ===========================================

const elements = {
    // Mode Toggle
    modeButtons: document.querySelectorAll('.mode-btn'),
    formMode: document.getElementById('formMode'),
    jsonMode: document.getElementById('jsonMode'),

    // Form Elements
    taskForm: document.getElementById('taskForm'),
    taskTitle: document.getElementById('taskTitle'),
    dueDate: document.getElementById('dueDate'),
    importance: document.getElementById('importance'),
    importanceValue: document.getElementById('importanceValue'),
    estimatedHours: document.getElementById('estimatedHours'),
    dependencies: document.getElementById('dependencies'),

    // Task List
    taskList: document.getElementById('taskList'),
    taskCount: document.getElementById('taskCount'),

    // JSON Input
    jsonInput: document.getElementById('jsonInput'),
    loadJsonBtn: document.getElementById('loadJsonBtn'),

    // Controls
    strategy: document.getElementById('strategy'),
    useDateIntelligence: document.getElementById('useDateIntelligence'),
    useLearning: document.getElementById('useLearning'),
    analyzeBtn: document.getElementById('analyzeBtn'),
    suggestBtn: document.getElementById('suggestBtn'),
    clearBtn: document.getElementById('clearBtn'),
    resetLearningBtn: document.getElementById('resetLearningBtn'),
    eisenhowerBtn: document.getElementById('eisenhowerBtn'),
    dependencyBtn: document.getElementById('dependencyBtn'),

    // Results
    resultsContainer: document.getElementById('resultsContainer'),
    learningWeights: document.getElementById('learningWeights'),

    // Modals
    eisenhowerModal: document.getElementById('eisenhowerModal'),
    eisenhowerGrid: document.getElementById('eisenhowerGrid'),
    closeEisenhower: document.getElementById('closeEisenhower'),
    dependencyModal: document.getElementById('dependencyModal'),
    dependencyGraph: document.getElementById('dependencyGraph'),
    cycleWarning: document.getElementById('cycleWarning'),
    closeDependency: document.getElementById('closeDependency'),

    // Toast
    toast: document.getElementById('toast')
};

// ===========================================
// Initialization
// ===========================================

document.addEventListener('DOMContentLoaded', () => {
    initializeApp();
});

function initializeApp() {
    const today = new Date().toISOString().split('T')[0];
    elements.dueDate.value = today;
    elements.dueDate.min = '1900-01-01';

    setupEventListeners();
    loadSampleTasks();
}

function setupEventListeners() {
    // Mode toggle
    elements.modeButtons.forEach(btn => {
        btn.addEventListener('click', () => switchMode(btn.dataset.mode));
    });

    // Form submission
    elements.taskForm.addEventListener('submit', handleFormSubmit);

    // Importance slider
    elements.importance.addEventListener('input', (e) => {
        elements.importanceValue.textContent = e.target.value;
    });

    // JSON input
    elements.loadJsonBtn.addEventListener('click', handleJsonLoad);

    // Action buttons
    elements.analyzeBtn.addEventListener('click', handleAnalyze);
    elements.suggestBtn.addEventListener('click', handleSuggest);
    elements.clearBtn.addEventListener('click', clearResults);
    elements.resetLearningBtn.addEventListener('click', handleResetLearning);

    // View buttons
    elements.eisenhowerBtn.addEventListener('click', handleEisenhowerView);
    elements.dependencyBtn.addEventListener('click', handleDependencyView);

    // Modal close buttons
    elements.closeEisenhower.addEventListener('click', () => {
        elements.eisenhowerModal.classList.add('hidden');
    });
    elements.closeDependency.addEventListener('click', () => {
        elements.dependencyModal.classList.add('hidden');
    });

    // Close modals on outside click
    elements.eisenhowerModal.addEventListener('click', (e) => {
        if (e.target === elements.eisenhowerModal) {
            elements.eisenhowerModal.classList.add('hidden');
        }
    });
    elements.dependencyModal.addEventListener('click', (e) => {
        if (e.target === elements.dependencyModal) {
            elements.dependencyModal.classList.add('hidden');
        }
    });
}

// ===========================================
// Mode Switching
// ===========================================

function switchMode(mode) {
    elements.modeButtons.forEach(btn => {
        btn.classList.toggle('active', btn.dataset.mode === mode);
    });

    elements.formMode.classList.toggle('active', mode === 'form');
    elements.jsonMode.classList.toggle('active', mode === 'json');
}

// ===========================================
// Task Management
// ===========================================

function handleFormSubmit(e) {
    e.preventDefault();

    const task = {
        id: taskIdCounter++,
        title: elements.taskTitle.value.trim(),
        due_date: elements.dueDate.value,
        importance: parseInt(elements.importance.value),
        estimated_hours: parseInt(elements.estimatedHours.value),
        dependencies: parseDependencies(elements.dependencies.value)
    };

    if (!task.title) {
        showToast('Please enter a task title', 'error');
        return;
    }

    tasks.push(task);
    renderTaskList();
    resetForm();
    showToast('Task added successfully', 'success');
}

function parseDependencies(value) {
    if (!value.trim()) return [];
    return value.split(',')
        .map(id => parseInt(id.trim()))
        .filter(id => !isNaN(id));
}

function removeTask(id) {
    tasks = tasks.filter(t => t.id !== id);
    renderTaskList();
}

function renderTaskList() {
    elements.taskList.innerHTML = '';
    elements.taskCount.textContent = `${tasks.length} task${tasks.length !== 1 ? 's' : ''}`;

    tasks.forEach(task => {
        const li = document.createElement('li');
        li.className = 'task-list-item';
        const depsText = task.dependencies.length > 0 ? ` • Deps: [${task.dependencies.join(', ')}]` : '';
        li.innerHTML = `
            <div class="task-info">
                <span class="task-title">[${task.id}] ${escapeHtml(task.title)}</span>
                <span class="task-meta">📅 ${task.due_date} • ⭐ ${task.importance}/10 • ⏱️ ${task.estimated_hours}h${depsText}</span>
            </div>
            <button class="btn btn-remove" onclick="removeTask(${task.id})">&times;</button>
        `;
        elements.taskList.appendChild(li);
    });
}

function resetForm() {
    elements.taskTitle.value = '';
    elements.importance.value = 5;
    elements.importanceValue.textContent = '5';
    elements.estimatedHours.value = 2;
    elements.dependencies.value = '';
    elements.taskTitle.focus();
}

// ===========================================
// JSON Input Handling
// ===========================================

function handleJsonLoad() {
    try {
        const jsonTasks = JSON.parse(elements.jsonInput.value);

        if (!Array.isArray(jsonTasks)) {
            throw new Error('Input must be an array of tasks');
        }

        tasks = jsonTasks.map((task, index) => ({
            id: task.id || taskIdCounter++,
            title: task.title || `Task ${index + 1}`,
            due_date: task.due_date || new Date().toISOString().split('T')[0],
            importance: task.importance || 5,
            estimated_hours: task.estimated_hours || 2,
            dependencies: task.dependencies || []
        }));

        // Update taskIdCounter to avoid collisions
        const maxId = Math.max(...tasks.map(t => t.id), 0);
        taskIdCounter = maxId + 1;

        renderTaskList();
        switchMode('form');
        showToast(`Loaded ${tasks.length} tasks from JSON`, 'success');
    } catch (error) {
        showToast(`JSON Error: ${error.message}`, 'error');
    }
}

// ===========================================
// API Calls
// ===========================================

async function handleAnalyze() {
    if (tasks.length === 0) {
        showToast('Please add some tasks first', 'error');
        return;
    }

    elements.analyzeBtn.disabled = true;
    elements.analyzeBtn.innerHTML = '<span>Analyzing...</span>';

    try {
        const response = await fetch('/api/tasks/analyze/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                tasks: tasks,
                strategy: elements.strategy.value,
                use_date_intelligence: elements.useDateIntelligence.checked,
                use_learning: elements.useLearning.checked
            })
        });

        const data = await response.json();

        if (data.success) {
            if (data.learning_weights) {
                updateWeightsDisplay(data.learning_weights);
            }
            renderAnalysisResults(data);
            showToast('Analysis complete!', 'success');
        } else {
            showToast(data.error || 'Analysis failed', 'error');
        }
    } catch (error) {
        console.error('Error:', error);
        showToast('Failed to connect to server. Is Django running?', 'error');
    } finally {
        elements.analyzeBtn.disabled = false;
        elements.analyzeBtn.innerHTML = '<span>Analyze Tasks</span>';
    }
}

async function handleSuggest() {
    if (tasks.length === 0) {
        showToast('Please add some tasks first', 'error');
        return;
    }

    elements.suggestBtn.disabled = true;
    elements.suggestBtn.innerHTML = '<span>Getting suggestions...</span>';

    try {
        const response = await fetch('/api/tasks/suggest/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ tasks: tasks, count: 3 })
        });

        const data = await response.json();

        if (data.success) {
            if (data.learning_weights) {
                updateWeightsDisplay(data.learning_weights);
            }
            renderSuggestions(data);
            showToast('Suggestions ready!', 'success');
        } else {
            showToast(data.error || 'Failed to get suggestions', 'error');
        }
    } catch (error) {
        console.error('Error:', error);
        showToast('Failed to connect to server. Is Django running?', 'error');
    } finally {
        elements.suggestBtn.disabled = false;
        elements.suggestBtn.innerHTML = '<span>Get Suggestions</span>';
    }
}

async function handleEisenhowerView() {
    if (tasks.length === 0) {
        showToast('Please add some tasks first', 'error');
        return;
    }

    try {
        const response = await fetch('/api/tasks/eisenhower/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ tasks: tasks })
        });

        const data = await response.json();

        if (data.success) {
            renderEisenhowerMatrix(data.matrix);
            elements.eisenhowerModal.classList.remove('hidden');
        } else {
            showToast(data.error || 'Failed to load Eisenhower Matrix', 'error');
        }
    } catch (error) {
        console.error('Error:', error);
        showToast('Failed to connect to server', 'error');
    }
}

async function handleDependencyView() {
    if (tasks.length === 0) {
        showToast('Please add some tasks first', 'error');
        return;
    }

    try {
        const response = await fetch('/api/tasks/dependencies/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ tasks: tasks })
        });

        const data = await response.json();

        if (data.success) {
            renderDependencyGraph(data);
            elements.dependencyModal.classList.remove('hidden');
        } else {
            showToast(data.error || 'Failed to load dependency graph', 'error');
        }
    } catch (error) {
        console.error('Error:', error);
        showToast('Failed to connect to server', 'error');
    }
}

async function handleResetLearning() {
    try {
        const response = await fetch('/api/tasks/feedback/', {
            method: 'DELETE'
        });

        const data = await response.json();

        if (data.success) {
            updateWeightsDisplay(data.weights);
            showToast('Learning system reset to defaults', 'success');
        } else {
            showToast(data.error || 'Failed to reset learning', 'error');
        }
    } catch (error) {
        console.error('Error:', error);
        showToast('Failed to reset learning system', 'error');
    }
}

async function submitFeedback(task, wasHelpful) {
    try {
        const response = await fetch('/api/tasks/feedback/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                task: task,
                was_helpful: wasHelpful,
                type: 'suggestion'
            })
        });

        const data = await response.json();

        if (data.success) {
            updateWeightsDisplay(data.new_weights);
            showToast(wasHelpful ? 'Thanks! We\'ll prioritize similar tasks.' : 'Got it! We\'ll adjust our suggestions.', 'success');
        }
    } catch (error) {
        console.error('Error submitting feedback:', error);
    }
}

// ===========================================
// Results Rendering
// ===========================================

function updateWeightsDisplay(weights) {
    currentWeights = weights;
    elements.learningWeights.classList.remove('hidden');

    const updateWeight = (id, value) => {
        const el = document.getElementById(id);
        el.textContent = value.toFixed(2);
        el.classList.remove('adjusted-up', 'adjusted-down');
        if (value > 1.05) el.classList.add('adjusted-up');
        else if (value < 0.95) el.classList.add('adjusted-down');
    };

    updateWeight('weightUrgency', weights.urgency || 1.0);
    updateWeight('weightImportance', weights.importance || 1.0);
    updateWeight('weightEffort', weights.effort || 1.0);
    updateWeight('weightDependency', weights.dependency || 1.0);
}

function renderAnalysisResults(data) {
    const { tasks: sortedTasks, strategy, count } = data;

    const cycleCount = sortedTasks.filter(t => t.dependency_info?.in_cycle).length;

    let html = `
        <div class="summary-card">
            <h3>📊 Analysis Summary</h3>
            <p>Analyzed ${count} tasks using "${getStrategyLabel(strategy)}" strategy.</p>
            <div class="summary-stats">
                <div class="stat">
                    <div class="stat-value">${sortedTasks.filter(t => t.is_overdue).length}</div>
                    <div class="stat-label">Overdue</div>
                </div>
                <div class="stat">
                    <div class="stat-value">${sortedTasks.filter(t => t.status_label === 'CRITICAL').length}</div>
                    <div class="stat-label">Critical</div>
                </div>
                <div class="stat">
                    <div class="stat-value">${sortedTasks.filter(t => t.status_label === 'HIGH').length}</div>
                    <div class="stat-label">High</div>
                </div>
                ${cycleCount > 0 ? `
                <div class="stat">
                    <div class="stat-value" style="color: var(--priority-critical)">${cycleCount}</div>
                    <div class="stat-label">Circular Deps</div>
                </div>
                ` : ''}
            </div>
        </div>
        <div class="task-cards">
    `;

    sortedTasks.forEach((task, index) => {
        html += renderTaskCard(task, index + 1);
    });

    html += '</div>';
    elements.resultsContainer.innerHTML = html;
}

function renderSuggestions(data) {
    const { suggestions, summary, total_tasks, overdue_count, critical_count, cycle_count } = data;

    let html = `
        <div class="summary-card">
            <h3>💡 Today's Focus</h3>
            <p>${summary}</p>
            <div class="summary-stats">
                <div class="stat">
                    <div class="stat-value">${total_tasks}</div>
                    <div class="stat-label">Total Tasks</div>
                </div>
                <div class="stat">
                    <div class="stat-value">${overdue_count}</div>
                    <div class="stat-label">Overdue</div>
                </div>
                <div class="stat">
                    <div class="stat-value">${critical_count}</div>
                    <div class="stat-label">Critical</div>
                </div>
                ${cycle_count > 0 ? `
                <div class="stat">
                    <div class="stat-value" style="color: var(--priority-critical)">${cycle_count}</div>
                    <div class="stat-label">Circular</div>
                </div>
                ` : ''}
            </div>
        </div>
        <h3 style="margin-bottom: 1rem; color: var(--accent-primary);">🎯 Top ${suggestions.length} Priorities</h3>
        <div class="task-cards">
    `;

    suggestions.forEach(suggestion => {
        const task = suggestion.task;
        html += `
            <div class="task-card suggestion-card priority-${task.status_label.toLowerCase()}">
                <div class="task-card-header">
                    <div style="display: flex; align-items: center;">
                        <div class="suggestion-rank">${suggestion.rank}</div>
                        <h4 class="task-card-title">${escapeHtml(task.title)}</h4>
                    </div>
                    <div class="task-card-score">
                        Score: <span class="score-value">${task.score}</span>
                    </div>
                </div>
                <div class="task-card-meta">
                    ${renderMetaItems(task)}
                </div>
                <div class="suggestion-explanation">
                    ${suggestion.explanation}
                </div>
                <div class="feedback-buttons">
                    <button class="feedback-btn helpful" onclick='submitFeedback(${JSON.stringify(task).replace(/'/g, "\\'")}, true)'>
                        👍 Helpful
                    </button>
                    <button class="feedback-btn not-helpful" onclick='submitFeedback(${JSON.stringify(task).replace(/'/g, "\\'")}, false)'>
                        👎 Not Helpful
                    </button>
                </div>
            </div>
        `;
    });

    html += '</div>';
    elements.resultsContainer.innerHTML = html;
}

function renderTaskCard(task, rank) {
    const priorityClass = task.status_label.toLowerCase();
    const inCycle = task.dependency_info?.in_cycle;

    return `
        <div class="task-card priority-${priorityClass} ${inCycle ? 'in-cycle' : ''}" style="animation-delay: ${rank * 0.05}s">
            <div class="task-card-header">
                <h4 class="task-card-title">#${rank}. ${escapeHtml(task.title)}</h4>
                <div class="task-card-score">
                    Score: <span class="score-value">${task.score}</span>
                </div>
            </div>
            <div class="task-card-meta">
                ${renderMetaItems(task)}
            </div>
            <div class="task-card-badges">
                ${renderBadges(task)}
            </div>
            ${task.eisenhower ? `
            <div class="task-card-eisenhower" style="margin-top: var(--space-sm);">
                <span class="badge" style="background: ${task.eisenhower.color}20; color: ${task.eisenhower.color}; border: 1px solid ${task.eisenhower.color}40;">
                    ${task.eisenhower.quadrant}: ${task.eisenhower.label}
                </span>
            </div>
            ` : ''}
        </div>
    `;
}

function renderMetaItems(task) {
    let items = [];

    if (task.due_date) {
        const dateContext = task.date_context || '';
        const isWeekendWarning = dateContext.includes('non-working') || dateContext.includes('after break');
        items.push(`
            <span class="meta-item">
                <span class="meta-icon">📅</span> ${task.due_date}
                ${dateContext ? `<span class="date-context ${isWeekendWarning ? 'weekend-warning' : ''}">${dateContext}</span>` : ''}
            </span>
        `);
    }

    items.push(`<span class="meta-item"><span class="meta-icon">⭐</span> Importance: ${task.importance || 5}/10</span>`);
    items.push(`<span class="meta-item"><span class="meta-icon">⏱️</span> ${task.estimated_hours || 2}h estimated</span>`);

    const depInfo = task.dependency_info;
    if (depInfo && depInfo.blocking_count > 0) {
        items.push(`<span class="meta-item"><span class="meta-icon">🔗</span> Blocks ${depInfo.blocking_count} task(s)</span>`);
    }

    return items.join('');
}

function renderBadges(task) {
    let badges = [];

    // Status badge
    const statusClass = task.status_label.toLowerCase();
    badges.push(`<span class="badge badge-${statusClass}">${task.status_label}</span>`);

    // Overdue badge
    if (task.is_overdue) {
        badges.push(`<span class="badge badge-overdue">⚠️ OVERDUE</span>`);
    }

    // Circular dependency badge
    if (task.dependency_info?.in_cycle) {
        badges.push(`<span class="badge badge-cycle">🔄 CIRCULAR DEP</span>`);
    }

    // Quick win badge
    if (task.estimated_hours && task.estimated_hours < 2) {
        badges.push(`<span class="badge badge-quick">⚡ Quick Win</span>`);
    }

    return badges.join('');
}

// ===========================================
// Eisenhower Matrix Rendering
// ===========================================

function renderEisenhowerMatrix(matrix) {
    const quadrants = ['Q1', 'Q2', 'Q3', 'Q4'];

    let html = '';

    quadrants.forEach(q => {
        const quadrant = matrix[q];
        const qClass = q.toLowerCase();

        html += `
            <div class="eisenhower-quadrant ${qClass}">
                <div class="quadrant-header">
                    <span class="quadrant-title">${quadrant.label}</span>
                    <span class="quadrant-count">${quadrant.count}</span>
                </div>
                <div class="quadrant-description">${quadrant.description}</div>
                <div class="quadrant-tasks">
        `;

        quadrant.tasks.forEach(task => {
            html += `
                <div class="quadrant-task">
                    <div class="quadrant-task-title">${escapeHtml(task.title)}</div>
                    <div class="quadrant-task-meta">
                        Score: ${task.score} • ${task.date_context || `${task.days_until_due} days`}
                    </div>
                </div>
            `;
        });

        if (quadrant.tasks.length === 0) {
            html += `<div class="quadrant-task" style="color: var(--text-muted); text-align: center;">No tasks</div>`;
        }

        html += `
                </div>
            </div>
        `;
    });

    elements.eisenhowerGrid.innerHTML = html;
}

// ===========================================
// Dependency Graph Rendering
// ===========================================

function renderDependencyGraph(data) {
    const { nodes, edges, cycles, has_cycles } = data;

    // Show/hide cycle warning
    if (has_cycles) {
        elements.cycleWarning.classList.remove('hidden');
        elements.cycleWarning.innerHTML = `
            <span>⚠️ Circular dependencies detected! Cycles: ${cycles.map(c => c.join(' → ')).join('; ')}</span>
        `;
    } else {
        elements.cycleWarning.classList.add('hidden');
    }

    let html = '<div class="graph-container">';

    // Render nodes
    nodes.forEach(node => {
        html += `
            <div class="graph-node ${node.in_cycle ? 'in-cycle' : ''}">
                <div class="graph-node-title">${escapeHtml(node.title)}</div>
                <div class="graph-node-meta">
                    ID: ${node.id} • Depth: ${node.depth}
                    ${node.blocking_count > 0 ? `• Blocks: ${node.blocking_count}` : ''}
                </div>
                ${node.blocking_count > 0 ? `<div class="graph-node-badge">${node.blocking_count}</div>` : ''}
            </div>
        `;
    });

    html += '</div>';

    // Render edges
    if (edges.length > 0) {
        html += '<div class="graph-edges"><h4 style="margin-bottom: var(--space-sm); color: var(--text-secondary);">Dependencies:</h4>';

        edges.forEach(edge => {
            const fromNode = nodes.find(n => n.id === edge.from);
            const toNode = nodes.find(n => n.id === edge.to);

            html += `
                <div class="graph-edge ${edge.is_cycle ? 'cycle-edge' : ''}">
                    <span>${fromNode ? escapeHtml(fromNode.title) : edge.from}</span>
                    <span class="edge-arrow">→ depends on →</span>
                    <span>${toNode ? escapeHtml(toNode.title) : edge.to}</span>
                    ${edge.is_cycle ? '<span class="badge badge-cycle" style="margin-left: var(--space-sm);">🔄</span>' : ''}
                </div>
            `;
        });

        html += '</div>';
    }

    elements.dependencyGraph.innerHTML = html;
}

function clearResults() {
    elements.resultsContainer.innerHTML = `
        <div class="empty-state">
            <div class="empty-icon">◈</div>
            <h3>No results yet</h3>
            <p>Add some tasks and click "Analyze" to see your prioritized list.</p>
        </div>
    `;
    elements.learningWeights.classList.add('hidden');
}

// ===========================================
// Utility Functions
// ===========================================

function getStrategyLabel(strategy) {
    const labels = {
        'smart': '🧠 Smart (Balanced)',
        'deadline': '📅 Deadline Driven',
        'importance': '🔥 Importance First',
        'quick_wins': '⚡ Quick Wins',
        'eisenhower': '📊 Eisenhower Priority'
    };
    return labels[strategy] || strategy;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function showToast(message, type = 'info') {
    elements.toast.textContent = message;
    elements.toast.className = `toast show ${type}`;

    setTimeout(() => {
        elements.toast.className = 'toast';
    }, 3000);
}

// ===========================================
// Sample Data with Dependencies
// ===========================================

function loadSampleTasks() {
    const today = new Date();
    const formatDate = (daysFromNow) => {
        const date = new Date(today);
        date.setDate(date.getDate() + daysFromNow);
        return date.toISOString().split('T')[0];
    };

    tasks = [
        {
            id: 1,
            title: "Submit project proposal",
            due_date: formatDate(-2), // 2 days overdue
            importance: 9,
            estimated_hours: 2,
            dependencies: []
        },
        {
            id: 2,
            title: "Review code changes",
            due_date: formatDate(1), // Tomorrow
            importance: 7,
            estimated_hours: 1,
            dependencies: []
        },
        {
            id: 3,
            title: "Prepare presentation slides",
            due_date: formatDate(3),
            importance: 8,
            estimated_hours: 4,
            dependencies: [1] // Depends on proposal
        },
        {
            id: 4,
            title: "Team meeting notes",
            due_date: formatDate(0), // Today
            importance: 5,
            estimated_hours: 1,
            dependencies: []
        },
        {
            id: 5,
            title: "Update documentation",
            due_date: formatDate(7),
            importance: 4,
            estimated_hours: 3,
            dependencies: [3] // Depends on presentation
        },
        {
            id: 6,
            title: "Final review",
            due_date: formatDate(5), // Saturday
            importance: 8,
            estimated_hours: 2,
            dependencies: [3, 5] // Depends on presentation and docs
        }
    ];

    taskIdCounter = 7;
    renderTaskList();
}

// Make functions available globally
window.removeTask = removeTask;
window.submitFeedback = submitFeedback;
