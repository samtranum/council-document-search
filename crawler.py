"""
crawler.py — Council Document Crawler
======================================
Crawls a Modern.gov council meetings website, downloads all agenda PDFs,
extracts their text, and uploads the results to a server for searching.

Works with any council using Modern.gov / Civica software, including:
- Dublin City Council
- Fingal County Council
- Most UK and Irish local councils

Usage:
    python crawler.py

Requirements:
    pip install requests beautifulsoup4 pypdf

See config.example.py for setup instructions.
"""

import requests
import re
import os
import time
import json
import subprocess
from bs4 import BeautifulSoup
from datetime import datetime

try:
    import config
except ImportError:
    print("ERROR: config.py not found.")
    print("Copy config.example.py to config.py and fill in your details.")
    exit(1)

BASE_URL = config.COUNCIL_BASE_URL.rstrip("/")
DATA_DIR = config.LOCAL_DATA_DIR
INDEX_FILE = os.path.join(DATA_DIR, "index.json")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IE,en;q=0.9",
}


# -------------------------------------------------------
# INDEX
# -------------------------------------------------------

def load_index():
    if os.path.exists(INDEX_FILE):
        with open(INDEX_FILE) as f:
            return json.load(f)
    return {"crawled_meetings": [], "documents": []}

def save_index(index):
    with open(INDEX_FILE, "w") as f:
        json.dump(index, f, indent=2)


# -------------------------------------------------------
# DISCOVERY
# -------------------------------------------------------

def discover_committees():
    """Auto-discover all committee IDs from the council's home page."""
    url = f"{BASE_URL}/ieDocHome.aspx?bcr=1"
    print(f"Discovering committees at {BASE_URL}...")
    try:
        resp = requests.get(url, headers=HEADERS, timeout=30)
        soup = BeautifulSoup(resp.text, "html.parser")
        committees = []
        seen = set()
        for link in soup.find_all("a", href=True):
            href = link["href"]
            m = re.search(r"CId=(\d+)", href)
            if m and "MId=" not in href:
                cid = m.group(1)
                if cid not in seen:
                    seen.add(cid)
                    name = link.get_text(strip=True)
                    if name:
                        committees.append({"id": cid, "name": name})
        print(f"  Found {len(committees)} committees")
        return committees
    except Exception as e:
        print(f"  Error discovering committees: {e}")
        return []

def get_meetings_for_committee(committee_id, committee_name):
    """Fetch all meetings for a committee, following pagination."""
    all_meetings = []
    seen_ids = set()
    url = f"{BASE_URL}/ieListMeetings.aspx?CId={committee_id}&Year=0"

    while url:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=30)
            if resp.status_code != 200:
                break
            soup = BeautifulSoup(resp.text, "html.parser")
            for link in soup.find_all("a", href=True):
                href = link["href"]
                m = re.search(r"MId=(\d+)", href)
                if m:
                    mid = m.group(1)
                    if mid not in seen_ids:
                        seen_ids.add(mid)
                        title = link.get_text(strip=True)
                        all_meetings.append({
                            "id": mid,
                            "title": title,
                            "committee_id": committee_id,
                            "committee_name": committee_name,
                        })
            # Follow "Earlier meetings" pagination
            earlier_url = None
            for link in soup.find_all("a", href=True):
                href = link["href"]
                text = link.get_text(strip=True).lower()
                if "earlier" in text and "Act=earlier" in href:
                    earlier_url = BASE_URL + "/" + href.lstrip("/")
                    break
            url = earlier_url
            if url:
                time.sleep(config.CRAWL_PAUSE_SECONDS)
        except Exception as e:
            print(f"  Error fetching meetings: {e}")
            break

    return all_meetings

