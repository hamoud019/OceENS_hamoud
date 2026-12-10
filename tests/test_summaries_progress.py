"""Progression des synthèses d'un sondage, lue par l'interface du module.

La file `summaries` est partagée par tous les sondages : l'estimation compte
chaque synthèse en attente, quel que soit son sondage.
"""

import pytest
from sqlmodel import Session, SQLModel, create_engine

from oceens.models import Summary
from oceens.services.summaries_progress import every_survey_progress, survey_progress


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def add_pending(session, survey_id, count):
    for _ in range(count):
        session.add(Summary(survey_id=survey_id, http_status=0))
    session.commit()


def test_estimate_counts_every_pending_job_of_the_queue(session):
    for survey_id in range(1, 11):
        add_pending(session, survey_id, 45)

    progress = survey_progress(session, survey_id=1)

    assert progress.pending == 45
    assert progress.estimated_seconds_left == 9000


def add(session, survey_id, status, count):
    for _ in range(count):
        session.add(Summary(survey_id=survey_id, http_status=status))
    session.commit()


def test_every_survey_reads_the_same_shared_queue(session):
    """What the three dashboards read: each survey's counts, one estimate."""
    add(session, 1, 200, 30)
    add(session, 1, 0, 15)
    add(session, 2, 0, 45)
    add(session, 3, 200, 44)
    add(session, 3, 502, 1)

    progress = every_survey_progress(session)

    assert (progress[1].done, progress[1].pending, progress[1].errors) == (30, 15, 0)
    assert progress[1].estimated_seconds_left == 60 * 20
    assert progress[2].estimated_seconds_left == 60 * 20
    assert progress[3].estimated_seconds_left is None
    assert 4 not in progress


def test_a_survey_is_finished_once_nothing_is_pending(session):
    add(session, 1, 200, 44)
    add(session, 1, 502, 1)
    add(session, 2, 200, 44)
    add(session, 2, 0, 1)

    progress = every_survey_progress(session)

    assert progress[1].finished
    assert progress[1].total == 45
    assert not progress[2].finished
