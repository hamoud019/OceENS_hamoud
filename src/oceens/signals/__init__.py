"""Signaux de production : erreurs et logs envoyés au projet PostHog du fork.

Éteints tant que POSTHOG_PROJECT_TOKEN, POSTHOG_HOST et POSTHOG_ENVIRONMENT
sont tous absents : le service tourne alors exactement comme avant. Avec
seulement une partie d'entre eux, `start()` refuse de démarrer en nommant celui
qui manque, plutôt que de laisser un environnement muet sans le dire.

Chaque processus du service (`oceens`, `oceens-summaries`) appelle `start()`
une fois au démarrage, pas à l'import, et `stop()` à l'arrêt.
"""

import logging
import os
from dataclasses import dataclass

from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.resources import Resource
from posthog import Posthog

__all__ = ["Signals", "SETTINGS", "start", "stop"]

SETTINGS = ("POSTHOG_PROJECT_TOKEN", "POSTHOG_HOST", "POSTHOG_ENVIRONMENT")


@dataclass
class Signals:
    """Le client PostHog d'un processus, et le fournisseur de ses logs."""

    client: Posthog
    log_provider: LoggerProvider


def start(service_name: str, loggers: tuple[str, ...] = ()) -> Signals | None:
    """Démarre l'Error tracking et l'envoi des logs, ou rien si tout est éteint.

    `loggers` nomme les loggers qu'utilise le code : le handler de logs va sur
    la racine, et sur chacun d'eux qui ne propage pas vers elle (`uvicorn`, une
    fois uvicorn configuré). Sur un logger qui propage, il enverrait chaque
    ligne deux fois.
    """
    values = {name: (os.environ.get(name) or "").strip() for name in SETTINGS}
    if not any(values.values()):
        return None
    for name, value in values.items():
        if not value:
            raise ValueError(f"{name} missing")

    token = values["POSTHOG_PROJECT_TOKEN"]
    host = values["POSTHOG_HOST"].rstrip("/")
    environment = values["POSTHOG_ENVIRONMENT"]

    client = Posthog(
        token,
        host=host,
        enable_exception_autocapture=True,
        super_properties={"environment": environment},
    )

    log_provider = LoggerProvider(
        resource=Resource.create(
            {"service.name": service_name, "deployment.environment": environment}
        )
    )
    log_provider.add_log_record_processor(
        BatchLogRecordProcessor(
            OTLPLogExporter(
                endpoint=f"{host}/i/v1/logs",
                headers={"Authorization": f"Bearer {token}"},
            )
        )
    )
    handler = LoggingHandler(logger_provider=log_provider)
    root = logging.getLogger()
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    for name in loggers:
        logger = logging.getLogger(name)
        if not logger.propagate:
            logger.addHandler(handler)

    return Signals(client=client, log_provider=log_provider)


def stop(signals: Signals | None) -> None:
    """Envoie ce qui reste en file, puis arrête le client et les logs."""
    if signals is None:
        return
    signals.client.shutdown()
    signals.log_provider.shutdown()
