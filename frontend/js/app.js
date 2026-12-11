/**
 * 主应用逻辑 - 完整功能版
 */

// ====== 工具函数 ======

function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

function showToast(msg, type) {
    const old = document.querySelector('.toast');
    if (old) old.remove();
    const t = document.createElement('div');
    t.className = 'toast toast-' + (type || 'info');
    t.textContent = msg;
    document.body.appendChild(t);
    setTimeout(() => { t.style.opacity = '0'; t.style.transition = 'opacity 0.3s'; setTimeout(() => t.remove(), 300); }, 2500);
}

// ====== 标签页切换 ======

const ContentTabs = {
    init() {
        document.querySelectorAll('#contentTabs .tab-btn').forEach(btn => {
            btn.addEventListener('click', () => this.switchTab(btn.dataset.tab));
        });
    },

    switchTab(tabId) {
        this._activate(tabId);
        localStorage.setItem('lastTab', tabId);
    },

    show(tabId) {
        this._activate(tabId);
        localStorage.setItem('lastTab', tabId);
    },

    _activate(tabId) {
        document.querySelectorAll('#contentTabs .tab-btn').forEach(b =>
            b.classList.toggle('active', b.dataset.tab === tabId));
        document.querySelectorAll('.content > .tab-content').forEach(el =>
            el.style.display = el.id === `tab-${tabId}` ? 'block' : 'none');
    }
};

// ====== 暗色模式 ======

const DarkMode = {
    init() {
        const saved = localStorage.getItem('darkMode') === 'true';
        const toggle = document.getElementById('darkModeToggle');
        toggle.checked = saved;
        if (saved) document.body.classList.add('dark-mode');
        toggle.addEventListener('change', () => {
            document.body.classList.toggle('dark-mode', toggle.checked);
            localStorage.setItem('darkMode', toggle.checked);
        });
    }
};

// ====== 音色管理器 ======

const VoiceManager = {
    voiceList: [],    // 扁平音色列表 [{id, name, description, tags, gender, age, language, style}]
    voiceMap: {},     // 完整映射 {voice_id: {name, description, tags}}
    filters: {languages: [], genders: [], styles: []},  // 可用筛选选项

    async loadVoices() {
        try {
            const r = await fetch('/api/voices');
            const data = await r.json();
            this.voiceList = data.voices || [];
            this.filters = {languages: data.languages || [], genders: data.genders || [], styles: data.styles || []};
        } catch (e) {
            console.error('加载音色列表失败:', e);
            this.voiceList = [];
        }
    },

    async loadVoiceMap() {
        try {
            const r = await fetch('/api/voice-map');
            this.voiceMap = await r.json();
        } catch (e) { console.error('加载音色映射失败:', e); }
    },

    getAllVoices() { return this.voiceList; },

    getVoiceById(id) {
        if (!id) return null;
        return this.voiceList.find(v => v.id === id) || null;
    },

    /** 按语言/风格/性别/关键词过滤 */
    getFilteredVoices(opts = {}) {
        let list = this.voiceList;
        if (opts.language) list = list.filter(v => v.language === opts.language);
        if (opts.style) list = list.filter(v => v.style === opts.style);
        if (opts.gender) list = list.filter(v => v.gender === opts.gender);
        if (opts.keywords) {
            const k = opts.keywords.toLowerCase();
            list = list.filter(v => (v.name + ' ' + v.description).toLowerCase().includes(k));
        }
        return list;
    },

    detectConflicts(characters) {
        const conflicts = [], usage = {};
        for (const c of characters) {
            const vid = c.voice_id;
            if (!vid || vid === 'need_create') continue;
            if (!usage[vid]) usage[vid] = [];
            usage[vid].push(c);
        }
        for (const [vid, chars] of Object.entries(usage)) {
            if (chars.length < 2) continue;
            const genders = new Set(chars.map(c => c.gender));
            const ages = new Set(chars.map(c => c.age_group));
            if (genders.size > 1 || ages.size > 1)
                conflicts.push({ voice_id: vid, characters: chars });
        }
        return conflicts;
    }
};

// ====== 章节规则管理器 ======

const ChapterRuleManager = {
    rules: [],
    selectedRuleId: null,

    async loadRules() {
        try {
            const r = await fetch('/api/chapter-rules');
            this.rules = await r.json();
            this.renderRuleSelect();
        } catch (e) { console.error('加载章节规则失败:', e); }
    },

    renderRuleSelect() {
        const sel = document.getElementById('chapterRuleSelect');
        if (!sel) return;
        sel.innerHTML = this.rules.map(r =>
            `<option value="${r.id}" ${r.id === 'default' ? 'selected' : ''}>${escapeHtml(r.name)} - ${escapeHtml(r.description)}</option>`
        ).join('');
        sel.addEventListener('change', e => {
            this.selectedRuleId = e.target.value;
            const g = document.getElementById('customPatternGroup');
            if (g) g.style.display = e.target.value === 'custom' ? 'block' : 'none';
        });
        document.getElementById('btnRefreshChapters')?.addEventListener('click', () => App.refreshChapters());
    },

    getSelectedRuleId() { return document.getElementById('chapterRuleSelect')?.value || 'default'; },
    getCustomPattern() { return document.getElementById('customPattern')?.value || ''; }
};

// ====== 主应用 ======

