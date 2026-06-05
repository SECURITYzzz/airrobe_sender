# Airrobe Sender

> [Русская версия](README.ru.md)

Automated messaging tool for [AirRobe](https://shop.airrobe.com) marketplace. Parses product listings page by page, skips already contacted sellers, and sends a custom message through the site's contact form.

## Features

- Concurrent listing processing via `asyncio.gather`
- Proxy rotation with automatic removal of failing proxies
- Seller blacklist stored in SQLite (prevents duplicate messages)
- Automatic CSRF token refresh on expiration
- Tkinter GUI with persistent settings between runs
- Stop button to interrupt the run at any time

## Project Structure

```
├── main.py            # entry point, GUI
├── airrobe_sender.py  # scraping and messaging logic
├── db.py              # SQLite wrapper (seller blacklist)
├── config.py          # constants, URLs, CSS selectors
├── utils.py           # path and encoding helpers
├── settings/
│   └── settings.json  # created automatically
└── blacklist/
    └── blacklist.db   # created automatically
```

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
python main.py
```

## Configuration

| Field | Description |
|---|---|
| Message | Text to send to sellers (supports placeholders, see below) |
| Cookie | Copy from browser (DevTools → Application → Cookies) |
| First / Last page | Page range of the catalogue to process |
| Proxies | Text file with one proxy per line in `host:port`/`login:password@host:port` format |

## Message Placeholders

The message field supports the following placeholders that are replaced with data parsed from each listing:

| Placeholder | Description |
|---|---|
| `{name}` | Seller's display name |
| `{brand}` | Item brand |
| `{title}` | Item title |
| `{price}` | Item price |
| `{url}` | Listing URL |

Example:
```
Hi {name}! I saw your {brand} {title} listed for {price} — I'd love to buy it!
```

Placeholders are optional — a plain message without any `{...}` works fine too.

## Proxies

File format:
```
192.168.1.1:8080
10.0.0.1:3128
```

A proxy is automatically removed from the pool after 3 consecutive failed requests.

## Building a Standalone Executable

```bash
pip install pyinstaller
pyinstaller --onefile --windowed main.py
```

After building, `settings/` and `blacklist/` directories are created next to the `.exe`.
