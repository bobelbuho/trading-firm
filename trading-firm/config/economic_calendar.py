"""
Calendrier économique STATIQUE — maintenu À LA MAIN, une fois par an.

Dates 2027 relevées le 19/12/2026 sur les sites officiels :
  - Fed  : federalreserve.gov, calendrier révisé du 12/11/2026
           (la réunion d'octobre 2027 n'a PAS de décision de taux)
  - BLS  : bls.gov/schedule/2027 (emploi NFP et inflation CPI)
  - BCE  : ecb.europa.eu, réunions de politique monétaire
Non couverts : Banque d'Angleterre, Banque du Japon, Australie, etc.

Les heures sont saisies en heure LOCALE de l'institution et converties en
UTC, pour que les changements d'heure été/hiver soient toujours justes.

SÉCURITÉ : si le calendrier ne contient plus aucun événement à venir,
calendar_is_current() renvoie False et le RiskManager refuse tout nouveau
trade. Un calendrier oublié bloque le robot, il ne le laisse plus trader
sans protection.
"""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

_NEW_YORK = ZoneInfo("America/New_York")
_FRANCFORT = ZoneInfo("Europe/Berlin")


def _event(date: str, heure: str, tz: ZoneInfo, nom: str, devises: list[str], avant: int, apres: int) -> dict:
    local = datetime.strptime(f"{date} {heure}", "%Y-%m-%d %H:%M").replace(tzinfo=tz)
    utc = local.astimezone(timezone.utc)
    return {
        "date": utc.strftime("%Y-%m-%d"), "heure_utc": utc.strftime("%H:%M"),
        "nom": nom, "impact": "high", "devises": devises,
        "blackout_before_min": avant, "blackout_after_min": apres,
    }


# Décision à 14h00 (New York), conférence de presse à 14h30.
_FOMC = ["2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09", "2027-07-28", "2027-09-15", "2027-11-17"]
# Publication à 8h30 (New York).
_NFP = ["2027-01-08", "2027-02-05", "2027-03-05", "2027-04-02", "2027-05-07", "2027-06-04",
        "2027-07-02", "2027-08-06", "2027-09-03", "2027-10-08", "2027-11-05", "2027-12-03"]
_CPI = ["2027-01-13", "2027-02-11", "2027-03-10", "2027-04-13", "2027-05-12", "2027-06-10",
        "2027-07-14", "2027-08-11", "2027-09-14", "2027-10-14", "2027-11-10", "2027-12-10"]
# Décision à 14h15 (Francfort), conférence de presse à 14h45.
_BCE = ["2027-02-04", "2027-03-18", "2027-04-29", "2027-06-10", "2027-07-22", "2027-09-09",
        "2027-10-28", "2027-12-16"]

ECONOMIC_EVENTS: list[dict] = sorted(
    [_event(d, "14:00", _NEW_YORK, "Décision de taux Fed (FOMC)", ["USD"], 60, 120) for d in _FOMC]
    + [_event(d, "08:30", _NEW_YORK, "Emploi US (NFP)", ["USD"], 15, 30) for d in _NFP]
    + [_event(d, "08:30", _NEW_YORK, "Inflation US (CPI)", ["USD"], 15, 30) for d in _CPI]
    + [_event(d, "14:15", _FRANCFORT, "Décision de taux BCE", ["EUR"], 30, 90) for d in _BCE],
    key=lambda e: (e["date"], e["heure_utc"]),
)


def _event_datetime(event: dict) -> datetime:
    return datetime.strptime(f"{event['date']} {event['heure_utc']}", "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)


def get_upcoming_events(now: datetime, lookahead_hours: float) -> list[dict]:
    """Retourne les événements dont l'horodatage tombe dans
    [now, now + lookahead_hours], triés du plus proche au plus lointain."""
    horizon = now + timedelta(hours=lookahead_hours)
    upcoming = [e for e in ECONOMIC_EVENTS if now <= _event_datetime(e) <= horizon]
    upcoming.sort(key=_event_datetime)
    return upcoming


def calendar_is_current(now: datetime) -> bool:
    """False quand il ne reste aucun événement à venir : le calendrier est
    périmé et doit être complété avant de retrader."""
    return any(_event_datetime(e) > now for e in ECONOMIC_EVENTS)


def active_blackout_events(now: datetime, before_min: int, after_min: int) -> list[dict]:
    """TOUS les événements à fort impact dont la fenêtre est ouverte (deux
    annonces peuvent se chevaucher, ex. BCE et CPI le même jour)."""
    active = []
    for event in ECONOMIC_EVENTS:
        if event["impact"] != "high":
            continue
        start = _event_datetime(event) - timedelta(minutes=event.get("blackout_before_min", before_min))
        end = _event_datetime(event) + timedelta(minutes=event.get("blackout_after_min", after_min))
        if start <= now <= end:
            active.append(event)
    return active


def is_in_blackout(now: datetime, before_min: int, after_min: int) -> tuple[bool, dict | None]:
    active = active_blackout_events(now, before_min, after_min)
    return (True, active[0]) if active else (False, None)