def get_pdfs_for_meeting(meeting_id, committee_id):
    """
    Fetch the list of PDFs for a meeting.
    Returns a list of PDFs, an empty list if none, or None on timeout/error.
    """
    url = f"{BASE_URL}/ieListDocuments.aspx?CId={committee_id}&MId={meeting_id}"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=30)
        if resp.status_code != 200:
            return None
        soup = BeautifulSoup(resp.text, "html.parser")
        pdfs = []
        seen_urls = set()
        for link in soup.find_all("a", href=True):
            href = link["href"]
            if href.lower().endswith(".pdf"):
                full_url = BASE_URL + "/" + href.lstrip("/")
                if full_url not in seen_urls:
                    seen_urls.add(full_url)
                    title = link.get_text(strip=True) or os.path.basename(href)
                    pdfs.append({"url": full_url, "title": title})
        return pdfs
    except Exception as e:
        print(f"  Error getting PDFs: {e}")
        return None


# -------------------------------------------------------
# TEXT EXTRACTION
# -------------------------------------------------------

def extract_text_from_pdf(pdf_path):
    """Extract text from a PDF file using pypdf."""
    try:
        import pypdf
        text = ""
        with open(pdf_path, "rb") as f:
            reader = pypdf.PdfReader(f)
            for page in reader.pages:
                t = page.extract_text()
                if t:
                    text += t + "\n"
        return text
    except Exception as e:
        print(f"  Text extraction error: {e}")
        return ""

def download_and_index_pdf(pdf_info, meeting_info, index):
    """Download a PDF, extract its text, and add it to the index."""
    url = pdf_info["url"]
    safe_name = re.sub(r'[^\w\-_.]', '_', pdf_info["title"])[:80]
    folder = os.path.join(DATA_DIR, f"meeting_{meeting_info['id']}")
    os.makedirs(folder, exist_ok=True)
    pdf_path = os.path.join(folder, safe_name + ".pdf")
    txt_path = os.path.join(folder, safe_name + ".txt")

    if os.path.exists(txt_path):
        print(f"  Already indexed: {pdf_info['title'][:50]}")
        return

    print(f"  Downloading: {pdf_info['title'][:60]}")
    try:
        resp = requests.get(url, headers=HEADERS, timeout=60, stream=True)
        if resp.status_code != 200:
            print(f"  Failed: status {resp.status_code}")
            return
        with open(pdf_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)

        text = extract_text_from_pdf(pdf_path)
        if text.strip():
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(text)
            print(f"  Extracted {len(text)} characters")
            index["documents"].append({
                "url": url,
                "title": pdf_info["title"],
                "meeting_title": meeting_info["title"],
                "committee_name": meeting_info.get("committee_name", ""),
                "meeting_id": meeting_info["id"],
                "committee_id": meeting_info["committee_id"],
                "council": config.COUNCIL_NAME,
                "txt_path": txt_path,
                "indexed_at": datetime.now().isoformat(),
            })
        else:
            print(f"  Warning: no text extracted (may be a scanned image PDF)")

        os.remove(pdf_path)

    except Exception as e:
        print(f"  Error: {e}")


# -------------------------------------------------------
# SERVER UPLOAD
# -------------------------------------------------------

def write_fix_script():
    """Write a path-fixing script that corrects Windows paths after upload."""
    fix_script_path = os.path.join(DATA_DIR, "fix_paths.py")
    server_data_dir = config.SERVER_DATA_DIR
    server_index = config.SERVER_INDEX
    with open(fix_script_path, "w") as f:
        f.write(
            f"import json, os\n"
            f"with open('{server_index}') as f:\n"
            f"    data = json.load(f)\n"
            f"for doc in data['documents']:\n"
            f"    old = doc['txt_path']\n"
            f"    fname = old.replace('\\\\', '/').split('/')[-1]\n"
            f"    mid = doc['meeting_id']\n"
            f"    doc['txt_path'] = f'{server_data_dir}/meeting_{{mid}}/{{fname}}'\n"
            f"with open('{server_index}', 'w') as f:\n"
            f"    json.dump(data, f, indent=2)\n"
            f"print('Paths fixed:', len(data['documents']), 'documents')\n"
        )
    return fix_script_path

