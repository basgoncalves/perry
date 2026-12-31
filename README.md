# Perry Online

Jarvis-style personal finance assistant that runs in your phone's browser.

**Live:** https://basgoncalves.github.io/perry/

- **Perry chat** — type or speak ("How much did I spend on groceries last month?")
- **Spend** — import bank CSVs, auto-categorise, monthly budgets
- **Portfolio** — holdings, gains, optional live prices (free Finnhub key)
- **Market** — heatmap of the ~60 biggest US companies (size = value, colour = today's move) and the total market value over time. Data refreshed hourly by a GitHub Action (`market/build.py`).
- **Clock** — world map with the time in every country, live day and night, pinned places; or ask the chat "what time is it in Japan"
- **Goals** — savings targets with projected finish dates
- **Invest** — growth calculator and comparison of investment options (education, not advice)
- **Investment plan** — what-if planner for a lump sum: deposit vs market split across bad/flat/average/strong scenarios, after tax

Privacy: all financial data is stored only in your browser (localStorage). Nothing is uploaded. Use Settings → Export backup to move data between devices.

Install on phone: open the link in Chrome → ⋮ → *Add to Home screen*.
