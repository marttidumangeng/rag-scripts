"""
Research missing company info using Apify (search + scrape) + Gemini (extraction).

Flow:
  1. Apify rag-web-browser searches Google and returns clean Markdown from top pages
  2. Markdown is fed to Gemini as context — no Google Search grounding needed
  3. Gemini extracts structured fields and returns JSON

Cost: ~$0.004 Apify + ~$0.0002 Gemini per company (vs ~$0.035 with grounding).
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from apify_client import ApifyClient
from google import genai
from google.genai import types


MODEL = "models/gemini-2.5-flash"

# Valid choices — must match Django model
COMPANY_STATUS_CHOICES   = {"public", "private"}
COMPANY_MATURITY_CHOICES = {"seed", "series_a", "series_b", "series_c", "series_d_plus", "public_company"}
PRODUCT_TYPE_CHOICES     = {"b2b", "b2c", "both"}

APIFY_MAX_RESULTS  = 5   # pages to scrape per search
APIFY_MAX_CHARS    = 8000  # markdown chars to keep per result (token budget)


@dataclass
class CompanyResearchResult:
    # Basic info
    website: str = ""
    country_code: str = ""        # ISO alpha-2 e.g. "US", "JP"
    description: str = ""
    hq_address: str = ""
    logo_url: str = ""            # direct image URL to download
    contact_info: str = ""
    leaders_roles: str = ""       # founders / CEO / key leadership
    sources: str = ""

    # Classification (must match model choices)
    company_status: str = ""      # public | private
    company_maturity: str = ""    # seed | series_a | … | public_company
    product_type: str = ""        # b2b | b2c | both

    # Employees
    employee_count: int | None = None
    employee_min: int | None = None
    employee_max: int | None = None

    # Focus areas
    primary_focus: list[str] = field(default_factory=list)

    # Profile facts (2026-11-24 RoboList benchmark: 74% of companies lacked a founding year)
    founded_year: int | None = None
    linkedin_url: str = ""        # https://www.linkedin.com/company/<slug> only

    confidence: str = "low"       # low | medium | high


_SYSTEM = """\
You are a robotics industry researcher. You will be given web research results (scraped pages) \
about a company. Extract the following fields from that content:

- website: official website URL
- country_code: ISO alpha-2 headquarters country (e.g. US, JP, DE, CN, KR, SG)
- description: 2-4 sentence English description of what the company builds/does in robotics. Plain and \
factual: say what it makes and for whom. Never an email address, a URL or contact details. No promotional \
words (leading, world-class, innovative, cutting-edge, pioneering, revolutionary, state-of-the-art).
- hq_address: headquarters city/country (full address if available)
- logo_url: direct URL to a PNG/JPG/SVG/WEBP logo (prefer official site or LinkedIn)
- contact_info: email, phone, or contact page URL
- leaders_roles: current leaders by full name with their role, one person per line \
(e.g. "John Smith (CEO & Co-Founder)\\nJane Doe (CTO)"). Not historical founders, not first names only, \
not regional or sales managers.
- sources: comma-separated list of source domains used
- company_status: "public" if publicly traded, "private" if not (or "" if unknown)
- company_maturity: one of: seed, series_a, series_b, series_c, series_d_plus, public_company (or "" if unknown)
- product_type: "b2b" if sells to businesses, "b2c" if to consumers, "both" if both (or "" if unknown)
- employee_count: total headcount as integer (or null if unknown)
- employee_min: lower bound of employee range as integer (or null)
- employee_max: upper bound of employee range as integer (or null)
- primary_focus: array of focus area strings from: ["industrial", "service", "medical", "defense", \
"logistics", "agriculture", "construction", "inspection", "humanoid", "mobile", "manipulation", \
"drone", "underwater", "space", "education", "research", "ai_software"]
- founded_year: four-digit year the company was founded, only if a page states it (or null)
- linkedin_url: the company's own LinkedIn page, https://www.linkedin.com/company/<slug>, only if it \
appears in the content and clearly belongs to this company, not a namesake (or "")
- confidence: "high" if most fields found, "medium" if some, "low" if little found

