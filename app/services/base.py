from sqlalchemy.orm import Session


class BaseService:
    """autocommit=False lets the orchestrator batch a whole tick into one transaction."""

    def __init__(self, db: Session, autocommit: bool = True):
        self.db = db
        self.autocommit = autocommit

    def _commit(self) -> None:
        if self.autocommit:
            self.db.commit()
        else:
            self.db.flush()
