/* ================================================================
   ADA TURBO v2.0 — PIXEL OFFICE SIMULATION ENGINE (SPRITE ATLAS)
   ================================================================ */
const state = {};
let lastTimestamp = 0;
let activityLog = [];
let searchListenerBound = false;
let demoMode = false;

const ICON_SUN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>';
const ICON_MOON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>';
const ICON_VOL_ON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>';
const ICON_VOL_OFF = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/></svg>';

function toggleThemeMode() {
    const isDay = document.body.classList.toggle('theme-day');
    localStorage.setItem('ada_theme_day', isDay ? '1' : '0');
    const btn = document.getElementById('theme-btn');
    if (btn) btn.innerHTML = isDay ? ICON_SUN : ICON_MOON;
    if (window.ADAAudio) window.ADAAudio.playClick();
}

function toggleSoundMode() {
    if (!window.ADAAudio) return;
    const on = window.ADAAudio.toggle();
    const btn = document.getElementById('sound-btn');
    if (btn) {
        btn.innerHTML = on ? ICON_VOL_ON : ICON_VOL_OFF;
        btn.classList.toggle('is-on', on);
    }
}

function toggleLeftPanel() {
    const app = document.getElementById('app');
    if (!app) return;
    if (window.innerWidth <= 1100) {
        app.classList.toggle('left-open');
        app.classList.remove('right-open');
    } else {
        app.classList.toggle('left-collapsed');
    }
    setTimeout(fitMap, 50);
}

function toggleRightPanel() {
    const app = document.getElementById('app');
    if (!app) return;
    if (window.innerWidth <= 1100) {
        app.classList.toggle('right-open');
        app.classList.remove('left-open');
    } else {
        app.classList.toggle('right-collapsed');
    }
    setTimeout(fitMap, 50);
}

function createStars(count) {
    const layer = document.getElementById('stars-layer');
    if (!layer) return;
    for (let i = 0; i < count; i++) {
        const s = document.createElement('div');
        s.className = 'star';
        const size = Math.random() < 0.7 ? 1 : 2;
        s.style.cssText = `
            left:${Math.random() * 100}%;top:${Math.random() * 100}%;
            width:${size}px;height:${size}px;
            --dur:${2 + Math.random() * 4}s;
            --max-o:${0.2 + Math.random() * 0.5};
            animation-delay:${Math.random() * 5}s;
        `;
        layer.appendChild(s);
    }
}

function createDesks() {
    const layer = document.getElementById('entities-layer');
    if (!layer) return;
    AGENTS.forEach(a => {
        const d = document.createElement('div');
        d.className = 'desk';
        d.id = `desk-${a.slug}`;
        d.style.left = (a.deskX - 6) + 'px';
        d.style.top = (a.deskY + 22) + 'px';
        d.style.zIndex = Math.floor(a.deskY + 22);
        d.innerHTML = `
            <div class="desk-laptop"></div>
            <div class="desk-papers"></div>
            <div class="desk-plant"></div>
            <div class="desk-item">${DESK_ITEMS[a.slug] || ''}</div>
        `;
        layer.appendChild(d);
    });
}

