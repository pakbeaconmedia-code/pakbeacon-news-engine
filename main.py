"""PakBeacon Media RSS-to-Blogger publisher.

Publishes RSS headlines and original-source links only. It does not copy full
articles, publisher images, or translate between Urdu and English.
"""

import email.utils
import html
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests

BLOG_ID = os.getenv("BLOGGER_BLOG_ID", "").strip()
CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()
CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
REFRESH_TOKEN = os.getenv("GOOGLE_REFRESH_TOKEN", "").strip()
FEEDS_FILE = "feeds.json"
STATE_FILE = "published.json"
MAX_PER_RUN = max(1, int(os.getenv("MAX_POSTS_PER_RUN", "10")))
USER_AGENT = "PakBeaconMediaNewsBot/1.0 (+https://pakbeaconmedia.blogspot.com/)"

KEYWORDS = {
    "Politics": ["politic", "election", "parliament", "government", "minister", "pti", "pml", "ppp", "assembly", "حکومت", "سیاست", "انتخابات", "پارلیمنٹ", "وزیر", "اسمبلی", "تحریک انصاف", "مسلم لیگ", "پیپلز پارٹی"],
    "Crime & Courts": ["court", "supreme court", "high court", "case", "police", "arrest", "crime", "murder", "verdict", "عدالت", "سپریم کورٹ", "ہائی کورٹ", "مقدمہ", "پولیس", "گرفتار", "جرم", "قتل", "فیصلہ"],
    "Sports": ["cricket", "football", "hockey", "match", "pakistan team", "tournament", "پی ایس ایل", "کرکٹ", "فٹبال", "ہاکی", "میچ", "قومی ٹیم", "کھیل"],
    "Entertainment": ["drama", "film", "movie", "actor", "actress", "celebrity", "singer", "showbiz", "ڈرامہ", "فلم", "اداکار", "اداکارہ", "گلوکار", "شوبز"],
    "Business": ["business", "economy", "market", "rupee", "stock", "inflation", "exports", "معیشت", "کاروبار", "مہنگائی", "روپیہ", "برآمدات", "اسٹاک"],
    "Technology": ["technology", "tech", "artificial intelligence", " AI ", "science", "research", "ٹیکنالوجی", "سائنس", "تحقیق"],
}


def clean_text(value: str) -> str:
    value = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", value or "")
    value = re.sub(r"<[^>]+>", " ", value)
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()


def child_text(element, names):
    for name in names:
        child = element.find(name)
        if child is not None:
            text = "".join(child.itertext()).strip()
            if text:
                return text
    return ""


def parse_feed(url: str):
    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=30)
    response.raise_for_status()
    root = ET.fromstring(response.content)
    records = []

    # RSS / RDF feeds
    for item in root.findall(".//item"):
        title = child_text(item, ["title"])
        link = child_text(item, ["link"])
        summary = child_text(item, ["description"])
        published = child_text(item, ["pubDate", "date"])
        guid = child_text(item, ["guid"]) or link
        if title and link:
            records.append({"title": clean_text(title), "link": link.strip(),
                            "summary": clean_text(summary), "published": published,
                            "guid": guid.strip()})

    # Atom feeds
    if not records:
        ns = {"a": "http://www.w3.org/2005/Atom"}
        for entry in root.findall(".//a:entry", ns):
            title = entry.findtext("a:title", default="", namespaces=ns)
            link = ""
            for link_node in entry.findall("a:link", ns):
                if link_node.attrib.get("rel", "alternate") == "alternate":
                    link = link_node.attrib.get("href", "")
                    break
            summary = entry.findtext("a:summary", default="", namespaces=ns)
            if not summary:
                summary = entry.findtext("a:content", default="", namespaces=ns)
            published = entry.findtext("a:published", default="", namespaces=ns)
            if not published:
                published = entry.findtext("a:updated", default="", namespaces=ns)
            if title and link:
                records.append({"title": clean_text(title), "link": link.strip(),
                                "summary": clean_text(summary), "published": published,
                                "guid": link.strip()})
    return records


def parse_date(value: str):
    if not value:
        return datetime.max.replace(tzinfo=timezone.utc)
    try:
        parsed = email.utils.parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except Exception:
        pass
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except Exception:
        return datetime.max.replace(tzinfo=timezone.utc)


def is_valid_http_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


def passes_feed_filter(item, feed):
    required = feed.get("require_any", [])
    if not required:
        return True
    text = (item.get("title", "") + " " + item.get("summary", "")).casefold()
    return any(term.casefold() in text for term in required)


def category_for(title, summary, default):
    text = (title + " " + summary).casefold()
    for category, words in KEYWORDS.items():
        if any(word.casefold() in text for word in words):
            return category
    return default or "Pakistan"


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict) and isinstance(data.get("seen"), list):
            return data
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return {"seen": []}


