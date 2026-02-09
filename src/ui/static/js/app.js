/**
 * E-S Framework - Knowledge Verification UI
 * 
 * Modes:
 * - verify: Check claims against research
 * - premises: Make hidden assumptions explicit  
 * - gaps: Find what's unknown about a topic
 * - explain: Step-by-step reasoning
 */

// ========================================
// Theme Toggle
// ========================================
function initTheme() {
    const savedTheme = localStorage.getItem('theme');
    const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;

    if (savedTheme === 'dark' || (!savedTheme && prefersDark)) {
        document.body.classList.add('dark');
        updateThemeUI(true);
    }
}

function toggleTheme() {
    const isDark = document.body.classList.toggle('dark');
    localStorage.setItem('theme', isDark ? 'dark' : 'light');
    updateThemeUI(isDark);
}

function updateThemeUI(isDark) {
    const sunIcon = document.getElementById('sun-icon');
    const moonIcon = document.getElementById('moon-icon');

    if (sunIcon && moonIcon) {
        sunIcon.style.display = isDark ? 'none' : 'block';
        moonIcon.style.display = isDark ? 'block' : 'none';
    }
}

// Initialize theme on page load
initTheme();

// ========================================
// Sidebar Toggle
// ========================================
function toggleSidebar() {
    const sidebar = document.getElementById('sidebar');
    sidebar.classList.toggle('open');
}

// ========================================
// History
// ========================================
// Session-scoped documents (cleared on page refresh)
let uploadedDocuments = [];
let sessionId = sessionStorage.getItem('sessionId') || generateSessionId();
sessionStorage.setItem('sessionId', sessionId);

function generateSessionId() {
    return 'session_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
}

async function loadHistory() {
    const historyList = document.getElementById('history-list');
    if (!historyList) return;

    try {
        const response = await fetch('/api/history?limit=15');
        const data = await response.json();

        if (data.audits && data.audits.length > 0) {
            historyList.innerHTML = data.audits.map(audit => `
                <div class="history-item" data-id="${audit.id}">
                    <div class="history-item-content" onclick="showHistoryItem('${audit.id}')">
                        <div class="history-item-query">${escapeHtml(audit.query || 'Untitled')}</div>
                        <div class="history-item-meta">
                            <span class="history-item-status ${audit.success ? '' : 'failed'}">
                                ${audit.success ? 'Verified' : 'Unverified'}
                            </span>
                            <span>${formatDate(audit.created_at)}</span>
                        </div>
                    </div>
                    <button class="history-delete-btn" onclick="deleteHistoryItem(event, '${audit.id}')" title="Delete">×</button>
                </div>
            `).join('');
        } else {
            historyList.innerHTML = '<div class="empty-state">No history yet</div>';
        }
    } catch (error) {
        historyList.innerHTML = '<div class="empty-state">Could not load history</div>';
    }
}

async function showHistoryItem(auditId) {
    try {
        const response = await fetch(`/api/history/${auditId}`);
        const data = await response.json();

        if (data.error) {
            addMessage('Could not load this analysis.', 'assistant');
            return;
        }

        // Close sidebar on mobile
        const sidebar = document.getElementById('sidebar');
        if (sidebar && window.innerWidth < 1024) {
            sidebar.classList.remove('open');
        }

        // Display the query as user message
        if (data.query) {
            addMessage(data.query, 'user');
        }

        // Display the result
        addResult(data);

    } catch (error) {
        console.error('Error loading history item:', error);
        addMessage('Could not load this analysis.', 'assistant');
    }
}

async function deleteHistoryItem(event, auditId) {
    event.stopPropagation();

    if (!confirm('Delete this analysis?')) return;

    try {
        const response = await fetch(`/api/history/${auditId}`, {
            method: 'DELETE'
        });

        if (response.ok) {
            // Remove from DOM
            const item = document.querySelector(`.history-item[data-id="${auditId}"]`);
            if (item) {
                item.remove();
            }

            // Check if list is empty
            const historyList = document.getElementById('history-list');
            if (historyList && historyList.children.length === 0) {
                historyList.innerHTML = '<div class="empty-state">No history yet</div>';
            }
        }
    } catch (error) {
        console.error('Error deleting history item:', error);
    }
}

