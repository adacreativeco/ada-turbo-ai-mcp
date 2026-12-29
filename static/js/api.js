/* ================================================================
   ADA TURBO v2.1.0 — XSS-SAFE API, STREAMING, KANBAN, TOOLS & TOAST
   ================================================================ */
let sseSource = null;
let sseActive = false;
let printingTimer = null;
let activeTerminalContext = null;
let setupMode = 'uvx';
let cachedConfig = null;
let currentAIProvider = 'builtin';
let envKeyStatus = {};
let playgroundViewMode = 'preview';
let playgroundRawText = '';
let cachedDeliverables = [];
let activeCustomAgentSlug = '';

/* ---- XSS Safety Helpers ---- */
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
    s = s.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    s = s.replace(/`([^`]+)`/g, '<code>$1</code>');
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
                content = '<span style="color:#94a3b8">&#9744;</span> ' + formatInlineSafe(content.slice(3));
            } else if (content.startsWith('[x]')) {
                content = '<span style="color:#22c55e">&#9745;</span> ' + formatInlineSafe(content.slice(3));
            } else {
                content = formatInlineSafe(content);
            }
            html += `<li>${content}</li>`;
        } else if (cleanLine === '---') {
            if (inList) { html += '</ul>'; inList = false; }
            html += '<hr style="border:none;border-top:1px solid #252b3b;margin:12px 0;">';
        } else if (cleanLine === '') {
            if (inList) { html += '</ul>'; inList = false; }
        } else {
            if (inList) { html += '</ul>'; inList = false; }
            html += `<p>${formatInlineSafe(line)}</p>`;
        }
    });
    if (inList) html += '</ul>';
    return html;
}

/* ---- Non-blocking Toast Notifications (replaces alert) ---- */
function showToast(message, type = 'info') {
    let container = document.getElementById('toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toast-container';
        document.body.appendChild(container);
    }
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transition = 'opacity 0.2s';
        setTimeout(() => toast.remove(), 220);
    }, 2800);
}

/* ---- Standalone Demo Mode ---- */
function enableDemoMode() {
    demoMode = true;
    const pill = document.getElementById('demo-pill');
    if (pill) pill.style.display = 'inline-block';
    const dot = document.getElementById('conn-dot');
    if (dot) dot.classList.add('disconnected');
    const lbl = document.getElementById('conn-label');
    if (lbl) lbl.textContent = TRANSLATIONS[currentLang].disconnected;
}

/* ---- Hydrate Activity History ---- */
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
            if (data && data.version) {
                const vp = document.getElementById('app-version-pill');
                if (vp) vp.textContent = `v${data.version}`;
            }
            if (data && Array.isArray(data.history) && data.history.length > 0) {
                activityLog = [];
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

/* ---- Output Preview Terminal ---- */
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
        titleText.textContent = `${displayName} · ${command || t.terminal_title}`;
    }
    if (modal) modal.style.display = 'flex';
    if (output) output.innerHTML = `<p style="color:#98a2b8;">${escapeHtml(t.loading)}</p><span class="terminal-cursor"></span>`;

    if (deliverableId && !demoMode) {
        fetch(`/api/deliverables/${encodeURIComponent(deliverableId)}`)
            .then(r => { if (!r.ok) throw new Error('missing'); return r.json(); })
            .then(item => {
                activeTerminalContext.markdown = item.markdown || '';
                if (output) output.innerHTML = parseMarkdown(item.markdown || '');
                if (usageEl && item.usage) {
                    usageEl.textContent = `ID: ${item.id} · Model: ${item.model || item.provider} · Tokens: ${item.usage.input_tokens || 0}→${item.usage.output_tokens || 0} ($${item.usage.cost_usd || 0})`;
                }
            })
            .catch(() => fetchFallbackTemplateOutput(slug, command, task, output));
        return;
    }

    if (demoMode) {
        const md = `# ${displayName} (${command})\n\n## Demo Mode\n- Task: ${task || 'N/A'}\n- Run locally with \`uvx ada-turbo-ai-mcp\` for MCP and live streaming.\n`;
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
            if (output) output.innerHTML = parseMarkdown(md);
        })
        .catch(err => {
            if (output) output.innerHTML = `<p style="color:#ef4444">${escapeHtml('Connection Error: ' + err.message)}</p>`;
        });
}

