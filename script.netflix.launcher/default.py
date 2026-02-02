# -*- coding: utf-8 -*-
"""
Netflix Launcher - Main entry point.

This addon launches and controls the netflix-remote-control application,
providing a TV-like Netflix experience via CEC/remote inputs.
"""

import sys
import os

import xbmc
import xbmcaddon
import xbmcgui

# Add lib directory to path
ADDON = xbmcaddon.Addon()
ADDON_PATH = ADDON.getAddonInfo("path")
LIB_PATH = os.path.join(ADDON_PATH, "resources", "lib")
if LIB_PATH not in sys.path:
    sys.path.insert(0, LIB_PATH)

from installer import Installer
from launcher import NetflixLauncher
from api_client import NetflixAPIClient, NetflixAPIError
from input_window import NetflixInputHandler
from netflix_player import NetflixPlayer, PlayerMonitor


def parse_action() -> str:
    """
    Parse the action from command line arguments.
    
    Returns:
        Action string ('launch', 'reinstall', etc.)
    """
    # sys.argv for Kodi scripts: [plugin_path, handle, query_string]
    # For RunScript: [script_path, arg1, arg2, ...]
    for arg in sys.argv[1:]:
        if arg.startswith("action="):
            return arg.split("=", 1)[1]
    return "launch"


def show_progress(message: str, percent: int = 0):
    """Create a progress dialog."""
    dialog = xbmcgui.DialogProgress()
    dialog.create("Netflix Launcher", message)
    dialog.update(percent)
    return dialog


def check_and_install(installer: Installer) -> bool:
    """
    Check if netflix-remote-control is installed, install if needed.

    Args:
        installer: The Installer instance.

    Returns:
        True if installed/ready, False if installation failed.
    """
    # Check system dependencies first
    missing_deps = installer.get_missing_dependencies()
    if missing_deps:
        dep_list = ", ".join(missing_deps)
        xbmc.log(
            f"Netflix Launcher: Missing dependencies: {dep_list}",
            xbmc.LOGERROR
        )
        xbmcgui.Dialog().ok(
            "Netflix Launcher",
            f"Missing system dependencies: {dep_list}\n\n"
            "Please install them and try again."
        )
        return False

    # Check if already installed
    if installer.is_installed():
        xbmc.log("Netflix Launcher: Application already installed", xbmc.LOGINFO)

        # Check for updates if enabled
        if installer.auto_update:
            dialog = show_progress("Checking for updates...", 0)
            try:
                def update_progress(percent, message):
                    dialog.update(percent, message)

                installer.update(progress_callback=update_progress)
            except Exception as e:
                xbmc.log(
                    f"Netflix Launcher: Update check failed: {e}",
                    xbmc.LOGWARNING
                )
            finally:
                dialog.close()

        return True

    # Not installed - prompt user
    proceed = xbmcgui.Dialog().yesno(
        "Netflix Launcher",
        "Netflix Remote Control is not installed.\n\n"
        "Would you like to install it now?\n"
        "This will download from GitHub and set up the application."
    )

    if not proceed:
        return False

    # Show installation progress
    dialog = show_progress("Installing Netflix Remote Control...", 0)

    def install_progress(percent, message):
        dialog.update(percent, message)

    try:
        success = installer.install(progress_callback=install_progress)
        if not success:
            dialog.close()
            xbmcgui.Dialog().ok(
                "Netflix Launcher",
                "Installation failed.\n\n"
                "Check the Kodi log for details."
            )
            return False

        dialog.close()
        xbmcgui.Dialog().notification(
            "Netflix Launcher",
            "Installation complete!",
            xbmcgui.NOTIFICATION_INFO,
            3000
        )
        return True

    except Exception as e:
        dialog.close()
        xbmc.log(
            f"Netflix Launcher: Installation exception: {e}",
            xbmc.LOGERROR
        )
        xbmcgui.Dialog().ok(
            "Netflix Launcher",
            f"Installation error:\n{e}"
        )
        return False


