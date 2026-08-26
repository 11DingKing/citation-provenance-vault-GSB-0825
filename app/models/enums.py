from enum import Enum


class Conclusion(str, Enum):
    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    INSUFFICIENT = "INSUFFICIENT"


class EvidenceStatus(str, Enum):
    ACTIVE = "ACTIVE"
    STALE = "STALE"