const App = {
    currentNovelId: null,
    currentChapterId: null,
    chapters: [],
    characters: [],
    synthesisJson: null,
    wavesurfer: null,
    readerLines: [],

    init() {
        this.loadNovelList();
        this.bindEvents();
    },

    bindEvents() {
        document.getElementById('btnAnalyze').addEventListener('click', () => this.startAnalysis());
        document.getElementById('btnAutoSynthesize').addEventListener('click', () => this.startAutoSynthesize());
        document.getElementById('btnSaveCharacters').addEventListener('click', () => this.saveCharacters());
        document.getElementById('btnShowCharStats').addEventListener('click', () => this.toggleCharStats());
        document.getElementById('btnDesignVoices').addEventListener('click', () => this.startDesignVoices());
        document.getElementById('characterList').addEventListener('click', (e) => {
            const btn = e.target.closest('.btn-regen-voice');
            if (btn) this.regenerateCharacterVoice(btn.dataset.name);
        });
        document.getElementById('btnPrevChapter').addEventListener('click', () => this.playPrevChapter());
        document.getElementById('btnNextChapter').addEventListener('click', () => this.playNextChapter());
        document.getElementById('btnPlay').addEventListener('click', () => this.togglePlay());
        document.getElementById('btnDownload').addEventListener('click', () => this.downloadChapter());
        document.getElementById('btnDownloadFull').addEventListener('click', () => this.downloadFullNovel());
        document.getElementById('btnPreviewVoice').addEventListener('click', () => this.previewVoice());
        document.getElementById('btnCompareVoices').addEventListener('click', () => this.compareVoices());
        document.getElementById('btnDoRegen').addEventListener('click', () => this.doRegenVoice());
        document.getElementById('btnConfirmRegen').addEventListener('click', () => this.confirmRegenVoice());
        document.getElementById('btnGenerateVoice').addEventListener('click', () => this.generateNewVoice());
        document.getElementById('btnSaveGeneratedVoice').addEventListener('click', () => this.saveGeneratedVoice());
        document.getElementById('btnRefreshStructure').addEventListener('click', () => this.refreshStructure());
        document.getElementById('btnReaderMode').addEventListener('click', () => this.toggleReaderMode());
        document.getElementById('btnBatchStructure').addEventListener('click', () => this.batchStructure());
        document.getElementById('btnBatchSynthesize').addEventListener('click', () => this.batchSynthesize());
        document.getElementById('checkAllChapters').addEventListener('change', e => this.toggleAllChapters(e.target.checked));
        document.getElementById('btnInverseChapters').addEventListener('click', () => this.inverseChapters());

        document.querySelectorAll('.tab-btn').forEach(btn =>
            btn.addEventListener('click', e => this.switchVoiceTab(e.target.dataset.tab))
        );

        // 快捷键
        document.addEventListener('keydown', e => {
            if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;
            if (e.code === 'Space') { e.preventDefault(); this.togglePlay(); }
            if (e.code === 'ArrowLeft') this.playPrevChapter();
            if (e.code === 'ArrowRight') this.playNextChapter();
        });
    },

    // ====== 小说列表 ======

    async loadNovelList() {
        try {
            const r = await fetch('/api/novels');
            this.renderNovelList(await r.json());
        } catch (e) { console.error('加载小说列表失败:', e); }
    },

    renderNovelList(novels) {
        const el = document.getElementById('novelList');
        if (!novels.length) { el.innerHTML = '<p class="empty-hint">暂无小说，请上传</p>'; return; }
        el.innerHTML = novels.map(n => `
            <div class="novel-item ${n.id === this.currentNovelId ? 'active' : ''}" data-id="${n.id}">
                <div class="novel-title">${escapeHtml(n.title)}
                    <button class="btn-del-novel" data-id="${n.id}" title="删除小说">&times;</button>
                </div>
                <div class="novel-info">章节: ${n.total_chapters || '未解析'} | ${(n.file_size / 1024).toFixed(0)}KB</div>
            </div>
        `).join('');
        el.querySelectorAll('.novel-item').forEach(item =>
            item.addEventListener('click', (e) => {
                if (e.target.classList.contains('btn-del-novel')) return;
                this.selectNovel(item.dataset.id);
            })
        );
        el.querySelectorAll('.btn-del-novel').forEach(btn =>
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                this.deleteNovel(btn.dataset.id);
            })
        );
    },

    async deleteNovel(id) {
        if (!confirm('确定要删除这本小说及其所有数据（章节、音频、分析结果）吗？此操作不可恢复！')) return;
        try {
            const r = await fetch(`/api/novels/${id}`, { method: 'DELETE' });
            if (!r.ok) throw new Error((await r.json()).detail || '删除失败');
            showToast('小说已删除', 'success');
            if (this.currentNovelId === id) {
                this.currentNovelId = null;
                this.currentChapterId = null;
            }
            this.loadNovelList();
        } catch (e) { showToast('删除失败: ' + e.message, 'error'); }
    },

    async selectNovel(id) {
        this.currentNovelId = id;
        this.currentChapterId = null;
        document.querySelectorAll('.novel-item').forEach(i => i.classList.toggle('active', i.dataset.id === id));
        document.getElementById('chapterSection').style.display = 'block';
        await this.loadChapters();
        await this.loadCharacters();
        this.showSection('analysisSection');
        document.getElementById('charEmptyHint').style.display = 'none';
        document.getElementById('characterSection').style.display = 'block';
        this.hideSection('welcomeSection');
        this.hideSection('structureSection');
        document.getElementById('structEmptyHint').style.display = 'block';
        this.hideSection('playerSection');
        document.getElementById('playerEmptyHint').style.display = 'block';
        this.hideSection('readerSection');

        // 切换到章节标签页
        ContentTabs.show('chapters');

        // 保存最后选择的小说
        localStorage.setItem('lastNovelId', id);

        // 自动加载章节历史状态
        this.loadChaptersStatus();
    },

    // ====== 章节管理 ======

    async loadChapters() {
        try {
            const rid = ChapterRuleManager.getSelectedRuleId();
            const cp = ChapterRuleManager.getCustomPattern();
            let url = `/api/novels/${this.currentNovelId}/chapters?rule_id=${rid}`;
            if (rid === 'custom' && cp) url += `&custom_pattern=${encodeURIComponent(cp)}`;
            this.chapters = await (await fetch(url)).json();
            this.renderChapterList();
        } catch (e) { console.error('加载章节失败:', e); }
    },

    async refreshChapters() {
        try {
            const rid = ChapterRuleManager.getSelectedRuleId();
            const cp = ChapterRuleManager.getCustomPattern();
            let url = `/api/novels/${this.currentNovelId}/chapters?rule_id=${rid}&force_refresh=true`;
            if (rid === 'custom' && cp) url += `&custom_pattern=${encodeURIComponent(cp)}`;
            this.chapters = await (await fetch(url)).json();
            this.renderChapterList();
        } catch (e) { console.error('刷新章节失败:', e); }
    },

    renderChapterList() {
        const el = document.getElementById('chapterList');
        el.innerHTML = '<div class="ch-table"><div class="ch-head"><span class="ch-col-check"></span><span class="ch-col-title">章节标题</span><span class="ch-col-status">状态</span><span class="ch-col-actions">操作</span></div>' +
        this.chapters.map(ch => {
            const wordCount = ch.title ? Math.round(ch.title.length * 0.5) : '-';
            let chNum = ch.id;
            if (ch.title) {
                const m = ch.title.match(/第(\d+)章|第([一二三四五六七八九十百千零]+)章|^(\d+)/);
                if (m) chNum = m[1] || m[2] || m[3] || ch.id;
            }
            return `<div class="ch-row ${ch.id === this.currentChapterId ? 'active' : ''}" data-id="${ch.id}">
                <span class="ch-col-check"><input type="checkbox" class="chk" data-id="${ch.id}"></span>
                <span class="ch-col-title">${escapeHtml(ch.title)}</span>
                <span class="ch-col-status"><span class="ch-word-count">~${wordCount}字</span></span>
                <span class="ch-col-actions">
                    <button class="btn-structure" data-id="${ch.id}">结构</button>
                    <button class="btn-synthesize" data-id="${ch.id}">合成</button>
                </span>
            </div>`;
        }).join('') + '</div>';

        el.querySelectorAll('.ch-row').forEach(item => {
            item.addEventListener('click', e => {
                if (e.target.type === 'checkbox' || e.target.closest('.btn-synthesize') || e.target.closest('.btn-structure')) return;
                this.selectChapter(parseInt(item.dataset.id));
            });
        });
        el.querySelectorAll('.btn-synthesize').forEach(btn =>
            btn.addEventListener('click', e => { e.stopPropagation(); this.synthesizeChapter(parseInt(btn.dataset.id)); })
        );
        el.querySelectorAll('.btn-structure').forEach(btn =>
            btn.addEventListener('click', e => { e.stopPropagation(); this.viewStructure(parseInt(btn.dataset.id)); })
        );
        el.querySelectorAll('.chk').forEach(chk =>
            chk.addEventListener('change', () => this.updateBatchCount())
        );

        document.getElementById('batchActions').style.display = 'block';
        this.updateChapterSelectors();
    },

    // ====== 章节选择器（结构化/播放器页面） ======

    updateChapterSelectors() {
        const structSel = document.getElementById('structChapterSelect');
        const playerSel = document.getElementById('playerChapterSelect');
        if (!structSel && !playerSel) return;

        // 获取各章节状态
        fetch(`/api/novels/${this.currentNovelId}/chapters/status`, { cache: 'no-store' }).then(r => r.json()).then(statusList => {
            const statusMap = {};
            statusList.forEach(s => { statusMap[s.id] = s; });

            const chs = this.chapters || [];
            let structOpts = '<option value="">— 选择章节 —</option>';
            let playerOpts = '<option value="">— 选择已合成的章节 —</option>';

            chs.forEach(ch => {
                const st = statusMap[ch.id];
                const label = escapeHtml(ch.title || `第${ch.id}章`);
                const mark = (st && st.structured) ? ' [✓]' : '';
                structOpts += `<option value="${ch.id}">${mark} ${label}</option>`;
                if (st && st.synthesized) {
                    playerOpts += `<option value="${ch.id}">${label}</option>`;
                }
            });

            if (structSel) structSel.innerHTML = structOpts;
            if (playerSel) playerSel.innerHTML = playerOpts;
        }).catch(() => {});
    },

    syncStructSelect(chapterId) {
        const sel = document.getElementById('structChapterSelect');
        if (!sel) return;
        // 确保该章节在下拉框中
        if (!sel.querySelector(`option[value="${chapterId}"]`)) {
            const ch = this.chapters.find(c => c.id === chapterId);
            const label = (ch ? ch.title : `第${chapterId}章`) || `第${chapterId}章`;
            sel.innerHTML += `<option value="${chapterId}">[✓] ${escapeHtml(label)}</option>`;
        }
        sel.value = chapterId;
        localStorage.setItem('lastStructChapter', chapterId);
    },

    _structPollInterval: null,

    onStructChapterSelect(id) {
        if (!id) { localStorage.removeItem('lastStructChapter'); return; }
        const numId = parseInt(id);
        this.currentChapterId = numId;
        localStorage.setItem('lastStructChapter', numId);

        // 清除之前的轮询
        if (this._structPollInterval) {
            clearInterval(this._structPollInterval);
            this._structPollInterval = null;
        }

        const tryLoad = () => {
            fetch(`/api/novels/${this.currentNovelId}/synthesis-json/${numId}`, { cache: 'no-store' }).then(r => {
                if (r.ok) {
                    r.json().then(data => {
                        this.synthesisJson = data;
                        this.renderStructure(numId);
                        document.getElementById('structEmptyHint').style.display = 'none';
                        document.getElementById('structureSection').style.display = 'block';
                        showToast('结构化加载完成', 'success');
                    });
                } else {
                    // 未结构化，启动并轮询
                    const __r = ChapterRuleManager.getSelectedRuleId();
                    const __c = ChapterRuleManager.getCustomPattern();
                    let __sUrl = `/api/novels/${this.currentNovelId}/structure/${numId}?batch_size=1&rule_id=${__r}`;
                    if (__r === 'custom' && __c) __sUrl += `&custom_pattern=${encodeURIComponent(__c)}`;
                    fetch(__sUrl, {method:'POST'}).then(() => {
                        showToast('正在结构化...（约2分钟）', 'info');
                        this._structPollInterval = setInterval(() => {
                            fetch(`/api/novels/${this.currentNovelId}/synthesis-json/${numId}`, { cache: 'no-store' }).then(sr => {
                                if (sr.ok) {
                                    clearInterval(this._structPollInterval);
                                    this._structPollInterval = null;
                                    tryLoad();
                                }
                            }).catch(() => {});
                        }, 5000);
                        setTimeout(() => {
                            if (this._structPollInterval) {
                                clearInterval(this._structPollInterval);
                                this._structPollInterval = null;
                            }
                        }, 300000);
                    });
                }
            });
        };
        tryLoad();
    },

    onPlayerChapterSelect(id) {
        if (!id) return;
        const numId = parseInt(id);
        this.currentChapterId = numId;
        // 更新章节显示
        const ch = this.chapters.find(c => c.id === numId);
        if (ch) document.getElementById('currentChapter').textContent = ch.title;
        const pos = this.chapters.findIndex(c => c.id === numId) + 1;
        document.getElementById('chapterPosition').textContent = `${pos}/${this.chapters.length}`;
        this.checkSynthesisStatus().then(() => {
            document.getElementById('playerEmptyHint').style.display = 'none';
            document.getElementById('playerSection').style.display = 'block';
            ContentTabs.show('player');
        });
    },

    // ====== 章节历史状态加载 ======

    async loadChaptersStatus() {
        if (!this.currentNovelId || !this.chapters.length) return;
        try {
            const r = await fetch(`/api/novels/${this.currentNovelId}/chapters/status`, { cache: 'no-store' });
            if (!r.ok) return;
            const statusList = await r.json();
            this.updateChapterStatusUI(statusList);
            this.updateChapterSelectors();  // 同步更新下拉框选项
        } catch (e) { /* 静默失败，不是关键功能 */ }
    },

    updateChapterStatusUI(statusList) {
        const statusMap = {};
        statusList.forEach(s => { statusMap[s.id] = s; });

        document.querySelectorAll('#chapterList .ch-row').forEach(item => {
            const id = parseInt(item.dataset.id);
            const st = statusMap[id];
            if (!st) return;

            const statusCell = item.querySelector('.ch-col-status');
            if (!statusCell) return;

            // 状态标识
            let statusText = '';
            if (st.structured) statusText += '📐';
            if (st.synthesized) statusText += (statusText ? ' ' : '') + '✅';
            statusCell.innerHTML = `<span class="ch-word-count">${statusText || '—'}</span>`;

            // 合成按钮更新
            const synthBtn = item.querySelector('.btn-synthesize');
            if (synthBtn) {
                if (st.synthesized) {
                    synthBtn.textContent = '已合成';
                    synthBtn.classList.add('completed');
                } else {
                    synthBtn.textContent = '合成';
                    synthBtn.classList.remove('completed');
                }
            }
        });

        // 自动恢复最后播放的章节
        const saved = JSON.parse(localStorage.getItem('lastPlayed') || '{}');
        if (saved.novelId === this.currentNovelId && saved.chapterId) {
            const exists = this.chapters.some(c => c.id === saved.chapterId);
            if (exists && statusMap[saved.chapterId]?.synthesized) {
                this.selectChapter(saved.chapterId);
                return;
            }
        }

        // 否则自动跳转到第一个已合成的章节
        const firstSynth = statusList.find(s => s.synthesized);
        if (firstSynth) {
            this.selectChapter(firstSynth.id);
        }
    },

    // ====== 批量操作 ======

    getSelectedChapterIds() {
        return Array.from(document.querySelectorAll('#chapterList .chk:checked')).map(c => parseInt(c.dataset.id));
    },

    updateBatchCount() {
        const ids = this.getSelectedChapterIds();
        document.getElementById('batchCount').textContent = `已选 ${ids.length} 章`;
    },

    toggleAllChapters(checked) {
        document.querySelectorAll('#chapterList .chk').forEach(c => c.checked = checked);
        this.updateBatchCount();
    },

    inverseChapters() {
        document.querySelectorAll('#chapterList .chk').forEach(c => { c.checked = !c.checked; });
        this.updateBatchCount();
    },

    async batchStructure() {
        const ids = this.getSelectedChapterIds();
        if (!ids.length) { alert('请先选择章节'); return; }
        for (const id of ids) {
            try {
                const rid2 = ChapterRuleManager.getSelectedRuleId();
                const cp2 = ChapterRuleManager.getCustomPattern();
                let structUrl2 = `/api/novels/${this.currentNovelId}/structure/${id}?batch_size=1&rule_id=${rid2}`;
                if (rid2 === 'custom' && cp2) structUrl2 += `&custom_pattern=${encodeURIComponent(cp2)}`;
                await fetch(structUrl2, { method: 'POST' });
            } catch (e) { console.error(`结构化第${id}章失败:`, e); }
        }
        alert(`已启动 ${ids.length} 章的结构化任务`);
    },

    async batchSynthesize() {
        const ids = this.getSelectedChapterIds();
        if (!ids.length) { alert('请先选择章节'); return; }
        this.showSection('synthesisSection');

        const CONCURRENCY = 2; // 服务器支持的最大并发数
        let completed = 0;
        const total = ids.length;

        // 更新状态显示
        const updateStatus = () => {
            document.getElementById('synthesisStatus').textContent =
                `批量合成: ${completed}/${total}章完成 (${Math.round((completed/total)*100)}%)`;
        };
        updateStatus();

        // 分批并发执行
        for (let i = 0; i < ids.length; i += CONCURRENCY) {
            const batch = ids.slice(i, i + CONCURRENCY);
            const promises = batch.map(async (id) => {
                try {
                    // 启动合成
                    const r = await fetch(`/api/novels/${this.currentNovelId}/tts/${id}`, { method: 'POST' });
                    if (!r.ok) {
                        const err = await r.json();
                        console.error(`启动第${id}章合成失败:`, err.detail);
                        return { id, success: false, error: err.detail };
                    }
                    // 等待完成
                    const result = await this._pollUntilDone(id);
                    completed++;
                    updateStatus();
                    return { id, success: result.status === 'completed', error: result.error };
                } catch (e) {
                    console.error(`合成第${id}章失败:`, e);
                    completed++;
                    updateStatus();
                    return { id, success: false, error: e.message };
                }
            });

            // 等待当前批次完成
            const results = await Promise.all(promises);

            // 检查是否有失败的任务
            const failed = results.filter(r => !r.success);
            if (failed.length > 0) {
                console.warn(`本批次有${failed.length}个任务失败:`, failed);
            }
        }

        document.getElementById('synthesisStatus').textContent = `批量合成完成 (${completed}/${total}章)`;
        showToast(`批量合成完成！成功 ${completed}/${total} 章`, completed === total ? 'success' : 'warning');
    },

    _pollUntilDone(chapterId, maxRetries = 10) {
        return new Promise((resolve, reject) => {
            let retries = 0;
            const poll = async () => {
                try {
                    const r = await fetch(`/api/novels/${this.currentNovelId}/tts/${chapterId}/status`, { cache: 'no-store' });
                    if (!r.ok) throw new Error(`HTTP ${r.status}`);
                    const s = await r.json();
                    if (s.status === 'completed' || s.status === 'failed') { resolve(s); return; }
                    retries = 0; // 成功获取状态后重置重试计数
                    setTimeout(poll, 3000);
                } catch (e) {
                    retries++;
                    if (retries >= maxRetries) {
                        reject(new Error('网络错误，轮询失败'));
                    } else {
                        setTimeout(poll, 3000);
                    }
                }
            };
            poll();
        });
    },

    // ====== 选择章节 ======

    async selectChapter(id) {
        this.currentChapterId = id;
        localStorage.setItem('lastChapterId', id);
        document.querySelectorAll('.ch-row').forEach(i =>
            i.classList.toggle('active', parseInt(i.dataset.id) === id)
        );
        this.showSection('synthesisSection');
        document.getElementById('playerEmptyHint').style.display = 'none';
        document.getElementById('playerSection').style.display = 'block';
        const ch = this.chapters.find(c => c.id === id);
        if (ch) document.getElementById('currentChapter').textContent = ch.title;
        const pos = this.chapters.findIndex(c => c.id === id) + 1;
        document.getElementById('chapterPosition').textContent = `${pos}/${this.chapters.length}`;
        ContentTabs.show('player');
        await this.checkSynthesisStatus();
    },

    // ====== 结构化预览 ======

    async viewStructure(chapterId) {
        if (!chapterId || isNaN(chapterId)) return;
        this.currentChapterId = chapterId;
        try {
            const r = await fetch(`/api/novels/${this.currentNovelId}/synthesis-json/${chapterId}`, { cache: 'no-store' });
            if (!r.ok) {
                // 还未结构化，触发结构化并等待完成
                const _r2 = ChapterRuleManager.getSelectedRuleId();
                const _c2 = ChapterRuleManager.getCustomPattern();
                let _u2 = `/api/novels/${this.currentNovelId}/structure/${chapterId}?batch_size=1&rule_id=${_r2}`;
                if (_r2 === 'custom' && _c2) _u2 += `&custom_pattern=${encodeURIComponent(_c2)}`;
                await fetch(_u2, { method: 'POST' });
                showToast('正在结构化...（约2分钟）', 'info');
                // 轮询等待完成
                let pollRetries = 0;
                const maxPollRetries = 60; // 5分钟，每5秒一次
                const pollInterval = setInterval(async () => {
                    try {
                        // 检查结构化任务状态
                        const statusR = await fetch(`/api/novels/${this.currentNovelId}/structure/${chapterId}/status`, { cache: 'no-store' });
                        if (statusR.ok) {
                            const statusData = await statusR.json();
                            if (statusData.status === 'failed') {
                                clearInterval(pollInterval);
                                showToast('结构化失败: ' + (statusData.error || '未知错误'), 'error');
                                return;
                            }
                        }

                        const sr = await fetch(`/api/novels/${this.currentNovelId}/synthesis-json/${chapterId}`, { cache: 'no-store' });
                        if (sr.ok) {
                            clearInterval(pollInterval);
                            const data = await sr.json();
                            this.synthesisJson = data;
                            this.renderStructure(chapterId);
                            document.getElementById('structEmptyHint').style.display = 'none';
                            document.getElementById('structureSection').style.display = 'block';
                            ContentTabs.show('structure');
                            this.syncStructSelect(chapterId);
                            showToast('结构化完成，自动合成中...', 'success');
                            this.synthesizeChapter(chapterId);
                        }

                        pollRetries++;
                        if (pollRetries >= maxPollRetries) {
                            clearInterval(pollInterval);
                            showToast('结构化超时，请重试', 'error');
                        }
                    } catch (e) {
                        pollRetries++;
                        if (pollRetries >= maxPollRetries) {
                            clearInterval(pollInterval);
                            showToast('结构化超时，请重试', 'error');
                        }
                    }
                }, 5000);
                return;
            }
            this.synthesisJson = await r.json();
            this.renderStructure(chapterId);
            document.getElementById('structEmptyHint').style.display = 'none';
            document.getElementById('structureSection').style.display = 'block';
            ContentTabs.show('structure');
            this.syncStructSelect(chapterId);
        } catch (e) {
            console.error('获取结构化数据失败:', e);
            showToast('获取结构化数据失败', 'error');
        }
    },

    renderStructure(chapterId) {
        const ch = this.chapters.find(c => c.id === chapterId);
        document.getElementById('structureChapterTitle').textContent = ch ? ch.title : `第${chapterId}章`;
        const segments = this.synthesisJson.segments || [];

        // 统计
        const nCount = segments.filter(s => s.type === 'narration').length;
        const dCount = segments.filter(s => s.type === 'dialogue').length;
        const pCount = segments.filter(s => s.type === 'pause').length;
        const totalChars = segments.reduce((sum, s) => sum + (s.text ? s.text.length : 0), 0);
        document.getElementById('structureStats').innerHTML = `
            <span>旁白 ${nCount}</span>
            <span>对话 ${dCount}</span>
            <span>停顿 ${pCount}</span>
            <span>共 ${totalChars} 字符</span>
            <button class="btn btn-sm" id="btnSaveStructure">保存修改</button>
            <button class="btn btn-sm btn-primary" id="btnReMergeSegments" title="将全部段落音频合并为章节音频">重新合成</button>
        `;

        // 可编辑段落列表
        var segHtml = "";
        segments.forEach(function(seg, i) {
            var isD = seg.type === "dialogue";
            var isP = seg.type === "pause";
            var tOpts = ["narration","dialogue","pause"].map(function(t) {
                return "<option value=\"" + t + "\"" + (t === seg.type ? " selected" : "") + ">" + (t === "narration" ? "旁白" : t === "dialogue" ? "对话" : "停顿") + "</option>";
            }).join("");
            if (i > 0) {
                segHtml += "<div class=\"seg-divider\" data-pos=\"" + i + "\"><button class=\"seg-div-btn seg-merge-up\" data-idx=\"" + i + "\" title=\"合并到上一段\">↑ 合并</button><button class=\"seg-div-btn seg-insert-before\" data-idx=\"" + i + "\" title=\"在此前插入\">＋ 插入</button></div>";
            }
            segHtml += "<div class=\"structure-segment seg-editable\" data-index=\"" + i + "\"><div class=\"seg-top-row\"><div class=\"seg-header\"><span>#" + i + "</span><select class=\"seg-type\">" + tOpts + "</select><label>停顿: <input type=\"number\" class=\"seg-pause\" value=\"" + (seg.pause_after || 500) + "\" min=\"0\" max=\"3000\" step=\"50\">ms</label>" + (isP ? "<label>时长: <input type=\"number\" class=\"seg-duration\" value=\"" + (seg.duration || 2000) + "\" min=\"100\" max=\"10000\" step=\"100\">ms</label>" : "") + "</div>" + (!isP ? "<div class=\"seg-audio-row\" data-idx=\"" + i + "\"><span class=\"seg-audio-status\">音频: 加载中...</span><audio class=\"seg-audio-player\" controls preload=\"none\" style=\"display:none;\"></audio><button class=\"btn-regenerate\" data-idx=\"" + i + "\">重新生成</button><span class=\"seg-regen-actions\" style=\"display:none;\"><button class=\"btn-keep\" data-idx=\"" + i + "\">保留</button><button class=\"btn-revert\" data-idx=\"" + i + "\">恢复</button></span><button class=\"seg-div-btn seg-split\" data-idx=\"" + i + "\" title=\"拆分为两段\">⛛ 拆分</button></div>" : "") + "</div>" + (isD ? "<div class=\"seg-meta-fields\"><label>说话人: <select class=\"seg-speaker\">" + App.getSpeakerOptions(seg.speaker || "") + "</select></label><label>音色: <select class=\"seg-voice\">" + App.getVoiceOptions((App.characters||[]).find(function(c){return c.main_name===seg.speaker})?.voice_id||seg.voice_id||"") + "</select></label><label>情绪: <input class=\"seg-emotion\" value=\"" + escapeHtml(seg.emotion || "") + "\"></label></div>" : "<div class=\"seg-meta-fields seg-narr-meta\"><label>情绪: <input class=\"seg-emotion\" value=\"" + escapeHtml(seg.emotion || "") + "\"></label></div>") + (!isP ? "<textarea class=\"seg-text\" rows=\"" + Math.min(3, Math.ceil((seg.text || "").length / 100)) + "\">" + escapeHtml(seg.text || "") + "</textarea>" : "<div class=\"seg-pause-placeholder\">⏸ 停顿 " + (seg.duration || 0) + "ms</div>") + "</div>";
        });
        document.getElementById('structureSegments').innerHTML = segHtml;

        
        // 段间操作事件
        document.querySelectorAll('.seg-merge-up').forEach(b => b.addEventListener('click', function() {
            App.mergeSegments(parseInt(this.dataset.idx) - 1, parseInt(this.dataset.idx));
        }));
        document.querySelectorAll('.seg-insert-before').forEach(b => b.addEventListener('click', function() {
            App.insertSegmentBefore(parseInt(this.dataset.idx));
        }));
        document.querySelectorAll('.seg-split').forEach(b => b.addEventListener('click', function() {
            App.splitSegment(parseInt(this.dataset.idx));
        }));

// 类型切换时显示/隐藏字段
        document.querySelectorAll('.seg-type').forEach(sel => {
            sel.addEventListener('change', function() {
                const row = this.closest('.seg-editable');
                const idx = parseInt(row.dataset.index);
                const isNowDialogue = this.value === 'dialogue';
                const isNowNarr = this.value === 'narration';
                const isNowPause = this.value === 'pause';
                // 显示/隐藏元数据字段
                const metaFields = row.querySelector('.seg-meta-fields');
                metaFields.style.display = isNowDialogue || isNowNarr ? 'flex' : 'none';
                // 切换到对话时，如果没有 speaker/voice 字段则动态创建
                if (isNowDialogue && !metaFields.querySelector('.seg-speaker')) {
                    metaFields.classList.remove('seg-narr-meta');
                    metaFields.innerHTML = `
                        <label>说话人: <select class="seg-speaker">${App.getSpeakerOptions('')}</select></label>
                        <label>音色: <select class="seg-voice">${App.getVoiceOptions('')}</select></label>
                    ` + metaFields.innerHTML;
                }
                // 对话显示speaker+voice，旁白只显示emotion
                const isDialogueFields = metaFields.querySelector('.seg-speaker')?.closest('label');
                const isVoiceFields = metaFields.querySelector('.seg-voice')?.closest('label');
                if (isDialogueFields) isDialogueFields.style.display = isNowDialogue ? '' : 'none';
                if (isVoiceFields) isVoiceFields.style.display = isNowDialogue ? '' : 'none';
                // 显示文本或停顿占位
                const textArea = row.querySelector('.seg-text');
                const pauseDiv = row.querySelector('.seg-pause-placeholder');
                const pauseDuration = row.querySelector('.seg-duration');
                if (textArea) textArea.style.display = isNowPause ? 'none' : '';
                if (pauseDiv) pauseDiv.style.display = isNowPause ? '' : 'none';
                if (pauseDuration) pauseDuration.closest('label').style.display = isNowPause ? '' : 'none';
            });
        });

        // 保存按钮
        document.getElementById('btnSaveStructure')?.addEventListener('click', () => this.saveStructure());

        // 重新合成按钮
        document.getElementById('btnReMergeSegments')?.addEventListener('click', () => this.reMergeSegments(chapterId));

        // 重新生成单段按钮
        document.querySelectorAll('.btn-regenerate').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const idx = parseInt(e.target.dataset.idx);
                this.regenerateSegment(chapterId, idx);
            });
        });

        // 保留/恢复按钮
        document.querySelectorAll('.btn-keep').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const actions = e.target.closest('.seg-regen-actions');
                if (actions) actions.style.display = 'none';
            });
        });
        document.querySelectorAll('.btn-revert').forEach(btn => {
            btn.addEventListener('click', async (e) => {
                const idx = parseInt(e.target.dataset.idx);
                const actions = e.target.closest('.seg-regen-actions');
                if (actions) actions.style.display = 'none';
                await fetch(`/api/novels/${this.currentNovelId}/tts/${chapterId}/segment/${idx}/restore`, { method: 'POST' });
                this.loadSegmentAudioStatus(chapterId);
            });
        });

        // 加载段落音频状态
        this.loadSegmentAudioStatus(chapterId);
    },

    async loadSegmentAudioStatus(chapterId) {
        if (!chapterId || isNaN(chapterId)) return;
        try {
            const r = await fetch(`/api/novels/${this.currentNovelId}/tts/${chapterId}/segments`, { cache: 'no-store' });
            if (!r.ok) return;
            const segList = await r.json();
            segList.forEach(s => {
                const row = document.querySelector(`.seg-audio-row[data-idx="${s.index}"]`);
                if (!row) return;
                const statusEl = row.querySelector('.seg-audio-status');
                const player = row.querySelector('.seg-audio-player');
                if (s.has_audio && s.audio_url) {
                    const dur = s.duration_sec ? ` ${s.duration_sec}s` : '';
                    statusEl.textContent = `✅ ${dur}`;
                    player.src = s.audio_url + '?t=' + Date.now();
                    player.style.display = 'block';
                } else if (s.type === 'pause') {
                    statusEl.textContent = '⏸ 停顿';
                } else {
                    statusEl.textContent = '❌';
                }
            });
        } catch (e) { console.error('加载段落音频状态失败:', e); }
    },

    async regenerateSegment(chapterId, segIdx) {
        const btn = document.querySelector(`.btn-regenerate[data-idx="${segIdx}"]`);
        const row = document.querySelector(`.seg-editable[data-index="${segIdx}"]`);
        if (!btn || !row) return;

        const speakerEl = row.querySelector('.seg-speaker');
        const voiceEl = row.querySelector('.seg-voice');
        const emotionEl = row.querySelector('.seg-emotion');
        const textEl = row.querySelector('.seg-text');
        const speaker = speakerEl?.value || '默认';
        const voice = voiceEl?.selectedOptions?.[0]?.text || voiceEl?.value || '默认';
        const emotion = emotionEl?.value || '无';
        const text = (textEl?.value || '').substring(0, 40);

        const ok = confirm(
            `重新生成此段音频？\n\n` +
            `说话人: ${speaker}\n音色: ${voice}\n情绪: ${emotion}\n文本: ${text}...\n\n` +
            `生成后请对比试听，再决定保留新版或恢复旧版。`
        );
        if (!ok) return;

        btn.textContent = '生成中...'; btn.disabled = true;

        const body = {};
        if (voiceEl?.value) body.voice_id = voiceEl.value;
        if (emotionEl?.value) body.emotion = emotionEl.value;
        if (textEl?.value) body.text = textEl.value;

        // 保存旧音频 URL 用于对比试听
        const oldAudio = row.querySelector('.seg-audio-player')?.src || '';

        try {
            await fetch(`/api/novels/${this.currentNovelId}/tts/${chapterId}/segment/${segIdx}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(body)
            });

            // 轮询等待段落音频文件生成
            btn.textContent = '生成中...';
            const poll = setInterval(async () => {
                const sr = await fetch(`/api/novels/${this.currentNovelId}/tts/${chapterId}/segments`, { cache: 'no-store' });
                if (!sr.ok) return;
                const segList = await sr.json();
                const seg = segList.find(s => s.index === segIdx);
                if (seg && seg.has_audio) {
                    clearInterval(poll);
                    await this.loadSegmentAudioStatus(chapterId);
                    btn.textContent = '重新生成'; btn.disabled = false;
                    // 显示保留/恢复按钮
                    const actions = row.querySelector('.seg-regen-actions');
                    if (actions) actions.style.display = '';
                }
            }, 5000);
            // 5 分钟超时
            setTimeout(() => { clearInterval(poll); btn.textContent = '重新生成'; btn.disabled = false; }, 300000);
        } catch (e) {
            console.error('重新生成失败:', e);
            btn.textContent = '重新生成'; btn.disabled = false;
            alert('重新生成失败');
        }
    },

    // ====== 段落拆分合并 ======

    splitSegment(idx) {
        const segments = this.synthesisJson.segments || [];
        if (idx < 0 || idx >= segments.length) return;
        const seg = segments[idx];
        if (seg.type === 'pause') { alert('停顿段落不能拆分'); return; }
        const text = seg.text || '';
        if (text.length < 2) { alert('文本太短，无法拆分'); return; }
        const mid = Math.floor(text.length / 2);
        let splitPos = text.length;
        for (const p of ['。','！','？','\n','，','；','、','.','!','?']) {
            const pos = text.indexOf(p, Math.floor(mid * 0.7));
            if (pos > 0 && pos < splitPos && pos < mid * 1.3) splitPos = pos + 1;
        }
        if (splitPos >= text.length) splitPos = mid;
        const text1 = text.substring(0, splitPos).trim();
        const text2 = text.substring(splitPos).trim();
        if (!text1 || !text2) { alert('拆分后有一段为空'); return; }
        const seg2 = JSON.parse(JSON.stringify(seg));
        seg.text = text1;
        seg2.text = text2;
        segments.splice(idx + 1, 0, seg2);
        this.synthesisJson.segments = segments;
        this.saveSegmentsAndRefresh();
    },

    mergeSegments(idx1, idx2) {
        const segments = this.synthesisJson.segments || [];
        if (idx1 < 0 || idx2 >= segments.length) return;
        const s1 = segments[idx1], s2 = segments[idx2];
        if (s1.type === 'pause' || s2.type === 'pause') { alert('停顿段落不能合并'); return; }
        s1.text = (s1.text || '') + (s2.text || '');
        if (s1.type === 'dialogue' && s2.type === 'dialogue' && s2.emotion) {
            s1.emotion = s1.emotion || s2.emotion;
        }
        segments.splice(idx2, 1);
        this.synthesisJson.segments = segments;
        this.saveSegmentsAndRefresh();
    },

    insertSegmentBefore(idx) {
        const segments = this.synthesisJson.segments || [];
        const newSeg = { type: 'narration', text: '', pause_after: 300, emotion: '' };
        segments.splice(idx, 0, newSeg);
        this.synthesisJson.segments = segments;
        this.saveSegmentsAndRefresh();
    },

    async saveSegmentsAndRefresh() {
        const chapterId = this.currentChapterId;
        await fetch(`/api/novels/${this.currentNovelId}/synthesis-json/${chapterId}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ segments: this.synthesisJson.segments })
        });
        showToast('段落结构已保存，音频编号已更新，请重新生成受影响的段落', 'info');
        this.renderStructure(chapterId);
    },

    async reMergeSegments(chapterId) {
        try {
            const r = await fetch(`/api/novels/${this.currentNovelId}/tts/${chapterId}/merge`, { method: 'POST' });
            if (r.ok) {
                showToast('音频合并完成！', 'success');
                // 刷新章节列表状态
                this.loadChaptersStatus();
            } else {
                const err = await r.json();
                showToast('合并失败: ' + (err.detail || ''), 'error');
            }
        } catch (e) {
            console.error('合并失败:', e);
            showToast('合并失败', 'error');
        }
    },

    async saveStructure() {
        if (!this.currentNovelId || !this.synthesisJson) return;
        const segments = [];
        document.querySelectorAll('.seg-editable').forEach(row => {
            const seg = { type: row.querySelector('.seg-type').value };
            const pauseAfter = parseInt(row.querySelector('.seg-pause').value) || 500;
            seg.pause_after = pauseAfter;

            if (seg.type === 'dialogue') {
                seg.speaker = row.querySelector('.seg-speaker').value || '';
                seg.emotion = row.querySelector('.seg-emotion').value || '';
                seg.text = row.querySelector('.seg-text')?.value || '';
            } else if (seg.type === 'pause') {
                seg.duration = parseInt(row.querySelector('.seg-duration')?.value) || 2000;
            } else {
                seg.text = row.querySelector('.seg-text')?.value || '';
                seg.emotion = row.querySelector('.seg-emotion')?.value || '';
            }
            segments.push(seg);
        });

        try {
            const ch = this.chapters.find(c => c.id === this.currentChapterId);
            const chapterId = ch ? ch.id : this.currentChapterId;
            const r = await fetch(`/api/novels/${this.currentNovelId}/synthesis-json/${chapterId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ segments })
            });
            if (r.ok) {
                showToast('结构化数据保存成功', 'success');
                // 刷新显示
                this.synthesisJson = { segments };
            } else {
                showToast('保存失败', 'error');
            }
        } catch (e) {
            console.error('保存结构化失败:', e);
            showToast('保存失败', 'error');
        }
    },

    async refreshStructure() {
        if (!this.currentChapterId) return;
        const _r3 = ChapterRuleManager.getSelectedRuleId();
        const _c3 = ChapterRuleManager.getCustomPattern();
        let _u3 = `/api/novels/${this.currentNovelId}/structure/${this.currentChapterId}?batch_size=1&rule_id=${_r3}`;
        if (_r3 === 'custom' && _c3) _u3 += `&custom_pattern=${encodeURIComponent(_c3)}`;
        await fetch(_u3, { method: 'POST' });
        alert('已重新启动结构化，请稍后刷新查看');
    },

    // ====== 合成 ======

    async synthesizeChapter(chapterId) {
        if (!chapterId || isNaN(chapterId)) return;
        if (!this.currentNovelId) { alert('请先选择小说'); return; }
        try {
            const r = await fetch(`/api/novels/${this.currentNovelId}/tts/${chapterId}`, { method: 'POST' });
            await r.json();
            const btn = document.querySelector(`.btn-synthesize[data-id="${chapterId}"]`);
            if (btn) { btn.textContent = '合成中...'; btn.disabled = true; }
            this.pollSynthesisStatus(chapterId);
        } catch (e) {
            console.error('启动合成失败:', e);
            alert('启动合成失败');
        }
    },

    pollSynthesisStatus(chapterId) {
        const poll = async () => {
            try {
                const r = await fetch(`/api/novels/${this.currentNovelId}/tts/${chapterId}/status`, { cache: 'no-store' });
                const s = await r.json();
                const btn = document.querySelector(`.btn-synthesize[data-id="${chapterId}"]`);
                if (s.status === 'completed') {
                    if (btn) { btn.textContent = '已合成'; btn.classList.add('completed'); }
                    // 自动加载播放
                    await this.checkSynthesisStatus();
                    return;
                }
                if (s.status === 'failed') {
                    if (btn) { btn.textContent = '失败'; btn.disabled = false; }
                    return;
                }
                setTimeout(poll, 3000);
            } catch (e) { setTimeout(poll, 3000); }
        };
        poll();
    },

    async checkSynthesisStatus() {
        if (!this.currentNovelId || !this.currentChapterId) return;
        try {
            const r = await fetch(`/api/novels/${this.currentNovelId}/tts/${this.currentChapterId}/status`);
            const s = await r.json();
            if (s.status === 'completed') {
                Player.loadChapter(this.currentNovelId, this.currentChapterId);
            }
        } catch (e) { console.error('检查合成状态失败:', e); }
    },

    // ====== 分析 ======

    async startAnalysis() {
        if (!this.currentNovelId) { alert('请先选择小说'); return; }
        const startChapter = parseInt(document.getElementById('startChapter').value) || 1;
        const chapterCount = parseInt(document.getElementById('chapterCount').value) || 20;
        try {
            const r = await fetch(`/api/novels/${this.currentNovelId}/analyze`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ start_chapter: startChapter, chapter_count: chapterCount })
            });
            await r.json();
            this.showSection('analysisSection');
            Progress.pollAnalysisStatus(this.currentNovelId);
        } catch (e) { console.error('启动分析失败:', e); alert('启动分析失败'); }
    },

    async startAutoSynthesize() {
        if (!this.currentNovelId) { alert('请先选择小说'); return; }
        const sc = parseInt(document.getElementById('startChapter').value) || 1;
        const cc = parseInt(document.getElementById('chapterCount').value) || 20;
        try {
            const rid = ChapterRuleManager.getSelectedRuleId();
            const cp = ChapterRuleManager.getCustomPattern();
            let autoUrl = `/api/novels/${this.currentNovelId}/auto-synthesize?start_chapter=${sc}&end_chapter=${sc + cc - 1}&rule_id=${rid}`;
            if (rid === 'custom' && cp) autoUrl += `&custom_pattern=${encodeURIComponent(cp)}`;
            const r = await fetch(autoUrl, { method: 'POST' });
            await r.json();
            this.showSection('synthesisSection');
            this.pollAutoSynthesizeStatus();
        } catch (e) { console.error('启动自动合成失败:', e); alert('启动自动合成失败'); }
    },

    async pollAutoSynthesizeStatus() {
        const poll = async () => {
            try {
                const r = await fetch(`/api/novels/${this.currentNovelId}/auto-synthesize/status`, { cache: 'no-store' });
                const s = await r.json();
                const pct = Math.round(s.progress || 0);
                document.getElementById('synthesisStatus').textContent = `${s.current_step || '处理中...'} (${pct}%)`;
                if (s.status === 'completed') { alert('自动合成完成！'); return; }
                if (s.status === 'failed') { alert('合成失败: ' + (s.error || '')); return; }
                setTimeout(poll, 5000);
            } catch (e) { setTimeout(poll, 5000); }
        };
        poll();
    },

    // ====== 人物管理 ======

    async loadCharacters() {
        try {
            const r = await fetch(`/api/novels/${this.currentNovelId}/characters`, { cache: 'no-store' });
            this.characters = await r.json();
            this.renderCharacterList();
            this.loadVoiceOptions();
            this.loadVerificationIssues();
        } catch (e) { console.error('加载人物列表失败:', e); }
    },

    async loadVerificationIssues() {
        try {
            const r = await fetch(`/api/novels/${this.currentNovelId}/verification-issues`);
            const issues = await r.json();
            const panel = document.getElementById('verificationPanel');
            const content = document.getElementById('verificationContent');
            if (!issues || !issues.length) {
                panel.style.display = 'none';
                return;
            }
            panel.style.display = 'block';
            content.innerHTML = issues.map((iss, i) => `
                <div style="margin-bottom:6px;padding:6px 8px;background:#fff;border-radius:4px;font-size:0.85em;">
                    <span style="color:#e65100;font-weight:bold;">#${i + 1}</span>
                    <span style="color:#666;">[${iss.type || '?'}]</span>
                    ${iss.character_name ? `<span style="font-weight:bold;">${escapeHtml(iss.character_name)}</span>` : ''}
                    <span>${escapeHtml(iss.description || '')}</span>
                </div>
            `).join('');
        } catch (e) { /* 无验证问题或接口异常时静默 */ }
    },

    renderCharacterList() {
        const el = document.getElementById('characterList');
        if (!this.characters.length) {
            el.innerHTML = '<p class="empty-hint">暂无人物数据，请先分析小说</p>';
            return;
        }

        // 检测音色冲突和需要创建的音色
        const conflicts = VoiceManager.detectConflicts(this.characters);
        const conflictNames = new Set();
        conflicts.forEach(c => c.characters.forEach(ch => conflictNames.add(ch.main_name)));
        const needCreateCount = this.characters.filter(c => c.voice_id === 'need_create').length;

        // 排序
        const sortMode = document.getElementById('charSortSelect')?.value || 'default';
        let sorted = [...this.characters];
        if (sortMode === 'pinyin') {
            sorted.sort((a, b) => (a.main_name || '').localeCompare(b.main_name || '', 'zh-CN'));
        }

        let html = '<div class="char-sort-bar"><span style="font-size:0.82em;color:#888;">排序:</span>' +
            '<select id="charSortSelect" class="select-sm" onchange="App.renderCharacterList()">' +
            '<option value="default" ' + (sortMode === 'default' ? 'selected' : '') + '>默认</option>' +
            '<option value="pinyin" ' + (sortMode === 'pinyin' ? 'selected' : '') + '>拼音</option>' +
            '</select></div>';
        html += '<div class="char-table"><div class="char-table-head"><span>人物</span><span>别名</span><span>性别</span><span>年龄</span><span>音色</span></div>';

        sorted.forEach(char => {
            const hasConflict = conflictNames.has(char.main_name);
            html += `<div class="char-table-row ${hasConflict ? 'has-conflict' : ''}">
                <span class="char-name">${escapeHtml(char.main_name)}${hasConflict ? '<span class="conflict-warning" title="音色冲突">⚠️</span>' : ''}</span>
                <span class="char-alias">${char.other_names?.length ? char.other_names.map(n => escapeHtml(n)).join('、') : '-'}</span>
                <span>${char.gender === 'male' ? '男' : char.gender === 'female' ? '女' : '未知'}</span>
                <span>${char.age_group === 'child' ? '儿童' : char.age_group === 'young' ? '青年' : char.age_group === 'middle' ? '中年' : char.age_group === 'elderly' ? '老年' : '未知'}</span>
                <span class="voice-selector">
                    <select class="voice-select" data-name="${escapeHtml(char.main_name)}">
                        ${this.getVoiceOptions(char.voice_id)}
                    </select>
                    <span class="assigned-voice">${this.getVoiceName(char.voice_id)}</span>
                    ${char.voice_id && char.voice_id.startsWith('custom_') ? `<button class="btn-regen-voice" data-name="${escapeHtml(char.main_name)}" title="重新生成自定义音色">🔄</button>` : ''}
                </span>
            </div>`;
        });
        html += '</div>';
        el.innerHTML = html;

        document.getElementById('btnSaveCharacters').style.display = 'inline-block';
        document.getElementById('btnAutoSynthesize').style.display = 'inline-block';

        // 显示"创建自定义音色"按钮（有 need_create 的角色时）
        const designBtn = document.getElementById('btnDesignVoices');
        if (designBtn) {
            if (needCreateCount > 0) {
                designBtn.style.display = 'inline-block';
                designBtn.textContent = `创建自定义音色 (${needCreateCount})`;
            } else {
                designBtn.style.display = 'none';
            }
        }

        if (conflicts.length) {
            console.warn('检测到音色冲突:', conflicts);
        }
    },

    getSpeakerOptions(selected) {
        let opts = '<option value="">未知</option>';
        (this.characters || []).forEach(c => {
            const name = c.main_name || '';
            opts += `<option value="${escapeHtml(name)}" ${name === selected ? 'selected' : ''}>${escapeHtml(name)}</option>`;
        });
        return opts;
    },

    getVoiceName(voiceId) {
        if (!voiceId || voiceId === 'need_create') return '';
        const v = VoiceManager.getVoiceById(voiceId);
        return v ? escapeHtml(v.name) : escapeHtml(voiceId);
    },

    getVoiceOptions(selectedId) {
        const list = VoiceManager.voiceList;
        let options = '<option value="">选择音色</option>';
        list.forEach(v => {
            const label = `${v.name}${v.language ? ' [' + v.language + ']' : ''}`;
            options += `<option value="${v.id}" ${v.id === selectedId ? 'selected' : ''}>${escapeHtml(label)}</option>`;
        });
        return options;
    },

    async saveCharacters() {
        if (!this.currentNovelId || !this.characters.length) { alert('没有人物数据可保存'); return; }
        const selects = document.querySelectorAll('.voice-select');
        const selectMap = {};
        selects.forEach(sel => { selectMap[sel.dataset.name] = sel; });
        for (const char of this.characters) {
            const sel = selectMap[char.main_name];
            if (sel) char.voice_id = sel.value;
        }
        try {
            const r = await fetch(`/api/novels/${this.currentNovelId}/characters`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(this.characters)
            });
            if (r.ok) showToast('保存成功', 'success');
        } catch (e) { console.error('保存失败:', e); showToast('保存失败', 'error'); }
    },

    // 对话统计
    toggleCharStats() {
        const panel = document.getElementById('charStatsPanel');
        const isVisible = panel.style.display !== 'none';
        panel.style.display = isVisible ? 'none' : 'block';
        if (!isVisible) this.renderCharStats();
    },

    renderCharStats() {
        if (!this.characters.length) { document.getElementById('charStatsContent').innerHTML = '<p>暂无数据</p>'; return; }
        // 从人物列表估算对话量
        const rows = this.characters.map((c, i) => {
            const hasDialogue = c.voice_id && c.voice_id !== 'need_create';
            return `<tr>
                <td>${escapeHtml(c.main_name)}</td>
                <td>${c.gender === 'male' ? '男' : c.gender === 'female' ? '女' : '未知'}</td>
                <td>${escapeHtml(c.voice_id || '未分配')}</td>
                <td>${c.other_names?.length || 0}</td>
                <td>${hasDialogue ? '✅' : '❌'}</td>
            </tr>`;
        }).join('');
        document.getElementById('charStatsContent').innerHTML = `
            <table>
                <tr><th>人物</th><th>性别</th><th>音色</th><th>别名数</th><th>有台词</th></tr>
                ${rows}
            </table>
            <p style="margin-top:8px;font-size:0.85em;color:#888;">共 ${this.characters.length} 个人物，${this.characters.filter(c => c.voice_id && c.voice_id !== 'need_create').length} 个已分配音色</p>
        `;
    },

    // ====== 自定义音色 ======

    async startDesignVoices() {
        if (!this.currentNovelId) { alert('请先选择小说'); return; }
        try {
            const r = await fetch(`/api/novels/${this.currentNovelId}/design-voices`, { method: 'POST' });
            const data = await r.json();
            if (data.count === 0) { alert('没有需要创建的自定义音色'); return; }
            this.showSection('analysisSection');
            document.getElementById('analysisStatus').textContent = `正在创建 ${data.count} 个自定义音色...`;
            this.pollDesignVoicesStatus();
        } catch (e) {
            console.error('启动音色创建失败:', e);
            alert('启动失败');
        }
    },

    pollDesignVoicesStatus() {
        const poll = async () => {
            try {
                const r = await fetch(`/api/novels/${this.currentNovelId}/design-voices/status`, { cache: 'no-store' });
                const s = await r.json();
                document.getElementById('analysisStatus').textContent =
                    `${s.current_step || '处理中...'} (${s.completed || 0}/${s.total || '?'})`;
                if (s.status === 'completed') {
                    // 等磁盘写入完成后再读
                    await new Promise(r => setTimeout(r, 500));
                    await VoiceManager.loadVoices();
                    await VoiceManager.loadVoiceMap();
                    App.renderVoiceGrid();
                    App.loadVoiceOptions();
                    await this.loadCharacters();
                    alert(`自定义音色创建完成！共创建 ${s.completed} 个音色`);
                    return;
                }
                if (s.status === 'failed') {
                    alert('创建失败: ' + (s.error || ''));
                    return;
                }
                setTimeout(poll, 3000);
            } catch (e) { setTimeout(poll, 3000); }
        };
        poll();
    },

    // ====== 音色再生对话框 ======

    openVoiceRegenForId(voiceId) {
        const v = VoiceManager.getVoiceById(voiceId);
        if (!v) return;
        // 从 characters 中找使用该音色的人物
        const chars = this.characters || [];
        const char = chars.find(c => c.voice_id === voiceId);
        const name = char ? char.main_name : (v.name || '').replace('自定义-', '') || '未知';

        document.getElementById('regenCharName').textContent = name;
        document.getElementById('regenName').value = v.name || `自定义-${name}`;
        // 用 voice_map 中的 description（原 prompt）
        const fullMap = VoiceManager.voiceMap || {};
        const info = fullMap[voiceId];
        document.getElementById('regenPrompt').value = (info && info.description) || v.description || '';
        document.getElementById('regenOrigAudio').src = `/api/novels/${this.currentNovelId}/voices/${voiceId}/audio`;
        document.getElementById('regenNewAudio').src = '';
        document.getElementById('regenNewId').textContent = '';
        document.getElementById('btnConfirmRegen').disabled = true;
        document.getElementById('voiceRegenModal').style.display = 'flex';
        this._pendingRegenId = null;
        this._pendingRegenName = name;
    },

    regenerateCharacterVoice(name) {
        if (!this.currentNovelId || !name) return;
        const char = this.characters.find(c => c.main_name === name);
        if (!char) return;
        document.getElementById('regenCharName').textContent = name;
        document.getElementById('regenName').value = `自定义-${name}`;
        document.getElementById('regenPrompt').value = char.voice_prompt || '';
        document.getElementById('regenOrigAudio').src = '';
        document.getElementById('regenNewAudio').src = '';
        document.getElementById('regenNewId').textContent = '';
        document.getElementById('btnConfirmRegen').disabled = true;
        // 加载原音色音频
        const origVid = char.voice_id;
        if (origVid) {
            document.getElementById('regenOrigAudio').src = `/api/novels/${this.currentNovelId}/voices/${origVid}/audio`;
        }
        document.getElementById('voiceRegenModal').style.display = 'flex';
        this._pendingRegenId = null;
        this._pendingRegenName = name;
    },

    closeVoiceRegenModal() {
        document.getElementById('voiceRegenModal').style.display = 'none';
        this._pendingRegenId = null;
        this._pendingRegenName = null;
    },

    async doRegenVoice() {
        const charName = this._pendingRegenName;
        const prompt = document.getElementById('regenPrompt').value.trim();
        const vName = document.getElementById('regenName').value.trim() || `自定义-${charName}`;
        if (!prompt) { alert('请填写音色提示词'); return; }
        const btn = document.getElementById('btnDoRegen');
        btn.textContent = '生成中...'; btn.disabled = true;
        try {
            const r = await fetch(`/api/novels/${this.currentNovelId}/voices/generate`, {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ prompt, name: vName })
            });
            if (!r.ok) { alert('生成失败'); btn.textContent='生成试听'; btn.disabled=false; return; }
            const data = await r.json();
            this._pendingRegenId = data.voice_id;
            document.getElementById('regenNewAudio').src = data.audio_url;
            document.getElementById('regenNewAudio').load();
            document.getElementById('regenNewId').textContent = `新音色ID: ${data.voice_id}`;
            document.getElementById('btnConfirmRegen').disabled = false;
            btn.textContent = '重新生成'; btn.disabled = false;
        } catch (e) {
            console.error('生成音色失败:', e);
            btn.textContent = '生成试听'; btn.disabled = false;
            alert('生成失败');
        }
    },

    async confirmRegenVoice() {
        const name = this._pendingRegenName;
        const vid = this._pendingRegenId;
        if (!name || !vid) return;
        try {
            const r = await fetch(`/api/novels/${this.currentNovelId}/voices/${vid}/assign`, {
                method: 'PUT', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ character_name: name })
            });
            if (!r.ok) { showToast('替换失败', 'error'); return; }
            await VoiceManager.loadVoices();
            await VoiceManager.loadVoiceMap();
            App.renderVoiceGrid();
            await this.loadCharacters();
            this.closeVoiceRegenModal();
            showToast('音色已替换', 'success');
        } catch (e) {
            console.error('替换音色失败:', e);
            alert('替换失败');
        }
    },

    // ====== 创建音色 ======

    loadCreateVoiceOptions() {
        const sel = document.getElementById('createTargetChar');
        if (!sel) return;
        let opts = '<option value="">不分配</option>';
        (this.characters || []).forEach(c => {
            const name = c.main_name || '';
            opts += `<option value="${escapeHtml(name)}">${escapeHtml(name)}</option>`;
        });
        sel.innerHTML = opts;
    },

    async generateNewVoice() {
        const prompt = document.getElementById('createPrompt').value.trim();
        const vName = document.getElementById('createName').value.trim() || '自定义音色';
        if (!prompt) { alert('请填写音色提示词'); return; }
        const btn = document.getElementById('btnGenerateVoice');
        btn.textContent = '生成中...'; btn.disabled = true;
        try {
            const r = await fetch(`/api/novels/${this.currentNovelId}/voices/generate`, {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ prompt, name: vName })
            });
            if (!r.ok) { alert('生成失败'); btn.textContent='生成'; btn.disabled=false; return; }
            const data = await r.json();
            this._pendingCreateId = data.voice_id;
            document.getElementById('createAudio').src = data.audio_url;
            document.getElementById('createAudio').load();
            document.getElementById('createVoiceId').textContent = `音色ID: ${data.voice_id}`;
            document.getElementById('createResult').style.display = 'block';
            btn.textContent = '重新生成'; btn.disabled = false;
        } catch (e) {
            console.error('生成音色失败:', e);
            btn.textContent = '生成'; btn.disabled = false;
        }
    },

    async saveGeneratedVoice() {
        const vid = this._pendingCreateId;
        const charName = document.getElementById('createTargetChar').value;
        if (!vid) return;
        if (charName) {
            try {
                await fetch(`/api/novels/${this.currentNovelId}/voices/${vid}/assign`, {
                    method: 'PUT', headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ character_name: charName })
                });
            } catch (e) { console.error('分配音色失败:', e); }
        }
        await VoiceManager.loadVoices();
        await VoiceManager.loadVoiceMap();
        App.renderVoiceGrid();
        if (charName) await this.loadCharacters();
        alert('音色已保存');
        this._pendingCreateId = null;
    },

    // ====== 音色类 ======

    loadVoiceOptions() {
        const sel = document.getElementById('voiceSelect');
        const c1 = document.getElementById('compareVoice1');
        const c2 = document.getElementById('compareVoice2');
        const list = VoiceManager.voiceList;
        let opts = '<option value="">选择音色</option>';
        list.forEach(v => {
            opts += `<option value="${v.id}">${escapeHtml(v.name || v.id)}</option>`;
        });
        sel.innerHTML = opts;
        c1.innerHTML = opts;
        c2.innerHTML = opts;
        if (c2.options.length > 1) c2.selectedIndex = Math.min(1, c2.options.length - 1);
        this.showSection('voiceSection');
    },

    switchVoiceTab(tabId) {
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === tabId));
        ['voiceListTab', 'voicePreviewTab', 'voiceCompareTab', 'voiceCreateTab'].forEach(id =>
            document.getElementById(id).style.display = id.includes(tabId) ? 'block' : 'none'
        );
        if (tabId === 'voiceCreate') this.loadCreateVoiceOptions();
    },

    async previewVoice() {
        const id = document.getElementById('voiceSelect').value;
        if (!id) { alert('请先选择音色'); return; }
        try {
            const r = await fetch(`/api/voices/${id}/preview`, { method: 'POST' });
            const blob = await r.blob();
            const url = URL.createObjectURL(blob);
            const audio = document.getElementById('voicePreview');
            audio.src = url;
            audio.style.display = 'block';
            audio.play();
            // 播放完成后释放 blob URL
            audio.addEventListener('ended', () => {
                URL.revokeObjectURL(url);
            }, { once: true });
        } catch (e) { console.error('预览音色失败:', e); alert('预览音色失败'); }
    },

    async previewVoiceById(id) {
        try {
            const r = await fetch(`/api/voices/${id}/preview`, { method: 'POST' });
            const blob = await r.blob();
            const url = URL.createObjectURL(blob);
            const audio = document.getElementById('voicePreview');
            audio.src = url;
            audio.style.display = 'block';
            audio.play();
            // 播放完成后释放 blob URL
            audio.addEventListener('ended', () => {
                URL.revokeObjectURL(url);
            }, { once: true });
            this.switchVoiceTab('voicePreview');
            document.getElementById('voiceSelect').value = id;
        } catch (e) { console.error('预览音色失败:', e); }
    },

    // 音色对比
    async compareVoices() {
        const id1 = document.getElementById('compareVoice1').value;
        const id2 = document.getElementById('compareVoice2').value;
        const text = document.getElementById('compareText').value || '你好，这是一段音色对比试听。';
        if (!id1 || !id2) { alert('请选择两个音色'); return; }

        document.getElementById('compareResults').innerHTML = '<p style="grid-column:1/-1;">正在生成对比音频...</p>';

        // 预览两个音色
        for (const [id, label] of [[id1, '音色1'], [id2, '音色2']]) {
            try {
                const r = await fetch(`/api/voices/${id}/preview`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ text })
                });
                const blob = await r.blob();
                const url = URL.createObjectURL(blob);
                const v = VoiceManager.getVoiceById(id);
                const existing = document.querySelector(`.compare-card[data-id="${id}"]`);
                if (existing) {
                    const audioEl = existing.querySelector('audio');
                    // 释放旧的 blob URL
                    if (audioEl.src && audioEl.src.startsWith('blob:')) {
                        URL.revokeObjectURL(audioEl.src);
                    }
                    audioEl.src = url;
                } else {
                    document.getElementById('compareResults').innerHTML += `
                        <div class="compare-card" data-id="${id}">
                            <h4>${escapeHtml(v ? v.name : id)}</h4>
                            <p style="font-size:0.85em;color:#888;">${escapeHtml(v ? v.description || '' : '')}</p>
                            <audio controls src="${url}"></audio>
                        </div>`;
                }
            } catch (e) { console.error(`对比${label}失败:`, e); }
        }
    },

    // ====== 阅读器模式 ======

    toggleReaderMode() {
        const section = document.getElementById('readerSection');
        if (section.style.display !== 'none') {
            section.style.display = 'none';
            return;
        }
        this.showSection('readerSection');
        this.loadReaderContent();
    },

    async loadReaderContent() {
        if (!this.currentChapterId) return;
        try {
            // 尝试加载结构化JSON来同步高亮
            const r = await fetch(`/api/novels/${this.currentNovelId}/synthesis-json/${this.currentChapterId}`, { cache: 'no-store' });
            if (!r.ok) {
                document.getElementById('readerText').innerHTML = '<p style="color:#888;">该章节尚未结构化，无法加载阅读器</p>';
                return;
            }
            const data = await r.json();
            const segments = data.segments || [];
            this.readerLines = [];

            let html = '';
            segments.forEach((seg, i) => {
                if (seg.type === 'pause') return;
                const text = seg.text || '';
                const typeLabel = seg.type === 'narration' ? '旁白' : seg.type === 'dialogue' ? `对话(${escapeHtml(seg.speaker || '')})` : '';
                const lineId = `line-${i}`;
                this.readerLines.push({ id: lineId, segmentIndex: i });
                html += `<div id="${lineId}" class="reader-line" data-seg="${i}">
                    <span style="font-size:0.75em;color:#888;margin-right:8px;">${typeLabel}</span>
                    ${escapeHtml(text)}
                </div>`;
            });
            document.getElementById('readerText').innerHTML = html;

            // 如果还未播放，突出显示第一行
            if (this.readerLines.length > 0) {
                this.highlightReaderLine(0);
            }
        } catch (e) {
            console.error('加载阅读器内容失败:', e);
            document.getElementById('readerText').innerHTML = '<p style="color:#888;">加载失败</p>';
        }
    },

    highlightReaderLine(index) {
        document.querySelectorAll('.reader-line').forEach(el => el.classList.remove('current-line'));
        if (index >= 0 && index < this.readerLines.length) {
            const el = document.getElementById(this.readerLines[index].id);
            if (el) {
                el.classList.add('current-line');
                el.scrollIntoView({ behavior: 'smooth', block: 'center' });
            }
        }
    },

    // ====== 播放控制 ======

    togglePlay() {
        const audio = document.getElementById('audioPlayer');
        if (audio.paused) {
            // 如果没有src，加载当前章节
            if (!audio.src || audio.src.indexOf('/tts/') === -1) {
                if (this.currentNovelId && this.currentChapterId) {
                    audio.src = `/api/novels/${this.currentNovelId}/tts/${this.currentChapterId}/audio`;
                    audio.load();
                } else {
                    showToast('请先在章节列表中点击已合成的章节', 'info');
                    return;
                }
            }
            audio.play().catch(() => showToast('音频加载失败，请确认该章节已合成', 'info'));
        } else {
            audio.pause();
        }
    },

    playPrevChapter() {
        const idx = this.chapters.findIndex(c => c.id === this.currentChapterId);
        if (idx > 0) this.selectChapter(this.chapters[idx - 1].id);
    },

    playNextChapter() {
        const idx = this.chapters.findIndex(c => c.id === this.currentChapterId);
        if (idx < this.chapters.length - 1) this.selectChapter(this.chapters[idx + 1].id);
    },

    // ====== 下载 ======

    downloadChapter() {
        if (!this.currentNovelId || !this.currentChapterId) return;
        const format = document.getElementById('exportFormat').value;
        window.open(`/api/novels/${this.currentNovelId}/tts/${this.currentChapterId}/audio?format=${format}`);
    },

    downloadFullNovel() {
        if (!this.currentNovelId) return;
        window.open(`/api/novels/${this.currentNovelId}/audio/full`);
    },

    // ====== 通用 ======

    showSection(id) { document.getElementById(id).style.display = 'block'; },
    hideSection(id) { document.getElementById(id).style.display = 'none'; },

    // ====== 音色网格 ======

    renderVoiceGrid() {
        const gridEl = document.getElementById('voiceGrid');
        const filters = VoiceManager.filters;
        const selLang = document.getElementById('vFilterLang')?.value || '';
        const selStyle = document.getElementById('vFilterStyle')?.value || '';
        const selGender = document.getElementById('vFilterGender')?.value || '';
        const search = document.getElementById('vSearch')?.value || '';

        let list = VoiceManager.voiceList;
        if (selLang) list = list.filter(v => v.language === selLang);
        if (selStyle) list = list.filter(v => v.style === selStyle);
        if (selGender) list = list.filter(v => v.gender === selGender);
        if (search) {
            const q = search.toLowerCase();
            list = list.filter(v => (v.name + ' ' + v.description).toLowerCase().includes(q));
        }

        const sortMode = document.getElementById('voiceSortSelect')?.value || 'default';
        if (sortMode === 'pinyin') {
            list.sort((a, b) => (a.name || '').localeCompare(b.name || '', 'zh-CN'));
        }

        // 筛选栏
        let html = '<div class="voice-filter-bar" style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:10px;">' +
            '<label>语言: <select id="vFilterLang" class="select-sm" onchange="App.renderVoiceGrid()"><option value="">全部</option>' +
            filters.languages.map(l => `<option value="${l}" ${l === selLang ? 'selected' : ''}>${l}</option>`).join('') +
            '</select></label>' +
            '<label>风格: <select id="vFilterStyle" class="select-sm" onchange="App.renderVoiceGrid()"><option value="">全部</option>' +
            filters.styles.map(s => `<option value="${s}" ${s === selStyle ? 'selected' : ''}>${s.replace(/游戏与RPG/g,'游戏').replace(/企业宣传与旁白/g,'企业宣传').replace(/有声书与小说/g,'有声书')}</option>`).join('') +
            '</select></label>' +
            '<label>性别: <select id="vFilterGender" class="select-sm" onchange="App.renderVoiceGrid()"><option value="">全部</option><option value="male">男</option><option value="female">女</option></select></label>' +
            '<input id="vSearch" class="input" placeholder="搜索音色..." value="' + escapeHtml(search) + '" oninput="App.renderVoiceGrid()" style="flex:1;min-width:150px;">' +
            '<span style="font-size:0.82em;color:#888;white-space:nowrap;">共 ' + list.length + '/' + VoiceManager.voiceList.length + '</span>' +
            '</div>';

        html += '<div class="voice-table-head" style="display:grid;grid-template-columns:2fr 3fr 1fr 1fr auto;gap:8px;padding:6px 10px;font-weight:bold;background:#f5f5f5;border-radius:4px;">' +
            '<span>音色名称</span><span>描述</span><span>语言</span><span>风格</span><span>操作</span></div>';
        list.forEach(v => {
            html += `<div class="voice-table-row" style="display:grid;grid-template-columns:2fr 3fr 1fr 1fr auto;gap:8px;padding:6px 10px;border-bottom:1px solid #eee;align-items:center;">
                <span title="${escapeHtml(v.tags ? v.tags.slice(0,6).join(', ') : '')}">${escapeHtml(v.name || v.id)}</span>
                <span style="font-size:0.85em;color:#555;">${escapeHtml((v.description||'').substring(0,60))}${(v.description||'').length>60?'...':''}</span>
                <span style="font-size:0.85em;">${escapeHtml(v.language||'')}</span>
                <span style="font-size:0.85em;">${escapeHtml((v.style||'').replace(/游戏与RPG/g,'游戏').replace(/有声书与小说/g,'有声书'))}</span>
                <span>
                    <button class="btn btn-sm" onclick="App.previewVoiceById('${v.id}')">试听</button>
                </span>
            </div>`;
        });
        if (!list.length) html += '<p style="color:#888;text-align:center;padding:20px;">无匹配音色</p>';
        gridEl.innerHTML = html;
    }
};

// ====== 播放器类 ======

const Player = {
    audioElement: null,
    currentNovelId: null,
    currentChapterId: null,

    init() {
        this.audioElement = document.getElementById('audioPlayer');
        this.bindEvents();
    },

    bindEvents() {
        document.getElementById('btnPlay')?.addEventListener('click', () => App.togglePlay());

        this.audioElement.addEventListener('play', () => {
            document.getElementById('btnPlay').textContent = '暂停';
            // 保存播放位置
            localStorage.setItem('lastPlayed', JSON.stringify({
                novelId: App.currentNovelId,
                chapterId: App.currentChapterId,
                time: 0
            }));
        });

        this.audioElement.addEventListener('pause', () => {
            document.getElementById('btnPlay').textContent = '播放';
            // 保存当前位置
            const data = JSON.parse(localStorage.getItem('lastPlayed') || '{}');
            data.time = this.audioElement.currentTime;
            localStorage.setItem('lastPlayed', JSON.stringify(data));
        });

        this.audioElement.addEventListener('ended', () => {
            document.getElementById('btnPlay').textContent = '播放';
            this.autoPlayNext();
        });

        this.audioElement.addEventListener('error', e => console.error('音频加载错误:', e));

        // 时间更新 - 更新阅读器高亮
        this.audioElement.addEventListener('timeupdate', () => {
            // 简单的进度同步: 每10%进度推进一段
            if (App.readerLines.length > 0 && this.audioElement.duration) {
                const pct = this.audioElement.currentTime / this.audioElement.duration;
                const lineIdx = Math.min(Math.floor(pct * App.readerLines.length), App.readerLines.length - 1);
                App.highlightReaderLine(lineIdx);
            }
        });
    },

    async loadChapter(novelId, chapterId) {
        this.currentNovelId = novelId;
        this.currentChapterId = chapterId;

        try {
            const r = await fetch(`/api/novels/${novelId}/tts/${chapterId}/status`, { cache: 'no-store' });
            const s = await r.json();
            if (s.status !== 'completed') {
                alert('该章节音频尚未合成完成，请先生成音频。');
                return;
            }

            // 加载音频
            this.audioElement.src = `/api/novels/${novelId}/tts/${chapterId}/audio`;
            this.audioElement.load();

            App.showSection('playerSection');

            // 恢复播放位置
            const saved = JSON.parse(localStorage.getItem('lastPlayed') || '{}');
            if (saved.novelId === novelId && saved.chapterId === chapterId && saved.time) {
                this.audioElement.currentTime = saved.time;
            }

            // 初始化波形
            this.initWaveform();
        } catch (e) { console.error('加载章节失败:', e); }
    },

    initWaveform() {
        const container = document.getElementById('waveform');
        container.innerHTML = '';
        if (typeof WaveSurfer === 'undefined') return;

        try {
            App.wavesurfer = WaveSurfer.create({
                container,
                waveColor: '#667eea',
                progressColor: '#764ba2',
                cursorColor: '#333',
                barWidth: 2,
                barRadius: 3,
                height: 60,
                normalize: true,
                backend: 'WebAudio'
            });
            App.wavesurfer.load(this.audioElement.src);
        } catch (e) {
            console.warn('波形初始化失败（可能缺少音频文件）:', e);
        }
    },

    autoPlayNext() {
        const idx = App.chapters.findIndex(c => c.id === App.currentChapterId);
        if (idx < App.chapters.length - 1) {
            setTimeout(async () => {
                await App.selectChapter(App.chapters[idx + 1].id);
                // 等待音频加载完成后再播放
                this.audioElement.addEventListener('canplay', () => {
                    this.audioElement.play().catch(() => {});
                }, { once: true });
            }, 1000);
        }
    }
};

// ====== 初始化 ======

document.addEventListener('DOMContentLoaded', async () => {
    // ====== SSE 事件监听 ======
    const sse = new EventSource('/api/events');
    sse.onmessage = (e) => {
        try {
            const msg = JSON.parse(e.data);
            const d = msg.data || {};
            if (msg.event === 'tts_completed') {
                if (d.novel_id === App.currentNovelId && d.chapter_id === App.currentChapterId) {
                    Player.loadChapter(d.novel_id, d.chapter_id);
                }
                if (d.novel_id === App.currentNovelId) {
                    App.loadChaptersStatus();
                    // 如果正在查看该章节的结构化页面，刷新段落音频状态
                    if (App.synthesisJson && App.currentChapterId === d.chapter_id) {
                        App.loadSegmentAudioStatus(d.chapter_id);
                    }
                }
            } else if (msg.event === 'structure_completed') {
                if (d.novel_id === App.currentNovelId) App.loadChaptersStatus();
            }
        } catch (_) {}
    };
    sse.onerror = () => { /* SSE reconnects automatically */ };

    DarkMode.init();
    ContentTabs.init();
    await VoiceManager.loadVoices();
    await VoiceManager.loadVoiceMap();
    await ChapterRuleManager.loadRules();
    App.init();
    App.renderVoiceGrid();
    Player.init();

    // 模型状态轮询
    pollModelStatus();

    // 自动恢复上次选择的小说
    const lastNovelId = localStorage.getItem('lastNovelId');
    if (lastNovelId) {
        const checkNovel = setInterval(() => {
            const item = document.querySelector(`.novel-item[data-id="${lastNovelId}"]`);
            if (item) {
                clearInterval(checkNovel);
                App.selectNovel(lastNovelId);
                // 恢复上次的标签页
                const lastTab = localStorage.getItem('lastTab');
                if (lastTab) {
                    setTimeout(() => ContentTabs.show(lastTab), 500);
                    // 恢复结构化的章节
                    if (lastTab === 'structure') {
                        const lastStructCh = localStorage.getItem('lastStructChapter');
                        if (lastStructCh) {
                            setTimeout(() => {
                                const sel = document.getElementById('structChapterSelect');
                                if (sel) sel.value = lastStructCh;
                                App.onStructChapterSelect(lastStructCh);
                            }, 1000);
                        }
                    }
                }
                // 恢复上次选中的章节
                const lastChapterId = parseInt(localStorage.getItem('lastChapterId'));
                if (lastChapterId) {
                    App.currentChapterId = lastChapterId;
                }
            }
        }, 300);
        setTimeout(() => clearInterval(checkNovel), 5000);
    }
});

async function pollModelStatus() {
    const el = document.getElementById('modelStatus');
    const warmBtn = document.getElementById('btnWarmupModel');
    let polling = true;

    const poll = async () => {
        if (!polling) return;

        try {
            const r = await fetch('/api/model/status');
            const s = await r.json();
            if (s.loaded) {
                el.textContent = '模型: 已就绪';
                el.className = 'model-status model-loaded';
                warmBtn.style.display = 'none';
                polling = false; // 模型加载完成，停止轮询
                return;
            } else if (s.loading) {
                el.textContent = '模型: 加载中...';
                el.className = 'model-status model-loading';
                warmBtn.textContent = '加载中...';
                warmBtn.disabled = true;
            } else {
                el.textContent = '模型: 未加载';
                el.className = 'model-status model-loading';
                warmBtn.style.display = 'inline-block';
                warmBtn.textContent = '预热模型';
                warmBtn.disabled = false;
            }
        } catch (e) { /* 服务未启动时静默 */ }

        if (polling) {
            setTimeout(poll, 3000);
        }
    };
    poll();

    warmBtn.addEventListener('click', async () => {
        warmBtn.textContent = '加载中（约2分钟）...';
        warmBtn.disabled = true;
        polling = true; // 重新开始轮询
        try {
            await fetch('/api/model/warmup', { method: 'POST' });
        } catch (e) { console.error('预热失败:', e); }
    });
}