function copyActiveTerminalMd() {
    if (!activeTerminalContext || !activeTerminalContext.markdown) return;
    navigator.clipboard.writeText(activeTerminalContext.markdown)
        .then(() => showToast(TRANSLATIONS[currentLang].copied, 'ok'))
        .catch(() => showToast('Copy failed', 'err'));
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
        if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`);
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
                usageEl.textContent = `Model: ${doneEvt.model || conf.provider} · Tokens: ${u.input_tokens || 0}→${u.output_tokens || 0} · Est: $${u.cost_usd || 0}`;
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

/* ---- Playground Modal ---- */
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
            fetch(`/api/pipelines?lang=${currentLang.toLowerCase()}`).then(r => r.json()).catch(() => []),
            fetch('/api/custom-agents').then(r => r.json()).catch(() => [])
        ]).then(([cmds, pipes, customs]) => {
            select.innerHTML = '';
            if (Array.isArray(pipes) && pipes.length > 0) {
                const pg = document.createElement('optgroup');
                pg.label = currentLang === 'TR' ? 'Çoklu Ajan Pipeline' : 'Multi-Agent Pipelines';
                pipes.forEach(p => {
                    const opt = document.createElement('option');
                    opt.value = `pipeline:${p.id}`;
                    opt.textContent = `${p.title} (${p.steps.length})`;
                    pg.appendChild(opt);
                });
                select.appendChild(pg);
            }
            if (Array.isArray(customs) && customs.length > 0) {
                const cg = document.createElement('optgroup');
                cg.label = currentLang === 'TR' ? 'Özel Ajanlar' : 'Custom Agents';
                customs.forEach(c => {
                    const opt = document.createElement('option');
                    opt.value = c.command;
                    opt.textContent = `${c.command} (${c.name})`;
                    cg.appendChild(opt);
                });
                select.appendChild(cg);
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
    pg.label = 'Pipelines (Demo)';
    DEMO_PIPELINES.forEach(p => {
        const opt = document.createElement('option');
        opt.value = `pipeline:${p.id}`;
        opt.textContent = currentLang === 'TR' ? p.title_tr : p.title_en;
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

function setPlaygroundViewMode(mode) {
    playgroundViewMode = mode === 'raw' ? 'raw' : 'preview';
    const bPrev = document.getElementById('btn-pg-preview');
    const bRaw = document.getElementById('btn-pg-raw');
    if (bPrev) bPrev.classList.toggle('active', playgroundViewMode === 'preview');
    if (bRaw) bRaw.classList.toggle('active', playgroundViewMode === 'raw');
    renderPlaygroundOutput();
}

function renderPlaygroundOutput(textOverride = null, streaming = false) {
    if (textOverride !== null) playgroundRawText = String(textOverride);
    const output = document.getElementById('playground-output');
    if (!output) return;
    if (playgroundViewMode === 'preview' && playgroundRawText) {
        output.classList.add('md-output');
        output.innerHTML = parseMarkdown(playgroundRawText) + (streaming ? '<span class="terminal-cursor"></span>' : '');
    } else {
        output.classList.remove('md-output');
        output.textContent = playgroundRawText;
    }
    if (streaming) output.scrollTop = output.scrollHeight;
}

function runPlaygroundWorkflow() {
    const sel = document.getElementById('play-command').value;
    const gorev = document.getElementById('play-task').value;
    if (!sel) return;
    if (sel.startsWith('pipeline:')) { runPlaygroundPipeline(); return; }
    if (demoMode) {
        renderPlaygroundOutput(`# Demo Mode\n- Command: \`${sel}\`\n- Context: ${gorev || '—'}\n\nRun locally: \`uvx ada-turbo-ai-mcp\``);
        return;
    }
    renderPlaygroundOutput(TRANSLATIONS[currentLang].generating);
    fetch('/api/workflow', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ komut: sel, gorev, lang: currentLang.toLowerCase() })
    })
        .then(r => r.json())
        .then(data => { renderPlaygroundOutput(data.workflow || data.error || ''); })
        .catch(err => { renderPlaygroundOutput('Error: ' + err.message); });
}

function runPlaygroundPipeline() {
    const sel = document.getElementById('play-command').value;
    const gorev = document.getElementById('play-task').value;
    const pipeId = sel.startsWith('pipeline:') ? sel.slice(9) : 'lansman';

    if (demoMode) {
        const found = DEMO_PIPELINES.find(p => p.id === pipeId) || DEMO_PIPELINES[0];
        found.agents.forEach((ag, i) => setTimeout(() => triggerWork(ag, `[${pipeId}]`, gorev || 'Demo pipeline'), i * 350));
        renderPlaygroundOutput(`# Demo Pipeline: ${found.title_en}\n- Agents: ${found.agents.join(' -> ')}`);
        return;
    }

    renderPlaygroundOutput(TRANSLATIONS[currentLang].generating);
    fetch('/api/pipeline', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pipeline: pipeId, gorev, lang: currentLang.toLowerCase() })
    })
        .then(r => r.json())
        .then(data => { renderPlaygroundOutput(data.workflow || data.error || ''); })
        .catch(err => { renderPlaygroundOutput('Error: ' + err.message); });
}

