#!/bin/sh
if command -v python3 >/dev/null 2>&1; then
    python3 -I -B "$(dirname "$0")/install.py"
    result=$?
else
    printf '%s\n' 'Python 3.9 or newer is required. Install Python and try again.' >&2
    result=127
fi
printf '\nWill of Fire installer finished (exit code %s).\n' "$result"
if [ -t 0 ]; then
    printf 'Press Return to close.'
    IFS= read -r ignored
fi
exit "$result"
