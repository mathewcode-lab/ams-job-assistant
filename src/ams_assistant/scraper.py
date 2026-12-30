"""Reads the AMS job portal with Playwright (a real browser, because the site uses JavaScript).

The selectors and the URL are the only parts that can break when the AMS site changes.
"""
from __future__ import annotations

import asyncio
import re
from urllib.parse import quote

from .models import Job

BASE_URL = (
    "https://jobs.ams.at/public/emps/jobs?query={query}&location={postcode}&locationId="
    "&JOB_OFFER_TYPE=SB_WKO&JOB_OFFER_TYPE=IJ&JOB_OFFER_TYPE=BA&JOB_OFFER_TYPE=BZ&JOB_OFFER_TYPE=TN"
)
JOB_ID = re.compile(r"/public/emps/jobs/([0-9a-f\-]{36})")
ORDER_NUMBER = re.compile(r"(Auftragsnummer|Order number)\s*:?\s*(\d{5,10})", re.I)


async def _links_on_page(page) -> dict[str, str]:
    hrefs = await page.eval_on_selector_all(
        'a[href*="/public/emps/jobs/"]', "els => els.map(e => e.href)")
    found = {}
    for href in hrefs:
        m = JOB_ID.search(href)
        if m:
            found[m.group(1)] = href
    return found


async def _go_to_next(page, number: int) -> bool:
    candidates = [
        page.get_by_role("link", name=str(number), exact=True),
        page.get_by_role("button", name=str(number), exact=True),
        page.get_by_role("link", name=re.compile(r"nächste|naechste|next|›|»", re.I)),
        page.get_by_role("button", name=re.compile(r"nächste|naechste|next|›|»", re.I)),
    ]
    for locator in candidates:
        if await locator.count() > 0:
            try:
                await locator.first.click()
                await page.wait_for_timeout(1500)
                return True
            except Exception:
                continue
    return False


async def collect_links(page, postcode: str, query: str, max_pages: int) -> dict[str, str]:
    """All job links for one place and one search word (all result pages)."""
    for attempt in range(1, 4):            # the portal is sometimes slow: retry
        try:
            await page.goto(BASE_URL.format(query=quote(query), postcode=postcode), timeout=45_000)
            break
        except Exception:
            await page.wait_for_timeout(5000 * attempt)
    else:
        return {}
    await page.wait_for_timeout(2500)

    single = JOB_ID.search(page.url)       # the portal jumps straight to the job if there is 1 result
    if single:
        return {single.group(1): page.url}

    result: dict[str, str] = {}
    for number in range(1, max_pages + 1):
        found = await _links_on_page(page)
        new = {k: v for k, v in found.items() if k not in result}
        result.update(new)
        if not found or (not new and number > 1):
            break
        if not await _go_to_next(page, number + 1):
            break
    return result


async def fetch_job(context, semaphore: asyncio.Semaphore, job_id: str, url: str) -> Job | None:
    """Opens one ad and returns its data. Returns None if the page did not load (dead ad)."""
    async with semaphore:
        page = await context.new_page()
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
            await page.wait_for_selector("h1", timeout=8000)
            await page.wait_for_timeout(400)
            text = await page.inner_text("body")
            title_full = (await page.locator("h1").first.inner_text(timeout=1500)).strip()
            mailtos = await page.eval_on_selector_all(
                'a[href^="mailto:"]',
                "els => els.map(e => e.getAttribute('href').replace('mailto:','').split('?')[0])")
            links = await page.eval_on_selector_all(
                'a[href^="http"]', "els => els.map(e => [e.href, (e.innerText||'').trim()])")
            order = ORDER_NUMBER.search(text)
            return Job(job_id=job_id, url=url, title=title_full.split("\n")[0].strip(),
                       order_number=order.group(2) if order else "", text=text,
                       mailtos=mailtos, links=[tuple(x) for x in links])
        except Exception:
            return None
        finally:
            await page.close()
