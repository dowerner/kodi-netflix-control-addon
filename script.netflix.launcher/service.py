# -*- coding: utf-8 -*-
"""
Netflix Launcher - Background Service.

This service runs in the background and monitors the netflix-remote-control
application when it's running. It provides:
- Player state synchronization for Kodi remote apps
- Playback control forwarding even when the input window is closed
"""

import sys
import os

import xbmc
import xbmcaddon

# Add lib directory to path
ADDON = xbmcaddon.Addon()
ADDON_PATH = ADDON.getAddonInfo("path")
LIB_PATH = os.path.join(ADDON_PATH, "resources", "lib")
if LIB_PATH not in sys.path:
    sys.path.insert(0, LIB_PATH)

from api_client import NetflixAPIClient, NetflixAPIError
from netflix_player import NetflixPlayer, PlayerMonitor


class NetflixService:
    """
    Background service for Netflix integration.
    
    This service monitors the netflix-remote-control API and maintains
    player state synchronization with Kodi, enabling remote app controls
    even when the main addon window is not visible.
    """

    def __init__(self):
        """Initialize the service."""
        self.addon = xbmcaddon.Addon()
        self.monitor = xbmc.Monitor()
        
        # Load settings
        self.port = self.addon.getSettingInt("api_port") or 8080
        self.host = self.addon.getSettingString("api_host") or "127.0.0.1"
        
        # Initialize components
        self.api_client = NetflixAPIClient(host=self.host, port=self.port)
        self.player = NetflixPlayer()
        self.player.set_api_client(self.api_client)
        self.player_monitor = PlayerMonitor(self.api_client, self.player)
        
        # State tracking
        self._api_was_available = False
        self._poll_interval = 2.0  # seconds between status checks
        self._fast_poll_interval = 0.5  # faster polling when in player mode
        
        xbmc.log("Netflix Service: Initialized", xbmc.LOGINFO)

    def run(self):
        """
        Main service loop.
        
        Runs until Kodi requests abort, monitoring the Netflix API
        and maintaining player state.
        """
        xbmc.log("Netflix Service: Starting main loop", xbmc.LOGINFO)

        while not self.monitor.abortRequested():
            try:
                self._poll_status()
            except Exception as e:
                xbmc.log(
                    f"Netflix Service: Error in poll loop: {e}",
                    xbmc.LOGERROR
                )

            # Determine poll interval based on state
            interval = self._get_poll_interval()
            
            # Wait for next poll or abort
            if self.monitor.waitForAbort(interval):
                break

        # Cleanup
        xbmc.log("Netflix Service: Shutting down", xbmc.LOGINFO)
        self._cleanup()

    def _poll_status(self):
        """Poll the Netflix API status and update player state."""
        api_available = self.api_client.is_available()

        # Detect API availability changes
        if api_available and not self._api_was_available:
            xbmc.log("Netflix Service: API became available", xbmc.LOGINFO)
            self._on_api_connected()
        elif not api_available and self._api_was_available:
            xbmc.log("Netflix Service: API became unavailable", xbmc.LOGINFO)
            self._on_api_disconnected()

        self._api_was_available = api_available

        # If API is available, check player status
        if api_available:
            self.player_monitor.check_status()

    def _on_api_connected(self):
        """Called when the Netflix API becomes available."""
        # The API is now available - start monitoring player state
        xbmc.log("Netflix Service: Connected to Netflix Remote Control", xbmc.LOGDEBUG)

    def _on_api_disconnected(self):
        """Called when the Netflix API becomes unavailable."""
        # Clean up player state
        self.player.stop_fake_playback()
        xbmc.log("Netflix Service: Disconnected from Netflix Remote Control", xbmc.LOGDEBUG)

    def _get_poll_interval(self) -> float:
        """
        Get the appropriate poll interval based on current state.
        
        Returns:
            Poll interval in seconds.
        """
        if not self._api_was_available:
            # API not available - poll slowly
            return self._poll_interval * 2
        
        if self.player_monitor.is_in_player_mode():
            # In player mode - poll faster for responsive controls
            return self._fast_poll_interval
        
        # Normal browsing - standard interval
        return self._poll_interval

    def _cleanup(self):
        """Clean up resources on shutdown."""
        self.player.stop_fake_playback()

    def on_settings_changed(self):
        """Called when addon settings change."""
        xbmc.log("Netflix Service: Settings changed, reloading", xbmc.LOGINFO)
        
        # Reload settings
        self.addon = xbmcaddon.Addon()
        new_port = self.addon.getSettingInt("api_port") or 8080
        new_host = self.addon.getSettingString("api_host") or "127.0.0.1"
        
        # Update API client if settings changed
        if new_port != self.port or new_host != self.host:
            self.port = new_port
            self.host = new_host
            self.api_client = NetflixAPIClient(host=self.host, port=self.port)
            self.player.set_api_client(self.api_client)
            self.player_monitor = PlayerMonitor(self.api_client, self.player)
            self._api_was_available = False
            xbmc.log("Netflix Service: API client reconfigured", xbmc.LOGINFO)


class ServiceMonitor(xbmc.Monitor):
    """Monitor for Kodi events that affect the service."""

    def __init__(self, service: NetflixService):
        """
        Initialize the monitor.
        
        Args:
            service: The NetflixService instance to notify.
        """
        super().__init__()
        self.service = service

    def onSettingsChanged(self):
        """Called when any addon settings change."""
        self.service.on_settings_changed()


def main():
    """Main entry point for the service."""
    xbmc.log("Netflix Service: Starting", xbmc.LOGINFO)
    
    service = NetflixService()
    
    # Replace the default monitor with our custom one
    service.monitor = ServiceMonitor(service)
    
    # Run the service
    service.run()
    
    xbmc.log("Netflix Service: Exited", xbmc.LOGINFO)


if __name__ == "__main__":
    main()