def try_reattach_existing_session(api_client: NetflixAPIClient) -> bool:
    """
    Try to reattach to an existing netflix-remote-control session.

    Args:
        api_client: The API client to check.

    Returns:
        True if successfully reattached, False if no existing session.
    """
    xbmc.log("Netflix Launcher: Checking for existing session...", xbmc.LOGINFO)

    if not api_client.is_available():
        xbmc.log("Netflix Launcher: No existing session found", xbmc.LOGINFO)
        return False

    xbmc.log("Netflix Launcher: Found existing session, reattaching...", xbmc.LOGINFO)

    # Try to bring browser to focus (requires upstream API support)
    try:
        api_client.focus_browser()
        xbmc.log("Netflix Launcher: Browser focus requested", xbmc.LOGINFO)
    except NetflixAPIError as e:
        # This is expected until the upstream API is implemented
        xbmc.log(
            f"Netflix Launcher: Could not focus browser (expected): {e}",
            xbmc.LOGDEBUG
        )

    return True


def run_netflix_session(api_client: NetflixAPIClient, launcher=None):
    """
    Run the Netflix input handling session.

    Args:
        api_client: The API client for Netflix control.
        launcher: Optional launcher instance for process monitoring.

    Returns:
        Exit reason string.
    """
    # Create player for remote app integration
    player = NetflixPlayer()
    player.set_api_client(api_client)

    # Create player monitor
    player_monitor = PlayerMonitor(api_client, player)

    # Show notification
    xbmcgui.Dialog().notification(
        "Netflix",
        "Press STOP to exit Netflix",
        xbmcgui.NOTIFICATION_INFO,
        5000
    )

    # Run input handler (blocks until exit)
    xbmc.log("Netflix Launcher: Starting input handler", xbmc.LOGINFO)

    handler = NetflixInputHandler(
        api_client=api_client,
        launcher=launcher,
        player=player
    )

    exit_reason = handler.run(check_focus_loss=True)

    xbmc.log(
        f"Netflix Launcher: Input handler exited: {exit_reason}",
        xbmc.LOGINFO
    )

    # Clean up player
    player.stop_fake_playback()

    return exit_reason


def handle_exit_reason(exit_reason: str, launcher=None):
    """
    Handle the exit reason with appropriate notifications and cleanup.

    Args:
        exit_reason: The reason for exiting.
        launcher: Optional launcher to stop on certain exit reasons.
    """
    if exit_reason == "process_died":
        xbmcgui.Dialog().notification(
            "Netflix",
            "Netflix has stopped unexpectedly",
            xbmcgui.NOTIFICATION_WARNING,
            5000
        )
    elif exit_reason == "stop":
        xbmcgui.Dialog().notification(
            "Netflix",
            "Netflix closed",
            xbmcgui.NOTIFICATION_INFO,
            3000
        )
        # Stop the subprocess when user explicitly stops
        if launcher:
            launcher.stop()
    elif exit_reason == "focus_lost":
        xbmcgui.Dialog().notification(
            "Netflix",
            "Netflix running in background",
            xbmcgui.NOTIFICATION_INFO,
            3000
        )
        # Don't stop the subprocess - user just navigated away
        # They can re-launch the addon to get back
    elif exit_reason == "abort":
        # Kodi is shutting down - stop everything
        if launcher:
            launcher.stop()


