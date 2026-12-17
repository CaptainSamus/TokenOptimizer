"""Local Web UI & API for Antigravity Token Optimizer (0 tokens to run)."""

from __future__ import annotations

import argparse
import json
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from analyzer import analyze_transcript, discover_sessions, get_live_agy_usage
from optimizer import optimize_prompt

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Antigravity Token Optimizer (0-Token Local)</title>
<style>
  :root {
    --bg: #0d1117; --card: #161b22; --border: #30363d;
    --text: #e6edf3; --muted: #8b949e; --accent: #58a6ff;
    --green: #3fb950; --yellow: #d29922; --red: #f85149;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    background: var(--bg); color: var(--text); padding: 20px; line-height: 1.5;
  }
  .container { max-width: 1180px; margin: 0 auto; display: grid; gap: 18px; }
  header {
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;
    border-bottom: 1px solid var(--border); padding-bottom: 12px;
  }
  h1 { margin: 0; font-size: 1.35rem; }
  .badge {
    background: #1f3a2a; color: var(--green); border: 1px solid #2ea04366;
    padding: 4px 10px; border-radius: 999px; font-size: 0.8rem; font-weight: 600;
  }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
  @media (max-width: 900px) { .grid-2 { grid-template-columns: 1fr; } }
  .card {
    background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px;
  }
  h2 { margin: 0 0 12px 0; font-size: 1.05rem; color: var(--accent); }
  label { display: block; font-size: 0.85rem; color: var(--muted); margin: 10px 0 4px; }
  textarea, select, input {
    width: 100%; background: #0d1117; color: var(--text); border: 1px solid var(--border);
    border-radius: 6px; padding: 9px 10px; font-family: inherit; font-size: 0.92rem;
  }
  textarea { min-height: 88px; resize: vertical; }
  .row { display: flex; gap: 10px; }
  .row > * { flex: 1; }
  button {
    background: #238636; color: #fff; border: none; border-radius: 6px;
    padding: 9px 14px; font-weight: 600; cursor: pointer; margin-top: 12px;
  }
  button.secondary { background: #21262d; border: 1px solid var(--border); color: var(--text); }
  button:hover { filter: brightness(1.1); }
  pre {
    background: #0d1117; border: 1px solid var(--border); border-radius: 6px;
    padding: 12px; white-space: pre-wrap; font-size: 0.86rem; margin: 8px 0 0;
  }
  .quota-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; }
  .quota-item { background: #0d1117; border: 1px solid var(--border); border-radius: 8px; padding: 10px; }
  .bar-bg { background: #21262d; height: 8px; border-radius: 99px; overflow: hidden; margin: 6px 0; }
  .bar-fill { height: 100%; background: var(--green); }
  .pill {
    display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.78rem;
    border: 1px solid var(--border); margin-right: 6px; margin-top: 4px;
  }
  .sev-high { border-color: var(--red); color: var(--red); }
  .sev-medium { border-color: var(--yellow); color: var(--yellow); }
  .sev-low { border-color: var(--green); color: var(--green); }
  .stat-row { display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 10px; }
  .stat { background: #0d1117; border: 1px solid var(--border); border-radius: 6px; padding: 8px 12px; }
  .stat b { display: block; font-size: 1.05rem; }
  .stat span { font-size: 0.78rem; color: var(--muted); }
  table { width: 100%; border-collapse: collapse; font-size: 0.83rem; margin-top: 8px; }
  th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--border); }
  th { color: var(--muted); }
</style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <h1>Antigravity Token Optimizer &amp; Session Analyzer</h1>
      <div style="font-size:0.85rem;color:var(--muted);">100% local Python — monitoring, compiling, and transcript analysis cost 0 tokens.</div>
    </div>
    <span class="badge">0 Tokens Used by Monitor</span>
  </header>

  <div class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <h2 style="margin:0;">Live Antigravity Quota (via <code>agy usage --json</code>)</h2>
      <button class="secondary" style="margin:0;" onclick="loadUsage()">Refresh Quota</button>
    </div>
    <div id="usageBox" style="margin-top:12px;" class="quota-grid">Loading...</div>
  </div>

  <div class="grid-2">
    <div class="card">
      <h2>1. Intent &rarr; Low-Token Prompt Compiler</h2>
      <label>What do you want to do?</label>
      <textarea id="goalInput" placeholder="e.g. cook a photoreal forest cabin scene in unreal engine 5 and put it in persistent mode"></textarea>
      <div class="row">
        <div>
          <label>Domain</label>
          <select id="domainSelect">
            <option value="auto">Auto-detect</option>
            <option value="ue5">Unreal Engine 5 / 3D</option>
            <option value="coding">Coding / Debugging</option>
            <option value="research">Research / Docs</option>
            <option value="browser">Browser Automation</option>
            <option value="general">General</option>
          </select>
        </div>
        <div>
          <label>Budget Mode</label>
          <select id="budgetSelect">
            <option value="strict_10">Strict 10% (Ultra-Lean)</option>
            <option value="balanced">Balanced</option>
            <option value="deep">Deep / Complex</option>
          </select>
        </div>
      </div>
      <button onclick="compilePrompt()">Compile Low-Token Prompt</button>
      <div id="compileResult" style="margin-top:14px;"></div>
    </div>

    <div class="card">
      <h2>2. Session Transcript Analyzer (<code>transcript.jsonl</code>)</h2>
      <label>Select a recent Antigravity conversation</label>
      <div class="row">
        <select id="sessionSelect"></select>
        <button class="secondary" style="margin:0;flex:0 0 auto;" onclick="analyzeSelected()">Analyze</button>
      </div>
      <div id="analysisResult" style="margin-top:14px;">Select a session to inspect exact token counts &amp; waste hotspots.</div>
    </div>
  </div>
</div>

<script>
async function loadUsage() {
  const box = document.getElementById('usageBox');
  box.innerHTML = 'Checking agy usage...';
  const res = await fetch('/api/usage');
  const payload = await res.json();
  if (!payload.ok) {
    box.innerHTML = `<div style="color:var(--yellow);">${payload.error}</div>`;
    return;
  }
  const groups = payload.data.groups || [];
  let html = '';
  for (const g of groups) {
    for (const b of (g.buckets || [])) {
      const pct = Math.round((b.remaining_fraction || 0) * 100);
      const color = pct > 40 ? 'var(--green)' : (pct > 15 ? 'var(--yellow)' : 'var(--red)');
      html += `
        <div class="quota-item">
          <div style="font-size:0.8rem;color:var(--muted);">${g.name}</div>
          <div style="font-weight:600;">${b.name}: ${pct}% left</div>
          <div class="bar-bg"><div class="bar-fill" style="width:${pct}%;background:${color};"></div></div>
          <div style="font-size:0.78rem;color:var(--muted);">${b.description || ''}</div>
        </div>`;
    }
  }
  box.innerHTML = html || 'No quota buckets returned.';
}

async function compilePrompt() {
  const goal = document.getElementById('goalInput').value.trim();
  if (!goal) return;
  const domain = document.getElementById('domainSelect').value;
  const budget = document.getElementById('budgetSelect').value;
  const res = await fetch('/api/optimize', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({goal, domain, budget})
  });
  const d = await res.json();
  document.getElementById('compileResult').innerHTML = `
    <div>
      <span class="pill">Domain: ${d.detected_domain}</span>
      <span class="pill">Complexity: ${d.complexity}</span>
      <span class="pill">Turns: ${d.estimated_naive_turns} &rarr; <b>${d.estimated_optimized_turns}</b></span>
    </div>
    <div style="margin-top:10px;padding:10px;background:#0d1117;border:1px solid var(--border);border-radius:6px;">
      <div><b>Recommended Model:</b> ${d.recommended_model} (${d.recommended_thinking} thinking)</div>
      <div style="font-size:0.84rem;color:var(--muted);margin-top:4px;">${d.model_reason}</div>
    </div>
    <label>Copy-Ready Optimized Prompt</label>
    <pre id="optPromptText">${escapeHtml(d.optimized_prompt)}</pre>
    <button class="secondary" onclick="navigator.clipboard.writeText(document.getElementById('optPromptText').innerText)">Copy Prompt</button>
  `;
}

