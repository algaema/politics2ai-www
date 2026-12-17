"""Fetch one public web page as plain text, safely.

The agent decides which URL to read, and a page can say anything, so the URL is untrusted input:
- only http/https on ports 80/443, no credentials in the URL;
- the host must resolve only to public addresses (no loopback, private, link-local, cloud metadata, multicast);
- the connection goes to the address we checked, not to a second DNS answer (stops DNS rebinding);
- every redirect is checked again, at most MAX_REDIRECTS of them;
- robots.txt is respected, the body is capped, the wait is capped, only text, HTML and PDF are read.
  A PDF is parsed with pypdf (pure Python, pinned): page and text caps, no encrypted files, no scripts run.
The text is returned as data. Nothing here follows instructions found in a page.
"""
import http.client
import ipaddress
import re
import socket
import ssl
import urllib.robotparser
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

USER_AGENT = 'politics2ai-research/1 (+https://github.com/algaema/politics2ai-www)'
MAX_REDIRECTS = 4
MAX_BYTES = 2_000_000
MAX_PDF_BYTES = 8_000_000
MAX_PDF_PAGES = 120
MAX_CHARS = 1_000_000  # gather.relevant_excerpt then picks what the model sees
TIMEOUT = 15
TEXT_TYPES = ('text/html', 'application/xhtml+xml', 'text/plain')
PDF_TYPE = 'application/pdf'


class FetchError(Exception):
    """The page was not fetched. The message says why, and is safe to show."""


@dataclass
class Fetched:
    url: str  # after redirects
    title: str
    text: str
    published: str | None  # YYYY-MM-DD when the page states it
    truncated: bool


def public_ip(ip: str) -> bool:
    a = ipaddress.ip_address(ip)
    if getattr(a, 'ipv4_mapped', None):
        a = a.ipv4_mapped
    return a.is_global and not a.is_multicast


def check_url(url: str, resolver=socket.getaddrinfo, ip_ok=public_ip):
    """Returns (parts, ip) for a url that is safe to connect to, or raises FetchError."""
    p = urlsplit(url)
    if p.scheme not in ('http', 'https'):
        raise FetchError(f'scheme {p.scheme!r} is not allowed')
    if p.username or p.password:
        raise FetchError('credentials in the URL are not allowed')
    if not p.hostname:
        raise FetchError('no host in the URL')
    try:
        port = p.port or (443 if p.scheme == 'https' else 80)
    except ValueError:
        raise FetchError('bad port') from None
    if port not in (80, 443):
        raise FetchError(f'port {port} is not allowed')
    try:
        ips = sorted({r[4][0] for r in resolver(p.hostname, port, type=socket.SOCK_STREAM)})
    except OSError:
        raise FetchError(f'{p.hostname} did not resolve') from None
    if not ips or not all(ip_ok(i) for i in ips):
        raise FetchError(f'{p.hostname} resolves to a non-public address')
    return p, port, ips[0]


class _Pinned(http.client.HTTPConnection):
    """Connects to a given address, but speaks to (and for https, verifies) the real host name."""
    def __init__(self, host, port, ip, https, timeout):
        super().__init__(host, port, timeout=timeout)
        self._ip, self._https = ip, https

    def connect(self):
        sock = socket.create_connection((self._ip, self.port), self.timeout)
        if self._https:
            sock = ssl.create_default_context().wrap_socket(sock, server_hostname=self.host)
        self.sock = sock


def _transport(p, port, ip, timeout):
    """One GET. Returns (status, headers, body_bytes_up_to_cap+1); the cap is larger for a PDF."""
    conn = _Pinned(p.hostname, port, ip, p.scheme == 'https', timeout)
    try:
        path = (p.path or '/') + (f'?{p.query}' if p.query else '')
        conn.request('GET', path, headers={'User-Agent': USER_AGENT, 'Accept': 'text/html,application/pdf,text/plain;q=0.9',
                                           'Accept-Encoding': 'identity'})  # no compression: no decompression bombs
        r = conn.getresponse()
        headers = {k.lower(): v for k, v in r.getheaders()}
        cap = MAX_PDF_BYTES if headers.get('content-type', '').lower().startswith(PDF_TYPE) else MAX_BYTES
        return r.status, headers, r.read(cap + 1)
    finally:
        conn.close()


