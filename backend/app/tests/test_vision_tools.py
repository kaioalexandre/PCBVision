import pytest
import numpy as np
import cv2

from app.vision.tools.base import ROIGeometry, ToolExecutionContext
from app.vision.tools.presence import PresenceTool, ReferenceCompareTool, extract_roi
from app.vision.pipelines.executor import PipelineExecutor
from app.vision.rules.engine import RulesEngine
from app.vision.alignment.service import AlignmentService


@pytest.fixture
def sample_image():
    img = np.zeros((200, 200, 3), dtype=np.uint8)
    img[50:100, 50:100] = (0, 0, 255)
    return img


@pytest.fixture
def sample_geometry():
    return ROIGeometry(shape_type="rectangle", x=50, y=50, width=50, height=50)


def test_extract_roi(sample_image, sample_geometry):
    roi = extract_roi(sample_image, sample_geometry)
    assert roi.shape == (50, 50, 3)
    assert np.mean(roi[:, :, 2]) > 200


def test_presence_tool_present(sample_image, sample_geometry):
    ref_roi = extract_roi(sample_image, sample_geometry)
    tool = PresenceTool(tool_id="1", name="test", parameters={"threshold": 0.5})
    context = ToolExecutionContext(reference_roi=ref_roi)
    result = tool.execute(sample_image, sample_geometry, context)
    assert result.result == "OK"
    assert result.confidence is not None
    assert result.confidence > 0.5


def test_presence_tool_absent(sample_image, sample_geometry):
    empty = np.zeros((200, 200, 3), dtype=np.uint8)
    ref_roi = extract_roi(sample_image, sample_geometry)
    tool = PresenceTool(tool_id="1", name="test", parameters={"threshold": 0.9})
    context = ToolExecutionContext(reference_roi=ref_roi)
    result = tool.execute(empty, sample_geometry, context)
    assert result.result == "NOK"


def test_reference_compare_identical(sample_image, sample_geometry):
    ref_roi = extract_roi(sample_image, sample_geometry)
    tool = ReferenceCompareTool(tool_id="2", name="compare", parameters={"max_diff_percent": 5.0})
    context = ToolExecutionContext(reference_roi=ref_roi)
    result = tool.execute(sample_image, sample_geometry, context)
    assert result.result == "OK"
    assert result.data["diff_percent"] < 5.0


def test_reference_compare_different(sample_image, sample_geometry):
    different = sample_image.copy()
    different[50:100, 50:100] = (255, 0, 0)
    ref_roi = extract_roi(sample_image, sample_geometry)
    tool = ReferenceCompareTool(tool_id="2", name="compare", parameters={"max_diff_percent": 1.0})
    context = ToolExecutionContext(reference_roi=ref_roi)
    result = tool.execute(different, sample_geometry, context)
    assert result.result == "NOK"


def test_pipeline_executor(sample_image, sample_geometry):
    ref_roi = extract_roi(sample_image, sample_geometry)
    configs = [
        {"id": 1, "name": "presence", "tool_type": "presence", "enabled": True, "execution_order": 0,
         "parameters": {"threshold": 0.5}},
        {"id": 2, "name": "compare", "tool_type": "reference_compare", "enabled": True, "execution_order": 1,
         "parameters": {"max_diff_percent": 5.0}, "run_condition": "if_previous_ok"},
    ]
    executor = PipelineExecutor(configs)
    results, region_result, elapsed = executor.execute_roi(
        sample_image, sample_geometry, sample_image, sample_geometry
    )
    assert len(results) == 2
    assert region_result == "OK"
    assert elapsed > 0


def test_rules_engine_presence_false():
    engine = RulesEngine([{
        "name": "absent", "expression": {"type": "presence_false"},
        "result_on_match": "NOK", "priority": 10, "enabled": True,
    }])
    tool_results = [{"tool_type": "presence", "data": {"presence": "absent"}, "result": "NOK"}]
    result, _ = engine.evaluate_region(tool_results, "OK")
    assert result == "NOK"


def test_rules_engine_pcb_ok():
    engine = RulesEngine()
    regions = [
        {"roi_name": "C12", "result": "OK"},
        {"roi_name": "R8", "result": "OK"},
    ]
    result, _ = engine.evaluate_pcb(regions)
    assert result == "OK"


def test_rules_engine_pcb_nok():
    engine = RulesEngine()
    regions = [
        {"roi_name": "C12", "result": "NOK", "is_critical": True},
    ]
    result, messages = engine.evaluate_pcb(regions)
    assert result == "NOK"
    assert len(messages) > 0


def test_alignment_identity():
    img = np.zeros((100, 100, 3), dtype=np.uint8)
    aligner = AlignmentService({"method": "none"})
    aligned, matrix, ok, msg = aligner.align(img, img)
    assert ok
    assert aligned.shape == img.shape


def test_ai_classification_tool(sample_image, sample_geometry):
    from app.vision.tools.ai_classification import AIClassificationTool
    tool = AIClassificationTool(tool_id="3", name="ai", parameters={"min_confidence": 0.5})
    result = tool.execute(sample_image, sample_geometry, ToolExecutionContext())
    assert result.result in ("OK", "NOK", "INCONCLUSIVE")
    assert result.data.get("is_fictitious") is True
