import httpx
from fastapi.testclient import TestClient
from monitor_agent import CheckResult, MonitorAgent, Target, TargetState, http_probe
from monitor_agent_api import app, get_agent

from agentforge.llm.fake import FakeChatModel

T = Target("api", "http://x/health")


class Script:
    """feeds a probe a prepared list of results, one per tick"""

    def __init__(self, results):
        self.results = list(results)

    async def __call__(self, target):
        return self.results.pop(0)


def ok(ms=100.0):
    return CheckResult("api", True, ms, 200)


def bad():
    return CheckResult("api", False, 5000.0, 500)


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def make(results, **kw):
    alerts = []

    async def alerter(a):
        alerts.append(a)

    llm = FakeChatModel.scripted(["incident note"])
    agent = MonitorAgent(llm, [T], Script(results), alerter, **kw)
    return agent, alerts


async def test_down_alert_needs_consecutive_failures():
    agent, alerts = make([ok(), bad(), bad(), bad()])
    for _ in range(4):
        await agent.tick()
    assert [a.kind for a in alerts] == ["down"]  # fired once, not on every failure
    assert alerts[0].message == "incident note"


async def test_recovery_alert_after_down():
    agent, alerts = make([bad(), bad(), ok()])
    for _ in range(3):
        await agent.tick()
    assert [a.kind for a in alerts] == ["down", "recovered"]
    assert not agent.state["api"].down


async def test_latency_spike_triggers_slow_alert():
    results = [ok(100 + i % 3) for i in range(15)] + [ok(900.0)]
    agent, alerts = make(results)
    for _ in range(len(results)):
        await agent.tick()
    assert [a.kind for a in alerts] == ["slow"]


async def test_slow_alert_respects_cooldown():
    clock = Clock()
    results = [ok(100 + i % 3) for i in range(15)] + [ok(900.0), ok(950.0)]
    agent, alerts = make(results, clock=clock, cooldown=300)
    for _ in range(len(results)):
        await agent.tick()
    assert len(alerts) == 1
    clock.now = 400
    agent.probe = Script([ok(1000.0)])
    await agent.tick()
    assert len(alerts) == 2


async def test_alert_still_sent_when_model_fails():
    class Broken(FakeChatModel):
        def _generate(self, *a, **k):
            raise RuntimeError("model down")

    sent = []

    async def alerter(a):
        sent.append(a)

    agent = MonitorAgent(Broken(), [T], Script([bad(), bad()]), alerter)
    await agent.tick()
    await agent.tick()
    assert sent and sent[0].message == "down detected on api"


def test_zscore_needs_enough_samples():
    state = TargetState()
    state.window.extend([100.0] * 5)
    assert state.zscore(5000) == 0.0
    state.window.extend([100.0] * 10)
    assert state.zscore(5000) > 10


async def test_http_probe_against_mock_transport():
    def handler(request):
        return httpx.Response(200 if "good" in str(request.url) else 503)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    probe = http_probe(client)
    assert (await probe(Target("g", "http://good/x"))).ok
    result = await probe(Target("b", "http://bad/x"))
    assert not result.ok and result.status == 503

    def boom(request):
        raise httpx.ConnectError("refused")

    broken = http_probe(httpx.AsyncClient(transport=httpx.MockTransport(boom)))
    assert (await broken(T)).error == "ConnectError"


def test_api_status_and_tick():
    agent, _ = make([ok(), ok()])
    app.dependency_overrides[get_agent] = lambda: agent
    client = TestClient(app)
    assert client.post("/monitor/tick").json() == []
    assert client.get("/monitor/status").json()["api"]["down"] is False
    app.dependency_overrides.clear()
