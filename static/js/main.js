/**
 * Process Mining Dashboard - JavaScript
 * Minimal redesign version
 */

// ============ STATE ============
const state = {
    dataLoaded: false,
    selectedAlgorithm: 'inductive',
    activities: [],
    isProcessing: false,
    currentPanel: 'upload'
};

// ... (existing code)

function switchPanel(panelId) {
    state.currentPanel = panelId;
    document.querySelectorAll('.nav-item').forEach(item => {
        item.classList.toggle('active', item.dataset.panel === panelId);
    });

    document.querySelectorAll('.panel').forEach(panel => {
        panel.classList.toggle('active', panel.id === `panel-${panelId}`);
    });

    // ... (rest of switchPanel)
    const titles = {
        'upload': 'Data Acquisition',
        'preprocessing': 'Preprocessing',
        'discovery': 'Process Discovery',
        'conformance': 'Conformance',
        'ltl': 'LTL Verification',
        'analytics': 'Analytics Statistics',
        'ai-compare': 'AI Expert Comparison'
    };
    document.getElementById('panelTitle').textContent = titles[panelId] || panelId;
    document.getElementById('sidebar').classList.remove('open');

    // Refresh metrics feed if switching to AI Compare
    if (panelId === 'ai-compare' && state.dataLoaded) {
        refreshComparisonMetrics();
    }

    // Update LLM Context on panel change
    if (state.dataLoaded) {
        updateLLMContext(panelId);
    }
}

async function updateLLMContext(panelId) {
    try {
        await fetch('/api/chat/context', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ panel_id: panelId })
        });
    } catch (e) {
        console.warn('LLM Context update failed:', e);
    }
}

// ... (existing code)

async function sendChatMessage() {
    const input = document.getElementById('chatInput');
    const message = input.value.trim();
    if (!message) return;

    appendMessage(message, 'user');
    input.value = '';

    const aiMessage = appendMessage('', 'assistant', true);
    const contentDiv = aiMessage.querySelector('.message-content');
    contentDiv.innerHTML = '<em>Analyzing screen and thinking...</em>';

    try {
        // Capture screenshot of the current panel
        let screenshot = null;
        const activePanel = document.querySelector('.panel.active .panel-content');

        if (activePanel) {
            try {
                // Determine if we need to force dark/light mode for canvas? 
                // html2canvas usually respects CSS.
                const canvas = await html2canvas(activePanel, {
                    logging: false,
                    useCORS: true,
                    scale: 1 // Don't make it too huge
                });
                screenshot = canvas.toDataURL('image/jpeg', 0.7); // Compress slightly
            } catch (err) {
                console.error("Screenshot capture failed:", err);
            }
        }

        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                message: message,
                panel_id: state.currentPanel,
                image: screenshot
            })
        });

        // Clear "thinking" state
        contentDiv.innerHTML = '';

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let fullContent = '';

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;

            const text = decoder.decode(value);
            const lines = text.split('\n');

            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    const data = line.slice(6);
                    if (data === '[DONE]') break;

                    try {
                        const parsed = JSON.parse(data);
                        if (parsed.token) {
                            fullContent += parsed.token;
                            contentDiv.innerHTML = marked.parse(fullContent);
                            scrollChat();
                        }
                    } catch (e) { }
                }
            }
        }
    } catch (error) {
        contentDiv.innerHTML = `<p>Error: ${error.message}</p>`;
    }
}

// ============ INITIALIZATION ============
document.addEventListener('DOMContentLoaded', () => {
    initNavigation();
    initUpload();
    initPreprocessing();
    initDiscovery();
    initConformance();
    initLTL();
    initAnalytics();
    initChat();
    initAICompare();
});

// ============ NAVIGATION ============
function initNavigation() {
    document.querySelectorAll('.nav-item').forEach(item => {
        item.addEventListener('click', () => {
            switchPanel(item.dataset.panel);
        });
    });

    document.getElementById('menuToggle')?.addEventListener('click', () => {
        document.getElementById('sidebar').classList.toggle('open');
    });
} function initAICompare() {
    document.getElementById('startComparison')?.addEventListener('click', runAIComparison);
}

