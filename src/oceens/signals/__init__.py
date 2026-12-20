"""Signaux de production : erreurs et logs envoyés au projet PostHog du fork.

Éteints tant que POSTHOG_PROJECT_TOKEN, POSTHOG_HOST et POSTHOG_ENVIRONMENT
sont tous absents : le service tourne alors exactement comme avant. Avec
seulement une partie d'entre eux, `start()` refuse de démarrer en nommant celui
qui manque, plutôt que de laisser un environnement muet sans le dire.

Chaque processus du service (`oceens`, `oceens-summaries`) appelle `start()`
une fois au démarrage, pas à l'import, et `stop()` à l'arrêt.

Rien de ce qui part vers PostHog ne porte le jeton que la passerelle du cours
cache dans le chemin de l'URL du fournisseur LLM (`DEFAULT_PROVIDER_BASE_URL`) :
une erreur d'appel cite cette URL, et PostHog n'est pas un lieu pour un secret.
"""

import logging
import os
import traceback
from dataclasses import dataclass
from urllib.parse import urlsplit

from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.resources import Resource
from posthog import Posthog

__all__ = ["Signals", "SETTINGS", "mask", "report", "start", "stop"]

SETTINGS = ("POSTHOG_PROJECT_TOKEN", "POSTHOG_HOST", "POSTHOG_ENVIRONMENT")

# Réglages dont l'URL peut porter un secret dans son chemin.
URL_SETTINGS_WITH_SECRETS = ("DEFAULT_PROVIDER_BASE_URL",)

# Un segment de chemin assez long pour être un jeton, pas un mot comme `v1`.
_SECRET_SEGMENT_LENGTH = 16

# Le client du processus, posé par `start()` : `report()` le trouve sans qu'on
# le passe à chaque endroit qui rattrape une exception.
_client: Posthog | None = None


@dataclass
class Signals:
    """Le client PostHog d'un processus, et le fournisseur de ses logs."""

    client: Posthog
    log_provider: LoggerProvider


def _url_secrets() -> list[str]:
    secrets = []
    for name in URL_SETTINGS_WITH_SECRETS:
        path = urlsplit((os.environ.get(name) or "").strip()).path
        secrets += [s for s in path.split("/") if len(s) >= _SECRET_SEGMENT_LENGTH]
    return secrets


def mask(text: str) -> str:
    """Remplace par `***` chaque jeton caché dans le chemin d'une URL secrète."""
    for secret in _url_secrets():
        text = text.replace(secret, "***")
    return text


def _mask_event(value):
    """Masque chaque chaîne d'un événement PostHog, à toute profondeur."""
    if isinstance(value, str):
        return mask(value)
    if isinstance(value, dict):
        return {key: _mask_event(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_mask_event(item) for item in value]
    return value


def _without_client_address(record: logging.LogRecord) -> logging.LogRecord:
    """Une ligne de requête de uvicorn, sans l'adresse du visiteur.

    Derrière App Service, uvicorn croit l'en-tête transmis et écrit l'adresse
    réelle du visiteur, une donnée personnelle. Compter les requêtes d'une
    route n'en a pas besoin. Les autres lignes sont rendues telles quelles.
    """
    if record.name != "uvicorn.access" or not isinstance(record.args, tuple):
        return record
    if not record.args:
        return record
    return logging.makeLogRecord({**record.__dict__, "args": ("-", *record.args[1:])})


class _MaskingHandler(LoggingHandler):
    """Exporte une copie masquée de chaque ligne, trace d'exception comprise.

    La copie laisse intact l'enregistrement que lisent les autres handlers.
    """

    def emit(self, record: logging.LogRecord) -> None:
        message = _without_client_address(record).getMessage()
        if record.exc_info:
            message += "\n" + "".join(traceback.format_exception(*record.exc_info))
        masked = logging.makeLogRecord(
            {**record.__dict__, "msg": mask(message), "args": None,
             "exc_info": None, "exc_text": None}
        )
        super().emit(masked)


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
        before_send=_mask_event,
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
    handler = _MaskingHandler(logger_provider=log_provider)
    root = logging.getLogger()
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    for name in loggers:
        logger = logging.getLogger(name)
        if not logger.propagate:
            logger.addHandler(handler)

    global _client
    _client = client
    return Signals(client=client, log_provider=log_provider)


def report(exception: BaseException) -> None:
    """Rapporte une exception que le code rattrape et à laquelle il répond lui-même.

    Le contexte d'une requête ne capture que l'exception qui en sort : une
    exception rattrapée en chemin n'atteint l'Error tracking que par ici. Le
    rapport porte l'identité du contexte courant (l'e-mail connecté, ou
    `oceens-summaries` et son sondage). Ne fait rien si PostHog est éteint, et
    la réponse donnée à l'utilisateur reste la même.
    """
    if _client is not None:
        _client.capture_exception(exception)


def stop(signals: Signals | None) -> None:
    """Envoie ce qui reste en file, puis arrête le client et les logs."""
    global _client
    if signals is None:
        return
    _client = None
    signals.client.shutdown()
    signals.log_provider.shutdown()
