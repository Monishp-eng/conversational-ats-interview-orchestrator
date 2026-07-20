// Backend API target (points to FastAPI microservice running on port 8000)
const API_BASE = 'http://127.0.0.1:8000';

const SAMPLE_JD = `We are looking for a Senior Software Engineer with strong expertise in Python, FastAPI, PostgreSQL, and Kubernetes.
Responsibilities include building high-concurrency microservices, writing clean unit tests, and optimizing database queries.
Requirements:
- 3+ years of professional experience with Python and FastAPI/Flask
- Strong knowledge of PostgreSQL and Docker/Kubernetes container orchestration
- Experience with AWS or GCP cloud deployments
- Preferred: Experience with OpenTelemetry, Prometheus, and microservices architecture.`;

document.addEventListener('DOMContentLoaded', () => {
    checkHealth();
    setupTabs();
    setupDetailTabs();
    setupFileUploads();
    setupForms();
    setupSampleJdButton();
    
    // Copy JSON utility
    const copyBtn = document.getElementById('copy-json');
    if (copyBtn) {
        copyBtn.addEventListener('click', () => {
            const text = document.getElementById('json-result').textContent;
            navigator.clipboard.writeText(text);
            copyBtn.textContent = 'Copied!';
            setTimeout(() => { copyBtn.textContent = 'Copy JSON'; }, 2000);
        });
    }
});

async function checkHealth() {
    const statusText = document.getElementById('server-status');
    const statusDot = document.getElementById('status-dot');
    
    try {
        const response = await fetch(API_BASE + '/health');
        if (response.ok) {
            const data = await response.json();
            statusText.textContent = 'Backend Connected (127.0.0.1:8000)';
            statusDot.className = 'dot online';
        } else {
            throw new Error('Server error');
        }
    } catch (err) {
        statusText.textContent = 'Backend Offline (127.0.0.1:8000)';
        statusDot.className = 'dot offline';
        console.warn('Backend is unreachable:', err);
    }
}

function setupSampleJdButton() {
    const btn = document.getElementById('btn-fill-sample-jd');
    if (btn) {
        btn.addEventListener('click', () => {
            document.getElementById('jd-text').value = SAMPLE_JD;
        });
    }
}

function setupTabs() {
    const tabBtns = document.querySelectorAll('.nav-item');
    const tabContents = document.querySelectorAll('.tab-content');
    const pageTitle = document.getElementById('page-title');
    const pageSubtitle = document.getElementById('page-subtitle');

    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            tabBtns.forEach(b => {
                b.classList.remove('active');
                b.setAttribute('aria-selected', 'false');
            });
            tabContents.forEach(c => c.classList.remove('active'));
            
            btn.classList.add('active');
            btn.setAttribute('aria-selected', 'true');
            const targetTab = btn.dataset.tab;
            const targetContent = document.getElementById(targetTab + '-tab');
            if (targetContent) {
                targetContent.classList.add('active');
            }
            
            if (targetTab === 'parse') {
                pageTitle.textContent = 'Resume Parser';
                pageSubtitle.textContent = 'Extract and structure candidate data from resumes (/v1/parse)';
            } else {
                pageTitle.textContent = 'Screening & Match';
                pageSubtitle.textContent = 'Compare a resume against a specific Job Description (/api/v1/resume/screen)';
            }
            
            // Hide results & errors when switching top-level tabs
            document.getElementById('results-area').classList.add('hidden');
            hideErrorBanner();
        });
    });
}

function setupDetailTabs() {
    const detailBtns = document.querySelectorAll('.detail-tab-btn');
    const detailContents = document.querySelectorAll('.detail-content');

    detailBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            detailBtns.forEach(b => {
                b.classList.remove('active');
                b.setAttribute('aria-selected', 'false');
            });
            detailContents.forEach(c => c.classList.remove('active'));
            
            btn.classList.add('active');
            btn.setAttribute('aria-selected', 'true');
            const targetDetail = document.getElementById('detail-' + btn.dataset.detailTab);
            if (targetDetail) {
                targetDetail.classList.add('active');
            }
        });
    });
}