async function refreshComparisonMetrics() {
    const container = document.getElementById('comparisonMetrics');
    if (!container) return;

    try {
        const response = await fetch('/api/stats');
        const data = await response.json();

        if (data.data_summary) {
            const summary = data.data_summary;
            container.innerHTML = `
                <div class="stat-item" style="padding: 10px; border-radius: 8px; background: rgba(59, 130, 246, 0.1);">
                    <div style="font-size: 10px; color: var(--text-muted); text-transform: uppercase;">Total Events</div>
                    <div style="font-size: 16px; font-weight: 700;">${summary.total_events?.toLocaleString()}</div>
                </div>
                <div class="stat-item" style="padding: 10px; border-radius: 8px; background: rgba(16, 185, 129, 0.1);">
                    <div style="font-size: 10px; color: var(--text-muted); text-transform: uppercase;">Unique Cases</div>
                    <div style="font-size: 16px; font-weight: 700;">${summary.unique_cases?.toLocaleString()}</div>
                </div>
                <div class="stat-item" style="padding: 10px; border-radius: 8px; background: rgba(245, 158, 11, 0.1);">
                    <div style="font-size: 10px; color: var(--text-muted); text-transform: uppercase;">Activities</div>
                    <div style="font-size: 16px; font-weight: 700;">${summary.unique_activities}</div>
                </div>
            `;

            if (data.metrics && data.metrics.fitness) {
                container.innerHTML += `
                    <div class="stat-item" style="padding: 10px; border-radius: 8px; background: rgba(139, 92, 246, 0.1);">
                        <div style="font-size: 10px; color: var(--text-muted); text-transform: uppercase;">Petri Fitness</div>
                        <div style="font-size: 16px; font-weight: 700;">${data.metrics.fitness.toFixed(3)}</div>
                    </div>
                 `;
            }
        }
    } catch (e) {
        console.warn('Failed to refresh comparison metrics:', e);
    }
}

function renderBottlenecks(bottlenecks) {
    const container = document.getElementById('bottleneckContent');
    if (!container) return;

    if (!bottlenecks || bottlenecks.length === 0) {
        container.innerHTML = '<div style="color: var(--text-muted); font-size: 13px; font-style: italic;">No significant bottlenecks detected in the formal transition paths.</div>';
        return;
    }

    container.innerHTML = bottlenecks.map(b => `
        <div class="bottleneck-item" style="background: rgba(245, 158, 11, 0.05); border: 1px solid rgba(245, 158, 11, 0.2); border-radius: 4px; padding: 12px; display: flex; justify-content: space-between; align-items: center;">
            <div style="flex: 1;">
                <div style="font-weight: 700; color: var(--text-primary); margin-bottom: 2px;">${b.activity}</div>
                <div style="font-size: 11px; color: var(--text-muted);">Frequency: ${b.frequency} instances</div>
            </div>
            <div style="text-align: right; display: flex; gap: 15px;">
                <div>
                     <div style="font-size: 14px; font-weight: 600; color: var(--text-secondary);">${b.median_waiting_hours || '-'}h</div>
                     <div style="font-size: 9px; color: var(--text-muted);">median</div>
                </div>
                <div>
                    <div style="font-size: 18px; font-weight: 800; color: #f59e0b;">${b.avg_waiting_hours}h</div>
                    <div style="font-size: 10px; color: var(--text-muted);">average</div>
                </div>
            </div>
        </div>
    `).join('');
}

async function runAIComparison() {
    if (!state.dataLoaded) {
        showError('Please load data first');
        return;
    }

    const btn = document.getElementById('startComparison');
    const miniRes = document.getElementById('result-gpt-4o-mini');
    const proRes = document.getElementById('result-gpt-4o');
    const gemRes = document.getElementById('result-gemini-2.5-flash');

    if (!btn || !miniRes || !proRes || !gemRes) return;

    btn.disabled = true;
    btn.textContent = 'Analisi in corso...';
    miniRes.innerHTML = '<div style="text-align: center; margin-top: 150px; opacity: 0.5;">GPT-4o-mini is processing...</div>';
    proRes.innerHTML = '<div style="text-align: center; margin-top: 150px; opacity: 0.5;">GPT-4o is reasoning...</div>';
    gemRes.innerHTML = '<div style="text-align: center; margin-top: 150px; opacity: 0.5;">Gemini 2.5 Flash is analyzing...</div>';

    try {
        const response = await fetch('/api/ai/compare', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });
        const data = await response.json();

        if (data.success) {
            const render = (text) => typeof marked !== 'undefined' ? marked.parse(text) : text;

            miniRes.innerHTML = `<div style="padding: 10px;">${render(data.comparisons['gpt-4o-mini'])}</div>`;
            proRes.innerHTML = `<div style="padding: 10px;">${render(data.comparisons['gpt-4o'])}</div>`;
            gemRes.innerHTML = `<div style="padding: 10px;">${render(data.comparisons['gemini-2.5-flash'])}</div>`;
            showSuccess('Analisi multi-modale completata.');
        } else {
            showError(data.error);
            miniRes.textContent = 'Error: ' + data.error;
            proRes.textContent = 'Error: ' + data.error;
            gemRes.textContent = 'Error: ' + data.error;
        }
    } catch (e) {
        showError('Comparison failed: ' + e.message);
    } finally {
        btn.disabled = false;
        btn.textContent = 'Start Multi-Model Analysis';
    }
}

