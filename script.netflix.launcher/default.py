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
from input_window import NetflixInputHandler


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


def main():
    """Main entry point for the addon."""
    xbmc.log("Netflix Launcher: Starting", xbmc.LOGINFO)

    # Initialize components
    installer = Installer()
    launcher = NetflixLauncher()

    try:
        # Step 1: Check/perform installation
        if not check_and_install(installer):
            xbmc.log("Netflix Launcher: Installation check failed", xbmc.LOGINFO)
            return

        # Step 2: Show startup progress
        dialog = show_progress("Starting Netflix...", 0)

        try:
            # Step 3: Launch the application
            dialog.update(20, "Launching Netflix Remote Control...")

            if not launcher.start():
                dialog.close()
                xbmcgui.Dialog().ok(
                    "Netflix Launcher",
                    "Failed to start Netflix Remote Control.\n\n"
                    "Check the Kodi log for details."
                )
                return

            # Step 4: Wait for API to be ready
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

        # Step 5: Show notification
        xbmcgui.Dialog().notification(
            "Netflix",
            "Press STOP to exit Netflix",
            xbmcgui.NOTIFICATION_INFO,
            5000
        )

        # Step 6: Run input handler (blocks until exit)
        xbmc.log("Netflix Launcher: Starting input handler", xbmc.LOGINFO)

        handler = NetflixInputHandler(
            api_client=launcher.api_client,
            launcher=launcher
        )

        exit_reason = handler.run()

        xbmc.log(
            f"Netflix Launcher: Input handler exited: {exit_reason}",
            xbmc.LOGINFO
        )

        # Step 7: Handle exit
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

    except Exception as e:
        xbmc.log(
            f"Netflix Launcher: Unhandled exception: {e}",
            xbmc.LOGERROR
        )
        xbmcgui.Dialog().ok(
            "Netflix Launcher",
            f"An error occurred:\n{e}"
        )

    finally:
        # Always try to stop the launcher on exit
        xbmc.log("Netflix Launcher: Cleaning up", xbmc.LOGINFO)
        launcher.stop()
        xbmc.log("Netflix Launcher: Exiting", xbmc.LOGINFO)


if __name__ == "__main__":
    main()
