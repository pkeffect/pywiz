# 🧙‍♂️ PyWiz: Professional Python Environment Manager

> The unified, secure, and modern wizard for creating Python environments.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)

**PyWiz** consolidates `uv`, `conda`, `pyenv`, and standard `venv` workflows into a single, robust CLI tool. It features security protections against accidental deletions, modern dependency templates, and IDE integration.

## 🚀 Quick Start

### Installation

PyWiz is a single-file script. You can run it directly or add it to your path.

```bash
# Download the script
curl -O https://raw.githubusercontent.com/yourusername/pywiz/main/pywiz.py

# Make it executable (Unix)
chmod +x pywiz.py

# Run it
python pywiz.py --help
```

### Usage Examples

**1. The Modern Choice (uv):**
Creates a virtual environment using `uv` (extremely fast) with a Web Development template.
```bash
python pywiz.py uv -n my-app -t web --install --vscode
```

**2. The Data Science Choice (Conda):**
Creates a Conda environment with Python 3.11 and generates an `environment.yml`.
```bash
python pywiz.py conda -n data-proj -p 3.11 -t data
```

**3. The Standard Choice (venv):**
Standard library usage, safe for servers without extra tools.
```bash
python pywiz.py venv -n simple-env --gitignore
```

## 🛠️ Features

- **🛡️ Security First:** Path traversal protection prevents accidental deletion of system or parent directories.
- **⚡ Multiple Backends:** Support for `uv`, `conda`, and `venv` in one tool.
- **📝 Templates (2025):** 
  - `basic`: Pytest, Ruff, Mypy
  - `web`: FastAPI, Pydantic v2, Uvicorn
  - `data`: Pandas 2.x, JupyterLab 4.x
  - `ml`: PyTorch, Scikit-Learn
- **💻 IDE Ready:** Auto-generates `.vscode/settings.json` for immediate intellisense.
- **🎨 Beautiful UI:** Progress bars, colored output, and emojis (can be disabled).

## 📋 Command Reference

### Global Options
- `-n, --name`: Environment name (interactive if omitted)
- `-f, --force`: Overwrite existing environment
- `-t, --template`: Template to use (`basic`, `web`, `data`, `ml`)
- `--install`: Install dependencies immediately after creation
- `--vscode`: Generate VS Code configuration
- `--gitignore`: Add environment directory to .gitignore

### Backend Specifics

**`pywiz.py uv`**
- Uses `uv venv` and `uv pip`.
- Requires [uv](https://github.com/astral-sh/uv) installed.

**`pywiz.py conda`**
- Uses `conda create` and `environment.yml`.
- Supports `--channels`.

**`pywiz.py venv`**
- Uses standard library `venv`.

**`pywiz.py conda`**
- Supports both **Anaconda** and **Miniconda**.
- If Conda is missing, PyWiz will provide the [official Miniconda installation link](https://www.anaconda.com/docs/getting-started/miniconda/main).
- Uses `conda create` and `environment.yml`.

**`pywiz.py pyenv`**
- Integrates with [pyenv](https://github.com/pyenv/pyenv).
- Automatically runs `pyenv local <name>` to create a `.python-version` file.
- Checks if the requested Python version is installed in pyenv; offers to install it if missing.

## 🤝 Contributing

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add some amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

Distributed under the MIT License.
```

### Summary of Changes

1.  **Safety First:** The `Safety` class in `pywiz.py` now explicitly checks `cwd not in target.parents` before deleting anything. This prevents the "delete my parent directory" vulnerability found in the audit.
2.  **DRY (Don't Repeat Yourself):** All UI logic (`UI` class) and common setup logic (`EnvBuilder` class) is written once. Adding a new backend (e.g., `poetry`) would now only take ~20 lines of code.
3.  **Dependency Handling:** The script still runs with zero dependencies (only standard library), but optionally enhances itself if `colorama` is present, maintaining the ease of distribution.