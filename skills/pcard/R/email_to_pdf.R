# =============================================================================
# email_to_pdf.R
#
# What it does
#   Turns a receipt that IS the email (no attachment) into a PDF, using the
#   email's own HTML. R translation of python/email_to_pdf.py; same arguments.
#
#   The body is used exactly as the vendor sent it. This script only adds a
#   header block (From / To / Date / Subject), like Gmail's print view, and
#   prints it with the installed Google Chrome (or Microsoft Edge) in
#   "headless" mode (the browser runs invisibly, prints, and closes).
#   Works on Mac, Windows and Linux.
#   Never feed this a retyped or summarized body: a receipt must be the
#   original content.
#
# How to run (from a terminal)
#   From a saved Gmail get_thread result:
#     Rscript email_to_pdf.R --json thread.json --message <message id> --out "receipts/09-02 Example 45.14.pdf"
#   From a saved HTML body:
#     Rscript email_to_pdf.R --html body.html --from "Example Store <orders@example.com>" \
#       --to "you@example.edu" --date "Tue, 1 Sep 2026" --subject "Your order" --out "receipt.pdf"
#   Rscript email_to_pdf.R --help
#
#   It refuses to overwrite an existing --out file.
#
# Packages
#   jsonlite (reads the saved thread), processx (starts and stops the browser)
# =============================================================================

usage_email_to_pdf <- 'Turn a receipt that IS the email (no attachment) into a PDF, using the email\'s own HTML.

Usage:
  Rscript email_to_pdf.R --json <saved get_thread result.json> --message <message id> --out "<receipt.pdf>"
  Rscript email_to_pdf.R --html <body.html> --from "..." --to "..." --date "..." --subject "..." --out "<receipt.pdf>"

The body is used exactly as the vendor sent it; this script only adds a header block (From / To /
Date / Subject), like Gmail\'s print view, and prints with the installed Google Chrome (or Microsoft Edge) in headless mode. Works on Mac, Windows, Linux.
Never feed this a retyped or summarized body - a receipt must be the original content.'

check_packages <- function(pkgs) {
  missing <- pkgs[!vapply(pkgs, requireNamespace, logical(1), quietly = TRUE)]
  if (length(missing) > 0) {
    cat("This script needs R package(s) that are not installed: ",
        paste(missing, collapse = ", "), "\n",
        "Install them once with:\n  install.packages(c(",
        paste0('"', missing, '"', collapse = ", "), "))\n",
        sep = "", file = stderr())
    quit(status = 1, save = "no")
  }
}

exit_with_message <- function(msg, status = 1) {
  cat(msg, "\n", sep = "", file = stderr())
  quit(status = status, save = "no")
}

check_packages(c("jsonlite", "processx"))


# ---- Reading the command line ------------------------------------------------

# Accepts "--name value" and "--name=value", like Python's argparse.
# Wrong or missing options stop with exit status 2, as argparse does.
OPTIONS <- c("--json", "--message", "--html", "--from", "--to", "--date", "--subject", "--out")

read_options <- function(args) {
  opts <- list(json = NULL, message = NULL, html = NULL,
               from = "", to = "", date = "", subject = "", out = NULL)
  short_usage <- paste("usage: email_to_pdf.R [-h] [--json JSON] [--message MESSAGE] [--html HTML]",
                       "[--from SENDER] [--to TO] [--date DATE] [--subject SUBJECT] --out OUT")
  i <- 1
  while (i <= length(args)) {
    a <- args[i]
    if (a %in% c("--help", "-h")) {
      cat(usage_email_to_pdf, "\n", sep = "")
      quit(status = 0, save = "no")
    }
    if (grepl("=", a, fixed = TRUE) && sub("=.*", "", a) %in% OPTIONS) {
      key <- sub("=.*", "", a)
      value <- sub("^[^=]*=", "", a)
      i <- i + 1
    } else if (a %in% OPTIONS) {
      key <- a
      if (i == length(args)) {
        exit_with_message(paste0(short_usage, "\nemail_to_pdf.R: error: argument ", a,
                                 ": expected one argument"), status = 2)
      }
      value <- args[i + 1]
      i <- i + 2
    } else {
      exit_with_message(paste0(short_usage, "\nemail_to_pdf.R: error: unrecognized arguments: ",
                               paste(args[i:length(args)], collapse = " ")), status = 2)
    }
    opts[[sub("^--", "", key)]] <- value
  }
  if (is.null(opts$out)) {
    exit_with_message(paste0(short_usage, "\nemail_to_pdf.R: error: the following arguments ",
                             "are required: --out"), status = 2)
  }
  opts
}


# ---- Helpers -----------------------------------------------------------------

# Make text safe to place inside HTML (same as Python's html.escape):
# & < > " ' become &amp; &lt; &gt; &quot; &#x27;
html_escape <- function(x) {
  x <- gsub("&", "&amp;", x, fixed = TRUE)
  x <- gsub("<", "&lt;", x, fixed = TRUE)
  x <- gsub(">", "&gt;", x, fixed = TRUE)
  x <- gsub("\"", "&quot;", x, fixed = TRUE)
  gsub("'", "&#x27;", x, fixed = TRUE)
}

# A value from the saved message, or "" when it is missing or empty.
field <- function(msg, name) {
  v <- msg[[name]]
  if (is.null(v) || length(v) == 0) "" else as.character(v)
}