async function loadSessions() {
  const res = await fetch('/api/sessions');
  const sessions = await res.json();
  const sel = document.getElementById('sessionSelect');
  sel.innerHTML = sessions.map(s =>
    `<option value="${escapeHtml(s.path)}">${escapeHtml(s.preview)} (${s.size_kb} KB)</option>`
  ).join('');
  if (sessions.length > 0) analyzeSelected();
}

async function analyzeSelected() {
  const path = document.getElementById('sessionSelect').value;
  if (!path) return;
  const box = document.getElementById('analysisResult');
  box.innerHTML = 'Analyzing transcript...';
  const res = await fetch('/api/analyze?path=' + encodeURIComponent(path));
  const d = await res.json();
  if (d.error) { box.innerHTML = d.error; return; }
  const s = d.summary;
  const hotspotsHtml = d.hotspots.map(h => `
    <div style="margin-top:8px;padding:8px;background:#0d1117;border:1px solid var(--border);border-radius:6px;">
      <span class="pill sev-${h.severity}">${h.severity.toUpperCase()}: ${h.kind}</span>
      <div style="font-size:0.86rem;margin-top:4px;">${escapeHtml(h.detail)}</div>
      <div style="font-size:0.82rem;color:var(--muted);margin-top:2px;">Fix: ${escapeHtml(h.recommendation)}</div>
    </div>`).join('');

  const turnsHtml = d.turns.slice(-8).map(t => `
    <tr>
      <td>#${t.step_index}</td>
      <td>${escapeHtml(t.model)}</td>
      <td>${t.input_tokens.toLocaleString()}</td>
      <td>${t.cache_read_tokens.toLocaleString()}</td>
      <td>${t.output_tokens.toLocaleString()}</td>
      <td>${escapeHtml(t.tools_called.join(', ') || '-')}</td>
    </tr>`).join('');

  box.innerHTML = `
    <div class="stat-row">
      <div class="stat"><b>${s.model_turns}</b><span>Model Turns</span></div>
      <div class="stat"><b>${s.total_fresh_input_tokens.toLocaleString()}</b><span>Fresh Input</span></div>
      <div class="stat"><b>${s.total_cache_read_tokens.toLocaleString()}</b><span>Cache Read</span></div>
      <div class="stat"><b>${s.total_output_tokens.toLocaleString()}</b><span>Output + Think</span></div>
      <div class="stat"><b>${s.peak_context_tokens.toLocaleString()}</b><span>Peak Context</span></div>
    </div>
    <div><b>Hotspots &amp; Optimization Tips</b>${hotspotsHtml}</div>
    <div style="margin-top:12px;"><b>Recent Turns (last 8)</b>
      <table>
        <thead><tr><th>Step</th><th>Model</th><th>Fresh In</th><th>Cache</th><th>Out</th><th>Tools</th></tr></thead>
        <tbody>${turnsHtml}</tbody>
      </table>
    </div>`;
}

