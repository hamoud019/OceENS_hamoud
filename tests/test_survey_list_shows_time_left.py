"""Le bouton des résumés de la liste des sondages affiche le temps restant.

Les tests de `summaries_progress` appellent le module ; aucun ne lit la page.
Une erreur dans la conversion en minutes, ou dans le template, les laisserait
verts : ce test rend la vraie liste, avec la progression lue dans la file.
"""

import re

import pytest
from sqlmodel import Session, SQLModel, create_engine

from oceens.core.dependencies import templates
from oceens.models import Summary
from oceens.services.summaries_progress import every_survey_progress

SURVEY = 1


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def add(session, survey_id, status, count):
    for _ in range(count):
        session.add(Summary(survey_id=survey_id, http_status=status))
    session.commit()


def robot_button_title(session):
    html = templates.get_template("template_parts/part_show_surveys.html").render(
        surveys=[
            {
                "survey_id": SURVEY,
                "is_generating": True,
                "is_closed": True,
                "submissions_count": 12,
                "respondents_count": 12,
                "answers_count": 12,
                "program_name": "Bachelor 1",
                "school_year": "2026-2027",
                "semester": "S1",
                "campus": "Paris",
            }
        ],
        summaries=every_survey_progress(session),
        stats_by_survey={},
        can_generate_summaries=True,
    )
    titles = re.findall(r'row-icon-summaries-processing"[^>]*title="([^"]*)"', html)
    assert len(titles) == 1, "one robot button in progress, for the one survey"
    return titles[0]


def test_the_robot_button_shows_the_minutes_left(session):
    add(session, SURVEY, 200, 30)
    add(session, SURVEY, 0, 15)  # 15 × 20 s = 5 min

    assert robot_button_title(session) == (
        "Génération des résumés en cours : 30/45 (0 erreur(s)), environ 5 min restantes"
    )


def test_the_robot_button_counts_the_minutes_of_the_whole_queue(session):
    add(session, SURVEY, 0, 45)
    add(session, 2, 0, 45)  # 90 × 20 s = 30 min

    assert robot_button_title(session).endswith(", environ 30 min restantes")