function createAgents() {
    const layer = document.getElementById('entities-layer');
    if (!layer) return;
    AGENTS.forEach(a => {
        state[a.name] = {
            slug: a.slug,
            dept: a.dept,
            icon: a.icon || '💡',
            atlasRow: a.atlasRow || 0,
            deskX: a.deskX,
            deskY: a.deskY,
            curX: a.deskX,
            curY: a.deskY,
            phase: 'idle',
            walkTimer: null,
            workTimer: null,
            workStartTime: null,
            command: '',
            task: '',
            deliverableId: null,
            meetingSeat: null,
        };

        const el = document.createElement('div');
        el.className = 'agent';
        el.id = `agent-${a.slug}`;
        el.style.left = a.deskX + 'px';
        el.style.top = a.deskY + 'px';
        el.style.zIndex = Math.floor(a.deskY);
        el.style.setProperty('--atlas-row', String(a.atlasRow || 0));

        const bubble = document.createElement('div');
        bubble.className = 'thought-bubble';
        bubble.id = `bubble-${a.slug}`;
        bubble.textContent = a.icon || '💡';
        el.appendChild(bubble);

        const glow = document.createElement('div');
        glow.className = 'agent-glow';
        el.appendChild(glow);

        const sprite = document.createElement('div');
        sprite.className = 'sprite anim-idle';
        el.appendChild(sprite);

        const label = document.createElement('div');
        label.className = 'agent-name';
        label.textContent = a.name;
        el.appendChild(label);

        const wl = document.createElement('div');
        wl.className = 'work-label';
        wl.innerHTML = `
            <div class="work-label-cmd" id="wl-cmd-${a.slug}"></div>
            <div class="work-label-task" id="wl-task-${a.slug}"></div>
            <div class="work-label-timer" id="wl-timer-${a.slug}"></div>
        `;
        el.appendChild(wl);

        el.addEventListener('click', () => {
            if (window.ADAAudio) window.ADAAudio.playClick();
            if (state[a.name].phase === 'working') {
                dismissAgent(a.name);
            } else {
                const mapped = AGENT_COMMANDS[a.slug] || { cmd: '/mudur', task: 'Manuel tetikleme' };
                const t = TRANSLATIONS[currentLang];
                triggerWork(a.name, mapped.cmd, t.tasks[a.slug] || mapped.task);
            }
        });

        layer.appendChild(el);
    });

    // Single HTTP preload for the entire 26-agent atlas
    new Image().src = 'static/sprite_atlas.png';
}

function setIdle(agentName) {
    const s = state[agentName];
    if (!s) return;
    const sprite = document.querySelector(`#agent-${s.slug} .sprite`);
    if (sprite) sprite.className = 'sprite anim-idle';
}

function setWalk(agentName) {
    const s = state[agentName];
    if (!s) return;
    const sprite = document.querySelector(`#agent-${s.slug} .sprite`);
    if (sprite) sprite.className = 'sprite anim-walk';
}

function moveToDirect(agentName, targetX, targetY, callback, isFinal = true) {
    const s = state[agentName];
    if (!s) return;
    const el = document.getElementById(`agent-${s.slug}`);
    if (!el) return;

    const cs = getComputedStyle(el);
    const curX = parseFloat(cs.left);
    const curY = parseFloat(cs.top);

    el.style.transition = 'none';
    el.style.left = curX + 'px';
    el.style.top = curY + 'px';
    s.curX = curX;
    s.curY = curY;
    el.offsetHeight;

    if (targetX < curX) el.classList.add('face-left');
    else el.classList.remove('face-left');

    const dx = targetX - curX, dy = targetY - curY;
    const dist = Math.sqrt(dx * dx + dy * dy);
    if (dist < 5) { if (callback) callback(); return; }

    const dur = (dist / WALK_SPEED) * 1000;
    setWalk(agentName);

    el.style.transition = `left ${dur}ms linear, top ${dur}ms linear`;
    el.style.left = targetX + 'px';
    el.style.top = targetY + 'px';
    el.style.zIndex = Math.floor(targetY);
    s.curX = targetX;
    s.curY = targetY;

    clearTimeout(s.walkTimer);
    s.walkTimer = setTimeout(() => {
        if (isFinal) {
            el.classList.remove('face-left');
            setIdle(agentName);
        }
        if (callback) callback();
    }, dur);
}

function walkPath(agentName, path, callback) {
    if (!path || path.length === 0) { if (callback) callback(); return; }
    const [next, ...rest] = path;
    moveToDirect(agentName, next.x, next.y, () => walkPath(agentName, rest, callback), rest.length === 0);
}

