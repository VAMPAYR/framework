/**
 * E-S Framework - Knowledge Verification UI
 * 
 * Modes:
 * - verify: Check claims against research
 * - premises: Make hidden assumptions explicit  
 * - gaps: Find what's unknown about a topic
 * - explain: Step-by-step reasoning
 */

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

    // Auto-detect mode from example text
    if (text.toLowerCase().startsWith('verify:')) {
        currentMode = 'verify';
    } else if (text.toLowerCase().includes('hidden premises') || text.toLowerCase().includes('assumptions')) {
        currentMode = 'premises';
    } else if (text.toLowerCase().includes('research gaps') || text.toLowerCase().includes('what don\'t we know')) {
        currentMode = 'gaps';
    } else if (text.toLowerCase().startsWith('explain:') || text.toLowerCase().includes('why might')) {
        currentMode = 'explain';
    }

    messageInput.focus();
}

async function sendMessage(event) {
    event.preventDefault();

    let message = messageInput.value.trim();
    if (!message || isProcessing) return;

    // Add mode prefix if set
    if (currentMode && modePrefixes[currentMode]) {
        message = modePrefixes[currentMode] + message;
    }

    isProcessing = true;
    sendBtn.disabled = true;

    addMessage(messageInput.value.trim(), 'user');
    messageInput.value = '';
    messageInput.style.height = 'auto';
    currentMode = null;
    messageInput.placeholder = 'Ask a question or paste a claim to verify...';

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
    }
}

function addMessage(content, sender) {
    const div = document.createElement('div');
    div.className = `message ${sender}`;
    div.innerHTML = formatText(content);
    chatMessages.appendChild(div);
    scrollToBottom();
}

function addResult(data) {
    const div = document.createElement('div');
    div.className = 'message assistant';

    let statusText, statusClass;
    if (data.success && data.confidence >= 70) {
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
        <div class="result-card">
            <div class="result-header">
                <div class="result-status">
                    <div class="status-dot ${statusClass}"></div>
                    <strong>${statusText}</strong>
                </div>
                <span class="confidence">${data.confidence}% confidence</span>
            </div>
            <div class="result-body">
                <div class="result-section">
                    <p>${escapeHtml(data.content)}</p>
                </div>
    `;

    // Show thinking process if available
    if (data.thinking_process) {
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

    // Show thinking steps if available (collapsible)
    if (data.thinking_steps && data.thinking_steps.length > 0) {
        html += `
            <details class="thinking-details">
                <summary>Show reasoning steps</summary>
                ${data.thinking_steps.map(step => `
                    <div class="thinking-step">
                        <strong>${escapeHtml(step.title || 'Step')}</strong>
                        <p>${escapeHtml(step.content || step)}</p>
                    </div>
                `).join('')}
            </details>
        `;
    }

    html += '</div></div>';
    div.innerHTML = html;
    chatMessages.appendChild(div);
    scrollToBottom();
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
    chatMessages.appendChild(div);
    scrollToBottom();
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
    chatMessages.appendChild(div);
    scrollToBottom();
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
    chatMessages.appendChild(div);
    scrollToBottom();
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
    chatMessages.appendChild(div);
    scrollToBottom();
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
    chatMessages.appendChild(div);
    scrollToBottom();
    return div;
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
    chatMessages.scrollTop = chatMessages.scrollHeight;
}
