# First eval suite for AskIT: 6 questions, 2 metrics, judge qwen2.5:7b
import json, os
from pathlib import Path
import pytest, requests
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")
from deepeval import assert_test
from deepeval.metrics import AnswerRelevancyMetric, FaithfulnessMetric
from deepeval.models import OllamaModel
from deepeval.test_case import LLMTestCase

APP = os.environ.get("APP_CHAT_URL", "http://localhost:8765/api/chat")
JUDGE = OllamaModel(model=os.environ.get("JUDGE_MODEL", "qwen2.5:7b"), base_url="http://localhost:11434", temperature=0)
CASES = json.loads((Path(__file__).parent / "cases.json").read_text())

@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_answer(case):
    d = requests.post(APP, json={"message": case["question"]}, timeout=300).json()
    tc = LLMTestCase(input=case["question"], actual_output=d["answer"], expected_output=case["reference_answer"],
                     retrieval_context=d["contexts"])
    assert_test(tc, [AnswerRelevancyMetric(threshold=0.7, model=JUDGE, async_mode=False),
                     FaithfulnessMetric(threshold=0.7, model=JUDGE, async_mode=False)])
