/* ================================================================
   ADA TURBO v2.0 — XSS-SAFE API, STREAMING, KANBAN, BRAND & DEMO
   ================================================================ */
let sseSource = null;
let sseActive = false;
let printingTimer = null;
let activeTerminalContext = null;
let setupMode = 'uvx';
let cachedConfig = null;
let currentAIProvider = 'builtin';
let envKeyStatus = {};

/* ---- XSS Safety Helper ---- */
function escapeHtml(str) {
    return String(str ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function formatInlineSafe(raw) {
    let s = escapeHtml(raw);
    s = s.replace(/\*\*(.*?)\*\*/g, '<strong style="color:#ffb000">$1</strong>');
    s = s.replace(/`([^`]+)`/g, '<code style="color:#38bdf8">$1</code>');
    return s;
}

function parseMarkdown(text) {
    if (!text) return '';
    const lines = String(text).split('\n');
    let inList = false;
    let html = '';

    lines.forEach(line => {
        const cleanLine = line.trim();
        if (cleanLine.startsWith('# ')) {
            if (inList) { html += '</ul>'; inList = false; }
            html += `<h1>${formatInlineSafe(cleanLine.slice(2))}</h1>`;
        } else if (cleanLine.startsWith('## ')) {
            if (inList) { html += '</ul>'; inList = false; }
            html += `<h2>${formatInlineSafe(cleanLine.slice(3))}</h2>`;
        } else if (cleanLine.startsWith('### ')) {
            if (inList) { html += '</ul>'; inList = false; }
            html += `<h3>${formatInlineSafe(cleanLine.slice(4))}</h3>`;
        } else if (cleanLine.startsWith('- ') || cleanLine.startsWith('* ')) {
            if (!inList) { html += '<ul>'; inList = true; }
            let content = cleanLine.slice(2);
            if (content.startsWith('[ ]')) {
                content = '<span style="color:#ef4444">[ ]</span> ' + formatInlineSafe(content.slice(3));
            } else if (content.startsWith('[x]')) {
                content = '<span style="color:#10b981">[x]</span> ' + formatInlineSafe(content.slice(3));
            } else {
                content = formatInlineSafe(content);
            }
            html += `<li>${content}</li>`;
        } else if (cleanLine === '') {
            if (inList) { html += '</ul>'; inList = false; }
            html += '<br>';
        } else {
            if (inList) { html += '</ul>'; inList = false; }
            html += `<p>${formatInlineSafe(line)}</p>`;
        }
    });
    if (inList) html += '</ul>';
    return html;
}

/* ---- Standalone GitHub Pages Demo Mode Detection ---- */
function enableDemoMode() {
    demoMode = true;
    const pill = document.getElementById('demo-pill');
    if (pill) pill.style.display = 'inline-block';
    const dot = document.getElementById('conn-dot');
    if (dot) dot.classList.add('disconnected');
    const lbl = document.getElementById('conn-label');
    if (lbl) lbl.textContent = TRANSLATIONS[currentLang].disconnected;
}

/* ---- Hydrate Activity History on Page Load ---- */
function hydrateHistory() {
    fetch('/api/status')
        .then(r => {
            if (!r.ok) throw new Error('offline');
            return r.json();
        })
        .then(data => {
            demoMode = false;
            const pill = document.getElementById('demo-pill');
            if (pill) pill.style.display = 'none';
            if (data && Array.isArray(data.history) && data.history.length > 0) {
                activityLog = [];
                // Insert oldest-first so addLogEntry places newest on top
                data.history.slice(0, 20).reverse().forEach(h => {
                    addLogEntry(
                        h.agent || 'Müdür',
                        h.command || '',
                        h.task || '',
                        h.deliverable_id || null,
                        h.status || 'started',
                        h.timestamp || null
                    );
                });
                lastTimestamp = data.timestamp || 0;
            }
        })
        .catch(() => enableDemoMode());
}

/* ---- Real-Time Server-Sent Events ---- */
function initSSE() {
    if (!window.EventSource) return;
    if (sseSource) sseSource.close();
    try {
        sseSource = new EventSource('/api/events');
        sseSource.onopen = () => {
            sseActive = true;
            demoMode = false;
            const pill = document.getElementById('demo-pill');
            if (pill) pill.style.display = 'none';
            const dot = document.getElementById('conn-dot');
            if (dot) dot.classList.remove('disconnected');
            const lbl = document.getElementById('conn-label');
            if (lbl) lbl.textContent = TRANSLATIONS[currentLang].connected_sse;
        };
        sseSource.onmessage = (e) => {
            try {
                const data = JSON.parse(e.data);
                if (data.type === 'agent_action' && data.agent) {
                    if (data.status === 'completed') {
                        markAgentCompleted(data.agent, data.command || '', data.task || '', data.deliverable_id || null);
                    } else {
                        triggerWork(data.agent, data.command || '', data.task || '', data.deliverable_id || null);
                    }
                }
            } catch (_) { /* keepalive */ }
        };
        sseSource.onerror = () => {
            sseActive = false;
            enableDemoMode();
        };
    } catch (_) {
        enableDemoMode();
    }
}

/* ---- Terminal Viewer (Loads REAL Saved Deliverable if available!) ---- */
function openTerminal(agentName, command, task, deliverableId = null) {
    const a = resolveAgentObj(agentName);
    const slug = a ? a.slug : '';
    activeTerminalContext = { agentName, command, task, slug, deliverableId, markdown: '' };

    const modal = document.getElementById('terminal-modal');
    const titleText = document.getElementById('terminal-title-text');
    const output = document.getElementById('terminal-output');
    const liveBtn = document.getElementById('btn-terminal-live-ai');
    const usageEl = document.getElementById('terminal-usage-bar');
    if (liveBtn) liveBtn.style.display = 'inline-block';
    if (usageEl) usageEl.textContent = '';

    const t = TRANSLATIONS[currentLang];
    const displayName = a ? (t.agents[a.slug] || agentName) : agentName;
    if (titleText) {
        titleText.textContent = `> ${currentLang === 'TR' ? 'SİSTEM ÇIKTISI' : 'SYSTEM OUTPUT'} - ${displayName.toUpperCase()} / ${(command || '').toUpperCase()}`;
    }
    if (modal) modal.style.display = 'flex';
    if (output) output.innerHTML = `<p style="color:#39ff14">&gt; ${currentLang === 'TR' ? 'Yükleniyor...' : 'Loading...'}</p><span class="terminal-cursor"></span>`;

    if (deliverableId && !demoMode) {
        fetch(`/api/deliverables/${encodeURIComponent(deliverableId)}`)
            .then(r => { if (!r.ok) throw new Error('missing'); return r.json(); })
            .then(item => {
                activeTerminalContext.markdown = item.markdown || '';
                if (output) output.innerHTML = parseMarkdown(item.markdown || '');
                if (usageEl && item.usage) {
                    usageEl.textContent = `Saved ID: ${item.id} | Model: ${item.model || item.provider} | Tokens: ${item.usage.input_tokens || 0}→${item.usage.output_tokens || 0} ($${item.usage.cost_usd || 0})`;
                }
            })
            .catch(() => fetchFallbackTemplateOutput(slug, command, task, output));
        return;
    }

    if (demoMode) {
        const md = `# ${displayName} (${command})\n\n## Demo Mode Output\n- Task: ${task || 'N/A'}\n- Run locally with \`uvx ada-turbo-ai-mcp\` for full MCP & Live AI streaming.\n`;
        activeTerminalContext.markdown = md;
        if (output) output.innerHTML = parseMarkdown(md);
        return;
    }

    fetchFallbackTemplateOutput(slug, command, task, output);
}