function setupFileUploads() {
    ['parse', 'screen'].forEach(prefix => {
        const input = document.getElementById(prefix + '-file');
        const text = document.getElementById(prefix + '-file-text');
        const dropzone = document.getElementById(prefix + '-dropzone');
        const badge = document.getElementById(prefix + '-file-badge');
        const info = document.getElementById(prefix + '-file-info');

        if (!input || !dropzone) return;

        const handleFileSelection = (file) => {
            if (!file) return;
            const kb = (file.size / 1024).toFixed(1);
            text.innerHTML = '';
            const strong = document.createElement('strong');
            strong.textContent = file.name;
            text.appendChild(document.createTextNode('Selected File: '));
            text.appendChild(strong);
            text.appendChild(document.createTextNode(' (' + kb + ' KB)'));

            if (badge && info) {
                info.textContent = file.name + ' (' + kb + ' KB)';
                badge.classList.remove('hidden');
            }
        };

        // Keyboard trigger for dropzone (Enter or Space)
        dropzone.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                input.click();
            }
        });

        input.addEventListener('change', (e) => {
            if (e.target.files && e.target.files.length > 0) {
                handleFileSelection(e.target.files[0]);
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
            if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
                try {
                    const dt = new DataTransfer();
                    dt.items.add(e.dataTransfer.files[0]);
                    input.files = dt.files;
                } catch (err) {
                    console.warn('DataTransfer fallback used');
                }
                handleFileSelection(e.dataTransfer.files[0]);
            }
        });
    });
}

function setupForms() {
    const parseForm = document.getElementById('parse-form');
    const screenForm = document.getElementById('screen-form');

    if (parseForm) {
        parseForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            await handleSubmission(parseForm, '/v1/parse', 'parse');
        });
    }

    if (screenForm) {
        screenForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            await handleSubmission(screenForm, '/api/v1/resume/screen', 'screen');
        });
    }
}

async function handleSubmission(form, endpoint, mode) {
    const btn = form.querySelector('button[type="submit"]');
    const btnText = btn.querySelector('.btn-text');
    const loader = btn.querySelector('.loader');
    const fileInput = form.querySelector('input[type="file"]');
    
    hideErrorBanner();
    document.getElementById('results-area').classList.add('hidden');

    if (!fileInput || !fileInput.files || fileInput.files.length === 0) {
        showErrorBanner({
            code: 'NO_FILE_SELECTED',
            description: 'Please click the upload box or drag a resume file (PDF, JPEG, PNG) to process.',
            recommended_action: 'Select a valid resume file before submitting.'
        });
        return;
    }

    // UI Loading state
    btn.disabled = true;
    btnText.classList.add('hidden');
    loader.classList.remove('hidden');

    try {
        const formData = new FormData(form);
        
        // Ensure file is explicitly set
        if (fileInput.files[0]) {
            formData.set('file', fileInput.files[0]);
        }

        // Convert options
        const enableOcr = form.querySelector('input[name="enable_ocr"]')?.checked || false;
        formData.set('enable_ocr', enableOcr);
        
        const enableLlm = form.querySelector('input[name="enable_llm_fallback"]');
        if (enableLlm) {
            formData.set('enable_llm_fallback', enableLlm.checked);
        }

        const response = await fetch(API_BASE + endpoint, {
            method: 'POST',
            body: formData,
        });

        let result;
        const rawText = await response.text();
        try {
            result = JSON.parse(rawText);
        } catch (e) {
            throw { description: rawText || 'Non-JSON response returned from server', code: 'HTTP_' + response.status };
        }

        if (!response.ok) {
            const errBody = result.detail || result;
            const errDetail = errBody.error_details || errBody;
            if (typeof errDetail === 'object') {
                showErrorBanner(errDetail);
            } else {
                showErrorBanner({ code: 'HTTP_' + response.status, description: errDetail });
            }
            renderDashboard(errBody, mode);
            return;
        }

        renderDashboard(result, mode);

    } catch (error) {
        showErrorBanner({
            code: error.code || 'REQUEST_FAILED',
            description: error.description || error.message || 'Failed to communicate with backend service at http://127.0.0.1:8000.',
            recommended_action: 'Make sure the backend server is running via python main.py.'
        });
        console.error('Submission error:', error);
    } finally {
        btn.disabled = false;
        btnText.classList.remove('hidden');
        loader.classList.add('hidden');
    }
}