// ============ FILE UPLOAD ============
function initUpload() {
    const uploadZone = document.getElementById('uploadZone');
    const fileInput = document.getElementById('fileInput');

    uploadZone.addEventListener('click', () => fileInput.click());

    uploadZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadZone.style.borderColor = 'var(--primary)';
    });

    uploadZone.addEventListener('dragleave', () => {
        uploadZone.style.borderColor = '';
    });

    uploadZone.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadZone.style.borderColor = '';
        if (e.dataTransfer.files.length) {
            handleFileUpload(e.dataTransfer.files[0]);
        }
    });

    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length) {
            handleFileUpload(e.target.files[0]);
        }
    });
}

async function handleFileUpload(file) {
    const formData = new FormData();
    formData.append('file', file);

    document.getElementById('uploadZone').style.display = 'none';
    document.getElementById('uploadProgress').style.display = 'block';

    try {
        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (data.success) {
            state.dataLoaded = true;
            state.activities = data.summary.activities_list || [];
            displayDataSummary(data.summary, data.filename);
            enableFeatures();
        } else {
            console.warn('Upload warning:', data.error || 'Upload issue');
            resetUploadZone();
        }
    } catch (error) {
        console.warn('Upload error (suppressed):', error.message);
        resetUploadZone();
    }
}

const activityDescriptions = {
    'NEW': 'New billing case created in the system.',
    'FIN': 'Financial processing of the case (accounting).',
    'RELEASE': 'Case released for further processing or billing.',
    'CODE OK': 'Medical/Billing code validated successfully.',
    'CODE NOK': 'Medical/Billing code validation failed.',
    'CODE ERROR': 'Technical error encountered during coding.',
    'BILLED': 'Final invoice has been generated and sent.',
    'STORNO': 'Billing has been cancelled or reversed (storno).',
    'REJECT': 'Case has been rejected by the insurer or system.',
    'REOPEN': 'Previously closed case has been reopened.',
    'DELETE': 'Case record has been marked as deleted.',
    'CHANGE DIAGN': 'Diagnosis code has been modified.',
    'SET STATUS': 'Process status manually updated.',
    'MANUAL': 'Manual intervention required or performed.',
    'JOIN-PAT': 'Patient records merged or updated.',
    'EMPTY': 'System placeholder or empty step.',
    'CHANGE END': 'Treatment end date changed.',
    'ZDBC_BEHAN': 'Special database treatment or administrative task.'
};

function displayDataSummary(summary, filename) {
    document.getElementById('uploadProgress').style.display = 'none';
    document.getElementById('summaryCard').style.display = 'block';

    document.getElementById('statsGrid').innerHTML = `
        <div class="stat-item">
            <div class="stat-value">${summary.total_events?.toLocaleString() || '--'}</div>
            <div class="stat-label">Events</div>
        </div>
        <div class="stat-item">
            <div class="stat-value">${summary.unique_activities || '--'}</div>
            <div class="stat-label">Activities</div>
        </div>
        <div class="stat-item">
            <div class="stat-value">${summary.unique_cases || '--'}</div>
            <div class="stat-label">Cases</div>
        </div>
    `;

    if (summary.top_activities) {
        const activities = Object.entries(summary.top_activities);

        // Populate Tags
        document.getElementById('activitiesList').innerHTML = activities
            .map(([activity, count]) => {
                const desc = activityDescriptions[activity] || 'No specific description available.';
                return `
                    <span class="activity-tag" title="${desc}">
                        ${activity}
                        <span class="activity-count">${count}</span>
                    </span>
                `;
            }).join('');

        // Populate Glossary
        const glossaryContainer = document.getElementById('glossaryContainer');
        const glossarySection = document.getElementById('activitiesGlossary');
        if (glossaryContainer && glossarySection) {
            const glossaryHtml = activities
                .map(([activity, _]) => {
                    const desc = activityDescriptions[activity];
                    if (!desc) return '';
                    return `
                        <div class="glossary-item" style="background: var(--bg-elevated); padding: 12px 16px; border-radius: 8px; border-left: 3px solid var(--primary);">
                            <div style="font-weight: 700; color: var(--primary-light); font-size: 13px; margin-bottom: 4px;">${activity}</div>
                            <div style="font-size: 12px; color: var(--text-secondary); line-height: 1.4;">${desc}</div>
                        </div>
                    `;
                }).filter(h => h !== '').join('');

            if (glossaryHtml) {
                glossaryContainer.innerHTML = glossaryHtml;
                glossarySection.style.display = 'block';
            } else {
                glossarySection.style.display = 'none';
            }
        }
    }

    document.getElementById('dataBadge').style.display = 'block';
    document.getElementById('dataInfo').textContent = filename;
}