function formatDate(timestamp) {
    if (!timestamp) return '';
    const date = new Date(timestamp);
    const now = new Date();
    const diff = now - date;

    if (diff < 60000) return 'Just now';
    if (diff < 3600000) return `${Math.floor(diff / 60000)}m ago`;
    if (diff < 86400000) return `${Math.floor(diff / 3600000)}h ago`;
    return date.toLocaleDateString();
}

// Load history on page load
document.addEventListener('DOMContentLoaded', loadHistory);

// ========================================
// File Attachment (Inline)
// ========================================
let attachedFiles = [];

function handleFileAttach(event) {
    const files = Array.from(event.target.files);
    if (files.length === 0) return;

    // Add files to attached list
    for (const file of files) {
        if (!attachedFiles.find(f => f.name === file.name)) {
            attachedFiles.push(file);
        }
    }

    updateAttachedFilesUI();
    updateSendButton();

    // Clear the input so same file can be selected again
    event.target.value = '';
}

function updateAttachedFilesUI() {
    const container = document.getElementById('attached-files');
    if (!container) return;

    if (attachedFiles.length === 0) {
        container.style.display = 'none';
        container.innerHTML = '';
        return;
    }

    container.style.display = 'flex';
    container.innerHTML = attachedFiles.map((file, index) => `
        <div class="attached-file">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                <polyline points="14 2 14 8 20 8"/>
            </svg>
            <span>${escapeHtml(file.name)}</span>
            <button type="button" class="remove-file" onclick="removeAttachedFile(${index})">×</button>
        </div>
    `).join('');
}

function removeAttachedFile(index) {
    attachedFiles.splice(index, 1);
    updateAttachedFilesUI();
    updateSendButton();
}

// ========================================
// Send Button Visibility
// ========================================
function updateSendButton() {
    const sendBtn = document.getElementById('send-btn');
    const messageInput = document.getElementById('message-input');

    if (!sendBtn || !messageInput) return;

    const hasText = messageInput.value.trim().length > 0;
    const hasFiles = attachedFiles.length > 0;

    if (hasText || hasFiles) {
        sendBtn.classList.remove('hidden');
    } else {
        sendBtn.classList.add('hidden');
    }
}

// ========================================
// Chat UI
// ========================================
const chatMessages = document.getElementById('chat-messages');
const messageInput = document.getElementById('message-input');
const sendBtn = document.getElementById('send-btn');

let isProcessing = false;
let currentMode = null;

// Mode prefixes for the backend
const modePrefixes = {
    verify: '[VERIFY] ',
    premises: '[PREMISES] ',
    gaps: '[GAPS] ',
    explain: '[EXPLAIN] ',
    analyze: '[ANALYZE] '
};

// Auto-resize textarea (larger max for paper pasting)
messageInput.addEventListener('input', () => {
    messageInput.style.height = 'auto';
    messageInput.style.height = Math.min(messageInput.scrollHeight, 400) + 'px';
});

function handleKeyDown(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        sendMessage(event);
    }
}

function setMode(mode) {
    currentMode = mode;
    const placeholders = {
        verify: 'Enter a claim to verify...',
        premises: 'Enter a statement to analyze its hidden premises...',
        gaps: 'Enter a topic to find research gaps...',
        explain: 'Enter something you want explained step-by-step...',
        analyze: 'Paste your paper or abstract here for full analysis...'
    };
    messageInput.placeholder = placeholders[mode] || 'Ask a question...';
    messageInput.focus();

    // Expand textarea for paper analysis mode
    if (mode === 'analyze') {
        messageInput.rows = 8;
    } else {
        messageInput.rows = 3;
    }
}

function handleModeChange(mode) {
    setMode(mode);
    // Update dropdown in case called programmatically
    const select = document.getElementById('mode-select');
    if (select && select.value !== mode) {
        select.value = mode;
    }
}

// Initialize with default mode
setMode('verify');

function useExample(element) {
    const text = element.textContent;
    messageInput.value = text;
    messageInput.focus();
    updateSendButton();
}

