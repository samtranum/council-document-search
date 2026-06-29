# Council Document Search

A full-text search engine and AI research tool for local council meeting documents. Works with any council using [Modern.gov](https://moderngov.co.uk) software — which includes most Irish and UK local authorities.

## What it does

- **Crawls** all agenda pages, minutes, and reports packs from a council's Modern.gov website
- **Extracts** the text from every PDF
- **Indexes** everything so you can search across years of council documents in seconds
- **Searches** with phrase matching, AND logic, date filtering, and relevance ranking
- **Answers** plain-English questions using AI, drawing on the most relevant passages from the archive

## Who it's for

Journalists, researchers, and anyone who needs to search across years of council meeting documents without clicking through agendas one by one.

## Requirements

- Python 3.8+
- A server to host the search interface (a cheap cloud VPS works fine — see setup guide)
- An [Anthropic API key](https://console.anthropic.com) for the AI research tool (optional)

## Compatible councils

Any council using Modern.gov software. Examples:
- Dublin City Council (`councilmeetings.dublincity.ie`)
- Fingal County Council (`fingal.moderngov.co.uk`)
- Most UK local councils (search for your council + "moderngov" to check)

## Quick start

### 1. Install dependencies

```bash
pip install requests beautifulsoup4 pypdf flask
```

### 2. Configure

```bash
cp config.example.py config.py
```

Edit `config.py` and fill in:
- Your council's Modern.gov URL
- Your server's IP address and SSH key path
- (Optional) your Anthropic API key file path

### 3. Run the crawler

```bash
python crawler.py
```

This will:
- Auto-discover all committees on the council's site
- Crawl all historical meetings (this takes several hours the first time)
- Extract text from every PDF
- Upload everything to your server automatically

Run it again at any time to pick up new meetings — it skips anything already crawled.

### 4. Start the search interface on your server

SSH into your server and run:

```bash
pip install flask
python search.py
```

Visit `http://your-server-ip:5000` to search.

### 5. (Optional) Start the AI research tool

On your server, store your Anthropic API key:

```bash
echo "sk-ant-..." > /opt/council-search/api_key.txt
```

Edit `ask.py` and set `SECRET_PATH` to a hard-to-guess URL path, then run:

```bash
python ask.py
```

Visit `http://your-server-ip:5001/your-secret-path` to ask questions in plain English.

## Keeping it up to date

Set up a scheduled task (cron on Linux, Task Scheduler on Windows) to run `crawler.py` daily or weekly. It will only download documents from new meetings, so repeat runs are fast.

## Multiple councils

Run the crawler once per council (with a separate `config.py` for each). Add each council's index file to the `INDEX_FILES` list in `search.py` and `ask.py` to search across all of them at once.

## Server setup

A small cloud VPS is sufficient — the search index is just text files. Hetzner's CX22 (€4–6/month) works well. The server runs `search.py` and optionally `ask.py` continuously.

To keep the apps running after you disconnect:

```bash
nohup python search.py &
nohup python ask.py &
```

## Notes on crawling

- The crawler pauses politely between requests (configurable in `config.py`)
- It automatically stops after 15 consecutive timeouts and saves progress
- Only text-layer PDFs are indexed — scanned image PDFs are skipped
- PDFs are deleted after text extraction; only the text is stored

## Licence

MIT — free to use, modify, and distribute.

## Contributing

Pull requests welcome. Particularly interested in:
- Support for other council document management systems
- Better handling of scanned PDFs (OCR)
- Improved date parsing for different meeting title formats