function showErrorBanner(err) {
    const banner = document.getElementById('error-banner');
    document.getElementById('err-code').textContent = err.code || 'ERROR';
    document.getElementById('err-desc').textContent = err.description || err.message || JSON.stringify(err);
    document.getElementById('err-action').textContent = err.recommended_action || 'Please verify the document format and payload.';
    document.getElementById('err-ref').textContent = err.support_reference ? 'Ref: ' + err.support_reference : '';
    banner.classList.remove('hidden');
}

function hideErrorBanner() {
    document.getElementById('error-banner').classList.add('hidden');
}

// Safe DOM Helper Function (XSS Prevention)
function createChipElement(text, chipType) {
    const chip = document.createElement('span');
    chip.className = 'chip ' + chipType;
    chip.textContent = text;
    return chip;
}

function renderDashboard(data, mode) {
    const resultsArea = document.getElementById('results-area');
    resultsArea.classList.remove('hidden');
    
    // Set Raw JSON Content (safe text assignment)
    document.getElementById('json-result').textContent = JSON.stringify(data, null, 2);

    // Diagnostics Extraction
    const qr = data.quality_report || {};
    const parserName = qr.parser_selected || data.parser_used || 'PyMuPDF';
    const ocrApplied = qr.ocr_used || data.ocr_used;
    const ocrConfidence = data.ocr_confidence ? Math.round(data.ocr_confidence * 100) : null;

    let completeness = 0;
    if (typeof qr.extraction_completeness === 'number') {
        completeness = Math.round(qr.extraction_completeness * 100);
    } else if (typeof data.resume_completeness_score === 'number') {
        completeness = Math.round(data.resume_completeness_score);
    }

    const duration = Math.round(qr.processing_duration_ms || data.processing_duration_ms || 0);
    const suitability = Math.round(data.document_quality_score || data.document_quality?.score || 100);

    document.getElementById('diag-parser').textContent = parserName;
    document.getElementById('diag-ocr').textContent = ocrApplied ? ('Yes' + (ocrConfidence ? ' (' + ocrConfidence + '%)' : '')) : 'No';
    document.getElementById('diag-completeness').textContent = completeness + '%';
    document.getElementById('diag-suitability').textContent = suitability + '/100';
    document.getElementById('diag-duration').textContent = duration + 'ms';

    // Handle ATS Match Score (Screen mode)
    const atsScoreCard = document.getElementById('card-ats-score');
    let atsScoreVal = 0;

    if (data.ats_scoring && typeof data.ats_scoring.ats_score === 'number') {
        atsScoreVal = data.ats_scoring.ats_score;
    } else if (data.ats_score) {
        atsScoreVal = typeof data.ats_score === 'number' ? data.ats_score : (data.ats_score.overall ?? 0);
    } else if (data.routing?.ats_score) {
        atsScoreVal = data.routing.ats_score;
    } else if (data.routing_decision?.ats_score) {
        atsScoreVal = data.routing_decision.ats_score;
    }

    if (mode === 'screen' || atsScoreVal > 0) {
        atsScoreCard.classList.remove('hidden');
        document.getElementById('val-ats-score').textContent = Math.round(atsScoreVal);
        document.getElementById('bar-ats-score').style.width = Math.min(100, Math.max(0, atsScoreVal)) + '%';
    } else {
        atsScoreCard.classList.add('hidden');
    }

    // Handle Quality Score
    const qualityScoreVal = data.resume_quality?.overall_score ?? data.overall_resume_score ?? data.document_quality?.score ?? suitability;
    document.getElementById('val-quality-score').textContent = Math.round(qualityScoreVal);
    document.getElementById('bar-quality-score').style.width = Math.min(100, Math.max(0, qualityScoreVal)) + '%';

    // Handle Grammar Score
    if (data.grammar) {
        document.getElementById('card-grammar-score').classList.remove('hidden');
        document.getElementById('val-grammar-score').textContent = Math.round(data.grammar.grammar_score);
        document.getElementById('bar-grammar-score').style.width = data.grammar.grammar_score + '%';
    } else {
        document.getElementById('card-grammar-score').classList.add('hidden');
    }

    // Handle Readability Score
    if (data.readability) {
        document.getElementById('card-readability-score').classList.remove('hidden');
        document.getElementById('val-readability-score').textContent = Math.round(data.readability.readability_score);
        document.getElementById('bar-readability-score').style.width = data.readability.readability_score + '%';
    } else {
        document.getElementById('card-readability-score').classList.add('hidden');
    }

    // Render Routing Decision
    const routingPanel = document.getElementById('routing-panel');
    const routingBadge = document.getElementById('routing-badge');
    const routingReason = document.getElementById('routing-reason');

    const routingObj = data.routing_decision || data.routing;
    if (routingObj) {
        routingPanel.classList.remove('hidden');
        const status = routingObj.status || 'UNKNOWN';
        const explanation = routingObj.explanation || routingObj.reason || '';
        routingBadge.textContent = status.toUpperCase();
        routingBadge.className = 'routing-badge ' + status.toLowerCase();
        routingReason.textContent = explanation;
    } else {
        routingPanel.classList.add('hidden');
    }

    // Extract Profile Metadata
    const profileObj = data.profile || data.candidate_profile || data;
    const personalInfo = profileObj.personal_info || {};
    const contactInfo = profileObj.contact_info || {};
    
    const candName = personalInfo.full_name || contactInfo.email || data.candidate_name || 'Candidate Profile Extracted';
    const candEmail = contactInfo.email || data.candidate_email || 'Email Not Specified';
    let candPhoneText = '';
    if (contactInfo.phone) candPhoneText += 'Phone: ' + contactInfo.phone;
    if (contactInfo.location) candPhoneText += (candPhoneText ? ' | ' : '') + 'Location: ' + contactInfo.location;
    if (contactInfo.linkedin) candPhoneText += (candPhoneText ? ' | ' : '') + 'LinkedIn: ' + contactInfo.linkedin;
    if (contactInfo.github) candPhoneText += (candPhoneText ? ' | ' : '') + 'GitHub: ' + contactInfo.github;

    document.getElementById('cand-name').textContent = candName;
    document.getElementById('cand-email').textContent = candEmail;
    document.getElementById('cand-phone').textContent = candPhoneText;

    // DOM-Safe Experience & Education Timelines
    const expTimeline = document.getElementById('timeline-experience');
    const eduTimeline = document.getElementById('timeline-education');

    expTimeline.replaceChildren();
    eduTimeline.replaceChildren();

    // Experience
    const experiences = profileObj.experience || [];
    if (experiences.length > 0) {
        experiences.forEach(exp => {
            const title = exp.title || exp.job_title || 'Position';
            const company = exp.company || exp.company_name || 'Company';
            const startDate = exp.start_date || (exp.date_range ? exp.date_range.start_date : '');
            const endDate = exp.is_current ? 'Present' : (exp.end_date || (exp.date_range ? exp.date_range.end_date : ''));
            const dates = (startDate || endDate) ? (startDate + ' - ' + endDate) : '';
            const summary = exp.description || (exp.responsibilities ? exp.responsibilities.join(' ') : '');

            const entry = document.createElement('div');
            entry.className = 'timeline-entry';

            const header = document.createElement('div');
            header.className = 'timeline-header';

            const titleSpan = document.createElement('span');
            titleSpan.className = 'timeline-title';
            titleSpan.textContent = title + ' @ ' + company;

            const dateSpan = document.createElement('span');
            dateSpan.className = 'timeline-date';
            dateSpan.textContent = dates;

            header.appendChild(titleSpan);
            header.appendChild(dateSpan);

            const desc = document.createElement('p');
            desc.className = 'timeline-desc text-muted';
            desc.textContent = summary;

            if (exp.technologies && exp.technologies.length > 0) {
                const techSmall = document.createElement('small');
                techSmall.className = 'text-muted';
                techSmall.style.display = 'block';
                techSmall.style.marginTop = '0.25rem';
                techSmall.textContent = 'Technologies: ' + exp.technologies.join(', ');
                desc.appendChild(techSmall);
            }

            entry.appendChild(header);
            entry.appendChild(desc);
            expTimeline.appendChild(entry);
        });
    } else if (data.resume_text_preview) {
        const entry = document.createElement('div');
        entry.className = 'timeline-entry';
        const header = document.createElement('div');
        header.className = 'timeline-header';
        const titleSpan = document.createElement('span');
        titleSpan.className = 'timeline-title';
        titleSpan.textContent = 'Extracted Text Preview';
        header.appendChild(titleSpan);

        const desc = document.createElement('p');
        desc.className = 'timeline-desc text-muted';
        desc.style.whiteSpace = 'pre-wrap';
        desc.textContent = data.resume_text_preview + '...';

        entry.appendChild(header);
        entry.appendChild(desc);
        expTimeline.appendChild(entry);
    } else {
        const emptyState = document.createElement('div');
        emptyState.className = 'empty-state-card';
        emptyState.textContent = 'No structured work experience parsed.';
        const hint = document.createElement('small');
        hint.textContent = 'If this is a scanned document, ensure "Enable OCR Fallback" is checked.';
        emptyState.appendChild(hint);
        expTimeline.appendChild(emptyState);
    }

    // Education
    const educations = profileObj.education || [];
    if (educations.length > 0) {
        educations.forEach(edu => {
            const degree = edu.degree || edu.degree_name || 'Degree';
            const school = edu.institution || edu.institution_name || 'Institution';
            const field = edu.field_of_study ? (' (' + edu.field_of_study + ')') : '';
            const startDate = edu.start_date || (edu.date_range ? edu.date_range.start_date : '');
            const endDate = edu.end_date || (edu.date_range ? edu.date_range.end_date : '');
            const dates = (startDate || endDate) ? (startDate + ' - ' + endDate) : '';

            const entry = document.createElement('div');
            entry.className = 'timeline-entry';

            const header = document.createElement('div');
            header.className = 'timeline-header';

            const titleSpan = document.createElement('span');
            titleSpan.className = 'timeline-title';
            titleSpan.textContent = degree + field;

            const dateSpan = document.createElement('span');
            dateSpan.className = 'timeline-date';
            dateSpan.textContent = dates;

            header.appendChild(titleSpan);
            header.appendChild(dateSpan);

            const subtitle = document.createElement('div');
            subtitle.className = 'timeline-subtitle';
            subtitle.textContent = school;

            entry.appendChild(header);
            entry.appendChild(subtitle);
            eduTimeline.appendChild(entry);
        });
    } else {
        const emptyState = document.createElement('div');
        emptyState.className = 'empty-state-card';
        emptyState.textContent = 'No structured education parsed.';
        eduTimeline.appendChild(emptyState);
    }

    // Extracted Skills Categorization (Supports both Parse and Screen responses)
    const renderSkillChips = (containerId, skillsList, chipType) => {
        const container = document.getElementById(containerId);
        container.replaceChildren();
        if (skillsList && skillsList.length > 0) {
            skillsList.forEach(s => {
                container.appendChild(createChipElement(s, chipType));
            });
        } else {
            const muted = document.createElement('span');
            muted.className = 'text-muted';
            muted.textContent = 'None';
            container.appendChild(muted);
        }
    };

    const skillsObj = profileObj.skills || {};
    let techSkills = skillsObj.technical || [];
    let softSkills = skillsObj.soft || [];
    let toolsSkills = (skillsObj.tools || []).concat(skillsObj.frameworks || []);
    let otherSkills = (skillsObj.languages || []).concat(skillsObj.databases || []).concat(skillsObj.cloud || []).concat(skillsObj.other || []);

    // Fallback to screening skill gap if parsed profile skills are empty
    const skillGap = data.skill_gap;
    if (techSkills.length === 0 && skillGap && skillGap.matching_skills) {
        techSkills = skillGap.matching_skills;
    }
    if (softSkills.length === 0 && skillGap && skillGap.partial_matches) {
        softSkills = Object.keys(skillGap.partial_matches);
    }
    if (toolsSkills.length === 0 && skillGap && skillGap.missing_preferred_skills) {
        toolsSkills = skillGap.missing_preferred_skills;
    }
    if (otherSkills.length === 0 && skillGap && skillGap.missing_mandatory_skills) {
        otherSkills = skillGap.missing_mandatory_skills;
    }

    renderSkillChips('chips-skills-technical', techSkills, 'match');
    renderSkillChips('chips-skills-soft', softSkills, 'partial');
    renderSkillChips('chips-skills-tools', toolsSkills, 'missing-preferred');
    renderSkillChips('chips-skills-other', otherSkills, 'missing-mandatory');

    // Skill Gap Analysis (Screen mode)
    const matchingContainer = document.getElementById('chips-matching');
    const partialContainer = document.getElementById('chips-partial');
    const mandatoryContainer = document.getElementById('chips-mandatory');
    const preferredContainer = document.getElementById('chips-preferred');

    matchingContainer.replaceChildren();
    partialContainer.replaceChildren();
    mandatoryContainer.replaceChildren();
    preferredContainer.replaceChildren();

    if (skillGap) {
        document.querySelector('[data-detail-tab="gaps"]').classList.remove('hidden');

        // Matching
        if (skillGap.matching_skills && skillGap.matching_skills.length > 0) {
            skillGap.matching_skills.forEach(s => matchingContainer.appendChild(createChipElement(s, 'match')));
        } else { matchingContainer.innerHTML = '<span class="text-muted">None</span>'; }

        // Partial
        if (skillGap.partial_matches && Object.keys(skillGap.partial_matches).length > 0) {
            Object.entries(skillGap.partial_matches).forEach(([req, matches]) => {
                partialContainer.appendChild(createChipElement(req + ' (matches: ' + matches.join(', ') + ')', 'partial'));
            });
        } else { partialContainer.innerHTML = '<span class="text-muted">None</span>'; }

        // Mandatory missing
        if (skillGap.missing_mandatory_skills && skillGap.missing_mandatory_skills.length > 0) {
            skillGap.missing_mandatory_skills.forEach(s => mandatoryContainer.appendChild(createChipElement(s, 'missing-mandatory')));
        } else { mandatoryContainer.innerHTML = '<span class="text-muted">None</span>'; }

        // Preferred missing
        if (skillGap.missing_preferred_skills && skillGap.missing_preferred_skills.length > 0) {
            skillGap.missing_preferred_skills.forEach(s => preferredContainer.appendChild(createChipElement(s, 'missing-preferred')));
        } else { preferredContainer.innerHTML = '<span class="text-muted">None</span>'; }

    } else {
        document.querySelector('[data-detail-tab="gaps"]').classList.add('hidden');
    }

    // Quality Report Category Scores
    const qualityGrid = document.getElementById('quality-detail-grid');
    qualityGrid.replaceChildren();

    const catScores = data.resume_quality?.category_scores || data.document_quality?.metrics;
    if (catScores) {
        document.querySelector('[data-detail-tab="quality"]').classList.remove('hidden');
        Object.entries(catScores).forEach(([cat, val]) => {
            if (typeof val === 'number') {
                const formattedCat = cat.replace(/_/g, ' ');
                const row = document.createElement('div');
                row.className = 'quality-row';

                const info = document.createElement('div');
                info.className = 'quality-info';

                const labelSpan = document.createElement('span');
                labelSpan.className = 'quality-label';
                labelSpan.textContent = formattedCat;

                const valSpan = document.createElement('span');
                valSpan.textContent = Math.round(val) + '%';

                info.appendChild(labelSpan);
                info.appendChild(valSpan);

                const barContainer = document.createElement('div');
                barContainer.className = 'progress-bar-container';

                const barFill = document.createElement('div');
                barFill.className = 'progress-bar-fill';
                barFill.style.width = val + '%';
                barFill.style.background = 'var(--success)';

                barContainer.appendChild(barFill);
                row.appendChild(info);
                row.appendChild(barContainer);

                qualityGrid.appendChild(row);
            }
        });
    } else {
        document.querySelector('[data-detail-tab="quality"]').classList.add('hidden');
    }

    // Smooth scroll down to results section
    setTimeout(() => {
        resultsArea.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 100);
}
