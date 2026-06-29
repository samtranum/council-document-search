"""
ask.py — AI-Powered Council Document Research Tool
====================================================
A Flask web app that lets you ask questions in plain English across your
indexed council documents. Uses the Anthropic Claude API to synthesise
answers from the most relevant document passages.

This tool runs on a secret URL — only people who know the URL can use it.
Change SECRET_PATH in this file to something hard to guess.

Usage:
    python ask.py

Then visit http://your-server-ip:5001/your-secret-path

Requirements:
    pip install flask requests
    An Anthropic API key stored in /opt/council-search/api_key.txt
"""

import json
import os
import re
import urllib.request
from flask import Flask, request, render_template_string

app = Flask(__name__)

# -------------------------------------------------------------------
# CONFIGURATION — edit these to match your setup
# -------------------------------------------------------------------

# Index files for each council you've crawled.
# Add or remove entries to match your setup.
INDEX_FILES = {
    "council1": "/opt/council-search/index.json",
    # "council2": "/opt/council-search/index-council2.json",
}

# Data directories corresponding to each index.
DATA_DIRS = {
    "council1": "/opt/council-search/data",
    # "council2": "/opt/council-search/data-council2",
}

# Path to a file containing your Anthropic API key.
# Create it on your server with:
#   echo "sk-ant-..." > /opt/council-search/api_key.txt
API_KEY_FILE = "/opt/council-search/api_key.txt"

# The secret URL path. Change this to something hard to guess.
SECRET_PATH = "/research-changeme"

# -------------------------------------------------------------------

TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Council Document Research</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: Georgia, serif; background: #f7f5f0; color: #1a1a1a; padding: 2rem 1rem; }
  .container { max-width: 820px; margin: 0 auto; }
  h1 { font-size: 1.3rem; font-weight: 400; letter-spacing: 0.1em; text-transform: uppercase; border-bottom: 2px solid #1a1a1a; padding-bottom: 0.5rem; margin-bottom: 1.5rem; }
  .meta { font-family: Arial, sans-serif; font-size: 0.78rem; color: #888; margin-bottom: 1.5rem; }
  .search-row { display: flex; gap: 0.5rem; margin-bottom: 0.75rem; }
  textarea { flex: 1; padding: 0.6rem 0.85rem; font-family: Georgia, serif; font-size: 1rem; border: 1.5px solid #ccc; border-radius: 3px; resize: vertical; min-height: 80px; }
  textarea:focus { outline: none; border-color: #1a1a1a; }
  .controls { display: flex; gap: 0.75rem; align-items: center; margin-bottom: 1.5rem; flex-wrap: wrap; }
  select { padding: 0.4rem 0.6rem; border: 1px solid #ccc; border-radius: 3px; font-family: Arial, sans-serif; font-size: 0.82rem; background: #fff; }
  button[type=submit] { padding: 0.6rem 1.25rem; background: #1a1a1a; color: #f7f5f0; border: none; border-radius: 3px; font-size: 0.85rem; cursor: pointer; }
  button[type=submit]:hover { opacity: 0.8; }
  .answer-box { background: #fff; border-left: 3px solid #1a1a1a; padding: 1.25rem 1.5rem; border-radius: 0 4px 4px 0; margin-bottom: 1.5rem; }
  .answer-label { font-family: Arial, sans-serif; font-size: 0.72rem; letter-spacing: 0.1em; text-transform: uppercase; color: #888; margin-bottom: 0.75rem; }
  .answer-text { font-size: 0.95rem; line-height: 1.8; white-space: pre-wrap; }
  .sources { margin-top: 1.25rem; }
  .sources-label { font-family: Arial, sans-serif; font-size: 0.72rem; letter-spacing: 0.1em; text-transform: uppercase; color: #888; margin-bottom: 0.5rem; }
  .source-item { font-family: Arial, sans-serif; font-size: 0.78rem; padding: 0.4rem 0; border-top: 1px solid #eee; }
  .source-item a { color: #1a1a1a; }
  .source-meeting { color: #999; font-size: 0.72rem; }
  .hint { font-family: Arial, sans-serif; font-size: 0.75rem; color: #aaa; margin-bottom: 1rem; }
  .error { background: #fff5f5; border: 1px solid #ffcccc; border-radius: 4px; padding: 0.75rem 1rem; font-family: Arial, sans-serif; font-size: 0.82rem; color: #c00; margin-bottom: 1rem; }
  .snippet { font-size: 0.82rem; color: #666; font-style: italic; margin-top: 0.2rem; }
</style>
</head>
<body>
<div class="container">
  <h1>Council Document Research</h1>
  <div class="meta">Ask questions across {{ total_docs }} indexed council documents</div>

  <form method="post" action="{{ secret_path }}">
    <div class="search-row">
      <textarea name="question" placeholder="Ask anything — e.g. How many staff work in planning enforcement? What motions about cycling were discussed in 2024?">{{ question }}</textarea>
    </div>
    <div class="controls">
      <select name="council">
        <option value="all" {% if council == 'all' %}selected{% endif %}>All councils</option>
        {% for key, name in council_names.items() %}
        <option value="{{ key }}" {% if council == key %}selected{% endif %}>{{ name }}</option>
        {% endfor %}
      </select>
      <select name="years">
        <option value="all" {% if years == 'all' %}selected{% endif %}>All years</option>
        {% for y in available_years %}
        <option value="{{ y }}" {% if years == y %}selected{% endif %}>{{ y }}</option>
        {% endfor %}
      </select>
      <button type="submit">Ask →</button>
    </div>
  </form>
  <div class="hint">Ask in plain English. The tool finds the most relevant passages and synthesises an answer with sources.</div>

  {% if error %}
  <div class="error">{{ error }}</div>
  {% endif %}

  {% if answer %}
  <div class="answer-box">
    <div class="answer-label">Answer</div>
    <div class="answer-text">{{ answer }}</div>
    {% if sources %}
    <div class="sources">
      <div class="sources-label">Sources ({{ sources|length }})</div>
      {% for s in sources %}
      <div class="source-item">
        <a href="{{ s.url }}" target="_blank">{{ s.title }}</a>
        <div class="source-meeting">{{ s.meeting_title }}{% if s.council %} · {{ s.council }}{% endif %}</div>
        {% if s.snippet %}<div class="snippet">{{ s.snippet }}</div>{% endif %}
      </div>
      {% endfor %}
    </div>
    {% endif %}
  </div>
  {% endif %}
</div>
</body>
</html>
"""

def load_api_key():
    try:
        with open(API_KEY_FILE) as f:
            return f.read().strip()
    except Exception:
        return None

def load_documents(council="all"):
    docs = []
    for key, index_file in INDEX_FILES.items():
        if council != "all" and council != key:
            continue
        if not os.path.exists(index_file):
            continue
        with open(index_file) as f:
            data = json.load(f)
        for d in data.get("documents", []):
            d["_council_key"] = key
            d["_data_dir"] = DATA_DIRS.get(key, "")
            docs.append(d)
    return docs

def get_council_names(documents):
    names = {}
    for doc in documents:
        key = doc.get("_council_key", "")
        name = doc.get("council", key)
        if key and key not in names:
            names[key] = name
    return names

def extract_year(doc):
    title = doc.get("meeting_title", "")
    m = re.search(r'\b(20\d{2})\b', title)
    return m.group(1) if m else "0000"

def extract_key_phrases(question):
    stopwords = {'what', 'when', 'where', 'which', 'that', 'this', 'have',
                 'been', 'does', 'with', 'from', 'about', 'were', 'they',
                 'their', 'said', 'much', 'many', 'last', 'past', 'year',
                 'years', 'council', 'tell', 'help', 'find', 'show', 'give',
                 'know', 'some', 'more', 'than', 'into', 'over', 'such',
                 'also', 'very', 'just', 'each', 'both', 'your', 'there',
                 'these', 'those', 'then', 'them', 'will', 'would', 'could',
                 'should', 'might'}

    explicit_phrases = re.findall(r'"([^"]+)"', question)
    clean_q = re.sub(r'"[^"]*"', '', question)
    words = [w.lower() for w in re.findall(r'\b\w+\b', clean_q)
             if len(w) > 3 and w.lower() not in stopwords]
    bigrams = [f"{words[i]} {words[i+1]}" for i in range(len(words) - 1)]
    return explicit_phrases, bigrams, words

def find_best_passages(text, phrases, bigrams, terms, context=500, max_passages=2):
    text_lower = text.lower()
    candidate_positions = []

    for phrase in phrases:
        pos = 0
        while True:
            idx = text_lower.find(phrase.lower(), pos)
            if idx == -1:
                break
            candidate_positions.append(idx)
            pos = idx + 1

    for bigram in bigrams:
        pos = 0
        while True:
            idx = text_lower.find(bigram.lower(), pos)
            if idx == -1:
                break
            candidate_positions.append(idx)
            pos = idx + 1

    if not candidate_positions:
        for term in terms:
            pos = 0
            while True:
                idx = text_lower.find(term.lower(), pos)
                if idx == -1:
                    break
                candidate_positions.append(idx)
                pos = idx + 1

    if not candidate_positions:
        return []

    def score_pos(p):
        snippet = text_lower[max(0, p-300):p+300]
        s = sum(snippet.count(ph.lower()) * 10 for ph in phrases)
        s += sum(snippet.count(bg.lower()) * 5 for bg in bigrams)
        s += sum(snippet.count(t.lower()) for t in terms)
        return s

    scored = sorted(candidate_positions, key=score_pos, reverse=True)

    passages = []
    used = []
    for pos in scored:
        if any(abs(pos - u) < context for u in used):
            continue
        start = max(0, pos - context)
        end = min(len(text), pos + context)
        passages.append(text[start:end].strip())
        used.append(pos)
        if len(passages) >= max_passages:
            break

    return passages

def resolve_txt_path(doc):
    txt_path = doc.get("txt_path", "")
    if os.path.exists(txt_path):
        return txt_path
    fname = os.path.basename(txt_path)
    mid = doc["meeting_id"]
    data_dir = doc.get("_data_dir", "")
    if data_dir:
        candidate = os.path.join(data_dir, f"meeting_{mid}", fname)
        if os.path.exists(candidate):
            return candidate
    return None

def find_relevant_passages(question, documents, years="all", max_docs=8):
    explicit_phrases, bigrams, terms = extract_key_phrases(question)
    scored = []

    for doc in documents:
        if years != "all":
            doc_year = extract_year(doc)
            if doc_year != years:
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
        doc_score = 0
        for phrase in explicit_phrases:
            doc_score += text_lower.count(phrase.lower()) * 20
        for bigram in bigrams:
            doc_score += text_lower.count(bigram.lower()) * 8
        for term in terms:
            doc_score += text_lower.count(term.lower())

        if doc_score == 0:
            continue

        passages = find_best_passages(text, explicit_phrases, bigrams, terms)
        if not passages:
            continue

        scored.append({
            "doc": doc,
            "score": doc_score,
            "passage": "\n\n---\n\n".join(passages),
        })

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:max_docs]

def ask_claude(question, passages, api_key):
    context_text = ""
    for i, item in enumerate(passages, 1):
        doc = item["doc"]
        context_text += f"\n--- Document {i}: {doc['title']} ({doc.get('meeting_title','')}, {doc.get('council','')}) ---\n"
        context_text += item["passage"] + "\n"

    prompt = f"""You are a research assistant helping journalists and researchers investigate local council documents.

The following passages are excerpts from council meeting documents relevant to the question. Use them to answer accurately and concisely. Cite which documents your answer draws on. If the passages don't contain enough information, say so clearly.

RELEVANT PASSAGES:
{context_text}

QUESTION: {question}

Answer in plain prose. Be specific — include names, figures, and dates where available. Note if information comes from a particular year or meeting."""

    data = json.dumps({
        "model": "claude-sonnet-4-6",
        "max_tokens": 1000,
        "messages": [{"role": "user", "content": prompt}]
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=data,
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
        method="POST"
    )

    with urllib.request.urlopen(req, timeout=30) as resp:
        result = json.loads(resp.read())

    return result["content"][0]["text"]

def get_total_docs():
    total = 0
    for index_file in INDEX_FILES.values():
        if os.path.exists(index_file):
            with open(index_file) as f:
                total += len(json.load(f).get("documents", []))
    return total

@app.route(SECRET_PATH, methods=["GET", "POST"])
def ask():
    question = ""
    answer = ""
    sources = []
    error = ""
    council = "all"
    years = "all"
    total_docs = get_total_docs()

    all_docs = load_documents()
    council_names = get_council_names(all_docs)
    available_years = sorted(
        set(extract_year(d) for d in all_docs if extract_year(d) != "0000"),
        reverse=True
    )[:10]

    if request.method == "POST":
        question = request.form.get("question", "").strip()
        council = request.form.get("council", "all")
        years = request.form.get("years", "all")

        if question:
            api_key = load_api_key()
            if not api_key:
                error = f"API key not found. Create the file {API_KEY_FILE} on your server."
            else:
                documents = load_documents(council)
                passages = find_relevant_passages(question, documents, years=years)

                if not passages:
                    error = "No relevant documents found. Try different keywords or broaden the year filter."
                else:
                    try:
                        answer = ask_claude(question, passages, api_key)
                        for item in passages:
                            doc = item["doc"]
                            snippet = item["passage"][:200].replace("\n", " ").strip()
                            sources.append({
                                "title": doc["title"],
                                "url": doc["url"],
                                "meeting_title": doc.get("meeting_title", ""),
                                "council": doc.get("council", ""),
                                "snippet": snippet + "…",
                            })
                    except Exception as e:
                        error = f"Error contacting AI: {str(e)}"

    return render_template_string(
        TEMPLATE,
        question=question,
        answer=answer,
        sources=sources,
        error=error,
        council=council,
        years=years,
        total_docs=total_docs,
        council_names=council_names,
        available_years=available_years,
        secret_path=SECRET_PATH,
    )

@app.route("/")
def index():
    return "Not found", 404

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=False)
