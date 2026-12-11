/**
 * 进度跟踪（精简版，仅显示文本状态）
 */
const Progress = {
    analysisPolling: null,

    pollAnalysisStatus(novelId, maxRetries = 150) { // 默认5分钟超时
        if (this.analysisPolling) clearInterval(this.analysisPolling);

        App.showSection('analysisSection');

        let retries = 0;
        this.analysisPolling = setInterval(async () => {
            try {
                const r = await fetch(`/api/novels/${novelId}/analyze/status`, { cache: 'no-store' });
                if (!r.ok) throw new Error(`HTTP ${r.status}`);

                const status = await r.json();
                retries = 0; // 成功获取状态后重置重试计数

                document.getElementById('analysisStatus').textContent =
                    `${status.current_step || '处理中...'} (${Math.round(status.progress || 0)}%)`;

                if (status.status === 'completed' || status.status === 'failed') {
                    clearInterval(this.analysisPolling);
                    this.analysisPolling = null;
                    if (status.status === 'completed') {
                        await App.loadCharacters();
                        showToast('分析完成！', 'success');
                    } else {
                        showToast('分析失败: ' + (status.error || '未知错误'), 'error');
                    }
                }
            } catch (e) {
                retries++;
                console.error('查询分析状态失败:', e);
                if (retries >= maxRetries) {
                    clearInterval(this.analysisPolling);
                    this.analysisPolling = null;
                    showToast('分析状态查询超时，请刷新页面重试', 'error');
                }
            }
        }, 2000);
    },

    stopAll() {
        if (this.analysisPolling) { clearInterval(this.analysisPolling); this.analysisPolling = null; }
    }
};

window.addEventListener('beforeunload', () => Progress.stopAll());
