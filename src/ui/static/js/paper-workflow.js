/**
 * Paper Workflow - Frontend JavaScript
 * 
 * Handles:
 * - Mode switching (Analyze/Generate)
 * - Paper analysis with claim verification
 * - Interview-based paper generation
 * - Results display and export
 * - AUTO-SAVE to localStorage (prevents data loss)
 */

// ========================================
// State
// ========================================
let currentMode = 'analyze';
let interviewState = null;
let uploadedPdfPath = null;

// ========================================
// Auto-Save & Recovery
// ========================================
const STORAGE_KEY = 'paper_workflow_last_analysis';

function saveToLocalStorage(data) {
    try {
        const saveData = {
            timestamp: new Date().toISOString(),
            data: data
        };
        localStorage.setItem(STORAGE_KEY, JSON.stringify(saveData));
        console.log('✅ Analysis auto-saved to localStorage');
    } catch (e) {
        console.error('Failed to save to localStorage:', e);
    }
}

function loadFromLocalStorage() {
    try {
        const saved = localStorage.getItem(STORAGE_KEY);
        if (saved) {
            const parsed = JSON.parse(saved);
            console.log('📂 Found saved analysis from:', parsed.timestamp);
            return parsed;
        }
    } catch (e) {
        console.error('Failed to load from localStorage:', e);
    }
    return null;
}

function restorePreviousAnalysis() {
    const saved = loadFromLocalStorage();
    if (saved && saved.data) {
        const restore = confirm(
            `Found previous analysis from ${new Date(saved.timestamp).toLocaleString()}.\n\n` +
            `Claims: ${saved.data.claims?.length || 0}\n` +
            `Reliability: ${saved.data.overall_reliability || 'Unknown'}\n\n` +
            `Restore this analysis?`
        );
        if (restore) {
            displayAnalysisResults(saved.data);
            return true;
        }
    }
    return false;
}

// ========================================
// Mode Selection
// ========================================
function selectMode(mode) {
    currentMode = mode;

    // Update buttons
    document.querySelectorAll('.mode-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.mode === mode);
    });

    // Update panels
    document.querySelectorAll('.mode-panel').forEach(panel => {
        panel.classList.toggle('active', panel.id === `${mode}-panel`);
    });
}

// ========================================
// Input Tabs (Analyze Mode)
// ========================================
function switchInputTab(tab) {
    document.querySelectorAll('.input-tab').forEach(t => {
        t.classList.toggle('active', t.textContent.toLowerCase().includes(tab));
    });

    document.getElementById('paste-tab').classList.toggle('active', tab === 'paste');
    document.getElementById('upload-tab').classList.toggle('active', tab === 'upload');
}

// ========================================
// PDF Upload
// ========================================
function handlePdfUpload(event) {
    const file = event.target.files[0];
    if (!file) return;

    if (!file.name.toLowerCase().endsWith('.pdf')) {
        alert('Please upload a PDF file');
        return;
    }

    // Show preview
    document.getElementById('pdf-preview').classList.remove('hidden');
    document.querySelector('.pdf-name').textContent = file.name;
    document.getElementById('upload-zone').style.display = 'none';

    // Upload file
    uploadPdf(file);
}

async function uploadPdf(file) {
    const formData = new FormData();
    formData.append('file', file);

    showLoading('Uploading PDF...');

    try {
        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (data.success) {
            uploadedPdfPath = data.source_id;
        } else {
            alert('Upload failed: ' + (data.error || 'Unknown error'));
            removePdf();
        }
    } catch (error) {
        console.error('Upload error:', error);
        alert('Upload failed. Please try again.');
        removePdf();
    } finally {
        hideLoading();
    }
}

function removePdf() {
    uploadedPdfPath = null;
    document.getElementById('pdf-preview').classList.add('hidden');
    document.getElementById('upload-zone').style.display = '';
    document.getElementById('pdf-input').value = '';
}

