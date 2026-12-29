"""Download one web page safely and return its visible text.

Addresses come from a web search, so none of them can be trusted. A page could try to
reach devices on your home network, send endless data, or hide text from readers.
"""
import ipaddress
import socket
import time
from urllib.parse import urljoin, urlsplit

import certifi
import urllib3
from bs4 import BeautifulSoup

from .extract import clean, from_html

MAX_BYTES = 3_000_000
MAX_SECONDS = 20
MAX_REDIRECTS = 3
MAX_WORDS = 20_000
MIN_WORDS = 80
HEADERS = {"User-Agent": "research-assistant/1.0 (student project)", "Accept": "text/html"}

BLOCKS = ["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "blockquote", "tr", "pre", "figcaption"]
NOT_TEXT = "script, style, noscript, template, svg, iframe, nav, header, footer, aside, form, button"
HIDDEN = '[hidden], [aria-hidden="true"], [style*="display:none" i], [style*="display: none" i], ' \
         '[style*="visibility:hidden" i], [style*="visibility: hidden" i], [style*="font-size:0" i]'


class Unreadable(Exception):
    """The page can't be used. The message says why, in words for the reader."""


def public_address(host):
    """The host's IP address, or an error if any of its addresses is not on the public internet."""
    try:
        found = {info[4][0] for info in socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)}
    except (OSError, UnicodeError):
        raise Unreadable("the site could not be found") from None
    for address in found:
        ip = ipaddress.ip_address(address)
        if not ip.is_global or ip.is_multicast:
            raise Unreadable("the address is not on the public internet")
    return sorted(found)[0]


def send(address, host, path):
    """Connect to the address that was just checked. Looking the name up a second time
    would let a site answer with a different, private address."""
    pool = urllib3.HTTPSConnectionPool(address, 443, server_hostname=host, assert_hostname=host,
                                       cert_reqs="CERT_REQUIRED", ca_certs=certifi.where())
    return pool.request("GET", path, headers={**HEADERS, "Host": host}, redirect=False, retries=False,
                        preload_content=False, timeout=urllib3.Timeout(connect=5, read=10))


def read_limited(response, deadline):
    """Read the body, stopping at the size limit. Compressed pages count at full size."""
    body = b""
    while chunk := response.read1(65536, decode_content=True):
        body += chunk
        if len(body) > MAX_BYTES:
            raise Unreadable("the page is too large")
        if time.monotonic() > deadline:
            raise Unreadable("the page took too long")
    return body


def download(url):
    """Return (final address, HTML). Every redirect is checked like a new address."""
    deadline = time.monotonic() + MAX_SECONDS
    for _ in range(MAX_REDIRECTS + 1):
        try:
            parts = urlsplit(url)
            allowed = parts.scheme == "https" and parts.hostname and parts.port in (None, 443) \
                and parts.username is None
        except ValueError:
            allowed = False
        if not allowed:
            raise Unreadable("only normal https addresses are allowed")
        path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        response = None
        try:
            response = send(public_address(parts.hostname), parts.hostname, path)
            if response.status in (301, 302, 303, 307, 308) and response.headers.get("Location"):
                url = urljoin(url, response.headers["Location"])
                continue
            if response.status != 200:
                raise Unreadable(f"the site refused the request (code {response.status})")
            kind = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
            if kind not in ("text/html", "application/xhtml+xml"):
                raise Unreadable(f"it is not a web page ({kind or 'unknown type'})")
            return url, read_limited(response, deadline)
        except (urllib3.exceptions.HTTPError, OSError):
            raise Unreadable("the connection failed") from None
        finally:
            if response is not None:
                response.close()
    raise Unreadable("it redirected too many times")


def read_page(html):
    """Return (title, [(section, paragraph)]) from what a reader would see on the page."""
    page = BeautifulSoup(html, "html.parser")
    title = clean(page.title.get_text(" ")) if page.title else ""
    if page.select_one(".ltx_document"):
        parts = from_html(html)
    else:
        root = page.find("article") or page.find("main") or page.body or page
        for tag in root.select(f"{NOT_TEXT}, {HIDDEN}"):
            tag.decompose()
        parts, section = [], "Start of the page"
        for tag in root.find_all(BLOCKS):
            if tag.find_parent(BLOCKS):
                continue  # the outer block already has this text
            text = clean(tag.get_text(" "))
            if tag.name[0] == "h" and tag.name[1:].isdigit():
                section = text[:120] or section
            elif text:
                parts.append((section, text))
    kept, words = [], 0
    for section, text in parts:
        words += len(text.split())
        if words > MAX_WORDS:
            break
        kept.append((section, text))
    if sum(len(text.split()) for _, text in kept) < MIN_WORDS:
        raise Unreadable("it has too little readable text")
    return title[:200], kept


def fetch(url):
    """Return (final address, title, parts), or raise Unreadable."""
    url, html = download(url)
    try:
        return (url, *read_page(html))
    except (ValueError, RecursionError):
        raise Unreadable("its text could not be read") from None