def upload_to_server():
    """Upload extracted text and index to the server via scp."""
    print("\n=== Uploading to server ===")
    ssh_opts = ["-i", config.SSH_KEY, "-o", "StrictHostKeyChecking=no"]
    dest = f"{config.SERVER_USER}@{config.SERVER_IP}"

    # Ensure server data directory exists
    subprocess.run(
        ["ssh"] + ssh_opts + [dest, f"mkdir -p {config.SERVER_DATA_DIR}"],
        capture_output=True, text=True
    )

    print("Uploading text files...")
    result = subprocess.run(
        ["scp"] + ssh_opts + ["-r", DATA_DIR + "/.", f"{dest}:{config.SERVER_DATA_DIR}/"],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"Upload error: {result.stderr}")
        return False
    print("Data uploaded successfully")

    print("Uploading index...")
    result = subprocess.run(
        ["scp"] + ssh_opts + [INDEX_FILE, f"{dest}:{config.SERVER_INDEX}"],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"Index upload error: {result.stderr}")
        return False

    print("Fixing file paths on server...")
    fix_script = write_fix_script()
    subprocess.run(
        ["scp"] + ssh_opts + [fix_script, f"{dest}:/tmp/fix_paths.py"],
        capture_output=True, text=True
    )
    subprocess.run(["ssh"] + ssh_opts + [dest, "python3 /tmp/fix_paths.py"])

    print("Upload complete.")
    return True


# -------------------------------------------------------
# MAIN CRAWL LOOP
# -------------------------------------------------------

def crawl():
    os.makedirs(DATA_DIR, exist_ok=True)
    index = load_index()
    crawled_meetings = set(index.get("crawled_meetings", []))

    print(f"\n=== {config.COUNCIL_NAME} Crawler starting at {datetime.now()} ===")
    print(f"Council URL: {BASE_URL}")
    print(f"Data folder: {DATA_DIR}")
    print(f"Already crawled: {len(crawled_meetings)} meetings, {len(index['documents'])} documents\n")

    committees = discover_committees()
    if not committees:
        print("No committees found. Check the COUNCIL_BASE_URL in config.py.")
        return

    new_docs = 0
    consecutive_timeouts = 0

    for committee in committees:
        cid = committee["id"]
        cname = committee["name"]
        print(f"\nCommittee: {cname} (ID: {cid})")
        meetings = get_meetings_for_committee(cid, cname)
        print(f"  Found {len(meetings)} meetings")
        time.sleep(config.CRAWL_PAUSE_SECONDS)

        for meeting in meetings:
            mid = meeting["id"]
            if mid in crawled_meetings:
                continue

            # Auto-stop if too many consecutive timeouts
            if consecutive_timeouts >= config.MAX_CONSECUTIVE_TIMEOUTS:
                print(f"\n=== STOPPING: {consecutive_timeouts} consecutive timeouts. ===")
                print("The council site appears to be down or rate-limiting us.")
                print("Progress has been saved. Run again later to resume.")
                if new_docs > 0:
                    print("Uploading progress so far...")
                    upload_to_server()
                return

            print(f"\n  Meeting: {meeting['title'][:60]} (ID: {mid})")
            pdfs = get_pdfs_for_meeting(mid, cid)

            if pdfs is None:
                consecutive_timeouts += 1
                print(f"  Timeout ({consecutive_timeouts}/{config.MAX_CONSECUTIVE_TIMEOUTS})")
                crawled_meetings.add(mid)
                index["crawled_meetings"] = list(crawled_meetings)
                save_index(index)
                time.sleep(10)
                continue
            else:
                consecutive_timeouts = 0

            print(f"  Found {len(pdfs)} PDFs")
            time.sleep(config.CRAWL_PAUSE_SECONDS)

            docs_before = len(index["documents"])
            for pdf in pdfs:
                download_and_index_pdf(pdf, meeting, index)
                save_index(index)
                time.sleep(config.DOWNLOAD_PAUSE_SECONDS)

            new_docs += len(index["documents"]) - docs_before
            crawled_meetings.add(mid)
            index["crawled_meetings"] = list(crawled_meetings)
            save_index(index)

    print(f"\n=== Crawl complete. {len(index['documents'])} documents total, {new_docs} new. ===")

    if new_docs > 0:
        print("New documents found — uploading to server...")
        upload_to_server()
    else:
        print("No new documents — skipping upload.")


if __name__ == "__main__":
    crawl()
