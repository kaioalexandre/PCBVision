from enum import StrEnum


class InspectionResult(StrEnum):
    OK = "OK"
    NOK = "NOK"
    REVIEW = "REVIEW"
    INCONCLUSIVE = "INCONCLUSIVE"
    IGNORED = "IGNORED"
    ACQUISITION_ERROR = "ACQUISITION_ERROR"
    PROCESSING_ERROR = "PROCESSING_ERROR"


class RecipeStatus(StrEnum):
    DRAFT = "draft"
    VALIDATING = "validating"
    APPROVED = "approved"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class TriggerSource(StrEnum):
    MANUAL = "manual"
    MODBUS = "modbus"
    REPEAT = "repeat"
    SIMULATOR = "simulator"


class ToolType(StrEnum):
    PRESENCE = "presence"
    REFERENCE_COMPARE = "reference_compare"
    MEASUREMENT = "measurement"
    POSITION = "position"
    COLOR = "color"
    CONTOURS = "contours"
    BLOB = "blob"
    OCR = "ocr"
    AI_CLASSIFICATION = "ai_classification"
    AI_DETECTION = "ai_detection"
    AI_SEGMENTATION = "ai_segmentation"
    ANOMALY_DETECTION = "anomaly_detection"


class PresenceResult(StrEnum):
    PRESENT = "present"
    ABSENT = "absent"
    INCONCLUSIVE = "inconclusive"


class ModbusState(StrEnum):
    OFFLINE = "OFFLINE"
    CONNECTING = "CONNECTING"
    READY = "READY"
    TRIGGER_RECEIVED = "TRIGGER_RECEIVED"
    ACQUIRING = "ACQUIRING"
    PROCESSING = "PROCESSING"
    RESULT_READY = "RESULT_READY"
    WAITING_ACK = "WAITING_ACK"
    ERROR = "ERROR"


class CameraType(StrEnum):
    SIMULATED = "simulated"
    USB = "usb"
    FILE = "file"
    FOLDER = "folder"
    GIGE = "gige"


class AIModelType(StrEnum):
    CLASSIFICATION = "classification"
    DETECTION = "detection"
    SEGMENTATION = "segmentation"
    ANOMALY = "anomaly"


class FailBehavior(StrEnum):
    STOP_PIPELINE = "stop_pipeline"
    CONTINUE = "continue"
    REVIEW = "review"
    IGNORE = "ignore"


class RunCondition(StrEnum):
    ALWAYS = "always"
    IF_PREVIOUS_OK = "if_previous_ok"
    IF_PRESENT = "if_present"
    IF_INCONCLUSIVE = "if_inconclusive"
    IF_CONFIDENCE_BELOW = "if_confidence_below"