// ========================================
// Paper Analysis
// ========================================
async function analyzePaper() {
    const paperText = document.getElementById('paper-text').value.trim();

    if (!paperText && !uploadedPdfPath) {
        alert('Please paste paper text or upload a PDF');
        return;
    }

    showLoading('Analyzing paper and verifying claims...');

    try {
        const response = await fetch('/api/paper-workflow', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                action: 'analyze',
                paper_text: paperText,
                pdf_path: uploadedPdfPath
            })
        });

        const data = await response.json();

        if (data.type === 'error') {
            alert('Analysis failed: ' + (data.error || 'Unknown error'));
            return;
        }

        displayAnalysisResults(data);

    } catch (error) {
        console.error('Analysis error:', error);
        alert('Analysis failed. Please try again.');
    } finally {
        hideLoading();
    }
}

// Store last analysis for export
let lastAnalysisData = null;

function displayAnalysisResults(data) {
    // Store for export AND auto-save
    lastAnalysisData = data;
    saveToLocalStorage(data);  // <-- AUTO-SAVE immediately

    const resultsSection = document.getElementById('analysis-results');
    resultsSection.classList.remove('hidden');

    // Update reliability badge
    const reliabilityBadge = document.getElementById('reliability-badge');
    const reliability = data.overall_reliability || 'UNKNOWN';
    reliabilityBadge.querySelector('.reliability-value').textContent = reliability;
    reliabilityBadge.className = 'reliability-badge';
    if (reliability.includes('HIGH')) {
        reliabilityBadge.classList.add('high');
    } else if (reliability.includes('MEDIUM')) {
        reliabilityBadge.classList.add('medium');
    } else {
        reliabilityBadge.classList.add('low');
    }

    // Update stats
    let supported = 0, review = 0, unsupported = 0;
    (data.claims || []).forEach(claim => {
        if (claim.status === 'supported') supported++;
        else if (claim.status === 'partially_supported' || claim.status === 'uncertain') review++;
        else unsupported++;
    });

    document.getElementById('supported-count').textContent = supported;
    document.getElementById('review-count').textContent = review;
    document.getElementById('unsupported-count').textContent = unsupported;

    // Display claims
    const claimsList = document.getElementById('claims-list');
    claimsList.innerHTML = '';

    (data.claims || []).forEach((claim, index) => {
        const statusClass = claim.status === 'supported' ? 'supported' :
            (claim.status === 'not_supported' ? 'unsupported' : 'review');
        const statusLabel = claim.status === 'supported' ? '✓ Supported' :
            (claim.status === 'not_supported' ? '✗ Unsupported' : '⚠ Needs Review');

        const card = document.createElement('div');
        card.className = 'claim-card';
        card.innerHTML = `
            <div class="claim-header">
                <span class="claim-status ${statusClass}">${statusLabel}</span>
                <span class="claim-confidence">${claim.confidence}% confidence</span>
            </div>
            <div class="claim-text">${escapeHtml(claim.original)}</div>
            ${claim.explanation ? `<div class="claim-explanation">${escapeHtml(claim.explanation)}</div>` : ''}
            ${claim.sources && claim.sources.length > 0 ? `
                <div class="claim-sources">
                    Sources: ${claim.sources.join(', ')}
                </div>
            ` : ''}
            ${claim.alternatives && claim.alternatives.length > 0 ? `
                <div class="claim-alternatives">
                    <h4>Suggested Alternatives:</h4>
                    <ul>
                        ${claim.alternatives.map(alt => `<li>${escapeHtml(alt)}</li>`).join('')}
                    </ul>
                </div>
            ` : ''}
        `;
        claimsList.appendChild(card);
    });

    // Display recommendations
    if (data.recommendations && data.recommendations.length > 0) {
        const recsSection = document.getElementById('recommendations');
        recsSection.classList.remove('hidden');
        const recsList = document.getElementById('recommendations-list');
        recsList.innerHTML = data.recommendations.map(rec => `<li>${escapeHtml(rec)}</li>`).join('');
    }

    // Scroll to results
    resultsSection.scrollIntoView({ behavior: 'smooth' });
}

