"""Read-only scans of a repo for setup: facts with their source and evidence, no proposals."""
import dataclasses


@dataclasses.dataclass(frozen=True)
class Fact:
    key: str
    value: object
    source: str
    evidence: str = ''

    def as_dict(self):
        return dataclasses.asdict(self)