async function sendMessage(event) {
    event.preventDefault();

    let message = messageInput.value.trim();
    if (!message || isProcessing) return;

    // Auto-detect mode from message content
    const lowerMessage = message.toLowerCase();
    let detectedMode = 'verify'; // Default

    if (lowerMessage.includes('hidden premise') || lowerMessage.includes('assumption') || lowerMessage.includes('premises in')) {
        detectedMode = 'premises';
    } else if (lowerMessage.includes('research gap') || lowerMessage.includes('what don\'t we know') || lowerMessage.includes('what is unknown')) {
        detectedMode = 'gaps';
    } else if (lowerMessage.startsWith('why ') || lowerMessage.startsWith('how does') || lowerMessage.startsWith('explain')) {
        detectedMode = 'explain';
    } else if (message.length > 1500) {
        // Long text is likely a paper/abstract
        detectedMode = 'analyze';
    }

    // Add mode prefix for backend
    if (modePrefixes[detectedMode]) {
        message = modePrefixes[detectedMode] + message;
    }

    isProcessing = true;
    sendBtn.disabled = true;

    // Display user's message (original, without prefix)
    addMessage(messageInput.value.trim(), 'user');
    messageInput.value = '';
    messageInput.style.height = 'auto';

    const loadingEl = showLoading();

    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message })
        });

        const data = await response.json();
        loadingEl.remove();

        if (data.type === 'audit_result') {
            addResult(data);
        } else if (data.type === 'premise_analysis') {
            addPremiseAnalysis(data);
        } else if (data.type === 'gap_analysis') {
            addGapAnalysis(data);
        } else if (data.type === 'explanation') {
            addExplanation(data);
        } else if (data.type === 'paper_analysis') {
            addPaperAnalysis(data);
        } else if (data.type === 'error') {
            addMessage(data.content, 'assistant');
        } else {
            addMessage(data.content || 'Analysis complete.', 'assistant');
        }

    } catch (error) {
        loadingEl.remove();
        addMessage('Sorry, something went wrong. Please try again in a moment.', 'assistant');
    } finally {
        isProcessing = false;
        sendBtn.disabled = false;
        messageInput.focus();

        // Clear attached files after send
        attachedFiles = [];
        updateAttachedFilesUI();
        updateSendButton();
    }
}

function addMessage(content, sender) {
    const div = document.createElement('div');
    div.className = `message ${sender}`;
    div.innerHTML = formatText(content);
    appendToChat(div);
}

