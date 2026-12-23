/* Reusable Local Drive & GitHub PAT (Private & Public) Repository & Dependency Browser Modal.
 * Shared across Project Wizard, Collaborative Boardroom Brainstorming, and Work -> Repositories.
 * Never stores credentials in browser state; reads only through authenticated control-plane endpoints.
 */
(function (global) {
  'use strict';

  function createRepoBrowser(opts) {
    const getHeaders = opts.getHeaders || (() => ({}));
    const el = (id) => document.getElementById(id);
    const modal = el('repo-browser-modal');
    if (!modal) {
      return { open: () => {} };
    }

    const state = {
      tab: 'local', // 'local' | 'github'
      onSelect: null,
      localAllowed: false,
      localCurrentPath: '',
      localParentPath: null,
      localQuickRoots: [],
      localDirs: [],
      localRegistered: [],
      localCurrentMeta: null,
      patStatus: null,
      patRepos: [],
      patQuery: '',
      patVis: 'all',
      inspected: null,
      busy: false,
    };

    async function apiGet(url) {
      const res = await fetch(url, { headers: getHeaders(), credentials: 'same-origin', cache: 'no-store' });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || data.error || `HTTP ${res.status}`);
      return data;
    }

    async function apiPost(url, payload, idemPrefix) {
      const hdrs = Object.assign(
        { 'Content-Type': 'application/json' },
        getHeaders(),
        idemPrefix ? { 'Idempotency-Key': `${idemPrefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}` } : {}
      );
      const res = await fetch(url, {
        method: 'POST',
        headers: hdrs,
        credentials: 'same-origin',
        body: JSON.stringify({ payload: payload || {} }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || data.error || `HTTP ${res.status}`);
      return data.result || data;
    }

    function setStatus(msg, isError) {
      const st = el('rb-status');
      if (!st) return;
      st.textContent = msg || '';
      st.style.color = isError ? '#fda4af' : '#94a3b8';
    }

    function renderInspector() {
      const host = el('rb-inspector');
      if (!host) return;
      const info = state.inspected;
      if (!info) {
        host.innerHTML =
          '<p class="muted" style="margin:0">Click <strong>Inspect</strong> on any local folder or private/public GitHub repository to preview its files, tech stack, and parsed project dependencies.</p>';
        return;
      }
      host.replaceChildren();
      const head = document.createElement('div');
      head.className = 'rb-insp-head';
      const title = document.createElement('strong');
      title.textContent = info.full_name || info.name || info.key;
      const badge = document.createElement('span');
      badge.className = 'desk-badge ' + (info.private ? 'warn' : 'ok');
      badge.textContent = info.source === 'github_pat'
        ? (info.private ? 'GitHub · Private' : 'GitHub · Public')
        : (info.is_git_repo ? `Local Git (${info.git_branch || 'main'})` : 'Local Folder');
      head.append(title, badge);
      host.appendChild(head);

      if (info.description) {
        const desc = document.createElement('p');
        desc.className = 'muted';
        desc.style.margin = '0.25rem 0 0.5rem';
        desc.textContent = info.description;
        host.appendChild(desc);
      }

      const meta = document.createElement('div');
      meta.className = 'rb-tag-row';
      const stack = info.stack && info.stack.length ? info.stack : (info.language ? [info.language] : []);
      stack.forEach((s) => {
        const sp = document.createElement('span');
        sp.className = 'rb-tag';
        sp.textContent = s;
        meta.appendChild(sp);
      });
      (info.manifest_names || []).forEach((m) => {
        const sp = document.createElement('span');
        sp.className = 'rb-tag rb-tag-manifest';
        sp.textContent = m;
        meta.appendChild(sp);
      });
      if (meta.childNodes.length) host.appendChild(meta);

      const deps = info.dependencies || [];
      const depHead = document.createElement('div');
      depHead.className = 'rb-subhead';
      depHead.textContent = `Detected Dependencies (${deps.length})`;
      host.appendChild(depHead);
      if (deps.length) {
        const depWrap = document.createElement('div');
        depWrap.className = 'rb-dep-list';
        deps.slice(0, 35).forEach((d) => {
          const chip = document.createElement('span');
          chip.className = 'rb-dep-chip';
          chip.textContent = `${d.name}${d.spec ? ' ' + d.spec : ''}`;
          chip.title = `${d.ecosystem} (${d.kind || 'runtime'})`;
          depWrap.appendChild(chip);
        });
        if (deps.length > 35) {
          const more = document.createElement('span');
          more.className = 'muted';
          more.textContent = `+${deps.length - 35} more`;
          depWrap.appendChild(more);
        }
        host.appendChild(depWrap);
      } else {
        const none = document.createElement('p');
        none.className = 'muted';
        none.style.margin = '0.2rem 0 0.5rem';
        none.textContent = 'No standard package manifest dependencies detected at root.';
        host.appendChild(none);
      }

      if (info.files && info.files.length) {
        const fHead = document.createElement('div');
        fHead.className = 'rb-subhead';
        fHead.textContent = `Top-Level Files (${info.files.length})`;
        host.appendChild(fHead);
        const fl = document.createElement('div');
        fl.className = 'rb-file-list';
        fl.textContent = info.files.slice(0, 24).join('  ·  ');
        host.appendChild(fl);
      }

      const actRow = document.createElement('div');
      actRow.className = 'row';
      actRow.style.marginTop = '0.7rem';

      const useBtn = document.createElement('button');
      useBtn.type = 'button';
      useBtn.className = 'chip chip-success';
      useBtn.textContent = '✓ Attach to Project / Meeting';
      useBtn.onclick = async () => {
        try {
          useBtn.disabled = true;
          if (info.source === 'local_path' && !info.uploaded_via_browser && state.localAllowed) {
            setStatus('Registering local folder…');
            const reg = await apiPost('/api/v1/local-drive/register', { path: info.path || info.key }, 'rb-reg');
            finishSelect(reg);
          } else {
            finishSelect(info);
          }
        } catch (err) {
          setStatus(err.message, true);
        } finally {
          useBtn.disabled = false;
        }
      };
      actRow.appendChild(useBtn);

      if (info.source === 'github_pat') {
        const pullBtn = document.createElement('button');
        pullBtn.type = 'button';
        pullBtn.className = 'chip active';
        pullBtn.textContent = 'Pull / Clone to Local Drive';
        pullBtn.onclick = async () => {
          try {
            pullBtn.disabled = true;
            setStatus(`Pulling ${info.full_name} via GITHUB_TOKEN…`);
            const pulled = await apiPost(
              '/api/v1/github-pat/pull',
              { repo: info.full_name, branch: info.default_branch },
              'rb-pull'
            );
            setStatus(`Pulled ${pulled.full_name} (${pulled.action}) → ${pulled.local_path}`);
            if (pulled.registered) {
              state.inspected = pulled.registered;
              renderInspector();
            }
          } catch (err) {
            setStatus(err.message, true);
          } finally {
            pullBtn.disabled = false;
          }
        };
        actRow.appendChild(pullBtn);
      }
      host.appendChild(actRow);
    }

    function finishSelect(info) {
      const cb = state.onSelect;
      close();
      if (typeof cb === 'function') cb(info);
    }

    const SKIP_UPLOAD_DIRS = new Set([
      '.git', 'node_modules', '.venv', 'venv', '__pycache__',
      'dist', 'build', 'target', '.next', '.nuxt', '.cache',
    ]);
    const SECRET_NAME_RE = /(secret|credential|password|id_rsa|token|\.pem$|\.key$|\.env$)/i;

    async function handleBrowserFolderFiles(fileList) {
      const filesArr = Array.from(fileList || []);
      if (!filesArr.length) return;
      const firstRel = String(filesArr[0].webkitRelativePath || filesArr[0].name || 'local-project');
      const folderName = firstRel.includes('/') ? firstRel.split('/')[0] : 'local-project';
      setStatus(`Reading folder "${folderName}" (${filesArr.length} files)…`);
      const payloadFiles = [];
      let totalBytes = 0;
      const maxTotal = 2.8 * 1024 * 1024;
      for (const f of filesArr) {
        if (payloadFiles.length >= 140 || totalBytes >= maxTotal) break;
        const rel = String(f.webkitRelativePath || f.name || '').replace(/\\/g, '/');
        const segs = rel.split('/');
        if (segs.some((s) => s.startsWith('.') || SKIP_UPLOAD_DIRS.has(s))) continue;
        if (SECRET_NAME_RE.test(rel)) continue;
        if (f.size <= 0 || f.size > 48000) continue;
        try {
          const text = await f.text();
          if (text.includes('\u0000')) continue;
          totalBytes += f.size;
          payloadFiles.push({ path: rel, content: text });
        } catch (_) {}
      }
      if (!payloadFiles.length) {
        setStatus('No readable UTF-8 text or manifest files (<=48 KB) found in that folder.', true);
        return;
      }
      try {
        setStatus(`Attaching "${folderName}" (${payloadFiles.length} safe text/manifest files)…`);
        const info = await apiPost(
          '/api/v1/local-drive/upload-folder',
          { folder_name: folderName, files: payloadFiles },
          'rb-upload'
        );
        state.inspected = info;
        // Refresh registered folders list
        try {
          const st = await apiGet('/api/v1/local-drive/status');
          state.localRegistered = st.registered || [];
        } catch (_) {}
        setStatus(`Loaded "${info.name}" (${(info.dependencies || []).length} dependencies detected). Click Attach below!`);
        renderInspector();
        renderLocalPane();
      } catch (err) {
        setStatus(err.message, true);
      }
    }

    function createBrowserFolderPickerWidget() {
      const wrap = document.createElement('div');
      wrap.className = 'rb-upload-box';
      const fileInp = document.createElement('input');
      fileInp.type = 'file';
      fileInp.id = 'rb-browser-folder-input';
      fileInp.multiple = true;
      fileInp.setAttribute('webkitdirectory', '');
      fileInp.setAttribute('directory', '');
      fileInp.hidden = true;
      fileInp.onchange = async () => {
        if (fileInp.files && fileInp.files.length) {
          await handleBrowserFolderFiles(fileInp.files);
          fileInp.value = '';
        }
      };
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.id = 'rb-browser-folder-btn';
      btn.className = 'chip chip-success';
      btn.textContent = '📁 Choose Local Folder from Your Computer…';
      btn.onclick = () => fileInp.click();

      const hint = document.createElement('span');
      hint.className = 'muted';
      hint.style.fontSize = '0.76rem';
      hint.textContent = 'Reads safe source & manifest files (skips .git, node_modules, binaries & secrets).';
      wrap.append(fileInp, btn, hint);
      return wrap;
    }

    async function loadLocalStatus() {
      try {
        const st = await apiGet('/api/v1/local-drive/status');
        state.localAllowed = Boolean(st.allowed);
        state.localRegistered = st.registered || [];
        state.localQuickRoots = st.quick_roots || [];
      } catch (_) {
        state.localAllowed = false;
      }
    }

    async function browseLocal(targetPath) {
      setStatus('Loading local folders…');
      await loadLocalStatus();
      if (!state.localAllowed) {
        setStatus('');
        renderLocalPane();
        return;
      }
      try {
        const q = targetPath ? '?path=' + encodeURIComponent(targetPath) : '';
        const data = await apiGet('/api/v1/local-drive/browse' + q);
        state.localAllowed = true;
        state.localCurrentPath = data.path;
        state.localParentPath = data.parent;
        state.localQuickRoots = data.quick_roots || [];
        state.localDirs = data.directories || [];
        state.localCurrentMeta = data;
        setStatus('');
        renderLocalPane();
      } catch (err) {
        setStatus(err.message, true);
        renderLocalPane(err.message);
      }
    }

    function renderLocalPane(errorText) {
      const pane = el('rb-pane-local');
      if (!pane) return;
      pane.replaceChildren();

      // Always show browser folder chooser (essential for hosted web demo AND handy on desktop!)
      pane.appendChild(createBrowserFolderPickerWidget());

      if (!state.localAllowed) {
        const note = document.createElement('p');
        note.className = 'muted';
        note.style.cssText = 'margin:0.35rem 0 0.55rem;font-size:0.78rem';
        note.innerHTML = errorText
          ? `${errorText} Use <strong>Choose Local Folder from Your Computer</strong> above to attach any folder directly from your browser.`
          : 'Hosted mode protects the server filesystem. Use <strong>Choose Local Folder from Your Computer</strong> above to inspect dependencies and attach any project folder from your machine, or pick a previously attached folder below.';
        pane.appendChild(note);

        const regList = document.createElement('div');
        regList.className = 'rb-dir-list';
        if (!(state.localRegistered || []).length) {
          regList.innerHTML = '<p class="muted" style="margin:0.6rem">No local project folders attached yet. Click <strong>Choose Local Folder from Your Computer…</strong> above.</p>';
        } else {
          state.localRegistered.forEach((r) => {
            const row = document.createElement('div');
            row.className = 'rb-dir-row';
            const info = document.createElement('div');
            info.className = 'rb-gh-info';
            info.innerHTML = `<strong>📁 ${r.name}</strong><div class="muted" style="font-size:0.74rem">${(r.stack || []).join(', ') || 'Project folder'} · ${r.dependency_count || 0} deps</div>`;
            const btns = document.createElement('div');
            btns.className = 'rb-dir-actions';
            const selBtn = document.createElement('button');
            selBtn.type = 'button';
            selBtn.className = 'chip chip-success';
            selBtn.textContent = 'Select';
            selBtn.onclick = () => finishSelect(Object.assign({ source: 'local_path', key: r.path }, r));
            btns.appendChild(selBtn);
            row.append(info, btns);
            regList.appendChild(row);
          });
        }
        pane.appendChild(regList);
        return;
      }

      const bar = document.createElement('div');
      bar.className = 'rb-quick-roots';
      (state.localQuickRoots || []).forEach((r) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'chip' + (state.localCurrentPath === r.path ? ' active' : '');
        b.textContent = r.label;
        b.onclick = () => browseLocal(r.path);
        bar.appendChild(b);
      });
      const nativeBtn = document.createElement('button');
      nativeBtn.type = 'button';
      nativeBtn.className = 'chip chip-success';
      nativeBtn.id = 'rb-native-pick-btn';
      nativeBtn.textContent = 'Choose Folder (OS Picker)…';
      nativeBtn.onclick = async () => {
        try {
          nativeBtn.disabled = true;
          setStatus('Opening system folder picker…');
          const picked = await apiPost('/api/v1/local-drive/native-pick', { initial_dir: state.localCurrentPath });
          if (picked.selected) {
            state.inspected = picked;
            setStatus(`Selected ${picked.path}`);
            renderInspector();
            browseLocal(picked.path);
          } else {
            setStatus('Folder picker cancelled.');
          }
        } catch (err) {
          setStatus(err.message, true);
        } finally {
          nativeBtn.disabled = false;
        }
      };
      bar.appendChild(nativeBtn);
      pane.appendChild(bar);

      const pathRow = document.createElement('div');
      pathRow.className = 'rb-path-row';
      const upBtn = document.createElement('button');
      upBtn.type = 'button';
      upBtn.className = 'chip';
      upBtn.textContent = '↑ Up';
      upBtn.disabled = !state.localParentPath;
      upBtn.onclick = () => { if (state.localParentPath) browseLocal(state.localParentPath); };

      const pathInput = document.createElement('input');
      pathInput.type = 'text';
      pathInput.id = 'rb-local-path-input';
      pathInput.value = state.localCurrentPath || '';
      pathInput.placeholder = '/Users/you/Documents/my-project';
      pathInput.onkeydown = (ev) => {
        if (ev.key === 'Enter') {
          ev.preventDefault();
          browseLocal(pathInput.value.trim());
        }
      };

      const goBtn = document.createElement('button');
      goBtn.type = 'button';
      goBtn.className = 'chip';
      goBtn.textContent = 'Open';
      goBtn.onclick = () => browseLocal(pathInput.value.trim());

      const useHereBtn = document.createElement('button');
      useHereBtn.type = 'button';
      useHereBtn.className = 'chip active';
      useHereBtn.textContent = 'Inspect Current Folder';
      useHereBtn.onclick = async () => {
        try {
          setStatus('Inspecting folder & dependencies…');
          state.inspected = await apiGet('/api/v1/local-drive/inspect?path=' + encodeURIComponent(state.localCurrentPath));
          setStatus('');
          renderInspector();
        } catch (err) {
          setStatus(err.message, true);
        }
      };

      pathRow.append(upBtn, pathInput, goBtn, useHereBtn);
      pane.appendChild(pathRow);

      const list = document.createElement('div');
      list.className = 'rb-dir-list';
      if (!(state.localDirs || []).length) {
        list.innerHTML = '<p class="muted" style="margin:0.5rem">No subfolders in this directory. Click <strong>Inspect Current Folder</strong> above to select this folder.</p>';
      } else {
        state.localDirs.forEach((d) => {
          const row = document.createElement('div');
          row.className = 'rb-dir-row';

          const main = document.createElement('button');
          main.type = 'button';
          main.className = 'rb-dir-open';
          const nameSpan = document.createElement('span');
          nameSpan.textContent = (d.is_git_repo ? '📦 ' : '📁 ') + d.name;
          main.appendChild(nameSpan);
          if (d.is_git_repo) {
            const g = document.createElement('span');
            g.className = 'rb-tag rb-tag-git';
            g.textContent = `git:${d.git_branch || 'main'}`;
            main.appendChild(g);
          }
          (d.stack || []).slice(0, 3).forEach((s) => {
            const stTag = document.createElement('span');
            stTag.className = 'rb-tag';
            stTag.textContent = s;
            main.appendChild(stTag);
          });
          main.onclick = () => browseLocal(d.path);

          const btns = document.createElement('div');
          btns.className = 'rb-dir-actions';
          const inspBtn = document.createElement('button');
          inspBtn.type = 'button';
          inspBtn.className = 'chip';
          inspBtn.textContent = 'Inspect';
          inspBtn.onclick = async () => {
            try {
              setStatus(`Inspecting ${d.name}…`);
              state.inspected = await apiGet('/api/v1/local-drive/inspect?path=' + encodeURIComponent(d.path));
              setStatus('');
              renderInspector();
            } catch (err) {
              setStatus(err.message, true);
            }
          };
          const selBtn = document.createElement('button');
          selBtn.type = 'button';
          selBtn.className = 'chip chip-success';
          selBtn.textContent = 'Select';
          selBtn.onclick = async () => {
            try {
              selBtn.disabled = true;
              setStatus(`Registering ${d.name}…`);
              const reg = await apiPost('/api/v1/local-drive/register', { path: d.path }, 'rb-reg');
              finishSelect(reg);
            } catch (err) {
              setStatus(err.message, true);
            } finally {
              selBtn.disabled = false;
            }
          };
          btns.append(inspBtn, selBtn);
          row.append(main, btns);
          list.appendChild(row);
        });
      }
      pane.appendChild(list);
    }

    async function loadGithubPat(refreshList) {
      setStatus('Checking GITHUB_TOKEN in API Manager…');
      try {
        state.patStatus = await apiGet('/api/v1/github-pat/status?probe=true');
        if (state.patStatus.connected && (refreshList || !state.patRepos.length)) {
          setStatus('Loading private & public GitHub repositories…');
          const res = await apiGet(
            '/api/v1/github-pat/repos?visibility=' + encodeURIComponent(state.patVis)
            + '&q=' + encodeURIComponent(state.patQuery)
          );
          state.patRepos = res.repositories || [];
        }
        setStatus('');
      } catch (err) {
        setStatus(err.message, true);
      }
      renderGithubPane();
    }

    function renderGithubPane() {
      const pane = el('rb-pane-github');
      if (!pane) return;
      pane.replaceChildren();
      const st = state.patStatus;
      const banner = document.createElement('div');
      banner.className = 'rb-pat-banner ' + (st && st.connected ? 'is-ok' : 'is-warn');
      if (st && st.connected) {
        const row = document.createElement('div');
        row.style.cssText = 'display:flex;align-items:center;justify-content:space-between;gap:0.5rem;flex-wrap:wrap';
        const txt = document.createElement('div');
        txt.innerHTML = `<strong>✓ GitHub Connected (@${st.login})</strong> · ${st.private_repo_count || 0} private, ${st.public_repo_count || 0} public repos via <code>${st.env_var || 'GITHUB_TOKEN'}</code> (no GitHub App needed).`;
        const discBtn = document.createElement('button');
        discBtn.type = 'button';
        discBtn.className = 'chip';
        discBtn.id = 'rb-gh-disconnect-btn';
        discBtn.textContent = 'Disconnect Token';
        discBtn.onclick = async () => {
          try {
            discBtn.disabled = true;
            setStatus('Removing GITHUB_TOKEN…');
            await fetch('/api/v1/github-pat/connect', {
              method: 'DELETE',
              headers: getHeaders(),
              credentials: 'same-origin',
            });
            state.patRepos = [];
            await loadGithubPat(true);
            setStatus('GitHub token removed.');
          } catch (err) {
            setStatus(err.message, true);
          } finally {
            discBtn.disabled = false;
          }
        };
        row.append(txt, discBtn);
        banner.appendChild(row);
      } else {
        banner.innerHTML =
          `<strong>Connect GitHub Personal Access Token (for Private Repos)</strong><div class="muted" style="margin-top:0.2rem;font-size:0.78rem">Paste a fine-grained GitHub PAT (<em>Contents: Read</em>) or classic <em>repo</em> token to browse &amp; inspect your private repos — saved only to owner-only <code>0600 secrets.env</code>, never stored in the browser. Or inspect any public GitHub URL below with no token!</div>`;
        const tokRow = document.createElement('div');
        tokRow.className = 'rb-path-row';
        tokRow.style.marginTop = '0.45rem';
        const tokInp = document.createElement('input');
        tokInp.type = 'password';
        tokInp.id = 'rb-gh-token-input';
        tokInp.autocomplete = 'off';
        tokInp.placeholder = 'github_pat_... or ghp_...';
        const tokBtn = document.createElement('button');
        tokBtn.type = 'button';
        tokBtn.id = 'rb-gh-connect-btn';
        tokBtn.className = 'chip chip-success';
        tokBtn.textContent = 'Connect Token';
        const doConnect = async () => {
          const val = (tokInp.value || '').trim();
          if (!val) { setStatus('Paste a GitHub Personal Access Token first.', true); return; }
          try {
            tokBtn.disabled = true;
            setStatus('Verifying token with GitHub…');
            const res = await apiPost('/api/v1/github-pat/connect', { token: val });
            tokInp.value = '';
            state.patStatus = res;
            state.patRepos = [];
            await loadGithubPat(true);
            setStatus(res.detail || 'Connected to GitHub!');
          } catch (err) {
            setStatus(err.message, true);
          } finally {
            tokBtn.disabled = false;
          }
        };
        tokBtn.onclick = doConnect;
        tokInp.onkeydown = (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); doConnect(); } };
        tokRow.append(tokInp, tokBtn);
        banner.appendChild(tokRow);
      }
      pane.appendChild(banner);

      // Direct GitHub Repo URL / owner/repo inspector (works for PUBLIC repos with zero token, and PRIVATE repos once connected!)
      const directRow = document.createElement('div');
      directRow.className = 'rb-path-row';
      directRow.style.marginTop = '0.45rem';
      const directIn = document.createElement('input');
      directIn.type = 'text';
      directIn.id = 'rb-gh-direct-input';
      directIn.placeholder = 'Paste GitHub URL or owner/repo (e.g. https://github.com/owner/repo)…';
      const directBtn = document.createElement('button');
      directBtn.type = 'button';
      directBtn.id = 'rb-gh-direct-btn';
      directBtn.className = 'chip active';
      directBtn.textContent = 'Inspect Repo';
      const doDirect = async () => {
        const val = (directIn.value || '').trim();
        if (!val) return;
        try {
          directBtn.disabled = true;
          setStatus(`Inspecting ${val}…`);
          state.inspected = await apiGet('/api/v1/github-pat/inspect?repo=' + encodeURIComponent(val));
          setStatus(`Loaded ${state.inspected.full_name} (${(state.inspected.dependencies || []).length} deps).`);
          renderInspector();
        } catch (err) {
          setStatus(err.message, true);
        } finally {
          directBtn.disabled = false;
        }
      };
      directBtn.onclick = doDirect;
      directIn.onkeydown = (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); doDirect(); } };
      directRow.append(directIn, directBtn);
      pane.appendChild(directRow);

      const controls = document.createElement('div');
      controls.className = 'rb-path-row';
      controls.style.marginTop = '0.35rem';
      const searchIn = document.createElement('input');
      searchIn.type = 'text';
      searchIn.id = 'rb-gh-search';
      searchIn.placeholder = 'Filter your private & public repos by name…';
      searchIn.value = state.patQuery;
      searchIn.oninput = () => { state.patQuery = searchIn.value; };
      searchIn.onkeydown = (ev) => {
        if (ev.key === 'Enter') {
          ev.preventDefault();
          loadGithubPat(true);
        }
      };

      const visSel = document.createElement('select');
      visSel.innerHTML = '<option value="all">All (Private + Public)</option><option value="private">Private Only</option><option value="public">Public Only</option>';
      visSel.value = state.patVis;
      visSel.onchange = () => { state.patVis = visSel.value; loadGithubPat(true); };

      const refBtn = document.createElement('button');
      refBtn.type = 'button';
      refBtn.className = 'chip active';
      refBtn.textContent = 'Refresh Repos';
      refBtn.onclick = () => loadGithubPat(true);

      controls.append(searchIn, visSel, refBtn);
      pane.appendChild(controls);

      const list = document.createElement('div');
      list.className = 'rb-dir-list';
      if (!st || !st.connected) {
        list.innerHTML = '<p class="muted" style="margin:0.6rem">Paste any public GitHub URL above to inspect immediately, or connect a <code>GITHUB_TOKEN</code> above (or in API Manager) to browse your private repositories.</p>';
      } else if (!state.patRepos.length) {
        list.innerHTML = '<p class="muted" style="margin:0.6rem">No matching repositories found.</p>';
      } else {
        state.patRepos.forEach((r) => {
          const row = document.createElement('div');
          row.className = 'rb-dir-row';

          const info = document.createElement('div');
          info.className = 'rb-gh-info';
          const title = document.createElement('div');
          title.innerHTML = `<strong>${r.private ? '🔒 ' : '🌐 '}${r.full_name}</strong>`;
          if (r.language) {
            const lang = document.createElement('span');
            lang.className = 'rb-tag';
            lang.textContent = r.language;
            title.appendChild(lang);
          }
          const br = document.createElement('span');
          br.className = 'rb-tag rb-tag-git';
          br.textContent = r.default_branch || 'main';
          title.appendChild(br);
          info.appendChild(title);
          if (r.description) {
            const d = document.createElement('div');
            d.className = 'muted';
            d.style.fontSize = '0.76rem';
            d.textContent = r.description;
            info.appendChild(d);
          }

          const btns = document.createElement('div');
          btns.className = 'rb-dir-actions';
          const inspBtn = document.createElement('button');
          inspBtn.type = 'button';
          inspBtn.className = 'chip';
          inspBtn.textContent = 'Dependencies';
          inspBtn.onclick = async () => {
            try {
              setStatus(`Inspecting ${r.full_name} files & dependencies…`);
              state.inspected = await apiGet('/api/v1/github-pat/inspect?repo=' + encodeURIComponent(r.full_name));
              setStatus('');
              renderInspector();
            } catch (err) {
              setStatus(err.message, true);
            }
          };
          const selBtn = document.createElement('button');
          selBtn.type = 'button';
          selBtn.className = 'chip chip-success';
          selBtn.textContent = 'Select';
          selBtn.onclick = async () => {
            try {
              selBtn.disabled = true;
              setStatus(`Inspecting ${r.full_name}…`);
              const fullInfo = await apiGet('/api/v1/github-pat/inspect?repo=' + encodeURIComponent(r.full_name));
              finishSelect(fullInfo);
            } catch (err) {
              setStatus(err.message, true);
            } finally {
              selBtn.disabled = false;
            }
          };
          btns.append(inspBtn, selBtn);
          row.append(info, btns);
          list.appendChild(row);
        });
      }
      pane.appendChild(list);
    }

    function switchTab(tab) {
      state.tab = tab;
      modal.querySelectorAll('[data-rb-tab]').forEach((b) => {
        b.classList.toggle('active', b.dataset.rbTab === tab);
      });
      const loc = el('rb-pane-local');
      const gh = el('rb-pane-github');
      if (loc) loc.hidden = tab !== 'local';
      if (gh) gh.hidden = tab !== 'github';
      if (tab === 'local') {
        if (!state.localCurrentPath) browseLocal('');
      } else {
        loadGithubPat(false);
      }
    }

    function close() {
      modal.hidden = true;
    }

    async function open(options) {
      const o = options || {};
      state.onSelect = o.onSelect || null;
      state.inspected = null;
      setStatus('');
      modal.hidden = false;
      renderInspector();
      const startTab = o.initialTab || 'local';
      await loadLocalStatus();
      switchTab(startTab);
    }

    modal.querySelectorAll('[data-rb-tab]').forEach((b) => {
      b.addEventListener('click', () => switchTab(b.dataset.rbTab));
    });
    el('rb-close-btn')?.addEventListener('click', close);
    modal.addEventListener('click', (ev) => {
      if (ev.target === modal) close();
    });

    return { open, close };
  }

  global.createRepoBrowser = createRepoBrowser;
})(window);
