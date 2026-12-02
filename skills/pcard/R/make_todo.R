# =============================================================================
# make_todo.R
#
# What it does
#   Writes the one-page Word to-do for a PCard month (Arial throughout,
#   Arial 10 in the table). R translation of python/make_todo.py; same
#   arguments, same document structure:
#     title and due line
#     Part 1. Comments in eCampus Financials (numbered steps + comment table)
#     Part 2. Sign the coversheet (numbered steps)
#     Part 3. Send to <administrator> (numbered steps)
#     Still open (bullets, only if there are open items)
#
#   It refuses to run if the .docx is open in Word (Word leaves a "~$" lock
#   file next to an open document), so it never overwrites a file you are
#   editing.
#
# How to run (from a terminal)
#   Rscript make_todo.R todo.json "PCard To-Do Sept26.docx"
#   Rscript make_todo.R --help
#
# todo.json (example; "admin" and "open_items" are optional):
#   {
#     "month": "September 2026", "due": "Tuesday, October 6, 2026 (4 pm)",
#     "posted_from": "08/26/2026", "posted_to": "09/25/2026",
#     "total": "1,234.56",
#     "admin": "Pat",
#     "packet": "Smith PCard Receipts Sept26.pdf",
#     "coversheet": "Smith PCard Coversheet Sept26.pdf",
#     "charges": [{"n": 1, "post": "09/02", "vendor": "AMAZON MKTPL", "amount": "45.14",
#                  "comment": "Toner for lab printer - Start-up", "note": ""}],
#     "open_items": ["..."]
#   }
#
# Packages
#   officer (writes the Word file), jsonlite (reads todo.json),
#   xml2 (sets Arial on the document's Normal style)
# =============================================================================

usage_make_todo <- 'Write the one-page Word to-do for a PCard month (Arial throughout, Arial 10 in the table).

Usage: Rscript make_todo.R <todo.json> "<out.docx>"

