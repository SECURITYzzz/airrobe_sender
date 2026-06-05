BASE_URL = "https://shop.airrobe.com"
DB_RELATIVE_PATH = "blacklist/blacklist.db"
SETTINGS_RELATIVE_PATH = "settings/settings.json"

REQUEST_TIMEOUT_SECONDS = 120
MAX_REQUEST_RETRIES = 5
MAX_PROXY_FAILURES = 3
RETRY_BASE_DELAY_SECONDS = 2

MAX_SEND_RETRIES = 5
DEFAULT_FIRST_PAGE = 1
DEFAULT_LAST_PAGE = 500

BROWSER_HEADERS = {
    "accept": (
        "text/html,application/xhtml+xml,application/xml;"
        "q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,"
        "application/signed-exchange;v=b3;q=0.7"
    ),
    "accept-language": "en-AU,en;q=0.9",
    "cache-control": "max-age=0",
    "content-type": "application/x-www-form-urlencoded",
    "origin": BASE_URL,
    "priority": "u=0, i",
    "sec-ch-ua": '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
    "sec-fetch-dest": "document",
    "sec-fetch-mode": "navigate",
    "sec-fetch-site": "same-origin",
    "sec-fetch-user": "?1",
    "upgrade-insecure-requests": "1",
    "user-agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
}

SELECTOR_AD_CARD = "ListingCard__StyledCard-sc-nz9o2j-0"
SELECTOR_AVATAR = "Avatar"
SELECTOR_SELLER_NAME = "SellerProfile__Name-sc-gdk9nx-2"
SELECTOR_BRAND = "ListingTitle__Brand-sc-1n602ju-1"
SELECTOR_TITLE_HEADING = "ListingTitle__Heading-sc-1n602ju-0"
SELECTOR_PRICE = ""  # TODO: inspect the listing page and fill in the correct CSS class
SELECTOR_CONVERSATION_ROW = "conversation-row"
SELECTOR_CONV_PARTY_NAME = "conversation-other-party-name"
SELECTOR_CONV_TITLE = "conversation-title-link"
SELECTOR_CONV_CONTEXT = "conversation-context"

UI_WINDOW_TITLE = "Airrobe Sender"
UI_BG_COLOR = "#f0f0f0"
UI_ACCENT_COLOR = "#3498db"
UI_TEXT_COLOR = "#2c3e50"
UI_FONT_FAMILY = "Segoe UI"
UI_FONT_SIZE_NORMAL = 9
UI_FONT_SIZE_TITLE = 10
UI_PADDING_LARGE = 20
UI_PADDING_MEDIUM = 15
UI_PADDING_SMALL = 10
UI_TEXT_HEIGHT = 5
UI_TEXT_WIDTH = 45
UI_ENTRY_WIDTH = 12