function resetUploadZone() {
    document.getElementById('uploadProgress').style.display = 'none';
    document.getElementById('uploadZone').style.display = 'block';
}

function enableFeatures() {
    document.getElementById('runDiscovery').disabled = false;
    document.getElementById('verifyLtl').disabled = false;
    document.getElementById('applyPreprocessing').disabled = false;
    document.getElementById('detectAnomalies').disabled = false;
    document.getElementById('predictNext').disabled = false;
    document.getElementById('optimizeProcess').disabled = false;

    // Populate activity dropdown for predictions
    const activitySelect = document.getElementById('currentActivity');
    if (activitySelect && state.activities.length > 0) {
        activitySelect.innerHTML = '<option value="">Select current activity...</option>' +
            state.activities.map(a => `<option value="${a}">${a}</option>`).join('');
    }
}

// ============ PREPROCESSING ============
function initPreprocessing() {
    document.getElementById('applyPreprocessing')?.addEventListener('click', applyPreprocessing);
}

async function applyPreprocessing() {
    if (!state.dataLoaded) return;

    const btn = document.getElementById('applyPreprocessing');
    btn.disabled = true;
    btn.textContent = 'Processing...';

    const options = {
        filter_incomplete: document.getElementById('filterIncomplete')?.checked || false,
        filter_outliers: document.getElementById('filterOutliers')?.checked || false,
        filter_duplicates: document.getElementById('filterDuplicates')?.checked || false,
        normalize_timestamps: document.getElementById('normalizeTimestamps')?.checked || false,
        handle_missing: document.getElementById('handleMissing')?.checked || false,
        synthetic_variants: document.getElementById('syntheticVariants')?.checked || false
    };

    try {
        const response = await fetch('/api/preprocess', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(options)
        });

        const data = await response.json();

        if (data.success) {
            showSuccess('Preprocessing applied successfully! ' + (data.message || ''));
            if (data.summary) {
                displayDataSummary(data.summary, data.filename || 'Preprocessed Data');
            }
        } else {
            showError(data.error || 'Preprocessing failed');
        }
    } catch (error) {
        showError('Preprocessing failed: ' + error.message);
    } finally {
        btn.disabled = false;
        btn.textContent = 'Apply Preprocessing';
    }
}

// ============ ANALYTICS STATISTICS ============
let charts = {};

function initAnalytics() {
    document.getElementById('refreshAnalytics')?.addEventListener('click', loadAnalytics);
    document.getElementById('generateReport')?.addEventListener('click', generateFinalReport);
}

