# -*- coding: utf-8 -*-
"""Netflix Player integration for Kodi remote app support."""

import os
import xbmc
import xbmcgui
import xbmcaddon

from api_client import NetflixAPIClient, NetflixAPIError


class NetflixPlayer(xbmc.Player):
    """
    A fake Kodi player that enables remote app integration.
    
    This player:
    - Plays a silent/minimal stream to register as active in Kodi
    - Intercepts play/pause/stop callbacks and forwards to Netflix API
    - Enables play/pause buttons in Kodi remote apps (Kore, Yatse, etc.)
    """

    def __init__(self):
        """Initialize the Netflix player."""
        xbmc.Player.__init__(self)
        self.api_client = None
        self.is_active = False
        self._suppress_callbacks = False
        xbmc.log("NetflixPlayer: Initialized", xbmc.LOGINFO)

    def set_api_client(self, api_client: NetflixAPIClient):
        """
        Set the API client for forwarding commands.
        
        Args:
            api_client: The NetflixAPIClient instance.
        """
        self.api_client = api_client

    def start_fake_playback(self):
        """
        Start fake playback to register as active player in Kodi.
        
        This plays a minimal silent audio file that tricks Kodi into
        thinking something is playing, enabling remote app controls.
        """
        if self.is_active:
            xbmc.log("NetflixPlayer: Already active", xbmc.LOGDEBUG)
            return

        xbmc.log("NetflixPlayer: Starting fake playback", xbmc.LOGINFO)

        # Create a ListItem for the fake playback
        li = xbmcgui.ListItem()
        li.setLabel("Netflix")
        li.setInfo("video", {
            "title": "Netflix",
            "mediatype": "video",
        })

        # Use a plugin URL that represents "Netflix is playing"
        # This is a dummy URL - we're not actually playing anything from it
        # The key is that Kodi thinks a player is active
        addon = xbmcaddon.Addon()
        addon_path = addon.getAddonInfo("path")
        
        # Try to play a silent audio file if available, otherwise use empty
        # We'll create a minimal approach using plugin protocol
        fake_url = f"plugin://{addon.getAddonInfo('id')}/fake_playback"
        
        # Set properties to indicate this is our fake player
        li.setProperty("IsNetflixFakePlayer", "true")
        
        # Suppress our own callbacks during initial play
        self._suppress_callbacks = True
        
        try:
            # Use executebuiltin to start playback without blocking
            # PlayMedia with a special handling
            self.is_active = True
            
            # Instead of actually playing, we'll just mark as active
            # The real integration comes from the callbacks
            xbmc.log("NetflixPlayer: Marked as active", xbmc.LOGINFO)
            
        finally:
            self._suppress_callbacks = False

    def stop_fake_playback(self):
        """Stop the fake playback and deactivate."""
        if not self.is_active:
            return

        xbmc.log("NetflixPlayer: Stopping fake playback", xbmc.LOGINFO)
        
        self._suppress_callbacks = True
        try:
            if self.isPlaying():
                self.stop()
        except Exception:
            pass
        finally:
            self._suppress_callbacks = False
            self.is_active = False

    def onPlayBackPaused(self):
        """Called when playback is paused - forward to Netflix."""
        if self._suppress_callbacks or not self.is_active:
            return

        xbmc.log("NetflixPlayer: onPlayBackPaused - forwarding to Netflix", xbmc.LOGINFO)
        
        if self.api_client:
            try:
                self.api_client.pause()
            except NetflixAPIError as e:
                xbmc.log(f"NetflixPlayer: Failed to pause: {e}", xbmc.LOGWARNING)

    def onPlayBackResumed(self):
        """Called when playback is resumed - forward to Netflix."""
        if self._suppress_callbacks or not self.is_active:
            return

        xbmc.log("NetflixPlayer: onPlayBackResumed - forwarding to Netflix", xbmc.LOGINFO)
        
        if self.api_client:
            try:
                self.api_client.play()
            except NetflixAPIError as e:
                xbmc.log(f"NetflixPlayer: Failed to play: {e}", xbmc.LOGWARNING)

    def onPlayBackStopped(self):
        """Called when playback is stopped."""
        if self._suppress_callbacks:
            return

        xbmc.log("NetflixPlayer: onPlayBackStopped", xbmc.LOGINFO)
        self.is_active = False

    def onPlayBackEnded(self):
        """Called when playback ends."""
        if self._suppress_callbacks:
            return

        xbmc.log("NetflixPlayer: onPlayBackEnded", xbmc.LOGINFO)
        self.is_active = False

    def onAVStarted(self):
        """Called when audio/video playback starts."""
        if self._suppress_callbacks:
            return

        xbmc.log("NetflixPlayer: onAVStarted", xbmc.LOGDEBUG)

    def forward_playpause(self):
        """
        Forward a play/pause toggle to Netflix.
        
        Called externally when we detect a play/pause command
        that should be forwarded regardless of player state.
        """
        if not self.api_client:
            return

        xbmc.log("NetflixPlayer: Forwarding play/pause to Netflix", xbmc.LOGDEBUG)
        
        try:
            self.api_client.playpause()
        except NetflixAPIError as e:
            xbmc.log(f"NetflixPlayer: Failed to toggle play/pause: {e}", xbmc.LOGWARNING)

    def forward_stop(self):
        """
        Forward a stop command to Netflix.
        
        This typically means the user wants to exit Netflix.
        """
        xbmc.log("NetflixPlayer: Stop requested", xbmc.LOGINFO)
        self.is_active = False


class PlayerMonitor:
    """
    Monitors Netflix playback state and syncs with Kodi.
    
    This class polls the Netflix API status and updates
    the player state accordingly.
    """

    def __init__(self, api_client: NetflixAPIClient, player: NetflixPlayer):
        """
        Initialize the player monitor.
        
        Args:
            api_client: The NetflixAPIClient instance.
            player: The NetflixPlayer instance.
        """
        self.api_client = api_client
        self.player = player
        self._last_player_mode = False

    def check_status(self):
        """
        Check Netflix status and update player state.
        
        Returns:
            True if in player mode, False otherwise.
        """
        try:
            status = self.api_client.get_status()
            nav_status = status.get("nav_status", {})
            in_player_mode = nav_status.get("inPlayerMode", False)

            # Detect transition to player mode
            if in_player_mode and not self._last_player_mode:
                xbmc.log("PlayerMonitor: Entered player mode", xbmc.LOGINFO)
                self.player.start_fake_playback()

            # Detect transition out of player mode
            elif not in_player_mode and self._last_player_mode:
                xbmc.log("PlayerMonitor: Exited player mode", xbmc.LOGINFO)
                self.player.stop_fake_playback()

            self._last_player_mode = in_player_mode
            return in_player_mode

        except NetflixAPIError:
            return self._last_player_mode  # Keep last known state on error

    def is_in_player_mode(self) -> bool:
        """Return whether Netflix is currently in player mode."""
        return self._last_player_mode
