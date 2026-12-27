"""Progression des synthèses d'un sondage, lue par l'interface du module.

La file `summaries` est partagée par tous les sondages : l'estimation compte
chaque synthèse en attente, quel que soit son sondage.
"""

from datetime import timedelta

import pytest
from sqlmodel import Session, SQLModel, create_engine

from oceens.models import Summary
from oceens.services.summaries_progress import every_survey_progress, survey_progress

# Hypothèses du Design Document (EPF-MDE/OceENS#114), voir docs/adr/0002.
JOBS_PER_SURVEY = 45  # A
TYPICAL_JOB = timedelta(seconds=20)  # B
REQUIREMENT_D = timedelta(hours=3)  # D : un sondage prêt en 3 h au plus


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


def left(progress):
    return timedelta(seconds=progress.estimated_seconds_left)


def test_a_survey_alone_in_the_queue_is_ready_within_d(session):
    add_pending(session, 1, JOBS_PER_SURVEY)

    progress = survey_progress(session, survey_id=1)

    assert left(progress) == JOBS_PER_SURVEY * TYPICAL_JOB  # 15 min
    assert left(progress) <= REQUIREMENT_D


def test_twelve_surveys_still_fit_d_and_a_thirteenth_does_not(session):
    """Où le design cesse de tenir D : au-delà de 540 jobs dans la file.

    Au-delà, D est manqué, mais l'estimation reste vraie : c'est la promesse.
    """
    for survey_id in range(1, 13):
        add_pending(session, survey_id, JOBS_PER_SURVEY)
    assert left(survey_progress(session, survey_id=12)) == REQUIREMENT_D

    add_pending(session, 13, JOBS_PER_SURVEY)
    progress = survey_progress(session, survey_id=13)

    assert left(progress) > REQUIREMENT_D
    assert left(progress) == 13 * JOBS_PER_SURVEY * TYPICAL_JOB  # 3 h 15


# Un sondage du seed : 20 modules, 1,35 enseignant par module, 85 jobs
# (requête de routers/summaries.py), et non les 45 de l'hypothèse A.
SEED_JOBS_PER_SURVEY = 85


def test_with_the_seeds_85_jobs_six_surveys_fit_d_and_a_seventh_does_not(session):
    """Avec des programmes de la taille du seed, D cède dès 7 sondages."""
    for survey_id in range(1, 7):
        add_pending(session, survey_id, SEED_JOBS_PER_SURVEY)
    assert left(survey_progress(session, survey_id=6)) <= REQUIREMENT_D  # 2 h 50

    add_pending(session, 7, SEED_JOBS_PER_SURVEY)
    progress = survey_progress(session, survey_id=7)

    assert left(progress) > REQUIREMENT_D
    assert left(progress) == 7 * SEED_JOBS_PER_SURVEY * TYPICAL_JOB  # 3 h 18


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
