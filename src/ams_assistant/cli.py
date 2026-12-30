"""Command line: ams-assistant find | apply | report"""
from __future__ import annotations

import argparse
import asyncio
import sys
from collections import Counter
from datetime import datetime

from . import __version__, emailer, pipeline, storage
from .config import ConfigError, load_config


def cmd_find(cfg, _args) -> int:
    summary = asyncio.run(pipeline.find_jobs(cfg))
    print("\nNew ads by result:", dict(summary) or "none")
    print(f"Saved in {storage.jobs_path(cfg.data_dir)}")
    return 0


def cmd_apply(cfg, args) -> int:
    allowed = max(cfg.daily_limit - pipeline.sent_today(cfg), 0)
    batch = pipeline.prepare_applications(cfg, limit=allowed)
    print(f"{len(batch)} applications are ready (daily limit {cfg.daily_limit}, "
          f"{cfg.daily_limit - allowed} already sent today).\n")
    for row, msg, repeat in batch:
        tag = " [repeat]" if repeat else ""
        print(f"  {row['email']:<40} {row['title'][:45]}  -> CV profile '{row['profile']}'{tag}")

    if not args.send:
        print("\nPREVIEW ONLY: nothing was sent. Add --send to send these emails.")
        return 0
    if not cfg.send_enabled:
        print("\nSending is switched off. Set enabled = true in the [send] section of config.toml first.")
        return 1
    if not batch:
        return 0
    try:
        for profile in cfg.profiles:
            emailer.validate_pdf(profile.cv)          # stop BEFORE sending if any CV is broken
    except emailer.CvError as err:
        print("\nSTOP:", err)
        return 1

    log_rows = []
    try:
        for (row, _msg, _repeat), sent_msg in zip(batch, emailer.send_messages(cfg, [m for _, m, _ in batch])):
            print("SENT to", sent_msg["To"])
            log_rows.append({"date": datetime.now().strftime("%Y-%m-%d %H:%M"), "status": "SENT",
                             "title": row["title"], "order_number": row["order_number"],
                             "email": row["email"], "profile": row["profile"], "url": row["url"]})
    finally:
        storage.append_rows(storage.log_path(cfg.data_dir), storage.LOG_COLUMNS, log_rows)
    return 0


def cmd_report(cfg, _args) -> int:
    rows = storage.read_rows(storage.jobs_path(cfg.data_dir))
    if not rows:
        print("No data yet. Run:  ams-assistant find")
        return 0
    print(f"{len(rows)} ads evaluated\n")
    print("By result:")
    for status, n in Counter(r["status"] for r in rows).most_common():
        print(f"  {status:<11} {n}")
    print("\nTop reasons for skipping:")
    for reason, n in Counter(r["reason"] for r in rows if r["status"] == "SKIP").most_common(8):
        print(f"  {n:>4}  {reason}")
    with_b = sum(1 for r in rows if r["license_hits"])
    print(f"\nAds that mention a class B licence: {with_b} ({100 * with_b // len(rows)}%)")
    print("\nAds per CV profile (relevant ads only):")
    for profile, n in Counter(r["profile"] for r in rows if r["profile"]).most_common():
        print(f"  {profile:<14} {n}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ams-assistant", description="Careful job-search assistant for the AMS portal.")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--config", default="config.toml", help="path to your private config file")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("find", help="search the portal and evaluate new ads")
    p_apply = sub.add_parser("apply", help="preview (default) or send applications")
    p_apply.add_argument("--send", action="store_true", help="really send the emails")
    sub.add_parser("report", help="statistics about the ads that were found")
    args = parser.parse_args(argv)

    try:
        cfg = load_config(args.config)
    except ConfigError as err:
        print("Config problem:", err)
        return 2
    return {"find": cmd_find, "apply": cmd_apply, "report": cmd_report}[args.command](cfg, args)


if __name__ == "__main__":
    sys.exit(main())