async function streamPipelineRequest(payload, onStepStart, onDelta, onStepDone, onDone, onError) {
    try {
        const res = await fetch('/api/pipeline-stream', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`);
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
                    if (evt.type === 'step_start' && onStepStart) onStepStart(evt);
                    else if (evt.type === 'delta' && onDelta) onDelta(evt.text || '');
                    else if (evt.type === 'step_done' && onStepDone) onStepDone(evt);
                    else if (evt.type === 'done' && onDone) onDone(evt);
                    else if (evt.type === 'error' && onError) onError(evt.error || 'Pipeline error');
                } catch (_) { /* ignore malformed chunk */ }
            }
        }
    } catch (err) {
        if (onError) onError(err.message || String(err));
    }
}

function runPlaygroundLiveAI() {
    const komutRaw = document.getElementById('play-command').value;
    const isPipeline = komutRaw.startsWith('pipeline:');
    const gorev = document.getElementById('play-task').value;
    const output = document.getElementById('playground-output');
    const usageBar = document.getElementById('playground-usage-bar');
    const btn = document.getElementById('btn-run-live-ai');
    if (!komutRaw) return;

    if (demoMode) {
        if (isPipeline) {
            const pipeId = komutRaw.slice(9);
            const found = DEMO_PIPELINES.find(p => p.id === pipeId) || DEMO_PIPELINES[0];
            found.agents.forEach((ag, i) => setTimeout(() => triggerWork(ag, `[${pipeId}]`, gorev || 'Demo pipeline'), i * 350));
            renderPlaygroundOutput(`# Demo Pipeline: ${found.title_en}\n- Agents: ${found.agents.join(' -> ')}\n\nRun locally with \`uvx ada-turbo-ai-mcp\` for chained live streaming.`);
        } else {
            renderPlaygroundOutput('# Demo Mode\nRun `uvx ada-turbo-ai-mcp` locally to stream from Gemini, OpenAI, Claude, or Ollama.');
        }
        return;
    }

    const conf = getAIConfig();
    btn.disabled = true;
    btn.textContent = TRANSLATIONS[currentLang].live_ai_generating;
    playgroundRawText = '';
    renderPlaygroundOutput('', true);
    if (usageBar) usageBar.textContent = '';

    if (isPipeline) {
        const pipeId = komutRaw.slice(9);
        streamPipelineRequest(
            {
                pipeline: pipeId,
                gorev,
                provider: conf.provider,
                apiKey: conf.apiKey,
                model: conf.model,
                baseUrl: conf.baseUrl,
                lang: currentLang.toLowerCase()
            },
            (step) => {
                btn.textContent = `${step.index}/${step.total} · ${step.agent}...`;
            },
            (chunk) => {
                playgroundRawText += chunk;
                renderPlaygroundOutput(playgroundRawText, true);
            },
            (stepDone) => {
                if (usageBar) {
                    usageBar.textContent = `Step ${stepDone.index}/${stepDone.total} saved (${stepDone.deliverable_id || '-'})`;
                }
            },
            (doneEvt) => {
                btn.disabled = false;
                btn.textContent = TRANSLATIONS[currentLang].run_live_ai;
                renderPlaygroundOutput(doneEvt.output || playgroundRawText, false);
                if (output) output.scrollTop = 0;
                const u = doneEvt.usage || {};
                if (usageBar) {
                    usageBar.textContent = `Pipeline: ${doneEvt.pipeline} · Model: ${doneEvt.model || conf.provider} · Tokens: ${u.input_tokens || 0}→${u.output_tokens || 0} · Est: $${u.cost_usd || 0} · ID: ${doneEvt.deliverable_id || '-'}`;
                }
                if (window.ADAAudio) window.ADAAudio.playComplete();
            },
            (errMsg) => {
                btn.disabled = false;
                btn.textContent = TRANSLATIONS[currentLang].run_live_ai;
                renderPlaygroundOutput(`Error: ${errMsg}`, false);
                if (window.ADAAudio) window.ADAAudio.playError();
            }
        );
        return;
    }

    streamLLMRequest(
        {
            provider: conf.provider,
            apiKey: conf.apiKey,
            model: conf.model,
            baseUrl: conf.baseUrl,
            komut: komutRaw,
            gorev,
            lang: currentLang.toLowerCase()
        },
        (chunk) => {
            playgroundRawText += chunk;
            renderPlaygroundOutput(playgroundRawText, true);
        },
        (doneEvt) => {
            btn.disabled = false;
            btn.textContent = TRANSLATIONS[currentLang].run_live_ai;
            renderPlaygroundOutput(doneEvt.output || playgroundRawText, false);
            if (output) output.scrollTop = 0;
            const u = doneEvt.usage || {};
            if (usageBar) {
                usageBar.textContent = `Model: ${doneEvt.model || conf.provider} · Tokens: ${u.input_tokens || 0}→${u.output_tokens || 0} · Est: $${u.cost_usd || 0} · ID: ${doneEvt.deliverable_id || '-'}`;
            }
            if (window.ADAAudio) window.ADAAudio.playComplete();
        },
        (errMsg) => {
            btn.disabled = false;
            btn.textContent = TRANSLATIONS[currentLang].run_live_ai;
            renderPlaygroundOutput(`Error: ${errMsg}`, false);
            if (window.ADAAudio) window.ADAAudio.playError();
        }
    );
}

function copyPlaygroundOutput() {
    const text = playgroundRawText || document.getElementById('playground-output').textContent;
    navigator.clipboard.writeText(text).then(() => showToast(TRANSLATIONS[currentLang].copied, 'ok'));
}