function escapeHtml(str) {
  return String(str).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

loadUsage();
loadSessions();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, obj: object, status: int = 200) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/":
            raw = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif parsed.path == "/api/usage":
            self._send_json(get_live_agy_usage())
        elif parsed.path == "/api/sessions":
            self._send_json(discover_sessions())
        elif parsed.path == "/api/analyze":
            qs = urllib.parse.parse_qs(parsed.query)
            path = (qs.get("path") or [""])[0]
            try:
                self._send_json(analyze_transcript(path))
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
        else:
            self.send_error(404)

    def do_POST(self) -> None:
        if self.path == "/api/optimize":
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            res = optimize_prompt(
                goal=body.get("goal", ""),
                domain=body.get("domain", "auto"),
                budget=body.get("budget", "strict_10"),
            )
            self._send_json(res.to_dict())
        else:
            self.send_error(404)

    def log_message(self, format: str, *args: object) -> None:
        return  # keep console clean


def main() -> None:
    parser = argparse.ArgumentParser(description="Antigravity Token Optimizer & Analyzer")
    parser.add_argument("--port", type=int, default=8799)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    port = args.port
    server = None
    for offset in range(20):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port + offset), Handler)
            port = port + offset
            break
        except OSError:
            continue
    if server is None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]

    url = f"http://127.0.0.1:{port}"
    print(f"Antigravity Token Optimizer running at {url} (0 tokens used)")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
