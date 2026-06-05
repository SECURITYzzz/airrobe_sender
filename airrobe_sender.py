import asyncio
import random
import re
import ssl
from asyncio import Lock, Event
from http.cookies import CookieError
from typing import Literal

import certifi
from aiohttp import ClientError, ClientSession, TCPConnector
from bs4 import BeautifulSoup
from loguru import logger

from config import (
    BASE_URL,
    BROWSER_HEADERS,
    DEFAULT_FIRST_PAGE,
    DEFAULT_LAST_PAGE,
    MAX_PROXY_FAILURES,
    MAX_REQUEST_RETRIES,
    MAX_SEND_RETRIES,
    REQUEST_TIMEOUT_SECONDS,
    RETRY_BASE_DELAY_SECONDS,
    SELECTOR_AD_CARD,
    SELECTOR_AVATAR,
    SELECTOR_BRAND,
    SELECTOR_CONV_CONTEXT,
    SELECTOR_CONV_PARTY_NAME,
    SELECTOR_CONV_TITLE,
    SELECTOR_CONVERSATION_ROW,
    SELECTOR_SELLER_NAME,
    SELECTOR_TITLE_HEADING,
    SELECTOR_PRICE,
)
from db import Database
from utils import url_encode


class AirrobeSender:
    def __init__(self, proxies: list[str], cookies: dict, db: Database) -> None:
        self._proxies: dict[str, int] = {p: 0 for p in proxies}  # proxy -> consecutive failure count
        self._cookies = cookies
        self._db = db

        self._ad_urls: set[str] = set()
        self._sellers: set[str] = set()
        self._mails_sent: int = 0

        self._client: ClientSession | None = None

        self._proxy_lock = Lock()
        self._send_lock = Lock()
        self._seller_lock = Lock()
        self._csrf_update_lock = Lock()
        self._csrf_ready = Event()
        self._csrf_ready.set()  # not expired yet — coroutines shouldn't block initially
        self._stop_event = Event()

        self._message: str = ""
        self._username: str = ""
        self._csrf_token: str = ""

    async def start(self) -> bool:
        await self._db.connect()
        ssl_context = ssl.create_default_context(cafile=certifi.where())
        try:
            self._client = ClientSession(
                cookies=self._cookies,
                connector=TCPConnector(ssl_context=ssl_context),
            )
        except CookieError:
            logger.error("Invalid cookies.")
            return False
        self._sellers = set(await self._db.get_all_users())
        return True

    async def stop(self) -> None:
        if self._client:
            await self._client.close()
        await self._db.close()

    def request_stop(self) -> None:
        self._stop_event.set()

    @property
    def is_stopped(self) -> bool:
        return self._stop_event.is_set()

    async def run(
            self,
            message: str,
            first_page: int = DEFAULT_FIRST_PAGE,
            last_page: int = DEFAULT_LAST_PAGE,
    ) -> None:
        logger.info("Starting sender...")
        self._message = message

        if not await self.start():
            return

        await self._refresh_username()
        if not self._username:
            logger.error("Could not determine username. Check cookie validity.")
            await self.stop()
            return

        await self._refresh_csrf_token()
        if not self._csrf_token:
            logger.error("Could not obtain CSRF token.")
            await self.stop()
            return

        for page_num in range(first_page, last_page + 1):
            if self.is_stopped:
                logger.info("Stop requested by user.")
                break
            if not self._proxies:
                logger.warning("Proxy list is empty, stopping.")
                break
            await self._process_page(page_num)
            logger.info(f"Page {page_num} done.")

        await self.stop()

    async def _refresh_csrf_token(self) -> None:
        url = f"{BASE_URL}/{self._username}/inbox"
        try:
            html = await self._fetch("GET", url)
            if not html:
                logger.warning(f"Empty response while fetching CSRF token | {url}")
                return
            soup = BeautifulSoup(html, "lxml")
            meta = soup.find("meta", attrs={"name": "csrf-token"})
            if not meta:
                logger.warning(f"CSRF meta tag not found in page | {url}")
                return
            self._csrf_token = url_encode(meta["content"])
            self._csrf_ready.set()
        except Exception as exc:
            logger.error(f"Failed to refresh CSRF token: {exc} | {url}")

    async def _refresh_username(self) -> None:
        url = f"{BASE_URL}/"
        try:
            html = await self._fetch("GET", url)
            if not html:
                logger.warning(f"Empty response while fetching homepage | {url}")
                return
            soup = BeautifulSoup(html, "lxml")
            btn = soup.find("a", id="circular-wardrobe-button")
            if not btn:
                logger.warning(f"Wardrobe button not found — user may not be logged in | {url}")
                return
            self._username = btn["href"].split("/")[1]
        except Exception as exc:
            logger.error(f"Failed to refresh username: {exc} | {url}")

    async def _process_page(self, page_num: int) -> None:
        url = f"{BASE_URL}/s?page={page_num}&sort=-published_at"
        try:
            html = await self._fetch("GET", url)
            if not html:
                logger.warning(f"Empty response for page {page_num} | {url}")
                return
            soup = BeautifulSoup(html, "lxml")
            ad_urls = [
                BASE_URL + a["href"]
                for a in soup.find_all("a", class_=SELECTOR_AD_CARD)
            ]
            if not ad_urls:
                logger.info(f"No listings found on page {page_num}")
            await asyncio.gather(*[self._process_ad(u) for u in ad_urls])
        except Exception as exc:
            logger.error(f"Failed to process page {page_num}: {exc} | {url}")

    async def _process_ad(self, ad_url: str) -> None:
        if self.is_stopped:
            return
        try:
            html = await self._fetch("GET", ad_url)
            if not html:
                logger.warning(f"Empty response for listing | {ad_url}")
                return

            soup = BeautifulSoup(html, "lxml")
            listing_id = ad_url.split("/")[-1]

            avatar = soup.find("img", class_=SELECTOR_AVATAR)
            if not avatar:
                logger.debug(f"Avatar not found, skipping | listing={listing_id}")
                return

            try:
                person_id = avatar["src"].split("/")[-3]
            except (IndexError, KeyError):
                logger.warning(f"Failed to parse person_id from avatar | listing={listing_id}")
                return

            # community_id is not a separate DOM element, easier to grab from raw HTML
            match = re.search(r'"community_id":\s*(\d+)', html)
            if not match:
                logger.warning(f"community_id not found in page source | listing={listing_id}")
                return
            community_id = match.group(1)

            seller_link = soup.find("a", class_=SELECTOR_SELLER_NAME)
            if not seller_link:
                logger.debug(f"Seller link not found, skipping | listing={listing_id}")
                return

            seller_id = seller_link["href"].split("/")[-1]
            seller_name = seller_link.text.strip()

            brand_tag = soup.find("span", class_=SELECTOR_BRAND)
            brand = brand_tag.text.strip() if brand_tag else ""

            title_tag = soup.find("h1", class_=SELECTOR_TITLE_HEADING)
            title = ""
            if title_tag and title_tag.contents:
                last = title_tag.contents[-1]
                title = last.text if hasattr(last, "text") else str(last).strip()

            price_tag = soup.find("span", class_=SELECTOR_PRICE) if SELECTOR_PRICE else None
            price = price_tag.text.strip() if price_tag else ""

            ad_in_inbox = f"{brand.upper()} {title}".strip()

            async with self._seller_lock:
                if seller_id in self._sellers:
                    return
                self._sellers.add(seller_id)

            await self._send_message(
                message={
                    "name": seller_name,
                    "brand": brand,
                    "title": title,
                    "price": price,
                    "url": ad_url,
                    "ad": ad_in_inbox,
                },
                listing_id=listing_id,
                person_id=person_id,
                community_id=community_id,
                seller_id=seller_id,
            )
        except Exception as exc:
            logger.error(f"Failed to process listing: {exc} | {ad_url}")

    async def _send_message(
            self,
            message: dict,
            listing_id: str,
            person_id: str,
            community_id: str,
            seller_id: str,
    ) -> None:
        for attempt in range(MAX_SEND_RETRIES):
            if self.is_stopped:
                return
            try:
                await self._csrf_ready.wait()

                try:
                    body = self._message.strip().format_map({
                        "name": message["name"],
                        "brand": message["brand"],
                        "title": message["title"],
                        "price": message["price"],
                        "url": message["url"],
                    })
                except KeyError as exc:
                    logger.error(
                        f"Unknown placeholder {exc} in message template "
                        f"| listing={listing_id} seller={seller_id}"
                    )
                    return

                url = f"{BASE_URL}/en/listings/{listing_id}/create_contact?person_id={person_id}"
                payload = (
                    f"utf8=%E2%9C%93"
                    f"&authenticity_token={self._csrf_token}"
                    f"&listing_conversation%5Bcontent%5D={url_encode(body)}"
                    f"&listing_conversation%5Bsender_id%5D={person_id}"
                    f"&listing_conversation%5Blisting_id%5D={listing_id}"
                    f"&listing_conversation%5Bcommunity_id%5D={community_id}"
                    f"&button="
                )
                headers = {
                    **BROWSER_HEADERS,
                    "referer": f"{BASE_URL}/listings/{listing_id}/contact",
                }

                resp = await self._fetch("POST", url, headers=headers, data=payload)
                if not resp:
                    logger.warning(f"Empty response on send | listing={listing_id} seller={seller_id}")
                    self._sellers.discard(seller_id)  # allow retry on next run
                    return

                # check if the message was delivered by looking for the seller name in recent conversations
                inbox = await self._get_inbox_messages()
                if not any(msg["name"] == message["name"] for msg in inbox):
                    # token might have expired — clear the event and refresh,
                    # but only once: other coroutines wait on _csrf_ready.wait()
                    self._csrf_ready.clear()
                    async with self._csrf_update_lock:
                        if not self._csrf_ready.is_set():
                            logger.info(f"CSRF token expired, refreshing | listing={listing_id}")
                            await self._refresh_csrf_token()
                    continue

                await self._db.add_to_blacklist(seller_id)
                async with self._send_lock:
                    self._mails_sent += 1
                    logger.info(f"Sent: {self._mails_sent} | seller={seller_id} listing={listing_id}")
                break

            except Exception as exc:
                logger.error(
                    f"Send failed (attempt {attempt + 1}/{MAX_SEND_RETRIES}): {exc} "
                    f"| listing={listing_id} seller={seller_id}"
                )

    async def _get_inbox_messages(self) -> list[dict]:
        url = f"{BASE_URL}/{self._username}/inbox"
        try:
            html = await self._fetch("GET", url)
            if not html:
                logger.warning(f"Empty response while fetching inbox | {url}")
                return []
            soup = BeautifulSoup(html, "lxml")
            return self._parse_messages(soup)
        except Exception as exc:
            logger.error(f"Failed to parse inbox: {exc} | {url}")
            return []

    @staticmethod
    def _parse_messages(soup: BeautifulSoup) -> list[dict]:
        result = []
        for row in soup.find_all("div", class_=SELECTOR_CONVERSATION_ROW):
            name = row.find("div", class_=SELECTOR_CONV_PARTY_NAME)
            text = row.find("div", class_=SELECTOR_CONV_TITLE)
            ad = row.find("div", class_=SELECTOR_CONV_CONTEXT)
            result.append({
                "name": name.text.strip() if name else "",
                "message": text.text.strip() if text else "",
                "ad": ad.text.strip() if ad else "",
            })
        return result

    async def _fetch(
            self,
            method: str,
            url: str,
            max_retries: int = MAX_REQUEST_RETRIES,
            response_format: Literal["text", "json"] = "text",
            timeout: int = REQUEST_TIMEOUT_SECONDS,
            **kwargs,
    ) -> dict | str | None:
        for attempt in range(max_retries):
            if self.is_stopped:
                return None

            proxy = await self._random_proxy()
            if proxy is None:
                return None

            try:
                async with self._client.request(
                        method, url, proxy=f"http://{proxy}", timeout=timeout, **kwargs
                ) as response:
                    try:
                        body = await self._parse_response(response, response_format)
                    except Exception as exc:
                        logger.warning(
                            f"Failed to parse response body (attempt {attempt + 1}/{max_retries}): "
                            f"{exc} | {method} {url} proxy={proxy}"
                        )
                        continue

                    if response.status in (200, 201):
                        async with self._proxy_lock:
                            self._proxies[proxy] = 0
                        return body

                    if response.status == 404:
                        logger.debug(f"404 Not Found | {method} {url}")
                        return None

                    logger.error(
                        f"HTTP {response.status} (attempt {attempt + 1}/{max_retries}) "
                        f"| {method} {url} proxy={proxy} | {str(body)[:200]}"
                    )

            except (asyncio.TimeoutError, ClientError) as exc:
                delay = RETRY_BASE_DELAY_SECONDS ** attempt  # exponential backoff: 1, 2, 4, 8...
                logger.warning(
                    f"Request failed (attempt {attempt + 1}/{max_retries}): "
                    f"{type(exc).__name__}: {exc} | {method} {url} proxy={proxy}"
                )
                await asyncio.sleep(delay)
                await self._record_proxy_failure(proxy)

        logger.error(f"All {max_retries} attempts exhausted | {method} {url}")
        return None

    async def _record_proxy_failure(self, proxy: str) -> None:
        async with self._proxy_lock:
            if proxy not in self._proxies:
                return
            self._proxies[proxy] += 1
            if self._proxies[proxy] >= MAX_PROXY_FAILURES:
                del self._proxies[proxy]
                logger.info(f"Proxy removed after {MAX_PROXY_FAILURES} consecutive failures | proxy={proxy}")

    async def _random_proxy(self) -> str | None:
        async with self._proxy_lock:
            if not self._proxies:
                logger.warning("No proxies available.")
                return None
            return random.choice(list(self._proxies))

    @staticmethod
    async def _parse_response(response, response_format: Literal["text", "json"]):
        if response_format == "json":
            return await response.json(content_type=None)
        return await response.text()
