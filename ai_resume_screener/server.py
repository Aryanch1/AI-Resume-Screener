"""REST API and web dashboard on the standard library http.server.

Endpoints
  GET  /                dashboard (single page, no external assets)
  GET  /api/health      {"status": "ok", ...}
  GET  /api/demo        demo job description + fictional demo resumes
  GET  /api/rankings    demo ranking, or stored screenings with ?source=store
  POST /api/score       {"resume_text", "jd_text", "candidate_id"?, "rubric"?}
  POST /api/rank        {"jd_text", "resumes": [{"candidate_id", "text"}], "rubric"?}
  POST /api/export      {"jd_text", "resumes": [...], "format": "csv"|"json"}
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import __version__
from .demo_data import DEMO_JOB_DESCRIPTION, DEMO_RESUMES
from .exporter import reports_to_csv, reports_to_json
from .rubric import Rubric
from .scorer import rank_resumes, score_resume
from .store import ScreeningStore

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI Resume Screener</title>
<style>
  :root { color-scheme: light; }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
         background: #f4f6fb; color: #16213a; }
  header { background: linear-gradient(120deg, #1d2f6f, #3556c9); color: #fff;
           padding: 28px 24px; }
  header h1 { margin: 0 0 6px; font-size: 28px; letter-spacing: .2px; }
  header p { margin: 0; opacity: .88; max-width: 760px; line-height: 1.45; }
  main { max-width: 1080px; margin: 0 auto; padding: 24px; display: grid;
         grid-template-columns: 1fr 1fr; gap: 18px; }
  @media (max-width: 760px) { main { grid-template-columns: 1fr; } }
  .card { background: #fff; border-radius: 16px; padding: 18px;
          box-shadow: 0 4px 18px rgba(22,33,58,.08); }
  .card h2 { margin: 0 0 10px; font-size: 16px; }
  textarea { width: 100%; min-height: 220px; border: 1px solid #d5dbe9;
             border-radius: 10px; padding: 10px; font: inherit; resize: vertical; }
  button { background: #3556c9; color: #fff; border: 0; border-radius: 999px;
           padding: 11px 22px; font: inherit; font-weight: 600; cursor: pointer; }
  button.secondary { background: #e7ecf9; color: #1d2f6f; }
  .actions { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 12px; }
  #results { grid-column: 1 / -1; }
  .score { font-size: 40px; font-weight: 800; }
  .verdict { font-weight: 700; text-transform: capitalize; }
  .bar { height: 10px; background: #e7ecf9; border-radius: 999px; overflow: hidden; }
  .bar > div { height: 100%; background: linear-gradient(90deg, #3556c9, #6f8fe8); }
  .chip { display: inline-block; padding: 3px 10px; border-radius: 999px;
          margin: 2px 4px 2px 0; font-size: 13px; }
  .chip.ok { background: #e2f4e6; color: #166534; }
  .chip.miss { background: #fde8e8; color: #991b1b; }
  table { width: 100%; border-collapse: collapse; }
  td, th { text-align: left; padding: 7px 6px; border-bottom: 1px solid #edf0f7; }
  .note { color: #55617a; font-size: 13px; line-height: 1.5; }
</style>
</head>
<body>
<header>
  <h1>AI Resume Screener</h1>
  <p>Paste a job description and a resume. Get a weighted, explainable match
     score with matched and missing skills, evidence lines, and an honest
     gap report. No demographic fields are read or used.</p>
</header>
<main>
  <section class="card">
    <h2>Job description</h2>
    <textarea id="jd" placeholder="Paste the job description here"></textarea>
  </section>
  <section class="card">
    <h2>Resume</h2>
    <textarea id="resume" placeholder="Paste the resume text here"></textarea>
    <div class="actions">
      <button id="scoreBtn">Score match</button>
      <button id="demoBtn" class="secondary">Load demo</button>
      <button id="rankBtn" class="secondary">Rank demo candidates</button>
    </div>
  </section>
  <section class="card" id="results">
    <h2>Result</h2>
    <div id="output"><p class="note">Nothing scored yet. Load the demo to see
      fictional candidates ranked against a sample AI Engineer role.</p></div>
  </section>
</main>
<script>
const jd = document.getElementById('jd');
const resume = document.getElementById('resume');
const output = document.getElementById('output');
const esc = s => String(s).replace(/[&<>"']/g, c =>
  ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function chips(list, cls) {
  return list.length ? list.map(s => `<span class="chip ${cls}">${esc(s)}</span>`).join('')
                     : '<span class="note">none</span>';
}
function renderReport(r) {
  const rows = r.components.map(c =>
    `<tr><td>${esc(c.name.replaceAll('_',' '))}</td>
         <td>${c.earned} / ${c.possible}</td><td>${esc(c.detail)}</td></tr>`).join('');
  output.innerHTML = `
    <div class="score">${r.total_score}<span style="font-size:18px"> / 100</span></div>
    <div class="verdict">${esc(r.verdict)}</div>
    <div class="bar" style="margin:12px 0"><div style="width:${r.total_score}%"></div></div>
    <table><tr><th>Component</th><th>Points</th><th>Why</th></tr>${rows}</table>
    <h3>Matched skills</h3>${chips(r.matched_skills, 'ok')}
    <h3>Missing skills</h3>${chips(r.missing_skills, 'miss')}
    <h3>Gaps</h3><p class="note">${r.gaps.length ? r.gaps.map(esc).join('<br>') : 'No gaps found.'}</p>`;
}
document.getElementById('scoreBtn').onclick = async () => {
  const res = await fetch('/api/score', {method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({jd_text: jd.value, resume_text: resume.value})});
  const data = await res.json();
  if (!res.ok) { output.innerHTML = `<p class="note">${esc(data.error || 'Request failed')}</p>`; return; }
  renderReport(data);
};
document.getElementById('demoBtn').onclick = async () => {
  const data = await (await fetch('/api/demo')).json();
  jd.value = data.jd_text;
  resume.value = data.resumes[0].text;
};
document.getElementById('rankBtn').onclick = async () => {
  const data = await (await fetch('/api/rankings')).json();
  const rows = data.ranking.map((r, i) =>
    `<tr><td>${i + 1}</td><td>${esc(r.candidate_id)}</td><td>${r.total_score}</td>
         <td>${esc(r.verdict)}</td><td>${esc(r.missing_skills.join(', ') || 'none')}</td></tr>`).join('');
  output.innerHTML = `<table><tr><th>#</th><th>Candidate (fictional demo)</th>
    <th>Score</th><th>Verdict</th><th>Missing skills</th></tr>${rows}</table>`;
};
</script>
</body>
</html>
"""