function fetchFallbackTemplateOutput(slug, command, task, output) {
    fetch(`/api/output?agent=${encodeURIComponent(slug)}&command=${encodeURIComponent(command || '')}&task=${encodeURIComponent(task || '')}&lang=${currentLang.toLowerCase()}`)
        .then(r => r.json())
        .then(data => {
            const md = data.markdown || '';
            if (activeTerminalContext) activeTerminalContext.markdown = md;
            if (output) output.innerHTML = parseMarkdown(md) + '<span class="terminal-cursor"></span>';
        })
        .catch(err => {
            if (output) output.innerHTML = `<p style="color:#ef4444">${escapeHtml('Connection Error: ' + err.message)}</p>`;
        });
}

function downloadActiveTerminalMd() {
    if (!activeTerminalContext) return;
    if (activeTerminalContext.deliverableId && !demoMode) {
        window.open(`/api/deliverables/${encodeURIComponent(activeTerminalContext.deliverableId)}/download`, '_blank');
        return;
    }
    const blob = new Blob([activeTerminalContext.markdown || ''], { type: 'text/markdown;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `${activeTerminalContext.slug || 'ada-output'}.md`;
    a.click();
    URL.revokeObjectURL(a.href);
}

function closeTerminal() {
    clearInterval(printingTimer);
    const modal = document.getElementById('terminal-modal');
    if (modal) modal.style.display = 'none';
}

/* ---- Streaming SSE POST Consumer ---- */
async function streamLLMRequest(payload, onDelta, onDone, onError) {
    try {
        const res = await fetch('/api/llm-stream', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (!res.ok || !res.body) {
            throw new Error(`HTTP ${res.status}`);
        }
        const reader = res.body.getReader();
        const decoder = new TextDecoder('utf-8');
        let buf = '';
        while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            buf += decoder.decode(value, { stream: true });
            const parts = buf.split('\n\n');
            buf = parts.pop() || '';
            for (const part of parts) {
                const line = part.trim();
                if (!line.startsWith('data:')) continue;
                try {
                    const evt = JSON.parse(line.slice(5).trim());
                    if (evt.type === 'delta') onDelta(evt.text || '');
                    else if (evt.type === 'done') onDone(evt);
                    else if (evt.type === 'error') onError(evt.error || 'Unknown streaming error');
                } catch (_) { /* ignore malformed chunk */ }
            }
        }
    } catch (err) {
        onError(err.message || String(err));
    }
}

/* ---- Live AI inside Terminal ---- */
function runTerminalLiveAI() {
    if (!activeTerminalContext) return;
    const { agentName, command, task, slug } = activeTerminalContext;
    const output = document.getElementById('terminal-output');
    const btn = document.getElementById('btn-terminal-live-ai');
    const usageEl = document.getElementById('terminal-usage-bar');
    const conf = getAIConfig();

    if (btn) btn.disabled = true;
    let raw = '';
    if (output) output.innerHTML = '';

    streamLLMRequest(
        {
            provider: conf.provider,
            apiKey: conf.apiKey,
            model: conf.model,
            baseUrl: conf.baseUrl,
            agent: agentName,
            agentSlug: slug,
            komut: command,
            gorev: task,
            lang: currentLang.toLowerCase()
        },
        (chunk) => {
            raw += chunk;
            if (output) {
                output.innerHTML = parseMarkdown(raw) + '<span class="terminal-cursor"></span>';
                output.scrollTop = output.scrollHeight;
            }
        },
        (doneEvt) => {
            if (btn) btn.disabled = false;
            activeTerminalContext.markdown = doneEvt.output || raw;
            activeTerminalContext.deliverableId = doneEvt.deliverable_id || null;
            if (output) output.innerHTML = parseMarkdown(activeTerminalContext.markdown);
            const u = doneEvt.usage || {};
            if (usageEl) {
                usageEl.textContent = `Model: ${doneEvt.model || conf.provider} | Tokens: ${u.input_tokens || 0}→${u.output_tokens || 0} | Est: $${u.cost_usd || 0}`;
            }
            if (window.ADAAudio) window.ADAAudio.playComplete();
        },
        (errMsg) => {
            if (btn) btn.disabled = false;
            if (output) output.innerHTML = `<p style="color:#ef4444">${escapeHtml('AI Error: ' + errMsg)}</p>`;
            if (window.ADAAudio) window.ADAAudio.playError();
        }
    );
}

/* ---- Playground Modal (Workflows, Multi-Agent Pipelines & Streaming AI) ---- */
function openPlaygroundModal() {
    const modal = document.getElementById('playground-modal');
    if (modal) modal.style.display = 'flex';
    const select = document.getElementById('play-command');
    if (select && (select.children.length === 0 || select.dataset.lang !== currentLang)) {
        select.dataset.lang = currentLang;
        if (demoMode) {
            populatePlaygroundFallback(select);
            return;
        }
        Promise.all([
            fetch(`/api/commands?lang=${currentLang.toLowerCase()}`).then(r => r.json()),
            fetch(`/api/pipelines?lang=${currentLang.toLowerCase()}`).then(r => r.json()).catch(() => [])
        ]).then(([cmds, pipes]) => {
            select.innerHTML = '';
            if (Array.isArray(pipes) && pipes.length > 0) {
                const pg = document.createElement('optgroup');
                pg.label = currentLang === 'TR' ? '★ Çoklu Ajan Pipeline' : '★ Multi-Agent Pipelines';
                pipes.forEach(p => {
                    const opt = document.createElement('option');
                    opt.value = `pipeline:${p.id}`;
                    opt.textContent = `▶ ${p.title} (${p.steps.length})`;
                    pg.appendChild(opt);
                });
                select.appendChild(pg);
            }
            cmds.forEach(item => {
                const og = document.createElement('optgroup');
                og.label = item.title;
                item.commands.forEach(cmd => {
                    const opt = document.createElement('option');
                    opt.value = cmd;
                    opt.textContent = cmd;
                    og.appendChild(opt);
                });
                select.appendChild(og);
            });
        }).catch(() => populatePlaygroundFallback(select));
    }
}

function populatePlaygroundFallback(select) {
    select.innerHTML = '';
    const pg = document.createElement('optgroup');
    pg.label = '★ Pipelines (Demo)';
    DEMO_PIPELINES.forEach(p => {
        const opt = document.createElement('option');
        opt.value = `pipeline:${p.id}`;
        opt.textContent = `▶ ${currentLang === 'TR' ? p.title_tr : p.title_en}`;
        pg.appendChild(opt);
    });
    select.appendChild(pg);
    const og = document.createElement('optgroup');
    og.label = 'Agents';
    Object.values(AGENT_COMMANDS).forEach(v => {
        const opt = document.createElement('option');
        opt.value = v.cmd;
        opt.textContent = v.cmd;
        og.appendChild(opt);
    });
    select.appendChild(og);
}

function closePlaygroundModal() {
    const modal = document.getElementById('playground-modal');
    if (modal) modal.style.display = 'none';
}

function runPlaygroundWorkflow() {
    const sel = document.getElementById('play-command').value;
    const gorev = document.getElementById('play-task').value;
    const output = document.getElementById('playground-output');
    if (!sel) return;

    if (sel.startsWith('pipeline:')) {
        runPlaygroundPipeline();
        return;
    }
    if (demoMode) {
        output.textContent = `[DEMO MODE] Command: ${sel}\nContext: ${gorev}\n\nRun locally with: uvx ada-turbo-ai-mcp`;
        return;
    }
    output.textContent = currentLang === 'TR' ? 'Workflow üretiliyor...' : 'Generating workflow...';
    fetch('/api/workflow', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ komut: sel, gorev, lang: currentLang.toLowerCase() })
    })
        .then(r => r.json())
        .then(data => { output.textContent = data.workflow || data.error || ''; })
        .catch(err => { output.textContent = 'Error: ' + err.message; });
}

