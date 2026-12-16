#!/bin/sh
# KUAL Kindle Paperwhite 10th-gen slideshow: local Picker-imported images.
# IMPORTANT: the Google Photos Picker is run from Windows only when importing.
# Photo rotation on Kindle requires no Wi-Fi, OAuth token, server or Python.

APP_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
[ -n "${KINDLE_GPHOTOS_APP_DIR:-}" ] && APP_DIR=$KINDLE_GPHOTOS_APP_DIR
PHOTO_DIR="$APP_DIR/photos"
LOG=${KINDLE_GPHOTOS_LOG:-/mnt/us/gphotos.log}
INTERVAL_SECONDS=60
KINDLE_GPHOTOS_ONCE=0
KINDLE_GPHOTOS_NO_SUSPEND=1
# Environment overrides for non-suspending manual testing only.
[ -n "${KINDLE_GPHOTOS_INTERVAL:-}" ] && INTERVAL_SECONDS=$KINDLE_GPHOTOS_INTERVAL
case "$INTERVAL_SECONDS" in *[!0-9]*|'') echo 'Invalid interval' >&2; exit 1 ;; esac
[ "$INTERVAL_SECONDS" -ge 60 ] || { echo 'Interval too short' >&2; exit 1; }

log() { printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*" >> "$LOG"; }
fail() { log "ERROR: $*"; echo "$*" >&2; exit 1; }
export LD_LIBRARY_PATH="$APP_DIR:${LD_LIBRARY_PATH:-}"
FBINK="$APP_DIR/fbink"
[ -x "$FBINK" ] || fail "FBInk not executable: $FBINK"
# Need this for automatic wake; otherwise do not stop the Kindle interface.
if [ "${KINDLE_GPHOTOS_NO_SUSPEND:-0}" != 1 ]; then
    command -v rtcwake >/dev/null 2>&1 || fail 'rtcwake unavailable'
    [ -e /dev/rtc0 ] || fail '/dev/rtc0 unavailable'
fi
[ -d "$PHOTO_DIR" ] || fail "Missing photos directory: $PHOTO_DIR"
# Use the sorted list of safe filenames so the order persists after a reboot.
# The Windows importer names photos with a hex hash, keeping the shell simple.
list_photos() {
    find "$PHOTO_DIR" -type f \( -name '*.jpg' -o -name '*.jpeg' -o -name '*.png' \) | LC_ALL=C sort
}
COUNT=$(list_photos | wc -l | tr -d ' ')
[ "$COUNT" -gt 0 ] || fail 'No photos imported yet; use import_picker.py on Windows'

# Do not stop GUI until display and RTC prerequisites are confirmed.
if command -v lipc-set-prop >/dev/null 2>&1; then
    lipc-set-prop com.lab126.powerd preventScreenSaver 1 >/dev/null 2>&1 || :
fi

STATUSBAR_WAS_RUNNING=0
if [ -x /sbin/status ] &&
   /sbin/status statusbar 2>/dev/null | grep -q 'start/running'; then
    if /sbin/stop statusbar >/dev/null 2>&1; then
        STATUSBAR_WAS_RUNNING=1
    fi
fi

restore_statusbar() {
    if [ "$STATUSBAR_WAS_RUNNING" = 1 ]; then
        /sbin/start statusbar >/dev/null 2>&1 || :
    fi
}
trap restore_statusbar 0
trap 'exit 0' 1 2 15

log "Starting local slideshow: $COUNT photos; interval ${INTERVAL_SECONDS}s"
INDEX_FILE="$APP_DIR/.slideshow-index"
index=0
[ -f "$INDEX_FILE" ] && read -r index < "$INDEX_FILE"
case "$index" in *[!0-9]*|'') index=0 ;; esac

while :; do
    COUNT=$(list_photos | wc -l | tr -d ' ')
    [ "$COUNT" -gt 0 ] || fail 'Photo directory became empty'
    index=$((index % COUNT + 1))
    image=$(list_photos | sed -n "${index}p")
    [ -f "$image" ] || fail 'Could not select a photo'
    # Original project used FBInk to refresh the e-ink framebuffer.
    if "$FBINK" -q -f -i "$image" -g 'w=-1,h=-1,dither=PASSTHROUGH'; then
        printf '%s\n' "$index" > "$INDEX_FILE"
        log "Displayed image $index/$COUNT"
    else
        fail "FBInk failed to display image $index: $image"
    fi
    [ "${KINDLE_GPHOTOS_ONCE:-0}" = 1 ] && break
    if [ "${KINDLE_GPHOTOS_NO_SUSPEND:-0}" = 1 ]; then
        sleep "$INTERVAL_SECONDS"
    else
        # rtcwake uses RTC alarm to resume from mem; plain sleep cannot.
        if ! rtcwake -d /dev/rtc0 -m mem -s "$INTERVAL_SECONDS"; then
            fail 'rtcwake failed: timed wake not supported/configured; aborting'
        fi
    fi
done
