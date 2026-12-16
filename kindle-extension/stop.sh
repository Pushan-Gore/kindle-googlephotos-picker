#!/bin/sh

PID_FILE=/mnt/us/extensions/kindle-gphotos/.slideshow-pid

if [ -f "$PID_FILE" ]; then
    read -r pid < "$PID_FILE"
    case "$pid" in
        *[!0-9]*|'') ;;
        *) kill "$pid" 2>/dev/null || : ;;
    esac
    rm -f "$PID_FILE"
fi

# Restore Kindle status bar.
/sbin/start statusbar >/dev/null 2>&1 || :

# Restore normal screen saver behavior.
if command -v lipc-set-prop >/dev/null 2>&1; then
    lipc-set-prop com.lab126.powerd preventScreenSaver 0 >/dev/null 2>&1 || :
fi
