(function () {
  const $ = (id) => document.getElementById(id);
  function parseJSONScript(id) { const node = $(id); if (!node) return null; try { return JSON.parse(node.textContent); } catch (error) { console.error(error); return null; } }
  function escapeHtml(value) { return String(value ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#039;'); }
  function uiText(state, key, params) {
    const raw = (state && state.ui && state.ui[key]) || '';
    if (!params) return raw;
    return String(raw).replace(/\{(\w+)\}/g, (_, k) => (params[k] != null ? String(params[k]) : ''));
  }
  function showToast(message, type) { const toast = $('toast'); if (!toast) return; toast.textContent = message; toast.className = `toast ${type || 'success'}`; clearTimeout(showToast._timer); showToast._timer = setTimeout(() => { toast.className = 'toast hidden'; }, 3200); }
  function humanStatus(status, state) {
    const map = { present: 'status_present', late: 'status_late', absent: 'status_absent', active: 'status_active', ended: 'status_ended', idle: 'status_idle', unmarked: 'status_pending', pending: 'status_pending' };
    const key = map[status];
    if (key && state && state.ui && state.ui[key]) return state.ui[key];
    return state && state.ui && state.ui.status_pending ? state.ui.status_pending : 'Pending';
  }
  function alertLevelLabel(level, state) {
    const map = { good: 'status_good', watch: 'status_watch', poor: 'status_poor', missing: 'status_missing' };
    const key = map[level];
    if (key && state && state.ui && state.ui[key]) return state.ui[key];
    return level || '';
  }
  function formatMetric(value, suffix='') { if (value === null || value === undefined || value === '') return '—'; return `${value}${suffix}`; }
  function renderSparkline(svg, values, options) {
    if (!svg) return; const width = svg.viewBox.baseVal && svg.viewBox.baseVal.width ? svg.viewBox.baseVal.width : 340; const height = svg.viewBox.baseVal && svg.viewBox.baseVal.height ? svg.viewBox.baseVal.height : 110; const padding = options.padding || 14; svg.innerHTML = '';
    const valid = values.map((value, index) => ({ value, index })).filter((item) => item.value !== null && item.value !== undefined && Number.isFinite(item.value));
    const text = (content, x, y, anchor='start') => { const node = document.createElementNS('http://www.w3.org/2000/svg', 'text'); node.setAttribute('x', String(x)); node.setAttribute('y', String(y)); node.setAttribute('font-size', options.fontSize || '11'); node.setAttribute('fill', '#75839a'); node.setAttribute('text-anchor', anchor); node.textContent = content; svg.appendChild(node); };
    const noDataLabel = options.noDataText || 'No data yet';
    if (!valid.length) { text(noDataLabel, width / 2, height / 2, 'middle'); return; }
    const minValue = options.min ?? Math.min(...valid.map((item) => item.value)); const maxValueRaw = options.max ?? Math.max(...valid.map((item) => item.value)); const maxValue = maxValueRaw === minValue ? minValue + 1 : maxValueRaw; const xStep = valid.length === 1 ? 0 : (width - padding * 2) / (valid.length - 1);
    const xAt = (index) => padding + index * xStep; const yAt = (value) => { const ratio = (value - minValue) / (maxValue - minValue); return height - padding - ratio * (height - padding * 2); };
    [0.25, 0.5, 0.75].forEach((ratio) => { const y = padding + (height - padding * 2) * ratio; const line = document.createElementNS('http://www.w3.org/2000/svg', 'line'); line.setAttribute('x1', String(padding)); line.setAttribute('x2', String(width - padding)); line.setAttribute('y1', String(y)); line.setAttribute('y2', String(y)); line.setAttribute('stroke', 'rgba(19,34,56,0.08)'); line.setAttribute('stroke-width', '1'); svg.appendChild(line); });
    let pathData = ''; valid.forEach((point, idx) => { const x = xAt(idx); const y = yAt(point.value); pathData += idx === 0 ? `M ${x} ${y}` : ` L ${x} ${y}`; });
    const areaPath = `${pathData} L ${xAt(valid.length - 1)} ${height - padding} L ${xAt(0)} ${height - padding} Z`;
    const fill = document.createElementNS('http://www.w3.org/2000/svg', 'path'); fill.setAttribute('d', areaPath); fill.setAttribute('fill', options.fill || 'rgba(40,102,246,0.10)'); svg.appendChild(fill);
    const line = document.createElementNS('http://www.w3.org/2000/svg', 'path'); line.setAttribute('d', pathData); line.setAttribute('fill', 'none'); line.setAttribute('stroke', options.stroke || '#2866f6'); line.setAttribute('stroke-width', String(options.strokeWidth || 3)); line.setAttribute('stroke-linecap', 'round'); line.setAttribute('stroke-linejoin', 'round'); svg.appendChild(line);
    const last = valid[valid.length - 1]; const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle'); circle.setAttribute('cx', String(xAt(valid.length - 1))); circle.setAttribute('cy', String(yAt(last.value))); circle.setAttribute('r', '4'); circle.setAttribute('fill', options.stroke || '#2866f6'); svg.appendChild(circle);
    text(`${minValue.toFixed(options.decimals ?? 0)}${options.suffix || ''}`, padding, height - 2, 'start'); text(`${maxValueRaw.toFixed(options.decimals ?? 0)}${options.suffix || ''}`, width - padding, padding - 2, 'end');
  }
  const dashboard = { state: parseJSONScript('initial-state'), pollTimer: null, pendingRefresh: false };
  function setText(id, value) { const node = $(id); if (node) node.textContent = value; }
  function updateScenarioHelp() {
    const state = dashboard.state; const note = $('scenario-note'); const scenarioSelect = $('scenario-select'); const modeSelect = $('mode-select'); if (!note || !scenarioSelect || !state) return;
    const scenario = (state.scenarios || []).find((item) => item.id === scenarioSelect.value);
    if (modeSelect && modeSelect.value === 'live') { note.textContent = state.ui ? state.ui.live_mode_help : ''; scenarioSelect.disabled = true; return; }
    scenarioSelect.disabled = false; if (!scenario) { note.textContent = state.ui ? state.ui.scenario_pick_replay : ''; return; }
    const suffix = state.ui ? uiText(state, 'scenario_demo_suffix', { mins: scenario.duration_minutes, secs: scenario.replay_seconds_per_minute }) : '';
    note.textContent = `${scenario.description} ${suffix}`;
  }
  function renderAlerts(alerts, state) {
    const container = $('alert-list'); if (!container) return;
    const u = state && state.ui ? state.ui : {};
    if (!alerts || !alerts.length) {
      container.innerHTML = `<div class="alert-item"><div class="badge neutral">${escapeHtml(u.no_alert_ok || 'OK')}</div><div><strong>${escapeHtml(u.no_alert_title || '')}</strong><div class="row-note">${escapeHtml(u.no_alert_detail || '')}</div></div></div>`;
      return;
    }
    container.innerHTML = alerts.slice().reverse().map((alert) => { const time = new Date(alert.occurred_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }); const levelLabel = escapeHtml(alertLevelLabel(alert.level, state)); return `<div class="alert-item"><div class="badge ${escapeHtml(alert.level)}">${levelLabel}</div><div><div><strong>${escapeHtml(alert.headline)}</strong> <span class="row-note">${time}</span></div><div class="row-note">${escapeHtml(alert.detail)}</div></div></div>`; }).join('');
  }
  function renderRoster(rows, session, state) {
    const body = $('roster-table-body'); if (!body) return; const scanDisabled = !session || session.status !== 'active'; const correctionDisabled = !session;
    const u = state && state.ui ? state.ui : {};
    const bp = u.btn_present || 'Present'; const bl = u.btn_late || 'Late'; const ba = u.btn_absent || 'Absent'; const bs = u.btn_simulate_scan || 'Simulate scan';
    body.innerHTML = rows.map((row) => { const note = row.note ? `<div class="row-note">${escapeHtml(row.note)}</div>` : ''; return `<tr><td><div class="row-name"><strong>${escapeHtml(row.full_name)}</strong>${note}</div></td><td>${escapeHtml(row.student_id)}</td><td><span class="badge ${escapeHtml(row.status)}">${escapeHtml(humanStatus(row.status, state))}</span></td><td>${escapeHtml(row.first_checkin_at || '—')}</td><td><div class="table-actions"><button class="button ghost small override-btn" data-student-id="${escapeHtml(row.student_id)}" data-status="present" ${correctionDisabled ? 'disabled' : ''}>${escapeHtml(bp)}</button><button class="button ghost small override-btn" data-student-id="${escapeHtml(row.student_id)}" data-status="late" ${correctionDisabled ? 'disabled' : ''}>${escapeHtml(bl)}</button><button class="button ghost small override-btn" data-student-id="${escapeHtml(row.student_id)}" data-status="absent" ${correctionDisabled ? 'disabled' : ''}>${escapeHtml(ba)}</button></div></td><td><button class="button secondary small simulate-scan-btn" data-student-id="${escapeHtml(row.student_id)}" ${scanDisabled ? 'disabled' : ''}>${escapeHtml(bs)}</button></td></tr>`; }).join('');
  }
  function renderReportPreview(report, state) {
    setText('metric-rate', `${report.attendance_rate || 0}%`); setText('metric-present', report.counts.present); setText('metric-late', report.counts.late); setText('metric-absent', report.counts.absent);
    const u = state && state.ui ? state.ui : {};
    const lateList = $('late-list'); const absentList = $('absent-list'); const notes = $('report-notes');
    if (lateList) lateList.innerHTML = (report.late_students || []).length ? report.late_students.map((student) => `<li>${escapeHtml(student.full_name)} <span class="list-meta">${escapeHtml(student.first_checkin_at || '')}</span></li>`).join('') : `<li>${escapeHtml(u.report_list_no_late || '')}</li>`;
    if (absentList) absentList.innerHTML = (report.absent_students || []).length ? report.absent_students.map((student) => `<li>${escapeHtml(student.full_name)}</li>`).join('') : `<li>${escapeHtml(u.report_list_no_absent || '')}</li>`;
    if (notes) notes.innerHTML = (report.notes || []).length ? report.notes.map((note) => `<li>${escapeHtml(note)}</li>`).join('') : `<li>${escapeHtml(u.report_list_no_notes || '')}</li>`;
    const worst = u.report_worst_period || 'Worst period:';
    const rec = u.recommendation_prefix || 'Recommendation:';
    setText('report-summary', `${report.comfort_summary || (u.report_summary_start || '')} ${worst} ${report.worst_period || '—'}.`);
    setText('recommendation-callout', `${rec} ${report.recommendation || '—'}`);
    const miniReport = $('mini-report-copy'); if (miniReport) {
      const comfort = report.comfort_summary || (u.mini_no_comfort || '');
      miniReport.textContent = report.has_session ? uiText(state, 'mini_report_has_session', { rate: report.attendance_rate || 0, comfort }) : (u.mini_report_no_session || '');
    }
  }
  function renderDashboard(state) {
    dashboard.state = state; const u = state.ui || {}; const banner = state.banner || {}; const session = state.session; const latest = state.latest_reading || {}; const report = state.report || { counts: { present: 0, late: 0, absent: 0 }, timeline: [] };
    const bannerCard = $('status-banner'); if (bannerCard) { bannerCard.classList.remove('status-success', 'status-error'); if (banner.level === 'good') bannerCard.classList.add('status-success'); if (banner.level === 'poor' || banner.level === 'missing') bannerCard.classList.add('status-error'); }
    const badge = $('status-banner-badge'); if (badge) { badge.textContent = alertLevelLabel(banner.level || 'good', state); badge.className = `status-badge ${banner.level === 'poor' || banner.level === 'missing' ? 'badge poor' : banner.level === 'watch' ? 'badge watch' : banner.level === 'good' ? 'badge good' : 'badge neutral'}`; }
    setText('status-banner-title', banner.headline || ''); setText('status-banner-detail', banner.detail || '');
    setText('session-title', session ? session.session_name : (state.ui && state.ui.metrics_title_idle)); const sessionPill = $('session-pill'); if (sessionPill) { const status = session ? session.status : 'idle'; sessionPill.textContent = humanStatus(status, state); sessionPill.className = `session-pill ${status}`; }
    if (session) {
      const minWord = state.ui ? state.ui.word_minutes_short : 'min';
      const lateLine = state.ui ? state.ui.session_meta_late_after : 'Late after';
      const modeLabel = session.mode === 'replay' ? (u.mode_replay || session.mode) : session.mode === 'live' ? (u.mode_live || session.mode) : session.mode;
      setText('session-meta', `${session.classroom_label} • ${modeLabel} • ${lateLine} ${session.late_after_minutes} ${minWord}`);
    } else {
      setText('session-meta', state.ui ? state.ui.session_meta_hint_idle : '');
    }
    const netHint = $('qr-network-hint'); const netHintText = $('qr-network-hint-text'); if (netHint && netHintText) { const hint = state.qr_network_hint; if (hint) { netHintText.textContent = hint; netHint.classList.remove('hidden'); } else { netHintText.textContent = ''; netHint.classList.add('hidden'); } }
    setText('env-temp', formatMetric(latest.temperature_c, latest.temperature_c !== null && latest.temperature_c !== undefined ? '°C' : '')); setText('env-humidity', formatMetric(latest.humidity_pct, latest.humidity_pct !== null && latest.humidity_pct !== undefined ? '%' : '')); setText('env-air', formatMetric(latest.air_quality_index));
    const qrImage = $('qr-image'); const copyLinkBtn = $('copy-link-btn');
    if (session && session.status === 'active') {
      if (qrImage) qrImage.src = `${session.qr_image_url}&t=${Date.now()}`;
      setText('checkin-link-box', session.checkin_url || '—');
      setText('session-code', session.session_id);
      setText('qr-refresh', uiText(state, 'qr_refresh_in', { n: session.qr_refresh_in }));
      if (copyLinkBtn) copyLinkBtn.disabled = false;
    } else {
      if (qrImage) qrImage.removeAttribute('src');
      setText('checkin-link-box', u.checkin_link_idle || '');
      setText('session-code', '—');
      setText('qr-refresh', u.qr_refresh_none || '');
      if (copyLinkBtn) copyLinkBtn.disabled = true;
    }
    renderSparkline($('temp-chart'), (report.timeline || []).map((item) => item.temperature_c), { stroke: '#2866f6', fill: 'rgba(40,102,246,0.12)', suffix: '°', decimals: 0, noDataText: u.sparkline_no_data });
    renderSparkline($('air-chart'), (report.timeline || []).map((item) => item.air_quality_index), { stroke: '#d1495b', fill: 'rgba(209,73,91,0.10)', decimals: 0, noDataText: u.sparkline_no_data });
    renderAlerts(state.alerts || [], state); renderRoster(state.roster || [], session, state); renderReportPreview(report, state);
    const endBtn = $('end-session-btn'); const resetBtn = $('reset-session-btn'); const startForm = $('start-session-form'); if (endBtn) endBtn.disabled = !session || session.status !== 'active'; if (resetBtn) resetBtn.disabled = !session; if (startForm) { const startButton = startForm.querySelector('button[type="submit"]'); if (startButton) startButton.disabled = !!session && session.status === 'active'; }
    updateScenarioHelp();
  }
  async function postForm(url, params) {
    const u = (dashboard.state && dashboard.state.ui) || {};
    const response = await fetch(url, { method: 'POST', body: params, headers: { 'X-Requested-With': 'fetch' } });
    const data = await response.json().catch(() => ({ ok: false, message: u.post_unexpected || 'Unexpected response.' }));
    if (!response.ok || !data.ok) throw new Error(data.message || u.post_failed || 'Request failed.');
    return data;
  }
  async function refreshState() { if (dashboard.pendingRefresh) return; dashboard.pendingRefresh = true; const u = (dashboard.state && dashboard.state.ui) || {}; try { const response = await fetch('/api/state', { headers: { Accept: 'application/json' } }); if (!response.ok) throw new Error(u.refresh_failed || 'Could not refresh dashboard state.'); renderDashboard(await response.json()); } catch (error) { console.error(error); } finally { dashboard.pendingRefresh = false; } }
  function handleDashboardForms() {
    const startForm = $('start-session-form'); const modeSelect = $('mode-select'); const scenarioSelect = $('scenario-select'); const copyLinkBtn = $('copy-link-btn');
    if (modeSelect) modeSelect.addEventListener('change', updateScenarioHelp);
    if (scenarioSelect) scenarioSelect.addEventListener('change', () => { updateScenarioHelp(); const state = dashboard.state; const sessionNameInput = startForm ? startForm.querySelector('input[name="session_name"]') : null; if (!state || !sessionNameInput) return; const selected = (state.scenarios || []).find((item) => item.id === scenarioSelect.value); if (!selected) return; const seed = state.ui && state.ui.demo_session_name; if (!sessionNameInput.value || (seed && sessionNameInput.value === seed)) sessionNameInput.value = selected.session_name; });
    if (copyLinkBtn) copyLinkBtn.addEventListener('click', async () => { const text = $('checkin-link-box') ? $('checkin-link-box').textContent : ''; const phrase = dashboard.state && dashboard.state.ui && dashboard.state.ui.checkin_no_active_phrase; if (!text || (phrase && text.includes(phrase))) return; const u = dashboard.state.ui || {}; try { await navigator.clipboard.writeText(text); showToast(u.toast_copy_ok || '', 'success'); } catch (_error) { showToast(u.toast_copy_fail || '', 'error'); } });
    if (startForm) startForm.addEventListener('submit', async (event) => { event.preventDefault(); const formData = new FormData(startForm); if (formData.get('mode') === 'live') formData.set('scenario_id', ''); try { const result = await postForm('/api/session/start', formData); showToast(result.message, 'success'); await refreshState(); } catch (error) { showToast(error.message, 'error'); } });
    const endBtn = $('end-session-btn'); if (endBtn) endBtn.addEventListener('click', async () => { try { const result = await postForm('/api/session/end', new FormData()); showToast(result.message, 'success'); await refreshState(); } catch (error) { showToast(error.message, 'error'); } });
    const resetBtn = $('reset-session-btn'); if (resetBtn) resetBtn.addEventListener('click', async () => { try { const result = await postForm('/api/session/reset', new FormData()); showToast(result.message, 'success'); await refreshState(); } catch (error) { showToast(error.message, 'error'); } });
    const rosterTable = $('roster-table-body'); if (rosterTable) rosterTable.addEventListener('click', async (event) => { const overrideButton = event.target.closest('.override-btn'); const scanButton = event.target.closest('.simulate-scan-btn'); if (!overrideButton && !scanButton) return; if (overrideButton) { const formData = new FormData(); formData.append('student_id', overrideButton.dataset.studentId); formData.append('status', overrideButton.dataset.status); const st = humanStatus(overrideButton.dataset.status, dashboard.state); const noteTpl = (dashboard.state.ui && dashboard.state.ui.override_note) || ''; formData.append('note', noteTpl.replace('{status}', st)); try { const result = await postForm('/api/teacher/override', formData); showToast(result.message, 'success'); await refreshState(); } catch (error) { showToast(error.message, 'error'); } return; } if (scanButton) { const formData = new FormData(); formData.append('student_id', scanButton.dataset.studentId); try { const result = await postForm('/api/simulate-scan', formData); showToast(result.message, 'success'); await refreshState(); } catch (error) { showToast(error.message, 'error'); } } });
  }
  function initDashboard() { if (!dashboard.state) return; renderDashboard(dashboard.state); handleDashboardForms(); dashboard.pollTimer = window.setInterval(refreshState, 2500); }
  function initReportPage() { const report = parseJSONScript('report-data'); const reportUi = parseJSONScript('report-ui') || {}; const noData = reportUi.sparkline_no_data || 'No data yet'; if (!report) return; renderSparkline($('report-temp-chart'), (report.timeline || []).map((item) => item.temperature_c), { stroke: '#2866f6', fill: 'rgba(40,102,246,0.12)', suffix: '°', decimals: 0, padding: 22, noDataText: noData }); renderSparkline($('report-air-chart'), (report.timeline || []).map((item) => item.air_quality_index), { stroke: '#d1495b', fill: 'rgba(209,73,91,0.10)', decimals: 0, padding: 22, noDataText: noData }); }
  document.addEventListener('DOMContentLoaded', () => { if ($('initial-state')) initDashboard(); if ($('report-data')) initReportPage(); });
})();