def main():
    """Main entry point for the addon."""
    xbmc.log("Netflix Launcher: Starting", xbmc.LOGINFO)

    # Initialize components
    installer = Installer()
    launcher = NetflixLauncher()

    try:
        # Step 1: Check if API is already running (reattach scenario)
        api_client = NetflixAPIClient(
            host=launcher.host,
            port=launcher.port
        )

        if try_reattach_existing_session(api_client):
            # Existing session found - just show input window
            xbmc.log("Netflix Launcher: Reattaching to existing session", xbmc.LOGINFO)

            xbmcgui.Dialog().notification(
                "Netflix",
                "Reconnected to Netflix",
                xbmcgui.NOTIFICATION_INFO,
                2000
            )

            # Run session without launcher (process already running externally)
            exit_reason = run_netflix_session(api_client, launcher=None)
            handle_exit_reason(exit_reason, launcher=None)
            return

        # Step 2: No existing session - check/perform installation
        if not check_and_install(installer):
            xbmc.log("Netflix Launcher: Installation check failed", xbmc.LOGINFO)
            return

        # Step 3: Show startup progress
        dialog = show_progress("Starting Netflix...", 0)

        try:
            # Step 4: Launch the application
            dialog.update(20, "Launching Netflix Remote Control...")

            if not launcher.start():
                dialog.close()
                xbmcgui.Dialog().ok(
                    "Netflix Launcher",
                    "Failed to start Netflix Remote Control.\n\n"
                    "Check the Kodi log for details."
                )
                return

            # Step 5: Wait for API to be ready
            dialog.update(50, "Waiting for Netflix to initialize...")

            if not launcher.wait_for_ready(timeout=60):
                dialog.close()

                # Check if process died
                if not launcher.is_running():
                    xbmcgui.Dialog().ok(
                        "Netflix Launcher",
                        "Netflix Remote Control crashed during startup.\n\n"
                        "Check the Kodi log for details."
                    )
                else:
                    xbmcgui.Dialog().ok(
                        "Netflix Launcher",
                        "Netflix Remote Control is not responding.\n\n"
                        "The application started but the API is not reachable."
                    )

                launcher.stop()
                return

            dialog.update(100, "Netflix is ready!")
            dialog.close()

        except Exception as e:
            dialog.close()
            raise e

        # Step 6: Run Netflix session
        exit_reason = run_netflix_session(launcher.api_client, launcher=launcher)

        # Step 7: Handle exit
        handle_exit_reason(exit_reason, launcher=launcher)

    except Exception as e:
        xbmc.log(
            f"Netflix Launcher: Unhandled exception: {e}",
            xbmc.LOGERROR
        )
        xbmcgui.Dialog().ok(
            "Netflix Launcher",
            f"An error occurred:\n{e}"
        )
        # Stop launcher on error
        launcher.stop()

    finally:
        xbmc.log("Netflix Launcher: Exiting", xbmc.LOGINFO)


def do_reinstall():
    """
    Reinstall the netflix-remote-control application.
    
    This removes the existing installation and downloads fresh from GitHub.
    """
    xbmc.log("Netflix Launcher: Starting reinstall", xbmc.LOGINFO)

    installer = Installer()

    # Confirm with user
    proceed = xbmcgui.Dialog().yesno(
        "Netflix Launcher",
        "This will remove the current installation and download a fresh copy from GitHub.\n\n"
        "Any saved Netflix sessions will be preserved.\n\n"
        "Continue?"
    )

    if not proceed:
        xbmc.log("Netflix Launcher: Reinstall cancelled by user", xbmc.LOGINFO)
        return

    # Check system dependencies first
    missing_deps = installer.get_missing_dependencies()
    if missing_deps:
        dep_list = ", ".join(missing_deps)
        xbmc.log(
            f"Netflix Launcher: Missing dependencies: {dep_list}",
            xbmc.LOGERROR
        )
        xbmcgui.Dialog().ok(
            "Netflix Launcher",
            f"Missing system dependencies: {dep_list}\n\n"
            "Please install them and try again."
        )
        return

    # Show progress dialog
    dialog = show_progress("Reinstalling Netflix Remote Control...", 0)

    def install_progress(percent, message):
        dialog.update(percent, message)

    try:
        # The install() function already removes existing installation
        success = installer.install(progress_callback=install_progress)
        
        dialog.close()

        if success:
            xbmcgui.Dialog().ok(
                "Netflix Launcher",
                "Reinstallation complete!\n\n"
                "You can now launch Netflix from the Programs menu."
            )
            xbmc.log("Netflix Launcher: Reinstall completed successfully", xbmc.LOGINFO)
        else:
            xbmcgui.Dialog().ok(
                "Netflix Launcher",
                "Reinstallation failed.\n\n"
                "Check the Kodi log for details."
            )
            xbmc.log("Netflix Launcher: Reinstall failed", xbmc.LOGERROR)

    except Exception as e:
        dialog.close()
        xbmc.log(
            f"Netflix Launcher: Reinstall exception: {e}",
            xbmc.LOGERROR
        )
        xbmcgui.Dialog().ok(
            "Netflix Launcher",
            f"Reinstallation error:\n{e}"
        )


if __name__ == "__main__":
    action = parse_action()
    
    if action == "reinstall":
        do_reinstall()
    else:
        main()
