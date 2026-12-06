import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HIRESENSE_DB", str(Path(tempfile.mkdtemp()) / "test.db"))
for k in ("LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY"):   # tests always use the deterministic MockLLM
    os.environ.pop(k, None)

import pytest  # noqa: E402

from hiresense import scoring  # noqa: E402
from hiresense.agent import HireSenseService  # noqa: E402
from hiresense.config import Budget  # noqa: E402
from hiresense.llm import MockLLM  # noqa: E402
from hiresense.state import StateStore  # noqa: E402
from hiresense.tools import InProcessGateway, Tools  # noqa: E402

BRIEFS = {
    "B1": "Senior backend engineer in Bengaluru, 5-8 years, strong Java and Kafka, preferably product engineering experience, with experience building scalable distributed systems.",
    "B2": "We need a strong data person who can help us scale our pipelines. Startup experience is a plus.",
    "B4": "Principal engineer for a low-latency trading platform, on-site in Pune. Must have 10+ years, C++ or Rust, and hands-on low-latency trading systems experience (market data, order books, matching engines). Kernel bypass or FPGA exposure is a bonus.",
    "B5": "Backend engineer for our payments platform, written in Go. 4+ years. Payments domain experience is required. Go is preferred, but strong Java or Kotlin backend engineers who can switch to Go are welcome. Bengaluru or remote.",
}


@pytest.fixture(scope="session")
def tools():
    st = StateStore(Path(tempfile.mkdtemp()) / "tools.db")
    t = Tools(state=st)
    scoring.set_corpus(list(t.store.profiles.values()))
    return t


@pytest.fixture
def make_svc(tools):
    def _make(gateway=None, budget=None, fail_next=0, mode="improved"):
        b = budget or Budget()
        return HireSenseService(gateway or InProcessGateway(tools), tools.state,
                                llm_factory=lambda: MockLLM(budget=b, fail_next=fail_next), mode=mode, budget=b)
    return _make
