# Maxcrawler integration

This directory is the source of truth for the macro-data spiders used by the
`stocks` project. The runnable Maxcrawler checkout keeps symbolic links instead
of independent copies, so changes are versioned with the database migrations
and transforms in this repository.

Current linked areas:

- `spiders/`: four FRED spiders and four Federal Reserve Board spiders
- `common/`: shared FRED/Federal Reserve helpers
- `docs/`: spider runbooks required by Maxcrawler conventions

Local link layout (for `/Users/stephen/stocks` and `/Users/stephen/maxcrawler`):

```text
/Users/stephen/maxcrawler/maxcrawler/spiders/*.py
  -> ../../../stocks/crawler/maxcrawler/spiders/*.py
/Users/stephen/maxcrawler/maxcrawler/common/{fred,federal_reserve}.py
  -> ../../../stocks/crawler/maxcrawler/common/*.py
/Users/stephen/maxcrawler/docs/{fred_*,fed_*}.md
  -> ../../stocks/crawler/maxcrawler/docs/*.md
```

Validate after editing:

```bash
cd /Users/stephen/maxcrawler
python -m py_compile \
  /Users/stephen/stocks/crawler/maxcrawler/common/*.py \
  /Users/stephen/stocks/crawler/maxcrawler/spiders/*.py
scrapy list | grep -E '^(fred_|fed_)'
```
