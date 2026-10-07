"""Prepared owner-only messages. Formatting performs no delivery."""
import datetime as dt


def render(notice):
    event = notice["event"]
    if event == "opened":
        text = "Sentry: a recording problem was detected. Diagnosis may start automatically; no acknowledgment is required to begin diagnosis. At most one approved camera-1 start action is permitted."
    elif event == "resolved":
        text = "Sentry: recording is independently verified after the action boundary. All four cameras have new byte growth and decodable new-segment samples. Check the incident audit for whether the controller action ran or recording resumed independently. Samples do not prove a fault-free timeline."
    elif event.startswith("delivery_failed:"):
        text = "Sentry: notification delivery failed after the permitted attempts. The failure is retained in the operator console; no new repair is authorized."
    else:
        text = "Sentry needs help: recording recovery is unverified or the action outcome is uncertain. No automatic action retry is permitted. Check the operator console and the onsite recorder."
    deadline = notice.get("deadline")
    if deadline is not None:
        text += "\nFixed deadline: " + dt.datetime.fromtimestamp(deadline, dt.timezone.utc).isoformat()
    return text + "\nIncident: " + notice["incident"] + "\nDelivery: " + notice["id"]
