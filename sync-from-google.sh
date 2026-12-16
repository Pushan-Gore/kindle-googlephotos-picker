#!/bin/sh
cd /mnt/us/extensions/kindle-gphotos || exit 1
LOG=/mnt/us/gphotos.log
if ! command -v python3 >/dev/null 2>&1; then
    echo 'Install Python 3 on Kindle to use Wi-Fi import' >> "$LOG"
    exit 1
fi
if [ ! -f pending-picker.json ]; then
    echo 'No pending Picker session. Run prepare_direct_picker.py on Windows first' >> "$LOG"
    exit 1
fi
# Only native saved Kindle Wi-Fi configuration: NO password embedded here.
command -v lipc-set-prop >/dev/null 2>&1 && lipc-set-prop com.lab126.cmd wirelessEnable 1 >/dev/null 2>&1 || :
if command -v lipc-set-prop >/dev/null 2>&1; then
    lipc-set-prop com.lab126.powerd preventScreenSaver 1 >/dev/null 2>&1 || :
fi
# Kindle wifi and DHCP may need time after airplane mode is disabled.
i=0
while [ "$i" -lt 30 ]; do
    if command -v lipc-get-prop >/dev/null 2>&1 && lipc-get-prop com.lab126.wifid cmState 2>/dev/null | grep -q CONNECTED; then
        break
    fi
    sleep 2
    i=$((i + 1))
done
python3 ./sync_picker.py >> "$LOG" 2>&1
result=$?
if command -v lipc-set-prop >/dev/null 2>&1; then
    lipc-set-prop com.lab126.powerd preventScreenSaver 0 >/dev/null 2>&1 || :
    lipc-set-prop com.lab126.cmd wirelessEnable 0 >/dev/null 2>&1 || :
fi
exit "$result"
