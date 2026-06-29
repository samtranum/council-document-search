# council-document-search configuration
# Copy this file to config.py and fill in your details.

# -------------------------------------------------------
# COUNCIL SETTINGS
# -------------------------------------------------------

# The base URL of the council's Modern.gov site.
# Examples:
#   Dublin City Council:     https://councilmeetings.dublincity.ie
#   Fingal County Council:   https://fingal.moderngov.co.uk
#   Leeds City Council:      https://democracy.leeds.gov.uk
COUNCIL_BASE_URL = "https://your-council.moderngov.co.uk"

# A short name for this council, used in search results and folder names.
# Example: "Dublin City Council" or "Fingal County Council"
COUNCIL_NAME = "Your Council Name"

# A short slug used for folder and file naming (no spaces).
# Example: "dcc" or "fingal"
COUNCIL_SLUG = "council"

# -------------------------------------------------------
# LOCAL STORAGE
# -------------------------------------------------------

# Where extracted text files are stored on your local machine.
# The crawler saves here; you then upload to the server.
import os
LOCAL_DATA_DIR = os.path.join(os.path.expanduser("~"), f"{COUNCIL_SLUG}-search-data")

# -------------------------------------------------------
# SERVER SETTINGS
# -------------------------------------------------------

# Your Hetzner (or other) server's IP address.
SERVER_IP = "000.000.000.000"

# SSH username (usually "root" on a fresh Hetzner server).
SERVER_USER = "root"

# Path to your SSH private key file (for passwordless upload).
# On Windows: r"C:\Users\yourname\.ssh\council_key"
# On Mac/Linux: "/home/yourname/.ssh/council_key"
SSH_KEY = r"C:\Users\yourname\.ssh\council_key"

# Where data is stored on the server.
SERVER_DATA_DIR = f"/opt/council-search/data-{COUNCIL_SLUG}"
SERVER_INDEX = f"/opt/council-search/index-{COUNCIL_SLUG}.json"

# -------------------------------------------------------
# AI RESEARCH TOOL
# -------------------------------------------------------

# Your Anthropic API key — get one at console.anthropic.com.
# Leave blank if you're not using the AI research tool (ask.py).
# Store this in a file on your server rather than in this config:
#   echo "sk-ant-..." > /opt/council-search/api_key.txt
ANTHROPIC_API_KEY_FILE = "/opt/council-search/api_key.txt"

# Secret URL path for the AI research tool.
# Change this to something hard to guess.
# Example: "/research-xk7q2m9p"
SECRET_PATH = "/research-changeme"

# -------------------------------------------------------
# CRAWLER BEHAVIOUR
# -------------------------------------------------------

# Seconds to wait between page requests. Be polite — don't set below 3.
CRAWL_PAUSE_SECONDS = 6

# Seconds to wait between PDF downloads.
DOWNLOAD_PAUSE_SECONDS = 8

# Stop crawling if this many consecutive timeouts occur.
MAX_CONSECUTIVE_TIMEOUTS = 15
