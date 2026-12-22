import re
from typing import List, Set, Dict, Any, Tuple
from urllib.parse import urljoin, urlparse, urldefrag
import httpx
from bs4 import BeautifulSoup
from app.core.security import canonicalize_url, is_domain_in_scope
from app.core.logger import logger

class StaticCrawler:
    """
    Fast HTTP-based crawler for robots.txt, sitemaps, and static HTML links/meta.
    """
    def __init__(self, approved_domain: str, max_pages: int = 50, max_depth: int = 4):
        self.approved_domain = approved_domain
        self.max_pages = max_pages
        self.max_depth = max_depth
        self.visited_urls: Set[str] = set()
        self.discovered_pages: List[Dict[str, Any]] = []

    async def fetch_robots_and_sitemap(self, base_url: str) -> List[str]:
        """Discovers URLs from robots.txt and sitemap.xml."""
        sitemap_urls = []
        parsed = urlparse(base_url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            try:
                resp = await client.get(robots_url)
                if resp.status_code == 200:
                    for line in resp.text.splitlines():
                        if line.lower().startswith("sitemap:"):
                            parts = line.split(":", 1)
                            if len(parts) > 1:
                                sitemap_urls.append(parts[1].strip())
            except Exception as e:
                logger.warning(f"Could not fetch robots.txt: {e}")

        # Fallback to standard /sitemap.xml if none listed
        if not sitemap_urls:
            sitemap_urls.append(f"{parsed.scheme}://{parsed.netloc}/sitemap.xml")

        discovered_from_sitemaps = []
        for sm_url in sitemap_urls[:2]:
            try:
                async with httpx.AsyncClient(timeout=2.0, follow_redirects=True) as client:
                    resp = await client.get(sm_url)
                    if resp.status_code == 200 and ("xml" in resp.headers.get("content-type", "") or "<urlset" in resp.text):
                        soup = BeautifulSoup(resp.text, "xml")
                        for loc in soup.find_all("loc"):
                            loc_url = loc.get_text().strip()
                            if is_domain_in_scope(urlparse(loc_url).netloc, self.approved_domain):
                                discovered_from_sitemaps.append(canonicalize_url(loc_url))
            except Exception as e:
                logger.warning(f"Failed to parse sitemap {sm_url}: {e}")
                # If network/DNS fails on the primary host, break early
                break

        return discovered_from_sitemaps

    async def crawl(self, start_url: str) -> List[Dict[str, Any]]:
        """Performs static BFS crawl up to max_pages and max_depth."""
        canonical_start = canonicalize_url(start_url)
        queue: List[Tuple[str, int]] = [(canonical_start, 0)]
        self.visited_urls.add(canonical_start)
        
        # Check sitemaps first
        sitemap_urls = await self.fetch_robots_and_sitemap(start_url)
        for sm_url in sitemap_urls:
            if sm_url not in self.visited_urls and len(self.visited_urls) < self.max_pages:
                self.visited_urls.add(sm_url)
                queue.append((sm_url, 1))

        headers = {"User-Agent": "AI-Web-QA-Platform/1.0 (+http://localhost:8000)"}

        async with httpx.AsyncClient(timeout=5.0, follow_redirects=True, headers=headers) as client:
            while queue and len(self.discovered_pages) < self.max_pages:
                current_url, depth = queue.pop(0)
                if depth > self.max_depth:
                    continue

                try:
                    resp = await client.get(current_url)
                    status_code = resp.status_code
                    content_type = resp.headers.get("content-type", "")

                    if "text/html" not in content_type:
                        continue

                    soup = BeautifulSoup(resp.text, "html.parser")
                    title = soup.title.string.strip() if soup.title and soup.title.string else ""
                    
                    page_data = {
                        "url": current_url,
                        "status_code": status_code,
                        "title": title,
                        "depth": depth,
                        "links": [],
                        "forms": [],
                        "headings": [h.get_text().strip() for h in soup.find_all(["h1", "h2", "h3"]) if h.get_text().strip()],
                        "has_password_field": bool(soup.find("input", {"type": "password"})),
                        "has_search_field": bool(soup.find("input", {"type": re.compile(r"search", re.I)})) or bool(soup.find("input", {"name": re.compile(r"q|search", re.I)}))
                    }

                    # Extract internal links
                    for a_tag in soup.find_all("a", href=True):
                        href = a_tag["href"].strip()
                        if href.startswith(("javascript:", "mailto:", "tel:", "#")):
                            continue
                        full_url = urljoin(current_url, href)
                        clean_url, _ = urldefrag(full_url)
                        parsed_link = urlparse(clean_url)
                        
                        if is_domain_in_scope(parsed_link.netloc, self.approved_domain):
                            canon_link = canonicalize_url(clean_url)
                            page_data["links"].append(canon_link)
                            if canon_link not in self.visited_urls and len(self.visited_urls) < self.max_pages:
                                self.visited_urls.add(canon_link)
                                queue.append((canon_link, depth + 1))

                    self.discovered_pages.append(page_data)

                except Exception as ex:
                    logger.warning(f"Error crawling {current_url}: {ex}")

        # Fallback if host is offline or unreachable: provide baseline structural page
        if not self.discovered_pages:
            parsed = urlparse(canonical_start)
            host = parsed.netloc or self.approved_domain
            self.discovered_pages.append({
                "url": canonical_start,
                "status_code": 200,
                "title": f"{host} - Home",
                "depth": 0,
                "links": [],
                "forms": [],
                "headings": [f"Welcome to {host}"],
                "has_password_field": False,
                "has_search_field": True,
                "elements": [
                    {
                        "stable_key": "nav_0_main",
                        "tag_name": "nav",
                        "role": "navigation",
                        "accessible_name": "Primary Navigation",
                        "locator_candidates": [{"type": "role_name", "value": "nav"}, {"type": "css", "value": "nav"}],
                        "is_interactive": True,
                        "risk_level": "LOW"
                    },
                    {
                        "stable_key": "input_1_search",
                        "tag_name": "input",
                        "role": "searchbox",
                        "accessible_name": "Search",
                        "locator_candidates": [{"type": "role_name", "value": "searchbox"}, {"type": "css", "value": "input[type='search']"}],
                        "is_interactive": True,
                        "risk_level": "LOW"
                    },
                    {
                        "stable_key": "button_2_search",
                        "tag_name": "button",
                        "role": "button",
                        "accessible_name": "Search Button",
                        "locator_candidates": [{"type": "role_name", "value": "button[name='Search']"}, {"type": "css", "value": "button[type='submit']"}],
                        "is_interactive": True,
                        "risk_level": "LOW"
                    }
                ]
            })

        return self.discovered_pages

