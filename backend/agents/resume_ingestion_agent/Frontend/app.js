// Dynamic API endpoint detection
const API_BASE = (window.location.protocol === 'file:' || !window.location.host) 
    ? 'http://127.0.0.1:8000' 
    : window.location.origin;

document.addEventListener('DOMContentLoaded', () => {
    checkHealth();
    setupTabs();
    setupDetailTabs();
    setupFileUploads();
    setupForms();
    
    // Copy JSON utility
    document.getElementById('copy-json').addEventListener('click', () => {
        const text = document.getElementById('json-result').textContent;
        navigator.clipboard.writeText(text);
        const copyBtn = document.getElementById('copy-json');
        copyBtn.textContent = 'Copied!';
        setTimeout(() => { copyBtn.textContent = 'Copy JSON'; }, 2000);
    });
});

async function checkHealth() {
    const statusText = document.getElementById('server-status');
    const statusDot = document.getElementById('status-dot');
    
    try {
        const response = await fetch(`${API_BASE}/health`);
        if (response.ok) {
            statusText.textContent = 'Backend Online';
            statusDot.className = 'dot online';
        } else {
            throw new Error('Server error');
        }
    } catch (err) {
        statusText.textContent = 'Backend Offline';
        statusDot.className = 'dot offline';
        console.warn('Backend is unreachable:', err);
    }
}

function setupTabs() {
    const tabBtns = document.querySelectorAll('.nav-item');
    const tabContents = document.querySelectorAll('.tab-content');
    const pageTitle = document.getElementById('page-title');
    const pageSubtitle = document.getElementById('page-subtitle');

    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            tabBtns.forEach(b => b.classList.remove('active'));
            tabContents.forEach(c => c.classList.remove('active'));
            
            btn.classList.add('active');
            const targetTab = btn.dataset.tab;
            document.getElementById(`${targetTab}-tab`).classList.add('active');
            
            if (targetTab === 'parse') {
                pageTitle.textContent = 'Resume Parser';
                pageSubtitle.textContent = 'Extract and structure candidate data from resumes';
            } else {
                pageTitle.textContent = 'Screening & Match';
                pageSubtitle.textContent = 'Compare a resume against a specific Job Description';
            }
            
            // Hide results when switching top-level tabs
            document.getElementById('results-area').classList.add('hidden');
        });
    });
}

function setupDetailTabs() {
    const detailBtns = document.querySelectorAll('.detail-tab-btn');
    const detailContents = document.querySelectorAll('.detail-content');

    detailBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            detailBtns.forEach(b => b.classList.remove('active'));
            detailContents.forEach(c => c.classList.remove('active'));
            
            btn.classList.add('active');
            document.getElementById(`detail-${btn.dataset.detailTab}`).classList.add('active');
        });
    });
}

function setupFileUploads() {
    ['parse', 'screen'].forEach(prefix => {
        const input = document.getElementById(`${prefix}-file`);
        const text = document.getElementById(`${prefix}-file-text`);
        const dropzone = document.getElementById(`${prefix}-dropzone`);

        input.addEventListener('change', (e) => {
            if (e.target.files.length > 0) {
                text.textContent = e.target.files[0].name;
            }
        });

        dropzone.addEventListener('dragover', (e) => {
            e.preventDefault();
            dropzone.classList.add('dragover');
        });

        dropzone.addEventListener('dragleave', (e) => {
            e.preventDefault();
            dropzone.classList.remove('dragover');
        });

        dropzone.addEventListener('drop', (e) => {
            e.preventDefault();
            dropzone.classList.remove('dragover');
            if (e.dataTransfer.files.length > 0) {
                input.files = e.dataTransfer.files;
                text.textContent = e.dataTransfer.files[0].name;
            }
        });
    });
}

function setupForms() {
    const parseForm = document.getElementById('parse-form');
    const screenForm = document.getElementById('screen-form');

    parseForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        await handleSubmission(parseForm, '/v1/parse', 'parse');
    });

    screenForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        await handleSubmission(screenForm, '/api/v1/resume/screen', 'screen');
    });
}