function addResult(data) {
    const div = document.createElement('div');
    div.className = 'message assistant';

    // Check if this is a philosophical debate
    const isDebate = data.claim_type === 'open_debate' || (data.positions && data.positions.length > 0);

    let statusText, statusClass;
    if (isDebate) {
        statusText = 'Open Debate';
        statusClass = 'debate';
    } else if (data.success && data.confidence >= 70) {
        statusText = 'Verified';
        statusClass = 'verified';
    } else if (data.confidence >= 40) {
        statusText = 'Partially Verified';
        statusClass = 'uncertain';
    } else {
        statusText = 'Needs More Research';
        statusClass = 'unverified';
    }

    let html = `
        <div class="result-card ${isDebate ? 'debate-result' : ''}">
            <div class="result-header">
                <div class="result-status">
                    <div class="status-dot ${statusClass}"></div>
                    <strong>${statusText}</strong>
                </div>
                ${!isDebate ? `<span class="confidence">${data.confidence}% confidence</span>` : '<span class="confidence">Ongoing philosophical debate</span>'}
            </div>
            <div class="result-body">
                <div class="result-section">
                    <p>${escapeHtml(data.content)}</p>
                </div>
    `;

    // PHILOSOPHICAL DEBATE: Show positions with full detail
    if (isDebate && data.positions && data.positions.length > 0) {
        html += `<div class="result-section debate-positions">
            <h4>Major Positions in This Debate</h4>`;

        for (const pos of data.positions) {
            html += `
                <div class="position-card">
                    <h5 class="position-name">${escapeHtml(pos.name || 'Position')}</h5>
                    <p class="position-idea">${escapeHtml(pos.core_idea || '')}</p>
                    ${pos.analogy ? `<p class="position-analogy"><em>Analogy:</em> ${escapeHtml(pos.analogy)}</p>` : ''}
                    ${pos.key_proponents && pos.key_proponents.length > 0 ?
                    `<p class="position-proponents"><strong>Key proponents:</strong> ${pos.key_proponents.map(p => escapeHtml(p)).join(', ')}</p>` : ''}
                    ${pos.supporting_arguments && pos.supporting_arguments.length > 0 ?
                    `<div class="position-arguments">
                            <strong>Arguments for:</strong>
                            <ul>${pos.supporting_arguments.map(a => `<li>${escapeHtml(a)}</li>`).join('')}</ul>
                        </div>` : ''}
                    ${pos.main_criticisms && pos.main_criticisms.length > 0 ?
                    `<div class="position-criticisms">
                            <strong>Criticisms:</strong>
                            <ul>${pos.main_criticisms.map(c => `<li>${escapeHtml(c)}</li>`).join('')}</ul>
                        </div>` : ''}
                </div>
            `;
        }
        html += `</div>`;

        // Recent developments
        if (data.recent_developments) {
            html += `
                <div class="result-section recent-developments">
                    <h4>Recent Developments</h4>
                    <p>${escapeHtml(data.recent_developments)}</p>
                </div>
            `;
        }

        // Why unresolved
        if (data.why_unresolved) {
            html += `
                <div class="result-section why-unresolved">
                    <h4>Why This Debate Continues</h4>
                    <p>${escapeHtml(data.why_unresolved)}</p>
                </div>
            `;
        }

        // Key terms
        if (data.key_terms && data.key_terms.length > 0) {
            html += `
                <div class="result-section key-terms">
                    <h4>Key Concepts</h4>
                    <div class="terms-list">
                        ${data.key_terms.map(t => `<span class="term-tag">${escapeHtml(t)}</span>`).join('')}
                    </div>
                </div>
            `;
        }

        // Further reading
        if (data.further_reading && data.further_reading.length > 0) {
            html += `
                <div class="result-section further-reading">
                    <h4>Further Exploration</h4>
                    <ul>
                        ${data.further_reading.map(r => `<li>${escapeHtml(r)}</li>`).join('')}
                    </ul>
                </div>
            `;
        }
    }

    // NON-DEBATE: Study quality note (new - shows evidence strength)
    if (!isDebate && data.study_quality_note) {
        html += `
            <div class="result-section study-quality">
                <span class="quality-label">Evidence Base:</span>
                <span class="quality-value">${escapeHtml(data.study_quality_note)}</span>
            </div>
        `;
    }

    // NON-DEBATE: Causal mechanism (explains A → B → C pathway)
    if (!isDebate && data.causal_mechanism && data.causal_mechanism !== 'Not a causal claim' && data.causal_mechanism !== 'Mechanism unknown') {
        html += `
            <div class="result-section mechanism-section">
                <h4>How It Works</h4>
                <p class="mechanism-chain">${escapeHtml(data.causal_mechanism)}</p>
            </div>
        `;
    }

    // Context comparison (new - what's being compared)
    if (data.context_comparison) {
        html += `
            <div class="result-section context-section">
                <h4>Key Context</h4>
                <p>${escapeHtml(data.context_comparison)}</p>
            </div>
        `;
    }

    // Why evidence is mixed (new - explains contradicting findings)
    if (data.why_evidence_mixed) {
        html += `
            <div class="result-section mixed-evidence-section">
                <h4>Why Evidence Appears Mixed</h4>
                <p>${escapeHtml(data.why_evidence_mixed)}</p>
            </div>
        `;
    }

    // Specific metrics (new - shows exact biomarkers/measurements)
    if (data.specific_metrics && data.specific_metrics.length > 0) {
        html += `
            <div class="result-section metrics-section">
                <h4>Key Measurements</h4>
                <div class="metrics-tags">
                    ${data.specific_metrics.map(m => `<span class="metric-tag">${escapeHtml(m)}</span>`).join('')}
                </div>
            </div>
        `;
    }

    // Show thinking process with phase explanations (improved)
    if (data.thinking_steps && data.thinking_steps.length > 0) {
        html += `
            <div class="result-section thinking-section">
                <h4>How I Reached This Conclusion</h4>
                <div class="phase-grid">
                    ${data.thinking_steps.map(step => `
                        <div class="phase-card">
                            <div class="phase-header">
                                <span class="phase-title">${escapeHtml(step.title || 'Phase')}</span>
                                <span class="phase-status ${getStatusClass(step.status)}">${escapeHtml(step.status || '')}</span>
                            </div>
                            <p class="phase-explanation">${escapeHtml(step.content || '')}</p>
                        </div>
                    `).join('')}
                </div>
            </div>
        `;
    } else if (data.thinking_process) {
        html += `
            <div class="result-section thinking-section">
                <h4>How I Reached This Conclusion</h4>
                <p class="thinking-text">${escapeHtml(data.thinking_process)}</p>
            </div>
        `;
    }

    // Evidence as simple list
    if (data.evidence && data.evidence.length > 0) {
        html += `
            <div class="result-section">
                <h4>Key Points</h4>
                <ul class="simple-list">
                    ${data.evidence.map(e => `<li>${escapeHtml(e)}</li>`).join('')}
                </ul>
            </div>
        `;
    }

    // Citations/Sources section
    if (data.sources && data.sources.length > 0) {
        html += `
            <div class="result-section sources-section">
                <h4>Sources</h4>
                <ul class="sources-list">
                    ${data.sources.map(s => `
                        <li class="source-item">
                            <span class="source-title">${escapeHtml(s.title || s)}</span>
                            ${s.authors ? `<span class="source-authors">${escapeHtml(s.authors)}</span>` : ''}
                            ${s.year ? `<span class="source-year">(${s.year})</span>` : ''}
                            ${s.url ? `<a href="${escapeHtml(s.url)}" target="_blank" class="source-link">View</a>` : ''}
                        </li>
                    `).join('')}
                </ul>
            </div>
        `;
    }

    // Uncertainties as simple list (no yellow boxes)
    if (data.knowledge_gaps && data.knowledge_gaps.length > 0) {
        html += `
            <div class="result-section">
                <h4>Uncertainties</h4>
                <ul class="simple-list muted">
                    ${data.knowledge_gaps.map(g => `<li>${escapeHtml(translateGap(g.description))}</li>`).join('')}
                </ul>
            </div>
        `;
    }

    html += '</div></div>';
    div.innerHTML = html;
    appendToChat(div);
}