function runPlaygroundPipeline() {
    const sel = document.getElementById('play-command').value;
    const gorev = document.getElementById('play-task').value;
    const output = document.getElementById('playground-output');
    const pipeId = sel.startsWith('pipeline:') ? sel.slice(9) : 'lansman';

    if (demoMode) {
        const found = DEMO_PIPELINES.find(p => p.id === pipeId) || DEMO_PIPELINES[0];
        found.agents.forEach((ag, i) => setTimeout(() => triggerWork(ag, `[${pipeId}]`, gorev || 'Demo pipeline'), i * 350));
        output.textContent = `[DEMO PIPELINE] ${found.title_en}\nAgents dispatched: ${found.agents.join(' → ')}`;
        return;
    }

    output.textContent = currentLang === 'TR' ? 'Pipeline başlatılıyor...' : 'Starting pipeline...';
    fetch('/api/pipeline', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pipeline: pipeId, gorev, lang: currentLang.toLowerCase() })
    })
        .then(r => r.json())
        .then(data => {
            output.textContent = data.workflow || data.error || '';
        })
        .catch(err => { output.textContent = 'Error: ' + err.message; });
}

function runPlaygroundLiveAI() {
    const komutRaw = document.getElementById('play-command').value;
    const komut = komutRaw.startsWith('pipeline:') ? '/strateji yaratici-brief' : komutRaw;
    const gorev = document.getElementById('play-task').value;
    const output = document.getElementById('playground-output');
    const usageBar = document.getElementById('playground-usage-bar');
    const btn = document.getElementById('btn-run-live-ai');
    if (!komut) return;

    if (demoMode) {
        output.textContent = `[DEMO MODE] Start the local server (\`uvx ada-turbo-ai-mcp\`) to stream from Gemini, OpenAI, Claude, or Ollama.`;
        return;
    }

    const conf = getAIConfig();
    btn.disabled = true;
    btn.textContent = TRANSLATIONS[currentLang].live_ai_generating;
    output.textContent = '';
    if (usageBar) usageBar.textContent = '';

    streamLLMRequest(
        {
            provider: conf.provider,
            apiKey: conf.apiKey,
            model: conf.model,
            baseUrl: conf.baseUrl,
            komut,
            gorev,
            lang: currentLang.toLowerCase()
        },
        (chunk) => {
            output.textContent += chunk;
            output.scrollTop = output.scrollHeight;
        },
        (doneEvt) => {
            btn.disabled = false;
            btn.textContent = TRANSLATIONS[currentLang].run_live_ai;
            const u = doneEvt.usage || {};
            if (usageBar) {
                usageBar.textContent = `Model: ${doneEvt.model || conf.provider} | Tokens: ${u.input_tokens || 0}→${u.output_tokens || 0} | Est: $${u.cost_usd || 0} | Saved: ${doneEvt.deliverable_id || '-'}`;
            }
            if (window.ADAAudio) window.ADAAudio.playComplete();
        },
        (errMsg) => {
            btn.disabled = false;
            btn.textContent = TRANSLATIONS[currentLang].run_live_ai;
            output.textContent = `ERROR: ${errMsg}`;
            if (window.ADAAudio) window.ADAAudio.playError();
        }
    );
}

