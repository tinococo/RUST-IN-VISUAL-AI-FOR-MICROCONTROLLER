# Contributing

Use a topic branch and pull request for each research activity. Reference an issue when available. Record actual activity dates and authors in the journal; link sources and evidence. Separate hypotheses, literature results, own measurements and decisions.

For a local documentation preview in Windows PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-docs.txt
.\.venv\Scripts\python.exe -m mkdocs serve
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

Before pushing, check links, data licenses and whether the team has approved public disclosure. This repository is public, including branches and pull requests. Do not commit confidential drafts, identifiable datasets, credentials or unapproved unpublished findings. Keep generated site output and virtual environments local.
