# -*- coding: utf-8 -*-
"""Launcher module for netflix-remote-control process management."""

import os
import signal
import subprocess
import time
from typing import Optional

import xbmc
import xbmcaddon

from api_client import NetflixAPIClient, NetflixAPIError
from installer import Installer


class NetflixLauncher:
    """Manages the netflix-remote-control subprocess."""

    def __init__(self):
        """Initialize the launcher with addon settings."""
        self.addon = xbmcaddon.Addon()
        self.installer = Installer()
        self.process: Optional[subprocess.Popen] = None
        self.api_client: Optional[NetflixAPIClient] = None
        self._load_settings()

    def _load_settings(self):
        """Load settings from addon configuration."""
        self.port = self.addon.getSettingInt("api_port") or 8080
        self.host = self.addon.getSettingString("api_host") or "127.0.0.1"
        self.kiosk_mode = self.addon.getSettingBool("kiosk_mode")
        self.browser_path = self.addon.getSettingString("browser_path") or ""
        self.session_pin = self.addon.getSettingString("session_pin") or ""
        self.force_logout = self.addon.getSettingBool("force_logout")

        # Initialize API client
        self.api_client = NetflixAPIClient(host=self.host, port=self.port)

    def _build_command(self) -> list:
        """Build the command to launch netflix-remote-control."""
        cmd = [
            self.installer.venv_python,
            self.installer.run_script,
            "--port", str(self.port),
            "--host", self.host,
        ]

        if not self.kiosk_mode:
            cmd.append("--no-kiosk")

        if self.browser_path:
            cmd.extend(["--browser", self.browser_path])

        if self.session_pin:
            cmd.extend(["--pin", self.session_pin])

        return cmd

    def start(self) -> bool:
        """
        Start the netflix-remote-control application.

        Returns:
            True if the process started successfully, False otherwise.
        """
        if self.is_running():
            xbmc.log(
                "Netflix Launcher: Application is already running",
                xbmc.LOGWARNING
            )
            return True

        if not self.installer.is_installed():
            xbmc.log(
                "Netflix Launcher: Application is not installed",
                xbmc.LOGERROR
            )
            return False

        try:
            cmd = self._build_command()
            xbmc.log(
                f"Netflix Launcher: Starting with command: {' '.join(cmd)}",
                xbmc.LOGINFO
            )

            # Start the process
            self.process = subprocess.Popen(
                cmd,
                cwd=self.installer.app_path,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,  # Detach from Kodi's process group
            )

            xbmc.log(
                f"Netflix Launcher: Process started with PID {self.process.pid}",
                xbmc.LOGINFO
            )

            return True

        except Exception as e:
            xbmc.log(
                f"Netflix Launcher: Failed to start: {e}",
                xbmc.LOGERROR
            )
            self.process = None
            return False

    def stop(self, timeout: int = 10) -> bool:
        """
        Stop the netflix-remote-control application gracefully.

        Args:
            timeout: Seconds to wait for graceful shutdown before killing.

        Returns:
            True if the process was stopped, False if it wasn't running.
        """
        if not self.process:
            return False

        pid = self.process.pid
        xbmc.log(
            f"Netflix Launcher: Stopping process {pid}",
            xbmc.LOGINFO
        )

        # Clear session if force_logout is enabled
        if self.force_logout and self.api_client:
            try:
                self.api_client.clear_session()
                xbmc.log(
                    "Netflix Launcher: Session cleared",
                    xbmc.LOGINFO
                )
            except NetflixAPIError:
                pass  # Process might already be unresponsive

        try:
            # Try graceful termination first
            self.process.terminate()

            try:
                self.process.wait(timeout=timeout)
                xbmc.log(
                    f"Netflix Launcher: Process {pid} terminated gracefully",
                    xbmc.LOGINFO
                )
            except subprocess.TimeoutExpired:
                # Force kill if it doesn't respond
                xbmc.log(
                    f"Netflix Launcher: Process {pid} didn't terminate, killing",
                    xbmc.LOGWARNING
                )
                self.process.kill()
                self.process.wait(timeout=5)

        except Exception as e:
            xbmc.log(
                f"Netflix Launcher: Error stopping process: {e}",
                xbmc.LOGERROR
            )
            # Try to kill by PID as last resort
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass  # Already dead
            except Exception:
                pass

        self.process = None
        return True

    def is_running(self) -> bool:
        """
        Check if the netflix-remote-control process is running.

        Returns:
            True if the process is running, False otherwise.
        """
        if not self.process:
            return False

        # Check if process is still alive
        poll_result = self.process.poll()
        if poll_result is not None:
            xbmc.log(
                f"Netflix Launcher: Process exited with code {poll_result}",
                xbmc.LOGINFO
            )
            self.process = None
            return False

        return True

    def is_api_ready(self) -> bool:
        """
        Check if the API is responding.

        Returns:
            True if API is reachable, False otherwise.
        """
        if not self.api_client:
            return False
        return self.api_client.is_available()

    def wait_for_ready(self, timeout: int = 30, poll_interval: float = 0.5) -> bool:
        """
        Wait for the API to become ready.

        Args:
            timeout: Maximum seconds to wait.
            poll_interval: Seconds between API checks.

        Returns:
            True if API became ready, False if timeout.
        """
        monitor = xbmc.Monitor()
        start_time = time.time()

        while time.time() - start_time < timeout:
            if monitor.abortRequested():
                return False

            if not self.is_running():
                xbmc.log(
                    "Netflix Launcher: Process died while waiting for API",
                    xbmc.LOGERROR
                )
                return False

            if self.is_api_ready():
                xbmc.log(
                    "Netflix Launcher: API is ready",
                    xbmc.LOGINFO
                )
                return True

            # Use monitor.waitForAbort for interruptible sleep
            if monitor.waitForAbort(poll_interval):
                return False

        xbmc.log(
            "Netflix Launcher: Timeout waiting for API",
            xbmc.LOGERROR
        )
        return False

    def get_exit_code(self) -> Optional[int]:
        """
        Get the exit code of the process if it has terminated.

        Returns:
            Exit code or None if still running.
        """
        if not self.process:
            return None
        return self.process.poll()

    def get_output(self) -> tuple:
        """
        Get stdout and stderr from the process.

        Returns:
            Tuple of (stdout, stderr) strings.
        """
        if not self.process:
            return ("", "")

        try:
            stdout, stderr = self.process.communicate(timeout=0.1)
            return (
                stdout.decode("utf-8", errors="replace"),
                stderr.decode("utf-8", errors="replace")
            )
        except subprocess.TimeoutExpired:
            return ("", "")
        except Exception:
            return ("", "")
