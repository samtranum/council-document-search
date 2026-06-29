"""
search.py — Council Document Search Web Interface
===================================================
A Flask web app that serves a full-text search interface over the indexed
council documents. Run this on your server.

Usage:
    python search.py

Then visit http://your-server-ip:5000 in your browser.

Requirements:
    pip install flask
"""

import json
import os
import re
from flask import Flask, request, render_template_string

app = Flask(__name__)

# These paths match what the crawler uploads to.
# If you're running multiple councils, point to the relevant index and data dir.
INDEX_FILES = [
    "/opt/council-search/index.json",
]
DATA_DIRS = [
    "/opt/council-search/data",
]

PAGE_SIZE = 20

TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Council Document Search</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: Georgia, serif; background: #f7f5f0; color: #1a1a1a; padding: 2rem 1rem; }
  .container { max-width: 820px; margin: 0 auto; }
  h1 { font-size: 1.3rem; font-weight: 400; letter-spacing: 0.1em; text-transform: uppercase; border-bottom: 2px solid #1a1a1a; padding-bottom: 0.5rem; margin-bottom: 1.5rem; }
  .search-row { display: flex; gap: 0.5rem; margin-bottom: 0.75rem; }
  input[type=text] { flex: 1; padding: 0.6rem 0.85rem; font-family: Georgia, serif; font-size: 1rem; border: 1.5px solid #ccc; border-radius: 3px; }
  input[type=text]:focus { outline: none; border-color: #1a1a1a; }
  button[type=submit] { padding: 0.6rem 1.25rem; background: #1a1a1a; color: #f7f5f0; border: none; border-radius: 3px; font-size: 0.85rem; cursor: pointer; white-space: nowrap; }
  button[type=submit]:hover { opacity: 0.8; }
  .filters { display: flex; flex-wrap: wrap; gap: 0.75rem; align-items: center; margin-bottom: 0.75rem; font-family: Arial, sans-serif; font-size: 0.8rem; color: #555; }
  .filters select, .filters input[type=text] { padding: 0.3rem 0.5rem; border: 1px solid #ccc; border-radius: 3px; font-size: 0.8rem; font-family: Arial, sans-serif; background: #fff; flex: none; width: auto; }
  .filters input[type=text] { width: 90px; }
  .filter-group { display: flex; align-items: center; gap: 0.4rem; }
  .meta { font-family: Arial, sans-serif; font-size: 0.78rem; color: #888; margin-bottom: 0.4rem; }
  .hint { font-family: Arial, sans-serif; font-size: 0.75rem; color: #aaa; margin-bottom: 1rem; }
  .result { background: #fff; border-left: 3px solid #1a1a1a; padding: 1rem 1.25rem; margin-bottom: 1rem; border-radius: 0 4px 4px 0; }
  .result-title { font-size: 1rem; font-weight: bold; margin-bottom: 0.25rem; }
  .result-title a { color: #1a1a1a; text-decoration: none; }
  .result-title a:hover { text-decoration: underline; }
  .result-meeting { font-family: Arial, sans-serif; font-size: 0.78rem; color: #888; margin-bottom: 0.6rem; }
  .snippet { font-size: 0.9rem; line-height: 1.6; color: #333; margin-bottom: 0.4rem; }
  .snippet mark { background: #fff3b0; padding: 0 2px; }
  .no-results { font-family: Arial, sans-serif; font-size: 0.9rem; color: #666; padding: 1rem 0; }
  .result-count { font-family: Arial, sans-serif; font-size: 0.82rem; color: #666; margin-bottom: 1rem; }
  .pagination { display: flex; gap: 0.4rem; align-items: center; margin-top: 1.5rem; font-family: Arial, sans-serif; font-size: 0.82rem; flex-wrap: wrap; }
  .pagination a { padding: 0.4rem 0.75rem; border: 1px solid #ccc; border-radius: 3px; color: #1a1a1a; text-decoration: none; background: #fff; }
  .pagination a:hover { background: #f0ede8; border-color: #1a1a1a; }
  .pagination .current { padding: 0.4rem 0.75rem; border: 1px solid #1a1a1a; border-radius: 3px; background: #1a1a1a; color: #f7f5f0; }
  .pagination .dots { padding: 0.4rem 0.3rem; color: #aaa; }
</style>
</head>
<body>
<div class="container">
  <h1>Council Document Search</h1>
  <form method="get">
    <div class="search-row">
      <input type="text" name="q" value="{{ query }}" placeholder='Search — use "quotes" for exact phrases' autofocus>
      <button type="submit">Search</button>
    </div>
    <div class="filters">
      <div class="filter-group">
        <label for="sort">Sort by:</label>
        <select name="sort" id="sort">
          <option value="relevance" {% if sort == 'relevance' %}selected{% endif %}>Relevance</option>
          <option value="newest" {% if sort == 'newest' %}selected{% endif %}>Newest first</option>
          <option value="oldest" {% if sort == 'oldest' %}selected{% endif %}>Oldest first</option>
        </select>
      </div>
      <div class="filter-group">
        <label>Date from:</label>
        <input type="text" name="from" value="{{ date_from }}" placeholder="e.g. 2020">
        <label>to:</label>
        <input type="text" name="to" value="{{ date_to }}" placeholder="e.g. 2024">
      </div>
    </div>
    <input type="hidden" name="page" value="1">
  </form>
  <div class="meta">{{ doc_count }} documents indexed across {{ meeting_count }} meetings</div>
  <div class="hint">Tip: use "quote marks" for exact phrases · multiple words must all appear · date filter accepts years (2020) or months (2020-06)</div>

  {% if query %}
    {% if results %}
      <div class="result-count">{{ total }} result{% if total != 1 %}s{% endif %} for <strong>{{ query }}</strong>{% if date_from or date_to %} · filtered by date{% endif %} · showing {{ start }}–{{ end }}</div>
      {% for r in results %}
      <div class="result">
        <div class="result-title"><a href="{{ r.url }}" target="_blank">{{ r.title }}</a></div>
        <div class="result-meeting">{{ r.meeting_title }}{% if r.council %} · {{ r.council }}{% endif %}</div>
        {% for snippet in r.snippets %}
        <div class="snippet">…{{ snippet|safe }}…</div>
        {% endfor %}
      </div>
      {% endfor %}

      <div class="pagination">
        {% if page > 1 %}
          <a href="?q={{ query|urlencode }}&sort={{ sort }}&from={{ date_from }}&to={{ date_to }}&page={{ page - 1 }}">← Previous</a>
        {% endif %}
        {% for p in page_range %}
          {% if p == '...' %}
            <span class="dots">…</span>
          {% elif p == page %}
            <span class="current">{{ p }}</span>
          {% else %}
            <a href="?q={{ query|urlencode }}&sort={{ sort }}&from={{ date_from }}&to={{ date_to }}&page={{ p }}">{{ p }}</a>
          {% endif %}
        {% endfor %}
        {% if page < total_pages %}
          <a href="?q={{ query|urlencode }}&sort={{ sort }}&from={{ date_from }}&to={{ date_to }}&page={{ page + 1 }}">Next →</a>
        {% endif %}
      </div>

    {% else %}
      <div class="no-results">No results found for <strong>{{ query }}</strong>. Try different keywords or adjust the date filter.</div>
    {% endif %}
  {% endif %}
</div>
</body>
</html>
"""

def load_all_documents():
    docs = []
    for index_file in INDEX_FILES:
        if os.path.exists(index_file):
            with open(index_file) as f:
                data = json.load(f)
            docs.extend(data.get("documents", []))
    return docs

def parse_query(query):
    phrases = re.findall(r'"([^"]+)"', query)
    remainder = re.sub(r'"[^"]*"', '', query)
    terms = [t for t in remainder.strip().split() if len(t) > 1]
    return phrases, terms

def get_snippets(text, phrases, terms, context=150, max_snippets=3):
    snippets = []
    text_lower = text.lower()
    positions = []
    for phrase in phrases:
        p = phrase.lower()
        start = 0
        while True:
            pos = text_lower.find(p, start)
            if pos == -1:
                break
            positions.append(pos)
            start = pos + 1
    for term in terms:
        t = term.lower()
        start = 0
        while True:
            pos = text_lower.find(t, start)
            if pos == -1:
                break
            positions.append(pos)
            start = pos + 1
    positions.sort()
    merged = []
    for pos in positions:
        if merged and pos < merged[-1] + context:
            continue
        merged.append(pos)
    for pos in merged[:max_snippets]:
        start = max(0, pos - context)
        end = min(len(text), pos + context)
        snippet = text[start:end]
        for phrase in phrases:
            snippet = re.sub(f'({re.escape(phrase)})', r'<mark>\1</mark>', snippet, flags=re.IGNORECASE)
        for term in terms:
            snippet = re.sub(f'({re.escape(term)})', r'<mark>\1</mark>', snippet, flags=re.IGNORECASE)
        snippets.append(snippet)
    return snippets

def document_matches(text_lower, phrases, terms):
    for phrase in phrases:
        if phrase.lower() not in text_lower:
            return False
    for term in terms:
        if term.lower() not in text_lower:
            return False
    return True

def extract_date(doc):
    title = doc.get("meeting_title", "")
    m = re.search(r'(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\s+(\d{4})', title, re.IGNORECASE)
    if m:
        months = {'jan':'01','feb':'02','mar':'03','apr':'04','may':'05','jun':'06',
                  'jul':'07','aug':'08','sep':'09','oct':'10','nov':'11','dec':'12'}
        day = m.group(1).zfill(2)
        mon = months.get(m.group(2).lower()[:3], '00')
        year = m.group(3)
        return f"{year}-{mon}-{day}"
    m = re.search(r'(\d{4})', title)
    return m.group(1) if m else "0000-00-00"

def date_in_range(date_str, date_from, date_to):
    if date_from and date_str < date_from.strip():
        return False
    if date_to and date_str > date_to.strip() + "-99":
        return False
    return True

def make_page_range(page, total_pages):
    pages = []
    for p in range(1, total_pages + 1):
        if p == 1 or p == total_pages or abs(p - page) <= 2:
            pages.append(p)
        elif pages and pages[-1] != '...':
            pages.append('...')
    return pages

def resolve_txt_path(doc):
    txt_path = doc.get("txt_path", "")
    if os.path.exists(txt_path):
        return txt_path
    fname = os.path.basename(txt_path)
    mid = doc["meeting_id"]
    for data_dir in DATA_DIRS:
        candidate = os.path.join(data_dir, f"meeting_{mid}", fname)
        if os.path.exists(candidate):
            return candidate
    return None

def search(query, documents, sort="relevance", date_from="", date_to=""):
    phrases, terms = parse_query(query)
    if not phrases and not terms:
        return []

    results = []
    for doc in documents:
        doc_date = extract_date(doc)
        if date_from or date_to:
            if not date_in_range(doc_date, date_from, date_to):
                continue

        txt_path = resolve_txt_path(doc)
        if not txt_path:
            continue

        try:
            with open(txt_path, encoding="utf-8") as f:
                text = f.read()
        except Exception:
            continue

        text_lower = text.lower()
        if not document_matches(text_lower, phrases, terms):
            continue

        score = 0
        for phrase in phrases:
            score += text_lower.count(phrase.lower()) * 3
        for term in terms:
            score += text_lower.count(term.lower())

        snippets = get_snippets(text, phrases, terms)
        results.append({
            "title": doc["title"],
            "url": doc["url"],
            "meeting_title": doc["meeting_title"],
            "council": doc.get("council", ""),
            "score": score,
            "date": doc_date,
            "snippets": snippets,
        })

    if sort == "newest":
        results.sort(key=lambda x: x["date"], reverse=True)
    elif sort == "oldest":
        results.sort(key=lambda x: x["date"])
    else:
        results.sort(key=lambda x: x["score"], reverse=True)

    return results

@app.route("/")
def index():
    documents = load_all_documents()
    query = request.args.get("q", "").strip()
    sort = request.args.get("sort", "relevance")
    date_from = request.args.get("from", "").strip()
    date_to = request.args.get("to", "").strip()
    page = max(1, int(request.args.get("page", 1)))
    meeting_ids = set(d["meeting_id"] for d in documents)

    all_results = []
    if query:
        all_results = search(query, documents, sort=sort, date_from=date_from, date_to=date_to)

    total = len(all_results)
    total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    page = min(page, total_pages)
    start_idx = (page - 1) * PAGE_SIZE
    end_idx = start_idx + PAGE_SIZE
    page_results = all_results[start_idx:end_idx]
    page_range = make_page_range(page, total_pages)

    return render_template_string(
        TEMPLATE,
        query=query,
        results=page_results,
        total=total,
        page=page,
        total_pages=total_pages,
        start=start_idx + 1 if page_results else 0,
        end=min(end_idx, total),
        page_range=page_range,
        sort=sort,
        date_from=date_from,
        date_to=date_to,
        doc_count=len(documents),
        meeting_count=len(meeting_ids),
    )

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
