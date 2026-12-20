"""Progress of a survey's summaries, read from the `summaries` queue.

`Summary.http_status` is both the state of the queue and the result: 0 is
pending, 200 is done, anything else is an error. This module is the only place
that knows it, and the only place that decides when a survey's generation is
finished; callers get counts and an estimated time left.

The queue is shared by every survey and served by one daemon, so the estimate
counts every pending job of the queue, not only the survey's own.

This seam earns its place by locality: the three dashboards and the survey
list read it instead of counting the queue themselves, so a change to the
estimate (SECONDS_PER_JOB, or how the queue is counted) lands here only.
"""

from dataclasses import dataclass
from math import ceil
from typing import Optional

from sqlmodel import Session, func, select

from oceens.models import Summary

# Typical duration of one job (Design Document, assumption B).
SECONDS_PER_JOB = 20

STATUS_PENDING = 0
STATUS_DONE = 200


@dataclass(frozen=True)
class SurveyProgress:
    done: int
    pending: int
    errors: int
    estimated_seconds_left: Optional[int]

    @property
    def total(self) -> int:
        return self.done + self.pending + self.errors

    @property
    def finished(self) -> bool:
        """Every job left the queue, done or failed."""
        return self.total > 0 and self.pending == 0

    @property
    def estimated_minutes_left(self) -> Optional[int]:
        if self.estimated_seconds_left is None:
            return None
        return ceil(self.estimated_seconds_left / 60)


def _queue_pending(session: Session) -> int:
    return session.exec(
        select(func.count(Summary.summary_id)).where(
            Summary.http_status == STATUS_PENDING
        )
    ).one()


def _progress(counts: dict[int, int], queue_pending: int) -> SurveyProgress:
    pending = counts.get(STATUS_PENDING, 0)
    done = counts.get(STATUS_DONE, 0)
    errors = sum(
        count
        for status, count in counts.items()
        if status not in (STATUS_PENDING, STATUS_DONE)
    )
    estimated = queue_pending * SECONDS_PER_JOB if pending else None
    return SurveyProgress(done, pending, errors, estimated)


def survey_progress(session: Session, survey_id: int) -> SurveyProgress:
    """Return the progress of one survey's summaries, with an estimate.

    The estimate is absent when the survey has nothing pending. It reads no
    clock: it is the pending jobs of the whole queue times SECONDS_PER_JOB.
    """
    rows = session.exec(
        select(Summary.http_status, func.count(Summary.summary_id))
        .where(Summary.survey_id == survey_id)
        .group_by(Summary.http_status)
    ).all()
    counts = {status: count for status, count in rows}
    queue_pending = _queue_pending(session) if counts.get(STATUS_PENDING) else 0
    return _progress(counts, queue_pending)


def every_survey_progress(session: Session) -> dict[int, SurveyProgress]:
    """Return the progress of every survey that has summaries, by survey id.

    What the dashboards read: one query for the counts, one for the queue.
    A survey with no summary is absent.
    """
    rows = session.exec(
        select(Summary.survey_id, Summary.http_status, func.count(Summary.summary_id))
        .group_by(Summary.survey_id, Summary.http_status)
    ).all()
    counts: dict[int, dict[int, int]] = {}
    for survey_id, status, count in rows:
        counts.setdefault(survey_id, {})[status] = count
    queue_pending = _queue_pending(session) if counts else 0
    return {
        survey_id: _progress(survey_counts, queue_pending)
        for survey_id, survey_counts in counts.items()
    }