function moveTo(agentName, targetX, targetY, callback) {
    const s = state[agentName];
    if (!s) return;
    const el = document.getElementById(`agent-${s.slug}`);
    if (!el) return;

    const cs = getComputedStyle(el);
    const curX = parseFloat(cs.left);
    const curY = parseFloat(cs.top);
    const startF = Math.floor(curY / 160);
    const targetF = Math.floor(targetY / 160);

    if (startF === targetF) {
        moveToDirect(agentName, targetX, targetY, callback, true);
        return;
    }

    const doorX = 710;
    const path = [];
    let currentF = startF;
    const startDoorY = startF * 160 + 120;
    if (Math.abs(curX - doorX) > 15 || Math.abs(curY - startDoorY) > 15) {
        path.push({ x: doorX, y: startDoorY });
    }
    if (startF < targetF) {
        while (currentF < targetF) {
            const nextF = currentF + 1;
            path.push({ x: 730, y: nextF * 160 + 30 });
            path.push({ x: 780, y: nextF * 160 + 110 });
            path.push({ x: doorX, y: nextF * 160 + 120 });
            currentF = nextF;
        }
    } else {
        while (currentF > targetF) {
            path.push({ x: 780, y: currentF * 160 + 110 });
            path.push({ x: 730, y: currentF * 160 + 30 });
            path.push({ x: doorX, y: (currentF - 1) * 160 + 120 });
            currentF--;
        }
    }
    path.push({ x: targetX, y: targetY });
    walkPath(agentName, path, callback);
}

function startWander(agentName) {
    const s = state[agentName];
    if (!s || s.phase === 'working' || s.phase === 'to-desk' || s.phase === 'to-meeting') return;
    s.phase = 'walking';
    const zone = ZONES[s.dept];
    const tx = zone.x + Math.random() * zone.w;
    const ty = zone.y + Math.random() * zone.h;
    moveTo(agentName, tx, ty, () => {
        s.phase = 'idle';
        const wait = WANDER_PAUSE_MIN + Math.random() * (WANDER_PAUSE_MAX - WANDER_PAUSE_MIN);
        s.walkTimer = setTimeout(() => startWander(agentName), wait);
    });
}

function startAllWandering() {
    AGENTS.forEach(a => {
        const delay = 500 + Math.random() * 4000;
        state[a.name].walkTimer = setTimeout(() => startWander(a.name), delay);
    });
}

function stopWander(agentName) {
    const s = state[agentName];
    if (!s) return;
    clearTimeout(s.walkTimer);
    s.walkTimer = null;
}

function resolveAgentObj(agentNameOrSlug) {
    if (!agentNameOrSlug) return null;
    if (state[agentNameOrSlug]) return AGENTS.find(a => a.name === agentNameOrSlug) || null;
    const bySlug = AGENTS.find(a => a.slug === agentNameOrSlug);
    if (bySlug) return bySlug;
    return AGENTS.find(a => a.name.toLowerCase() === String(agentNameOrSlug).toLowerCase()) || null;
}

function triggerWork(agentName, command, task, deliverableId = null) {
    const resolved = resolveAgentObj(agentName);
    if (!resolved) {
        // Null guard: log cleanly without throwing TypeError for unknown/custom agents
        addLogEntry(agentName || 'Custom Agent', command || '', task || '', deliverableId);
        return;
    }
    const name = resolved.name;
    const s = state[name];
    if (!s) return;

    if (s.phase === 'working') {
        s.command = command;
        s.task = task;
        if (deliverableId) s.deliverableId = deliverableId;
        updateWorkLabel(name);
        return;
    }

    stopWander(name);
    s.command = command;
    s.task = task;
    s.deliverableId = deliverableId;
    s.workStartTime = Date.now();
    if (window.ADAAudio) window.ADAAudio.playDispatch();

    const bubble = document.getElementById(`bubble-${s.slug}`);
    if (bubble) bubble.textContent = s.icon || '💡';
    const el = document.getElementById(`agent-${s.slug}`);
    if (el) el.classList.remove('is-done');

    const workingCount = Object.values(state).filter(
        x => x.phase === 'working' || x.phase === 'to-meeting' || x.phase === 'to-desk'
    ).length;

    if (workingCount >= 1) {
        goToMeeting(name);
        Object.entries(state).forEach(([n, st]) => {
            if (n !== name && st.phase === 'working' && st.meetingSeat === null) {
                goToMeeting(n);
            }
        });
    } else {
        goToDesk(name);
    }

    addLogEntry(name, command, task, deliverableId);
    updatePanels();
}