// Export analysis to JSON file
function exportAnalysis() {
    if (!lastAnalysisData) {
        alert('No analysis data to export');
        return;
    }

    const blob = new Blob([JSON.stringify(lastAnalysisData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `paper-analysis-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
}

// ========================================
// Interview (Generate Mode)
// ========================================
async function startInterview() {
    showLoading('Starting interview...');

    try {
        const response = await fetch('/api/paper-workflow', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ action: 'start_interview' })
        });

        const data = await response.json();

        if (data.type === 'error') {
            alert('Failed to start interview: ' + (data.error || 'Unknown error'));
            return;
        }

        interviewState = data.state;

        // Show interview UI
        document.getElementById('start-interview-btn').classList.add('hidden');
        document.querySelector('.interview-input').classList.add('active');

        // Display first question
        addInterviewMessage(data.question, 'ai');
        updateInterviewProgress();

    } catch (error) {
        console.error('Interview start error:', error);
        alert('Failed to start interview. Please try again.');
    } finally {
        hideLoading();
    }
}

async function continueInterview() {
    const response = document.getElementById('interview-response').value.trim();

    if (!response) {
        alert('Please enter a response');
        return;
    }

    // Add user message
    addInterviewMessage(response, 'user');
    document.getElementById('interview-response').value = '';

    showLoading('Processing response...');

    try {
        const apiResponse = await fetch('/api/paper-workflow', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                action: 'continue_interview',
                response: response,
                state: interviewState
            })
        });

        const data = await apiResponse.json();

        if (data.type === 'error') {
            alert('Error: ' + (data.error || 'Unknown error'));
            return;
        }

        interviewState = data.state;
        updateInterviewProgress();

        if (data.type === 'interview_complete') {
            // Interview complete, generate paper
            addInterviewMessage(data.message || 'Interview complete! Generating your paper...', 'ai');
            generatePaper();
        } else {
            // Continue with next question
            addInterviewMessage(data.question, 'ai');
        }

    } catch (error) {
        console.error('Interview continue error:', error);
        alert('Error continuing interview. Please try again.');
    } finally {
        hideLoading();
    }
}

function addInterviewMessage(content, sender) {
    const messagesDiv = document.getElementById('interview-messages');
    const msg = document.createElement('div');
    msg.className = `interview-message ${sender}`;
    msg.textContent = content;
    messagesDiv.appendChild(msg);
    messagesDiv.scrollTop = messagesDiv.scrollHeight;
}

function updateInterviewProgress() {
    if (!interviewState) return;

    const questionsAsked = Array.isArray(interviewState.questions_asked)
        ? interviewState.questions_asked.length
        : (interviewState.questions_asked || 1);

    const totalQuestions = 6;
    const progress = Math.min((questionsAsked / totalQuestions) * 100, 100);

    document.getElementById('question-count').textContent = `Question ${questionsAsked} of ~${totalQuestions}`;
    document.getElementById('interview-progress').style.width = `${progress}%`;
}

async function generatePaper() {
    showLoading('Generating and verifying paper...');

    try {
        const response = await fetch('/api/paper-workflow', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                action: 'generate_paper',
                state: interviewState
            })
        });

        const data = await response.json();

        if (data.type === 'error') {
            alert('Paper generation failed: ' + (data.error || 'Unknown error'));
            return;
        }

        displayGeneratedPaper(data);

    } catch (error) {
        console.error('Paper generation error:', error);
        alert('Paper generation failed. Please try again.');
    } finally {
        hideLoading();
    }
}

function displayGeneratedPaper(data) {
    // Hide interview, show paper
    document.getElementById('interview-section').classList.add('hidden');
    document.getElementById('generated-paper').classList.remove('hidden');

    // Title and meta
    document.getElementById('paper-title').textContent = data.title || 'Generated Paper';
    document.getElementById('paper-confidence').textContent = `Confidence: ${data.overall_confidence || 0}%`;
    document.getElementById('paper-claims').textContent =
        `${data.total_claims_verified || 0} verified / ${data.total_claims_flagged || 0} flagged`;

    // Warnings
    if (data.warnings && data.warnings.length > 0) {
        const warningsDiv = document.getElementById('paper-warnings');
        warningsDiv.classList.remove('hidden');
        warningsDiv.innerHTML = `
            <h4>⚠ Warnings</h4>
            <ul>${data.warnings.map(w => `<li>${escapeHtml(w)}</li>`).join('')}</ul>
        `;
    }

    // Sections
    const sectionsDiv = document.getElementById('paper-sections');
    sectionsDiv.innerHTML = '';

    (data.sections || []).forEach(section => {
        const sectionDiv = document.createElement('div');
        sectionDiv.className = 'paper-section';
        sectionDiv.innerHTML = `
            <h3>${escapeHtml(section.name)}</h3>
            <div class="paper-section-content">${formatPaperContent(section.content)}</div>
            <div class="paper-section-meta">
                ${section.claims_verified} claims verified • ${section.claims_flagged} flagged
                ${section.flagged_statements && section.flagged_statements.length > 0 ?
                `<br><small>Flagged: ${section.flagged_statements.join(', ')}</small>` : ''}
            </div>
        `;
        sectionsDiv.appendChild(sectionDiv);
    });
}

// ========================================
// Export Functions
// ========================================
function exportPaper(format) {
    const title = document.getElementById('paper-title').textContent;
    const sections = document.querySelectorAll('.paper-section');

    let content = '';

    if (format === 'markdown') {
        content = `# ${title}\n\n`;
        sections.forEach(section => {
            const sectionTitle = section.querySelector('h3').textContent;
            const sectionContent = section.querySelector('.paper-section-content').textContent;
            content += `## ${sectionTitle}\n\n${sectionContent}\n\n`;
        });
    } else if (format === 'latex') {
        content = `\\documentclass{article}\n\\title{${escapeLatex(title)}}\n\\begin{document}\n\\maketitle\n\n`;
        sections.forEach(section => {
            const sectionTitle = section.querySelector('h3').textContent;
            const sectionContent = section.querySelector('.paper-section-content').textContent;
            content += `\\section{${escapeLatex(sectionTitle)}}\n${escapeLatex(sectionContent)}\n\n`;
        });
        content += '\\end{document}';
    }

    // Download
    const blob = new Blob([content], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `paper.${format === 'latex' ? 'tex' : 'md'}`;
    a.click();
    URL.revokeObjectURL(url);
}

function copyPaper() {
    const title = document.getElementById('paper-title').textContent;
    const sections = document.querySelectorAll('.paper-section');

    let content = `# ${title}\n\n`;
    sections.forEach(section => {
        const sectionTitle = section.querySelector('h3').textContent;
        const sectionContent = section.querySelector('.paper-section-content').textContent;
        content += `## ${sectionTitle}\n\n${sectionContent}\n\n`;
    });

    navigator.clipboard.writeText(content).then(() => {
        alert('Paper copied to clipboard!');
    }).catch(err => {
        console.error('Copy failed:', err);
        alert('Failed to copy. Please try again.');
    });
}

// ========================================
// Utility Functions
// ========================================
function showLoading(message = 'Loading...') {
    document.getElementById('loading-message').textContent = message;
    document.getElementById('loading-overlay').classList.remove('hidden');
}

function hideLoading() {
    document.getElementById('loading-overlay').classList.add('hidden');
}

function escapeHtml(text) {
    if (!text) return '';
    return text
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

function escapeLatex(text) {
    if (!text) return '';
    return text
        .replace(/\\/g, '\\textbackslash{}')
        .replace(/[&%$#_{}]/g, '\\$&')
        .replace(/~/g, '\\textasciitilde{}')
        .replace(/\^/g, '\\textasciicircum{}');
}

function formatPaperContent(content) {
    if (!content) return '';
    // Convert newlines to paragraphs
    return content.split('\n\n').map(para => `<p>${escapeHtml(para)}</p>`).join('');
}

// ========================================
// Initialize
// ========================================
document.addEventListener('DOMContentLoaded', () => {
    // Set initial mode
    selectMode('analyze');

    // Try to restore previous analysis (prevents data loss)
    restorePreviousAnalysis();

    // Handle Enter key in interview
    document.getElementById('interview-response').addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            continueInterview();
        }
    });
});