def make_handler(store: ScreeningStore | None = None):
    class Handler(BaseHTTPRequestHandler):
        server_version = f"AIResumeScreener/{__version__}"

        def log_message(self, format, *args):  # keep test output clean
            pass

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, payload) -> None:
            self._send(status, json.dumps(payload).encode(), "application/json")

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            data = json.loads(raw.decode("utf-8") or "{}")
            if not isinstance(data, dict):
                raise ValueError("JSON body must be an object")
            return data

        @staticmethod
        def _resumes_from(data: dict) -> list[tuple[str, str]]:
            resumes = data.get("resumes")
            if not isinstance(resumes, list) or not resumes:
                raise ValueError("resumes must be a non-empty list")
            pairs = []
            for index, item in enumerate(resumes, start=1):
                if not isinstance(item, dict) or not str(item.get("text", "")).strip():
                    raise ValueError("each resume needs non-empty text")
                pairs.append((str(item.get("candidate_id") or f"candidate-{index}"), str(item["text"])))
            return pairs

        def do_GET(self) -> None:  # noqa: N802 - http.server API
            parsed = urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            try:
                if path == "/":
                    self._send(200, DASHBOARD_HTML.encode(), "text/html; charset=utf-8")
                elif path == "/api/health":
                    self._json(200, {"status": "ok", "service": "ai-resume-screener",
                                     "version": __version__})
                elif path == "/api/demo":
                    self._json(200, {
                        "jd_text": DEMO_JOB_DESCRIPTION,
                        "resumes": [{"candidate_id": cid, "text": text} for cid, text in DEMO_RESUMES],
                        "note": "All demo candidates are fictional.",
                    })
                elif path == "/api/rankings":
                    source = parse_qs(parsed.query).get("source", ["demo"])[0]
                    if source == "store":
                        if store is None:
                            self._json(400, {"error": "no screening store configured"})
                            return
                        self._json(200, {"screenings": store.list_recent()})
                    else:
                        ranking = rank_resumes(DEMO_RESUMES, DEMO_JOB_DESCRIPTION)
                        self._json(200, {"ranking": [r.to_dict() for r in ranking]})
                else:
                    self._json(404, {"error": f"not found: {path}"})
            except Exception as exc:  # pragma: no cover - defensive
                self._json(500, {"error": str(exc)})

        def do_POST(self) -> None:  # noqa: N802 - http.server API
            path = urlparse(self.path).path.rstrip("/") or "/"
            try:
                data = self._read_json()
                jd_text = str(data.get("jd_text", "")).strip()
                if not jd_text:
                    raise ValueError("jd_text is required")
                rubric = Rubric.from_dict(data.get("rubric"))
                if path == "/api/score":
                    resume_text = str(data.get("resume_text", "")).strip()
                    if not resume_text:
                        raise ValueError("resume_text is required")
                    report = score_resume(
                        resume_text, jd_text, rubric,
                        candidate_id=str(data.get("candidate_id") or "candidate"),
                    )
                    if store is not None:
                        store.save(report)
                    self._json(200, report.to_dict())
                elif path == "/api/rank":
                    ranking = rank_resumes(self._resumes_from(data), jd_text, rubric)
                    if store is not None:
                        store.save_many(ranking)
                    self._json(200, {"ranking": [r.to_dict() for r in ranking]})
                elif path == "/api/export":
                    ranking = rank_resumes(self._resumes_from(data), jd_text, rubric)
                    fmt = str(data.get("format", "json")).lower()
                    if fmt == "csv":
                        self._send(200, reports_to_csv(ranking).encode(), "text/csv; charset=utf-8")
                    elif fmt == "json":
                        self._send(200, reports_to_json(ranking).encode(), "application/json")
                    else:
                        raise ValueError("format must be csv or json")
                else:
                    self._json(404, {"error": f"not found: {path}"})
            except (ValueError, json.JSONDecodeError) as exc:
                self._json(400, {"error": str(exc)})
            except Exception as exc:  # pragma: no cover - defensive
                self._json(500, {"error": str(exc)})

    return Handler


def serve(host: str = "127.0.0.1", port: int = 8000, db_path: str | None = None) -> None:
    store = ScreeningStore(db_path) if db_path else None
    server = ThreadingHTTPServer((host, port), make_handler(store))
    print(f"AI Resume Screener dashboard at http://{host}:{port} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if store is not None:
            store.close()
