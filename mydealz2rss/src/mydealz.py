import json
import time
from datetime import UTC, datetime

import requests
from bs4 import BeautifulSoup
from feedgen.feed import FeedGenerator

HEADERS = {"User-Agent": "Mozilla/5.0"}


def fetch_deals(url):
    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"Request error: {e}. Will retry later.")
        return []

    soup = BeautifulSoup(response.content, "html.parser")
    deals = []
    category_by_type = {"Deal": "deals", "Voucher": "gutscheine"}

    for data_elem in soup.select("[data-vue3]"):
        try:
            vue_data = json.loads(data_elem.get("data-vue3", ""))
        except json.JSONDecodeError as e:
            print(f"Thread data parsing error: {e}")
            continue
        props = vue_data.get("props") if isinstance(vue_data, dict) else None
        thread = props.get("thread") if isinstance(props, dict) else None
        if not isinstance(thread, dict):
            continue

        title = str(thread.get("title") or "").strip()
        thread_id = str(thread.get("threadId") or "").strip()
        title_slug = str(thread.get("titleSlug") or "").strip()
        category = category_by_type.get(thread.get("type"))
        if not title or not thread_id or not title_slug or not category:
            continue

        price = thread.get("price")
        price = price if price is not None else "k.A."
        old_price = thread.get("nextBestPrice")
        old_price = old_price if old_price is not None else "k.A."
        temperature_value = thread.get("temperature")
        temperature = (
            round(temperature_value)
            if isinstance(temperature_value, (int, float))
            else "k.A."
        )
        percentage = "k.A."
        if price != "k.A." and old_price != "k.A.":
            try:
                price_val = float(str(price).replace(",", "."))
                old_price_val = float(str(old_price).replace(",", "."))
                if price_val > 0 and old_price_val > 0:
                    percentage = int(
                        round((old_price_val - price_val) / old_price_val * 100, 0)
                    )
            except (ValueError, TypeError):
                pass

        main_image = thread.get("mainImage") or {}
        image_url = ""
        if main_image.get("path") and main_image.get("name"):
            image_url = (
                f"https://static.mydealz.de/{main_image['path']}/"
                f"{main_image['name']}.{main_image.get('ext', '')}"
            )

        merchant_data = thread.get("merchant") or {}
        merchant = merchant_data.get("merchantName", "k.A.")
        user_data = thread.get("user") or {}
        user = user_data.get("username", "k.A.")
        description = thread.get("listCardDescription") or ""
        summary = f'<img src="{image_url}" width="300"><br>' if image_url else ""
        summary += (
            f"<strong>Temperatur:</strong> {temperature}°<br>"
            f"<strong>Preis:</strong> {price}€ | "
            f"<s>{old_price}€</s> | -{percentage}%<br>"
            f"<strong>Händler:</strong> {merchant} | "
            f"<strong>Autor:</strong> {user}<br><br>"
            f"<strong>Beschreibung:</strong> {description}<br>"
        )

        deals.append(
            {
                "title": title,
                "link": f"https://www.mydealz.de/{category}/{title_slug}-{thread_id}",
                "summary": summary,
                "image": image_url,
                "pubDate": datetime.fromtimestamp(thread.get("publishedAt", 0), UTC),
            }
        )

    return deals


def generate_rss(deals):
    fg = FeedGenerator()
    fg.title("mydealz2rss")
    fg.link(href="https://www.mydealz.de", rel="alternate")
    fg.description("Enthält alle Deals der mydealz.de Startseite.")
    fg.language("de")

    for deal in deals:
        fe = fg.add_entry()
        fe.title(deal["title"])
        fe.guid(deal["link"], True)
        fe.link(href=deal["link"])
        fe.description(deal["summary"])
        fe.pubDate(deal["pubDate"])

        if "image" in deal:
            fe.enclosure(deal["image"], 0, "image/jpeg")

    fg.rss_file("/homeassistant/www/mydealz.xml", pretty=True)


if __name__ == "__main__":
    while True:
        try:
            print("Fetching deals of mydealz main page ...")
            deals_main = fetch_deals("https://www.mydealz.de/")
            if deals_main:
                generate_rss(deals_main)
                print(
                    f"Fetched {len(deals_main)} deals. RSS feed generated. "
                    "Now sleeping for 10 minutes ..."
                )
            else:
                print("No deals fetched this run. Will retry after sleep.")
        except (requests.RequestException, OSError, ValueError, TypeError) as e:
            print(f"Unhandled error: {e}. Will retry after sleep.")
        time.sleep(600)
