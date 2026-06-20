document.addEventListener('DOMContentLoaded', () => {
  const tabs = document.querySelectorAll('.tabs button');
  const content = document.getElementById('content');

  const escapeHtml = (value) => String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');

  const setButtonLoading = (button, loading, label = 'Submit') => {
    button.disabled = loading;
    button.textContent = loading ? 'Assessing...' : label;
  };

  const fetchJson = async (url, options = {}) => {
    const res = await fetch(url, options);
    const text = await res.text();
    let data = {};
    try {
      data = text ? JSON.parse(text) : {};
    } catch {
      data = { error: text || 'Unexpected non-JSON response from server.' };
    }
    if (!res.ok) {
      const failedStage = data.stages
        ? Object.entries(data.stages).find(([, stage]) => stage && stage.status === 'failed')
        : null;
      const stageMessage = failedStage ? `${failedStage[0]} failed: ${failedStage[1].error || 'Unknown error'}` : '';
      throw new Error(data.error || data.message || stageMessage || `Request failed (${res.status})`);
    }
    return data;
  };

  const severityClass = (severity) => `severity ${String(severity || 'info').toLowerCase()}`;

  const renderAssessmentResult = (result, targetId) => {
    const target = document.getElementById(targetId);
    const assessment = result.assessment || {};
    const vulns = assessment.vulnerabilities || [];
    const citations = assessment.citations || [];
    const retrievedChunks = assessment.retrieved_chunks || [];
    const recommendations = assessment.recommendations || [];
    const metadata = result.metadata || {};

    target.innerHTML = `
      <div class="result-header">
        <div>
          <p class="eyebrow">Assessment ${escapeHtml(result.assessment_id)}</p>
          <h3>${escapeHtml(assessment.summary || 'Security assessment completed')}</h3>
        </div>
        <span class="${severityClass(assessment.severity)}">${escapeHtml(assessment.severity || 'INFO')}</span>
      </div>
      ${assessment.fallback_mode ? `<div class="notice">${escapeHtml(assessment.fallback_warning || 'AI provider fallback is active. Findings are structured from retrieved documentation and should be analyst-reviewed.')}</div>` : ''}
      ${metadata.filename ? `<p class="meta">Source: ${escapeHtml(metadata.report_type)} - ${escapeHtml(metadata.filename)}${metadata.truncated ? ' (truncated)' : ''}</p>` : ''}
      <div class="metrics">
        <div><span>CVSS</span><strong>${escapeHtml(assessment.cvss_score ?? '0.0')}</strong></div>
        <div><span>Findings</span><strong>${vulns.length}</strong></div>
        <div><span>Confidence</span><strong>${Math.round((assessment.ai_confidence || 0) * 100)}%</strong></div>
      </div>
      <div class="actions-row">
        <a class="button-link" href="/api/report/${encodeURIComponent(result.assessment_id)}/pdf">Download PDF Report</a>
      </div>
      <h3>Findings</h3>
      <div class="findings">
        ${vulns.length ? vulns.map((vuln) => `
          <article class="finding">
            <div class="finding-title">
              <h4>${escapeHtml(vuln.name || vuln.id || 'Finding')}</h4>
              <span class="${severityClass(vuln.severity)}">${escapeHtml(vuln.severity || 'INFO')}</span>
            </div>
            <p>${escapeHtml(vuln.description || 'No description provided.')}</p>
            <p class="meta">Affected: ${escapeHtml((vuln.affected_components || []).join(', ') || 'N/A')}</p>
            <h5>Remediation</h5>
            <ol>
              ${(vuln.remediation_steps || []).map((step) => {
                const action = typeof step === 'string' ? step : step.action;
                const citation = typeof step === 'string' ? '' : step.citation;
                return `<li>${escapeHtml(action || 'Review finding.')} ${citation ? `<span class="citation">${escapeHtml(citation)}</span>` : ''}</li>`;
              }).join('') || '<li>Review the cited guidance and remediate the affected component.</li>'}
            </ol>
          </article>
        `).join('') : '<p>No explicit vulnerabilities were returned.</p>'}
      </div>
      ${recommendations.length ? `
        <h3>Recommendations</h3>
        <ul class="recommendations">
          ${recommendations.map((item) => `<li><strong>${escapeHtml(item.priority || 'INFO')}:</strong> ${escapeHtml(item.action || item)}</li>`).join('')}
        </ul>
      ` : ''}
      ${retrievedChunks.length ? `
        <h3>Retrieved Raw Chunks</h3>
        <div class="raw-chunks">
          ${retrievedChunks.map((chunk) => `
            <details class="raw-chunk">
              <summary>
                ${escapeHtml(chunk.document || 'Document')} - page ${escapeHtml(chunk.page || 'N/A')}, chunk ${escapeHtml(chunk.chunk || 'N/A')}
                <span>score ${escapeHtml(Number(chunk.relevance_score || 0).toFixed(3))}</span>
              </summary>
              <pre>${escapeHtml(chunk.text || '')}</pre>
            </details>
          `).join('')}
        </div>
      ` : ''}
      <h3>Citations</h3>
      <div class="citations">
        ${citations.length ? citations.map((citation) => `
          <p><strong>${escapeHtml(citation.document || 'Document')}</strong>, page ${escapeHtml(citation.page || 'N/A')}<br><span>${escapeHtml(citation.excerpt || '')}</span></p>
        `).join('') : '<p>No citations returned.</p>'}
      </div>
    `;
  };

  const renderBatchResult = (batch, targetId) => {
    const target = document.getElementById(targetId);
    const assessments = batch.assessments || [];
    target.innerHTML = `
      <div class="result-header">
        <div>
          <p class="eyebrow">Batch ${escapeHtml(batch.batch_id || '')}</p>
          <h3>${escapeHtml(batch.total_submissions || assessments.length)} assessment${(batch.total_submissions || assessments.length) === 1 ? '' : 's'} completed</h3>
        </div>
      </div>
      <div class="metrics">
        <div><span>Critical</span><strong>${escapeHtml(batch.summary?.critical || 0)}</strong></div>
        <div><span>High</span><strong>${escapeHtml(batch.summary?.high || 0)}</strong></div>
        <div><span>Medium</span><strong>${escapeHtml(batch.summary?.medium || 0)}</strong></div>
      </div>
      <div class="batch-assessments">
        ${assessments.map((item, index) => `
          <section class="batch-item">
            <h3>Item ${index + 1}</h3>
            <div id="batch-assessment-${index}"></div>
          </section>
        `).join('')}
      </div>
    `;
    assessments.forEach((item, index) => renderAssessmentResult(item, `batch-assessment-${index}`));
  };

  const renderSearchResult = (data, targetId) => {
    const target = document.getElementById(targetId);
    const results = data.results || [];
    target.innerHTML = `
      <div class="result-header">
        <div>
          <p class="eyebrow">Search query</p>
          <h3>${escapeHtml(data.query || '')}</h3>
        </div>
        <span class="severity info">${escapeHtml(results.length)} results</span>
      </div>
      <div class="search-results">
        ${results.length ? results.map((item) => {
          const metadata = item.metadata || {};
          return `
            <article class="search-card">
              <div class="finding-title">
                <h4>#${escapeHtml(item.rank)} ${escapeHtml(metadata.source || 'Unknown document')}</h4>
                <span class="severity info">${escapeHtml(Number(item.similarity_score || 0).toFixed(3))}</span>
              </div>
              <p class="meta">Page ${escapeHtml(metadata.page || 'N/A')} · Chunk ${escapeHtml(metadata.chunk || 'N/A')} · Doc ID ${escapeHtml(metadata.doc_id || 'N/A')}</p>
              <p>${escapeHtml(item.text || '')}</p>
            </article>
          `;
        }).join('') : '<div class="notice">No matching knowledge-base chunks found.</div>'}
      </div>
    `;
  };

  const renderStatsResult = (data, targetId) => {
    const target = document.getElementById(targetId);
    const stats = data.stats || {};
    const vector = stats.vector_store || {};
    const providers = stats.llm_provider_status || {};
    const sources = vector.sources || [];
    target.innerHTML = `
      <div class="metrics">
        <div><span>Indexed Chunks</span><strong>${escapeHtml(vector.total_documents || 0)}</strong></div>
        <div><span>PDF Sources</span><strong>${escapeHtml(vector.indexed_sources || 0)}</strong></div>
        <div><span>Assessments</span><strong>${escapeHtml(stats.total_assessments || 0)}</strong></div>
      </div>
      <div class="status-grid">
        <div class="status-card">
          <h3>Vector Store</h3>
          <p><strong>Collection:</strong> ${escapeHtml(vector.collection_name || 'N/A')}</p>
          <p><strong>Embedding:</strong> ${escapeHtml(vector.embedding_model || 'N/A')}</p>
        </div>
        <div class="status-card">
          <h3>LLM Providers</h3>
          <p><strong>OpenAI:</strong> ${escapeHtml(providers.openai || 'not_initialized')}</p>
          <p><strong>Anthropic:</strong> ${escapeHtml(providers.anthropic || 'not_initialized')}</p>
        </div>
      </div>
      <h3>Indexed Documents</h3>
      <div class="doc-table">
        ${sources.length ? sources.map((doc) => `
          <div class="doc-row">
            <strong>${escapeHtml(doc.source || doc.doc_id || 'Document')}</strong>
            <span>${escapeHtml(doc.page_count || 0)} pages</span>
            <span>${escapeHtml(doc.chunks || 0)} chunks</span>
          </div>
        `).join('') : '<div class="notice">No indexed sources found.</div>'}
      </div>
    `;
  };

  const renderHistoryResult = (data, targetId) => {
    const target = document.getElementById(targetId);
    const assessments = data.assessments || [];
    if (!assessments.length) {
      target.innerHTML = `
        <div class="notice">
          No assessment history yet. Run one scan from the Assess tab, then come back here.
        </div>
      `;
      return;
    }

    target.innerHTML = `
      <div class="result-header">
        <div>
          <p class="eyebrow">Saved in current server session</p>
          <h3>${escapeHtml(data.count || assessments.length)} assessment${(data.count || assessments.length) === 1 ? '' : 's'}</h3>
        </div>
      </div>
      <div class="history-list">
        ${assessments.map((item, index) => {
          const assessment = item.assessment || {};
          return `
            <article class="history-card">
              <div class="finding-title">
                <h4>${escapeHtml(item.assessment_id || `Assessment ${index + 1}`)}</h4>
                <span class="${severityClass(assessment.severity)}">${escapeHtml(assessment.severity || item.status || 'INFO')}</span>
              </div>
              <p>${escapeHtml(assessment.summary || 'No summary available.')}</p>
              <p class="meta">${escapeHtml(item.timestamp || '')}</p>
              <a class="button-link" href="/api/report/${encodeURIComponent(item.assessment_id)}/pdf">Download PDF Report</a>
            </article>
          `;
        }).join('')}
      </div>
    `;
  };

  const renderDocumentsResult = (data, targetId) => {
    const target = document.getElementById(targetId);
    const docs = data.documents || [];
    const stats = data.stats || {};
    target.innerHTML = `
      <div class="metrics">
        <div><span>Indexed Chunks</span><strong>${escapeHtml(stats.total_documents || 0)}</strong></div>
        <div><span>PDF Sources</span><strong>${escapeHtml(docs.length || stats.indexed_sources || 0)}</strong></div>
        <div><span>Collection</span><strong>${escapeHtml(stats.collection_name || 'N/A')}</strong></div>
      </div>
      <div class="doc-table">
        ${docs.length ? docs.map((doc) => `
          <div class="doc-row">
            <strong>${escapeHtml(doc.source || doc.doc_id || 'Document')}</strong>
            <span>${escapeHtml(doc.page_count || 0)} pages</span>
            <span>${escapeHtml(doc.chunks || 0)} chunks</span>
            <button class="danger-button" data-doc-id="${escapeHtml(doc.doc_id || '')}">Delete</button>
          </div>
        `).join('') : '<div class="notice">No indexed documents found.</div>'}
      </div>
    `;

    target.querySelectorAll('.danger-button').forEach((button) => {
      button.addEventListener('click', async () => {
        const docId = button.dataset.docId;
        if (!docId) return;
        if (!confirm(`Delete all indexed chunks for ${docId}?`)) return;
        try {
          button.disabled = true;
          await fetchJson(`/api/documents/${encodeURIComponent(docId)}`, { method: 'DELETE' });
          const refreshed = await fetchJson('/api/documents');
          renderDocumentsResult(refreshed, targetId);
        } catch (err) {
          target.insertAdjacentHTML('afterbegin', `<div class="error">${escapeHtml(err.message)}</div>`);
        }
      });
    });
  };

  const renderAssess = () => {
    content.innerHTML = `
      <h2>Assess Vulnerability Report</h2>
      <div class="form-grid">
        <label>Upload Nmap, Nessus, OpenVAS, TXT, XML, HTML, CSV, or PDF report
          <input id="report-file" type="file" accept=".txt,.xml,.html,.htm,.csv,.nessus,.nmap,.pdf" />
        </label>
        <label>Additional analyst notes or pasted scan output
          <textarea id="input" rows="9" placeholder="Paste scanner output, configuration, CVE notes, or analyst instructions here..."></textarea>
        </label>
      </div>
      <button id="submit-assess" class="submit">Submit Assessment</button>
      <div id="result" class="result"></div>
    `;
    document.getElementById('submit-assess').addEventListener('click', async (event) => {
      const button = event.currentTarget;
      const userInput = document.getElementById('input').value.trim();
      const file = document.getElementById('report-file').files[0];
      const result = document.getElementById('result');
      if (!userInput && !file) return alert('Paste input or upload a scanner report.');

      const formData = new FormData();
      formData.append('input', userInput);
      if (file) formData.append('report', file);

      try {
        result.innerHTML = '<div class="notice">Retrieving knowledge-base context and generating assessment...</div>';
        setButtonLoading(button, true, 'Submit Assessment');
        const data = await fetchJson('/api/assess', { method: 'POST', body: formData });
        renderAssessmentResult(data, 'result');
      } catch (err) {
        result.innerHTML = `<div class="error">${escapeHtml(err.message)}</div>`;
      } finally {
        setButtonLoading(button, false, 'Submit Assessment');
      }
    });
  };

  const renderBatch = () => {
    content.innerHTML = `
      <h2>Batch Assess</h2>
      <label>Number of items: <input id="batch-count" type="number" min="1" value="1"></label>
      <div id="batch-items"></div>
      <button id="submit-batch" class="submit">Submit Batch</button>
      <div id="batch-result" class="result"></div>
    `;
    const countInput = document.getElementById('batch-count');
    const itemsDiv = document.getElementById('batch-items');
    const renderItems = () => {
      const count = parseInt(countInput.value, 10) || 1;
      itemsDiv.innerHTML = '';
      for (let i = 0; i < count; i += 1) {
        itemsDiv.insertAdjacentHTML('beforeend', `<textarea rows="4" placeholder="Item ${i + 1}"></textarea>`);
      }
    };
    countInput.addEventListener('change', renderItems);
    renderItems();
    document.getElementById('submit-batch').addEventListener('click', async (event) => {
      const submissions = Array.from(itemsDiv.querySelectorAll('textarea'))
        .map((t) => t.value.trim())
        .filter(Boolean)
        .map((input) => ({ input }));
      if (!submissions.length) return alert('Add at least one submission.');
      try {
        setButtonLoading(event.currentTarget, true, 'Submit Batch');
        const data = await fetchJson('/api/batch-assess', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ submissions })
        });
        renderBatchResult(data, 'batch-result');
      } catch (err) {
        document.getElementById('batch-result').innerHTML = `<div class="error">${escapeHtml(err.message)}</div>`;
      } finally {
        setButtonLoading(event.currentTarget, false, 'Submit Batch');
      }
    });
  };

  const renderSearch = () => {
    content.innerHTML = `
      <h2>Search Documents</h2>
      <input id="search-query" placeholder="Enter query" />
      <button id="search-btn" class="submit">Search</button>
      <div id="search-result" class="result"></div>
    `;
    document.getElementById('search-btn').addEventListener('click', async () => {
      const query = document.getElementById('search-query').value.trim();
      if (!query) return alert('Query required.');
      try {
        const data = await fetchJson('/api/search', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ query })
        });
        renderSearchResult(data, 'search-result');
      } catch (err) {
        document.getElementById('search-result').innerHTML = `<div class="error">${escapeHtml(err.message)}</div>`;
      }
    });
  };

  const renderJsonEndpoint = async (title, url, targetId) => {
    content.innerHTML = `<h2>${title}</h2><div id="${targetId}" class="result"></div>`;
    try {
      const data = await fetchJson(url);
      document.getElementById(targetId).innerHTML = `<pre>${escapeHtml(JSON.stringify(data, null, 2))}</pre>`;
    } catch (err) {
      document.getElementById(targetId).innerHTML = `<div class="error">${escapeHtml(err.message)}</div>`;
    }
  };

  const renderManage = () => {
    content.innerHTML = `
      <h2>Manage Knowledge Base</h2>
      <label>Upload PDF to index
        <input id="kb-file" type="file" accept=".pdf" />
      </label>
      <button id="upload-doc" class="submit">Upload PDF</button>
      <button id="list-docs" class="submit secondary">List Docs</button>
      <div id="manage-output" class="result"></div>
    `;
    document.getElementById('upload-doc').addEventListener('click', async () => {
      const file = document.getElementById('kb-file').files[0];
      if (!file) return alert('Choose a PDF first.');
      const formData = new FormData();
      formData.append('document', file);
      try {
        const data = await fetchJson('/api/documents', { method: 'POST', body: formData });
        document.getElementById('manage-output').innerHTML = `
          <div class="notice">
            Uploaded and indexed ${escapeHtml(data.filename || 'document')}. 
            ${escapeHtml(data.chunks_indexed || 0)} chunks added/updated.
          </div>
        `;
        const refreshed = await fetchJson('/api/documents');
        renderDocumentsResult(refreshed, 'manage-output');
      } catch (err) {
        document.getElementById('manage-output').innerHTML = `<div class="error">${escapeHtml(err.message)}</div>`;
      }
    });
    document.getElementById('list-docs').addEventListener('click', async () => {
      const data = await fetchJson('/api/documents');
      renderDocumentsResult(data, 'manage-output');
    });
  };

  const renderTab = (tab) => {
    switch (tab) {
      case 'assess': renderAssess(); break;
      case 'batch': renderBatch(); break;
      case 'search': renderSearch(); break;
      case 'stats':
        content.innerHTML = `<h2>System Stats</h2><div id="stats" class="result"></div>`;
        fetchJson('/api/stats')
          .then((data) => renderStatsResult(data, 'stats'))
          .catch((err) => { document.getElementById('stats').innerHTML = `<div class="error">${escapeHtml(err.message)}</div>`; });
        break;
      case 'history':
        content.innerHTML = `<h2>Assessment History</h2><div id="history" class="result"></div>`;
        fetchJson('/api/history?limit=20')
          .then((data) => renderHistoryResult(data, 'history'))
          .catch((err) => { document.getElementById('history').innerHTML = `<div class="error">${escapeHtml(err.message)}</div>`; });
        break;
      case 'manage': renderManage(); break;
      default: content.innerHTML = '';
    }
  };

  tabs.forEach((btn) => {
    btn.addEventListener('click', () => {
      tabs.forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      renderTab(btn.dataset.tab);
    });
  });

  if (tabs.length) tabs[0].click();
});
