(() => {
    const DATA_DIR = './data';
    const CLASS_ORDER = [
        'Düşük şiddet',
        'Orta-düşük şiddet',
        'Orta-yüksek şiddet',
        'Yüksek şiddet'
    ];
    const CLASS_COLORS = {
        'Düşük şiddet': '#4d9f2b',
        'Orta-düşük şiddet': '#c9a212',
        'Orta-yüksek şiddet': '#e66b2e',
        'Yüksek şiddet': '#c92a2a'
    };
    const SHORT_CLASS = {
        'Düşük şiddet': 'Düşük',
        'Orta-düşük şiddet': 'Orta-düşük',
        'Orta-yüksek şiddet': 'Orta-yüksek',
        'Yüksek şiddet': 'Yüksek'
    };

    const charts = {};
    let store = null;
    let loadPromise = null;
    let activeTab = 'ts';

    function escapeHtml(value) {
        return String(value ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function fmt(value, digits = 3) {
        if (value === null || value === undefined || Number.isNaN(value)) return '—';
        return Number(value).toFixed(digits);
    }

    // 5 CSV dosyasında tırnak içi virgül ve BOM olmadığı doğrulandığı için sade ayrıştırıcı
    function parseCSV(text) {
        const lines = text.replace(/^\uFEFF/, '').trim().split(/\r?\n/);
        if (lines.length < 2) return [];
        const headers = lines[0].split(',').map(h => h.trim());
        return lines.slice(1).filter(Boolean).map(line => {
            const cols = line.split(',');
            const row = {};
            headers.forEach((h, i) => {
                const raw = (cols[i] ?? '').trim();
                if (raw === '') {
                    row[h] = null;
                } else {
                    const num = Number(raw);
                    row[h] = Number.isNaN(num) ? raw : num;
                }
            });
            return row;
        });
    }

    async function fetchCSV(filename) {
        const res = await fetch(`${DATA_DIR}/${filename}`);
        if (!res.ok) throw new Error(`${filename} okunamadı (HTTP ${res.status})`);
        return parseCSV(await res.text());
    }

    function loadData() {
        if (!loadPromise) {
            loadPromise = Promise.all([
                fetchCSV('recovery_timeseries_dense.csv'),
                fetchCSV('recovery_metrics.csv'),
                fetchCSV('recovery_time.csv'),
                fetchCSV('het_comparison.csv'),
                fetchCSV('het_h1_test.csv')
            ]).then(([ts, metrics, rtime, hetComp, hetH1]) => {
                store = { ts, metrics, rtime, hetComp, hetH1 };
                return store;
            });
        }
        return loadPromise;
    }

    function mountChart(key, canvasId, config) {
        if (charts[key]) {
            charts[key].destroy();
            charts[key] = null;
        }
        const canvas = drawer.querySelector(`#${canvasId}`);
        if (!canvas) return;
        charts[key] = new Chart(canvas.getContext('2d'), config);
    }

    // Açma butonu ve sağ panel DOM iskeleti
    const toggleBtn = document.createElement('button');
    toggleBtn.id = 'wf-analytics-btn';
    toggleBtn.type = 'button';
    toggleBtn.textContent = 'Analiz Paneli';
    document.body.appendChild(toggleBtn);

    const drawer = document.createElement('aside');
    drawer.id = 'wf-analytics-drawer';
    drawer.setAttribute('aria-label', 'Toparlanma ve Het Analiz Paneli');
    drawer.innerHTML = `
        <div class="wf-drawer-head">
            <h2>Manavgat 2021 — Analiz Paneli</h2>
            <button type="button" class="wf-drawer-close" title="Kapat (Esc)">×</button>
        </div>
        <div class="wf-tabs">
            <button type="button" class="wf-tab-btn is-active" data-tab="ts">Zaman Serisi</button>
            <button type="button" class="wf-tab-btn" data-tab="metrics">Metrikler</button>
            <button type="button" class="wf-tab-btn" data-tab="het">Het &amp; H1</button>
        </div>
        <div class="wf-drawer-body">
            <div id="wf-panel-status"></div>

            <section class="wf-tab-pane is-active" data-pane="ts">
                <div class="wf-section-title">Şiddet sınıfına göre ortalama NBR (2021–2026)</div>
                <div class="wf-controls-row">
                    <label>
                        <input type="checkbox" id="wf-ts-pre" checked>
                        Yangın öncesi (2021-07-20) dahil
                    </label>
                </div>
                <div class="wf-chart-wrap"><canvas id="wf-chart-ts"></canvas></div>
                <div class="wf-note">
                    75 gözlem tarihi (sürüm 3). Gösterge etiketine tıklayarak sınıf açıp kapatabilirsin.
                    Eksik 5 nokta (ör. 2024-07-24) <code>spanGaps</code> ile kesintisiz çizilir; üzerine gelince piksel kapsaması (%) görünür.
                </div>
                <div class="wf-section-title">Toparlanma süresi (doğrusal projeksiyon)</div>
                <div class="wf-note is-warn">
                    Üstel modelin <code>model_toparlanma_yil</code> değeri 4 sınıfta da boş (tavan <code>A</code> doygunluğa ulaşmadı veya plato belirlenemedi). Aşağıdaki süreler geç dönem eğimine dayalı doğrusal kestirimdir.
                </div>
                <div class="wf-table-wrap" id="wf-rtime-table"></div>
            </section>

            <section class="wf-tab-pane" data-pane="metrics">
                <span class="wf-badge" id="wf-metrics-badge">Son gözlem: —</span>
                <div class="wf-controls-row">
                    <label for="wf-metric-select">Metrik:</label>
                    <select id="wf-metric-select">
                        <option value="RRI">RRI (Göreli toparlanma)</option>
                        <option value="R80P">R80P (%80 toparlanma oranı)</option>
                        <option value="YrYr">YrYr (Yıllık artış hızı)</option>
                        <option value="T80">T80 doğrusal (yıl)</option>
                    </select>
                    <label id="wf-metric-median-wrap">
                        <input type="checkbox" id="wf-metric-median">
                        Medyan kullan
                    </label>
                </div>
                <div class="wf-chart-wrap"><canvas id="wf-chart-metrics"></canvas></div>
                <div class="wf-note" id="wf-metrics-note">
                    <strong>Ham</strong> ve <strong>kontrol</strong> (yanmamış alan düzeltmeli) değerler birlikte gösterilir. <code>T80_gozlenen_yil</code> ve <code>T80_model_yil</code> henüz boş olduğu için tabloya alınmamıştır.
                </div>
                <div class="wf-section-title">Özet tablo (kontrol düzeltmeli)</div>
                <div class="wf-table-wrap" id="wf-metrics-table"></div>
            </section>

            <section class="wf-tab-pane" data-pane="het">
                <div class="wf-section-title">Het ile klasik göstergelerin koşul bağımlılığı</div>
                <div class="wf-chart-wrap is-compact"><canvas id="wf-chart-het-comp"></canvas></div>
                <div class="wf-note">
                    <strong>Het</strong> göstergesinde mekânsal CV R² = −0.386 ve max |r| = 0.035; yani yangın şiddeti veya arazi koşullarıyla açıklanamıyor. Ham toparlanmada CV R² = 0.848 (ağır biçimde dNBR kaynaklı).
                </div>
                <div class="wf-table-wrap" id="wf-het-corr-table"></div>

                <div class="wf-section-title" style="margin-top: 16px;">H1 testi (R² karşılaştırması)</div>
                <div class="wf-controls-row">
                    <label>Blok:
                        <select id="wf-h1-block">
                            <option value="1000">1000 m</option>
                            <option value="3000">3000 m</option>
                        </select>
                    </label>
                    <label>Hedef:
                        <select id="wf-h1-target">
                            <option value="2026 NBR düzeyi">2026 NBR düzeyi</option>
                            <option value="NBR artışı">NBR artışı</option>
                        </select>
                    </label>
                </div>
                <div class="wf-chart-wrap is-compact"><canvas id="wf-chart-h1"></canvas></div>
            </section>
        </div>
    `;
    document.body.appendChild(drawer);

    function renderTimeseries() {
        const includePre = drawer.querySelector('#wf-ts-pre').checked;
        const allDates = [...new Set(store.ts.map(r => r.tarih))].sort();
        const dates = includePre ? allDates : allDates.filter(d => d !== '2021-07-20');

        const lookup = new Map();
        store.ts.forEach(r => lookup.set(`${r.siddet_sinifi}|${r.tarih}`, r));

        const labels = dates.map(d => (d === '2021-07-20' ? '2021-07-20 (Önce)' : d));
        const datasets = CLASS_ORDER.map(cls => ({
            label: cls,
            data: dates.map(d => {
                const row = lookup.get(`${cls}|${d}`);
                return row ? row.ortalama_nbr : null;
            }),
            borderColor: CLASS_COLORS[cls],
            backgroundColor: CLASS_COLORS[cls],
            borderWidth: 2,
            pointRadius: 1.5,
            pointHoverRadius: 4,
            spanGaps: true,
            tension: 0.15
        }));

        mountChart('ts', 'wf-chart-ts', {
            type: 'line',
            data: { labels, datasets },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { mode: 'index', intersect: false },
                plugins: {
                    legend: { position: 'bottom', labels: { boxWidth: 10, font: { size: 10 } } },
                    tooltip: {
                        callbacks: {
                            label: ctx => {
                                if (ctx.parsed.y === null) return `${ctx.dataset.label}: veri yok`;
                                const date = dates[ctx.dataIndex];
                                const row = lookup.get(`${ctx.dataset.label}|${date}`);
                                const cov = row ? ` | kapsama %${(row.kapsama * 100).toFixed(1)}` : '';
                                return `${ctx.dataset.label}: ${ctx.parsed.y.toFixed(3)}${cov}`;
                            }
                        }
                    }
                },
                scales: {
                    x: { ticks: { maxTicksLimit: 7, font: { size: 10 } } },
                    y: { title: { display: true, text: 'Ortalama NBR', font: { size: 10 } }, ticks: { font: { size: 10 } } }
                }
            }
        });

        // recovery_time.csv tablosu
        const rowsHtml = store.rtime.map(r => {
            const pillCls = r.model_guvenilir === 'hayır' ? 'wf-status-pill is-no' : 'wf-status-pill';
            return `
                <tr title="${escapeHtml(r.sorunlar)}">
                    <td>${escapeHtml(SHORT_CLASS[r.siddet_sinifi] || r.siddet_sinifi)}</td>
                    <td>${fmt(r.dogrusal_toparlanma_yil, 1)} yıl</td>
                    <td>${fmt(r.gec_donem_egim_yil, 4)}</td>
                    <td><span class="${pillCls}">${escapeHtml(r.model_guvenilir)}</span></td>
                </tr>
            `;
        }).join('');
        drawer.querySelector('#wf-rtime-table').innerHTML = `
            <table class="wf-mini-table">
                <thead>
                    <tr>
                        <th>Sınıf</th>
                        <th>Doğrusal T.</th>
                        <th>Geç Eğim/yıl</th>
                        <th>Model</th>
                    </tr>
                </thead>
                <tbody>${rowsHtml}</tbody>
            </table>
        `;
    }

    function renderMetrics() {
        const metric = drawer.querySelector('#wf-metric-select').value;
        const medianWrap = drawer.querySelector('#wf-metric-median-wrap');
        const medianChk = drawer.querySelector('#wf-metric-median');

        const canToggleMedian = metric === 'RRI' || metric === 'R80P';
        medianWrap.style.opacity = canToggleMedian ? '1' : '0.45';
        medianChk.disabled = !canToggleMedian;
        const useMedian = canToggleMedian && medianChk.checked;

        const ordered = CLASS_ORDER.map(c => store.metrics.find(r => r.siddet_sinifi === c)).filter(Boolean);
        const obsYear = ordered[0]?.son_gozlem_yil;
        drawer.querySelector('#wf-metrics-badge').textContent = `Son gözlem: ${fmt(obsYear, 2)} yıl (2026-09-12)`;

        const labels = ordered.map(r => SHORT_CLASS[r.siddet_sinifi] || r.siddet_sinifi);
        let datasets;
        let yTitle = '';

        if (metric === 'T80') {
            yTitle = 'Yıl (doğrusal)';
            datasets = [
                {
                    label: 'Ortalama',
                    data: ordered.map(r => r.T80_dogrusal_yil),
                    backgroundColor: '#2563eb'
                },
                {
                    label: 'Medyan',
                    data: ordered.map(r => r.T80_dogrusal_yil_medyan),
                    backgroundColor: '#0f766e'
                }
            ];
        } else if (metric === 'YrYr') {
            yTitle = 'NBR / yıl';
            datasets = [
                {
                    label: 'Ham',
                    data: ordered.map(r => r.YrYr_ham),
                    backgroundColor: '#64748b'
                },
                {
                    label: 'Kontrol',
                    data: ordered.map(r => r.YrYr_kontrol),
                    backgroundColor: '#15803d'
                }
            ];
        } else {
            const suffix = useMedian ? '_medyan' : '';
            yTitle = useMedian ? `${metric} (Medyan)` : `${metric} (Ortalama)`;
            datasets = [
                {
                    label: 'Ham',
                    data: ordered.map(r => r[`${metric}_ham${suffix}`]),
                    backgroundColor: '#64748b'
                },
                {
                    label: 'Kontrol',
                    data: ordered.map(r => r[`${metric}_kontrol${suffix}`]),
                    backgroundColor: '#15803d'
                }
            ];
        }

        mountChart('metrics', 'wf-chart-metrics', {
            type: 'bar',
            data: { labels, datasets },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: 'bottom', labels: { boxWidth: 10, font: { size: 10 } } },
                    tooltip: {
                        callbacks: {
                            label: ctx => `${ctx.dataset.label}: ${fmt(ctx.parsed.y, metric === 'YrYr' ? 4 : 3)}`
                        }
                    }
                },
                scales: {
                    x: { ticks: { font: { size: 10 } } },
                    y: { title: { display: true, text: yTitle, font: { size: 10 } }, ticks: { font: { size: 10 } } }
                }
            }
        });

        drawer.querySelector('#wf-metrics-table').innerHTML = `
            <table class="wf-mini-table">
                <thead>
                    <tr>
                        <th>Sınıf</th>
                        <th>Önce NBR</th>
                        <th>RRI kont.</th>
                        <th>R80P kont.</th>
                        <th>T80 (yıl)</th>
                    </tr>
                </thead>
                <tbody>
                    ${ordered.map(r => `
                        <tr>
                            <td>${escapeHtml(SHORT_CLASS[r.siddet_sinifi] || r.siddet_sinifi)}</td>
                            <td>${fmt(r.yangin_oncesi_nbr, 3)}</td>
                            <td>${fmt(r.RRI_kontrol, 3)}</td>
                            <td>${fmt(r.R80P_kontrol, 3)}</td>
                            <td>${fmt(r.T80_dogrusal_yil, 1)}</td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    }

    function corrTint(val) {
        if (val === null || val === undefined || Number.isNaN(val)) return '';
        const alpha = Math.min(0.45, Math.abs(val) * 0.5).toFixed(2);
        return val >= 0
            ? `background: rgba(220, 38, 38, ${alpha});`
            : `background: rgba(37, 99, 235, ${alpha});`;
    }

    function renderHet() {
        const comp = store.hetComp;
        const labels = comp.map(r => {
            const g = String(r['gösterge']);
            if (g.startsWith('Het')) return 'Het (sapma)';
            if (g.startsWith('Ham')) return 'Ham artış';
            if (g.startsWith('Göreli')) return 'Göreli oran';
            return '2026 NBR';
        });

        mountChart('hetComp', 'wf-chart-het-comp', {
            type: 'bar',
            data: {
                labels,
                datasets: [
                    {
                        label: 'max |r|',
                        data: comp.map(r => r['max |r|']),
                        backgroundColor: '#ea580c'
                    },
                    {
                        label: 'Mekânsal CV R²',
                        data: comp.map(r => r['koşullarla açıklanan varyans (mekansal CV R²)']),
                        backgroundColor: '#1d4ed8'
                    }
                ]
            },
            options: {
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: 'bottom', labels: { boxWidth: 10, font: { size: 10 } } },
                    tooltip: {
                        callbacks: { label: ctx => `${ctx.dataset.label}: ${fmt(ctx.parsed.x, 3)}` }
                    }
                },
                scales: {
                    x: { min: -0.5, max: 1.0, ticks: { font: { size: 10 } } },
                    y: { ticks: { font: { size: 10 } } }
                }
            }
        });

        const corrCols = [
            { key: 'r(yangın öncesi NBR)', short: 'Önce NBR' },
            { key: 'r(yükseklik)', short: 'Yüks.' },
            { key: 'r(eğim)', short: 'Eğim' },
            { key: 'r(kuzey-güney eğim)', short: 'K-G eğim' },
            { key: 'r(dNBR (şiddet))', short: 'dNBR' }
        ];
        drawer.querySelector('#wf-het-corr-table').innerHTML = `
            <table class="wf-mini-table">
                <thead>
                    <tr>
                        <th>Gösterge</th>
                        ${corrCols.map(c => `<th>${escapeHtml(c.short)}</th>`).join('')}
                    </tr>
                </thead>
                <tbody>
                    ${comp.map((r, i) => `
                        <tr>
                            <td>${escapeHtml(labels[i])}</td>
                            ${corrCols.map(c => `<td style="${corrTint(r[c.key])}">${fmt(r[c.key], 3)}</td>`).join('')}
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;

        renderH1();
    }

    function renderH1() {
        const block = drawer.querySelector('#wf-h1-block').value;
        const target = drawer.querySelector('#wf-h1-target').value;
        const condOrder = ['yalnızca şiddet', 'yangın öncesi NBR + arazi', 'beş koşul'];
        const condLabels = ['Yalnızca şiddet', 'Önce NBR + arazi', 'Beş koşul'];

        const pick = (model, cond) => {
            const row = store.hetH1.find(
                r => String(r['blok (m)']) === block && r.hedef === target && r.model === model && r['koşullar'] === cond
            );
            return row ? row['R²'] : null;
        };

        mountChart('h1', 'wf-chart-h1', {
            type: 'bar',
            data: {
                labels: condLabels,
                datasets: [
                    {
                        label: 'Doğrusal',
                        data: condOrder.map(c => pick('Doğrusal', c)),
                        backgroundColor: '#334155'
                    },
                    {
                        label: 'Sığ ağaç',
                        data: condOrder.map(c => pick('Sığ ağaç', c)),
                        backgroundColor: '#059669'
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: 'bottom', labels: { boxWidth: 10, font: { size: 10 } } },
                    tooltip: {
                        callbacks: { label: ctx => `${ctx.dataset.label} R²: ${fmt(ctx.parsed.y, 3)}` }
                    }
                },
                scales: {
                    x: { ticks: { font: { size: 10 } } },
                    y: { min: 0, max: 1.0, title: { display: true, text: 'R²', font: { size: 10 } }, ticks: { font: { size: 10 } } }
                }
            }
        });
    }

    function renderActiveTab() {
        if (!store) return;
        if (activeTab === 'ts') renderTimeseries();
        else if (activeTab === 'metrics') renderMetrics();
        else if (activeTab === 'het') renderHet();
    }

    async function ensureOpenAndRender() {
        const statusEl = drawer.querySelector('#wf-panel-status');
        if (typeof Chart === 'undefined') {
            statusEl.innerHTML = '<div class="wf-error">Chart.js yüklenemedi. <code>index.html</code> içindeki Chart.js script bağlantısını kontrol et.</div>';
            return;
        }
        if (!store) {
            statusEl.innerHTML = '<div class="wf-note">CSV verileri yükleniyor...</div>';
            try {
                await loadData();
                statusEl.innerHTML = '';
            } catch (err) {
                statusEl.innerHTML = `<div class="wf-error">Veri yüklenemedi: ${escapeHtml(err.message)}. 5 CSV dosyasının <code>web/data/</code> içinde olduğundan ve sayfayı <code>http.server</code> ile açtığından emin ol.</div>`;
                return;
            }
        }
        renderActiveTab();
    }

    // Olay bağlantıları
    toggleBtn.addEventListener('click', () => {
        const open = drawer.classList.toggle('is-open');
        if (open) ensureOpenAndRender();
    });
    drawer.querySelector('.wf-drawer-close').addEventListener('click', () => {
        drawer.classList.remove('is-open');
    });
    document.addEventListener('keydown', e => {
        if (e.key === 'Escape') drawer.classList.remove('is-open');
    });

    drawer.querySelectorAll('.wf-tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            activeTab = btn.dataset.tab;
            drawer.querySelectorAll('.wf-tab-btn').forEach(b => b.classList.toggle('is-active', b === btn));
            drawer.querySelectorAll('.wf-tab-pane').forEach(p => p.classList.toggle('is-active', p.dataset.pane === activeTab));
            ensureOpenAndRender();
        });
    });

    drawer.querySelector('#wf-ts-pre').addEventListener('change', () => store && renderTimeseries());
    drawer.querySelector('#wf-metric-select').addEventListener('change', () => store && renderMetrics());
    drawer.querySelector('#wf-metric-median').addEventListener('change', () => store && renderMetrics());
    drawer.querySelector('#wf-h1-block').addEventListener('change', () => store && renderH1());
    drawer.querySelector('#wf-h1-target').addEventListener('change', () => store && renderH1());
})();