"""B-10 backend rehearsal over TCP; temporary content is not editorial approval."""

import asyncio
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import text

from app.domain.study.entities import LOCAL_PROFILE_ID

pytestmark = [pytest.mark.anyio, pytest.mark.postgres]
ROOT = Path(__file__).resolve().parents[3]
GRADE = "/api/v1/reviews/grade"
DUE = "/api/v1/reviews/due"
OVERVIEW = "/api/v1/statistics/overview"
QUESTION = "js-promises-001"
ORIGIN = "http://127.0.0.1:3000"


@pytest.fixture
def release_catalog(tmp_path):
    """Exercise all prepared cards without publishing anything in the checkout."""
    destination = tmp_path / "release-content"
    shutil.copytree(ROOT / "content", destination)
    for path in (destination / "questions").rglob("*.md"):
        source = path.read_text(encoding="utf-8")
        path.write_text(source.replace("\nstatus: review\n", "\nstatus: published\n", 1))
    return destination


@asynccontextmanager
async def running_backend(database, content, working_directory):
    """Run the supported launcher, isolating configuration and owning its cleanup."""
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    environment = {
        "PATH": os.defpath,
        "PYTHONPATH": str(ROOT),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
        "APP_ENV": "test",
        "API_PORT": str(port),
        "CONTENT_DIR": str(content),
        "DATABASE_URL": database.engine.url.render_as_string(hide_password=False),
    }
    # API_HOST and CORS deliberately use the supported launcher's local defaults.
    with tempfile.TemporaryFile() as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "app"],
            cwd=working_directory,
            env=environment,
            stdout=log,
            stderr=log,
        )
        try:
            async with httpx.AsyncClient(
                base_url=f"http://127.0.0.1:{port}", timeout=10, trust_env=False
            ) as client:
                async with asyncio.timeout(20):
                    while True:
                        assert process.poll() is None, "Backend exited before startup"
                        try:
                            health = await client.get("/healthz")
                            assert health.status_code == 200
                            assert health.json() == {"status": "ok"}
                            break
                        except httpx.TransportError:
                            await asyncio.sleep(0.05)
                yield client
        finally:
            if process.poll() is None:
                process.terminate()
            try:
                await asyncio.to_thread(process.wait, timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                await asyncio.to_thread(process.wait, timeout=5)


class LoseCommittedResponse(httpx.AsyncHTTPTransport):
    """Inject one client read failure after a real HTTP grade has committed."""

    async def handle_async_request(self, request):
        response = await super().handle_async_request(request)
        if request.method == "POST" and request.url.path == GRADE:
            await response.aread()
            await response.aclose()
            assert response.status_code == 200
            raise httpx.ReadError("Injected lost response", request=request)
        return response


async def wait_for_profile_waiters(database, count):
    """Observe real lock contention instead of relying on scheduling sleeps."""
    async with asyncio.timeout(10), database.engine.connect() as monitor:
        # Each poll needs fresh pg_stat_activity, including newly opened sessions.
        await monitor.execution_options(isolation_level="AUTOCOMMIT")
        while True:
            waiting = await monitor.scalar(
                text(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE datname = current_database() AND wait_event_type = 'Lock'"
                )
            )
            if waiting >= count:
                return
            await asyncio.sleep(0.01)


async def test_live_catalog_grade_lost_response_and_process_restart(
    database, release_catalog, tmp_path
):
    payload = {"questionId": QUESTION, "rating": "good", "requestId": str(uuid4())}
    async with running_backend(database, release_catalog, tmp_path) as client:
        schema = await client.get("/openapi.json")
        assert schema.json() == json.loads((ROOT / "docs/openapi/v0.4.0.json").read_text())
        topics = (await client.get("/api/v1/topics")).json()["items"]
        topic = next(item for item in topics if item["id"] == "javascript-promises")
        detail = await client.get(f"/api/v1/topics/{topic['slug']}")
        assert detail.status_code == 200 and detail.json()["concepts"]
        page = (await client.get("/api/v1/questions", params={"topic": topic["id"]})).json()
        assert QUESTION in {item["id"] for item in page["items"]}
        assert all("answer" not in item for item in page["items"])
        all_cards = (await client.get("/api/v1/questions?limit=100")).json()
        count = all_cards["total"]
        assert 30 <= count <= 50 and len(all_cards["items"]) == count
        for item in all_cards["items"]:
            card = await client.get(f"/api/v1/questions/{item['id']}")
            assert card.status_code == 200
            assert card.json()["answer"]["quick"] and card.json()["answer"]["standard"]
        # Reading answers is read-only; hiding/revealing them belongs to the UI.
        assert (await client.get(OVERVIEW)).json()["totalAttempts"] == 0
        assert (await client.get(DUE)).json()["total"] == 0
        preflight = await client.options(
            GRADE,
            headers={
                "Origin": ORIGIN,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,x-request-id",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers["access-control-allow-origin"] == ORIGIN
        async with httpx.AsyncClient(
            base_url=client.base_url, transport=LoseCommittedResponse(), trust_env=False
        ) as unreliable:
            with pytest.raises(httpx.ReadError, match="Injected lost response"):
                await unreliable.post(GRADE, json=payload)
        assert (await client.get(OVERVIEW)).json()["totalAttempts"] == 1

    # A fresh OS process, engine and index must replay the persisted response.
    async with running_backend(database, release_catalog, tmp_path) as client:
        retry = await client.post(GRADE, json=payload, headers={"Origin": ORIGIN})
        assert retry.status_code == 200
        assert retry.headers["access-control-allow-origin"] == ORIGIN
        async with database.transaction() as uow:
            event = await uow.progress.get_event(LOCAL_PROFILE_ID, UUID(payload["requestId"]))
            state = await uow.progress.get_state(LOCAL_PROFILE_ID, QUESTION)
        result = retry.json()
        assert result["reviewEventId"] == str(event.id)
        assert result["questionId"] == event.question_id
        assert result["rating"] == event.rating.value
        assert datetime.fromisoformat(result["reviewedAt"]) == event.reviewed_at
        assert datetime.fromisoformat(result["nextDueAt"]) == event.state_after.due_at
        assert state.version == 1 and state.snapshot == event.state_after
        assert (await client.post(GRADE, json=payload)).json() == result
        assert (await client.get(DUE)).json()["total"] == 0
        statistics = (await client.get(OVERVIEW)).json()
        assert statistics == {
            "totalAttempts": 1,
            "ratingDistribution": {"again": 0, "hard": 0, "good": 1, "easy": 0},
            "coverage": {
                "reviewedQuestions": 1,
                "publishedQuestions": count,
                "ratio": 1 / count,
            },
            "dueCount": 0,
        }
        conflict = await client.post(GRADE, json={**payload, "rating": "easy"})
        assert conflict.status_code == 409
        assert conflict.json()["error"]["code"] == "review_request_conflict"
        for response in (
            await client.get("/api/v1/questions/missing-card"),
            await client.get("/api/v1/topics/missing-topic"),
            await client.post(GRADE, json={**payload, "questionId": "missing-card"}),
        ):
            assert response.status_code == 404
            assert response.json()["error"]["code"] == "not_found"
            assert response.json()["requestId"] == response.headers["x-request-id"]
        assert (await client.get(OVERVIEW)).json() == statistics


@pytest.mark.parametrize("mode", ["duplicate", "distinct-first", "distinct-existing", "conflict"])
async def test_concurrent_live_http_grades(database, public_catalog, tmp_path, mode):
    first = {"questionId": QUESTION, "rating": "good", "requestId": str(uuid4())}
    second = dict(first)
    if mode.startswith("distinct"):
        second.update(requestId=str(uuid4()), rating="hard")
    elif mode == "conflict":
        second["rating"] = "hard"
    seeded = mode == "distinct-existing"
    async with running_backend(database, public_catalog, tmp_path) as client:
        if seeded:
            seed = await client.post(GRADE, json={**first, "requestId": str(uuid4())})
            assert seed.status_code == 200
        async with database.transaction() as uow:
            previous = await uow.progress.get_state(LOCAL_PROFILE_ID, QUESTION)
        tasks = []
        try:
            async with database.transaction() as blocker:
                await blocker.profiles.lock_local()
                tasks = [
                    asyncio.create_task(client.post(GRADE, json=payload))
                    for payload in (first, second)
                ]
                await wait_for_profile_waiters(database, 2)
                assert not any(task.done() for task in tasks)
            responses = await asyncio.wait_for(asyncio.gather(*tasks), timeout=10)
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        assert sorted(response.status_code for response in responses) == (
            [200, 409] if mode == "conflict" else [200, 200]
        )
        expected = int(seeded) + (2 if mode.startswith("distinct") else 1)
        assert (await client.get(OVERVIEW)).json()["totalAttempts"] == expected
        if mode == "duplicate":
            assert responses[0].json() == responses[1].json()
        async with database.transaction() as uow:
            state = await uow.progress.get_state(LOCAL_PROFILE_ID, QUESTION)
            assert state.version == expected
            events = [
                await uow.progress.get_event(LOCAL_PROFILE_ID, UUID(payload["requestId"]))
                for payload in (first, second)
            ]
        before = previous.snapshot if previous else None
        leading = next(event for event in events if event.state_before == before)
        if mode.startswith("distinct"):
            following = next(event for event in events if event.id != leading.id)
            assert following.state_before == leading.state_after
            assert state.snapshot == following.state_after
        else:
            assert state.snapshot == leading.state_after


async def test_cancelled_http_client_can_retry_same_intent(database, public_catalog, tmp_path):
    payload = {"questionId": QUESTION, "rating": "good", "requestId": str(uuid4())}
    async with running_backend(database, public_catalog, tmp_path) as client:
        task = None
        try:
            async with database.transaction() as blocker:
                await blocker.profiles.lock_local()
                task = asyncio.create_task(client.post(GRADE, json=payload))
                await wait_for_profile_waiters(database, 1)
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
            # Cancellation is not proof of rollback: the server may still commit.
            retry = await client.post(GRADE, json=payload)
            assert retry.status_code == 200
            assert (await client.post(GRADE, json=payload)).json() == retry.json()
            assert (await client.get(OVERVIEW)).json()["totalAttempts"] == 1
            async with database.transaction() as uow:
                state = await uow.progress.get_state(LOCAL_PROFILE_ID, QUESTION)
                assert state.version == 1
        finally:
            if task is not None:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)


async def test_live_unapproved_catalog_stays_empty(database, tmp_path):
    async with running_backend(database, ROOT / "content", tmp_path) as client:
        assert (await client.get("/api/v1/questions")).json()["total"] == 0
        assert (await client.get(f"/api/v1/questions/{QUESTION}")).status_code == 404
        grade = await client.post(
            GRADE, json={"questionId": QUESTION, "rating": "good", "requestId": str(uuid4())}
        )
        assert grade.status_code == 404
        assert (await client.get(DUE)).json()["total"] == 0
        statistics = (await client.get(OVERVIEW)).json()
        assert statistics["totalAttempts"] == statistics["dueCount"] == 0
        assert statistics["coverage"] == {
            "reviewedQuestions": 0,
            "publishedQuestions": 0,
            "ratio": None,
        }
