"""Private state shared by the Orca panel and the watchdog. No listener or polling URL."""
import os
import time

from lib import atomic, config


def live(home=None):
    """Only a live panel watchdog in this home may enable the worker's write routes."""
    state = atomic.read_json(os.path.join(home or config.HOME, 'watchdog.json'))
    return state.get('panel') is True and 0 <= time.time() - (state.get('checked_at') or 0) < 600


def path(home=None):
    return os.path.join(home or config.HOME, '.cache', 'panel.json')


def publish(data, at):
    os.makedirs(os.path.dirname(path()), mode=0o700, exist_ok=True)
    atomic.write_json(path(), dict(data, at=at, home_id=config.dashboard_id()))


def saved(home=None):
    """Last successful collection, for display only. Never accept another home's data."""
    data = atomic.read_json(path(home))
    mine = data.get('home_id') == config.dashboard_id(home) and 0 < (data.get('at') or 0) <= time.time()
    return data if mine else None


def recent(home=None, *, max_age=180):
    """The watchdog, doctor and event waiter require recent observations."""
    data = saved(home)
    return data if data and time.time() - data['at'] < max_age else None
