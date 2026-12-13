from pydantic import BaseModel
from typing import Dict, Optional, List


class AlertInstance(BaseModel):
    status: str  # firing or resolved
    labels: Dict[str, str]
    annotations: Dict[str, str]
    startsAt: str
    endsAt: Optional[str] = None
    generatorURL: Optional[str] = None
    fingerprint: Optional[str] = None

    def __str__(self):
        return (
            f"alert[status={self.status}, "
            f"name={self.labels.get('alertname')}, "
            f"severity={self.labels.get('severity')}, "
            f"instance={self.labels.get('instance')}, "
            f"summary={self.annotations.get('summary')}]"
        )


class AlertManagerWebhook(BaseModel):
    version: str
    groupKey: str
    truncatedAlerts: int = 0
    status: str  # firing or resolved
    receiver: str
    groupLabels: Dict[str, str]
    commonLabels: Dict[str, str]
    commonAnnotations: Dict[str, str]
    externalURL: str
    alerts: List[AlertInstance]
