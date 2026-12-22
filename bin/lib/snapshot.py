"""One read of the boards and of Orca, shared by the dashboard, the watchdog, the autopilot and cleanup.

A failed Orca read is recorded in `errors` under its source name; code that acts checks `failed(source)` and skips."""
from lib import config, orca, phases, projects, workspaces


class Snapshot:
    def __init__(self, project_list=None):
        self.errors = {}
        listed = project_list if project_list is not None else projects.active_projects()
        self.projects = [p for p in listed if self._has_repo(p)]
        self.rows = self._try('worktrees', lambda: workspaces.orca_rows(orca.worktrees()), [])
        self.workers = {p.id: self._workers(p) for p in self.projects}
        for project in self.projects:
            for item in project.board.items:
                item['_path'] = workspaces.workspace_path(projects.workspace_cell(item), self.rows)
                item['_phase'] = phases.parse(item.get('Phase'))

    def _try(self, source, read, fallback):
        try:
            return read()
        except orca.OrcaError as error:
            self.errors[source] = str(error)
            return fallback

    def _has_repo(self, project):
        """One project with a wrong `repo:` must not stop the work on the others."""
        try:
            return bool(project.repo)
        except config.ConfigError as error:
            self.errors[f'project:{project.id}'] = str(error)
            return False

    def _workers(self, project):
        records = []
        for run in project.runs:
            tasks = self._try(f'tasks:{run}', lambda r=run: orca.tasks(r), {})
            rows = self._try(f'workers:{run}', lambda r=run: orca.workers(r), [])
            records += [workspaces.worker_record(w, tasks, run) for w in rows]
        return records

    def failed(self, *sources):
        """True when any named source failed; a prefix such as 'workers:' matches every run."""
        return any(key == s or (s.endswith(':') and key.startswith(s)) for key in self.errors for s in sources)

    def branch(self, path):
        return workspaces.branch_of(path, self.rows)

    def protected_paths(self):
        """Worktrees where a dev server may be needed: a running worker, or an item in a test phase."""
        paths = {w['path'] for ws in self.workers.values() for w in ws if workspaces.running(w) and w['path']}
        for project in self.projects:
            for item in project.board.items:
                if item['_path'] and item['_phase']['phase'] in ('OWNER_TRY', 'MANUAL_TEST') and not item['_phase']['side']:
                    paths.add(item['_path'])
        return paths