# Find Google Chrome or Microsoft Edge (both can print to PDF headless)
# on Mac, Windows or Linux.
find_browser <- function() {
  candidates <- c("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                  "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")
  for (base in Sys.getenv(c("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"))) {
    if (nzchar(base)) {
      candidates <- c(candidates,
                      file.path(base, "Google", "Chrome", "Application", "chrome.exe"),
                      file.path(base, "Microsoft", "Edge", "Application", "msedge.exe"))
    }
  }
  for (p in candidates) {
    if (file.exists(p) && !dir.exists(p)) return(p)
  }
  for (name in c("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                 "microsoft-edge", "chrome", "msedge")) {
    p <- Sys.which(name)
    if (nzchar(p)) return(unname(p))
  }
  exit_with_message(paste0("Could not find Google Chrome or Microsoft Edge. Ask the user to open ",
                           "the email, print it (Cmd+P / Ctrl+P) and choose Save as PDF instead."))
}

# Turn a file path into a file:/// web address (spaces become %20, etc.).
file_uri <- function(path) {
  p <- normalizePath(path, winslash = "/")
  if (!startsWith(p, "/")) p <- paste0("/", p)   # Windows: C:/... -> /C:/...
  paste0("file://", utils::URLencode(p))
}

file_size_or <- function(path, missing_value = -1) {
  if (file.exists(path)) file.size(path) else missing_value
}


# ---- main --------------------------------------------------------------------

main_email_to_pdf <- function() {
  a <- read_options(commandArgs(trailingOnly = TRUE))

  if (!is.null(a$json)) {
    # A saved Gmail get_thread result: pick the message by id, or the only one.
    thread <- jsonlite::fromJSON(a$json, simplifyVector = FALSE)
    msgs <- if (is.null(thread$messages)) list() else thread$messages
    ids <- vapply(msgs, function(m) as.character(m$id), character(1))
    msg <- NULL
    if (!is.null(a$message)) {
      if (a$message %in% ids) msg <- msgs[[which(ids == a$message)[1]]]
    } else if (length(msgs) == 1) {
      msg <- msgs[[1]]
    }
    if (is.null(msg)) exit_with_message(paste0("Message not found; ids: ", paste(ids, collapse = ", ")))

    body <- field(msg, "htmlBody")
    if (!nzchar(body)) body <- field(msg, "html_body")
    if (!nzchar(body)) {
      body <- paste0("<pre style='white-space:pre-wrap;font-family:Arial'>",
                     html_escape(field(msg, "plaintextBody")), "</pre>")
    }
    sender <- field(msg, "sender")
    date <- field(msg, "date")
    subject <- field(msg, "subject")
    to <- paste(unlist(msg$toRecipients), collapse = ", ")
  } else if (!is.null(a$html)) {
    # A saved HTML body, read exactly as it is (bad characters replaced, not dropped).
    raw_bytes <- readBin(a$html, "raw", n = file.size(a$html))
    body <- iconv(rawToChar(raw_bytes), from = "UTF-8", to = "UTF-8", sub = "\uFFFD")
    sender <- a$from
    to <- a$to
    date <- a$date
    subject <- a$subject
  } else {
    exit_with_message(usage_email_to_pdf)
  }

  if (file.exists(a$out)) exit_with_message(paste0(a$out, " already exists - not overwriting."))

  # The Gmail-style header block, then the original body.
  header <- paste0(
    "<div style='font-family:Arial,sans-serif;font-size:12px;border-bottom:1px solid #999;",
    "padding-bottom:8px;margin-bottom:12px'>",
    "<div style='font-size:16px;font-weight:bold'>", html_escape(subject), "</div>",
    "<div><b>From:</b> ", html_escape(sender), "</div><div><b>To:</b> ", html_escape(to), "</div>",
    "<div><b>Date:</b> ", html_escape(date), "</div></div>")
  page <- paste0("<!doctype html><html><head><meta charset='utf-8'></head><body>",
                 header, body, "</body></html>")

  # Work in a private temporary folder that is removed at the end.
  td <- tempfile("email_to_pdf_")
  dir.create(td)
  on.exit(unlink(td, recursive = TRUE), add = TRUE)
  src <- file.path(td, "email.html")
  con <- file(src, open = "wb")
  writeBin(charToRaw(enc2utf8(page)), con)
  close(con)

  # Chrome writes the PDF and then sometimes fails to exit, so wait for the file
  # to appear and stop growing, then stop Chrome ourselves.
  tmp_pdf <- file.path(td, "out.pdf")
  proc <- processx::process$new(
    find_browser(),
    c("--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions",
      "--no-pdf-header-footer", paste0("--user-data-dir=", file.path(td, "profile")),
      paste0("--print-to-pdf=", tmp_pdf), file_uri(src)),
    stdout = NULL, stderr = NULL)            # NULL = throw the browser's chatter away
  last <- -1
  stable <- 0
  deadline <- Sys.time() + 90                # give up after 90 seconds
  while (Sys.time() < deadline && stable < 3 && proc$is_alive()) {
    Sys.sleep(0.5)
    size <- file_size_or(tmp_pdf)
    stable <- if (size > 0 && size == last) stable + 1 else 0
    last <- size
  }
  if (proc$is_alive()) {
    try(proc$signal(tools::SIGTERM), silent = TRUE)   # polite "please close"
    proc$wait(10000)                                  # up to 10 seconds
    if (proc$is_alive()) proc$kill()                  # then force it
  }
  if (file_size_or(tmp_pdf, 0) <= 0) {
    exit_with_message("Chrome did not produce a PDF. Ask the user to print the email to PDF from Gmail instead.")
  }
  file.copy(tmp_pdf, a$out)
  cat("Wrote ", a$out, "\n", sep = "")
}

if (sys.nframe() == 0L) main_email_to_pdf()