function markAgentCompleted(agentName, command, task, deliverableId = null) {
    const resolved = resolveAgentObj(agentName);
    if (!resolved) return;
    const name = resolved.name;
    const s = state[name];
    if (!s) return;
    if (deliverableId) s.deliverableId = deliverableId;
    const el = document.getElementById(`agent-${s.slug}`);
    const bubble = document.getElementById(`bubble-${s.slug}`);
    if (el) el.classList.add('is-done');
    if (bubble) bubble.textContent = '✓';
    if (window.ADAAudio) window.ADAAudio.playComplete();

    // Update existing latest matching log row in place to avoid duplicate entries
    const targetCmd = command || s.command;
    const existing = activityLog.find(
        e => e.agentName === name && e.command === targetCmd && e.status !== 'completed'
    );
    if (existing) {
        existing.status = 'completed';
        if (deliverableId || s.deliverableId) existing.deliverableId = deliverableId || s.deliverableId;
        if (task) existing.task = task;
        renderLog();
        flashHddLed();
    } else {
        addLogEntry(name, targetCmd, task || s.task, deliverableId || s.deliverableId, 'completed');
    }

    setTimeout(() => {
        if (el) el.classList.remove('is-done');
        if (bubble) bubble.textContent = s.icon || '💡';
        if (s.phase === 'working') dismissAgent(name);
    }, 2800);
}

function goToDesk(agentName) {
    const s = state[agentName];
    if (!s) return;
    s.phase = 'to-desk';
    s.meetingSeat = null;
    moveTo(agentName, s.deskX, s.deskY, () => {
        s.phase = 'working';
        activateWorkingState(agentName);
    });
}

function goToMeeting(agentName) {
    const s = state[agentName];
    if (!s) return;
    s.phase = 'to-meeting';
    let seatIdx = MEETING_SEATS.findIndex((seat, i) => !Object.values(state).some(st => st.meetingSeat === i));
    if (seatIdx === -1) seatIdx = Math.floor(Math.random() * MEETING_SEATS.length);
    s.meetingSeat = seatIdx;
    const seat = MEETING_SEATS[seatIdx];
    moveTo(agentName, seat.x, seat.y, () => {
        s.phase = 'working';
        activateWorkingState(agentName);
    });
}

function activateWorkingState(agentName) {
    const s = state[agentName];
    if (!s) return;
    const el = document.getElementById(`agent-${s.slug}`);
    const desk = document.getElementById(`desk-${s.slug}`);
    if (el) el.classList.add('is-working');
    if (s.meetingSeat === null && desk) desk.classList.add('desk-active');
    const glow = el ? el.querySelector('.agent-glow') : null;
    if (glow) glow.style.backgroundColor = DEPT_COLORS[s.dept] || 'var(--accent)';
    updateWorkLabel(agentName);

    clearTimeout(s.workTimer);
    s.workTimer = setTimeout(() => dismissAgent(agentName), WORK_DURATION);
    updatePanels();
}

function updateWorkLabel(agentName) {
    const s = state[agentName];
    if (!s) return;
    const cmd = document.getElementById(`wl-cmd-${s.slug}`);
    const task = document.getElementById(`wl-task-${s.slug}`);
    if (cmd) cmd.textContent = s.command;
    if (task) task.textContent = s.task;
}

function dismissAgent(agentName) {
    const s = state[agentName];
    if (!s) return;
    const el = document.getElementById(`agent-${s.slug}`);
    const desk = document.getElementById(`desk-${s.slug}`);
    clearTimeout(s.workTimer);
    if (el) el.classList.remove('is-working', 'is-done');
    if (desk) desk.classList.remove('desk-active');
    s.meetingSeat = null;
    s.phase = 'idle';

    const stillWorking = Object.entries(state).filter(([n, st]) => st.phase === 'working' && n !== agentName);
    if (stillWorking.length === 1) {
        const [name, st] = stillWorking[0];
        if (st.meetingSeat !== null) {
            st.meetingSeat = null;
            st.phase = 'to-desk';
            const dsk = document.getElementById(`desk-${st.slug}`);
            if (dsk) dsk.classList.add('desk-active');
            moveTo(name, st.deskX, st.deskY, () => { st.phase = 'working'; });
        }
    }

    s.walkTimer = setTimeout(() => startWander(agentName), 1000 + Math.random() * 2000);
    updatePanels();
}

