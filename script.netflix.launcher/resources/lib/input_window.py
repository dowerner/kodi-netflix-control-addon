# -*- coding: utf-8 -*-
"""Input window for capturing CEC/remote inputs."""

import xbmc
import xbmcgui

from api_client import NetflixAPIClient, NetflixAPIError

# Kodi action IDs
ACTION_MOVE_LEFT = 1
ACTION_MOVE_RIGHT = 2
ACTION_MOVE_UP = 3
ACTION_MOVE_DOWN = 4
ACTION_SELECT_ITEM = 7
ACTION_PREVIOUS_MENU = 10
ACTION_SHOW_INFO = 11
ACTION_PAUSE = 12
ACTION_STOP = 13
ACTION_NEXT_ITEM = 14
ACTION_PREV_ITEM = 15
ACTION_STEP_FORWARD = 17
ACTION_STEP_BACK = 18
ACTION_PLAYER_FORWARD = 77
ACTION_PLAYER_REWIND = 78
ACTION_PLAYER_PLAY = 79
ACTION_MUTE = 91
ACTION_NAV_BACK = 92
ACTION_CONTEXT_MENU = 117
ACTION_BACKSPACE = 110
ACTION_ENTER = 7  # Same as SELECT_ITEM


class NetflixInputWindow(xbmcgui.Window):
    """
    Fullscreen window for capturing remote/CEC inputs.

    This window captures all input events from the remote control
    and translates them into API calls to netflix-remote-control.
    """

    def __init__(self):
        """Initialize the input window."""
        # xbmcgui.Window is a C++ class - don't pass any arguments
        xbmcgui.Window.__init__(self)
        self.api_client = None
        self.should_close = False
        self.exit_reason = None  # 'stop', 'back', 'error', 'abort'
        xbmc.log("Netflix Input Window: Initialized", xbmc.LOGINFO)

    def set_api_client(self, api_client: NetflixAPIClient):
        """
        Set the API client for making API calls.

        Args:
            api_client: The NetflixAPIClient instance.
        """
        self.api_client = api_client

    def onAction(self, action):
        """
        Handle input actions from remote/CEC.

        Args:
            action: The xbmcgui.Action object representing the input.
        """
        action_id = action.getId()

        xbmc.log(
            f"Netflix Input Window: Received action {action_id}",
            xbmc.LOGDEBUG
        )

        try:
            # Navigation actions
            if action_id == ACTION_MOVE_UP:
                self._navigate("up")
            elif action_id == ACTION_MOVE_DOWN:
                self._navigate("down")
            elif action_id == ACTION_MOVE_LEFT:
                self._navigate("left")
            elif action_id == ACTION_MOVE_RIGHT:
                self._navigate("right")

            # Selection
            elif action_id == ACTION_SELECT_ITEM:
                self._select()

            # Playback control
            elif action_id == ACTION_PAUSE:
                self._playpause()
            elif action_id == ACTION_PLAYER_PLAY:
                self._playpause()

            # Stop - exit the addon
            elif action_id == ACTION_STOP:
                xbmc.log(
                    "Netflix Input Window: Stop action received, closing",
                    xbmc.LOGINFO
                )
                self.exit_reason = "stop"
                self.should_close = True
                self.close()

            # Back/menu navigation
            elif action_id in (ACTION_PREVIOUS_MENU, ACTION_NAV_BACK):
                self._back()

            # Mute
            elif action_id == ACTION_MUTE:
                self._mute()

            # Context menu - open search
            elif action_id == ACTION_CONTEXT_MENU:
                self._open_search()

            # Info button - refresh element discovery
            elif action_id == ACTION_SHOW_INFO:
                self._refresh()

            # Skip forward/backward
            elif action_id in (ACTION_STEP_FORWARD, ACTION_PLAYER_FORWARD, ACTION_NEXT_ITEM):
                # Could be used for seeking in future
                pass
            elif action_id in (ACTION_STEP_BACK, ACTION_PLAYER_REWIND, ACTION_PREV_ITEM):
                # Could be used for seeking in future
                pass

            else:
                xbmc.log(
                    f"Netflix Input Window: Unhandled action {action_id}",
                    xbmc.LOGDEBUG
                )

        except NetflixAPIError as e:
            xbmc.log(
                f"Netflix Input Window: API error: {e}",
                xbmc.LOGWARNING
            )
            # Show brief notification
            xbmcgui.Dialog().notification(
                "Netflix",
                "Command failed",
                xbmcgui.NOTIFICATION_WARNING,
                2000
            )

    def _navigate(self, direction: str):
        """Navigate in a direction."""
        xbmc.log(
            f"Netflix Input Window: Navigate {direction}",
            xbmc.LOGDEBUG
        )
        self.api_client.navigate(direction)

    def _select(self):
        """Select the current item."""
        xbmc.log("Netflix Input Window: Select", xbmc.LOGDEBUG)
        self.api_client.select()

    def _playpause(self):
        """Toggle play/pause."""
        xbmc.log("Netflix Input Window: Play/Pause", xbmc.LOGDEBUG)
        self.api_client.playpause()

    def _back(self):
        """Go back."""
        xbmc.log("Netflix Input Window: Back", xbmc.LOGDEBUG)
        self.api_client.back()

    def _mute(self):
        """Toggle mute."""
        xbmc.log("Netflix Input Window: Mute", xbmc.LOGDEBUG)
        self.api_client.mute()

    def _refresh(self):
        """Refresh UI element discovery."""
        xbmc.log("Netflix Input Window: Refresh", xbmc.LOGDEBUG)
        self.api_client.refresh()
        xbmcgui.Dialog().notification(
            "Netflix",
            "UI refreshed",
            xbmcgui.NOTIFICATION_INFO,
            1500
        )

    def _open_search(self):
        """Open search dialog."""
        xbmc.log("Netflix Input Window: Opening search", xbmc.LOGDEBUG)

        # First open the search box on Netflix
        try:
            self.api_client.search_open()
        except NetflixAPIError:
            pass  # Might already be open

        # Show Kodi keyboard for search input
        keyboard = xbmc.Keyboard("", "Search Netflix")
        keyboard.doModal()

        if keyboard.isConfirmed():
            query = keyboard.getText()
            if query:
                xbmc.log(
                    f"Netflix Input Window: Searching for '{query}'",
                    xbmc.LOGDEBUG
                )
                try:
                    self.api_client.search(query)
                except NetflixAPIError as e:
                    xbmc.log(
                        f"Netflix Input Window: Search failed: {e}",
                        xbmc.LOGWARNING
                    )


