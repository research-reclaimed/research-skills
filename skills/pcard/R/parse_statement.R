# =============================================================================
# parse_statement.R
#
# What it does
#   Reads a URI PCard statement PDF (the one the department administrator
#   sends) and turns it into a charge table: one row per statement line.
#   It then checks that the rows add up to the total printed on the statement.
#   R translation of python/parse_statement.py; same arguments, same output.
#
#   Each charge gets: n, post, tran, ref, vendor, city, state, amount, kind
#     kind = charge | fee (international transaction fee, no receipt needed)
#            | credit (refund, a negative amount)
#   A fee also gets "parent" = the n of the charge with the same reference
#   number (the purchase the fee belongs to).
#
# How to run (from a terminal)
#   Rscript parse_statement.R "Smith PCard Statement Sept26.pdf"
#   Rscript parse_statement.R "Smith PCard Statement Sept26.pdf" --json out.json
#   Rscript parse_statement.R --help
#
#   Exit status: 0 when the rows sum to the printed total ("OK"),
#                1 when they do not ("MISMATCH") or the arguments are wrong.
#
# Packages
#   pdftools (reads the words and their positions from the PDF)
#   jsonlite (writes the optional --json file)
#
# Also used by match_receipts.R, which loads this file to reuse parse().
# =============================================================================

usage_parse_statement <- 'Parse a URI PCard statement PDF (the one the department administrator sends) into a charge table.

Usage: Rscript parse_statement.R "<statement.pdf>" [--json out.json]

Prints one row per statement line and checks the rows sum to the printed total.
Each charge gets: n, post, tran, ref, vendor, city, state, amount, kind
kind = charge | fee (international transaction fee, no receipt needed) | credit (refund)
Fees carry parent = n of the charge with the same reference number.'


# ---- Small helpers -----------------------------------------------------------

# Stop with a friendly message if a package is missing (instead of a cryptic
# error halfway through). One install.packages() line fixes it.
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

# Print a message to the error stream and stop with exit status 1
# (the same thing Python's sys.exit("message") does).
exit_with_message <- function(msg, status = 1) {
  cat(msg, "\n", sep = "", file = stderr())
  quit(status = status, save = "no")
}

# Pad text with spaces on the right (left-aligned column), like Python's {x:30}.
pad_right <- function(x, width) {
  paste0(x, strrep(" ", pmax(0, width - nchar(x))))
}

# Pad text with spaces on the left (right-aligned column), like Python's {x:>9}.
pad_left <- function(x, width) {
  paste0(strrep(" ", pmax(0, width - nchar(x))), x)
}

# Show a number the way Python prints it: "None" when missing,
# "1500.0" for whole numbers, otherwise e.g. "1626.43".
py_number <- function(x) {
  if (is.null(x) || length(x) == 0 || is.na(x)) return("None")
  if (x == round(x)) return(sprintf("%.1f", x))
  as.character(x)
}

# Show text the way Python prints it: "None" when missing.
py_text <- function(x) {
  if (is.null(x) || length(x) == 0 || is.na(x)) "None" else as.character(x)
}


# ---- The statement layout ----------------------------------------------------

# The table columns are right-aligned. These numbers are the right edge
# (in PDF points, 72 points = 1 inch) of each column. A word belongs to the
# first column whose right edge is at or beyond the word's right edge.
COLUMN_RIGHT_EDGES <- c(post = 95, tran = 127, ref = 230, vendor = 357,
                        city = 459, state = 491, amount = 9999)

# A post date looks like "09/30".
DATE_PATTERN <- "^\\d\\d/\\d\\d$"

column_for <- function(x1) {
  names(COLUMN_RIGHT_EDGES)[which(x1 <= COLUMN_RIGHT_EDGES)[1]]
}

# Pull the first captured group of a regular expression out of some text,
# or NULL when the pattern is not there.
first_match <- function(pattern, text) {
  m <- regmatches(text, regexec(pattern, text, perl = TRUE))[[1]]
  if (length(m) >= 2) m[2] else NULL
}


# ---- parse(): the main work, reused by match_receipts.R ----------------------