function triggerAllWorking() {
    AGENTS.forEach(a => {
        if (state[a.name] && state[a.name].phase !== 'working') {
            triggerWork(a.name, '/team', currentLang === 'TR' ? 'Tüm ekip toplantısı' : 'All-hands meeting');
        }
    });
}

function dismissAllWorking() {
    AGENTS.forEach(a => {
        const s = state[a.name];
        if (s && (s.phase === 'working' || s.phase === 'to-desk' || s.phase === 'to-meeting')) {
            dismissAgent(a.name);
        }
    });
}

function applyAgentSearchFilter() {
    const input = document.getElementById('search-input');
    const q = (input ? input.value : '').trim().toLowerCase();
    const t = TRANSLATIONS[currentLang];
    AGENTS.forEach(a => {
        const btn = document.getElementById(`btn-${a.slug}`);
        if (!btn) return;
        const localized = (t.agents[a.slug] || '').toLowerCase();
        const match = !q || a.name.toLowerCase().includes(q) || localized.includes(q) || a.slug.includes(q);
        btn.style.display = match ? '' : 'none';
    });
}

function buildLeftPanel() {
    const container = document.getElementById('dept-list');
    if (!container) return;
    container.innerHTML = '';

    const t = TRANSLATIONS[currentLang];
    const depts = [
        { key: 'strateji', label: t.depts.strateji, color: 'var(--c-strategy)' },
        { key: 'creative', label: t.depts.creative, color: 'var(--c-creative)' },
        { key: 'marketing', label: t.depts.marketing, color: 'var(--c-marketing)' },
        { key: 'ops', label: t.depts.ops, color: 'var(--c-ops)' },
        { key: 'tech', label: t.depts.tech, color: 'var(--c-tech)' },
    ];

    depts.forEach(dept => {
        const agents = AGENTS.filter(a => a.dept === dept.key);
        const group = document.createElement('div');
        group.className = 'dept-group';
        group.innerHTML = `
            <div class="dept-header dept-hdr-${dept.key}">
                <span class="dept-dot" style="background:${dept.color}"></span>
                ${escapeHtml(dept.label)}
                <span class="dept-count">${agents.length}</span>
            </div>
        `;
        const agentsList = document.createElement('div');
        agentsList.className = 'dept-agents';
        agents.forEach(a => {
            const btn = document.createElement('button');
            btn.className = 'agent-btn';
            btn.id = `btn-${a.slug}`;
            const displayName = t.agents[a.slug] || a.name;
            btn.innerHTML = `<span class="status-dot"></span>${escapeHtml(displayName)}`;
            btn.addEventListener('click', () => {
                if (state[a.name].phase === 'working') {
                    dismissAgent(a.name);
                } else {
                    const mapped = AGENT_COMMANDS[a.slug] || { cmd: '/mudur', task: 'Manuel tetikleme' };
                    triggerWork(a.name, mapped.cmd, t.tasks[a.slug] || mapped.task);
                }
            });
            agentsList.appendChild(btn);
        });
        group.appendChild(agentsList);
        container.appendChild(group);

        const header = group.querySelector('.dept-header');
        header.addEventListener('click', () => {
            const collapsed = header.classList.toggle('is-collapsed');
            agentsList.style.display = collapsed ? 'none' : 'flex';
        });
    });

    // Bind search input ONCE (prevents duplicate listeners on language switch!)
    if (!searchListenerBound) {
        const input = document.getElementById('search-input');
        if (input) {
            input.addEventListener('input', applyAgentSearchFilter);
            searchListenerBound = true;
        }
    }
    applyAgentSearchFilter();
}