function copyPlaygroundOutput() {
    const text = document.getElementById('playground-output').textContent;
    navigator.clipboard.writeText(text).then(() => alert(TRANSLATIONS[currentLang].copied));
}

/* ---- Setup Wizard (uvx vs Local Python Toggle) ---- */
function openSetupModal() {
    const modal = document.getElementById('setup-modal');
    if (modal) modal.style.display = 'flex';
    const uvxDefault = {
        antigravity: { mcpServers: { "ada-turbo": { command: "uvx", args: ["ada-turbo-ai-mcp"] } } },
        cursor: { mcpServers: { "ada-turbo": { command: "uvx", args: ["ada-turbo-ai-mcp"] } } },
        claude_desktop: { mcpServers: { "ada-turbo": { command: "uvx", args: ["ada-turbo-ai-mcp"] } } },
        claude_code: "claude mcp add ada-turbo -- uvx ada-turbo-ai-mcp"
    };
    if (demoMode) {
        cachedConfig = { uvx: uvxDefault, local: uvxDefault };
        renderSetupConfigs();
        return;
    }
    fetch('/api/config')
        .then(r => r.json())
        .then(data => { cachedConfig = data; renderSetupConfigs(); })
        .catch(() => { cachedConfig = { uvx: uvxDefault, local: uvxDefault }; renderSetupConfigs(); });
}