async function generateFinalReport() {
    const btn = document.getElementById('generateReport');
    if (!btn) return;

    if (!state.dataLoaded) {
        showError('Please load data and run discovery first.');
        return;
    }

    btn.disabled = true;
    btn.textContent = 'Generating Final Report...';

    try {
        const response = await fetch('/api/report/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });
        const data = await response.json();

        if (data.success) {
            showSuccess('Final Report Generated in ' + data.path);
            // Optionally open the report in a new window or trigger download
            // window.open(data.path, '_blank'); 
        } else {
            showError('Report generation failed: ' + data.error);
        }
    } catch (e) {
        showError('Error generating report: ' + e.message);
    } finally {
        btn.disabled = false;
        btn.textContent = '📄 Generate Final Report';
    }
}

async function loadAnalytics() {
    if (!state.dataLoaded) {
        showError('Please load data first');
        return;
    }

    const btn = document.getElementById('refreshAnalytics');
    btn.disabled = true;
    btn.textContent = 'Generating...';

    try {
        const response = await fetch('/api/analytics', {
            method: 'GET',
            headers: { 'Content-Type': 'application/json' }
        });

        const data = await response.json();

        if (data.success) {
            renderAnalyticsCharts(data.stats);
            if (data.model_stats) {
                renderModelStats(data.model_stats);
            }
            if (data.bottlenecks) {
                renderBottlenecks(data.bottlenecks);
            }
            showSuccess('Analytics generated.');
        } else {
            showError(data.error || 'Analytics failed');
        }
    } catch (error) {
        showError('Analytics error: ' + error.message);
    } finally {
        btn.disabled = false;
        btn.textContent = 'Refresh Statistics';
    }
}

function renderAnalyticsCharts(stats) {
    // 1. Activity Frequency (Bar)
    renderChart('chartActivityFrequency', 'bar',
        stats.activities.map(a => a.name),
        [{
            label: 'Occurrences',
            data: stats.activities.map(a => a.count),
            backgroundColor: '#3b82f6'
        }]
    );

    // 2. Repeated Activities (Vertical Bar)
    renderChart('chartRepeatedActivities', 'bar',
        stats.repeated_activities.map(a => a.label),
        [{
            label: 'Repeated Count (Traces)',
            data: stats.repeated_activities.map(a => a.count),
            backgroundColor: '#f59e0b'
        }]
    );

    // 3. Variants (Horizontal Bar)
    renderChart('chartVariants', 'bar',
        stats.top_variants.map(v => v.variant),
        [{
            label: 'Trace Count',
            data: stats.top_variants.map(v => v.count),
            backgroundColor: '#10b981'
        }],
        { indexAxis: 'y' }
    );

    // 4. Start Activities (Pie)
    renderChart('chartStartActivities', 'pie',
        stats.start_activities.map(a => a.name),
        [{
            data: stats.start_activities.map(a => a.count),
            backgroundColor: ['#60a5fa', '#34d399', '#f472b6', '#a78bfa', '#fcd34d']
        }]
    );

    // 5. End Activities (Pie)
    renderChart('chartEndActivities', 'pie',
        stats.end_activities.map(a => a.name),
        [{
            data: stats.end_activities.map(a => a.count),
            backgroundColor: ['#60a5fa', '#34d399', '#f472b6', '#a78bfa', '#fcd34d']
        }]
    );

    // 6. Populate Variants Table
    const variantsBody = document.querySelector('#tableVariants tbody');
    if (variantsBody) {
        variantsBody.innerHTML = stats.top_variants.map((v, i) => `
            <tr>
                <td style="padding: 12px; border-bottom: 1px solid var(--border-color);">${i + 1}</td>
                <td style="padding: 12px; border-bottom: 1px solid var(--border-color); font-family: monospace; font-size: 13px;">${v.variant}</td>
                <td style="padding: 12px; border-bottom: 1px solid var(--border-color); font-weight: bold;">${v.count}</td>
            </tr>
        `).join('');
    }

    // 7. Populate Repetitions Table
    const repBody = document.querySelector('#tableRepetitions tbody');
    if (repBody) {
        if (stats.repeated_activities.length > 0) {
            repBody.innerHTML = stats.repeated_activities.map(r => `
                <tr>
                    <td style="padding: 12px; border-bottom: 1px solid var(--border-color);">${r.activity}</td>
                    <td style="padding: 12px; border-bottom: 1px solid var(--border-color);">${r.repetitions}</td>
                    <td style="padding: 12px; border-bottom: 1px solid var(--border-color); font-weight: bold;">${r.count}</td>
                </tr>
            `).join('');
        } else {
            repBody.innerHTML = '<tr><td colspan="3" style="padding: 16px; text-align: center; color: #9ca3af;">No significant repetitions detected.</td></tr>';
        }
    }
}

function renderModelStats(model) {
    const container = document.getElementById('petriStatsContent');
    if (!container || !model || Object.keys(model).length === 0) return;

    container.innerHTML = `
        <div style="display: flex; justify-content: space-between; border-bottom: 1px solid var(--border); padding-bottom: 8px;">
            <span style="color: var(--text-secondary);">Algorithm:</span>
            <span style="font-weight: 600; color: var(--primary-light);">${model.discovery_algorithm}</span>
        </div>
        <div style="display: flex; justify-content: space-between; border-bottom: 1px solid var(--border); padding-bottom: 8px;">
            <span style="color: var(--text-secondary);">Places:</span>
            <span style="font-weight: 600;">${model.num_places}</span>
        </div>
        <div style="display: flex; justify-content: space-between; border-bottom: 1px solid var(--border); padding-bottom: 8px;">
            <span style="color: var(--text-secondary);">Transitions:</span>
            <span style="font-weight: 600;">${model.num_transitions}</span>
        </div>
        <div style="display: flex; justify-content: space-between; border-bottom: 1px solid var(--border); padding-bottom: 8px;">
            <span style="color: var(--text-secondary);">Arcs:</span>
            <span style="font-weight: 600;">${model.num_arcs}</span>
        </div>
        <div style="display: flex; justify-content: space-between; border-bottom: 1px solid var(--border); padding-bottom: 8px;">
            <span style="color: var(--text-secondary);">Fitness:</span>
            <span style="font-weight: 600; color: ${model.fitness > 0.8 ? 'var(--success)' : 'var(--warning)'};">${model.fitness ? model.fitness.toFixed(3) : 'N/A'}</span>
        </div>
        <div style="display: flex; justify-content: space-between; opacity: 0.6; font-size: 10px; margin-top: 4px;">
            <span>Generated:</span>
            <span>${model.discovery_time}</span>
        </div>
    `;
}

async function runOptimizationScan() {
    const btn = document.getElementById('runOptimizationReport');
    const container = document.getElementById('optimizationReportsContent');
    if (!btn || !container) return;

    btn.disabled = true;
    const originalText = btn.textContent;
    btn.textContent = 'Analysing...';
    container.innerHTML = '<div style="grid-column: 1/-1; text-align: center; padding: 30px; color: var(--text-secondary);">🤖 Experts are crunching the data for custom optimization reports...</div>';

    try {
        const response = await fetch('/api/optimize', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });
        const data = await response.json();

        if (data.success) {
            container.innerHTML = data.reports.map(r => `
                <div style="background: var(--bg-card); padding: 18px; border-radius: 10px; border: 1px solid var(--border); transition: all 0.3s ease; display: flex; flex-direction: column; gap: 10px;">
                    <div style="display: flex; align-items: center; gap: 8px;">
                        <span style="font-size: 18px;">👤</span>
                        <h4 style="font-size: 12px; color: var(--secondary-light); text-transform: uppercase; letter-spacing: 0.5px;">${r.expert}</h4>
                    </div>
                    <p style="font-size: 13px; line-height: 1.5; color: var(--text-primary); flex-grow: 1;">${r.report}</p>
                    <div style="background: rgba(139, 92, 246, 0.08); padding: 10px; border-radius: 6px; border-left: 3px solid var(--secondary); margin-top: 10px;">
                        <div style="font-size: 10px; font-weight: 800; color: var(--secondary-light); text-transform: uppercase; margin-bottom: 4px;">Strategy</div>
                        <p style="font-size: 12px; font-weight: 500;">${r.recommendation}</p>
                    </div>
                </div>
            `).join('');
        } else {
            showError(data.error);
        }
    } catch (e) {
        showError('Request failed: ' + e.message);
    } finally {
        btn.disabled = false;
        btn.textContent = originalText;
    }
}