async function handleSubmission(form, endpoint, mode) {
    const btn = form.querySelector('button[type="submit"]');
    const btnText = btn.querySelector('.btn-text');
    const loader = btn.querySelector('.loader');
    
    // UI Loading state
    btn.disabled = true;
    btnText.classList.add('hidden');
    loader.classList.remove('hidden');

    try {
        const formData = new FormData(form);
        
        // Convert options
        const enableOcr = form.querySelector('input[name="enable_ocr"]')?.checked || false;
        formData.set('enable_ocr', enableOcr);
        
        const enableLlm = form.querySelector('input[name="enable_llm_fallback"]');
        if (enableLlm) {
            formData.set('enable_llm_fallback', enableLlm.checked);
        }

        const response = await fetch(`${API_BASE}${endpoint}`, {
            method: 'POST',
            body: formData,
        });

        let result;
        const text = await response.text();
        try {
            result = JSON.parse(text);
        } catch (e) {
            throw new Error(text || "Non-JSON response returned from server");
        }

        if (!response.ok) {
            const errDetail = result.error_details || result.detail || result;
            throw new Error(errDetail.description || errDetail.message || JSON.stringify(errDetail));
        }

        renderDashboard(result, mode);

    } catch (error) {
        alert("Action Failed: " + error.message);
        console.error(error);
    } finally {
        btn.disabled = false;
        btnText.classList.remove('hidden');
        loader.classList.add('hidden');
    }
}