function switchSetupMode(mode) {
    setupMode = mode;
    const bUvx = document.getElementById('btn-setup-uvx');
    const bLoc = document.getElementById('btn-setup-local');
    if (bUvx) bUvx.style.borderColor = mode === 'uvx' ? '#34d399' : '#334155';
    if (bLoc) bLoc.style.borderColor = mode === 'local' ? '#34d399' : '#334155';
    renderSetupConfigs();
}

function renderSetupConfigs() {
    if (!cachedConfig) return;
    const block = cachedConfig[setupMode] || cachedConfig;
    const set = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = typeof val === 'string' ? val : JSON.stringify(val, null, 2); };
    set('code-antigravity', block.antigravity);
    set('code-cursor', block.cursor);
    set('code-claudedesktop', block.claude_desktop);
    set('code-claudecode', block.claude_code);
}

function closeSetupModal() { const m = document.getElementById('setup-modal'); if (m) m.style.display = 'none'; }

function switchSetupTab(tabId) {
    document.querySelectorAll('.setup-tab-btn').forEach(btn => {
        btn.classList.remove('active');
        btn.style.background = '#0c0e12';
        btn.style.color = '#a0a6b5';
    });
    const activeBtn = document.getElementById(`tab-${tabId}`);
    if (activeBtn) { activeBtn.classList.add('active'); activeBtn.style.background = '#20222b'; activeBtn.style.color = '#fff'; }
    document.querySelectorAll('.setup-tab-content').forEach(c => c.style.display = 'none');
    const tgt = document.getElementById(`${tabId}-content`);
    if (tgt) tgt.style.display = 'flex';
}

function copySetupCode(elId) {
    const code = document.getElementById(elId).textContent;
    navigator.clipboard.writeText(code).then(() => alert(TRANSLATIONS[currentLang].copied));
}

/* ---- AI Engine Modal (Builtin, Gemini, OpenAI, Claude, Ollama, Custom) ---- */
function getAIConfig() {
    return {
        provider: localStorage.getItem('ada_ai_provider') || 'builtin',
        apiKey: localStorage.getItem('ada_ai_key') || '',
        model: localStorage.getItem('ada_ai_model') || '',
        baseUrl: localStorage.getItem('ada_ai_base_url') || ''
    };
}

function updateAIStatusBadge() {
    const conf = getAIConfig();
    const btn = document.getElementById('btn-ai-status');
    if (!btn) return;
    const t = TRANSLATIONS[currentLang];
    const map = {
        builtin: [t.ai_badge_builtin, '#fbbf24', '#f59e0b'],
        gemini: [t.ai_badge_gemini, '#38bdf8', '#0284c7'],
        openai: [t.ai_badge_openai, '#34d399', '#10b981'],
        anthropic: [t.ai_badge_anthropic, '#c084fc', '#9333ea'],
        ollama: [t.ai_badge_ollama, '#f472b6', '#db2777'],
        custom: [t.ai_badge_custom, '#93c5fd', '#2563eb']
    };
    const [txt, color, border] = map[conf.provider] || map.builtin;
    btn.textContent = txt;
    btn.style.color = color;
    btn.style.borderColor = border;
}

