#!/bin/sh
cd /mnt/us/extensions/kindle-gphotos || exit 1
PID_FILE=/mnt/us/extensions/kindle-gphotos/.slideshow-pid
if [ -f "$PID_FILE" ]; then
    read -r old_pid < "$PID_FILE"
    if [ -n "$old_pid" ] && kill -0 "$old_pid" 2>/dev/null; then
        exit 0
    fi
fi
# KUAL must not wait for the one-hour loop to finish.
nohup sh ./kindle-gphotos.sh >> /mnt/us/gphotos.log 2>&1 < /dev/null &
echo "$!" > "$PID_FILE"
