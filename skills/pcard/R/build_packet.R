# =============================================================================
# build_packet.R
#
# What it does
#   Combines receipts into the single receipts PDF the department
#   administrator asks for. R translation of python/build_packet.py; same
#   arguments, same printed page map.
#
#   Files are added in the order given (give them in statement order, refund
#   evidence last). PDFs are added as they are. Images (jpg/png/heic...) become
#   one Letter-size page each, turned upright and downsized so the packet stays
#   small enough to email. Completely blank PDF pages are dropped.
#   Prints which pages each file ended up on.
#
# How to run (from a terminal)
#   Rscript build_packet.R "Smith PCard Receipts Sept26.pdf" "09-02 Amazon 45.14.pdf" "09-10 Staples 69.66.jpg"
#   Rscript build_packet.R --help
#
# Packages
#   pdftools (reads page text; draws a page to check if it is blank)
#   qpdf     (copies pages and joins PDFs)
#   magick   (turns photos into PDF pages)
#
# iPhone photos (.heic): read directly when your copy of magick supports HEIC
# (the standard CRAN build for Mac and Windows does). Otherwise, on a Mac, the
# built-in "sips" tool converts the photo to JPG first. Otherwise the script
# stops and asks you to convert the photo to JPG yourself.
#
# Temporary files (image pages, page subsets) go in R's own temporary folder
# and are deleted at the end.
# =============================================================================

usage_build_packet <- 'Combine receipts into the single receipts PDF the department administrator asks for.

Usage: Rscript build_packet.R "<out.pdf>" <receipt1> <receipt2> ...

Files are added in the order given (give them in statement order, refund evidence last).
PDFs are appended as they are; images (jpg/png/heic...) become one Letter page each, turned
upright and downsized so the packet stays small enough to email. Completely blank PDF pages
are dropped. Prints which pages each file ended up on.'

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

# Print a message to the error stream and stop (like Python's sys.exit("...")).
exit_with_message <- function(msg, status = 1) {
  cat(msg, "\n", sep = "", file = stderr())
  quit(status = status, save = "no")
}

check_packages(c("pdftools", "qpdf", "magick"))


# ---- Page settings (same as the Python version) ------------------------------

IMAGE_ENDINGS <- c(".jpg", ".jpeg", ".png", ".tif", ".tiff", ".gif", ".webp", ".heic")
LETTER_PT <- c(width = 612, height = 792)   # US Letter in points (72 points = 1 inch)
MARGIN_PT <- 28                             # white border around a photo
MAX_PIXELS <- 2200                          # photos are shrunk to fit 2200 x 2200
JPEG_QUALITY <- 80


# ---- Photo -> one Letter page ------------------------------------------------

# Read a photo, turn it upright, shrink it, and save it as a one-page PDF.
image_to_pdf_page <- function(path, out_pdf, work_dir) {
  src <- path
  if (endsWith(tolower(path), ".heic")) {          # iPhone photo format
    if (!isTRUE(magick::magick_config()$heic)) {
      if (!nzchar(Sys.which("sips"))) {            # sips is built into macOS only
        exit_with_message(paste0(
          "Cannot read ", basename(path), " (HEIC). Either install a version of ",
          "the magick package with HEIC support or convert the photo to JPG first."))
      }
      src <- tempfile(fileext = ".jpg", tmpdir = work_dir)
      status <- system2("sips", c("-s", "format", "jpeg", shQuote(path), "--out", shQuote(src)),
                        stdout = FALSE)
      if (status != 0) exit_with_message(paste0("sips could not convert ", basename(path)))
    }
  }

  im <- magick::image_read(src)[1]      # first frame only (e.g. of a GIF)
  im <- magick::image_orient(im)        # turn upright using the camera's EXIF tag
  # Remove any transparency by laying the image on white (plain RGB, like a photo).
  im <- magick::image_flatten(magick::image_background(im, "white"))
  im <- magick::image_convert(im, colorspace = "sRGB")
  im <- magick::image_resize(im, paste0(MAX_PIXELS, "x", MAX_PIXELS, ">"))  # shrink only
  info <- magick::image_info(im)
  w <- info$width
  h <- info$height

  # Fit the photo inside the margins, centered left-right, at the top margin.
  scale <- min((LETTER_PT[["width"]] - 2 * MARGIN_PT) / w,
               (LETTER_PT[["height"]] - 2 * MARGIN_PT) / h)

  # magick makes a PDF page from a picture of the whole page, and its size in
  # points comes from pixels / resolution. ImageMagick only accepts whole-number
  # resolutions, so pick an even whole number at or just above the photo's own
  # resolution, and resize the photo to match (a change of under 1 percent).
  dpi <- 2 * ceiling(36 / scale)
  px_per_pt <- dpi / 72
  page_w <- round(LETTER_PT[["width"]] * px_per_pt)
  page_h <- round(LETTER_PT[["height"]] * px_per_pt)
  photo_w <- round(w * scale * px_per_pt)
  photo_h <- round(h * scale * px_per_pt)
  im <- magick::image_resize(im, paste0(photo_w, "x", photo_h, "!"))

  page <- magick::image_blank(page_w, page_h, "white")
  offset <- sprintf("+%d+%d", round((page_w - photo_w) / 2), round(MARGIN_PT * px_per_pt))
  page <- magick::image_composite(page, im, offset = offset)
  magick::image_write(page, out_pdf, format = "pdf", density = paste0(dpi, "x", dpi),
                      quality = JPEG_QUALITY, compression = "JPEG")
}