function renderChart(canvasId, type, labels, datasets, options = {}) {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return;

    if (charts[canvasId]) {
        charts[canvasId].destroy();
    }

    const defaultOptions = {
        responsive: true,
        plugins: {
            legend: {
                display: type === 'pie',
                position: 'right'
            }
        },
        scales: type !== 'pie' ? {
            x: { ticks: { color: '#9ca3af' }, grid: { color: '#374151' } },
            y: { ticks: { color: '#9ca3af' }, grid: { color: '#374151' }, beginAtZero: true }
        } : {}
    };

    charts[canvasId] = new Chart(ctx, {
        type: type,
        data: {
            labels: labels,
            datasets: datasets
        },
        options: { ...defaultOptions, ...options }
    });
}

function animateValue(obj, start, end, duration) {
    let startTimestamp = null;
    const step = (timestamp) => {
        if (!startTimestamp) startTimestamp = timestamp;
        const progress = Math.min((timestamp - startTimestamp) / duration, 1);
        obj.innerHTML = Math.floor(progress * (end - start) + start);
        if (progress < 1) {
            window.requestAnimationFrame(step);
        }
    };
    window.requestAnimationFrame(step);
}

// ============ PROCESS DISCOVERY ============
function initDiscovery() {
    document.querySelectorAll('.algo-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.algo-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            state.selectedAlgorithm = btn.dataset.algo;
        });
    });

    document.getElementById('noiseThreshold')?.addEventListener('input', (e) => {
        document.getElementById('noiseValue').textContent = parseFloat(e.target.value).toFixed(1);
    });

    document.getElementById('runDiscovery')?.addEventListener('click', runDiscovery);
}

async function runDiscovery() {
    if (!state.dataLoaded || state.isProcessing) return;

    state.isProcessing = true;
    const btn = document.getElementById('runDiscovery');
    btn.disabled = true;
    btn.textContent = 'Processing...';

    const params = {
        algorithm: state.selectedAlgorithm,
        params: {
            noise_threshold: parseFloat(document.getElementById('noiseThreshold')?.value || 0),
            threshold: parseFloat(document.getElementById('noiseThreshold')?.value || 0.5)
        }
    };

    try {
        const response = await fetch('/api/analyze', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(params)
        });

        const data = await response.json();

        if (data.success) {
            displayDiscoveryResult(data.result);
            updateMetrics(data.result.metrics);
        } else {
            showError(data.error || 'Analysis failed');
        }
    } catch (error) {
        showError('Analysis failed: ' + error.message);
    } finally {
        state.isProcessing = false;
        btn.disabled = false;
        btn.textContent = 'Run Discovery';
    }
}

