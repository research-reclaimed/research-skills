# =============================================================================
# match_receipts.R
#
# What it does
#   Matches receipt files to the charges on a PCard statement.
#   R translation of python/match_receipts.py; same arguments, same output.
#
#   It looks in each folder you name (not in sub-folders) for PDFs and images.
#   A file is a candidate for a charge when the charge amount appears in the
#   file name or in the PDF's text. If a vendor word also appears, it is a
#   strong match ("="); amount only is a weak match ("?") to check by eye.
#   Images have no text, so they only match by file name.
#   This script only READS files. It never moves, renames or changes anything
#   (it writes a file only if you ask for --json).
#
# How to run (from a terminal)
#   Rscript match_receipts.R "Smith PCard Statement Sept26.pdf" "2026-09 Sep" "2026-09 Sep/receipts"
#   Rscript match_receipts.R "Smith PCard Statement Sept26.pdf" ~/Downloads --days 45
#   Rscript match_receipts.R "<statement.pdf>" <folder> --json matches.json
#   Rscript match_receipts.R --help
#
# Packages
#   pdftools (PDF text), jsonlite (--json output), tools (comes with R; file
#   fingerprints used to spot identical copies). Also loads parse_statement.R,
#   which must sit in the same folder as this script.
# =============================================================================

usage_match_receipts <- 'Match receipt files to the charges on a PCard statement.

Usage: Rscript match_receipts.R "<statement.pdf>" <folder> [<folder> ...] [--days N] [--json out.json]

Scans each folder (not recursive) for PDFs and images. A file is a candidate for a charge when the
charge amount appears in the file name or in the PDF text; a vendor word in the name/text makes it a
strong match. Images have no text, so they only match by file name - look at unmatched images yourself.
--days N limits the scan to files modified in the last N days (use for ~/Downloads).'


# ---- Load parse_statement.R from the same folder as this script --------------

# Rscript records the script path as "--file=<path>" (with spaces written as
# "~+~"), so we can find the folder this script lives in.
this_script_folder <- function() {
  file_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
  if (length(file_arg) == 0) return(getwd())
  path <- gsub("~+~", " ", sub("^--file=", "", file_arg[1]), fixed = TRUE)
  dirname(normalizePath(path))
}
source(file.path(this_script_folder(), "parse_statement.R"))
# parse_statement.R brings in: parse_statement(), check_packages(),
# exit_with_message(), pad_right(), pad_left(), py_number(), py_text().


# ---- Settings (same as the Python version) -----------------------------------

IMAGE_ENDINGS <- c(".jpg", ".jpeg", ".png", ".heic", ".tif", ".tiff", ".gif", ".webp")
# Files with these words in the name are the packet's own paperwork, not receipts.
SKIP_NAME <- "statement|coversheet|cover sheet|pcard receipts|to-do"
# Words too common to count as a vendor match.
STOP_WORDS <- c("SP", "MKTPL", "THE", "FOR", "INC", "LLC", "COM", "STORE", "AND")


# ---- Helpers -----------------------------------------------------------------

ends_with_any <- function(name, endings) {
  any(endsWith(tolower(name), endings))
}

# A real PDF starts with the five characters "%PDF-", even if the file name
# has no ".pdf" on the end.
is_pdf <- function(path) {
  first5 <- tryCatch(readBin(path, "raw", n = 5), error = function(e) raw(0))
  identical(first5, charToRaw("%PDF-"))
}

# Facts about one file: kind (pdf or image), its text, and a fingerprint (md5)
# so identical copies can be spotted. Returns NULL for anything else.
file_info <- function(path) {
  name <- basename(path)
  kind <- if (ends_with_any(name, IMAGE_ENDINGS)) "image" else if (is_pdf(path)) "pdf" else NULL
  if (is.null(kind)) return(NULL)
  text <- ""
  if (kind == "pdf") {
    text <- tryCatch(
      paste(pdftools::pdf_text(path), collapse = "\n"),
      error = function(e) {   # unreadable or encrypted PDF
        cat("  (could not read ", name, ": ", conditionMessage(e), ")\n",
            sep = "", file = stderr())
        ""
      })
  }
  list(path = path, name = name, kind = kind, text = text,
       md5 = unname(tools::md5sum(path)),
       has_text = nzchar(trimws(text)), duplicates = character(0))
}

# The two ways an amount can be written: "1234.50" and "1,234.50".
amount_patterns <- function(amount) {
  a <- abs(amount)
  unique(c(sprintf("%.2f", a), formatC(a, format = "f", digits = 2, big.mark = ",")))
}

# Capitalized words of 3+ letters from the vendor name, minus common words.
vendor_words <- function(vendor) {
  words <- regmatches(toupper(vendor),
                      gregexpr("[A-Z][A-Z&\\-]{2,}", toupper(vendor), perl = TRUE))[[1]]
  words[!words %in% STOP_WORDS]
}

# Escape regular-expression symbols (here only "." and ",") so they are taken literally.
escape_regex <- function(x) gsub("([.\\\\|()\\[\\]{}^$*+?])", "\\\\\\1", x, perl = TRUE)

# The amount must not be glued to other digits (so 45.14 does not match
# 145.14 or 45.149).
has_amount <- function(haystack, patterns) {
  any(vapply(patterns, function(p) {
    grepl(paste0("(?<![\\d.,])", escape_regex(p), "(?!\\d)"), haystack, perl = TRUE)
  }, logical(1)))
}