function openAIEngineModal() {
    const modal = document.getElementById('ai-engine-modal');
    if (modal) modal.style.display = 'flex';
    const conf = getAIConfig();
    document.getElementById('ai-api-key').value = conf.apiKey;
    document.getElementById('ai-model-name').value = conf.model;
    const urlEl = document.getElementById('ai-base-url');
    if (urlEl) urlEl.value = conf.baseUrl;
    document.getElementById('ai-test-status').textContent = '';

    if (!demoMode) {
        fetch('/api/ai-env-status')
            .then(r => r.json())
            .then(d => { envKeyStatus = d || {}; renderEnvNotice(); })
            .catch(() => {});
    }
    switchAIProviderTab(conf.provider || 'builtin');
}

function renderEnvNotice() {
    const el = document.getElementById('ai-env-notice');
    if (!el) return;
    const hasEnv = Boolean(envKeyStatus[currentAIProvider]);
    if (hasEnv) {
        el.style.display = 'block';
        el.textContent = currentLang === 'TR'
            ? `✔ Sunucu .env dosyasında ${currentAIProvider.toUpperCase()} anahtarı bulundu (alan boş bırakılabilir).`
            : `✔ Server .env key detected for ${currentAIProvider.toUpperCase()} (field can be left blank).`;
    } else {
        el.style.display = 'none';
    }
}

function closeAIEngineModal() { const m = document.getElementById('ai-engine-modal'); if (m) m.style.display = 'none'; }

function switchAIProviderTab(provider) {
    currentAIProvider = provider;
    document.querySelectorAll('.ai-tab-btn').forEach(btn => {
        btn.classList.remove('active');
        btn.style.background = '#0c0e12';
        btn.style.color = '#a0a6b5';
    });
    const activeBtn = document.getElementById(`tab-ai-${provider}`);
    if (activeBtn) { activeBtn.classList.add('active'); activeBtn.style.background = '#20222b'; activeBtn.style.color = '#fff'; }

    const infoBuiltin = document.getElementById('ai-info-builtin');
    const keyCont = document.getElementById('ai-key-container');
    const modelCont = document.getElementById('ai-model-container');
    const urlCont = document.getElementById('ai-baseurl-container');
    const presetsCont = document.getElementById('model-presets');

    if (provider === 'builtin') {
        infoBuiltin.style.display = 'block';
        keyCont.style.display = 'none';
        modelCont.style.display = 'none';
        if (urlCont) urlCont.style.display = 'none';
    } else {
        infoBuiltin.style.display = 'none';
        keyCont.style.display = 'flex';
        modelCont.style.display = 'flex';
        if (urlCont) {
            urlCont.style.display = (provider === 'ollama' || provider === 'custom') ? 'flex' : 'none';
            const inp = document.getElementById('ai-base-url');
            if (inp && !inp.value && provider === 'ollama') inp.value = 'http://localhost:11434/v1';
        }
        presetsCont.innerHTML = '';
        const presets = AI_PRESETS[provider] || [];
        presets.forEach(preset => {
            const b = document.createElement('button');
            b.style.cssText = 'background:#1f2330;color:#38bdf8;border:1.5px solid #484d5c;font-family:monospace;font-size:11px;padding:4px 8px;cursor:pointer;';
            b.textContent = preset;
            b.onclick = () => { document.getElementById('ai-model-name').value = preset; };
            presetsCont.appendChild(b);
        });
    }
    renderEnvNotice();
}

function toggleKeyVisibility() {
    const inp = document.getElementById('ai-api-key');
    inp.type = inp.type === 'password' ? 'text' : 'password';
}

function saveAndApplyAISettings() {
    localStorage.setItem('ada_ai_provider', currentAIProvider);
    localStorage.setItem('ada_ai_key', document.getElementById('ai-api-key').value.trim());
    localStorage.setItem('ada_ai_model', document.getElementById('ai-model-name').value.trim());
    const urlEl = document.getElementById('ai-base-url');
    if (urlEl) localStorage.setItem('ada_ai_base_url', urlEl.value.trim());
    document.getElementById('ai-test-status').textContent = TRANSLATIONS[currentLang].saved_ai;
    updateAIStatusBadge();
    setTimeout(closeAIEngineModal, 600);
}

/* ---- Brand Profile Modal (.ada-turbo/brand.md) ---- */
function openBrandModal() {
    const modal = document.getElementById('brand-modal');
    if (modal) modal.style.display = 'flex';
    const ta = document.getElementById('brand-textarea');
    const st = document.getElementById('brand-status');
    if (st) st.textContent = '';
    if (demoMode) {
        ta.value = localStorage.getItem('ada_demo_brand') || '# Brand Profile\n- Product:\n- Audience:\n- Tone:\n';
        return;
    }
    fetch('/api/brand')
        .then(r => r.json())
        .then(d => { ta.value = d.content || ''; })
        .catch(() => {});
}