def get_access_token():
    if not all([BLOG_ID, CLIENT_ID, CLIENT_SECRET, REFRESH_TOKEN]):
        raise RuntimeError("Missing one or more GitHub Actions secrets: BLOGGER_BLOG_ID, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REFRESH_TOKEN")
    response = requests.post(
        "https://oauth2.googleapis.com/token",
        data={"client_id": CLIENT_ID, "client_secret": CLIENT_SECRET,
              "refresh_token": REFRESH_TOKEN, "grant_type": "refresh_token"},
        timeout=30,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"Google token refresh failed ({response.status_code}): {response.text[:400]}")
    token = response.json().get("access_token")
    if not token:
        raise RuntimeError("Google did not return an access token. Check the OAuth refresh token and client secrets.")
    return token


def publish_post(access_token, item):
    title = item["title"][:150]
    source = item["source"]
    link = item["link"]
    category = item["category"]
    language = item["language"]
    published = item.get("published", "")

    # Intentionally only share the headline, publisher name, and link.
    # This avoids copying full articles, photos, or publisher-written excerpts.
    content = f"""
    <div class=\"pakbeacon-news-item\">
      <p>This news headline was collected from the publisher's public RSS feed.</p>
      <p><strong>Publisher:</strong> {html.escape(source)}</p>
      <p><strong>Category:</strong> {html.escape(category)}</p>
      <p><strong>Language:</strong> {html.escape(language)}</p>
      {f'<p><strong>Published:</strong> {html.escape(published)}</p>' if published else ''}
      <p><a href=\"{html.escape(link, quote=True)}\" target=\"_blank\" rel=\"nofollow noopener\">Read the full report at the original publisher</a></p>
      <p><small>PakBeacon Media links to the original publisher. Please visit the source for full details and updates.</small></p>
    </div>
    """
    labels = list(dict.fromkeys([category, language, "Pakistan News", source]))
    endpoint = f"https://www.googleapis.com/blogger/v3/blogs/{BLOG_ID}/posts/"
    response = requests.post(
        endpoint,
        headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
        json={"kind": "blogger#post", "title": title, "content": content, "labels": labels},
        timeout=30,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"Blogger API {response.status_code}: {response.text[:400]}")
    return response.json().get("url", "")


def main():
    state = load_state()
    seen = set(state.get("seen", []))
    try:
        with open(FEEDS_FILE, encoding="utf-8") as handle:
            feeds = json.load(handle)
    except Exception as exc:
        raise RuntimeError(f"Could not read {FEEDS_FILE}: {exc}")

    candidates = []
    candidate_links = set()
    feed_errors = 0
    successful_feeds = 0
    for feed in feeds:
        try:
            items = parse_feed(feed["url"])
            successful_feeds += 1
            for item in items:
                link = item.get("link", "").strip()
                title = item.get("title", "").strip()
                if not title or not is_valid_http_url(link) or link in seen or link in candidate_links:
                    continue
                if not passes_feed_filter(item, feed):
                    continue
                candidate_links.add(link)
                item["source"] = feed["name"]
                item["language"] = feed.get("language", "English")
                item["category"] = category_for(title, item.get("summary", ""), feed.get("default_category", "Pakistan"))
                candidates.append(item)
        except Exception as exc:
            feed_errors += 1
            print(f"FEED ERROR [{feed.get('name', 'Unknown')}]: {exc}")

    if successful_feeds == 0 and feeds:
        raise RuntimeError("Every RSS feed failed. Check the feed URLs or try again later.")

    # Publish older unseen items first so the first run can catch up gradually.
    candidates.sort(key=lambda item: parse_date(item.get("published", "")))
    candidates = candidates[:MAX_PER_RUN]

    if not candidates:
        print(f"No new Pakistan news items. Feeds working: {successful_feeds}; feed errors: {feed_errors}.")
        return

    access_token = get_access_token()
    published_count = 0
    failed_count = 0
    for item in candidates:
        try:
            post_url = publish_post(access_token, item)
            seen.add(item["link"])
            published_count += 1
            print(f"PUBLISHED: {item['title']} -> {post_url}")
            time.sleep(1)
        except Exception as exc:
            failed_count += 1
            print(f"PUBLISH ERROR [{item['title']}]: {exc}")

    state["seen"] = sorted(seen)[-12000:]
    with open(STATE_FILE, "w", encoding="utf-8") as handle:
        json.dump(state, handle, ensure_ascii=False, indent=2)

    print(f"Finished. Published: {published_count}; publish errors: {failed_count}; feed errors: {feed_errors}.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"FATAL ERROR: {error}", file=sys.stderr)
        sys.exit(1)
