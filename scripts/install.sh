#!/bin/bash
# Discord Brain — One-command install script
# Run from project root: bash scripts/install.sh

set -e

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PLIST_NAME="com.jieguo.discord-brain.plist"
PLIST_SRC="$PROJECT_DIR/$PLIST_NAME"
PLIST_DST="$HOME/Library/LaunchAgents/$PLIST_NAME"

echo "=== Discord Brain Installer ==="
echo ""

# 1. Check Python
if ! /opt/miniconda3/bin/python3 --version &>/dev/null; then
    echo "ERROR: Python not found at /opt/miniconda3/bin/python3"
    exit 1
fi
echo "Python: $(/opt/miniconda3/bin/python3 --version)"

# 2. Check .env exists
if [ ! -f "$PROJECT_DIR/.env" ]; then
    echo ""
    echo "No .env file found. Creating from template..."
    cp "$PROJECT_DIR/.env.example" "$PROJECT_DIR/.env"
    echo ""
    echo "IMPORTANT: Edit .env with your tokens and API keys:"
    echo "  open $PROJECT_DIR/.env"
    echo ""
    echo "Then re-run this script."
    exit 1
fi
echo ".env: OK"

# 3. Create logs directory
mkdir -p "$PROJECT_DIR/logs"
echo "Logs dir: OK"

# 4. Unload old plist if it exists
if launchctl list | grep -q "com.jieguo.discord-brain" 2>/dev/null; then
    echo "Stopping existing bot..."
    launchctl unload "$PLIST_DST" 2>/dev/null || true
fi

# 5. Copy plist and load
cp "$PLIST_SRC" "$PLIST_DST"
launchctl load "$PLIST_DST"
echo "launchd: Loaded and started"

echo ""
echo "=== Install complete ==="
echo "The bot is now running and will auto-start on login."
echo ""
echo "Useful commands:"
echo "  View logs:    tail -f $PROJECT_DIR/logs/bot.log"
echo "  View errors:  tail -f $PROJECT_DIR/logs/bot.error.log"
echo "  Stop bot:     launchctl unload $PLIST_DST"
echo "  Start bot:    launchctl load $PLIST_DST"
echo "  Restart bot:  launchctl unload $PLIST_DST && launchctl load $PLIST_DST"