function closeBrandModal() { const m = document.getElementById('brand-modal'); if (m) m.style.display = 'none'; }

function saveBrandProfile() {
    const content = document.getElementById('brand-textarea').value;
    const st = document.getElementById('brand-status');
    if (demoMode) {
        localStorage.setItem('ada_demo_brand', content);
        if (st) st.textContent = 'Saved locally (Demo Mode)';
        return;
    }
    fetch('/api/brand', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content, scope: 'project' })
    })
        .then(r => r.json())
        .then(d => {
            if (st) st.textContent = d.saved ? `✔ Saved: ${d.path}` : (d.error || 'Error');
        })
        .catch(err => { if (st) st.textContent = 'Error: ' + err.message; });
}

/* ---- Deliverables Kanban Board Modal ---- */
function openDeliverablesModal() {
    const modal = document.getElementById('deliverables-modal');
    if (modal) modal.style.display = 'flex';
    refreshDeliverablesBoard();
}

function closeDeliverablesModal() { const m = document.getElementById('deliverables-modal'); if (m) m.style.display = 'none'; }

function refreshDeliverablesBoard() {
    const cols = { draft: document.getElementById('kcol-draft'), qc: document.getElementById('kcol-qc'), approved: document.getElementById('kcol-approved') };
    Object.values(cols).forEach(c => { if (c) c.innerHTML = ''; });
    if (demoMode) {
        if (cols.draft) cols.draft.innerHTML = '<div class="empty-state">Run locally to persist outputs</div>';
        return;
    }
    fetch('/api/deliverables')
        .then(r => r.json())
        .then(items => {
            if (!Array.isArray(items)) return;
            items.forEach(item => {
                const st = item.status || 'draft';
                const col = cols[st] || cols.draft;
                if (!col) return;
                const card = document.createElement('div');
                card.className = 'kanban-card';
                card.innerHTML = `
                    <strong style="color:#38bdf8">${escapeHtml(item.agent || 'Agent')}</strong>
                    <span style="color:#a78bfa">${escapeHtml(item.command || '')}</span>
                    <span style="color:#94a3b8">${escapeHtml((item.task || '').slice(0, 60))}</span>
                    <div class="kanban-card-actions">
                        ${st !== 'draft' ? `<button onclick="event.stopPropagation();setDeliverableStatus('${escapeHtml(item.id)}','draft')">Draft</button>` : ''}
                        ${st !== 'qc' ? `<button onclick="event.stopPropagation();setDeliverableStatus('${escapeHtml(item.id)}','qc')">QC</button>` : ''}
                        ${st !== 'approved' ? `<button onclick="event.stopPropagation();setDeliverableStatus('${escapeHtml(item.id)}','approved')">Approve</button>` : ''}
                        <button onclick="event.stopPropagation();exportDeliverableWebhook('${escapeHtml(item.id)}')">Webhook</button>
                    </div>
                `;
                card.addEventListener('click', () => {
                    closeDeliverablesModal();
                    openTerminal(item.agent, item.command, item.task, item.id);
                });
                col.appendChild(card);
            });
        })
        .catch(() => {});
}