function getStatusClass(status) {
    if (!status) return '';
    const s = status.toLowerCase();
    if (s.includes('strong') || s.includes('well-tested') || s.includes('clear') || s.includes('comprehensive')) {
        return 'status-good';
    } else if (s.includes('some') || s.includes('partial') || s.includes('limited')) {
        return 'status-partial';
    } else {
        return 'status-weak';
    }
}

function addPremiseAnalysis(data) {
    const div = document.createElement('div');
    div.className = 'message assistant';

    let html = `
        <div class="result-card">
            <div class="result-header">
                <div class="result-status">
                    <span class="mode-icon">[P]</span>
                    <strong>Premise Analysis</strong>
                </div>
            </div>
            <div class="result-body">
                <div class="result-section">
                    <h4>Explicit Premises (Stated)</h4>
                    <div class="premises-list">
                        ${(data.explicit_premises || []).map(p => `
                            <div class="premise-item explicit">${escapeHtml(p)}</div>
                        `).join('') || '<p>None identified</p>'}
                    </div>
                </div>
                <div class="result-section">
                    <h4>Hidden Premises (Assumed but not stated)</h4>
                    <div class="premises-list">
                        ${(data.hidden_premises || []).map(p => `
                            <div class="premise-item hidden">${escapeHtml(p)}</div>
                        `).join('') || '<p>None identified</p>'}
                    </div>
                </div>
    `;

    if (data.questionable_premises && data.questionable_premises.length > 0) {
        html += `
            <div class="result-section">
                <h4>Premises Worth Questioning</h4>
                <div class="limitations-list">
                    ${data.questionable_premises.map(p => `
                        <div class="limitation-item">${escapeHtml(p)}</div>
                    `).join('')}
                </div>
            </div>
        `;
    }

    html += '</div></div>';
    div.innerHTML = html;
    appendToChat(div);
}

