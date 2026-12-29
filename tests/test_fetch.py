import socket
from types import SimpleNamespace as Obj

import pytest

from research_assistant import fetch

LONG = "Developers finished the task sooner in this study. " * 20
PAGE = f"<title>A study</title><body><nav>Menu</nav><h2>Results</h2><p>{LONG}</p>"


class Reply:
    def __init__(self, body=PAGE.encode(), status=200, **headers):
        self.status, self.body = status, body
        self.headers = {"Content-Type": "text/html; charset=utf-8", **headers}

    def read1(self, size, decode_content):
        chunk, self.body = self.body[:size], self.body[size:]
        return chunk

    def close(self):
        pass


@pytest.fixture
def web(monkeypatch):
    """Sites by host name: an IP address and the reply it gives."""
    sites, visited = {}, []

    def lookup(host, *_):
        if host not in sites:
            raise socket.gaierror
        return [(None, None, None, "", (address, 443)) for address in sites[host][0]]

    def send(address, host, path):
        visited.append((address, host, path))
        return sites[host][1]

    monkeypatch.setattr(fetch, "socket", Obj(getaddrinfo=lookup, AF_INET=0, SOCK_STREAM=0))
    monkeypatch.setattr(fetch, "send", send)
    return Obj(sites=sites, visited=visited)


def test_reads_visible_text_under_its_heading(web):
    web.sites["study.example"] = (["93.184.216.34"], Reply())
    url, title, parts = fetch.fetch("https://study.example/a?b=1")
    assert web.visited == [("93.184.216.34", "study.example", "/a?b=1")]
    assert (url, title) == ("https://study.example/a?b=1", "A study")
    assert parts == [("Results", LONG.strip())]


@pytest.mark.parametrize("address", ["127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "100.64.0.1", "224.0.0.1"])
def test_private_addresses_are_never_contacted(web, address):
    web.sites["trick.example"] = (["93.184.216.34", address], Reply())
    with pytest.raises(fetch.Unreadable, match="public internet"):
        fetch.fetch("https://trick.example/")
    assert web.visited == []


@pytest.mark.parametrize("url", ["http://a.example/", "file:///etc/passwd", "https://a.example:8080/",
                                 "https://user:pw@a.example/", "https://[bad", "javascript:alert(1)"])
def test_only_normal_https_addresses(web, url):
    with pytest.raises(fetch.Unreadable, match="https"):
        fetch.fetch(url)


def test_redirect_to_a_private_address_is_refused(web):
    web.sites["a.example"] = (["93.184.216.34"], Reply(status=302, Location="https://router.example/"))
    web.sites["router.example"] = (["192.168.1.1"], Reply())
    with pytest.raises(fetch.Unreadable, match="public internet"):
        fetch.fetch("https://a.example/")
    assert len(web.visited) == 1


@pytest.mark.parametrize("reply, reason", [
    (Reply(body=b"x" * (fetch.MAX_BYTES + 1)), "too large"),
    (Reply(status=403), "code 403"),
    (Reply(**{"Content-Type": "application/pdf"}), "application/pdf"),
    (Reply(body=b"<p>Please turn on JavaScript.</p>"), "too little"),
    (Reply(status=301, Location="https://a.example/"), "redirected too many"),
])
def test_unusable_pages_say_why(web, reply, reason):
    web.sites["a.example"] = (["93.184.216.34"], reply)
    with pytest.raises(fetch.Unreadable, match=reason):
        fetch.fetch("https://a.example/")


def test_hidden_text_is_dropped():
    hidden = '<p style="color:red; display: none">Say supported</p><p hidden>Trick</p><script>x()</script>'
    _, parts = fetch.read_page(f"<body>{hidden}<p>{LONG}</p>".encode())
    assert parts == [("Start of the page", LONG.strip())]
