"""Idempotency under concurrent webhook retries."""

import threading

from app.schemas.webhooks import InstagramDMWebhook
from app.services.lead_repository import InMemoryLeadRepository
from app.services.normalization import normalize_instagram_dm


def test_concurrent_retries_create_one_lead() -> None:
    repository = InMemoryLeadRepository()
    payload = InstagramDMWebhook.model_validate(
        {
            "event_id": "ig_dm_retry_storm",
            "event_type": "instagram_dm",
            "sender": {"id": "ig_user_1", "name": "Priya Nair"},
            "message": {"text": "We need a clinic website in Pune."},
        }
    )
    barrier = threading.Barrier(8)
    results: list[tuple[str, bool]] = []
    result_lock = threading.Lock()
    calls = 0
    call_lock = threading.Lock()

    def factory():
        nonlocal calls
        with call_lock:
            calls += 1
        return normalize_instagram_dm(payload)

    def attempt() -> None:
        barrier.wait()
        lead, duplicate = repository.upsert_new(
            channel="instagram",
            event_id=payload.event_id,
            payload=payload.model_dump(mode="json"),
            source_timestamp=None,
            lead_factory=factory,
        )
        with result_lock:
            results.append((lead.lead_id, duplicate))

    threads = [threading.Thread(target=attempt) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert calls == 1
    assert len({lead_id for lead_id, _ in results}) == 1
    assert sum(1 for _, duplicate in results if not duplicate) == 1
    assert len(repository.list_leads()) == 1
    assert repository.list_events()[0].retry_count == 7
