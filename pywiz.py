#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PyWiz: Professional Python Environment Manager
==============================================
Unified tool for uv, venv, conda, and pyenv.

Copyright (c) 2025
License: MIT
"""

import abc
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Type

# --- Configuration & Constants ---

VERSION = "3.1.0"
DEFAULT_PYTHON = "3.12"
MINICONDA_URL = "https://www.anaconda.com/docs/getting-started/miniconda/main"

# Try importing colorama, graceful fallback if missing
try:
    from colorama import Fore, Back, Style, init
    init(autoreset=True)
    HAS_COLOR = True
except ImportError:
    HAS_COLOR = False
    class MockStyle:
        NORMAL = BRIGHT = RESET_ALL = ""
    class MockColor:
        BLACK = RED = GREEN = YELLOW = BLUE = MAGENTA = CYAN = WHITE = ""
    Fore = Back = MockColor()
    Style = MockStyle()

class Emoji:
    PYTHON = "🐍"
    CONDA = "🪅"
    UV = "⚡"
    VENV = "📦"
    PYENV = "🔮"
    WRENCH = "🛠️ "
    CHECK = "✅"
    ERROR = "❌"
    WARNING = "⚠️ "
    FOLDER = "📁"
    DELETE = "🗑️ "
    ROCKET = "🚀"
    SECURE = "🔒"

# --- Templates ---

@dataclass
class ProjectTemplate:
    name: str
    description: str
    deps: List[str]
    pip_deps: List[str]

TEMPLATES = {
    "basic": ProjectTemplate(
        "basic", "Minimal setup with testing/linting",
        ["pytest>=7.4.0", "ruff>=0.1.0", "mypy>=1.7.0"], []
    ),
    "web": ProjectTemplate(
        "web", "Web development (FastAPI/Flask)",
        ["fastapi>=0.109.0", "uvicorn[standard]>=0.27.0", "pydantic>=2.5.0", "httpx>=0.26.0"], []
    ),
    "data": ProjectTemplate(
        "data", "Data Science stack",
        ["numpy>=1.26.0", "pandas>=2.1.0", "matplotlib>=3.8.0", "jupyterlab>=4.0.0"], []
    ),
    "ml": ProjectTemplate(
        "ml", "Machine Learning (PyTorch)",
        ["torch>=2.1.0", "scikit-learn>=1.3.0", "tqdm>=4.66.0"], []
    )
}

# --- Utilities ---

class UI:
    """Centralized UI handling for colors, printing, and inputs."""
    
    def __init__(self, quiet: bool = False, no_color: bool = False, no_emoji: bool = False):
        self.quiet = quiet
        self.use_color = HAS_COLOR and not no_color
        self.use_emoji = not no_emoji

    def fmt(self, text: str, color: str = Fore.WHITE, style: str = Style.NORMAL, emoji: str = "") -> str:
        c_code = (style + color) if self.use_color else ""
        reset = Style.RESET_ALL if self.use_color else ""
        e_icon = f"{emoji} " if (self.use_emoji and emoji) else ""
        return f"{c_code}{e_icon}{text}{reset}"

    def print(self, text: str, **kwargs) -> None:
        if not self.quiet:
            print(self.fmt(text, **kwargs))

    def header(self, text: str) -> None:
        if not self.quiet:
            print(f"\n{self.fmt(f' {text} ', color=Fore.WHITE, style=Back.BLUE)}\n")

    def ask(self, prompt: str, default: Optional[str] = None) -> str:
        default_str = f" [{default}]" if default else ""
        p_text = self.fmt(f"{prompt}{default_str}: ", color=Fore.CYAN)
        res = input(p_text).strip()
        return res if res else (default or "")

    def confirm(self, prompt: str, default: bool = False) -> bool:
        hint = "Y/n" if default else "y/N"
        res = self.ask(f"{prompt} ({hint})")
        if not res:
            return default
        return res.lower().startswith('y')

    def progress(self, text: str, duration: float = 1.0) -> None:
        if self.quiet: 
            return
        steps = 10
        sys.stdout.write(self.fmt(f"{text}...", color=Fore.YELLOW))
        sys.stdout.flush()
        for _ in range(steps):
            time.sleep(duration / steps)
            sys.stdout.write(".")
            sys.stdout.flush()
        print(self.fmt(" Done", color=Fore.GREEN))

class Safety:
    """Security validations."""
    
    @staticmethod
    def validate_local_path_deletion(path_str: str) -> Path:
        """
        Prevents arbitrary directory deletion. 
        Only allows deleting subdirectories of the current working directory.
        """
        cwd = Path.cwd().resolve()
        target = Path(path_str).resolve()
        
        # Security Check: Target must be inside CWD
        if cwd not in target.parents:
            raise PermissionError(f"Security Alert: Cannot modify directories outside current path ({cwd})")
        
        if target == cwd:
            raise PermissionError("Security Alert: Cannot delete current working directory.")
            
        return target

# --- Core Logic ---

class EnvBuilder(abc.ABC):
    """Abstract Base Class for all Environment Wizards."""

    def __init__(self, args: argparse.Namespace, ui: UI):
        self.args = args
        self.ui = ui
        self.name = args.name
        self.template = TEMPLATES.get(args.template, TEMPLATES["basic"])

    def run(self):
        """Main execution flow."""
        try:
            self.ui.header(f"Initializing {self.TOOL_NAME} Wizard")
            
            # 1. Validation & Setup
            if not self._check_tool_availability():
                return
            
            self.name = self._resolve_name()
            self._handle_existing_env()
            
            # 2. Creation
            python_ver = self._resolve_python()
            if not self.create_env(python_ver):
                return
            
            # 3. Configuration
            self.generate_config_files()
            
            # 4. Installation
            if self.args.install:
                self.install_dependencies()
                
            # 5. Extras
            if self.args.git_init or self.args.gitignore:
                self._setup_git()
            
            self._print_success()
            
        except PermissionError as e:
            self.ui.print(f"SECURITY ERROR: {e}", color=Fore.RED, emoji=Emoji.SECURE)
            sys.exit(1)
        except KeyboardInterrupt:
            self.ui.print("\nOperation cancelled.", color=Fore.YELLOW)
            sys.exit(0)
        except Exception as e:
            self.ui.print(f"Unexpected Error: {e}", color=Fore.RED, emoji=Emoji.ERROR)
            if not self.args.quiet:
                import traceback
                traceback.print_exc()
            sys.exit(1)

    @property
    @abc.abstractmethod
    def TOOL_NAME(self) -> str: pass
    
    @property
    @abc.abstractmethod
    def IS_LOCAL_DIR(self) -> bool: pass

    @abc.abstractmethod
    def _check_tool_availability(self) -> bool: pass

    @abc.abstractmethod
    def create_env(self, python_version: str) -> bool: pass

    @abc.abstractmethod
    def install_dependencies(self) -> None: pass
    
    @abc.abstractmethod
    def get_activation_cmd(self) -> str: pass

    def _resolve_name(self) -> str:
        if self.name: return self.name
        while True:
            name = self.ui.ask("Enter environment name")
            if name: return name
            self.ui.print("Name cannot be empty.", color=Fore.RED)

    def _resolve_python(self) -> str:
        if self.args.python: return self.args.python
        if self.args.non_interactive: return DEFAULT_PYTHON
        
        choice = self.ui.ask(f"Python version", default=DEFAULT_PYTHON)
        return choice

    def _handle_existing_env(self):
        exists = False
        
        if self.IS_LOCAL_DIR:
            if Path(self.name).exists():
                exists = True
        else:
            # For Conda/Pyenv, check list
            # Simplified check using simple directory existence or simple command is hard
            # We will rely on the tool's output or a simple check in the builder
            pass 

        if exists or (not self.IS_LOCAL_DIR and self._check_central_env_exists()):
            if self.args.force:
                self._delete_env()
            elif self.ui.confirm(f"Environment '{self.name}' exists. Delete and recreate?", default=False):
                self._delete_env()
            else:
                self.ui.print("Exiting to avoid overwrite.", color=Fore.YELLOW)
                sys.exit(0)

    def _check_central_env_exists(self) -> bool:
        return False # Default for overrides

    def _delete_env(self):
        if self.IS_LOCAL_DIR:
            try:
                # Enforce security check before deletion
                safe_path = Safety.validate_local_path_deletion(self.name)
                self.ui.print(f"Removing {safe_path}...", color=Fore.YELLOW, emoji=Emoji.DELETE)
                shutil.rmtree(safe_path)
            except PermissionError as e:
                self.ui.print(str(e), color=Fore.RED, emoji=Emoji.SECURE)
                sys.exit(1)
        else:
            self._delete_central_env()

    def _delete_central_env(self):
        pass # Override for Conda/Pyenv

    def generate_config_files(self):
        """Generates requirements.txt or pyproject.toml."""
        if self.args.no_config: return

        self.ui.print("Generating configuration files...", color=Fore.CYAN)
        
        # Requirements.txt
        # If it's a central env, we still put requirements.txt in current dir or skip?
        # Standard practice: put in current dir.
        req_path = Path("requirements.txt")
        if self.IS_LOCAL_DIR:
            req_path = Path(self.name) / "requirements.txt"
        else:
            # For Conda/Pyenv, we create it in CWD if it doesn't exist to avoid clutter
            pass
            
        with open(req_path, "w") as f:
            f.write(f"# Generated by PyWiz for {self.args.template}\n")
            f.write("\n".join(self.template.deps + self.template.pip_deps))
        
        # Optional: VS Code settings
        if self.args.vscode:
            self._setup_vscode()

    def _setup_vscode(self):
        vscode_dir = Path(".vscode")
        vscode_dir.mkdir(exist_ok=True)
        
        interpreter_path = self._get_interpreter_path()
        
        settings = {
            "python.defaultInterpreterPath": interpreter_path,
            "python.analysis.typeCheckingMode": "basic"
        }
        
        # Merge if exists
        settings_file = vscode_dir / "settings.json"
        if settings_file.exists():
            try:
                with open(settings_file, "r") as f:
                    existing = json.load(f)
                existing.update(settings)
                settings = existing
            except json.JSONDecodeError:
                pass

        with open(settings_file, "w") as f:
            json.dump(settings, f, indent=4)

    def _setup_git(self):
        if self.args.gitignore:
            git_ignore = Path(".gitignore")
            entry = f"\n{self.name}/\n" if self.IS_LOCAL_DIR else f"\n# {self.name} is a global env\n"
            
            if self.IS_LOCAL_DIR:
                if not git_ignore.exists() or entry not in git_ignore.read_text():
                    with open(git_ignore, "a") as f:
                        f.write(entry)
                    self.ui.print("Added environment to .gitignore", color=Fore.GREEN, emoji=Emoji.CHECK)

    def _print_success(self):
        self.ui.header("Setup Complete!")
        self.ui.print("Activate your environment:", color=Fore.GREEN, emoji=Emoji.ROCKET)
        self.ui.print(f"  {self.get_activation_cmd()}", style=Style.BRIGHT)

    @abc.abstractmethod
    def _get_interpreter_path(self) -> str: pass

# --- Implementations ---

class UvBuilder(EnvBuilder):
    TOOL_NAME = "uv"
    IS_LOCAL_DIR = True
    
    def _check_tool_availability(self) -> bool:
        if not shutil.which("uv"):
            self.ui.print("uv not found. Install with: curl -LsSf https://astral.sh/uv/install.sh | sh", color=Fore.RED)
            return False
        return True

    def create_env(self, python_version: str) -> bool:
        self.ui.progress(f"Creating uv venv (Python {python_version})")
        cmd = ["uv", "venv", self.name, "--python", python_version]
        return subprocess.run(cmd).returncode == 0

    def install_dependencies(self) -> None:
        self.ui.progress("Syncing dependencies with uv pip")
        # On Windows vs Unix, uv handles path resolution, but explicit is safer
        py_path = self._get_interpreter_path().replace("${workspaceFolder}/", "")
        # Adjust for nested path if IS_LOCAL
        if not os.path.isabs(py_path):
            py_path = str(Path(self.name) / ("Scripts/python.exe" if platform.system()=="Windows" else "bin/python"))

        cmd = ["uv", "pip", "install", "-p", py_path, "-r", str(Path(self.name)/"requirements.txt")]
        subprocess.run(cmd)

    def get_activation_cmd(self) -> str:
        if platform.system() == "Windows":
            return f".\\{self.name}\\Scripts\\activate"
        return f"source {self.name}/bin/activate"

    def _get_interpreter_path(self) -> str:
        if platform.system() == "Windows":
            return f"${{workspaceFolder}}/{self.name}/Scripts/python.exe"
        return f"${{workspaceFolder}}/{self.name}/bin/python"

class VenvBuilder(EnvBuilder):
    TOOL_NAME = "venv"
    IS_LOCAL_DIR = True

    def _check_tool_availability(self) -> bool:
        return True # Built-in

    def create_env(self, python_version: str) -> bool:
        self.ui.progress(f"Creating standard venv")
        # Note: Standard venv uses the running python interpreter
        cmd = [sys.executable, "-m", "venv", self.name]
        return subprocess.run(cmd).returncode == 0

    def install_dependencies(self) -> None:
        self.ui.progress("Installing dependencies with pip")
        pip_path = Path(self.name) / ("Scripts" if platform.system() == "Windows" else "bin") / "pip"
        cmd = [str(pip_path), "install", "-r", str(Path(self.name)/"requirements.txt")]
        subprocess.run(cmd)

    def get_activation_cmd(self) -> str:
        if platform.system() == "Windows":
            return f".\\{self.name}\\Scripts\\activate"
        return f"source {self.name}/bin/activate"

    def _get_interpreter_path(self) -> str:
        if platform.system() == "Windows":
            return f"${{workspaceFolder}}/{self.name}/Scripts/python.exe"
        return f"${{workspaceFolder}}/{self.name}/bin/python"

class CondaBuilder(EnvBuilder):
    TOOL_NAME = "conda"
    IS_LOCAL_DIR = False

    def _check_tool_availability(self) -> bool:
        if not shutil.which("conda"):
            self.ui.print("Conda executable not found.", color=Fore.RED)
            self.ui.print(f"We recommend installing Miniconda: {MINICONDA_URL}", color=Fore.CYAN)
            return False
        return True

    def _check_central_env_exists(self) -> bool:
        try:
            res = subprocess.run(["conda", "env", "list", "--json"], capture_output=True, text=True)
            envs = json.loads(res.stdout).get("envs", [])
            # Simple check if path ends with name (approximate)
            return any(Path(e).name == self.name for e in envs)
        except:
            return False

    def _delete_central_env(self):
        self.ui.print(f"Removing Conda env '{self.name}'...", color=Fore.YELLOW)
        subprocess.run(["conda", "env", "remove", "-n", self.name, "-y"])

    def create_env(self, python_version: str) -> bool:
        self.ui.progress(f"Creating Conda/Miniconda environment")
        cmd = ["conda", "create", "-n", self.name, f"python={python_version}", "-y"]
        if self.args.channels:
            for c in self.args.channels.split(','):
                cmd.extend(["-c", c])
        return subprocess.run(cmd).returncode == 0

    def generate_config_files(self):
        if self.args.no_config: return
        self.ui.print("Generating environment.yml...", color=Fore.CYAN)
        
        with open("environment.yml", "w") as f:
            f.write(f"name: {self.name}\n")
            f.write("channels:\n  - conda-forge\n  - defaults\n")
            f.write("dependencies:\n")
            f.write(f"  - python={DEFAULT_PYTHON}\n")
            for dep in self.template.deps:
                f.write(f"  - {dep}\n")
            if self.template.pip_deps:
                f.write("  - pip:\n")
                for p in self.template.pip_deps:
                    f.write(f"    - {p}\n")

    def install_dependencies(self) -> None:
        self.ui.progress("Updating Conda environment")
        cmd = ["conda", "env", "update", "-n", self.name, "-f", "environment.yml"]
        subprocess.run(cmd)

    def get_activation_cmd(self) -> str:
        return f"conda activate {self.name}"

    def _get_interpreter_path(self) -> str:
        # Best guess for VS Code, though usually 'conda run' is better
        # We rely on user selecting the named env in VS Code usually
        return f"~/.conda/envs/{self.name}/bin/python"

class PyenvBuilder(EnvBuilder):
    TOOL_NAME = "pyenv"
    IS_LOCAL_DIR = False
    
    def _check_tool_availability(self) -> bool:
        if not shutil.which("pyenv"):
            self.ui.print("pyenv not found.", color=Fore.RED)
            self.ui.print("Install from: https://github.com/pyenv/pyenv#installation", color=Fore.CYAN)
            return False
        return True

    def _check_central_env_exists(self) -> bool:
        try:
            res = subprocess.run(["pyenv", "versions"], capture_output=True, text=True)
            return f" {self.name}\n" in res.stdout or res.stdout.endswith(f" {self.name}")
        except:
            return False

    def _delete_central_env(self):
        self.ui.print(f"Uninstalling pyenv-virtualenv '{self.name}'...", color=Fore.YELLOW)
        # pyenv uninstall -f <name>
        subprocess.run(["pyenv", "uninstall", "-f", self.name])

    def create_env(self, python_version: str) -> bool:
        self.ui.progress(f"Creating pyenv virtualenv ({python_version})")
        # 1. Check if python version exists, if not warn
        res = subprocess.run(["pyenv", "versions"], capture_output=True, text=True)
        if python_version not in res.stdout:
            self.ui.print(f"Python {python_version} not installed in pyenv.", color=Fore.YELLOW)
            if self.ui.confirm(f"Attempt to install Python {python_version} now? (Slow)", default=False):
                 subprocess.run(["pyenv", "install", python_version])
            else:
                return False

        # 2. Create virtualenv
        cmd = ["pyenv", "virtualenv", python_version, self.name]
        ret = subprocess.run(cmd).returncode
        
        if ret == 0:
            # 3. Set local (creates .python-version)
            subprocess.run(["pyenv", "local", self.name])
            return True
        return False

    def install_dependencies(self) -> None:
        self.ui.progress("Installing dependencies via pyenv exec pip")
        # We rely on 'pyenv local' having been set in create_env
        cmd = ["pyenv", "exec", "pip", "install", "-r", "requirements.txt"]
        subprocess.run(cmd)

    def get_activation_cmd(self) -> str:
        return "pyenv activate " + self.name

    def _get_interpreter_path(self) -> str:
        # Get exact path using pyenv prefix
        try:
            res = subprocess.run(["pyenv", "prefix", self.name], capture_output=True, text=True)
            prefix = res.stdout.strip()
            return f"{prefix}/bin/python"
        except:
            return "python"

# --- Main Entry Point ---

def main():
    parser = argparse.ArgumentParser(description=f"PyWiz v{VERSION} - Professional Python Environment Manager")
    parser.add_argument("--version", action="version", version=f"PyWiz v{VERSION}")
    
    subparsers = parser.add_subparsers(dest="command", required=True, help="Environment Type")

    # Shared Arguments
    parent_parser = argparse.ArgumentParser(add_help=False)
    parent_parser.add_argument("-n", "--name", help="Environment Name")
    parent_parser.add_argument("-p", "--python", help="Python Version (e.g., 3.11)")
    parent_parser.add_argument("-f", "--force", action="store_true", help="Overwrite existing")
    parent_parser.add_argument("-t", "--template", choices=TEMPLATES.keys(), default="basic", help="Project Template")
    parent_parser.add_argument("--install", action="store_true", help="Install dependencies immediately")
    parent_parser.add_argument("--no-config", action="store_true", help="Skip config file generation")
    parent_parser.add_argument("--vscode", action="store_true", help="Generate VS Code settings")
    parent_parser.add_argument("--gitignore", action="store_true", help="Add to .gitignore")
    
    # UI Flags
    parent_parser.add_argument("-q", "--quiet", action="store_true", help="Suppress output")
    parent_parser.add_argument("--no-color", action="store_true", help="Disable color")
    parent_parser.add_argument("--no-emoji", action="store_true", help="Disable emojis")
    parent_parser.add_argument("--non-interactive", action="store_true", help="Fail instead of prompting")

    # Subcommands
    uv_parser = subparsers.add_parser("uv", parents=[parent_parser], help="Create uv environment (Local)")
    venv_parser = subparsers.add_parser("venv", parents=[parent_parser], help="Create standard venv (Local)")
    
    conda_parser = subparsers.add_parser("conda", parents=[parent_parser], help="Create Conda/Miniconda environment (Global)")
    conda_parser.add_argument("-c", "--channels", help="Comma-separated conda channels")
    
    pyenv_parser = subparsers.add_parser("pyenv", parents=[parent_parser], help="Create Pyenv virtualenv (Global)")

    args = parser.parse_args()
    
    ui = UI(args.quiet, args.no_color, args.no_emoji)
    
    builders: Dict[str, Type[EnvBuilder]] = {
        "uv": UvBuilder,
        "venv": VenvBuilder,
        "conda": CondaBuilder,
        "pyenv": PyenvBuilder
    }
    
    builder_cls = builders[args.command]
    builder = builder_cls(args, ui)
    builder.run()

if __name__ == "__main__":
    main()