/* ---- Setup Wizard ---- */
function openSetupModal() {
    const modal = document.getElementById('setup-modal');
    if (modal) modal.style.display = 'flex';
    const uvxDefault = {
        antigravity: { mcpServers: { "ada-turbo": { command: "uvx", args: ["ada-turbo-ai-mcp"] } } },
        cursor: { mcpServers: { "ada-turbo": { command: "uvx", args: ["ada-turbo-ai-mcp"] } } },
        windsurf: { mcpServers: { "ada-turbo": { command: "uvx", args: ["ada-turbo-ai-mcp"] } } },
        vscode: { servers: { "ada-turbo": { type: "stdio", command: "uvx", args: ["ada-turbo-ai-mcp"] } } },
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
    if (bUvx) bUvx.classList.toggle('is-selected', mode === 'uvx');
    if (bLoc) bLoc.classList.toggle('is-selected', mode === 'local');
    renderSetupConfigs();
}

function renderSetupConfigs() {
    if (!cachedConfig) return;
    const block = cachedConfig[setupMode] || cachedConfig;
    const set = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = typeof val === 'string' ? val : JSON.stringify(val, null, 2); };
    set('code-antigravity', block.antigravity);
    set('code-cursor', block.cursor);
    set('code-windsurf', block.windsurf || block.cursor);
    set('code-vscode', block.vscode || { servers: { "ada-turbo": { type: "stdio", command: "uvx", args: ["ada-turbo-ai-mcp"] } } });
    set('code-claudedesktop', block.claude_desktop);
    set('code-claudecode', block.claude_code);
}

function closeSetupModal() { const m = document.getElementById('setup-modal'); if (m) m.style.display = 'none'; }

function switchSetupTab(tabId) {
    document.querySelectorAll('.setup-tab-btn').forEach(btn => btn.classList.remove('active'));
    const activeBtn = document.getElementById(`tab-${tabId}`);
    if (activeBtn) activeBtn.classList.add('active');
    document.querySelectorAll('.setup-tab-content').forEach(c => c.style.display = 'none');
    const tgt = document.getElementById(`${tabId}-content`);
    if (tgt) tgt.style.display = 'flex';
}

function copySetupCode(elId) {
    const code = document.getElementById(elId).textContent;
    navigator.clipboard.writeText(code).then(() => showToast(TRANSLATIONS[currentLang].copied, 'ok'));
}

/* ---- AI Engine Modal ---- */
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
        builtin: t.ai_badge_builtin,
        gemini: t.ai_badge_gemini,
        openai: t.ai_badge_openai,
        anthropic: t.ai_badge_anthropic,
        ollama: t.ai_badge_ollama,
        custom: t.ai_badge_custom
    };
    btn.textContent = map[conf.provider] || t.ai_badge_builtin;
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
            ? `Sunucu .env dosyasında ${currentAIProvider.toUpperCase()} anahtarı bulundu.`
            : `Server .env key detected for ${currentAIProvider.toUpperCase()}.`;
    } else {
        el.style.display = 'none';
    }
}

function closeAIEngineModal() { const m = document.getElementById('ai-engine-modal'); if (m) m.style.display = 'none'; }

function switchAIProviderTab(provider) {
    currentAIProvider = provider;
    document.querySelectorAll('.ai-tab-btn').forEach(btn => btn.classList.remove('active'));
    const activeBtn = document.getElementById(`tab-ai-${provider}`);
    if (activeBtn) activeBtn.classList.add('active');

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
        (AI_PRESETS[provider] || []).forEach(preset => {
            const b = document.createElement('button');
            b.className = 'preset-chip';
            b.textContent = preset;
            b.onclick = () => { document.getElementById('ai-model-name').value = preset; };
            presetsCont.appendChild(b);
        });
    }
    renderEnvNotice();
}

function toggleKeyVisibility() {
    const inp = document.getElementById('ai-api-key');
    const btn = document.getElementById('btn-toggle-key');
    const show = inp.type === 'password';
    inp.type = show ? 'text' : 'password';
    if (btn) btn.textContent = show ? TRANSLATIONS[currentLang].hide_key : TRANSLATIONS[currentLang].show_key;
}

function testAIConnection() {
    const st = document.getElementById('ai-test-status');
    const btn = document.getElementById('btn-test-ai');
    const t = TRANSLATIONS[currentLang];
    if (demoMode) {
        if (st) { st.className = 'status-msg'; st.textContent = 'Demo Mode (offline)'; }
        return;
    }
    const payload = {
        provider: currentAIProvider,
        apiKey: document.getElementById('ai-api-key').value.trim(),
        model: document.getElementById('ai-model-name').value.trim(),
        baseUrl: (document.getElementById('ai-base-url') || {}).value || ''
    };
    if (btn) btn.disabled = true;
    if (st) { st.className = 'status-msg'; st.textContent = t.testing_connection; }
    fetch('/api/llm-test', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    })
        .then(r => r.json())
        .then(d => {
            if (btn) btn.disabled = false;
            if (d.ok) {
                const msg = `OK · ${d.model || d.provider} · ${d.latency_ms ?? 0}ms`;
                if (st) { st.className = 'status-msg'; st.textContent = msg; }
                showToast(msg, 'ok');
            } else {
                const err = d.error || 'Connection failed';
                if (st) { st.className = 'status-msg err'; st.textContent = err; }
                showToast(err, 'err');
            }
        })
        .catch(err => {
            if (btn) btn.disabled = false;
            if (st) { st.className = 'status-msg err'; st.textContent = err.message; }
            showToast(err.message, 'err');
        });
}

