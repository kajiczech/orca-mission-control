"""Rank unresolved production issues from Sentry by impact. Pure functions; the adapter does the reads.

Impact = reach x level x priority x area weight x trend x freshness x unhandled (x 0.3 when it looks like
infrastructure). Reach is users in 14 days, or events / 50 when an issue has no user context.
Area weights are settings: [{weight, name, pattern}], first match wins, upper or lower case; no weights = every area counts 1."""
import re

LEVEL = {'fatal': 3.0, 'error': 1.0, 'warning': 0.4}
PRIORITY = {'high': 1.5, 'medium': 1.0, 'low': 0.6}


def score(issue, weights=(), infra_pattern=None):
    days = [count for _, count in issue.get('stats', {}).get('14d', [])]
    events_14d = sum(days)
    if not events_14d:
        return 0.0, {}
    last_day, week = (days[-1] if days else 0), days[-8:-1] or [0]
    average = max(sum(week) / len(week), 0.1)
    trend = min(max(last_day / average, 0.5), 3.0)
    reach = issue['userCount'] or events_14d / 50
    text = f"{issue['title']} {issue.get('culprit') or ''}"
    weight, area = next(((float(w['weight']), w['name']) for w in weights if re.search(w['pattern'], text, re.I)), (1.0, 'other'))
    infra = bool(infra_pattern and re.search(infra_pattern, text, re.I))
    fresh = 1.5 if issue.get('substatus') in ('new', 'regressed', 'escalating') else 1.0
    unhandled = 1.5 if issue.get('isUnhandled') else 1.0
    value = (reach * LEVEL.get(issue['level'], 1.0) * PRIORITY.get(issue.get('priority'), 1.0)
             * weight * trend * fresh * unhandled * (0.3 if infra else 1.0))
    why = {'reach': f"{issue['userCount']} users" if issue['userCount'] else f'{events_14d} events',
           'area': area, 'trend': round(trend, 1), 'status': issue.get('substatus'),
           'unhandled': bool(issue.get('isUnhandled')), 'likely_infra': infra,
           'seer_fixability': issue.get('seerFixabilityScore')}
    return round(value, 1), why


def rank(issues_by_project, settings, handled, top=10):
    """[{id, title, score, url, events, users, ...}], best first; issues in `handled` (short ids) are skipped."""
    rows = []
    for project, issues in issues_by_project.items():
        for issue in issues:
            if issue['shortId'] in handled:
                continue
            value, why = score(issue, settings.get('weights') or (), settings.get('infra_pattern'))
            if value:
                rows.append({'score': value, 'id': issue['shortId'], 'project': project, 'level': issue['level'],
                             'users': issue['userCount'], 'events': int(issue['count']),
                             'first_seen': issue['firstSeen'][:10], 'title': issue['title'][:120],
                             'url': issue['permalink'], 'why': why})
    rows.sort(key=lambda r: (-r['score'], -r['users'], -r['events']))
    return rows[:top]
