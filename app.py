from flask import Flask, jsonify, render_template_string
from scraper import get_all_news
from flask_socketio import SocketIO

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='gevent')

HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>US30 Intelligence</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.7.2/socket.io.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  
  :root {
    --bg: #0a0a0a;
    --bg-2: #111111;
    --bg-3: #1a1a1a;
    --bg-4: #222222;
    --border: #2a2a2a;
    --border-2: #333333;
    --text: #e8e8e8;
    --text-2: #888888;
    --text-3: #555555;
    --green: #22c55e;
    --green-bg: #0d2818;
    --green-border: #1a4a2a;
    --red: #ef4444;
    --red-bg: #280d0d;
    --red-border: #4a1a1a;
    --yellow: #eab308;
    --yellow-bg: #261f00;
    --yellow-border: #3d3000;
    --blue: #3b82f6;
    --blue-dim: #1e3a5f;
  }

  body {
    font-family: 'Inter', system-ui, sans-serif;
    background: var(--bg);
    color: var(--text);
    height: 100vh;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    font-size: 13px;
  }

  /* Header */
  .header {
    padding: 0 1.5rem;
    height: 44px;
    background: var(--bg-2);
    border-bottom: 1px solid var(--border);
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-shrink: 0;
  }
  .header-left { display: flex; align-items: center; gap: 12px; }
  .logo { font-family: 'JetBrains Mono', monospace; font-size: 13px; font-weight: 500; color: var(--text); letter-spacing: 0.05em; }
  .logo span { color: var(--green); }
  .live-indicator { display: flex; align-items: center; gap: 5px; }
  .live-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--green); box-shadow: 0 0 6px var(--green); animation: blink 2s infinite; }
  @keyframes blink { 0%,100%{opacity:1} 50%{opacity:0.3} }
  .live-text { font-size: 10px; color: var(--green); font-family: 'JetBrains Mono', monospace; letter-spacing: 0.08em; }
  .header-right { display: flex; align-items: center; gap: 16px; }
  .updated { font-size: 10px; color: var(--text-3); font-family: 'JetBrains Mono', monospace; }

  /* Market Summary */
  .summary { padding: 10px 1.5rem; border-bottom: 1px solid var(--border); flex-shrink: 0; display: none; }
  .summary.visible { display: block; }
  .summary-card { border-radius: 8px; padding: 10px 14px; display: grid; grid-template-columns: 140px 1fr 280px; gap: 16px; align-items: center; }
  .summary-card.BULLISH { background: var(--green-bg); border: 1px solid var(--green-border); }
  .summary-card.BEARISH { background: var(--red-bg); border: 1px solid var(--red-border); }
  .summary-card.MIXED { background: var(--yellow-bg); border: 1px solid var(--yellow-border); }
  .summary-direction { font-family: 'JetBrains Mono', monospace; font-size: 11px; font-weight: 500; letter-spacing: 0.1em; }
  .summary-direction.BULLISH { color: var(--green); }
  .summary-direction.BEARISH { color: var(--red); }
  .summary-direction.MIXED { color: var(--yellow); }
  .summary-conf { font-size: 10px; color: var(--text-3); margin-top: 3px; }
  .summary-text { font-size: 12px; color: var(--text-2); line-height: 1.6; }
  .summary-meta { display: flex; flex-direction: column; gap: 5px; text-align: right; }
  .summary-risk { font-size: 11px; color: var(--red); line-height: 1.4; }
  .summary-levels { font-size: 11px; color: var(--text-3); }

  /* Metrics */
  .metrics { display: grid; grid-template-columns: repeat(5, 1fr); gap: 1px; background: var(--border); border-bottom: 1px solid var(--border); flex-shrink: 0; }
  .metric { background: var(--bg-2); padding: 10px 1.5rem; }
  .metric-label { font-size: 9px; color: var(--text-3); text-transform: uppercase; letter-spacing: 0.1em; margin-bottom: 4px; font-family: 'JetBrains Mono', monospace; }
  .metric-value { font-size: 20px; font-weight: 600; font-family: 'JetBrains Mono', monospace; color: var(--text); }
  .metric-value.green { color: var(--green); }
  .metric-value.red { color: var(--red); }

  /* Controls */
  .controls { padding: 8px 1.5rem; border-bottom: 1px solid var(--border); display: flex; gap: 4px; align-items: center; flex-shrink: 0; background: var(--bg-2); }
  .btn { font-size: 11px; padding: 3px 10px; border-radius: 4px; border: 1px solid var(--border-2); background: transparent; color: var(--text-3); cursor: pointer; transition: all 0.1s; font-family: 'Inter', sans-serif; }
  .btn:hover { border-color: var(--text-3); color: var(--text-2); }
  .btn.active { background: var(--bg-4); border-color: var(--text-3); color: var(--text); }
  .sep { width: 1px; height: 14px; background: var(--border); margin: 0 4px; }

  /* Main Grid */
  .main { flex: 1; overflow: hidden; display: grid; grid-template-columns: 1fr 1fr; }

  /* Panels */
  .panel { display: flex; flex-direction: column; overflow: hidden; border-right: 1px solid var(--border); }
  .panel:last-child { border-right: none; }
  .panel-header { padding: 8px 1.5rem; border-bottom: 1px solid var(--border); display: flex; justify-content: space-between; align-items: center; flex-shrink: 0; background: var(--bg-2); }
  .panel-title { font-size: 10px; font-weight: 500; text-transform: uppercase; letter-spacing: 0.1em; color: var(--text-3); font-family: 'JetBrains Mono', monospace; }
  .panel-count { font-size: 10px; color: var(--text-3); font-family: 'JetBrains Mono', monospace; }
  .panel-body { flex: 1; overflow-y: auto; padding: 6px; display: flex; flex-direction: column; gap: 2px; }
  .panel-body::-webkit-scrollbar { width: 3px; }
  .panel-body::-webkit-scrollbar-track { background: transparent; }
  .panel-body::-webkit-scrollbar-thumb { background: var(--bg-4); border-radius: 2px; }

  /* News Cards */
  .news-card { border-radius: 6px; padding: 8px 10px; text-decoration: none; color: inherit; display: block; border: 1px solid transparent; transition: all 0.1s; }
  .news-card:hover { background: var(--bg-3); border-color: var(--border); }
  .card-top { display: flex; justify-content: space-between; gap: 8px; margin-bottom: 5px; }
  .card-title { font-size: 12px; line-height: 1.5; color: var(--text); flex: 1; }
  .card-time { font-size: 10px; color: var(--text-3); white-space: nowrap; font-family: 'JetBrains Mono', monospace; padding-top: 1px; }
  .card-meta { display: flex; gap: 4px; align-items: center; }
  .tag { font-size: 9px; padding: 1px 6px; border-radius: 3px; font-weight: 500; letter-spacing: 0.03em; border: 1px solid; }
  .tag-investing { background: #0d2010; color: #4ade80; border-color: #1a4020; }
  .tag-cnbc { background: #0d1a30; color: #60a5fa; border-color: #1a2d50; }
  .tag-trump { background: #2d0d0d; color: #f87171; border-color: #501a1a; }
  .tag-cat { background: var(--bg-3); color: var(--text-3); border-color: var(--border); }

  /* Analysis Cards */
  .analysis-card { border-radius: 6px; padding: 10px 12px; text-decoration: none; color: inherit; display: block; border: 1px solid; transition: opacity 0.1s; }
  .analysis-card:hover { opacity: 0.85; }
  .analysis-card.bullish { background: var(--green-bg); border-color: var(--green-border); }
  .analysis-card.bearish { background: var(--red-bg); border-color: var(--red-border); }
  .analysis-card.neutral { background: var(--bg-3); border-color: var(--border); }
  .analysis-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
  .analysis-badges { display: flex; gap: 5px; align-items: center; }
  .dir-tag { font-size: 9px; font-weight: 600; padding: 2px 7px; border-radius: 3px; letter-spacing: 0.08em; font-family: 'JetBrains Mono', monospace; border: 1px solid; }
  .dir-tag.bullish { color: var(--green); background: #0d2818; border-color: #1a4a2a; }
  .dir-tag.bearish { color: var(--red); background: #280d0d; border-color: #4a1a1a; }
  .dir-tag.neutral { color: var(--text-3); background: var(--bg-3); border-color: var(--border); }
  .imp-tag { font-size: 9px; font-weight: 500; padding: 2px 6px; border-radius: 3px; font-family: 'JetBrains Mono', monospace; border: 1px solid; }
  .imp-HIGH { color: var(--yellow); background: var(--yellow-bg); border-color: var(--yellow-border); }
  .imp-MEDIUM { color: var(--blue); background: #0d1a2d; border-color: var(--blue-dim); }
  .imp-LOW { color: var(--text-3); background: var(--bg-3); border-color: var(--border); }
  .analysis-title { font-size: 12px; line-height: 1.5; color: var(--text); margin-bottom: 5px; font-weight: 500; }
  .analysis-reason { font-size: 11px; color: var(--text-2); line-height: 1.5; margin-bottom: 6px; }
  .analysis-insight { font-size: 11px; color: var(--text-2); line-height: 1.5; padding: 6px 8px; border-radius: 4px; border-left: 2px solid; }
  .analysis-card.bullish .analysis-insight { border-left-color: var(--green); background: rgba(34,197,94,0.05); }
  .analysis-card.bearish .analysis-insight { border-left-color: var(--red); background: rgba(239,68,68,0.05); }
  .analysis-card.neutral .analysis-insight { border-left-color: var(--border-2); background: var(--bg-4); }

  .empty { text-align: center; padding: 3rem 1rem; color: var(--text-3); font-size: 12px; font-family: 'JetBrains Mono', monospace; }
.upd-badge {
    font-size: 9px;
    padding: 1px 5px;
    border-radius: 3px;
    background: #261f00;
    color: #eab308;
    border: 1px solid #3d3000;
    font-family: 'JetBrains Mono', monospace;
    letter-spacing: 0.06em;
}
  </style>
</head>
<body>

<div class="header">
  <div class="header-left">
    <div class="logo">US30<span>.</span>INTELLIGENCE</div>
    <div class="live-indicator">
      <div class="live-dot"></div>
      <span class="live-text">LIVE</span>
    </div>
  </div>
  <div class="header-right">
    <span class="updated" id="updated">--:--:--</span>
  </div>
</div>

<div class="summary" id="summary">
  <div class="summary-card" id="summary-card">
    <div>
      <div class="summary-direction" id="s-dir">—</div>
      <div class="summary-conf" id="s-conf">—</div>
    </div>
    <div class="summary-text" id="s-text">—</div>
    <div class="summary-meta">
      <div class="summary-risk" id="s-risk"></div>
      <div class="summary-levels" id="s-levels"></div>
    </div>
  </div>
</div>

<div class="metrics">
  <div class="metric">
    <div class="metric-label">Total</div>
    <div class="metric-value" id="m-total">—</div>
  </div>
  <div class="metric">
    <div class="metric-label">Analyzed</div>
    <div class="metric-value" id="m-analyzed">—</div>
  </div>
  <div class="metric">
    <div class="metric-label">Bullish</div>
    <div class="metric-value green" id="m-bullish">—</div>
  </div>
  <div class="metric">
    <div class="metric-label">Bearish</div>
    <div class="metric-value red" id="m-bearish">—</div>
  </div>
  <div class="metric">
    <div class="metric-label">High Impact</div>
    <div class="metric-value" id="m-high">—</div>
  </div>
</div>

<div class="controls">
  <button class="btn active" onclick="filter('all',this)">All</button>
  <button class="btn" onclick="filter('Investing.com',this)">Investing</button>
  <button class="btn" onclick="filter('CNBC',this)">CNBC</button>
  <button class="btn" onclick="filter('Trump/TruthSocial',this)">Trump</button>
  <div class="sep"></div>
  <button class="btn" onclick="filter('earnings',this)">Earnings</button>
  <button class="btn" onclick="filter('economy',this)">Economy</button>
  <button class="btn" onclick="filter('politics',this)">Politics</button>
  <button class="btn" onclick="filter('commodities',this)">Commodities</button>
</div>

<div class="main">
  <div class="panel">
    <div class="panel-header">
      <span class="panel-title">News Feed</span>
      <span class="panel-count" id="news-count">0 articles</span>
    </div>
    <div class="panel-body" id="news-panel">
      <div class="empty">Loading...</div>
    </div>
  </div>
  <div class="panel">
    <div class="panel-header">
      <span class="panel-title">AI Analysis</span>
      <span class="panel-count" id="analysis-count">0 analyzed</span>
    </div>
    <div class="panel-body" id="analysis-panel">
      <div class="empty">Waiting for analysis...</div>
    </div>
  </div>
</div>

<script>
let allNews = [], analyzed = [], currentFilter = 'all';

function fmt(ts) {
  if (!ts) return '';
  try {
    const d = Math.floor((new Date() - new Date(ts)) / 60000);
    if (d < 1) return 'now';
    if (d < 60) return d + 'm';
    if (d < 1440) return Math.floor(d/60) + 'h';
    return Math.floor(d/1440) + 'd';
  } catch { return ''; }
}

function srcTag(s) {
  if (s === 'Investing.com') return '<span class="tag tag-investing">INVESTING</span>';
  if (s === 'CNBC') return '<span class="tag tag-cnbc">CNBC</span>';
  return '<span class="tag tag-trump">TRUMP</span>';
}

function renderNews(news) {
  document.getElementById('news-count').textContent = news.length + ' articles';
  const p = document.getElementById('news-panel');
  if (!news.length) { p.innerHTML = '<div class="empty">no articles found</div>'; return; }
  p.innerHTML = news.map(n => `
    <a class="news-card" href="${n.link}" target="_blank">
      <div class="card-top">
        <span class="card-title">${n.title}</span>
        <span class="card-time">${fmt(n.published_ts)}</span>
      </div>
      <div class="card-meta">
        ${srcTag(n.source)}
        <span class="tag tag-cat">${n.category}</span>
      </div>
    </a>`).join('');
}

function renderAnalysis(items) {
  document.getElementById('analysis-count').textContent = items.length + ' analyzed';
  const p = document.getElementById('analysis-panel');
  if (!items.length) { p.innerHTML = '<div class="empty">run analyzer.py to see insights</div>'; return; }
p.innerHTML = items.map(n => {
    const dir = (n.direction || 'NEUTRAL').toLowerCase();
    const isUpdated = n.last_updated ? true : false;
    const updatedBadge = isUpdated ? '<span class="upd-badge">UPDATED</span>' : '';
    return `
    <a class="analysis-card ${dir}" href="${n.link}" target="_blank">
      <div class="analysis-top">
        <div class="analysis-badges">
          <span class="dir-tag ${dir}">${n.direction || 'NEUTRAL'}</span>
          <span class="imp-tag imp-${n.impact}">${n.impact}</span>
          ${updatedBadge}
        </div>
      </div>
      <div class="analysis-title">${n.title}</div>
      ${n.reason ? `<div class="analysis-reason">${n.reason}</div>` : ''}
      ${n.key_insight ? `<div class="analysis-insight">${n.key_insight}</div>` : ''}
${n.change_summary ? `<div class="analysis-reason" style="color: var(--yellow);">⚡ ${n.change_summary}</div>` : ''}
    </a>`;
  }).join('');
}

function renderSummary(s) {
  if (!s || !s.overall_direction) return;
  document.getElementById('summary').classList.add('visible');
  const card = document.getElementById('summary-card');
  card.className = 'summary-card ' + s.overall_direction;
  const dir = document.getElementById('s-dir');
  dir.className = 'summary-direction ' + s.overall_direction;
  dir.textContent = s.overall_direction + ' OUTLOOK';
  document.getElementById('s-conf').textContent = 'CONFIDENCE: ' + (s.confidence || '—');
  document.getElementById('s-text').textContent = s.summary || '';
  document.getElementById('s-risk').textContent = s.risk_factors ? '⚠ ' + s.risk_factors : '';
  document.getElementById('s-levels').textContent = s.key_levels || '';
}

function filter(f, btn) {
  currentFilter = f;
  document.querySelectorAll('.btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  const fn = n => f === 'all' || n.source === f || n.category === f;
  renderNews(allNews.filter(fn));
  renderAnalysis(analyzed.filter(fn));
}

async function load() {
  try {
    const r = await fetch('/api/news');
    const d = await r.json();
    allNews = d.news;
    analyzed = d.analyzed;
    document.getElementById('m-total').textContent = d.total;
    document.getElementById('m-analyzed').textContent = d.analyzed_count;
    document.getElementById('m-bullish').textContent = d.bullish;
    document.getElementById('m-bearish').textContent = d.bearish;
    document.getElementById('m-high').textContent = d.high_impact;
    document.getElementById('updated').textContent = new Date().toLocaleTimeString();
    renderSummary(d.market_summary);
    const fn = n => currentFilter === 'all' || n.source === currentFilter || n.category === currentFilter;
    renderNews(allNews.filter(fn));
    renderAnalysis(analyzed.filter(fn));
  } catch(e) { console.error(e); }
}

const socket = io();

socket.on('connect', () => {
  console.log('Connected to server');
  load();
});

socket.on('news_update', (data) => {
  allNews = data.news;
  analyzed = data.analyzed;
  document.getElementById('m-total').textContent = data.total;
  document.getElementById('m-analyzed').textContent = data.analyzed_count;
  document.getElementById('m-bullish').textContent = data.bullish;
  document.getElementById('m-bearish').textContent = data.bearish;
  document.getElementById('m-high').textContent = data.high_impact;
  document.getElementById('updated').textContent = new Date().toLocaleTimeString();
  renderSummary(data.market_summary);
  const fn = n => currentFilter === 'all' || n.source === currentFilter || n.category === currentFilter;
  renderNews(allNews.filter(fn));
  renderAnalysis(analyzed.filter(fn));
});
</script>
</body>
</html>
""" 

@app.route('/')
def index():
    return render_template_string(HTML)

@app.route('/api/news')
def news():
    from storage import get_all_stored, load_storage
    articles = get_all_stored()
    storage = load_storage()
    market_summary = storage.get("market_summary", {})

    all_news = []
    analyzed = []
    bullish = bearish = high_impact = 0

    for a in articles:
        all_news.append(a)
        if a.get('analyzed') and a.get('relevant'):
            analyzed.append(a)
            if a.get('direction') == 'BULLISH': bullish += 1
            if a.get('direction') == 'BEARISH': bearish += 1
            if a.get('impact') == 'HIGH': high_impact += 1

    sources = {}
    for a in all_news:
        sources[a['source']] = sources.get(a['source'], 0) + 1

    return jsonify({
        "total": len(all_news),
        "analyzed_count": len(analyzed),
        "bullish": bullish,
        "bearish": bearish,
        "high_impact": high_impact,
        "sources": sources,
        "market_summary": market_summary,
        "news": sorted(all_news, key=lambda x: x.get('published_ts', ''), reverse=True),
        "analyzed": sorted(analyzed, key=lambda x: (
            {"HIGH": 3, "MEDIUM": 2, "LOW": 1}.get(x.get('impact', ''), 0)
        ), reverse=True)
    })

if __name__ == '__main__':
    socketio.run(app, debug=True, port=5000)