# ---- Blank-page check --------------------------------------------------------

# Python asks PyMuPDF whether a page has any text, images or drawings. pdftools
# cannot list images or drawings, so instead: a page is blank when it has no
# text AND, drawn at low resolution, every pixel is pure white.
page_is_blank <- function(path, page_number, page_text) {
  if (nzchar(gsub("[[:space:]]", "", page_text))) return(FALSE)
  bitmap <- pdftools::pdf_render_page(path, page = page_number, dpi = 50)
  all(bitmap == as.raw(255))
}


# ---- main --------------------------------------------------------------------

main_build_packet <- function() {
  args <- commandArgs(trailingOnly = TRUE)
  if (length(args) >= 1 && args[1] %in% c("--help", "-h")) {
    cat(usage_build_packet, "\n", sep = "")
    quit(status = 0, save = "no")
  }
  if (length(args) < 2) exit_with_message(usage_build_packet)
  out <- args[1]
  inputs <- args[-1]

  missing <- inputs[!file.exists(inputs) | dir.exists(inputs)]
  if (length(missing)) {
    exit_with_message(paste0("Not found:\n  ", paste(missing, collapse = "\n  ")))
  }

  # A private scratch folder for this run; removed when the script ends.
  work_dir <- tempfile("build_packet_")
  dir.create(work_dir)
  on.exit(unlink(work_dir, recursive = TRUE), add = TRUE)

  pieces <- character(0)     # one PDF per input, in order, to be joined at the end
  total_pages <- 0
  for (k in seq_along(inputs)) {
    path <- inputs[k]
    start <- total_pages
    dropped <- 0
    piece <- file.path(work_dir, sprintf("piece_%03d.pdf", k))

    if (any(endsWith(tolower(path), IMAGE_ENDINGS))) {
      image_to_pdf_page(path, piece, work_dir)
      pieces <- c(pieces, piece)
      total_pages <- total_pages + 1
    } else {
      texts <- pdftools::pdf_text(path)
      keep <- integer(0)
      for (i in seq_along(texts)) {
        if (page_is_blank(path, i, texts[i])) {
          dropped <- dropped + 1
        } else {
          keep <- c(keep, i)
        }
      }
      if (length(keep)) {
        qpdf::pdf_subset(path, pages = keep, output = piece)
        pieces <- c(pieces, piece)
      }
      total_pages <- total_pages + length(keep)
    }

    # Page map line, e.g. "p3-4      09-02 Amazon 45.14.pdf"
    end <- total_pages
    pages <- if (end - start == 1) paste0("p", start + 1) else paste0("p", start + 1, "-", end)
    note <- if (dropped) paste0("  (", dropped, " blank page(s) dropped)") else ""
    cat(formatC(pages, width = -9), " ", basename(path), note, "\n", sep = "")
  }

  # Join all pieces, then compress the result into the output file.
  joined <- file.path(work_dir, "joined.pdf")
  qpdf::pdf_combine(pieces, output = joined)
  qpdf::pdf_compress(joined, output = out)

  size_mb <- file.size(out) / 1e6
  cat("\nWrote ", out, "\n", total_pages, " pages, ", sprintf("%.1f", size_mb), " MB",
      if (size_mb > 20) "  (large - Gmail limit is 25 MB)" else "", "\n", sep = "")
}

if (sys.nframe() == 0L) main_build_packet()
