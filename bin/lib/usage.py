"""Optional usage telemetry, read from the status line in the dispatcher terminal footer ("... 5h 23% 7d 78%")."""
import re

from lib import config, orca

CAP_ON = 92
CAP_OFF = 80


def parse(lines):
    """{'five_hour': int, 'seven_day': int or None} from the newest status line on the screen, or None."""
    for line in reversed(lines):
        found = re.search(r'\b5h (\d{1,3})%(?:.*?\b7d (\d{1,3})%)?', line)
        if found:
            return {'five_hour': int(found.group(1)), 'seven_day': int(found.group(2)) if found.group(2) else None}
    return None


def read():
    """The current usage. Raises OrcaError when the terminal cannot be read; None when no status line shows."""
    handle = config.dispatcher_handle()
    if not handle:
        raise orca.OrcaError('no dispatcher terminal handle in .dispatcher-terminal')
    return parse(orca.read_screen(handle))


def cap_state(percent, cap_on):
    """Hysteresis: the cap turns on at CAP_ON % and off only below CAP_OFF %."""
    if percent is None:
        return cap_on
    if percent >= CAP_ON:
        return True
    if percent < CAP_OFF:
        return False
    return cap_on
