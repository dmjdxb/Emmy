"""Exercise the real dashboard routes in an isolated subprocess with no external traffic."""
import asyncio
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from unittest.mock import patch


async def check(action):
    import httpx
    from robin import web_server as web
    from robin.config import get_env_path

    assert get_env_path().resolve().is_relative_to(Path.home().resolve())
    service = web._load_persistent_swarm_backend()
    base = "/api/frontier-architect"
    test_value = "sk-proj-fictional-offline-test-string"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=web.app),
            base_url="http://127.0.0.1", headers={web._SESSION_HEADER_NAME: web._SESSION_TOKEN}) as client:
        async def configure(body):
            response = await client.post(base+"/configure", json=body)
            assert response.status_code == 200, response.status_code
            assert test_value not in response.text
            return response.json()

        async def status():
            response = await client.get(base+"/status")
            assert response.status_code == 200, response.status_code
            return response.json()

        if action == "set":
            result = await configure(dict(api_key=test_value, manual_model_override="test-model",
                                          max_usd_per_campaign=0, max_usd_per_day=5, max_calls_per_hour=10))
            assert result["key_is_set"] and not result["configured"]
            assert result["budget"]["policy"]["max_usd_per_campaign"] == 0
        elif action == "restart":
            result = await status()
            assert result["key_is_set"] and result["manual_model_override"] == "test-model"
            assert result["budget"]["policy"]["max_usd_per_day"] == 5
            started, release = threading.Event(), threading.Event()
            def slow(**kw):
                started.set()
                assert release.wait(4), "dashboard was blocked by the probe"
                return {"ok": True, "resolved_model": {"model_id": "simulated"}}
            with patch.object(service, "probe_frontier_architect_ui", slow):
                task = asyncio.create_task(client.post(base+"/probe"))
                try:
                    assert await asyncio.to_thread(started.wait, 2)
                    assert (await client.post(base+"/probe")).status_code == 409
                    await asyncio.wait_for(status(), 1)
                    result = await asyncio.wait_for(configure(dict(max_calls_per_hour=9)), 1)
                    assert result["budget"]["policy"]["max_calls_per_hour"] == 9
                finally:
                    release.set()
                assert (await task).status_code == 200
            with patch.object(service, "probe_frontier_architect_ui", lambda **_: {"configured": False}):
                assert (await client.post(base+"/probe")).status_code == 400
            def limited(**kw):
                error = RuntimeError("private provider content")
                error.http_status = 429
                raise error
            with patch.object(service, "probe_frontier_architect_ui", limited):
                resp = await client.post(base+"/probe")
                assert resp.status_code == 429 and "private provider content" not in resp.text
                assert "quota" in resp.text
            started.clear()
            release.clear()
            with patch.object(service, "probe_frontier_architect_ui", slow), patch.object(web, "_FRONTIER_PROBE_WAIT", 0.05):
                try:
                    assert (await client.post(base+"/probe")).status_code == 504
                    assert (await client.post(base+"/probe")).status_code == 409
                finally:
                    release.set()
                assert (await web._frontier_probe_task)["ok"]
            assert not (await configure(dict(api_key="")))["key_is_set"]
        else:
            assert not (await status())["key_is_set"]
        print("PASS", action, flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(HOME=tmp, EMMY_HOME=tmp, HERMES_HOME=tmp, PATH=os.environ["PATH"])
            for phase in ("set", "restart", "removed"):
                subprocess.run([sys.executable, "-I", "-B", __file__, phase], env=env, check=True, timeout=40)
    else:
        asyncio.run(check(sys.argv[1]))