function addGapAnalysis(data) {
    const div = document.createElement('div');
    div.className = 'message assistant';

    let html = `
        <div class="result-card">
            <div class="result-header">
                <div class="result-status">
                    <span class="mode-icon">[G]</span>
                    <strong>Research Gap Analysis</strong>
                </div>
            </div>
            <div class="result-body">
                <div class="result-section">
                    <h4>What We Know</h4>
                    <p>${escapeHtml(data.known_summary || 'Limited information available')}</p>
                </div>
                <div class="result-section">
                    <h4>Research Gaps</h4>
                    <div class="limitations-list">
                        ${(data.gaps || []).map(g => `
                            <div class="limitation-item">
                                <strong>${escapeHtml(g.area)}</strong>
                                <p>${escapeHtml(g.description)}</p>
                                <div class="question">Research question: ${escapeHtml(g.research_question)}</div>
                            </div>
                        `).join('')}
                    </div>
                </div>
    `;

    if (data.suggested_approaches && data.suggested_approaches.length > 0) {
        html += `
            <div class="result-section">
                <h4>Suggested Research Approaches</h4>
                <div class="evidence-list">
                    ${data.suggested_approaches.map(a => `
                        <div class="evidence-item">${escapeHtml(a)}</div>
                    `).join('')}
                </div>
            </div>
        `;
    }

    html += '</div></div>';
    div.innerHTML = html;
    appendToChat(div);
}

function addExplanation(data) {
    const div = document.createElement('div');
    div.className = 'message assistant';

    let html = `
        <div class="result-card">
            <div class="result-header">
                <div class="result-status">
                    <span class="mode-icon">[E]</span>
                    <strong>Step-by-Step Explanation</strong>
                </div>
            </div>
            <div class="result-body">
                ${(data.steps || []).map((step, i) => `
                    <div class="result-section">
                        <h4>Step ${i + 1}: ${escapeHtml(step.title)}</h4>
                        <p>${escapeHtml(step.content)}</p>
                    </div>
                `).join('')}
                
                <div class="result-section">
                    <h4>Conclusion</h4>
                    <p>${escapeHtml(data.conclusion || 'Analysis complete.')}</p>
                </div>
            </div>
        </div>
    `;

    div.innerHTML = html;
    appendToChat(div);
}

