# Filings Assistant

A small Python tool that answers questions about a company's annual report (SEC Form 10-K). The program, not the AI model, checks and inserts the PDF page numbers, and it can build a labelled hypothesis for a future stock price using live market data.

It's Rosie. I built it as a beginner, learning Python as I went. I tested it on Apple's fiscal 2026 10-K (123 pages). You can find a 10-k report on the company's investor relations page.

## What it does

1. `extract_all.py` reads a PDF, removes the filing's printed page footers, and saves the text to `report.txt` with a `--- Page N ---` label on every page.
2. `ask.py` loads the report, fetches the live share price, and answers your questions with an AI model.

Each answer includes page numbers like "(PDF page 29)". These come from the program, not the model:

- The model marks each fact with a source marker and lists a short quote for it.
- The program searches `report.txt` for that quote (or its figures) and finds the page it is really on.
- It then writes the verified page number into the answer and prints a Sources list marked **OK** (the model's page was right), **FIXED** (the model's page was wrong and was corrected) or **CHECK** (not found, verify by hand).

## How to run it

**Requirements:** Python 3 and a 10-K PDF saved as `report.pdf` in the project folder.

```
pip install pypdf google-genai yfinance
python extract_all.py
python ask.py
```

**Gemini key (free tier):**
1. Create a key at aistudio.google.com/apikey.
2. Save it: `setx GEMINI_API_KEY "your-key"` (Windows), then restart your editor.
3. Set `MODEL` at the top of `ask.py` to a current Gemini Flash model. Google retires model names often. `gemini-2.5-flash` was no longer available to new accounts, and I used `gemini-3.5-flash-lite`.

Set `TICKER` at the top of `ask.py` to match the filing (for example `AAPL`). Never paste an API key into your code or share it publicly.

Ask several questions in one session and type `quit` to exit.

## Example results

Tested on Apple's fiscal 2026 10-K:

| Question | Answer | Checked against |
|---|---|---|
| Services net sales | $123,301 million (2025: $109,158 million) | Income statement |
| R&D spending | $45,765 million | Income statement |
| Diluted EPS | $8.98 | Income statement |
| Net income | $132,175 million | Income statement |
| Employees | About 167,000 full-time equivalent | Not yet checked by hand |

When asked about share repurchases, an earlier version found three slightly different figures in the filing ($85.8 billion in the MD&A, $86,390 million in the cash flow statement, $86,485 million in the equity statement) and listed all three instead of picking one.

## Stock price hypothesis

Asked "Estimate the stock price in 2028", the tool builds a labelled hypothesis:

1. Take the latest diluted EPS and its recent growth from the report.
2. Project EPS forward under low, base and high growth cases.
3. Compute the current P/E from the live price (about 39x in my test), use it as the high-case multiple, and assume lower multiples for the base and low cases.
4. Show every calculation, the one-year volatility range, and risks from the report, and state that it is not a prediction.

The price, volatility and range come from Yahoo Finance via `yfinance`, and the volatility and range are calculated in Python. I recomputed the model's arithmetic by hand in my tests and it was correct. The growth rates and lower multiples are the model's assumptions, so change them by asking, for example, "Estimate the stock price in 2028 using 15%, 20% and 25% EPS growth." This is an illustration, not financial advice.

## Problems I hit and how I fixed them

- **Wrong page numbers.** The model mixed up PDF pages and the numbers printed in the filing's footer ("Form 10-K | 32"). Removing the footers helped, but the model still sometimes added wrong pages, and rewording the prompt did not fully fix it. The fix was to have the program verify quotes against `report.txt` and write the pages itself.
- **Checker too strict.** The model added `$` and `%` symbols to quotes, so exact matching failed. The checker now also matches on the figures in the quote.
- **Page numbers in brackets.** The model sometimes wrote its own page number as a marker. The program now recognises these and replaces them with the verified page.
- **Cut-off answers.** Long answers stopped mid-sentence at a low token limit. Raising `max_tokens` helped.
- **Cost.** Every question sends the whole report (about 148,000 tokens), which used up my $5 of Claude credit faster than I expected. I switched to the free Gemini tier. Prompt caching would cut the cost a lot.
- **Retired model name.** The first Gemini model returned a 404 error, and the error message named the replacement.
- **Pasted code breaking.** Long lines split when pasted caused a syntax error, so the code now uses shorter lines.

## Limitations

-The checker confirms that the quoted text or figures exist on the page shown. It does not prove the quote supports the model's answer. In one test, a question the report cannot answer still listed an unrelated quote as a source. I added a rule telling the model to write "SOURCES: none" in that case, and a re-test of the same question then returned no sources. One test is not proof, so check the cited page for anything important.
- The forecast arithmetic is the model's, and the program does not check it.
- I have only hand-checked some figures. Verify important numbers against the cited page.
- The footer cleanup in `extract_all.py` is written for Apple's filing format. Other companies need their own pattern.
- `yfinance` is an unofficial tool that reads Yahoo's public data. It can break or return gaps, so check prices against a trusted source.
- It sends the full report on every question, which is slow and token-heavy. On the free Gemini tier, Google may use prompts to improve its models, so don't send private documents.

## Ideas for next steps

- Prompt caching or retrieval to cut cost per question.
- Check the forecast arithmetic in Python instead of trusting the model.
- A simple web interface.
- Support for more than one filing, with company-specific footer cleanup.