function renderDashboard(data, mode) {
    const resultsArea = document.getElementById('results-area');
    resultsArea.classList.remove('hidden');
    
    // Set Raw JSON Content
    document.getElementById('json-result').textContent = JSON.stringify(data, null, 2);

    // Render Basic Diagnostics
    document.getElementById('diag-parser').textContent = data.parser_used || 'N/A';
    document.getElementById('diag-ocr').textContent = data.ocr_used ? `Yes (${Math.round(data.ocr_confidence * 100)}%)` : 'No';
    document.getElementById('diag-completeness').textContent = data.resume_completeness_score ? `${Math.round(data.resume_completeness_score)}%` : 'N/A';
    document.getElementById('diag-suitability').textContent = data.document_quality_score ? `${Math.round(data.document_quality_score)}/100` : 'N/A';
    document.getElementById('diag-duration').textContent = data.processing_duration_ms ? `${Math.round(data.processing_duration_ms)}ms` : 'N/A';

    // Handle ATS Score
    const atsScoreCard = document.getElementById('card-ats-score');
    if (mode === 'screen' && data.ats_scoring) {
        atsScoreCard.classList.remove('hidden');
        const atsScore = data.ats_scoring.ats_score;
        document.getElementById('val-ats-score').textContent = Math.round(atsScore);
        document.getElementById('bar-ats-score').style.width = `${atsScore}%`;
    } else {
        atsScoreCard.classList.add('hidden');
    }

    // Handle Quality Score
    const qualityScoreVal = data.resume_quality ? data.resume_quality.overall_score : data.overall_resume_score;
    document.getElementById('val-quality-score').textContent = Math.round(qualityScoreVal);
    document.getElementById('bar-quality-score').style.width = `${qualityScoreVal}%`;

    // Handle Grammar Score
    if (data.grammar) {
        document.getElementById('card-grammar-score').classList.remove('hidden');
        document.getElementById('val-grammar-score').textContent = Math.round(data.grammar.grammar_score);
        document.getElementById('bar-grammar-score').style.width = `${data.grammar.grammar_score}%`;
    } else {
        document.getElementById('card-grammar-score').classList.add('hidden');
    }

    // Handle Readability Score
    if (data.readability) {
        document.getElementById('card-readability-score').classList.remove('hidden');
        document.getElementById('val-readability-score').textContent = Math.round(data.readability.readability_score);
        document.getElementById('bar-readability-score').style.width = `${data.readability.readability_score}%`;
    } else {
        document.getElementById('card-readability-score').classList.add('hidden');
    }

    // Render Routing Decision
    const routingPanel = document.getElementById('routing-panel');
    const routingBadge = document.getElementById('routing-badge');
    const routingReason = document.getElementById('routing-reason');

    if (mode === 'screen' && data.routing_decision) {
        routingPanel.classList.remove('hidden');
        const status = data.routing_decision.status;
        routingBadge.textContent = status;
        routingBadge.className = `routing-badge ${status.toLowerCase()}`;
        routingReason.textContent = data.routing_decision.explanation;
    } else {
        routingPanel.classList.add('hidden');
    }

    // Render Profile Details Tab
    document.getElementById('cand-name').textContent = data.candidate_name || 'Name Undetected';
    document.getElementById('cand-email').textContent = data.candidate_email || 'Email Undetected';

    // Parse Nested Experience & Education if available (extract from raw data.profile or fallback)
    const profileData = data.job_match_details?.gap_analysis || data.gap_analysis;
    const expTimeline = document.getElementById('timeline-experience');
    const eduTimeline = document.getElementById('timeline-education');

    expTimeline.innerHTML = '';
    eduTimeline.innerHTML = '';

    // If candidate text preview exists, print preview
    if (data.resume_text_preview) {
        expTimeline.innerHTML += `
            <div class="timeline-entry">
                <div class="timeline-header">
                    <span class="timeline-title">Resume Text Extract</span>
                </div>
                <p class="timeline-desc text-muted" style="white-space: pre-wrap; font-size: 0.8rem;">${data.resume_text_preview}...</p>
            </div>
        `;
    }

    if (profileData) {
        // Experience alignment summary
        expTimeline.innerHTML += `
            <div class="timeline-entry">
                <div class="timeline-header">
                    <span class="timeline-title">Experience Summary</span>
                </div>
                <p class="timeline-desc">${profileData.experience_alignment || 'No details available.'}</p>
            </div>
        `;

        // Education alignment summary
        eduTimeline.innerHTML += `
            <div class="timeline-entry">
                <div class="timeline-header">
                    <span class="timeline-title">Education Credentials</span>
                </div>
                <p class="timeline-desc">${profileData.education_alignment || 'No details available.'}</p>
            </div>
        `;
    } else {
        expTimeline.innerHTML = '<p class="text-muted">No timeline detail parsed.</p>';
        eduTimeline.innerHTML = '<p class="text-muted">No timeline detail parsed.</p>';
    }

    // Render Skill Chips Tab
    const matchingContainer = document.getElementById('chips-matching');
    const partialContainer = document.getElementById('chips-partial');
    const mandatoryContainer = document.getElementById('chips-mandatory');
    const preferredContainer = document.getElementById('chips-preferred');

    matchingContainer.innerHTML = '';
    partialContainer.innerHTML = '';
    mandatoryContainer.innerHTML = '';
    preferredContainer.innerHTML = '';

    const skillGap = data.skill_gap;
    if (mode === 'screen' && skillGap) {
        document.querySelector('[data-detail-tab="gaps"]').classList.remove('hidden');

        // Matching
        if (skillGap.matching_skills && skillGap.matching_skills.length > 0) {
            skillGap.matching_skills.forEach(s => {
                matchingContainer.innerHTML += `<span class="chip match">${s}</span>`;
            });
        } else { matchingContainer.innerHTML = '<span class="text-muted">None</span>'; }

        // Partial
        if (skillGap.partial_matches && Object.keys(skillGap.partial_matches).length > 0) {
            Object.entries(skillGap.partial_matches).forEach(([req, matches]) => {
                partialContainer.innerHTML += `<span class="chip partial">${req} (matches: ${matches.join(', ')})</span>`;
            });
        } else { partialContainer.innerHTML = '<span class="text-muted">None</span>'; }

        // Mandatory missing
        if (skillGap.missing_mandatory_skills && skillGap.missing_mandatory_skills.length > 0) {
            skillGap.missing_mandatory_skills.forEach(s => {
                mandatoryContainer.innerHTML += `<span class="chip missing-mandatory">${s}</span>`;
            });
        } else { mandatoryContainer.innerHTML = '<span class="text-muted">None</span>'; }

        // Preferred missing
        if (skillGap.missing_preferred_skills && skillGap.missing_preferred_skills.length > 0) {
            skillGap.missing_preferred_skills.forEach(s => {
                preferredContainer.innerHTML += `<span class="chip missing-preferred">${s}</span>`;
            });
        } else { preferredContainer.innerHTML = '<span class="text-muted">None</span>'; }

    } else {
        document.querySelector('[data-detail-tab="gaps"]').classList.add('hidden');
    }

    // Render Quality Details Tab
    const qualityGrid = document.getElementById('quality-detail-grid');
    qualityGrid.innerHTML = '';

    if (data.resume_quality && data.resume_quality.category_scores) {
        document.querySelector('[data-detail-tab="quality"]').classList.remove('hidden');
        Object.entries(data.resume_quality.category_scores).forEach(([cat, val]) => {
            const formattedCat = cat.replace(/_/g, ' ');
            qualityGrid.innerHTML += `
                <div class="quality-row">
                    <div class="quality-info">
                        <span class="quality-label">${formattedCat}</span>
                        <span>${Math.round(val)}%</span>
                    </div>
                    <div class="progress-bar-container">
                        <div class="progress-bar-fill" style="width: ${val}%; background: var(--success);"></div>
                    </div>
                </div>
            `;
        });
    } else {
        document.querySelector('[data-detail-tab="quality"]').classList.add('hidden');
    }

    // Scroll to dashboard results
    resultsArea.scrollIntoView({ behavior: 'smooth' });
}
