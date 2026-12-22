"""Private state shared by the Orca panel and the watchdog. No listener or polling URL."""
import json
import os
import time

from lib import atomic, config


def live(home=None):
    """Only a live panel watchdog in this home may enable the worker's write routes."""
    try:
        with open(os.path.join(home or config.HOME, 'watchdog.json')) as stream:
            state = json.load(stream)
        return state.get('panel') is True and 0 <= time.time() - state['checked_at'] < 600
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return False


def path(home=None):
    return os.path.join(home or config.HOME, '.cache', 'panel.json')


def publish(data, at):
    os.makedirs(os.path.dirname(path()), mode=0o700, exist_ok=True)
    atomic.write_json(path(), dict(data, at=at, home_id=config.dashboard_id()))


def saved(home=None):
    """Last successful collection, for display only. Never accept another home's data."""
    try:
        with open(path(home)) as stream:
            data = json.load(stream)
        if data['home_id'] == config.dashboard_id(home) and 0 < data['at'] <= time.time():
            return data
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return None


def recent(home=None, *, max_age=180):
    """The watchdog, doctor and event waiter require recent observations."""
    data = saved(home)
    return data if data and time.time() - data['at'] < max_age else None
