#!/bin/bash
# Netflix Launcher Addon - Development Install Script
# Packages and installs the addon to a Kodi instance for testing

set -e

# Configuration - modify these as needed
ADDON_ID="script.netflix.launcher"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ADDON_DIR="${SCRIPT_DIR}/${ADDON_ID}"

# Default Kodi addons directory (can be overridden via argument or env var)
KODI_ADDONS_DIR="${KODI_ADDONS_DIR:-$HOME/.kodi/addons}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

print_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

usage() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  -d, --dir PATH     Kodi addons directory (default: ~/.kodi/addons)"
    echo "  -z, --zip-only     Only create zip file, don't install"
    echo "  -r, --restart      Restart Kodi after installation"
    echo "  -c, --clean        Remove existing installation before installing"
    echo "  -h, --help         Show this help message"
    echo ""
    echo "Environment variables:"
    echo "  KODI_ADDONS_DIR    Alternative way to set Kodi addons directory"
    echo ""
    echo "Examples:"
    echo "  $0                           # Install to default location"
    echo "  $0 -d /path/to/kodi/addons   # Install to custom location"
    echo "  $0 -z                        # Just create the zip file"
    echo "  $0 -c -r                     # Clean install and restart Kodi"
}

# Parse arguments
ZIP_ONLY=false
RESTART_KODI=false
CLEAN_INSTALL=false

while [[ $# -gt 0 ]]; do
    case $1 in
        -d|--dir)
            KODI_ADDONS_DIR="$2"
            shift 2
            ;;
        -z|--zip-only)
            ZIP_ONLY=true
            shift
            ;;
        -r|--restart)
            RESTART_KODI=true
            shift
            ;;
        -c|--clean)
            CLEAN_INSTALL=true
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            print_error "Unknown option: $1"
            usage
            exit 1
            ;;
    esac
done

# Verify addon directory exists
if [[ ! -d "${ADDON_DIR}" ]]; then
    print_error "Addon directory not found: ${ADDON_DIR}"
    exit 1
fi

# Verify addon.xml exists
if [[ ! -f "${ADDON_DIR}/addon.xml" ]]; then
    print_error "addon.xml not found in ${ADDON_DIR}"
    exit 1
fi

# Extract version from addon.xml
ADDON_VERSION=$(grep -oP 'version="\K[^"]+' "${ADDON_DIR}/addon.xml" | head -1)
print_info "Addon: ${ADDON_ID} v${ADDON_VERSION}"

# Create build directory
BUILD_DIR="${SCRIPT_DIR}/build"
mkdir -p "${BUILD_DIR}"

# Create zip file
ZIP_FILE="${BUILD_DIR}/${ADDON_ID}-${ADDON_VERSION}.zip"
print_info "Creating zip package..."

# Remove old zip if exists
rm -f "${ZIP_FILE}"

# Create zip (excluding common unwanted files)
cd "${SCRIPT_DIR}"
zip -r "${ZIP_FILE}" "${ADDON_ID}" \
    -x "*.pyc" \
    -x "*/__pycache__/*" \
    -x "*.pyo" \
    -x "*/.git/*" \
    -x "*/.DS_Store" \
    -x "*/Thumbs.db"

print_info "Created: ${ZIP_FILE}"

# If zip-only mode, exit here
if [[ "${ZIP_ONLY}" = true ]]; then
    print_info "Zip-only mode - skipping installation"
    echo ""
    echo "Zip file location: ${ZIP_FILE}"
    exit 0
fi

# Verify Kodi addons directory
if [[ ! -d "${KODI_ADDONS_DIR}" ]]; then
    print_warn "Kodi addons directory not found: ${KODI_ADDONS_DIR}"
    read -p "Create it? (y/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        mkdir -p "${KODI_ADDONS_DIR}"
    else
        print_error "Cannot install without addons directory"
        exit 1
    fi
fi

# Clean existing installation if requested
TARGET_DIR="${KODI_ADDONS_DIR}/${ADDON_ID}"
if [[ -d "${TARGET_DIR}" ]]; then
    if [[ "${CLEAN_INSTALL}" = true ]]; then
        print_info "Removing existing installation..."
        rm -rf "${TARGET_DIR}"
    else
        print_warn "Existing installation found, will be overwritten"
    fi
fi

# Install addon
print_info "Installing to ${KODI_ADDONS_DIR}..."

# Unzip to addons directory
unzip -o -q "${ZIP_FILE}" -d "${KODI_ADDONS_DIR}"

print_info "Installation complete!"

# Restart Kodi if requested
if [[ "${RESTART_KODI}" = true ]]; then
    print_info "Restarting Kodi..."
    
    # Try different methods to restart Kodi
    if pgrep -x "kodi" > /dev/null || pgrep -x "kodi.bin" > /dev/null; then
        # Kodi is running, try graceful restart via JSON-RPC
        if command -v curl &> /dev/null; then
            curl -s --max-time 5 \
                -X POST \
                -H "Content-Type: application/json" \
                -d '{"jsonrpc":"2.0","method":"Application.Quit","id":1}' \
                http://localhost:8080/jsonrpc > /dev/null 2>&1 || true
            
            sleep 2
        fi
        
        # If still running, use pkill
        if pgrep -x "kodi" > /dev/null || pgrep -x "kodi.bin" > /dev/null; then
            pkill -x kodi || pkill -x kodi.bin || true
            sleep 2
        fi
    fi
    
    # Start Kodi
    if command -v kodi &> /dev/null; then
        nohup kodi > /dev/null 2>&1 &
        print_info "Kodi started"
    else
        print_warn "Could not start Kodi - 'kodi' command not found"
    fi
fi

echo ""
echo "======================================"
echo "  Installation Summary"
echo "======================================"
echo "  Addon:     ${ADDON_ID}"
echo "  Version:   ${ADDON_VERSION}"
echo "  Location:  ${TARGET_DIR}"
echo "  Zip file:  ${ZIP_FILE}"
echo "======================================"
echo ""
print_info "To enable the addon in Kodi:"
echo "  1. Go to Add-ons → My add-ons → Program add-ons"
echo "  2. Select 'Netflix Launcher' and enable it"
echo ""
