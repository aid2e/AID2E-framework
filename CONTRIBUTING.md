# Contributing

## Development Setup

After forking the repository, follow the
[installation guide](docs/getting-started/installation.md). Then install the
development and documentation tools:

```bash
python -m pip install -e ".[dev,docs]"
```

## Contribution Workflow

1. Create a branch for your changes:
```bash
   git checkout -b feature/your-feature-name
```

2. Make changes in the code. Please read and try to follow the style guidelines in
   [guidelines](docs/user-guide/guidelines.md).

3. Add tests when introducing new functionality in the corresponding `tests/`
   directory. Update documentation and test fixtures as needed, especially when
   changing configuration schemas.

4. Run tests with the commands below. Example fixtures live in
   `tests/utilities/fixtures/*`.
```bash
   # Run all tests (always run *at least* this one)
   pytest -v

   # Run with coverage (optional)
   pytest tests/ --cov=src/aid2e --cov-report=html

   # Run a specific test file (as needed)
   pytest tests/cli/test_cli.py
```

5. `black` and `flake8` are run on each commit to format the code. You can
    run them ahead of time to check with:
```bash
   black src/ tests/
   flake8 src/ tests/
```

6. Commit and push:
```bash
   git add .
   git commit -m "Description of changes"
   git push origin feature/your-feature-name
```

7. Open a pull request on GitHub.


### Additional Checks/Formatters

`isort` and `mypy` are available as dependencies to check files, but currently
aren't enforced as part of the change procedure. 

If you would like to run them to check a file, you can do so with these
commands:

```bash
   isort src/aid2e<module>/<file>.py
   mypy src/aid2e/<module>/<file>.py
```

## Maintaining Documentation

### Build and preview

The repository provides scripts to build or preview the documentation:

```bash
# Build the static site into site/
./scripts/docs-build.sh

# Preview locally with live reload
./scripts/docs-serve.sh
```

When previewing, the documentation is available at `http://localhost:8000/`.

### Writing and API documentation

MkDocs site sources are under `docs/` using the Material theme. Navigation is defined
in `mkdocs.yml`.

- Add new pages under `docs/` as `.md` files.
- Update navigation in `mkdocs.yml` under the `nav:` section.
- Use Markdown and admonitions supported by the Material theme.

MkDocs uses `mkdocstrings` to generate Python API documentation. Ensure modules under
`src/aid2e/` are importable when building the site.

### Deployment

Pushes to `main` and manual workflow runs deploy the documentation through
`.github/workflows/docs-deploy.yml`.

To deploy manually to GitHub Pages:

```bash
./scripts/docs-deploy-ghpages.sh
```

GitHub Pages must be enabled in the repository settings before using the manual
deployment script.

**Troubleshooting**

- If `mkdocs` is not found, install the documentation extras with
  `python -m pip install -e ".[docs]"`.
- If API pages fail to render, verify the import paths in `mkdocs.yml` and that
  the package is installed in editable mode with `python -m pip install -e .`.
