import re
import yfinance as yf
from google import genai
from google.genai import types

MODEL = "gemini-3.5-flash-lite"
TICKER = "AAPL"  # change this if you use a different company's filing

client = genai.Client()  # reads GEMINI_API_KEY automatically


def norm(s):
    """Lowercase, straighten quotes, collapse spaces so quotes can be matched."""
    s = s.replace("\u2019", "'").replace("\u2018", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


def numbers_in(s):
    """Pull the figures (like 123,301 or 8.98) out of a quote."""
    found = re.findall(r"\d[\d,]*(?:\.\d+)?", s)
    cleaned = []
    for n in found:
        n = n.rstrip(",")
        if len(n.replace(",", "").replace(".", "")) >= 2 and n not in cleaned:
            cleaned.append(n)
    return cleaned


def has_num(text, n):
    """True if the figure appears on its own (not inside a longer number)."""
    pattern = r"(?<![\d,.])" + re.escape(n) + r"(?![\d])"
    return re.search(pattern, text) is not None


def get_market_data(ticker):
    try:
        close = yf.Ticker(ticker).history(period="1y")["Close"]
        last = float(close.iloc[-1])
        vol = float(close.pct_change().dropna().std() * (252 ** 0.5))
        return {
            "last": last,
            "high": float(close.max()),
            "low": float(close.min()),
            "vol": vol,
            "range_low": last * (1 - vol),
            "range_high": last * (1 + vol),
        }
    except Exception as e:
        print("Could not fetch market data:", e)
        return None


def check_one(claimed, quote):
    """Return (status, pages) for one source line."""
    q = norm(quote)
    if claimed in pages and q in pages[claimed]:
        return "OK", [claimed]
    found = [p for p, t in pages.items() if q in t]
    if found:
        return "FIXED", found[:3]
    nums = numbers_in(quote)
    if nums:
        ok_pages = []
        for p, t in pages.items():
            if all(has_num(t, n) for n in nums):
                ok_pages.append(p)
        if claimed in ok_pages:
            return "OK", [claimed]
        if ok_pages:
            return "FIXED", ok_pages[:3]
    return "CHECK", []


def fill_markers(body, marks, claimed_map):
    """Replace markers like [S1] or [29] with the verified page numbers."""
    def repl(m):
        got = []
        known = False
        for part in m.group(1).split(","):
            part = part.strip()
            found = []
            if part[0] in "Ss":
                n = int(part[1:])
                if n in marks:
                    known = True
                    found = marks[n]
            else:
                n = int(part)
                if n in marks:
                    known = True
                    found = marks[n]
                elif n in claimed_map:
                    known = True
                    found = claimed_map[n]
            for p in found:
                if p not in got:
                    got.append(p)
        if not known:
            return m.group(0)
        if not got:
            return "(page unverified)"
        word = "PDF page " if len(got) == 1 else "PDF pages "
        return "(" + word + ", ".join(str(p) for p in got) + ")"

    pattern = r"\[((?:[Ss]\d+|\d+)(?:\s*,\s*(?:[Ss]\d+|\d+))*)\]"
    return re.sub(pattern, repl, body)


def check_sources(text):
    """Verify each source line, then put real page numbers into the answer."""
    chunks = re.split(r"\*{0,2}SOURCES:\*{0,2}", text)
    if len(chunks) < 2:
        return text.strip(), []
    body = chunks[0].strip()
    src = chunks[-1]
    lines = []
    marks = {}
    claimed_map = {}
    for line in src.splitlines():
        m = re.match(r"^\W*[Ss]?(\d+)\s*\|\s*(\d+)\s*\|\s*(.+?)\s*$", line)
        if not m:
            continue
        marker = int(m.group(1))
        claimed = int(m.group(2))
        quote = m.group(3).strip().strip("\"'`*")
        if not norm(quote):
            continue
        status, found = check_one(claimed, quote)
        marks[marker] = found
        if found:
            old = claimed_map.get(claimed, [])
            claimed_map[claimed] = old + [p for p in found if p not in old]
        label = '"' + quote + '"'
        tag = "  [S" + str(marker) + "] "
        if status == "OK":
            lines.append(tag + "OK     PDF page " + str(found[0]) + ": " + label)
        elif status == "FIXED":
            shown = ", ".join(str(p) for p in found)
            lines.append(tag + "FIXED  PDF page " + shown
                         + " (model said " + str(claimed) + "): " + label)
        else:
            lines.append(tag + "CHECK  not found (model said "
                         + str(claimed) + "): " + label)
    body = fill_markers(body, marks, claimed_map)
    return body, lines


# Load the report and split it into pages
with open("report.txt", encoding="utf-8") as f:
    report = f.read()

parts = re.split(r"--- Page (\d+) ---", report)
pages = {}
for i in range(1, len(parts) - 1, 2):
    pages[int(parts[i])] = norm(parts[i + 1])

market = get_market_data(TICKER)
if market:
    market_text = (
        "LIVE MARKET DATA for " + TICKER + " (Yahoo Finance via yfinance, "
        "not from the report):\n"
        "- Latest close: $" + format(market["last"], ".2f") + "\n"
        "- 1-year high: $" + format(market["high"], ".2f")
        + ", 1-year low: $" + format(market["low"], ".2f") + "\n"
        "- Annualized volatility (past year): "
        + format(market["vol"], ".1%") + "\n"
        "- One-standard-deviation range for one year from now: $"
        + format(market["range_low"], ".2f") + " to $"
        + format(market["range_high"], ".2f") + "\n"
    )
    print(market_text)
else:
    market_text = "No live market data is available.\n"

RULES = (
    "Answer the question below using the report.\n\n"
    "RULES FOR PAGE REFERENCES:\n"
    "- Do NOT write page numbers in your answer text. Instead, after each "
    "fact taken from the report, put a source marker: [S1], [S2], [S3], "
    "using a new number for each source line. A marker is NOT a page "
    "number.\n"
    "- After your answer, write a line that says exactly SOURCES: and then "
    "one line per marker in this exact format:\n"
    "  S1 | N | exact quote\n"
    "  where S1 is the marker, N is the number from the '--- Page N ---' "
    "label directly above the quote, and the quote is copied word for word "
    "from the report (4 to 12 words, including the figure). Do not add or "
    "remove symbols such as $ or %. Never use page numbers printed in a "
    "page footer.\n"
    "- Live market data is not from the report, so give it no marker.\n"
    "- If the report does not contain the answer, say so and write "
    "SOURCES: none\n\n"
    "FORECAST RULES: if the question asks about a future stock price, do "
    "not refuse. Write an 'Estimated hypothesis' for the year named (or the "
    "next fiscal year if none is named):\n"
    "1. Start from the latest diluted EPS and its recent growth, from the "
    "report.\n"
    "2. Project EPS forward under low, base and high growth cases, "
    "compounding yearly.\n"
    "3. If live market data is available, compute the current P/E as latest "
    "close divided by latest diluted EPS and state it. Use it as the "
    "high-case multiple and choose lower multiples for base and low, "
    "explaining each as an assumption. If no market data is available, say "
    "the P/E is a pure assumption.\n"
    "4. Show a low, base and high table with every calculation.\n"
    "5. Show the one-standard-deviation range from the market data as "
    "context.\n"
    "6. List risks from the report that could push the result below the "
    "low case.\n"
    "7. End the answer with one sentence saying this is an illustrative "
    "hypothesis, not a prediction or financial advice.\n\n"
)

print("Ask questions about the report. Type 'quit' to exit.")
print("Tip: for a forecast, name the year, e.g. 'Estimate the stock price in 2028'.")

while True:
    question = input("\nQuestion: ").strip()
    if question.lower() in ("quit", "exit", ""):
        break

    prompt = (
        "Here is a company's annual report. Each page starts with a "
        "'--- Page N ---' label.\n\n"
        + report
        + "\n\n"
        + market_text
        + "\n"
        + RULES
        + "Question: "
        + question
    )

    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(max_output_tokens=4000),
        )
        body, results = check_sources(response.text or "[empty response]")
        print("\n" + body)
        if results:
            print("\nSources (each one was checked against report.txt):")
            for r in results:
                print(r)
            print("\n  OK = page confirmed")
            print("  FIXED = model's page was wrong, program corrected it")
            print("  CHECK = not found, verify by hand")
    except Exception as e:
        print("\nError:", e)