function saveAndApplyAISettings() {
    localStorage.setItem('ada_ai_provider', currentAIProvider);
    localStorage.setItem('ada_ai_key', document.getElementById('ai-api-key').value.trim());
    localStorage.setItem('ada_ai_model', document.getElementById('ai-model-name').value.trim());
    const urlEl = document.getElementById('ai-base-url');
    if (urlEl) localStorage.setItem('ada_ai_base_url', urlEl.value.trim());
    document.getElementById('ai-test-status').textContent = TRANSLATIONS[currentLang].saved_ai;
    updateAIStatusBadge();
    showToast(TRANSLATIONS[currentLang].saved_ai, 'ok');
    setTimeout(closeAIEngineModal, 450);
}

/* ---- Brand Profile & Custom Agents Modal ---- */
function switchBrandTab(tab) {
    document.querySelectorAll('.brand-tab-btn').forEach(b => b.classList.remove('active'));
    const btn = document.getElementById(`tab-brand-${tab}`);
    if (btn) btn.classList.add('active');
    const pProf = document.getElementById('brand-panel-profile');
    const pCust = document.getElementById('brand-panel-custom');
    if (pProf) pProf.style.display = tab === 'profile' ? 'flex' : 'none';
    if (pCust) pCust.style.display = tab === 'custom' ? 'flex' : 'none';
    if (tab === 'custom') refreshCustomAgents();
}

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
        showToast('Saved locally (Demo Mode)', 'ok');
        return;
    }
    fetch('/api/brand', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content, scope: 'project' })
    })
        .then(r => r.json())
        .then(d => {
            if (d.saved) {
                if (st) st.textContent = d.path;
                showToast(currentLang === 'TR' ? 'Marka profili kaydedildi' : 'Brand profile saved', 'ok');
            } else if (st) {
                st.textContent = d.error || 'Error';
            }
        })
        .catch(err => { if (st) st.textContent = 'Error: ' + err.message; });
}

function resetCustomAgentForm() {
    activeCustomAgentSlug = '';
    const slugEl = document.getElementById('custom-agent-slug');
    const contEl = document.getElementById('custom-agent-content');
    const st = document.getElementById('custom-agent-status');
    if (slugEl) slugEl.value = '';
    if (contEl) contEl.value = '';
    if (st) { st.className = 'status-msg'; st.textContent = ''; }
    document.querySelectorAll('.custom-agent-row').forEach(r => r.classList.remove('active'));
}

function refreshCustomAgents() {
    const list = document.getElementById('custom-agents-list');
    if (!list) return;
    if (demoMode) {
        list.innerHTML = `<div class="empty-state">Demo Mode</div>`;
        return;
    }
    fetch('/api/custom-agents')
        .then(r => r.json())
        .then(items => {
            if (!Array.isArray(items) || items.length === 0) {
                list.innerHTML = `<div class="empty-state">${escapeHtml(TRANSLATIONS[currentLang].no_custom_agents)}</div>`;
                return;
            }
            list.innerHTML = '';
            items.forEach(item => {
                const row = document.createElement('div');
                row.className = 'custom-agent-row' + (item.slug === activeCustomAgentSlug ? ' active' : '');
                row.innerHTML = `
                    <div class="custom-agent-meta">
                        <div class="custom-agent-slug">${escapeHtml(item.command)}</div>
                        <div class="custom-agent-name">${escapeHtml(item.name)}</div>
                    </div>
                    <button class="custom-agent-del" title="${escapeHtml(TRANSLATIONS[currentLang].delete_btn)}" onclick="event.stopPropagation();deleteCustomAgentUI('${escapeHtml(item.slug)}')">×</button>
                `;
                row.addEventListener('click', () => editCustomAgent(item.slug));
                list.appendChild(row);
            });
        })
        .catch(() => {});
}

function editCustomAgent(slug) {
    fetch(`/api/custom-agents/${encodeURIComponent(slug)}`)
        .then(r => { if (!r.ok) throw new Error('missing'); return r.json(); })
        .then(item => {
            activeCustomAgentSlug = item.slug;
            document.getElementById('custom-agent-slug').value = item.slug;
            document.getElementById('custom-agent-content').value = item.content || '';
            const st = document.getElementById('custom-agent-status');
            if (st) { st.className = 'status-msg'; st.textContent = item.path || ''; }
            refreshCustomAgents();
        })
        .catch(() => showToast('Failed to load agent', 'err'));
}

function saveCustomAgentUI() {
    const slug = document.getElementById('custom-agent-slug').value.trim().toLowerCase().replace(/^\//, '');
    const content = document.getElementById('custom-agent-content').value.trim();
    const st = document.getElementById('custom-agent-status');
    if (demoMode) { showToast('Run locally to save custom agents', 'err'); return; }
    fetch('/api/custom-agents', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ slug, content, scope: 'project' })
    })
        .then(r => r.json())
        .then(d => {
            if (d.slug) {
                activeCustomAgentSlug = d.slug;
                if (st) { st.className = 'status-msg'; st.textContent = d.command; }
                const sel = document.getElementById('play-command');
                if (sel) sel.dataset.lang = '';
                showToast(`${d.command} saved`, 'ok');
                refreshCustomAgents();
            } else if (st) {
                st.className = 'status-msg err';
                st.textContent = d.error || 'Error';
            }
        })
        .catch(err => { if (st) { st.className = 'status-msg err'; st.textContent = err.message; } });
}

