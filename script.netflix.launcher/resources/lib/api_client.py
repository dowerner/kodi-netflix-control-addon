# -*- coding: utf-8 -*-
"""API client for netflix-remote-control REST API."""

import json
import urllib.request
import urllib.error
from typing import Optional, Any

import xbmc


class NetflixAPIError(Exception):
    """Exception raised when API call fails."""

    def __init__(self, message: str, status_code: int = None):
        super().__init__(message)
        self.status_code = status_code


class NetflixAPIClient:
    """Client for interacting with netflix-remote-control REST API."""

    def __init__(self, host: str = "127.0.0.1", port: int = 8080, timeout: int = 10):
        """
        Initialize the API client.

        Args:
            host: API server host.
            port: API server port.
            timeout: Request timeout in seconds.
        """
        self.host = host
        self.port = port
        self.timeout = timeout
        self.base_url = f"http://{host}:{port}"

    def _request(
        self,
        method: str,
        endpoint: str,
        data: dict = None
    ) -> Optional[dict]:
        """
        Make an HTTP request to the API.

        Args:
            method: HTTP method (GET, POST).
            endpoint: API endpoint path.
            data: Optional JSON data for POST requests.

        Returns:
            Parsed JSON response or None.

        Raises:
            NetflixAPIError: If the request fails.
        """
        url = f"{self.base_url}{endpoint}"

        try:
            if data is not None:
                json_data = json.dumps(data).encode("utf-8")
                request = urllib.request.Request(
                    url,
                    data=json_data,
                    method=method,
                    headers={"Content-Type": "application/json"}
                )
            else:
                request = urllib.request.Request(url, method=method)

            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                if response.status == 204:
                    return None
                content = response.read().decode("utf-8")
                if content:
                    return json.loads(content)
                return None

        except urllib.error.HTTPError as e:
            xbmc.log(
                f"Netflix API: HTTP error {e.code} for {endpoint}: {e.reason}",
                xbmc.LOGWARNING
            )
            raise NetflixAPIError(f"HTTP {e.code}: {e.reason}", e.code)
        except urllib.error.URLError as e:
            xbmc.log(
                f"Netflix API: URL error for {endpoint}: {e.reason}",
                xbmc.LOGWARNING
            )
            raise NetflixAPIError(f"Connection failed: {e.reason}")
        except json.JSONDecodeError as e:
            xbmc.log(
                f"Netflix API: JSON decode error for {endpoint}: {e}",
                xbmc.LOGWARNING
            )
            raise NetflixAPIError(f"Invalid JSON response: {e}")
        except Exception as e:
            xbmc.log(
                f"Netflix API: Unexpected error for {endpoint}: {e}",
                xbmc.LOGERROR
            )
            raise NetflixAPIError(f"Unexpected error: {e}")

    def _get(self, endpoint: str) -> Optional[dict]:
        """Make a GET request."""
        return self._request("GET", endpoint)

    def _post(self, endpoint: str, data: dict = None) -> Optional[dict]:
        """Make a POST request."""
        return self._request("POST", endpoint, data)

    # Status endpoints

    def get_status(self) -> dict:
        """
        Get current status, context, and focused element.

        Returns:
            Status dictionary with current state.
        """
        return self._get("/status") or {}

    def is_available(self) -> bool:
        """
        Check if the API is available and responding.

        Returns:
            True if API is reachable, False otherwise.
        """
        try:
            self.get_status()
            return True
        except NetflixAPIError:
            return False

    # Playback control (keyboard-based)

    def play(self) -> None:
        """Start playback."""
        self._post("/control/play")

    def pause(self) -> None:
        """Pause playback."""
        self._post("/control/pause")

    def playpause(self) -> None:
        """Toggle play/pause."""
        self._post("/control/playpause")

    def fullscreen(self) -> None:
        """Toggle fullscreen."""
        self._post("/control/fullscreen")

    def mute(self) -> None:
        """Toggle mute."""
        self._post("/control/mute")

    def back(self) -> None:
        """Go back (Escape key)."""
        self._post("/control/back")

    # Navigation (mouse-based)

    def navigate(self, direction: str) -> None:
        """
        Move focus in a direction.

        Args:
            direction: One of "up", "down", "left", "right".
        """
        if direction not in ("up", "down", "left", "right"):
            raise ValueError(f"Invalid direction: {direction}")
        self._post("/control/navigate", {"direction": direction})

    def select(self) -> None:
        """Click the focused element."""
        self._post("/control/select")

    def home(self) -> None:
        """Go to Netflix home."""
        self._post("/control/home")

    def refresh(self) -> None:
        """Refresh UI element discovery."""
        self._post("/control/refresh")

    # Search

    def search_open(self) -> None:
        """Open the search box."""
        self._post("/control/search/open")

    def search(self, query: str) -> None:
        """
        Type search query.

        Args:
            query: Search text to enter.
        """
        self._post("/control/search", {"query": query})

    def search_clear(self) -> None:
        """Clear search input."""
        self._post("/control/search/clear")

    # Authentication

    def get_auth_status(self) -> dict:
        """
        Check login status.

        Returns:
            Authentication status dictionary.
        """
        return self._get("/auth/status") or {}

    def login(self) -> None:
        """Navigate to login page."""
        self._post("/auth/login")

    def save_session(self) -> dict:
        """
        Save current session.

        Returns:
            Dictionary containing the PIN.
        """
        return self._post("/auth/save") or {}

    def load_session(self, pin: str) -> None:
        """
        Load a stored session.

        Args:
            pin: The PIN for the stored session.
        """
        self._post("/auth/load", {"pin": pin})

    def clear_session(self) -> None:
        """Clear stored session."""
        self._post("/auth/clear")

    # Browser control

    def focus_browser(self) -> None:
        """
        Bring the browser window to the foreground.
        
        Note: This requires the upstream netflix-remote-control API
        to implement the /control/focus endpoint.
        """
        self._post("/control/focus")
