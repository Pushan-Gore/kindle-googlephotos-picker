#!/usr/bin/env python3
"""This compatibility file replaces obsolete Google Photos Library API usage.
Run import_picker.py on Windows to import directly from Google Photos using
Google's supported Picker API, then let kindle-gphotos.sh rotate the cache.
"""
raise SystemExit('Run import_picker.py on Windows; the Kindle needs no Google API client.')