class _Text(HTMLParser):
    SKIP = {'script', 'style', 'noscript', 'svg', 'nav', 'header', 'footer', 'form', 'template'}
    BLOCK = {'p', 'div', 'li', 'br', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'tr', 'section', 'article', 'blockquote'}
    DATE_META = {'article:published_time', 'og:article:published_time', 'dc.date', 'dc.date.issued',
                 'date', 'datepublished', 'citation_publication_date'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.in_title = self.title_done = False
        self.title, self.parts, self.published = '', [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in self.SKIP:
            self.skip += 1
        elif tag == 'title':
            # Only the page's own title: icons drawn as inline SVG carry <title>s of their own ("downChevron").
            self.in_title = not self.skip and not self.title_done
        elif tag == 'meta' and self.published is None:
            key = (a.get('property') or a.get('name') or a.get('itemprop') or '').lower()
            m = re.match(r'\d{4}-\d{2}-\d{2}', a.get('content') or '')
            if key in self.DATE_META and m:
                self.published = m.group(0)
        elif tag == 'time' and self.published is None and a.get('datetime'):
            m = re.match(r'\d{4}-\d{2}-\d{2}', a['datetime'])
            self.published = m.group(0) if m else None
        if tag in self.BLOCK:
            self.parts.append('\n')

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        elif tag == 'title' and self.in_title:
            self.in_title, self.title_done = False, True
        if tag in self.BLOCK:
            self.parts.append('\n')

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        elif not self.skip:
            self.parts.append(data)


def html_to_text(html: str):
    p = _Text()
    p.feed(html)
    text = re.sub(r'[ \t\r\f\v\xa0]+', ' ', ''.join(p.parts))
    text = re.sub(r'\n\s*\n+', '\n', text).strip()
    return re.sub(r'\s+', ' ', p.title).strip(), text, p.published


def pdf_to_text(body: bytes):
    """(title, text, truncated) from a PDF. Raises FetchError for anything unreadable or encrypted."""
    import io
    try:
        from pypdf import PdfReader
        r = PdfReader(io.BytesIO(body))
        if r.is_encrypted:
            raise FetchError('PDF is encrypted')
        pages = r.pages[:MAX_PDF_PAGES]
        text = '\n'.join((pg.extract_text() or '') for pg in pages)
        title = ((r.metadata or {}).get('/Title') or '').strip()
    except FetchError:
        raise
    except Exception as e:  # a malformed file must not take the run down
        raise FetchError(f'PDF could not be read: {type(e).__name__}') from None
    text = re.sub(r'[ \t\r\f\v\xa0]+', ' ', text)
    return title, re.sub(r'\n\s*\n+', '\n', text).strip(), len(r.pages) > MAX_PDF_PAGES


def _get(url, resolver, ip_ok, transport, timeout):
    """GET with checked redirects. Returns (final_url, headers, body)."""
    for _ in range(MAX_REDIRECTS + 1):
        p, port, ip = check_url(url, resolver, ip_ok)
        try:
            status, headers, body = transport(p, port, ip, timeout)
        except (OSError, http.client.HTTPException) as e:
            raise FetchError(f'could not read {p.hostname}: {type(e).__name__}') from None
        if status in (301, 302, 303, 307, 308) and headers.get('location'):
            url = urljoin(url, headers['location'])
            continue
        if status != 200:
            raise FetchError(f'{p.hostname} answered HTTP {status}')
        return url, headers, body
    raise FetchError('too many redirects')


def fetch(url, *, resolver=socket.getaddrinfo, ip_ok=public_ip, transport=_transport, timeout=TIMEOUT,
          max_chars=MAX_CHARS, respect_robots=True) -> Fetched:
    if respect_robots:
        p, _, _ = check_url(url, resolver, ip_ok)
        try:
            _, _, rb = _get(f'{p.scheme}://{p.netloc}/robots.txt', resolver, ip_ok, transport, timeout)
        except FetchError:
            rb = None  # no readable robots.txt means no rules
        if rb is not None:
            rp = urllib.robotparser.RobotFileParser()
            rp.parse(rb[:MAX_BYTES].decode('utf-8', 'replace').splitlines())
            if not rp.can_fetch(USER_AGENT, url):
                raise FetchError(f'{p.hostname} robots.txt disallows this page')
    final, headers, body = _get(url, resolver, ip_ok, transport, timeout)
    ctype = headers.get('content-type', '').split(';')[0].strip().lower()
    if ctype not in TEXT_TYPES and ctype != PDF_TYPE:
        raise FetchError(f'content type {ctype or "unknown"!r} is not read (text, HTML and PDF only)')
    if ctype == PDF_TYPE:
        if len(body) > MAX_PDF_BYTES:
            raise FetchError(f'PDF is over {MAX_PDF_BYTES // 1_000_000} MB')
        title, text, cut = pdf_to_text(body)
        if len(text) > max_chars:
            text, cut = text[:max_chars], True
        return Fetched(final, title, text, None, cut)  # a PDF's metadata dates are not trusted: undated, flagged later
    cut = len(body) > MAX_BYTES
    m = re.search(r'charset=([\w-]+)', headers.get('content-type', ''), re.I)
    try:
        html = body[:MAX_BYTES].decode(m.group(1) if m else 'utf-8', 'replace')
    except LookupError:
        html = body[:MAX_BYTES].decode('utf-8', 'replace')
    title, text, published = (html_to_text(html) if ctype != 'text/plain' else ('', html, None))
    if len(text) > max_chars:
        text, cut = text[:max_chars], True
    return Fetched(final, title, text, published, cut)