function deleteCustomAgentUI(slug) {
    if (demoMode) return;
    fetch(`/api/custom-agents/${encodeURIComponent(slug)}`, { method: 'DELETE' })
        .then(r => r.json())
        .then(d => {
            if (d.deleted) {
                if (activeCustomAgentSlug === slug) resetCustomAgentForm();
                const sel = document.getElementById('play-command');
                if (sel) sel.dataset.lang = '';
                showToast(`/${slug} ${TRANSLATIONS[currentLang].deleted_ok}`, 'ok');
                refreshCustomAgents();
            } else {
                showToast(d.error || 'Error', 'err');
            }
        })
        .catch(err => showToast(err.message, 'err'));
}

/* ---- Deliverables Kanban Board Modal ---- */
function openDeliverablesModal() {
    const modal = document.getElementById('deliverables-modal');
    if (modal) modal.style.display = 'flex';
    refreshDeliverablesBoard();
}

function closeDeliverablesModal() { const m = document.getElementById('deliverables-modal'); if (m) m.style.display = 'none'; }

function filterDeliverablesBoard() {
    renderDeliverablesBoard(cachedDeliverables);
}

function renderDeliverablesBoard(items) {
    const t = TRANSLATIONS[currentLang];
    const q = ((document.getElementById('deliverables-search') || {}).value || '').trim().toLowerCase();
    const cols = {
        draft: document.getElementById('kcol-draft'),
        qc: document.getElementById('kcol-qc'),
        approved: document.getElementById('kcol-approved')
    };
    const counts = { draft: 0, qc: 0, approved: 0 };
    Object.values(cols).forEach(c => { if (c) c.innerHTML = ''; });
    const updateCounts = () => {
        ['draft', 'qc', 'approved'].forEach(k => {
            const el = document.getElementById(`kcnt-${k}`);
            if (el) el.textContent = String(counts[k]);
        });
    };

    if (demoMode) {
        if (cols.draft) cols.draft.innerHTML = '<div class="empty-state">Run locally to persist outputs</div>';
        updateCounts();
        return;
    }

    if (!Array.isArray(items)) { updateCounts(); return; }
    items.forEach(item => {
        const agentObj = resolveAgentObj(item.agent_slug || item.agent);
        const agentLabel = agentObj ? (t.agents[agentObj.slug] || item.agent) : (item.agent || 'Agent');
        if (q) {
            const hay = `${agentLabel} ${item.command || ''} ${item.task || ''}`.toLowerCase();
            if (!hay.includes(q)) return;
        }
        const st = ['draft', 'qc', 'approved'].includes(item.status) ? item.status : 'draft';
        counts[st] += 1;
        const col = cols[st];
        if (!col) return;
        const card = document.createElement('div');
        card.className = 'kanban-card';
        card.innerHTML = `
            <div class="kanban-card-agent">${escapeHtml(agentLabel)}</div>
            <div class="kanban-card-cmd">${escapeHtml(item.command || '')}</div>
            <div class="kanban-card-task">${escapeHtml((item.task || '').slice(0, 72) || '—')}</div>
            <div class="kanban-card-actions">
                ${st !== 'draft' ? `<button onclick="event.stopPropagation();setDeliverableStatus('${escapeHtml(item.id)}','draft')">${escapeHtml(t.btn_draft)}</button>` : ''}
                ${st !== 'qc' ? `<button onclick="event.stopPropagation();setDeliverableStatus('${escapeHtml(item.id)}','qc')">${escapeHtml(t.btn_qc)}</button>` : ''}
                ${st !== 'approved' ? `<button onclick="event.stopPropagation();setDeliverableStatus('${escapeHtml(item.id)}','approved')">${escapeHtml(t.btn_approve)}</button>` : ''}
                <button onclick="event.stopPropagation();exportDeliverableWebhook('${escapeHtml(item.id)}')">Webhook</button>
                <button class="btn-danger" onclick="event.stopPropagation();deleteDeliverableUI('${escapeHtml(item.id)}')">${escapeHtml(t.delete_btn)}</button>
            </div>
        `;
        card.addEventListener('click', () => {
            closeDeliverablesModal();
            openTerminal(item.agent, item.command, item.task, item.id);
        });
        col.appendChild(card);
    });
    updateCounts();
}

function refreshDeliverablesBoard() {
    if (demoMode) { renderDeliverablesBoard([]); return; }
    fetch('/api/deliverables')
        .then(r => r.json())
        .then(items => {
            cachedDeliverables = Array.isArray(items) ? items : [];
            renderDeliverablesBoard(cachedDeliverables);
        })
        .catch(() => renderDeliverablesBoard([]));
}