function setDeliverableStatus(id, status) {
    fetch(`/api/deliverables/${encodeURIComponent(id)}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status })
    }).then(() => refreshDeliverablesBoard());
}

function exportDeliverableWebhook(id) {
    const url = prompt(currentLang === 'TR' ? 'Slack / Discord / HTTPS Webhook URL:' : 'Slack / Discord / HTTPS Webhook URL:');
    if (!url) return;
    fetch('/api/export-webhook', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ deliverableId: id, webhookUrl: url })
    })
        .then(r => r.json())
        .then(d => alert(d.sent ? '✔ Sent!' : ('Error: ' + (d.error || 'failed'))))
        .catch(err => alert('Error: ' + err.message));
}

function exportActiveTerminalWebhook() {
    if (!activeTerminalContext) return;
    const url = prompt(currentLang === 'TR' ? 'Slack / Discord / HTTPS Webhook URL:' : 'Slack / Discord / HTTPS Webhook URL:');
    if (!url) return;
    const body = activeTerminalContext.deliverableId && !demoMode
        ? { deliverableId: activeTerminalContext.deliverableId, webhookUrl: url }
        : { title: `${activeTerminalContext.agentName} (${activeTerminalContext.command})`, markdown: activeTerminalContext.markdown || '', webhookUrl: url };
    fetch('/api/export-webhook', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
    })
        .then(r => r.json())
        .then(d => alert(d.sent ? '✔ Sent!' : ('Error: ' + (d.error || 'failed'))))
        .catch(err => alert('Error: ' + err.message));
}

/* ---- Deterministic Tools Modal (CFO / SEO / Domain DNS) ---- */
const CFO_PRESETS = {
    runway: '{"cash_balance": 1200000, "monthly_revenue": 100000, "monthly_expenses": 200000}',
    mrr: '{"start_mrr": 100000, "new_mrr": 20000, "expansion_mrr": 5000, "reactivation_mrr": 2000, "contraction_mrr": 1000, "churn_mrr": 3000}',
    unit_economics: '{"arpu": 100, "gross_margin_pct": 80, "monthly_churn_pct": 2, "cac": 1000}',
    pnl: '{"revenue": 500000, "cogs": 100000, "opex": 250000}'
};

function openToolsModal() {
    const m = document.getElementById('tools-modal');
    if (m) m.style.display = 'flex';
}

function closeToolsModal() {
    const m = document.getElementById('tools-modal');
    if (m) m.style.display = 'none';
}

function switchToolsTab(tab) {
    document.querySelectorAll('.tool-tab-btn').forEach(b => {
        b.style.background = '#0c0e12';
        b.style.color = '#a0a6b5';
        b.style.borderColor = '#1a1d2e';
    });
    const active = document.getElementById(`tab-tool-${tab}`);
    if (active) {
        active.style.background = '#20222b';
        active.style.color = '#fff';
        active.style.borderColor = '#484d5c';
    }
    document.querySelectorAll('.tool-panel').forEach(p => { p.style.display = 'none'; });
    const panel = document.getElementById(`tool-panel-${tab}`);
    if (panel) panel.style.display = 'flex';
}

function loadCfoPreset() {
    const mode = document.getElementById('tool-cfo-mode').value;
    document.getElementById('tool-cfo-input').value = CFO_PRESETS[mode] || CFO_PRESETS.runway;
}

function runToolCfo() {
    const mode = document.getElementById('tool-cfo-mode').value;
    const raw = document.getElementById('tool-cfo-input').value;
    const out = document.getElementById('tools-output');
    if (demoMode) {
        out.textContent = '[DEMO MODE] Run locally with `uvx ada-turbo-ai-mcp` to use deterministic tools.';
        return;
    }
    let data = raw;
    try { data = JSON.parse(raw); } catch (_) { /* CSV fallback supported by backend */ }
    out.textContent = 'Calculating...';
    fetch('/api/tools/cfo', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode, data })
    })
        .then(r => r.json())
        .then(d => { out.innerHTML = d.error ? `<span style="color:#ef4444">${escapeHtml(d.error)}</span>` : parseMarkdown(d.markdown || JSON.stringify(d, null, 2)); })
        .catch(err => { out.textContent = 'Error: ' + err.message; });
}

function runToolSeo() {
    const url = document.getElementById('tool-seo-url').value.trim();
    const out = document.getElementById('tools-output');
    if (!url) return;
    if (demoMode) {
        out.textContent = '[DEMO MODE] Run locally with `uvx ada-turbo-ai-mcp` for live SSRF-protected SEO audits.';
        return;
    }
    out.textContent = 'Auditing URL...';
    fetch('/api/tools/seo', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url })
    })
        .then(r => r.json())
        .then(d => { out.innerHTML = d.error ? `<span style="color:#ef4444">${escapeHtml(d.error)}</span>` : parseMarkdown(d.markdown || JSON.stringify(d, null, 2)); })
        .catch(err => { out.textContent = 'Error: ' + err.message; });
}

function runToolDomain() {
    const names = document.getElementById('tool-domain-names').value.trim();
    const out = document.getElementById('tools-output');
    if (!names) return;
    if (demoMode) {
        out.textContent = '[DEMO MODE] Run locally with `uvx ada-turbo-ai-mcp` for live DNS domain checks.';
        return;
    }
    out.textContent = 'Checking DNS...';
    fetch('/api/tools/domain', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ names })
    })
        .then(r => r.json())
        .then(d => { out.innerHTML = d.error ? `<span style="color:#ef4444">${escapeHtml(d.error)}</span>` : parseMarkdown(d.markdown || JSON.stringify(d, null, 2)); })
        .catch(err => { out.textContent = 'Error: ' + err.message; });
}

window.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
        closeTerminal();
        closePlaygroundModal();
        closeSetupModal();
        closeAIEngineModal();
        closeBrandModal();
        closeDeliverablesModal();
        closeToolsModal();
    }
});
