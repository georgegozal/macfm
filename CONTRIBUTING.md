# Contributing to macfm

Thanks for improving macfm. This project lives at **[github.com/georgegozal/macfm](https://github.com/georgegozal/macfm)** — forks and pull requests should target upstream **`main`**.

## Before you start

- **Bug fixes and small improvements** — open a pull request and say what you tested (macOS and/or Linux if UI-related).
- **Large features** — open an [issue](https://github.com/georgegozal/macfm/issues) first so direction is clear.
- **Security** — do not post exploit details in public issues; contact the maintainer privately.

## Development setup

```bash
git clone https://github.com/georgegozal/macfm.git
cd macfm
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Run the tests (no display needed):

```bash
pip install -r requirements-dev.txt
python -m pytest
```

See [README.md](README.md#run-without-installing) for one-line install and macOS app packaging.

## Pull request workflow

1. **Fork** [georgegozal/macfm](https://github.com/georgegozal/macfm) and clone your fork.
2. Add upstream: `git remote add upstream git@github.com:georgegozal/macfm.git`
3. Branch from `main`, e.g. `fix/sidebar-mount` or `feat/bookmarks`.
4. Keep changes focused; match style in nearby files.
5. **Commit** with clear messages (see below).
6. Open a PR against **`georgegozal/macfm` `main`** with what changed and how you tested.

## Commit messages

Use prefixes like the existing history:

- `fix:` — bug fix  
- `feat:` — new behavior  
- `refactor:` — internal change, no user-visible change  
- `docs:` — documentation only  

## Code layout

- **`core/`** — filesystem and OS operations (no Qt imports). `core/transfer.py` owns copy / cut / paste and conflict rules; its tests are in `tests/test_transfer.py`.
- **`ui/`** — PyQt6 widgets, signals/slots, themes.

## License

By contributing, you agree your work is licensed under **AGPL-3.0** ([LICENSE](LICENSE)).