function deleteDeliverableUI(id) {
    fetch(`/api/deliverables/${encodeURIComponent(id)}`, { method: 'DELETE' })
        .then(r => r.json())
        .then(d => {
            if (d.deleted) {
                showToast(TRANSLATIONS[currentLang].deleted_ok, 'ok');
                refreshDeliverablesBoard();
            } else {
                showToast(d.error || 'Delete failed', 'err');
            }
        })
        .catch(err => showToast(err.message, 'err'));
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
        .then(d => showToast(d.sent ? 'Webhook sent' : (d.error || 'Failed'), d.sent ? 'ok' : 'err'))
        .catch(err => showToast('Error: ' + err.message, 'err'));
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
        .then(d => showToast(d.sent ? 'Webhook sent' : (d.error || 'Failed'), d.sent ? 'ok' : 'err'))
        .catch(err => showToast('Error: ' + err.message, 'err'));
}

/* ---- Deterministic Tools Modal (Localized Numeric CFO Form + Demo Fallback) ---- */
const CFO_SCHEMA = {
    runway: [
        { key: 'cash_balance', tr: 'Kasa Bakiyesi', en: 'Cash Balance', val: 1200000 },
        { key: 'monthly_revenue', tr: 'Aylık Gelir (MRR)', en: 'Monthly Revenue (MRR)', val: 100000 },
        { key: 'monthly_expenses', tr: 'Aylık Gider (OpEx)', en: 'Monthly Expenses (OpEx)', val: 200000 }
    ],
    mrr: [
        { key: 'start_mrr', tr: 'Dönem Başı MRR', en: 'Beginning MRR', val: 100000 },
        { key: 'new_mrr', tr: 'Yeni İş MRR', en: 'New Business MRR', val: 20000 },
        { key: 'expansion_mrr', tr: 'Expansion MRR', en: 'Expansion MRR', val: 5000 },
        { key: 'reactivation_mrr', tr: 'Reactivation MRR', en: 'Reactivation MRR', val: 2000 },
        { key: 'contraction_mrr', tr: 'Contraction MRR', en: 'Contraction MRR', val: 1000 },
        { key: 'churn_mrr', tr: 'Churn MRR', en: 'Churn MRR', val: 3000 }
    ],
    unit_economics: [
        { key: 'arpu', tr: 'ARPU', en: 'ARPU', val: 100 },
        { key: 'gross_margin_pct', tr: 'Brüt Marj (%)', en: 'Gross Margin (%)', val: 80 },
        { key: 'monthly_churn_pct', tr: 'Aylık Churn (%)', en: 'Monthly Churn (%)', val: 2 },
        { key: 'cac', tr: 'CAC', en: 'CAC', val: 1000 }
    ],
    pnl: [
        { key: 'revenue', tr: 'Gelir', en: 'Revenue', val: 500000 },
        { key: 'cogs', tr: 'Satılan Mal Maliyeti (COGS)', en: 'COGS', val: 100000 },
        { key: 'opex', tr: 'Operasyonel Gider (OpEx)', en: 'OpEx', val: 250000 }
    ]
};

function renderCfoFields() {
    const modeEl = document.getElementById('tool-cfo-mode');
    const container = document.getElementById('cfo-fields');
    if (!modeEl || !container) return;
    const prevVals = {};
    container.querySelectorAll('input[data-cfo-key]').forEach(inp => { prevVals[inp.dataset.cfoKey] = inp.value; });
    const fields = CFO_SCHEMA[modeEl.value] || CFO_SCHEMA.runway;
    const isTr = currentLang === 'TR';
    container.innerHTML = fields.map(f => {
        const lbl = isTr ? f.tr : f.en;
        const val = Object.prototype.hasOwnProperty.call(prevVals, f.key) ? prevVals[f.key] : f.val;
        return `
        <div class="form-field">
            <label class="field-label" for="cfo-${f.key}">${escapeHtml(lbl)}</label>
            <input type="number" step="any" class="studio-input" id="cfo-${f.key}" data-cfo-key="${f.key}" value="${val}">
        </div>`;
    }).join('');
}

