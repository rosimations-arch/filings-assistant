import re
from pypdf import PdfReader

reader = PdfReader("report.pdf")

# Matches footer lines like "Apple Inc. | 2026 Form 10-K | 32"
footer = re.compile(r"^.*Form 10-K\s*\|\s*\d+\s*$", re.MULTILINE)

pages = []
for i, page in enumerate(reader.pages):
    text = page.extract_text() or ""
    text = footer.sub("", text)
    pages.append(f"--- Page {i + 1} ---\n{text}")

full_text = "\n\n".join(pages)

with open("report.txt", "w", encoding="utf-8") as f:
    f.write(full_text)

print(f"Extracted {len(reader.pages)} pages, {len(full_text):,} characters.")