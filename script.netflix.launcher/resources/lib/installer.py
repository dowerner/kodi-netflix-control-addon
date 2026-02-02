# -*- coding: utf-8 -*-
"""Installer module for netflix-remote-control application."""

import os
import subprocess
import shutil

import xbmc
import xbmcaddon
import xbmcvfs
import xbmcgui


class Installer:
    """Handles installation and updates of netflix-remote-control."""

    REPO_URL_DEFAULT = "https://github.com/dowerner/netflix-remote-control.git"
    BRANCH_DEFAULT = "main"

    def __init__(self):
        """Initialize the installer with addon settings."""
        self.addon = xbmcaddon.Addon()
        self._load_settings()

    def _load_settings(self):
        """Load settings from addon configuration."""
        self.repo_url = self.addon.getSettingString("github_repo") or self.REPO_URL_DEFAULT
        self.branch = self.addon.getSettingString("github_branch") or self.BRANCH_DEFAULT
        self.auto_update = self.addon.getSettingBool("auto_update")

        # Determine installation path
        custom_path = self.addon.getSettingString("install_path")
        if custom_path:
            self.install_path = custom_path
        else:
            # Default to addon's data directory
            addon_data = xbmcvfs.translatePath(
                self.addon.getAddonInfo("profile")
            )
            self.install_path = os.path.join(addon_data, "netflix-remote-control")

    @property
    def app_path(self) -> str:
        """Return the path to the netflix-remote-control application."""
        return self.install_path

    @property
    def venv_path(self) -> str:
        """Return the path to the virtual environment."""
        return os.path.join(self.install_path, "venv")

    @property
    def venv_python(self) -> str:
        """Return the path to the venv Python executable."""
        return os.path.join(self.venv_path, "bin", "python")

    @property
    def run_script(self) -> str:
        """Return the path to the run.py script."""
        return os.path.join(self.install_path, "run.py")

    def is_installed(self) -> bool:
        """Check if netflix-remote-control is installed and ready."""
        checks = [
            os.path.isdir(self.install_path),
            os.path.isfile(self.run_script),
            os.path.isdir(self.venv_path),
            os.path.isfile(self.venv_python),
        ]
        return all(checks)

    def install(self, progress_callback=None) -> bool:
        """
        Install netflix-remote-control from GitHub.

        Args:
            progress_callback: Optional callback(percent, message) for progress updates.

        Returns:
            True if installation succeeded, False otherwise.
        """
        try:
            if progress_callback:
                progress_callback(0, "Preparing installation...")

            # Ensure parent directory exists
            parent_dir = os.path.dirname(self.install_path)
            if not os.path.exists(parent_dir):
                os.makedirs(parent_dir)

            # Clone the repository
            if progress_callback:
                progress_callback(10, "Cloning repository...")

            if os.path.exists(self.install_path):
                xbmc.log(
                    f"Netflix Launcher: Removing existing installation at {self.install_path}",
                    xbmc.LOGINFO
                )
                shutil.rmtree(self.install_path)

            result = subprocess.run(
                ["git", "clone", "--branch", self.branch, "--depth", "1", self.repo_url, self.install_path],
                capture_output=True,
                text=True,
                timeout=120
            )

            if result.returncode != 0:
                xbmc.log(
                    f"Netflix Launcher: Git clone failed: {result.stderr}",
                    xbmc.LOGERROR
                )
                return False

            xbmc.log(
                f"Netflix Launcher: Cloned repository to {self.install_path}",
                xbmc.LOGINFO
            )

            # Create virtual environment
            if progress_callback:
                progress_callback(40, "Creating virtual environment...")

            result = subprocess.run(
                ["python3", "-m", "venv", self.venv_path],
                capture_output=True,
                text=True,
                timeout=60
            )

            if result.returncode != 0:
                xbmc.log(
                    f"Netflix Launcher: venv creation failed: {result.stderr}",
                    xbmc.LOGERROR
                )
                return False

            xbmc.log(
                f"Netflix Launcher: Created venv at {self.venv_path}",
                xbmc.LOGINFO
            )

            # Install dependencies
            if progress_callback:
                progress_callback(60, "Installing dependencies...")

            requirements_file = os.path.join(self.install_path, "requirements.txt")
            if os.path.isfile(requirements_file):
                result = subprocess.run(
                    [self.venv_python, "-m", "pip", "install", "-r", requirements_file],
                    capture_output=True,
                    text=True,
                    timeout=300,
                    cwd=self.install_path
                )

                if result.returncode != 0:
                    xbmc.log(
                        f"Netflix Launcher: pip install failed: {result.stderr}",
                        xbmc.LOGERROR
                    )
                    return False

                xbmc.log(
                    "Netflix Launcher: Dependencies installed successfully",
                    xbmc.LOGINFO
                )
            else:
                xbmc.log(
                    "Netflix Launcher: No requirements.txt found, skipping pip install",
                    xbmc.LOGWARNING
                )

            if progress_callback:
                progress_callback(100, "Installation complete!")

            return True

        except subprocess.TimeoutExpired:
            xbmc.log(
                "Netflix Launcher: Installation timed out",
                xbmc.LOGERROR
            )
            return False
        except Exception as e:
            xbmc.log(
                f"Netflix Launcher: Installation error: {e}",
                xbmc.LOGERROR
            )
            return False

    def update(self, progress_callback=None) -> bool:
        """
        Update netflix-remote-control to the latest version.

        Args:
            progress_callback: Optional callback(percent, message) for progress updates.

        Returns:
            True if update succeeded, False otherwise.
        """
        if not self.is_installed():
            xbmc.log(
                "Netflix Launcher: Cannot update - not installed",
                xbmc.LOGWARNING
            )
            return False

        try:
            if progress_callback:
                progress_callback(0, "Checking for updates...")

            # Fetch latest changes
            result = subprocess.run(
                ["git", "fetch", "origin", self.branch],
                capture_output=True,
                text=True,
                timeout=60,
                cwd=self.install_path
            )

            if result.returncode != 0:
                xbmc.log(
                    f"Netflix Launcher: Git fetch failed: {result.stderr}",
                    xbmc.LOGERROR
                )
                return False

            if progress_callback:
                progress_callback(30, "Pulling latest changes...")

            # Reset to latest
            result = subprocess.run(
                ["git", "reset", "--hard", f"origin/{self.branch}"],
                capture_output=True,
                text=True,
                timeout=60,
                cwd=self.install_path
            )

            if result.returncode != 0:
                xbmc.log(
                    f"Netflix Launcher: Git reset failed: {result.stderr}",
                    xbmc.LOGERROR
                )
                return False

            xbmc.log(
                "Netflix Launcher: Repository updated",
                xbmc.LOGINFO
            )

            if progress_callback:
                progress_callback(60, "Updating dependencies...")

            # Update dependencies
            requirements_file = os.path.join(self.install_path, "requirements.txt")
            if os.path.isfile(requirements_file):
                result = subprocess.run(
                    [self.venv_python, "-m", "pip", "install", "-r", requirements_file, "--upgrade"],
                    capture_output=True,
                    text=True,
                    timeout=300,
                    cwd=self.install_path
                )

                if result.returncode != 0:
                    xbmc.log(
                        f"Netflix Launcher: pip upgrade failed: {result.stderr}",
                        xbmc.LOGWARNING
                    )
                    # Non-fatal, continue

            if progress_callback:
                progress_callback(100, "Update complete!")

            return True

        except subprocess.TimeoutExpired:
            xbmc.log(
                "Netflix Launcher: Update timed out",
                xbmc.LOGERROR
            )
            return False
        except Exception as e:
            xbmc.log(
                f"Netflix Launcher: Update error: {e}",
                xbmc.LOGERROR
            )
            return False

    def check_dependencies(self) -> dict:
        """
        Check if system dependencies are available.

        Returns:
            Dictionary with dependency status.
        """
        deps = {
            "git": False,
            "python3": False,
            "browser": False,
        }

        # Check git
        try:
            result = subprocess.run(
                ["git", "--version"],
                capture_output=True,
                timeout=5
            )
            deps["git"] = result.returncode == 0
        except Exception:
            pass

        # Check python3
        try:
            result = subprocess.run(
                ["python3", "--version"],
                capture_output=True,
                timeout=5
            )
            deps["python3"] = result.returncode == 0
        except Exception:
            pass

        # Check for browser
        browser_path = self.addon.getSettingString("browser_path")
        if browser_path and os.path.isfile(browser_path):
            deps["browser"] = True
        else:
            # Check common browser locations
            browsers = [
                "/usr/bin/chromium",
                "/usr/bin/chromium-browser",
                "/usr/bin/google-chrome",
                "/usr/bin/google-chrome-stable",
                "/usr/bin/brave-browser",
            ]
            for browser in browsers:
                if os.path.isfile(browser):
                    deps["browser"] = True
                    break

        return deps

    def get_missing_dependencies(self) -> list:
        """Return list of missing dependencies."""
        deps = self.check_dependencies()
        return [name for name, available in deps.items() if not available]
