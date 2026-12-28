# Contributing to ADA Turbo

Thank you for your interest in contributing to **ADA Turbo**!

## Local Setup

```bash
git clone https://github.com/adacreativeco/ada-turbo-ai-mcp.git
cd ada-turbo-ai-mcp
pip install -e ".[dev]"
```

## Development Scripts

- **Run all tests & evals:** `python -m unittest discover -s tests -v`
- **Run prompt eval suite directly:** `python -m ada_turbo.evals`
- **Sync `references/` to `skill/`:** `python scripts/sync_skill.py`
- **Rebuild sprite atlas:** `python scripts/build_sprite_atlas.py`
- **Lint:** `ruff check ada_turbo tests scripts server.py`
- **Build package:** `python -m build`

## Adding a Custom Agent (Without Forking)

Create a markdown file inside `.ada-turbo/agents/<role>.md` in your project directory (or `~/.ada-turbo/agents/`). It becomes immediately available as `/<role>` in `ada_workflow`.

## License

Contributions follow the repository license ([PolyForm Noncommercial 1.0.0](LICENSE)). For commercial licensing or enterprise deployments, visit **[getadaai.com](https://getadaai.com)**.
