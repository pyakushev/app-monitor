import logging

from fastapi import FastAPI, BackgroundTasks

from .models import AlertManagerWebhook

app = FastAPI(title="notifier")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger("notifier")
logger.setLevel(logging.INFO)


def handle_alerts(alert_webhook: AlertManagerWebhook):
    for alert in alert_webhook.alerts:
        if alert.status == "resolved":
            logger.log(logging.INFO, f"{alert}")
        if alert.status == "firing":
            severity = alert.labels.get("severity")
            if severity == "critical":
                logger.log(logging.CRITICAL, f"{alert}")
            else:
                logger.log(logging.WARNING, f"{alert}")


@app.post("/alerts/webhook")
async def notify_default(
    background_tasks: BackgroundTasks,
    payload: AlertManagerWebhook,
):
    background_tasks.add_task(handle_alerts, payload)
    return {"status": "ok"}


@app.get("/healthy")
async def healthy():
    return {"status": "ok"}
