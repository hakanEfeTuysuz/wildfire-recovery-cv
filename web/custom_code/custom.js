/* qgis2web custom JavaScript. Loaded after the generated map scripts. */
(() => {
    const FIRE_BOUNDS = [
        [36.751988505632234, 31.170868120469027],
        [37.09812040220393, 31.776718186442952]
    ];

    const SIDDET_ITEMS = [
        { color: 'rgb(145, 207, 96)',  label: 'Düşük şiddet (3)' },
        { color: 'rgb(254, 224, 139)', label: 'Orta-düşük şiddet (4)' },
        { color: 'rgb(252, 141, 89)',  label: 'Orta-yüksek şiddet (5)' },
        { color: 'rgb(215, 48, 39)',   label: 'Yüksek şiddet (6)' }
    ];

    // 1. Lejant + Saydamlık Paneli (sağ alt)
    const panelControl = L.control({ position: 'bottomright' });

    panelControl.onAdd = () => {
        const div = L.DomUtil.create('div', 'wf-panel');
        div.innerHTML = `
            <div class="wf-header">
                <span id="wf-legend-title"></span>
                <button type="button" class="wf-toggle" id="wf-toggle-btn" title="Gizle / Göster">−</button>
            </div>
            <div class="wf-body">
                <div id="wf-legend-content"></div>
                <div class="wf-opacity">
                    <label for="wf-opacity-range">
                        <span>Katman saydamlığı</span>
                        <span id="wf-opacity-val">85%</span>
                    </label>
                    <input type="range" id="wf-opacity-range" min="0" max="100" value="85" step="5">
                </div>
            </div>
        `;

        // Kaydırıcı sürüklenirken veya tıklanırken harita kaymasın/yakınlaşmasın
        L.DomEvent.disableClickPropagation(div);
        L.DomEvent.disableScrollPropagation(div);

        const titleEl = div.querySelector('#wf-legend-title');
        const contentEl = div.querySelector('#wf-legend-content');
        const toggleBtn = div.querySelector('#wf-toggle-btn');
        const rangeEl = div.querySelector('#wf-opacity-range');
        const valEl = div.querySelector('#wf-opacity-val');

        function renderLegend(activeKey) {
            if (activeKey === 'het') {
                titleEl.textContent = 'Toparlanma — Het (100m)';
                contentEl.innerHTML = `
                    <div class="wf-gradient-bar"></div>
                    <div class="wf-ticks">
                        <span style="left: 0%;">−5.5</span>
                        <span style="left: 46.1%; transform: translateX(-50%);">−1</span>
                        <span style="left: 56.4%; transform: translateX(-50%);">0</span>
                        <span style="left: 66.6%; transform: translateX(-50%);">+1</span>
                        <span style="right: 0%;">+4.26</span>
                    </div>
                    <div class="wf-hint">
                        <span>Geride (&lt; −1)</span>
                        <span>Beklendiği gibi</span>
                        <span>İyi (&gt; +1)</span>
                    </div>
                `;
            } else {
                titleEl.textContent = 'Yanma Şiddeti (30m)';
                contentEl.innerHTML = SIDDET_ITEMS.map(item => `
                    <div class="wf-legend-row">
                        <span class="wf-swatch" style="background:${item.color};"></span>
                        <span>${item.label}</span>
                    </div>
                `).join('');
            }
        }

        // İlk açılışta gerçekten açık olan katmanı göster
        renderLegend(map.hasLayer(hetLayer) ? 'het' : 'siddet');

        // Radyo düğmesi değişince metin değil doğrudan katman nesnesi eşleştirilir
        map.on('baselayerchange', (e) => {
            renderLegend(e.layer === hetLayer ? 'het' : 'siddet');
        });

        // Saydamlık iki katmana birden uygulanır ki geçişte sıfırlanmasın
        rangeEl.addEventListener('input', (e) => {
            const pct = Number(e.target.value);
            valEl.textContent = `${pct}%`;
            siddetLayer.setOpacity(pct / 100);
            hetLayer.setOpacity(pct / 100);
        });

        // Katlama butonu
        toggleBtn.addEventListener('click', () => {
            const collapsed = div.classList.toggle('is-collapsed');
            toggleBtn.textContent = collapsed ? '+' : '−';
        });

        return div;
    };

    panelControl.addTo(map);

    // 2. Yangın Alanına Dön Butonu (sol üst)
    const resetControl = L.control({ position: 'topleft' });
    resetControl.onAdd = () => {
        const bar = L.DomUtil.create('div', 'leaflet-bar leaflet-control');
        const btn = L.DomUtil.create('a', 'wf-reset-btn', bar);
        btn.href = '#';
        btn.title = 'Yangın alanına dön';
        btn.setAttribute('role', 'button');
        btn.innerHTML = '⌂';

        L.DomEvent.disableClickPropagation(bar);
        L.DomEvent.on(btn, 'click', (e) => {
            L.DomEvent.stop(e);
            map.fitBounds(FIRE_BOUNDS);
        });

        return bar;
    };
    resetControl.addTo(map);

    // 3. İmleç Koordinatları (sol alt)
    const coordsControl = L.control({ position: 'bottomleft' });
    coordsControl.onAdd = () => {
        const div = L.DomUtil.create('div', 'wf-coords');
        div.textContent = '36.90000, 31.46000';
        map.on('mousemove', (e) => {
            div.textContent = `${e.latlng.lat.toFixed(5)}, ${e.latlng.lng.toFixed(5)}`;
        });
        return div;
    };
    coordsControl.addTo(map);

    // 4. Metrik Ölçek Çubuğu (sol alt)
    L.control.scale({
        position: 'bottomleft',
        metric: true,
        imperial: false
    }).addTo(map);
})();