function displayDiscoveryResult(result) {
    document.getElementById('discoveryResult').style.display = 'block';

    if (result.visualization_url) {
        const img = document.getElementById('petriNetImage');
        img.src = result.visualization_url + '?t=' + Date.now();
        img.alt = `${result.algorithm} Petri Net`;
    }
}

function updateMetrics(metrics) {
    if (!metrics) return;

    const elements = {
        fitness: document.getElementById('metricFitness'),
        precision: document.getElementById('metricPrecision'),
        generalization: document.getElementById('metricGeneralization'),
        simplicity: document.getElementById('metricSimplicity')
    };

    Object.entries(metrics).forEach(([key, value]) => {
        const el = elements[key];
        if (el) {
            const valueEl = el.querySelector('.metric-value');
            const fillEl = el.querySelector('.metric-fill');

            if (value !== null) {
                valueEl.textContent = (value * 100).toFixed(1) + '%';
                fillEl.style.width = (value * 100) + '%';
            } else {
                valueEl.textContent = 'N/A';
                fillEl.style.width = '0%';
            }
        }
    });

    document.getElementById('metricsInfo').style.display = 'none';
}

// ============ CONFORMANCE ============
function initConformance() {
    document.getElementById('runConformance')?.addEventListener('click', runConformance);
}

async function runConformance() {
    if (!state.dataLoaded) {
        showError('Please load data first');
        return;
    }

    const btn = document.getElementById('runConformance');
    btn.disabled = true;
    btn.textContent = 'Calculating...';

    try {
        const response = await fetch('/api/conformance', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });

        const data = await response.json();

        if (data.success) {
            updateMetrics(data.metrics);
            showSuccess('Conformance metrics updated');
        } else {
            showError(data.error || 'Conformance check failed');
        }
    } catch (error) {
        showError('Conformance check failed: ' + error.message);
    } finally {
        btn.disabled = false;
        btn.textContent = 'Recalculate Metrics';
    }
}

// ============ LTL VERIFICATION ============
function initLTL() {
    const patternSelect = document.getElementById('ltlPattern');

    patternSelect?.addEventListener('change', (e) => {
        const selectedOption = e.target.options[e.target.selectedIndex];
        const hasPattern = e.target.value !== '';

        document.getElementById('patternActivities').style.display = hasPattern ? 'grid' : 'none';

        // Hide activity B for single-activity patterns
        const patternValue = e.target.value;
        const needsB = ['response', 'precedence', 'billing_completion', 'code_validation', 'rejection_handling', 'new_first'].includes(patternValue);
        document.getElementById('activityBGroup').style.display = needsB ? 'block' : 'none';

        // Auto-fill activities from data attributes (Hospital Billing patterns)
        const dataA = selectedOption.getAttribute('data-a');
        const dataB = selectedOption.getAttribute('data-b');

        if (dataA) {
            document.getElementById('ltlActivityA').value = dataA;
        }
        if (dataB) {
            document.getElementById('ltlActivityB').value = dataB;
        }
    });

    document.getElementById('verifyLtl')?.addEventListener('click', verifyLTL);
}

async function verifyLTL() {
    if (!state.dataLoaded) return;

    const customFormula = document.getElementById('ltlCustomFormula').value.trim();
    const pattern = document.getElementById('ltlPattern').value;
    const activityA = document.getElementById('ltlActivityA').value.trim();
    const activityB = document.getElementById('ltlActivityB').value.trim();

    // Validate
    if (!customFormula && !pattern) {
        showError('Enter a formula or select a pattern');
        return;
    }

    if (pattern && !activityA) {
        showError('Enter Activity A');
        return;
    }

    if (['response', 'precedence', 'billing_completion', 'code_validation', 'rejection_handling', 'new_first'].includes(pattern) && !activityB) {
        showError('Enter Activity B');
        return;
    }

    const btn = document.getElementById('verifyLtl');
    btn.disabled = true;
    btn.textContent = 'Verifying...';

    try {
        const response = await fetch('/api/verify-ltl', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                custom_formula: customFormula,
                pattern,
                activity_a: activityA,
                activity_b: activityB
            })
        });

        const data = await response.json();

        if (data.success) {
            displayLTLResult(data.result);
        } else {
            showError(data.error || 'Verification failed');
        }
    } catch (error) {
        showError('Verification failed: ' + error.message);
    } finally {
        btn.disabled = false;
        btn.textContent = 'Verify';
    }
}