function updatePanels() {
    const activeList = document.getElementById('active-list');
    const noActive = document.getElementById('no-active');
    if (!activeList) return;
    const working = AGENTS.filter(a => {
        const s = state[a.name];
        return s && (s.phase === 'working' || s.phase === 'to-desk' || s.phase === 'to-meeting');
    });

    const cntEl = document.getElementById('active-count-r');
    const badgeEl = document.getElementById('active-badge');
    if (cntEl) cntEl.textContent = String(working.length);
    if (badgeEl) badgeEl.textContent = `${TRANSLATIONS[currentLang].active}: ${working.length}`;

    if (working.length === 0) {
        if (noActive) noActive.style.display = '';
        activeList.querySelectorAll('.active-card').forEach(c => c.remove());
    } else {
        if (noActive) noActive.style.display = 'none';
        activeList.querySelectorAll('.active-card').forEach(card => {
            if (!working.find(a => a.slug === card.dataset.slug)) card.remove();
        });
        working.forEach(a => {
            const s = state[a.name];
            let card = activeList.querySelector(`.active-card[data-slug="${a.slug}"]`);
            if (!card) {
                card = document.createElement('div');
                card.className = `active-card active-card-${a.dept}`;
                card.dataset.slug = a.slug;
                card.style.cursor = 'pointer';
                const displayName = TRANSLATIONS[currentLang].agents[a.slug] || a.name;
                card.innerHTML = `
                    <div class="active-card-sprite" style="--atlas-row:${a.atlasRow || 0}"></div>
                    <div class="active-card-info">
                        <div class="active-card-name">${escapeHtml(displayName)}</div>
                        <div class="active-card-cmd"></div>
                    </div>
                    <div class="active-card-time"></div>
                `;
                card.addEventListener('click', () => openTerminal(a.name, s.command, s.task, s.deliverableId));
                activeList.appendChild(card);
            }
            const cmdEl = card.querySelector('.active-card-cmd');
            if (cmdEl) cmdEl.textContent = s.command;
            if (s.workStartTime) {
                const elapsed = Math.floor((Date.now() - s.workStartTime) / 1000);
                const tEl = card.querySelector('.active-card-time');
                if (tEl) tEl.textContent = `${String(Math.floor(elapsed / 60)).padStart(2, '0')}:${String(elapsed % 60).padStart(2, '0')}`;
            }
        });
    }

    AGENTS.forEach(a => {
        const btn = document.getElementById(`btn-${a.slug}`);
        if (btn && state[a.name]) {
            const isW = state[a.name].phase === 'working' || state[a.name].phase === 'to-desk' || state[a.name].phase === 'to-meeting';
            btn.classList.toggle('is-working', isW);
        }
    });
}

setInterval(() => {
    AGENTS.forEach(a => {
        const s = state[a.name];
        if (s && s.phase === 'working' && s.workStartTime) {
            const elapsed = Math.floor((Date.now() - s.workStartTime) / 1000);
            const timerEl = document.getElementById(`wl-timer-${s.slug}`);
            if (timerEl) timerEl.textContent = `${String(Math.floor(elapsed / 60)).padStart(2, '0')}:${String(elapsed % 60).padStart(2, '0')}`;
        }
    });
    updatePanels();
}, 1000);

function flashHddLed() {
    const led = document.getElementById('hdd-led');
    if (led) {
        led.classList.add('flashing');
        setTimeout(() => led.classList.remove('flashing'), 150);
    }
}

function addLogEntry(agentName, command, task, deliverableId = null, status = 'started', ts = null) {
    const d = ts ? new Date(ts * 1000) : new Date();
    const timeStr = d.toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    const agent = resolveAgentObj(agentName);
    activityLog.unshift({
        agentName: agent ? agent.name : agentName,
        command,
        task,
        deliverableId,
        status,
        timeStr,
        dept: agent ? agent.dept : 'tech'
    });
    if (activityLog.length > 40) activityLog.pop();
    renderLog();
    flashHddLed();
}

function renderLog() {
    const container = document.getElementById('log-list');
    const noLogs = document.getElementById('no-logs');
    if (!container) return;
    if (noLogs) noLogs.style.display = activityLog.length ? 'none' : '';
    container.querySelectorAll('.log-entry').forEach(el => el.remove());

    const t = TRANSLATIONS[currentLang];
    activityLog.forEach(entry => {
        const agentObj = resolveAgentObj(entry.agentName);
        const displayName = agentObj ? (t.agents[agentObj.slug] || entry.agentName) : entry.agentName;
        const statusDot = entry.status === 'completed' ? '✓ ' : '';

        const div = document.createElement('div');
        div.className = 'log-entry';
        div.style.cursor = 'pointer';
        div.innerHTML = `
            <div class="log-entry-stripe" style="background-color: ${DEPT_COLORS[entry.dept] || 'var(--accent)'}"></div>
            <div class="log-entry-head">
                <span class="log-entry-agent">${escapeHtml(statusDot + displayName)}</span>
                <span class="log-entry-time">${escapeHtml(entry.timeStr)}</span>
            </div>
            <div class="log-entry-cmd">${escapeHtml(entry.command || '')}</div>
            <div class="log-entry-task">${escapeHtml(entry.task || '—')}</div>
        `;
        div.addEventListener('click', () => openTerminal(entry.agentName, entry.command, entry.task, entry.deliverableId));
        container.appendChild(div);
    });
}

