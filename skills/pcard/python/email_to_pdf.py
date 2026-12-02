#!/usr/bin/env python3
"""Turn a receipt that IS the email (no attachment) into a PDF, using the email's own HTML.

Usage:
  email_to_pdf.py --json <saved get_thread result.json> --message <message id> --out "<receipt.pdf>"
  email_to_pdf.py --html <body.html> --from "..." --to "..." --date "..." --subject "..." --out "<receipt.pdf>"

The body is used exactly as the vendor sent it; this script only adds a header block (From / To /
Date / Subject), like Gmail's print view, and prints with the installed Google Chrome (or Microsoft Edge) in headless mode. Works on Mac, Windows, Linux.
Never feed this a retyped or summarized body - a receipt must be the original content.
"""
import argparse
import html
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

def find_browser():
    """Google Chrome or Microsoft Edge (both can print to PDF headless) on Mac, Windows or Linux."""
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ]
    for base in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), os.environ.get("LOCALAPPDATA")):
        if base:
            candidates += [os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"),
                           os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe")]
    for p in candidates:
        if os.path.isfile(p):
            return p
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "chrome", "msedge"):
        p = shutil.which(name)
        if p:
            return p
    sys.exit("Could not find Google Chrome or Microsoft Edge. Ask the user to open the email, "
             "print it (Cmd+P / Ctrl+P) and choose Save as PDF instead.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json"); ap.add_argument("--message")
    ap.add_argument("--html")
    ap.add_argument("--from", dest="sender", default="")
    ap.add_argument("--to", default=""); ap.add_argument("--date", default=""); ap.add_argument("--subject", default="")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    if a.json:
        thread = json.load(open(a.json))
        msgs = thread.get("messages", [])
        msg = next((m for m in msgs if m["id"] == a.message), None) if a.message else (msgs[0] if len(msgs) == 1 else None)
        if msg is None:
            sys.exit("Message not found; ids: " + ", ".join(m["id"] for m in msgs))
        body = msg.get("htmlBody") or msg.get("html_body")
        if not body:
            body = "<pre style='white-space:pre-wrap;font-family:Arial'>" + html.escape(msg.get("plaintextBody", "")) + "</pre>"
        sender, date, subject = msg.get("sender", ""), msg.get("date", ""), msg.get("subject", "")
        to = ", ".join(msg.get("toRecipients", []))
    elif a.html:
        body = open(a.html, encoding="utf-8", errors="replace").read()
        sender, to, date, subject = a.sender, a.to, a.date, a.subject
    else:
        sys.exit(__doc__)

    if os.path.exists(a.out):
        sys.exit(f"{a.out} already exists - not overwriting.")
    header = (
        "<div style='font-family:Arial,sans-serif;font-size:12px;border-bottom:1px solid #999;"
        "padding-bottom:8px;margin-bottom:12px'>"
        f"<div style='font-size:16px;font-weight:bold'>{html.escape(subject)}</div>"
        f"<div><b>From:</b> {html.escape(sender)}</div><div><b>To:</b> {html.escape(to)}</div>"
        f"<div><b>Date:</b> {html.escape(date)}</div></div>"
    )
    page = f"<!doctype html><html><head><meta charset='utf-8'></head><body>{header}{body}</body></html>"
    with tempfile.TemporaryDirectory() as td:
        src = os.path.join(td, "email.html")
        with open(src, "w", encoding="utf-8") as f:
            f.write(page)
        # Chrome writes the PDF and then sometimes fails to exit, so wait for the file
        # to appear and stop growing, then stop Chrome ourselves.
        tmp_pdf = os.path.join(td, "out.pdf")
        proc = subprocess.Popen([find_browser(), "--headless=new", "--disable-gpu", "--no-first-run",
                                 "--disable-extensions", "--no-pdf-header-footer",
                                 f"--user-data-dir={os.path.join(td, 'profile')}",
                                 f"--print-to-pdf={tmp_pdf}", pathlib.Path(src).as_uri()],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        last, stable, deadline = -1, 0, time.time() + 90
        while time.time() < deadline and stable < 3 and proc.poll() is None:
            time.sleep(0.5)
            size = os.path.getsize(tmp_pdf) if os.path.exists(tmp_pdf) else -1
            stable = stable + 1 if size > 0 and size == last else 0
            last = size
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(10)
            except subprocess.TimeoutExpired:
                proc.kill()
        if not os.path.exists(tmp_pdf) or os.path.getsize(tmp_pdf) == 0:
            sys.exit("Chrome did not produce a PDF. Ask the user to print the email to PDF from Gmail instead.")
        shutil.copyfile(tmp_pdf, a.out)
    print("Wrote", a.out)


if __name__ == "__main__":
    main()
