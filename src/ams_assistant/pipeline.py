"""The two main workflows: find jobs, and prepare/send applications."""
from __future__ import annotations

import asyncio
from collections import Counter
from datetime import datetime

from . import emailer, storage
from .config import Config
from .cv_picker import pick_profile
from .filters import evaluate_job


async def find_jobs(cfg: Config, log=print) -> Counter:
    """Searches every place and keyword, reads each NEW ad, and saves the decisions."""
    from playwright.async_api import async_playwright     # imported here so tests need no browser

    from .scraper import collect_links, fetch_job

    known = storage.known_job_ids(cfg.data_dir)
    summary: Counter = Counter()

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        context = await browser.new_context()
        await context.route("**/*", lambda r: r.abort()
                            if r.request.resource_type in ("image", "font", "media") else r.continue_())

        links: dict[str, str] = {}
        page = await context.new_page()
        for postcode in cfg.postcodes:
            queries = list(cfg.keywords) + ([""] if cfg.scan_all else [])
            for query in queries:
                found = await collect_links(page, postcode, query, cfg.max_pages)
                links.update(found)
                log(f"{postcode} '{query or 'ALL JOBS'}': {len(found)} ads")
        await page.close()

        todo = {i: u for i, u in links.items() if i not in known}
        log(f"{len(links)} ads found, {len(todo)} are new")

        semaphore = asyncio.Semaphore(cfg.parallel)
        jobs = await asyncio.gather(*[fetch_job(context, semaphore, i, u) for i, u in todo.items()])
        await browser.close()

    rows = []
    for job in filter(None, jobs):
        decision = evaluate_job(job, cfg.profiles)
        summary[decision.status] += 1
        rows.append({
            "job_id": job.job_id, "url": job.url, "title": job.title,
            "order_number": job.order_number, "status": decision.status, "reason": decision.reason,
            "profile": decision.profile, "email": decision.email,
            "license_hits": ", ".join(decision.license_hits),
            "online_links": " | ".join(decision.online_links),
            "found_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
    storage.append_rows(storage.jobs_path(cfg.data_dir), storage.JOB_COLUMNS, rows)
    return summary


def prepare_applications(cfg: Config, limit: int | None = None, now: datetime | None = None):
    """Returns [(row, message, is_repeat)] for READY jobs that are allowed to be emailed now."""
    now = now or datetime.now()
    history = storage.send_history(cfg.data_dir)
    done_urls = {r["url"] for r in storage.read_rows(storage.log_path(cfg.data_dir))}
    batch = []
    used_now: set[str] = set()

    for row in storage.read_rows(storage.jobs_path(cfg.data_dir)):
        if limit is not None and len(batch) >= limit:
            break
        if row["status"] != "READY" or row["url"] in done_urls:
            continue
        address = row["email"].lower()
        if address in used_now:
            continue
        if emailer.address_blocked(history, address, resend_after_days=cfg.resend_after_days,
                                   max_per_address=cfg.max_per_address, now=now):
            continue
        profile = pick_profile(row["title"], cfg.profiles)
        if profile is None:
            continue
        message = emailer.build_message(cfg, profile, row["title"], row["order_number"],
                                        row["email"], repeat=bool(history.get(address)))
        batch.append((row, message, bool(history.get(address))))
        used_now.add(address)
    return batch


def sent_today(cfg: Config, now: datetime | None = None) -> int:
    today = (now or datetime.now()).strftime("%Y-%m-%d")
    return sum(1 for r in storage.read_rows(storage.log_path(cfg.data_dir))
               if r["status"] == "SENT" and r["date"].startswith(today))