class NetflixInputHandler:
    """
    Manages the input window lifecycle and monitors for shutdown.

    This class handles showing the window and monitoring both
    the subprocess health and Kodi abort requests.
    """

    def __init__(self, api_client: NetflixAPIClient, launcher):
        """
        Initialize the input handler.

        Args:
            api_client: The NetflixAPIClient instance.
            launcher: The NetflixLauncher instance for process monitoring.
        """
        self.api_client = api_client
        self.launcher = launcher
        self.window = None
        self.monitor = xbmc.Monitor()

    def run(self):
        """
        Run the input handler.

        Shows the input window and monitors for exit conditions.
        Returns when the window is closed or an exit condition is met.

        Returns:
            String indicating exit reason: 'stop', 'abort', 'process_died', 'error'
        """
        xbmc.log("Netflix Input Handler: Starting", xbmc.LOGINFO)

        # Create and show the window
        # Note: Window is created without args, then api_client is set via setter
        # This is required because xbmcgui.Window doesn't handle subclass args properly
        self.window = NetflixInputWindow()
        self.window.set_api_client(self.api_client)
        self.window.show()

        exit_reason = None

        try:
            # Main loop - monitor for exit conditions
            while not self.window.should_close:
                # Check if Kodi is shutting down
                if self.monitor.abortRequested():
                    xbmc.log(
                        "Netflix Input Handler: Kodi abort requested",
                        xbmc.LOGINFO
                    )
                    exit_reason = "abort"
                    break

                # Check if the netflix-remote-control process is still running
                if not self.launcher.is_running():
                    xbmc.log(
                        "Netflix Input Handler: Process died",
                        xbmc.LOGWARNING
                    )
                    exit_reason = "process_died"
                    break

                # Sleep briefly to avoid busy-waiting
                # Use waitForAbort for interruptible sleep
                if self.monitor.waitForAbort(0.5):
                    exit_reason = "abort"
                    break

            # Get exit reason from window if it was closed normally
            if not exit_reason:
                exit_reason = self.window.exit_reason or "unknown"

        except Exception as e:
            xbmc.log(
                f"Netflix Input Handler: Error in main loop: {e}",
                xbmc.LOGERROR
            )
            exit_reason = "error"

        finally:
            # Clean up
            if self.window:
                try:
                    self.window.close()
                except Exception:
                    pass
                self.window = None

        xbmc.log(
            f"Netflix Input Handler: Exiting with reason: {exit_reason}",
            xbmc.LOGINFO
        )

        return exit_reason
