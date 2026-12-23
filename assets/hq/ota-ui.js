/* FS-Corporation CEO Desk — Over-The-Air (OTA) Software Updates UI (ADR-091) */
(function () {
  function esc(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function makeIdemKey(prefix) {
    return (prefix || 'ota') + '-' + Date.now() + '-' + Math.random().toString(36).slice(2, 10);
  }

  function fmtBytes(n) {
    const v = Number(n || 0);
    if (!v) return '—';
    if (v >= 1048576) return (v / 1048576).toFixed(2) + ' MB';
    if (v >= 1024) return (v / 1024).toFixed(1) + ' KB';
    return v + ' B';
  }

  window.createOtaUpdatesUI = function createOtaUpdatesUI(opts) {
    const getHeaders = (opts && opts.getHeaders) || (() => ({}));
    const onOpenPanel = (opts && opts.onOpenPanel) || (() => {});

    let canWrite = false;
    let statusData = null;
    let selectedArtifactId = '';
    let deviceFlow = null; // { device_code, user_code, verification_url, poll_interval_seconds }
    let pollTimer = null;
    let busy = false;
    let autoCheckedOnce = false;

    const pillEl = document.getElementById('ceo-ota-pill');
    const summaryEl = document.getElementById('ota-status-summary');
    const notesEl = document.getElementById('ota-release-notes');
    const artifactSelect = document.getElementById('ota-artifact-select');
    const artifactMetaEl = document.getElementById('ota-artifact-meta');
    const authBoxEl = document.getElementById('ota-auth-box');
    const downloadedBoxEl = document.getElementById('ota-downloaded-box');
    const feedbackEl = document.getElementById('ota-feedback');
    const checkBtn = document.getElementById('ota-check-btn');
    const downloadBtn = document.getElementById('ota-download-btn');
    const applyBtn = document.getElementById('ota-apply-btn');
    const hostedNoticeEl = document.getElementById('ota-hosted-notice');

    function setFeedback(msg, kind) {
      if (!feedbackEl) return;
      feedbackEl.textContent = msg || '';
      feedbackEl.className = 'ota-feedback' + (kind ? ' is-' + kind : '');
    }

    function stopPolling() {
      if (pollTimer) {
        clearInterval(pollTimer);
        pollTimer = null;
      }
    }

    async function apiJson(url, options) {
      const init = Object.assign({ credentials: 'same-origin' }, options || {});
      init.headers = Object.assign({}, getHeaders(), init.headers || {});
      const resp = await fetch(url, init);
      const text = await resp.text();
      let data = {};
      try {
        data = text ? JSON.parse(text) : {};
      } catch (_) {
        data = { detail: text || ('HTTP ' + resp.status) };
      }
      if (!resp.ok) {
        const err = new Error(data.detail || data.error || ('HTTP ' + resp.status));
        err.status = resp.status;
        err.body = data;
        throw err;
      }
      return data;
    }

    function updatePill() {
      if (!pillEl || !statusData) return;
      if (statusData.update_available && statusData.latest_version) {
        pillEl.hidden = false;
        pillEl.textContent = '⬆ Update v' + statusData.latest_version;
        pillEl.title = 'FS-Corporation v' + statusData.latest_version + ' is available (current: v' + statusData.current_version + '). Click to open Software Updates.';
      } else {
        pillEl.hidden = true;
      }
    }

    function renderArtifacts() {
      if (!artifactSelect || !statusData) return;
      const list = Array.isArray(statusData.artifacts) ? statusData.artifacts : [];
      if (!list.length) {
        artifactSelect.innerHTML = '<option value="">Check for updates to load release packages…</option>';
        artifactSelect.disabled = true;
        if (artifactMetaEl) artifactMetaEl.textContent = '';
        return;
      }
      const recId = (statusData.recommended_artifact && statusData.recommended_artifact.id) || list[0].id;
      if (!selectedArtifactId || !list.some(a => a.id === selectedArtifactId)) {
        selectedArtifactId = recId;
      }
      artifactSelect.disabled = false;
      artifactSelect.innerHTML = list.map(a => {
        const suffix = a.id === recId ? ' (Recommended for this OS)' : '';
        const sz = a.size_label || fmtBytes(a.size_bytes);
        return '<option value="' + esc(a.id) + '">' + esc(a.file_name + ' · ' + sz + suffix) + '</option>';
      }).join('');
      artifactSelect.value = selectedArtifactId;
      renderSelectedArtifactMeta();
    }

    function renderSelectedArtifactMeta() {
      if (!artifactMetaEl || !statusData) return;
      const list = Array.isArray(statusData.artifacts) ? statusData.artifacts : [];
      const art = list.find(a => a.id === selectedArtifactId) || statusData.recommended_artifact;
      if (!art) {
        artifactMetaEl.textContent = '';
        return;
      }
      artifactMetaEl.innerHTML =
        '<span>Platform: <strong>' + esc(art.platform || art.platform_key) + '</strong> (' + esc(art.arch || 'standard') + ')</span>' +
        ' · <span>Size: <strong>' + esc(art.size_label || fmtBytes(art.size_bytes)) + '</strong></span>' +
        ' · <span>Manifest SHA-256: <code>' + esc(String(art.sha256 || '').slice(0, 16)) + '…</code></span>';
    }

    function renderAuthBox() {
      if (!authBoxEl || !statusData) return;
      if (!statusData.install_allowed) {
        authBoxEl.hidden = true;
        authBoxEl.innerHTML = '';
        return;
      }
      authBoxEl.hidden = false;
      const auth = statusData.auth || {};
      if (auth.authenticated) {
        const u = auth.user || {};
        const who = u.email || u.username || u.name || 'FS-Tech Vault User';
        authBoxEl.innerHTML =
          '<div class="ota-auth-connected">' +
            '<div>' +
              '<span class="tag tag-approved">FS-Tech Vault Connected</span> ' +
              '<strong>' + esc(who) + '</strong>' +
              (auth.origin ? ' <span class="muted">(' + esc(auth.origin) + ')</span>' : '') +
              '<div class="muted" style="font-size:0.78rem;margin-top:0.2rem">Session stored strictly in local <code>0600</code> ota-auth.json (never exposed to browser storage).</div>' +
            '</div>' +
            '<button type="button" class="chip" id="ota-auth-disconnect-btn"' + (!canWrite ? ' disabled' : '') + '>Disconnect</button>' +
          '</div>';
        const discBtn = document.getElementById('ota-auth-disconnect-btn');
        if (discBtn) {
          discBtn.addEventListener('click', handleDisconnectAuth);
        }
        return;
      }

      let deviceHtml = '';
      if (deviceFlow) {
        deviceHtml =
          '<div class="ota-device-card">' +
            '<div class="ota-device-code-row">' +
              '<span>Pairing code:</span>' +
              '<code class="ota-user-code" id="ota-device-user-code">' + esc(deviceFlow.user_code) + '</code>' +
              '<a class="chip active" href="' + esc(deviceFlow.verification_url) + '" target="_blank" rel="noreferrer">Open FS-Tech.io to Approve ↗</a>' +
              '<button type="button" class="chip" id="ota-device-poll-btn">Check Approval Now</button>' +
            '</div>' +
            '<p class="muted" style="margin:0.35rem 0 0;font-size:0.78rem">Approve this workstation on fs-tech.io — polling automatically every ' + esc(deviceFlow.poll_interval_seconds || 2) + 's…</p>' +
          '</div>';
      }

      authBoxEl.innerHTML =
        '<div class="ota-auth-unconnected">' +
          '<div class="row" style="justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap">' +
            '<div>' +
              '<strong>FS-Tech Downloads Vault Authentication</strong>' +
              '<div class="muted" style="font-size:0.78rem">Checking for updates is public. Connect your FS-Tech account to download SHA-256 verified release installers.</div>' +
            '</div>' +
            '<button type="button" class="chip active" id="ota-device-start-btn"' + (!canWrite || busy ? ' disabled' : '') + '>Connect via Browser Code</button>' +
          '</div>' +
          deviceHtml +
          '<details class="ota-login-details" style="margin-top:0.55rem">' +
            '<summary class="muted" style="cursor:pointer;font-size:0.8rem">Or sign in directly with FS-Tech.io credentials</summary>' +
            '<form id="ota-direct-login-form" class="row" style="gap:0.45rem;margin-top:0.45rem;flex-wrap:wrap">' +
              '<input id="ota-login-identifier" type="text" placeholder="Email or username" required style="flex:1;min-width:11rem"/>' +
              '<input id="ota-login-password" type="password" placeholder="Password" required style="flex:1;min-width:10rem"/>' +
              '<button type="submit" class="chip active" id="ota-login-submit-btn"' + (!canWrite || busy ? ' disabled' : '') + '>Sign in</button>' +
            '</form>' +
          '</details>' +
        '</div>';

      const startBtn = document.getElementById('ota-device-start-btn');
      if (startBtn) startBtn.addEventListener('click', handleStartDeviceAuth);
      const pollBtn = document.getElementById('ota-device-poll-btn');
      if (pollBtn) pollBtn.addEventListener('click', () => handlePollDeviceAuth(true));
      const loginForm = document.getElementById('ota-direct-login-form');
      if (loginForm) loginForm.addEventListener('submit', handleDirectLogin);
    }

    function renderDownloadedBox() {
      if (!downloadedBoxEl || !statusData) return;
      const dl = statusData.downloaded;
      if (!dl) {
        downloadedBoxEl.hidden = true;
        downloadedBoxEl.innerHTML = '';
        return;
      }
      downloadedBoxEl.hidden = false;
      downloadedBoxEl.innerHTML =
        '<div class="ota-verified-card">' +
          '<div class="row" style="justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap">' +
            '<div>' +
              '<span class="tag tag-approved">✓ SHA-256 Verified</span> ' +
              '<strong>' + esc(dl.file_name) + '</strong> ' +
              '<span class="muted">(v' + esc(dl.version) + ' · ' + esc(fmtBytes(dl.size_bytes)) + ')</span>' +
            '</div>' +
            '<span class="muted" style="font-size:0.76rem">Verified ' + esc(dl.verified_at || '') + '</span>' +
          '</div>' +
          '<div class="muted" style="font-size:0.76rem;margin-top:0.35rem;word-break:break-all">' +
            'SHA-256: <code>' + esc(dl.sha256) + '</code>' +
          '</div>' +
          (statusData.last_backup_path
            ? '<div class="muted" style="font-size:0.76rem;margin-top:0.2rem">Last pre-update DB backup: <code>' + esc(statusData.last_backup_path) + '</code></div>'
            : '') +
        '</div>';
    }

    function render() {
      if (!statusData) return;
      updatePill();
      const s = statusData;
      if (summaryEl) {
        let badge = '<span class="tag">Not checked yet</span>';
        if (s.update_available) {
          badge = '<span class="tag tag-proposal">Update Available: v' + esc(s.latest_version) + '</span>';
        } else if (s.up_to_date) {
          badge = '<span class="tag tag-approved">Up to Date ✓</span>';
        }
        summaryEl.innerHTML =
          '<div class="ota-summary-grid">' +
            '<div class="ota-stat"><span class="muted">Installed version</span><strong>v' + esc(s.current_version) + '</strong></div>' +
            '<div class="ota-stat"><span class="muted">Latest (' + esc(s.channel || 'beta') + ')</span><strong>' + (s.latest_version ? 'v' + esc(s.latest_version) : '—') + '</strong></div>' +
            '<div class="ota-stat"><span class="muted">Status</span><div>' + badge + '</div></div>' +
            '<div class="ota-stat"><span class="muted">Host platform</span><strong>' + esc((s.host_platform && s.host_platform.label) || 'Unknown') + '</strong></div>' +
          '</div>' +
          '<div class="muted" style="font-size:0.78rem;margin-top:0.45rem">' +
            'Manifest: <code>' + esc(s.manifest_url || '') + '</code>' +
            (s.last_checked_at ? ' · Last checked: ' + esc(s.last_checked_at) : '') +
            (s.last_applied_version ? ' · Last installed: v' + esc(s.last_applied_version) : '') +
          '</div>';
      }

      if (notesEl) {
        if (s.release_notes) {
          notesEl.hidden = false;
          notesEl.innerHTML = '<strong>Release notes (v' + esc(s.latest_version || s.current_version) + ')</strong><p>' + esc(s.release_notes) + '</p>';
        } else {
          notesEl.hidden = true;
          notesEl.innerHTML = '';
        }
      }

      if (hostedNoticeEl) {
        if (!s.install_allowed) {
          hostedNoticeEl.hidden = false;
          hostedNoticeEl.innerHTML =
            '<strong>Hosted Container Deployment (Read-Only OTA Check)</strong> — Live server deployments update via the ' +
            '<a href="' + esc(s.release_url || 'https://fs-tech.io/account?tab=downloads') + '" target="_blank" rel="noreferrer">FS-Tech Downloads Vault</a> / Docker Deploy Kit. ' +
            'In-app download &amp; install are enabled automatically on native macOS and Windows desktop builds.';
        } else {
          hostedNoticeEl.hidden = true;
          hostedNoticeEl.innerHTML = '';
        }
      }

      renderArtifacts();
      renderAuthBox();
      renderDownloadedBox();

      const hasArtifacts = Array.isArray(s.artifacts) && s.artifacts.length > 0;
      const hasDownloaded = Boolean(s.downloaded && s.downloaded.path);
      if (checkBtn) checkBtn.disabled = busy;
      if (downloadBtn) {
        downloadBtn.hidden = !s.install_allowed;
        downloadBtn.disabled = busy || !canWrite || !s.install_allowed || !hasArtifacts;
      }
      if (applyBtn) {
        applyBtn.hidden = !s.install_allowed;
        applyBtn.disabled = busy || !canWrite || !s.install_allowed || !hasDownloaded;
      }
    }

    async function refresh(autoCheckIfStale) {
      try {
        statusData = await apiJson('/api/v1/ota/status');
        render();
        if (autoCheckIfStale && !autoCheckedOnce && statusData.enabled && statusData.auto_check && !statusData.last_checked_at) {
          autoCheckedOnce = true;
          // Silent background check — never disrupts page load on offline machines
          apiJson('/api/v1/ota/check', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ payload: {} }),
          }).then(updated => {
            statusData = updated;
            render();
          }).catch(() => {});
        }
      } catch (_) {
        // Ignore when unauthenticated
      }
    }

    async function handleCheck() {
      if (busy) return;
      busy = true;
      render();
      setFeedback('Checking signed-checksum OTA manifest…', 'info');
      try {
        statusData = await apiJson('/api/v1/ota/check', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ payload: {} }),
        });
        if (statusData.update_available) {
          setFeedback('Update v' + statusData.latest_version + ' is available!', 'ok');
        } else {
          setFeedback('You are running the latest version (v' + statusData.current_version + ').', 'ok');
        }
      } catch (err) {
        setFeedback('Update check failed: ' + err.message, 'error');
      } finally {
        busy = false;
        render();
      }
    }

    async function handleStartDeviceAuth() {
      if (busy || !canWrite) return;
      busy = true;
      render();
      setFeedback('Requesting FS-Tech browser pairing code…', 'info');
      try {
        deviceFlow = await apiJson('/api/v1/ota/auth/device/start', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ payload: {} }),
        });
        setFeedback('Open fs-tech.io and approve code ' + deviceFlow.user_code + '.', 'info');
        stopPolling();
        const intervalMs = Math.max(1500, Number(deviceFlow.poll_interval_seconds || 2) * 1000);
        pollTimer = setInterval(() => { handlePollDeviceAuth(false); }, intervalMs);
      } catch (err) {
        setFeedback('Could not start device pairing: ' + err.message, 'error');
      } finally {
        busy = false;
        render();
      }
    }

    async function handlePollDeviceAuth(manual) {
      if (!deviceFlow || !deviceFlow.device_code) return;
      try {
        const res = await apiJson('/api/v1/ota/auth/device/poll', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ payload: { device_code: deviceFlow.device_code } }),
        });
        if (res.status === 'approved' && res.authenticated) {
          stopPolling();
          deviceFlow = null;
          setFeedback('FS-Tech Vault connected! Ready to download verified releases.', 'ok');
          await refresh(false);
        } else if (res.status === 'expired' || res.status === 'invalid') {
          stopPolling();
          deviceFlow = null;
          setFeedback('Pairing code ' + res.status + '. Click Connect via Browser Code to try again.', 'error');
          render();
        } else if (manual) {
          setFeedback('Still waiting for approval on fs-tech.io…', 'info');
        }
      } catch (err) {
        if (manual) setFeedback('Poll failed: ' + err.message, 'error');
      }
    }

    async function handleDirectLogin(e) {
      e.preventDefault();
      if (busy || !canWrite) return;
      const ident = (document.getElementById('ota-login-identifier') || {}).value || '';
      const pw = (document.getElementById('ota-login-password') || {}).value || '';
      if (!ident.trim() || !pw) return;
      busy = true;
      render();
      setFeedback('Signing in to FS-Tech Downloads Vault…', 'info');
      try {
        await apiJson('/api/v1/ota/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ payload: { identifier: ident.trim(), password: pw } }),
        });
        stopPolling();
        deviceFlow = null;
        setFeedback('FS-Tech Vault connected! Ready to download verified releases.', 'ok');
        await refresh(false);
      } catch (err) {
        setFeedback('Vault sign-in failed: ' + err.message, 'error');
      } finally {
        busy = false;
        render();
      }
    }

    async function handleDisconnectAuth() {
      if (!canWrite) return;
      stopPolling();
      deviceFlow = null;
      try {
        await apiJson('/api/v1/ota/auth', { method: 'DELETE' });
        setFeedback('Disconnected FS-Tech Downloads Vault session.', 'info');
        await refresh(false);
      } catch (err) {
        setFeedback('Disconnect failed: ' + err.message, 'error');
      }
    }

    async function handleDownload() {
      if (busy || !canWrite) return;
      busy = true;
      render();
      setFeedback('Downloading release package and verifying SHA-256 checksum…', 'info');
      try {
        const raw = await apiJson('/api/v1/ota/download', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Idempotency-Key': makeIdemKey('ota-dl'),
          },
          body: JSON.stringify({
            payload: { artifact_id: selectedArtifactId || undefined },
          }),
        });
        const dl = raw.result || raw;
        setFeedback(
          '✓ Verified ' + dl.file_name + ' (SHA-256 ' + String(dl.sha256 || '').slice(0, 16) + '…). Ready to back up DB & install.',
          'ok'
        );
        await refresh(false);
      } catch (err) {
        setFeedback('Download failed: ' + err.message, 'error');
        await refresh(false);
      } finally {
        busy = false;
        render();
      }
    }

    async function handleApply() {
      if (busy || !canWrite) return;
      busy = true;
      render();
      setFeedback('Re-verifying SHA-256 on disk, backing up company.db, and launching installer…', 'info');
      try {
        const raw = await apiJson('/api/v1/ota/apply', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Idempotency-Key': makeIdemKey('ota-apply'),
          },
          body: JSON.stringify({
            payload: { artifact_id: selectedArtifactId || undefined },
          }),
        });
        const res = raw.result || raw;
        setFeedback(
          '✓ Backup saved & installer launched: ' + (res.instructions || 'Complete installation and relaunch FS-Corporation.'),
          'ok'
        );
        await refresh(false);
      } catch (err) {
        setFeedback('Install failed: ' + err.message, 'error');
      } finally {
        busy = false;
        render();
      }
    }

    if (pillEl) {
      pillEl.addEventListener('click', () => {
        onOpenPanel();
      });
    }
    if (checkBtn) checkBtn.addEventListener('click', handleCheck);
    if (downloadBtn) downloadBtn.addEventListener('click', handleDownload);
    if (applyBtn) applyBtn.addEventListener('click', handleApply);
    if (artifactSelect) {
      artifactSelect.addEventListener('change', () => {
        selectedArtifactId = artifactSelect.value;
        renderSelectedArtifactMeta();
      });
    }

    return {
      refresh,
      check: handleCheck,
      setWrite(allowed) {
        canWrite = Boolean(allowed);
        render();
      },
      getStatus() {
        return statusData;
      },
    };
  };
})();