# ---- main --------------------------------------------------------------------

main_match_receipts <- function() {
  args <- commandArgs(trailingOnly = TRUE)
  if (length(args) >= 1 && args[1] %in% c("--help", "-h")) {
    cat(usage_match_receipts, "\n", sep = "")
    quit(status = 0, save = "no")
  }
  if (length(args) < 2) exit_with_message(usage_match_receipts)

  # Pull out the optional --days N and --json out.json settings.
  days <- NULL
  out_json <- NULL
  if ("--days" %in% args) {
    i <- which(args == "--days")[1]
    days <- as.numeric(args[i + 1])
    args <- args[-c(i, i + 1)]
  }
  if ("--json" %in% args) {
    i <- which(args == "--json")[1]
    out_json <- args[i + 1]
    args <- args[-c(i, i + 1)]
  }
  statement <- args[1]
  folders <- args[-1]
  st <- parse_statement(statement)

  # Step 1. Collect candidate files from every folder (skip duplicates).
  files <- list()
  seen <- integer(0)                   # md5 fingerprint -> position in files
  for (folder in folders) {
    # sort(method = "radix") sorts names the same way Python does (by character
    # code), so the files are listed in the same order.
    names_here <- sort(list.files(folder, all.files = TRUE, no.. = TRUE),
                       method = "radix")
    for (name in names_here) {
      path <- file.path(folder, name)
      if (!file.exists(path) || dir.exists(path) ||
          startsWith(name, ".") || startsWith(name, "~$") ||
          grepl(SKIP_NAME, name, ignore.case = TRUE)) next
      if (!is.null(days) &&
          as.numeric(difftime(Sys.time(), file.mtime(path), units = "secs")) > days * 86400) next
      info <- file_info(path)
      if (is.null(info)) next
      if (info$md5 %in% names(seen)) {
        k <- seen[[info$md5]]
        files[[k]]$duplicates <- c(files[[k]]$duplicates, path)
        next
      }
      files[[length(files) + 1]] <- info
      seen[info$md5] <- length(files)
    }
  }

  # Step 2. For every charge, look for its amount (and a vendor word) in each file.
  used <- character(0)
  results <- list()
  for (ch in st$charges) {
    row <- c(ch, list(strong = character(0), weak = character(0)))
    if (ch$kind == "fee") {
      row$status <- "no receipt needed (fee)"
      results[[length(results) + 1]] <- row
      next
    }
    pats <- amount_patterns(ch$amount)
    vw <- vendor_words(ch$vendor)
    for (f in files) {
      amount_hit <- has_amount(f$name, pats) || has_amount(f$text, pats)
      haystack <- tolower(paste(f$name, f$text))
      vendor_hit <- any(vapply(tolower(vw), grepl, logical(1), x = haystack, fixed = TRUE))
      if (amount_hit && vendor_hit) {
        row$strong <- c(row$strong, f$path)
      } else if (amount_hit) {
        row$weak <- c(row$weak, f$path)
      }
    }
    row$status <- if (length(row$strong)) "FOUND" else if (length(row$weak)) "CHECK (amount only)" else "MISSING"
    used <- union(used, c(row$strong, row$weak))
    results[[length(results) + 1]] <- row
  }

  # Step 3. Report.
  cat("Statement ", py_text(st$meta$statement_date), "  total ",
      py_number(st$meta$printed_total), "  (parse ",
      if (st$meta$total_ok) "OK" else "MISMATCH", ")\n\n", sep = "")
  for (r in results) {
    cat("#", pad_right(r$n, 2), " ", r$tran, " ",
        pad_right(substr(r$vendor, 1, 28), 28), " ",
        pad_left(sprintf("%.2f", r$amount), 9), "  ", r$status, "\n", sep = "")
    for (p in r$strong) cat("      = ", p, "\n", sep = "")
    for (p in r$weak) cat("      ? ", p, "\n", sep = "")
  }

  unmatched <- Filter(function(f) !f$path %in% used, files)
  if (length(unmatched)) {
    cat("\nFiles not matched to any charge (look at images and scans by eye):\n")
    for (f in unmatched) {
      tag <- if (f$kind == "image") "image" else if (!f$has_text) "scan, no text" else "pdf"
      cat("      - ", f$path, "  [", tag, "]\n", sep = "")
    }
  }

  with_dups <- Filter(function(f) length(f$duplicates) > 0, files)
  if (length(with_dups)) {
    cat("\nIdentical copies (same content):\n")
    for (f in with_dups) {
      cat("      ", f$path, "  ==  ", paste(f$duplicates, collapse = ", "), "\n", sep = "")
    }
  }

  if (!is.null(out_json)) {
    # I() keeps file lists as JSON arrays even when they hold one file or none.
    results_json <- lapply(results, function(r) {
      r$strong <- I(r$strong)
      r$weak <- I(r$weak)
      r
    })
    unmatched_paths <- vapply(unmatched, function(f) f$path, character(1))
    jsonlite::write_json(
      list(meta = st$meta, charges = results_json, unmatched = I(unmatched_paths)),
      out_json, auto_unbox = TRUE, pretty = TRUE, digits = NA,
      null = "null", na = "null")
    cat("\nWrote ", out_json, "\n", sep = "")
  }
}

if (sys.nframe() == 0L) main_match_receipts()