todo.json:
{
  "month": "September 2026", "due": "Tuesday, October 6, 2026 (4 pm)",
  "posted_from": "08/26/2026", "posted_to": "09/25/2026",
  "total": "1,234.56",
  "admin": "Pat",   (administrator\'s first name; optional)
  "packet": "Smith PCard Receipts Sept26.pdf",
  "coversheet": "Smith PCard Coversheet Sept26.pdf",
  "charges": [{"n": 1, "post": "09/02", "vendor": "AMAZON MKTPL", "amount": "45.14",
               "comment": "Toner for lab printer - Start-up", "note": ""}],
  "open_items": ["..."]
}'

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

check_packages(c("officer", "jsonlite", "xml2"))
library(officer)


# ---- Formatting helpers ------------------------------------------------------

# Text formatting: Arial at a given size, bold or not.
arial <- function(size, bold = FALSE) {
  fp_text(font.family = "Arial", font.size = size, bold = bold)
}

# Paragraph formatting: 4 pt of space after each paragraph; 1.15 line spacing
# (the default line spacing of the python-docx template the Python version uses).
PARA_FORMAT <- fp_par(padding.bottom = 4, line_spacing = 1.15)

# Add one ordinary paragraph.
add_para <- function(doc, text, size = 11, bold = FALSE) {
  body_add_fpar(doc, fpar(ftext(text, arial(size, bold)), fp_p = PARA_FORMAT))
}

# Add a numbered (list_type = "decimal") or bulleted ("bullet") list.
# Each call starts a new list, so numbering restarts at 1 for each Part.
add_list <- function(doc, items, list_type = "decimal", size = 11) {
  entries <- lapply(items, function(s) {
    list_item(fpar(ftext(s, arial(size)), fp_p = PARA_FORMAT), level = 1)
  })
  body_add_list(doc, do.call(block_list_items, c(entries, list(list_type = list_type))))
}

# Make text safe inside Word's XML.
xml_escape <- function(x) {
  x <- gsub("&", "&amp;", x, fixed = TRUE)
  x <- gsub("<", "&lt;", x, fixed = TRUE)
  gsub(">", "&gt;", x, fixed = TRUE)
}

# One table cell: Arial 10 text; a line break in the text becomes a line break
# in the cell (as python-docx does).
cell_xml <- function(text, width_in, bold = FALSE) {
  pieces <- strsplit(text, "\n", fixed = TRUE)[[1]]
  if (length(pieces) == 0) pieces <- ""
  run_format <- paste0('<w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:eastAsia="Arial" w:cs="Arial"/>',
                       if (bold) "<w:b/>" else "", '<w:sz w:val="20"/><w:szCs w:val="20"/></w:rPr>')
  runs <- paste0('<w:r>', run_format, '<w:t xml:space="preserve">', xml_escape(pieces), '</w:t></w:r>',
                 collapse = paste0('<w:r>', run_format, '<w:br/></w:r>'))
  paste0('<w:tc><w:tcPr><w:tcW w:w="', round(width_in * 1440), '" w:type="dxa"/></w:tcPr>',
         '<w:p><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>',
         runs, '</w:p></w:tc>')
}

# The comment table, written directly as Word XML. It reproduces Word's
# "Table Grid" look (thin black lines around every cell), which officer's
# built-in template does not include.
table_xml <- function(header, rows, widths_in) {
  border <- 'w:val="single" w:sz="4" w:space="0" w:color="auto"'
  table_row <- function(values, bold) {
    paste0("<w:tr>", paste0(mapply(cell_xml, values, widths_in, MoreArgs = list(bold = bold)),
                            collapse = ""), "</w:tr>")
  }
  paste0(
    '<w:tbl xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">',
    '<w:tblPr><w:tblW w:w="0" w:type="auto"/>',
    '<w:tblBorders><w:top ', border, '/><w:left ', border, '/><w:bottom ', border, '/>',
    '<w:right ', border, '/><w:insideH ', border, '/><w:insideV ', border, '/></w:tblBorders>',
    '<w:tblCellMar><w:left w:w="108" w:type="dxa"/><w:right w:w="108" w:type="dxa"/></w:tblCellMar>',
    '</w:tblPr><w:tblGrid>',
    paste0('<w:gridCol w:w="', round(widths_in * 1440), '"/>', collapse = ""),
    '</w:tblGrid>',
    table_row(header, bold = TRUE),
    paste0(vapply(rows, table_row, character(1), bold = FALSE), collapse = ""),
    '</w:tbl>')
}

# Set Arial on the document's Normal style (python-docx: styles["Normal"].font.name).
# officer keeps the unpacked Word file in a working folder; edit its styles.xml
# the same way officer's own style functions do.
set_normal_font_arial <- function(doc) {
  styles_file <- file.path(doc$package_dir, "word", "styles.xml")
  styles <- xml2::read_xml(styles_file)
  ns <- xml2::xml_ns(styles)
  normal <- xml2::xml_find_first(styles, "//w:style[@w:styleId='Normal']", ns)
  if (inherits(normal, "xml_missing")) return(doc)
  rpr <- xml2::xml_find_first(normal, "w:rPr", ns)
  if (inherits(rpr, "xml_missing")) rpr <- xml2::xml_add_child(normal, "w:rPr")
  fonts <- xml2::xml_find_first(rpr, "w:rFonts", ns)
  if (inherits(fonts, "xml_missing")) fonts <- xml2::xml_add_child(rpr, "w:rFonts", .where = 0)
  xml2::xml_set_attr(fonts, "w:ascii", "Arial")
  xml2::xml_set_attr(fonts, "w:hAnsi", "Arial")
  xml2::write_xml(styles, styles_file)
  doc
}

# Text from todo.json, or "" if the field is missing (Python's .get(key, "")).
get_text <- function(x, key) {
  v <- x[[key]]
  if (is.null(v) || length(v) == 0) "" else as.character(v)
}


# ---- main --------------------------------------------------------------------

main_make_todo <- function() {
  args <- commandArgs(trailingOnly = TRUE)
  if (length(args) >= 1 && args[1] %in% c("--help", "-h")) {
    cat(usage_make_todo, "\n", sep = "")
    quit(status = 0, save = "no")
  }
  if (length(args) != 2) exit_with_message(usage_make_todo)

  d <- jsonlite::fromJSON(args[1], simplifyVector = FALSE)
  out <- args[2]

  # Required fields (Python stops with a KeyError if one is missing).
  needed <- c("month", "due", "total", "posted_from", "posted_to", "charges",
              "coversheet", "packet")
  absent <- needed[!needed %in% names(d)]
  if (length(absent)) exit_with_message(paste0(args[1], " is missing: ", paste(absent, collapse = ", ")))

  # Word lock file check. Word names the lock "~$" + the file name with its
  # first two characters dropped (for longer names), or sometimes "~$" + the
  # whole name. Either one means the document is open in Word.
  folder <- dirname(normalizePath(out, mustWork = FALSE))
  base <- basename(out)
  if (file.exists(file.path(folder, paste0("~$", substring(base, 3)))) ||
      file.exists(file.path(folder, paste0("~$", base)))) {
    exit_with_message(paste0(out, " is open in Word - close it first, or pass the changes on by hand instead."))
  }

  admin <- if (nzchar(get_text(d, "admin"))) get_text(d, "admin") else "your administrator"

  # Start a new Word document: US Letter, 1 inch top/bottom and 1.25 inch side
  # margins (the same page setup as the Python version's template).
  doc <- read_docx()
  doc <- body_set_default_section(doc, prop_section(
    page_size = page_size(width = 8.5, height = 11, orient = "portrait"),
    page_margins = page_mar(top = 1, bottom = 1, left = 1.25, right = 1.25,
                                header = 0.5, footer = 0.5, gutter = 0),
    type = "continuous"))
  doc <- set_normal_font_arial(doc)

  doc <- add_para(doc, paste0("PCard to-do: ", d$month), 14, TRUE)
  doc <- add_para(doc, paste0("Due to ", admin, ": ", d$due, "     Statement total: $", d$total), 11, TRUE)

  # Part 1: eCampus comments.
  doc <- add_para(doc, "Part 1. Comments in eCampus Financials", 12, TRUE)
  doc <- add_list(doc, c(
    "Log in to eCampus Financials.",
    "Go to Main Menu > Purchasing > Procurement Cards > Reconcile > Reconcile PCard Statement.",
    "Delete the dates that are filled in under Transaction Date (leave both boxes empty).",
    paste0("Set Posted Date from ", d$posted_from, " to ", d$posted_to, " and click Search. ",
           "You should see ", length(d$charges), " lines, the same as the table below."),
    "For each line, click the speech bubble, paste the comment from the table, and click OK.",
    "Click Save at the bottom of the page. You are done when every speech bubble shows lines in it."
  ))

  # The comment table: one row per charge.
  rows <- lapply(d$charges, function(ch) {
    comment <- get_text(ch, "comment")
    if (nzchar(get_text(ch, "note"))) comment <- paste0(comment, "\n(", get_text(ch, "note"), ")")
    c(get_text(ch, "n"), get_text(ch, "post"), get_text(ch, "vendor"),
      paste0("$", get_text(ch, "amount")), comment)
  })
  doc <- body_add_xml(doc, table_xml(c("#", "Posted", "Vendor", "Amount", "Comment to paste"),
                                     rows, widths_in = c(0.3, 0.6, 1.5, 0.8, 3.3)))

  # Part 2: sign the coversheet.
  doc <- add_para(doc, "")
  doc <- add_para(doc, "Part 2. Sign the coversheet", 12, TRUE)
  doc <- add_list(doc, c(
    paste0("Open \"", d$coversheet, "\" in Adobe Acrobat (right-click the file > Open With > Adobe Acrobat)."),
    paste0("Check that Total Charges per Statement reads $", d$total, "."),
    "Click the Cardholder Signature box, choose your digital ID, and click Sign.",
    "When Acrobat asks where to save, keep the same folder and add -SIGNED to the end of the name."
  ))

  # Part 3: send.
  doc <- add_para(doc, paste0("Part 3. Send to ", admin), 12, TRUE)
  doc <- add_list(doc, c(
    paste0("Open Gmail > Drafts and open the reply to the PCard email from ", admin, "."),
    paste0("Attach two files from this month's folder: \"", d$packet, "\" and the -SIGNED coversheet."),
    "Read the grant list in the draft, then press Send."
  ))

  # Anything still unresolved.
  open_items <- unlist(d$open_items)
  if (length(open_items)) {
    doc <- add_para(doc, "Still open", 12, TRUE)
    doc <- add_list(doc, open_items, list_type = "bullet")
  }

  print(doc, target = out)
  cat("Wrote ", out, "\n", sep = "")
}

if (sys.nframe() == 0L) main_make_todo()