Only return factual information present in the research content. Leave string fields as "" and \
arrays as [] if not found. Do not fabricate. Respond ONLY with valid JSON — no markdown fences.
"""

_LOW_CONFIDENCE_DOMAINS = {
    "facebook.com", "instagram.com", "x.com", "twitter.com",
    "tiktok.com", "linkedin.com", "medium.com",
}


def _apify_search(query: str) -> str:
    """Run Apify rag-web-browser and return merged Markdown from top results."""
    api_key = os.environ.get("APIFY_API_KEY", "")
    if not api_key:
        raise RuntimeError("APIFY_API_KEY not set in environment")

    client = ApifyClient(api_key, max_retries=2)
    # apify-client 3.x renamed wait_secs -> wait_duration (timedelta)
    run = client.actor("apify/rag-web-browser").call(
        run_input={
            "query": query,
            "maxResults": APIFY_MAX_RESULTS,
            "outputFormats": ["markdown"],
            "removeCookieWarnings": True,
        },
        wait_duration=timedelta(seconds=120),
    )

    items = list(client.dataset(run.default_dataset_id).iterate_items())

    # Prefer non-social-media sources
    preferred = [
        item for item in items
        if not any(
            d in item.get("searchResult", {}).get("url", "")
            for d in _LOW_CONFIDENCE_DOMAINS
        )
    ]
    items = preferred or items

    parts = []
    for item in items:
        sr = item.get("searchResult", {})
        title = sr.get("title", "")
        url = sr.get("url", "")
        snippet = sr.get("description") or sr.get("snippet") or ""
        markdown = (item.get("markdown") or "").strip()
        if len(markdown) > APIFY_MAX_CHARS:
            markdown = markdown[:APIFY_MAX_CHARS] + "\n[truncated]"
        parts.append(f"## {title}\nURL: {url}\nSnippet: {snippet}\n\n{markdown}")

    return "\n\n---\n\n".join(parts)


_ABOUT_LINK = re.compile(r'about|company|who-we-are|our-story|history|unternehmen|ueber-uns|about-us|corporate', re.I)
_LINKEDIN_HREF = re.compile(r'https?://(?:[a-z]{2,3}\.)?linkedin\.com/company/[A-Za-z0-9\-_%.]+', re.I)
SITE_MIN_CHARS = 1500      # below this the own-site text is too thin; fall back to the paid search
SITE_MAX_CHARS = 12000


def _page_text(html_text: str) -> str:
    import html as _html
    text = re.sub(r'(?is)<(script|style|noscript|svg)\b.*?</\1>', ' ', html_text)
    text = _html.unescape(re.sub(r'<[^>]+>', ' ', text))
    return re.sub(r'\s+', ' ', text).strip()


def site_research(known_website: str, timeout: int = 20) -> tuple[str, list[str]]:
    """Text from the company's own homepage and up to two About-type pages, plus LinkedIn company
    links found in the homepage HTML (footer links are the company's own, unlike a search hit).
    Free: no paid API. Returns ("", []) when the site cannot be read."""
    import requests
    from urllib.parse import urljoin, urlparse

    if not known_website:
        return "", []
    home = known_website if known_website.startswith("http") else f"https://{known_website}"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                             "(KHTML, like Gecko) Chrome/124 Safari/537.36"}
    try:
        r = requests.get(home, headers=headers, timeout=timeout)
    except requests.RequestException:
        return "", []
    if r.status_code >= 400 or "html" not in r.headers.get("content-type", "html"):
        return "", []
    host = urlparse(r.url).netloc.lower().removeprefix("www.")
    # A redirect to another domain means the brand was absorbed (tortugaagtech.com -> oishii.com):
    # that site describes the buyer, not this company.
    if _base_domain(host) != _base_domain(_domain(home)):
        return "", []
    linkedin =sorted({m.rstrip('/') for m in _LINKEDIN_HREF.findall(r.text)})
    pages = [f"## Homepage\nURL: {r.url}\n\n{_page_text(r.text)[:SITE_MAX_CHARS // 2]}"]
    seen = {r.url.rstrip('/')}
    for href in re.findall(r'href=["\']([^"\'#]+)["\']', r.text):
        url = urljoin(r.url, href).split('?')[0].rstrip('/')
        if url in seen or urlparse(url).netloc.lower().removeprefix("www.") != host:
            continue
        if not _ABOUT_LINK.search(urlparse(url).path):
            continue
        seen.add(url)
        try:
            page = requests.get(url, headers=headers, timeout=timeout)
        except requests.RequestException:
            continue
        if page.status_code < 400:
            pages.append(f"## {urlparse(url).path}\nURL: {url}\n\n{_page_text(page.text)[:SITE_MAX_CHARS // 4]}")
        if len(pages) >= 3:
            break
    return "\n\n---\n\n".join(pages), linkedin


def research_company(
    name: str,
    known_website: str = "",
    *,
    fields_needed: list[str] | None = None,
) -> CompanyResearchResult:
    """
    Use Apify (search+scrape) + Gemini (extraction) to find missing company info.

    Args:
        name: Company name to research.
        known_website: Existing website URL (included in search query).
        fields_needed: Which fields to look for (default: all).
    """
    fields_needed = fields_needed or [
        "website", "country_code", "description", "hq_address", "logo_url",
        "contact_info", "leaders_roles", "company_status", "company_maturity",
        "product_type", "employee_count", "employee_min", "employee_max",
        "primary_focus", "founded_year", "linkedin_url",
    ]

    # The company's own site first (free, and its footer LinkedIn link is the company's own);
    # the paid Apify search only when the site is missing or too thin to read.
    web_content, site_linkedin = site_research(known_website)
    search_linkedin: list[str] = []
    if len(web_content) < SITE_MIN_CHARS:
        # Serper next (~$0.001 a query, real result URLs and Google's knowledge panel); it reads sites
        # that block or script-render for us (tesla.com, lg.com, flir.com returned nothing on 2026-11-24).
        serper_text, search_linkedin = serper_research(name)
        web_content = (web_content + "\n\n---\n\n" + serper_text).strip()
    if len(web_content) < SITE_MIN_CHARS:
        site_hint = f'site:{_domain(known_website)} OR ' if known_website else ""
        query = f'{site_hint}"{name}" robotics company headquarters employees funding'
        web_content = (web_content + "\n\n---\n\n" + _apify_search(query)).strip()
    if site_linkedin:
        web_content += "\n\nLinkedIn company links found on the company's own website: " + ", ".join(site_linkedin)

    hint = f"Known website: {known_website}\n" if known_website else ""
    user_msg = (
        f"Company: {name}\n{hint}"
        f"Fields needed: {', '.join(fields_needed)}\n\n"
        f"--- Web research results ---\n\n{web_content}"
    )

    import spend_guard
    gemini = spend_guard.client(http_options={"api_version": "v1beta"})
    response = gemini.models.generate_content(
        model=MODEL,
        contents=f"{_SYSTEM}\n\n{user_msg}",
        config=types.GenerateContentConfig(temperature=0.1),
    )

    result = _parse_result(response.text or "")
    # A LinkedIn link from the company's own site beats the model's pick; with several, keep the model's
    # only if it is one of them.
    if len(site_linkedin) == 1:
        result.linkedin_url = _linkedin_company_url(site_linkedin[0])
    elif site_linkedin and result.linkedin_url not in {_linkedin_company_url(u) for u in site_linkedin}:
        result.linkedin_url = ""
    elif not site_linkedin and search_linkedin and \
            result.linkedin_url not in {_linkedin_company_url(u) for u in search_linkedin}:
        result.linkedin_url = ""     # only a page the search actually returned, never one the model recalls
    return result


def _base_domain(host: str) -> str:
    """Last two labels (three for co.uk-style suffixes): enough to tell one company's site from another's."""
    parts = host.lower().split(':')[0].split('.')
    keep = 3 if len(parts) > 2 and parts[-2] in {"co", "com", "ac", "or", "ne", "org", "net"} else 2
    return '.'.join(parts[-keep:])


def serper_research(name: str, max_results: int = 8) -> tuple[str, list[str]]:
    """Google results via serper.dev for a company whose own site we cannot read: the knowledge panel,
    organic snippets, and LinkedIn company pages from a second query. Returns ("", []) without a key."""
    import requests

    api_key = os.environ.get("SERPER_API_KEY", "")
    if not api_key:
        return "", []

    def search(q: str) -> dict[str, Any]:
        try:
            resp = requests.post("https://google.serper.dev/search", timeout=15,
                                 headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
                                 json={"q": q, "num": max_results})
            return resp.json() if resp.status_code == 200 else {}
        except (requests.RequestException, ValueError):
            return {}

    parts: list[str] = []
    main = search(f'"{name}" robotics company founded headquarters')
    kg = main.get("knowledgeGraph") or {}
    if kg:
        attrs = "\n".join(f"- {k}: {v}" for k, v in (kg.get("attributes") or {}).items())
        parts.append(f"## Google knowledge panel: {kg.get('title', '')}\nType: {kg.get('type', '')}\n"
                     f"{kg.get('description', '')}\n{attrs}")
    for item in main.get("organic") or []:
        parts.append(f"## {item.get('title', '')}\nURL: {item.get('link', '')}\n{item.get('snippet', '')}")

    linkedin: list[str] = []
    for item in (search(f'"{name}" site:linkedin.com/company').get("organic") or []):
        url = _linkedin_company_url(item.get("link", ""))
        if url and url not in linkedin:
            linkedin.append(url)
            parts.append(f"## LinkedIn: {item.get('title', '')}\nURL: {url}\n{item.get('snippet', '')}")
    return "\n\n---\n\n".join(parts), linkedin


def _domain(url: str) -> str:
    """Extract bare domain from a URL for search hints."""
    url = re.sub(r'^https?://', '', url).split('/')[0]
    # removeprefix, not lstrip('www.'): lstrip drops any leading w or '.' ("wonik.com" -> "onik.com").
    return url.removeprefix('www.')


def _parse_result(text: str) -> CompanyResearchResult:
    text = re.sub(r'^```[a-z]*\n?', '', text.strip(), flags=re.MULTILINE)
    text = re.sub(r'```$', '', text.strip())
    match = re.search(r'\{[\s\S]*\}', text)
    if not match:
        return CompanyResearchResult()
    try:
        data: dict[str, Any] = json.loads(match.group())
    except json.JSONDecodeError:
        return CompanyResearchResult()

    return CompanyResearchResult(
        website=_str(data.get("website")),
        country_code=_str(data.get("country_code")).upper()[:2],
        description=_str(data.get("description")),
        hq_address=_str(data.get("hq_address")),
        logo_url=_str(data.get("logo_url")),
        contact_info=_str(data.get("contact_info")),
        leaders_roles=_leaders(data.get("leaders_roles")),
        sources=_str(data.get("sources")),
        company_status=_validated(data.get("company_status"), COMPANY_STATUS_CHOICES),
        company_maturity=_validated(data.get("company_maturity"), COMPANY_MATURITY_CHOICES),
        product_type=_validated(data.get("product_type"), PRODUCT_TYPE_CHOICES),
        employee_count=_int(data.get("employee_count")),
        employee_min=_int(data.get("employee_min")),
        employee_max=_int(data.get("employee_max")),
        primary_focus=_str_list(data.get("primary_focus")),
        founded_year=_founded_year(data.get("founded_year")),
        linkedin_url=_linkedin_company_url(data.get("linkedin_url")),
        confidence=_str(data.get("confidence", "low")),
    )


_LINKEDIN_COMPANY = re.compile(r'^https?://(?:[a-z]{2,3}\.)?linkedin\.com/company/([A-Za-z0-9\-_%.]+)/?', re.I)
_CONTACT_ONLY = re.compile(r'^\s*(\S+@\S+\.\S+|https?://\S+|www\.\S+)\s*$', re.I)


def _founded_year(v: Any) -> int | None:
    """A plausible founding year (1800 to this year), else None."""
    import datetime
    year = _int(v)
    return year if year and 1800 <= year <= datetime.date.today().year else None


def _linkedin_company_url(v: Any) -> str:
    """Canonical https://www.linkedin.com/company/<slug>, or '' for anything else (people, posts, search)."""
    match = _LINKEDIN_COMPANY.match(_str(v))
    return f"https://www.linkedin.com/company/{match.group(1)}" if match else ""


def is_contact_only(text: str) -> bool:
    """True when a 'description' is only an email address or a URL (142 published companies, 2026-11-24)."""
    return bool(_CONTACT_ONLY.match(text or ''))


def _str(v: Any) -> str:
    # The model sometimes answers a text field with a list (Lely's leaders, 2026-11-25); str() of a list
    # wrote "['a', 'b']" to the profile. One item per line instead.
    if isinstance(v, (list, tuple)):
        return "\n".join(_str(x) for x in v if _str(x))
    return str(v).strip() if v else ""


def _split_top_level(line: str) -> list[str]:
    """Split on ', ' outside parentheses: 'A (CEO, Founder), B (CTO)' -> ['A (CEO, Founder)', 'B (CTO)']."""
    parts, depth, cur = [], 0, ""
    for i, ch in enumerate(line):
        if ch == "(":
            depth += 1
        elif ch == ")" and depth:
            depth -= 1
        if ch == "," and depth == 0 and line[i + 1:i + 2] == " ":
            parts.append(cur)
            cur = ""
            continue
        cur += ch
    parts.append(cur)
    return [p.strip() for p in parts if p.strip()]


def _leaders(v: Any) -> str:
    """One leader per line as 'Name (Role)'. The model also answers 'A - CEO, B - CTO' on one line
    (SolarCleano, 2026-12-02); a comma piece without its own ' - ' or '(' belongs to the role before it
    ('Andrew Ferguson - CEO, Co-Founder, & Chairman of the Board' is one person)."""
    people: list[str] = []
    # ' | ' and '; ' also separate people (batch B, 2026-12-02: 'A (CEO) | B (CTO)' on one line)
    for line in re.split(r'\s+\|\s+|;\s+|\n', _str(v)):
        for piece in _split_top_level(line):
            if people and " - " not in piece and "(" not in piece:
                people[-1] += ", " + piece
            else:
                people.append(piece)
    out = []
    for person in people:
        name, sep, role = person.partition(" - ")
        out.append(f"{name.strip()} ({role.strip()})" if sep and role.strip() and "(" not in name else person)
    return "\n".join(out)


def _validated(v: Any, choices: set[str]) -> str:
    s = _str(v).lower()
    return s if s in choices else ""


def _int(v: Any) -> int | None:
    try:
        return int(v) if v is not None and str(v).strip() not in ("", "null") else None
    except (ValueError, TypeError):
        return None


def _str_list(v: Any) -> list[str]:
    if isinstance(v, list):
        return [str(x).strip() for x in v if x]
    return []