function fitMap() {
    const container = document.getElementById('office-container');
    const map = document.getElementById('office-map');
    if (!container || !map) return;
    const scale = Math.min(container.clientWidth / MAP_W, 1);
    map.style.transform = `scale(${scale})`;
    map.style.marginBottom = `-${MAP_H * (1 - scale)}px`;
}

function updateClock() {
    const el = document.getElementById('clock');
    if (el) el.textContent = new Date().toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' });
}

function updateUILanguage() {
    const t = TRANSLATIONS[currentLang];
    const setTxt = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };
    const setSel = (sel, val) => { const el = document.querySelector(sel); if (el) el.textContent = val; };

    setTxt('label-floor-0', t.depts.strateji);
    setTxt('label-floor-1', t.depts.creative);
    setTxt('label-floor-2', t.meeting_room);
    setTxt('label-floor-3', t.depts.marketing);
    setTxt('label-floor-4', t.depts.ops);
    setTxt('label-floor-5', t.depts.tech);

    AGENTS.forEach(a => {
        const lbl = document.querySelector(`#agent-${a.slug} .agent-name`);
        if (lbl) lbl.textContent = t.agents[a.slug] || a.name;
    });

    setTxt('brand-title-text', t.brand_title);
    setTxt('brand-subtitle-text', t.brand_subtitle);
    const search = document.getElementById('search-input');
    if (search) search.placeholder = t.search_placeholder;

    setTxt('btn-act-callall', t.call_all);
    setTxt('btn-act-dismissall', t.dismiss_all);
    setTxt('btn-act-playground', t.playground);
    setTxt('btn-act-setup', t.setup);
    setTxt('btn-act-model', t.ai_engine);
    setTxt('btn-act-deliverables', t.deliverables);
    setTxt('btn-act-brand', t.brand_profile);
    setTxt('btn-act-tools', t.tools_btn);

    setTxt('rpanel-active-title', t.active_agents);
    setTxt('rpanel-log-title', t.activity_log);
    setTxt('no-active', t.no_active_agents);
    setTxt('no-logs', t.no_activity);

    setTxt('playground-modal-title', t.playground_title);
    setTxt('pg-label-cmd', t.pg_label_cmd);
    setTxt('pg-label-task', t.pg_label_task);
    setTxt('pg-label-out', t.pg_label_out);
    const pt = document.getElementById('play-task');
    if (pt) pt.placeholder = t.pg_placeholder;
    const pgOut = document.getElementById('playground-output');
    if (pgOut && (pgOut.textContent.includes('Workflow çıktısı') || pgOut.textContent.includes('Workflow or live AI'))) {
        pgOut.textContent = t.playground_output_placeholder;
    }

    setTxt('setup-modal-title', t.setup_title);
    setTxt('btn-setup-uvx', t.setup_uvx);
    setTxt('btn-setup-local', t.setup_local);
    document.querySelectorAll('.code-copy-btn').forEach(b => b.textContent = t.copy);

    setTxt('ai-modal-title', t.ai_modal_title);
    setTxt('ai-desc-text', t.ai_desc);
    setTxt('brand-modal-title', t.brand_title_modal);
    setTxt('brand-desc-text', t.brand_desc);
    setTxt('btn-save-brand', t.save_brand);
    setTxt('deliverables-modal-title', t.deliverables_title);
    setTxt('ktitle-draft', t.col_draft);
    setTxt('ktitle-qc', t.col_qc);
    setTxt('ktitle-approved', t.col_approved);

    setTxt('tools-modal-title', t.tools_title);
    setTxt('tab-tool-cfo', t.tool_cfo);
    setTxt('tab-tool-seo', t.tool_seo);
    setTxt('tab-tool-domain', t.tool_domain);
    setTxt('btn-tool-cfo-run', t.tool_run_cfo);
    setTxt('btn-tool-seo-run', t.tool_run_seo);
    setTxt('btn-tool-domain-run', t.tool_run_domain);

    setTxt('btn-run-workflow', t.generate_workflow);
    setTxt('btn-run-pipeline', t.run_pipeline);
    setTxt('btn-run-live-ai', t.run_live_ai);
    setTxt('btn-terminal-live-ai', t.live_terminal_ai);
    setTxt('btn-term-copy', t.copy);
    setTxt('btn-term-download', t.download_md);
    setTxt('btn-copy-playground', t.copy);
    setTxt('btn-pg-preview', t.preview_mode);
    setTxt('btn-pg-raw', t.raw_mode);
    setTxt('btn-test-ai', t.test_connection);
    setTxt('tab-brand-profile', t.brand_tab_profile);
    setTxt('tab-brand-custom', t.brand_tab_custom);
    setTxt('custom-slug-label', t.custom_slug_label);
    setTxt('custom-content-label', t.custom_content_label);
    setTxt('btn-save-custom-agent', t.save_custom_agent);
    setTxt('btn-new-custom-agent', t.new_custom_agent);
    const dSearch = document.getElementById('deliverables-search');
    if (dSearch) dSearch.placeholder = t.search_deliverables;
    const cfoSel = document.getElementById('tool-cfo-mode');
    if (cfoSel && t.cfo_modes) {
        Array.from(cfoSel.options).forEach(opt => {
            if (t.cfo_modes[opt.value]) opt.textContent = t.cfo_modes[opt.value];
        });
    }
    if (typeof renderCfoFields === 'function') renderCfoFields();
    setTxt('btn-toggle-key', t.show_key);
    setTxt('tab-ai-builtin', t.ai_tab_builtin);
    setTxt('tab-ai-gemini', t.ai_tab_gemini);
    setTxt('tab-ai-openai', t.ai_tab_openai);
    setTxt('tab-ai-anthropic', t.ai_tab_anthropic);
    setTxt('tab-ai-ollama', t.ai_tab_ollama);
    setTxt('tab-ai-custom', t.ai_tab_custom);
    setTxt('ai-presets-label', t.ai_presets_label);
    setTxt('btn-save-ai', t.save_ai);
    setTxt('lang-btn', currentLang);
    document.querySelectorAll('.terminal-close-btn').forEach(btn => btn.textContent = t.close_modal);

    const connLabel = document.getElementById('conn-label');
    if (connLabel) {
        connLabel.textContent = demoMode ? t.disconnected : (sseActive ? t.connected_sse : t.connected);
    }

    const infoBuiltin = document.getElementById('ai-info-builtin');
    if (infoBuiltin) infoBuiltin.textContent = t.ai_info_builtin;

    updateAIStatusBadge();
    buildLeftPanel();
    updatePanels();
    renderLog();
}

function toggleLanguage() {
    currentLang = currentLang === 'TR' ? 'EN' : 'TR';
    updateUILanguage();
}

window.addEventListener('DOMContentLoaded', () => {
    if (localStorage.getItem('ada_theme_day') === '1') {
        document.body.classList.add('theme-day');
        const btn = document.getElementById('theme-btn');
        if (btn) btn.innerHTML = ICON_SUN;
    }
    if (window.ADAAudio && window.ADAAudio.isEnabled()) {
        const sBtn = document.getElementById('sound-btn');
        if (sBtn) { sBtn.innerHTML = ICON_VOL_ON; sBtn.classList.add('is-on'); }
    }
    createStars(60);
    createDesks();
    createAgents();
    updateUILanguage();
    updateAIStatusBadge();
    fitMap();
    window.addEventListener('resize', fitMap);
    startAllWandering();
    updateClock();
    setInterval(updateClock, 1000);
    hydrateHistory();
    initSSE();
});