parse_statement <- function(path) {
  page_text  <- pdftools::pdf_text(path)   # plain text of each page
  page_words <- pdftools::pdf_data(path)   # each word with its x/y position

  rows <- list()                           # one entry per statement line
  meta <- list(file = path)

  for (p in seq_along(page_text)) {
    text <- page_text[[p]]

    # Header facts printed on the statement.
    found <- first_match("Statement Date:\\s*(\\d{4}-\\d\\d-\\d\\d)", text)
    if (!is.null(found)) meta$statement_date <- found
    found <- first_match("Card Number:\\s*\\*+(\\d{4})", text)
    if (!is.null(found)) meta$card_last4 <- found
    found <- first_match("Transaction Totals:\\s*(-?[\\d,]+\\.\\d\\d)", text)
    if (!is.null(found)) meta$printed_total <- as.numeric(gsub(",", "", found))

    w <- page_words[[p]]
    if (nrow(w) == 0) next
    # pdftools gives the top-left corner (x, y) plus width and height;
    # the right edge x1 is what the column rule needs.
    w <- data.frame(x0 = w$x, y0 = w$y, x1 = w$x + w$width,
                    height = w$height, text = w$text)

    # Drop oversized words such as a diagonal "CONFIDENTIAL" watermark.
    # pdftools reports such a word with a box that starts in the middle of the
    # charge table, so it would be glued onto a charge amount. (PyMuPDF happens
    # to place that box above the table header, which is why the Python
    # version never needed this rule.) Normal words are all about the same
    # height; a watermark is many times taller.
    w <- w[w$height <= 3 * stats::median(w$height), , drop = FALSE]

    # Group words into visual lines (the post date sits a fraction of a point
    # lower than the rest of its row), then read each line left to right.
    w <- w[order(w$y0), , drop = FALSE]
    line_id <- integer(nrow(w))
    line_top <- NA_real_
    current <- 0L
    for (i in seq_len(nrow(w))) {
      if (current > 0 && abs(w$y0[i] - line_top) < 3) {
        line_id[i] <- current
      } else {
        current <- current + 1L
        line_top <- w$y0[i]          # y of the first word on the new line
        line_id[i] <- current
      }
    }
    w <- w[order(line_id, w$x0), , drop = FALSE]

    # The table sits between the "Reference" column header and the
    # "Transaction Totals:" line.
    header_y <- w$y0[w$text == "Reference"][1]
    totals_y <- w$y0[w$text == "Totals:"][1]
    if (is.na(totals_y)) totals_y <- 1e9
    if (is.na(header_y)) next

    current_row <- 0L
    for (i in seq_len(nrow(w))) {
      if (w$y0[i] <= header_y + 5 || w$y0[i] >= totals_y - 5) next
      col <- column_for(w$x1[i])
      # A date in the Post column starts a new statement line.
      if (col == "post" && grepl(DATE_PATTERN, w$text[i], perl = TRUE)) {
        rows[[length(rows) + 1]] <- setNames(
          rep(list(character(0)), length(COLUMN_RIGHT_EDGES)),
          names(COLUMN_RIGHT_EDGES))
        current_row <- length(rows)
      }
      if (current_row == 0L) next
      rows[[current_row]][[col]] <- c(rows[[current_row]][[col]], w$text[i])
    }
  }

  # Turn the collected words into one charge per row.
  charges <- list()
  for (i in seq_along(rows)) {
    r <- rows[[i]]
    amount_text <- gsub(",", "", paste0(r$amount, collapse = ""))
    amount <- if (amount_text == "") 0 else as.numeric(amount_text)
    vendor <- paste(r$vendor, collapse = " ")
    city   <- paste(r$city, collapse = " ")
    is_fee <- grepl("INTERNATIONAL", vendor, fixed = TRUE) &&
      grepl("FEE", paste(vendor, city), fixed = TRUE)
    charges[[i]] <- list(
      n      = i,
      post   = paste(r$post, collapse = " "),
      tran   = paste(r$tran, collapse = " "),
      ref    = paste0(r$ref, collapse = ""),
      vendor = if (is_fee) "INTERNATIONAL TRANSACTION FEE" else vendor,
      city   = if (is_fee) "" else city,
      state  = paste(r$state, collapse = " "),
      amount = amount,
      kind   = if (is_fee) "fee" else if (amount < 0) "credit" else "charge"
    )
  }

  # A fee goes with the (non-fee) charge that has the same reference number.
  for (i in seq_along(charges)) {
    if (charges[[i]]$kind != "fee") next
    parent <- NA
    for (p in charges) {
      if (p$ref == charges[[i]]$ref && p$kind != "fee") {
        parent <- p$n
        break
      }
    }
    charges[[i]]$parent <- parent
  }

  amounts <- vapply(charges, function(x) x$amount, numeric(1))
  meta$row_sum <- round(sum(amounts), 2)
  printed <- if (is.null(meta$printed_total)) NA_real_ else meta$printed_total
  meta$total_ok <- isTRUE(abs(meta$row_sum - printed) < 0.005)

  list(meta = meta, charges = charges)
}


# ---- main(): what runs when called from the terminal -------------------------

main_parse_statement <- function() {
  args <- commandArgs(trailingOnly = TRUE)
  if (length(args) >= 1 && args[1] %in% c("--help", "-h")) {
    cat(usage_parse_statement, "\n", sep = "")
    quit(status = 0, save = "no")
  }
  if (length(args) < 1) exit_with_message(usage_parse_statement)

  out <- parse_statement(args[1])
  m <- out$meta

  cat("Statement date ", py_text(m$statement_date),
      "  card ...", py_text(m$card_last4), "\n", sep = "")
  cat(pad_left("#", 2), "  ", pad_right("Post", 5), " ", pad_right("Tran", 5),
      " ", pad_right("Vendor", 30), " ", pad_right("City", 16), " ",
      pad_left("Amount", 9), "  Kind\n", sep = "")
  for (ch in out$charges) {
    note <- ch$kind
    if (!is.null(ch$parent) && !is.na(ch$parent)) {
      note <- paste0(note, " (goes with #", ch$parent, ")")
    }
    cat(pad_left(ch$n, 2), "  ", pad_right(ch$post, 5), " ",
        pad_right(ch$tran, 5), " ", pad_right(substr(ch$vendor, 1, 30), 30),
        " ", pad_right(substr(ch$city, 1, 16), 16), " ",
        pad_left(sprintf("%.2f", ch$amount), 9), "  ", note, "\n", sep = "")
  }
  cat("Rows sum to ", sprintf("%.2f", m$row_sum), "; statement prints ",
      py_number(m$printed_total), "  ->  ",
      if (m$total_ok) "OK" else "MISMATCH - check the parse", "\n", sep = "")

  # Optional machine-readable copy of the table.
  if ("--json" %in% args) {
    json_path <- args[which(args == "--json")[1] + 1]
    jsonlite::write_json(out, json_path, auto_unbox = TRUE, pretty = TRUE,
                         digits = NA, null = "null", na = "null")
    cat("Wrote ", json_path, "\n", sep = "")
  }

  quit(status = if (m$total_ok) 0 else 1, save = "no")
}

check_packages(c("pdftools", "jsonlite"))

# Run main() only when this file is run with Rscript, not when another script
# loads it with source() to borrow parse_statement().
if (sys.nframe() == 0L) main_parse_statement()