function calculateCfoDemoFallback(mode, d) {
    const f = n => Number(n || 0).toLocaleString(currentLang === 'TR' ? 'tr-TR' : 'en-US', { maximumFractionDigits: 2 });
    if (mode === 'runway') {
        const cash = Number(d.cash_balance || 0);
        const rev = Number(d.monthly_revenue || 0);
        const exp = Number(d.monthly_expenses || 0);
        const netBurn = exp - rev;
        const runway = netBurn <= 0 ? 'Cash-flow positive' : `${(cash / netBurn).toFixed(1)} mo`;
        const cons = netBurn <= 0 ? '—' : `${(cash / (exp - rev * 0.8)).toFixed(1)} mo`;
        const aggr = (exp * 1.15 - rev * 1.2) <= 0 ? 'Cash-flow positive' : `${(cash / (exp * 1.15 - rev * 1.2)).toFixed(1)} mo`;
        return `# CFO Runway Analysis (Demo)\n- **Cash Balance:** ${f(cash)}\n- **Monthly Revenue:** ${f(rev)}\n- **Monthly Expenses:** ${f(exp)}\n- **Net Burn:** ${f(netBurn)}/mo\n- **Base Runway:** ${runway}\n- **Conservative (-20% Rev):** ${cons}\n- **Aggressive (+20% Rev, +15% Exp):** ${aggr}\n`;
    }
    if (mode === 'mrr') {
        const start = Number(d.start_mrr || 0), nw = Number(d.new_mrr || 0), exp = Number(d.expansion_mrr || 0);
        const react = Number(d.reactivation_mrr || 0), cont = Number(d.contraction_mrr || 0), ch = Number(d.churn_mrr || 0);
        const net = nw + exp + react - cont - ch;
        const end = start + net;
        const grr = start > 0 ? ((start - cont - ch) / start) * 100 : 0;
        const nrr = start > 0 ? ((start + exp - cont - ch) / start) * 100 : 0;
        return `# CFO MRR Movement (Demo)\n- **Starting MRR:** ${f(start)}\n- **Net New MRR:** ${f(net)}\n- **Ending MRR:** ${f(end)}\n- **ARR Run Rate:** ${f(end * 12)}\n- **GRR:** ${grr.toFixed(1)}%\n- **NRR:** ${nrr.toFixed(1)}%\n`;
    }
    if (mode === 'unit_economics') {
        const arpu = Number(d.arpu || 0), gm = Number(d.gross_margin_pct || 0) / 100;
        const churn = Number(d.monthly_churn_pct || 0) / 100, cac = Number(d.cac || 0);
        const ltv = churn > 0 ? (arpu * gm) / churn : 0;
        const ratio = cac > 0 ? ltv / cac : 0;
        const payback = (arpu * gm) > 0 ? cac / (arpu * gm) : 0;
        return `# CFO Unit Economics (Demo)\n- **LTV:** ${f(ltv)}\n- **CAC:** ${f(cac)}\n- **LTV : CAC:** ${ratio.toFixed(2)}x\n- **Payback Period:** ${payback.toFixed(1)} mo\n`;
    }
    const rev = Number(d.revenue || 0), cogs = Number(d.cogs || 0), opex = Number(d.opex || 0);
    const gp = rev - cogs, ebitda = gp - opex;
    return `# CFO P&L Summary (Demo)\n- **Revenue:** ${f(rev)}\n- **Gross Profit:** ${f(gp)} (${rev > 0 ? ((gp / rev) * 100).toFixed(1) : '0.0'}%)\n- **EBITDA / Operating:** ${f(ebitda)} (${rev > 0 ? ((ebitda / rev) * 100).toFixed(1) : '0.0'}%)\n`;
}

function openToolsModal() {
    const m = document.getElementById('tools-modal');
    if (m) m.style.display = 'flex';
    const container = document.getElementById('cfo-fields');
    if (container && container.children.length === 0) renderCfoFields();
}

function closeToolsModal() { const m = document.getElementById('tools-modal'); if (m) m.style.display = 'none'; }

function switchToolsTab(tab) {
    document.querySelectorAll('.tool-tab-btn').forEach(b => b.classList.remove('active'));
    const active = document.getElementById(`tab-tool-${tab}`);
    if (active) active.classList.add('active');
    document.querySelectorAll('.tool-panel').forEach(p => { p.style.display = 'none'; });
    const panel = document.getElementById(`tool-panel-${tab}`);
    if (panel) panel.style.display = 'flex';
}

function runToolCfo() {
    const mode = document.getElementById('tool-cfo-mode').value;
    const out = document.getElementById('tools-output');
    const data = {};
    document.querySelectorAll('#cfo-fields input[data-cfo-key]').forEach(inp => {
        data[inp.dataset.cfoKey] = parseFloat(inp.value) || 0;
    });
    if (demoMode) {
        out.innerHTML = parseMarkdown(calculateCfoDemoFallback(mode, data));
        return;
    }
    out.textContent = TRANSLATIONS[currentLang].loading;
    fetch('/api/tools/cfo', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode, data })
    })
        .then(r => r.json())
        .then(d => { out.innerHTML = d.error ? `<p style="color:#ef4444">${escapeHtml(d.error)}</p>` : parseMarkdown(d.markdown || JSON.stringify(d, null, 2)); })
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
    out.textContent = TRANSLATIONS[currentLang].loading;
    fetch('/api/tools/seo', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url })
    })
        .then(r => r.json())
        .then(d => { out.innerHTML = d.error ? `<p style="color:#ef4444">${escapeHtml(d.error)}</p>` : parseMarkdown(d.markdown || JSON.stringify(d, null, 2)); })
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
    out.textContent = TRANSLATIONS[currentLang].loading;
    fetch('/api/tools/domain', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ names })
    })
        .then(r => r.json())
        .then(d => { out.innerHTML = d.error ? `<p style="color:#ef4444">${escapeHtml(d.error)}</p>` : parseMarkdown(d.markdown || JSON.stringify(d, null, 2)); })
        .catch(err => { out.textContent = 'Error: ' + err.message; });
}

window.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        const app = document.getElementById('app');
        if (app) {
            if (window.innerWidth <= 1100) {
                app.classList.add('left-open');
                app.classList.remove('right-open');
            } else {
                app.classList.remove('left-collapsed');
            }
            if (typeof fitMap === 'function') setTimeout(fitMap, 50);
        }
        const search = document.getElementById('search-input');
        if (search) {
            search.focus();
            search.select();
        }
        return;
    }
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