function displayLTLResult(result) {
    document.getElementById('ltlResult').style.display = 'block';

    const satisfied = result.satisfied;
    const icon = satisfied ? '✓' : '✗';
    const title = satisfied ? 'Satisfied' : 'Violated';
    const headerClass = satisfied ? 'satisfied' : 'violated';

    let violationsHtml = '';
    if (result.violations && result.violations.length > 0) {
        violationsHtml = `
            <div class="violations-list">
                <h4>Violations (${result.violations.length}):</h4>
                ${result.violations.slice(0, 5).map(v => `
                    <div class="violation-item">Trace ${v.trace_id}: ${v.message}</div>
                `).join('')}
            </div>
        `;
    }

    document.getElementById('ltlResultContent').innerHTML = `
        <div class="result-header ${headerClass}">
            <span class="result-icon">${icon}</span>
            <span class="result-title">${title}</span>
        </div>
        
        <div class="result-formula">
            <strong>Formula:</strong> ${result.formula}
        </div>
        
        <p>${result.description}</p>
        
        <div class="result-stats">
            <div class="result-stat">
                <div class="result-stat-value">${result.total_traces}</div>
                <div class="result-stat-label">Total</div>
            </div>
            <div class="result-stat">
                <div class="result-stat-value">${result.satisfying_traces}</div>
                <div class="result-stat-label">Satisfying</div>
            </div>
            <div class="result-stat">
                <div class="result-stat-value">${result.satisfaction_rate}%</div>
                <div class="result-stat-label">Rate</div>
            </div>
        </div>
        
        ${violationsHtml}
    `;
}

// ============ CHAT WIDGET ============
function initChat() {
    const chatToggle = document.getElementById('chatToggle');
    if (chatToggle) {
        chatToggle.addEventListener('click', () => {
            const popup = document.getElementById('chatPopup');
            popup.style.display = popup.style.display === 'none' ? 'flex' : 'none';
        });
    }

    const chatClose = document.getElementById('chatClose');
    if (chatClose) {
        chatClose.addEventListener('click', () => {
            document.getElementById('chatPopup').style.display = 'none';
        });
    }

    const sendBtn = document.getElementById('sendMessage');
    if (sendBtn) {
        sendBtn.addEventListener('click', sendChatMessage);
    }

    const input = document.getElementById('chatInput');
    if (input) {
        input.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                sendChatMessage();
            }
        });
    }
}

async function sendChatMessage() {
    const input = document.getElementById('chatInput');
    const message = input.value.trim();
    if (!message) return;

    // Clear input
    input.value = '';

    // Add User Message
    appendMessage(message, 'user');

    // Create stream placeholder
    const assistantDiv = appendMessage('...', 'assistant', true);

    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                message: message,
                panel_id: state.activePanel
            })
        });

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let fullText = '';
        assistantDiv.querySelector('.message-content').innerHTML = '';

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;

            const chunk = decoder.decode(value);
            const lines = chunk.split('\n\n');

            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    const dataStr = line.slice(6);
                    if (dataStr === '[DONE]') continue;

                    try {
                        const data = JSON.parse(dataStr);
                        fullText += data.token;
                        assistantDiv.querySelector('.message-content').innerHTML = marked.parse(fullText);
                        scrollChat();
                    } catch (e) {
                        // Ignore incomplete chunks
                    }
                }
            }
        }
    } catch (error) {
        assistantDiv.innerHTML = `<div class="message-content text-error">Error: ${error.message}</div>`;
    }
}

function appendMessage(content, type, isStreaming = false) {
    const messagesDiv = document.getElementById('chatMessages');
    const div = document.createElement('div');
    div.className = `message ${type}-message`;
    div.innerHTML = `<div class="message-content">${content ? marked.parse(content) : ''}</div>`;
    messagesDiv.appendChild(div);
    scrollChat();
    return div;
}

function scrollChat() {
    const messagesDiv = document.getElementById('chatMessages');
    messagesDiv.scrollTop = messagesDiv.scrollHeight;
}

// ============ UTILITIES ============
function showError(message) {
    const toast = document.createElement('div');
    toast.className = 'toast toast-error';
    toast.style.cssText = `
        position: fixed;
        bottom: 24px;
        left: 24px;
        background: #ef4444;
        color: white;
        padding: 12px 20px;
        border-radius: 6px;
        font-size: 13px;
        z-index: 9999;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    `;
    toast.textContent = message;
    document.body.appendChild(toast);

    setTimeout(() => toast.remove(), 4000);
}

function showSuccess(message) {
    const toast = document.createElement('div');
    toast.style.cssText = `
        position: fixed;
        bottom: 24px;
        left: 24px;
        background: #10b981;
        color: white;
        padding: 12px 20px;
        border-radius: 6px;
        font-size: 13px;
        z-index: 9999;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    `;
    toast.textContent = message;
    document.body.appendChild(toast);

    setTimeout(() => toast.remove(), 4000);
}
