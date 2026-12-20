"""Production signals: off with none of their three settings, refused with some."""

import pytest

from oceens import signals


@pytest.fixture
def unset(monkeypatch):
    for name in signals.SETTINGS:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_none_set_leaves_posthog_off(unset):
    assert signals.start("oceens") is None


@pytest.mark.parametrize("missing", signals.SETTINGS)
def test_some_set_refuses_to_start_naming_the_missing_one(unset, missing):
    for name in signals.SETTINGS:
        if name != missing:
            unset.setenv(name, "x")

    with pytest.raises(ValueError, match=f"{missing} missing"):
        signals.start("oceens")


GATEWAY = "https://gateway.invalid/oceens/0123456789abcdef0123456789abcdef/v1"


def test_mask_hides_the_token_in_the_llm_url_path(unset):
    unset.setenv("DEFAULT_PROVIDER_BASE_URL", GATEWAY)

    masked = signals.mask(f"Appel en échec : HTTPSConnectionPool url: {GATEWAY}/chat/completions")

    assert "0123456789abcdef0123456789abcdef" not in masked
    assert "https://gateway.invalid/oceens/***/v1/chat/completions" in masked


def test_mask_leaves_a_url_without_secret_alone(unset):
    unset.setenv("DEFAULT_PROVIDER_BASE_URL", "https://api.mistral.ai/v1")

    assert signals.mask("https://api.mistral.ai/v1/chat") == "https://api.mistral.ai/v1/chat"


def test_an_exported_log_line_and_its_traceback_carry_no_token(unset):
    import logging

    from opentelemetry.sdk._logs import LoggerProvider
    from opentelemetry.sdk._logs.export import (
        InMemoryLogRecordExporter,
        SimpleLogRecordProcessor,
    )

    unset.setenv("DEFAULT_PROVIDER_BASE_URL", GATEWAY)
    exporter = InMemoryLogRecordExporter()
    provider = LoggerProvider()
    provider.add_log_record_processor(SimpleLogRecordProcessor(exporter))
    logger = logging.getLogger("test-signals-masking")
    logger.propagate = False
    logger.addHandler(signals._MaskingHandler(logger_provider=provider))

    try:
        raise ConnectionError(f"Max retries exceeded with url: {GATEWAY}/chat")
    except ConnectionError:
        logger.exception("Appel au fournisseur %s en échec", GATEWAY)

    exported = " ".join(
        f"{item.log_record.body} {dict(item.log_record.attributes or {})}"
        for item in exporter.get_finished_logs()
    )
    assert "0123456789abcdef0123456789abcdef" not in exported
    assert "oceens/***/v1" in exported


def test_a_request_line_reaches_posthog_without_the_client_address(unset):
    """Derrière App Service, uvicorn écrit l'adresse réelle du visiteur.

    PostHog n'en a pas besoin pour compter les requêtes d'une route : la ligne
    part sans elle, avec la méthode, le chemin et le statut.
    """
    import logging

    from opentelemetry.sdk._logs import LoggerProvider
    from opentelemetry.sdk._logs.export import (
        InMemoryLogRecordExporter,
        SimpleLogRecordProcessor,
    )

    exporter = InMemoryLogRecordExporter()
    provider = LoggerProvider()
    provider.add_log_record_processor(SimpleLogRecordProcessor(exporter))
    handler = signals._MaskingHandler(logger_provider=provider)
    record = logging.LogRecord(
        "uvicorn.access", logging.INFO, __file__, 0,
        '%s - "%s %s HTTP/%s" %d',
        ("37.66.226.164:58182", "POST", "/api/surveys/5", "1.1", 200),
        None,
    )

    handler.emit(record)

    exported = [str(item.log_record.body) for item in exporter.get_finished_logs()]
    assert exported == ['- - "POST /api/surveys/5 HTTP/1.1" 200']
    assert record.args[0] == "37.66.226.164:58182", "the console keeps its line"