function addPaperAnalysis(data) {
    const div = document.createElement('div');
    div.className = 'message assistant';

    let html = `
        <div class="result-card paper-analysis">
            <div class="result-header">
                <div class="result-status">
                    <span class="mode-icon">[A]</span>
                    <strong>Full Paper Analysis</strong>
                </div>
            </div>
            <div class="result-body">
                <!-- Overall Assessment -->
                <div class="result-section">
                    <h4>Overall Assessment</h4>
                    <p>${escapeHtml(data.overall_assessment || 'Analysis complete.')}</p>
                </div>
    `;

    // Key Strengths
    if (data.key_strengths && data.key_strengths.length > 0) {
        html += `
            <div class="result-section">
                <h4>Key Strengths</h4>
                <ul class="simple-list">
                    ${data.key_strengths.map(s => `<li>${escapeHtml(s)}</li>`).join('')}
                </ul>
            </div>
        `;
    }

    // Key Concerns
    if (data.key_concerns && data.key_concerns.length > 0) {
        html += `
            <div class="result-section">
                <h4>Key Concerns</h4>
                <ul class="simple-list muted">
                    ${data.key_concerns.map(c => `<li>${escapeHtml(c)}</li>`).join('')}
                </ul>
            </div>
        `;
    }

    // Claims Analysis
    if (data.claims && data.claims.length > 0) {
        html += `
            <details class="thinking-details">
                <summary>Claims Analysis (${data.claims.length} claims found)</summary>
                <div class="claims-list">
                    ${data.claims.map(c => `
                        <div class="claim-item ${c.evidence_quality}">
                            <strong>${escapeHtml(c.statement)}</strong>
                            <p>Evidence: ${escapeHtml(c.evidence_provided || 'None cited')}</p>
                            <span class="claim-quality">Quality: ${c.evidence_quality}${c.is_overstated ? ' (overstated)' : ''}</span>
                        </div>
                    `).join('')}
                </div>
            </details>
        `;
    }

    // Premises
    if (data.premises) {
        const totalPremises = data.premises.total || 0;
        const questionable = data.premises.questionable_count || 0;
        html += `
            <details class="thinking-details">
                <summary>Premises Analysis (${totalPremises} found, ${questionable} questionable)</summary>
                <div class="premises-breakdown">
        `;
        if (data.premises.explicit && data.premises.explicit.length > 0) {
            html += `<h5>Explicit Premises</h5><ul>${data.premises.explicit.map(p => `<li>${escapeHtml(p.content)}</li>`).join('')}</ul>`;
        }
        if (data.premises.hidden && data.premises.hidden.length > 0) {
            html += `<h5>Hidden Premises</h5><ul>${data.premises.hidden.map(p => `<li>${escapeHtml(p.content)}</li>`).join('')}</ul>`;
        }
        if (data.premises.theoretical && data.premises.theoretical.length > 0) {
            html += `<h5>Theoretical Premises</h5><ul>${data.premises.theoretical.map(p => `<li>${escapeHtml(p.content)}</li>`).join('')}</ul>`;
        }
        html += `</div></details>`;
    }

    // Gaps
    if (data.gaps && data.gaps.length > 0) {
        html += `
            <details class="thinking-details">
                <summary>Research Gaps (${data.gaps.length} found)</summary>
                <div class="limitations-list">
                    ${data.gaps.map(g => `
                        <div class="limitation-item ${g.severity}">
                            <strong>${escapeHtml(g.area)}</strong> <span class="severity">(${g.severity})</span>
                            <p>${escapeHtml(g.description)}</p>
                        </div>
                    `).join('')}
                </div>
            </details>
        `;
    }

    // Methodology
    if (data.methodology) {
        html += `
            <details class="thinking-details">
                <summary>Methodology Assessment (${data.methodology.overall_rigor})</summary>
                <div class="methodology-info">
                    <p><strong>Design:</strong> ${escapeHtml(data.methodology.design_type)}</p>
                    <p><strong>Sample:</strong> ${escapeHtml(data.methodology.sample_adequacy)}</p>
                    <p><strong>Reproducibility:</strong> ${data.methodology.reproducibility}</p>
                </div>
            </details>
        `;
    }

    // Recommendations
    if (data.recommendations && data.recommendations.length > 0) {
        html += `
            <div class="result-section">
                <h4>Recommendations</h4>
                <ul class="simple-list">
                    ${data.recommendations.map(r => `<li>${escapeHtml(r)}</li>`).join('')}
                </ul>
            </div>
        `;
    }

    html += '</div></div>';
    div.innerHTML = html;
    appendToChat(div);
}


// Translate internal jargon to plain language
function translateGap(text) {
    const translations = {
        'Essence Undefined': 'Not enough information about this topic',
        'Cannot determine if entity instantiates the claimed kind': 'Could not confirm the basic characteristics',
        'Laws Missing': 'Limited research available',
        'Stability Metrics Unknown': 'Uncertain how reliable this is over time',
        'Conditions Unspecified': 'Missing context about circumstances',
        'Interference Catalog Incomplete': 'Unknown factors that could affect this',
        'Counter Examples Unexplored': 'Haven\'t fully explored what could go wrong',
        'instantiation': 'verification',
        'Instantiation': 'Verification',
        'essence': 'core characteristics',
        'Essence': 'Core characteristics',
        'meta-stable': 'reliable',
        'drift budget': 'expected variation',
        'property space': 'valid range'
    };

    let result = text;
    for (const [jargon, plain] of Object.entries(translations)) {
        result = result.replace(new RegExp(jargon, 'gi'), plain);
    }
    return result;
}

function showLoading() {
    const div = document.createElement('div');
    div.className = 'loading';
    div.innerHTML = '<div class="loading-spinner"></div><span>Searching and analyzing...</span>';
    appendToChat(div);
    return div;
}

// Helper to append elements to chat and handle scrolling
function appendToChat(element) {
    chatMessages.appendChild(element);

    // Add has-messages class for proper layout
    const container = document.querySelector('.chat-container');
    if (container && !container.classList.contains('has-messages')) {
        container.classList.add('has-messages');
    }

    scrollToBottom();
}

function formatText(text) {
    if (!text) return '';
    let html = escapeHtml(text);
    html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/\n\n/g, '</p><p>');
    return `<p>${html}</p>`;
}

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function scrollToBottom() {
    const container = document.querySelector('.chat-container');
    if (container) {
        container.scrollTop = container.scrollHeight;
    }
}
