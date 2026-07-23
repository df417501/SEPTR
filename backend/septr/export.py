"""Export hospital contacts to CSV and Excel (one row per contact)."""

from __future__ import annotations

import csv
import io
import logging
from typing import Any, Iterable

from openpyxl import Workbook

from septr.profile.models import HospitalProfile, PersonContact

logger = logging.getLogger(__name__)

EXPORT_HEADERS = [
    "Hospital Name",
    "CMS Facility ID",
    "Official Website",
    "Name",
    "Title",
    "Department",
    "Priority",
    "Email Address",
    "All Email Addresses",
    "Phone Number",
    "Source URL",
    "Confidence Score",
]


def iter_contact_rows(profiles: Iterable[HospitalProfile]) -> list[dict[str, Any]]:
    """Flatten hospital profiles into one export row per contact.

    Hospital fields are repeated on each contact row for easy filtering.
    Multiple emails for one contact are preserved in ``All Email Addresses``;
    each distinct email also emits its own row when more than one exists.
    """

    rows: list[dict[str, Any]] = []
    for profile in profiles:
        website = (profile.identity.data or {}).get("homepage_url") or (
            f"https://{(profile.identity.data or {}).get('official_domain')}"
            if (profile.identity.data or {}).get("official_domain")
            else ""
        )
        people_raw = (profile.contacts.data or {}).get("people") or []
        for item in people_raw:
            person = item if isinstance(item, PersonContact) else PersonContact.from_dict(item)
            emails = person.all_emails() or [""]
            for email in emails:
                rows.append(
                    {
                        "Hospital Name": profile.cms.name,
                        "CMS Facility ID": profile.cms.facility_id,
                        "Official Website": website,
                        "Name": person.full_name or "",
                        "Title": person.title or "",
                        "Department": person.department or "",
                        "Priority": person.priority if person.priority is not None else "",
                        "Email Address": email,
                        "All Email Addresses": "; ".join(person.all_emails()),
                        "Phone Number": person.phone or "",
                        "Source URL": person.source_url or "",
                        "Confidence Score": person.confidence,
                    }
                )
    logger.info("Built export rows count=%s", len(rows))
    return rows


def export_csv(profiles: Iterable[HospitalProfile]) -> bytes:
    """Serialize contact rows to CSV bytes."""

    rows = iter_contact_rows(profiles)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=EXPORT_HEADERS)
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buffer.getvalue().encode("utf-8")


def export_xlsx(profiles: Iterable[HospitalProfile]) -> bytes:
    """Serialize contact rows to an Excel workbook."""

    rows = iter_contact_rows(profiles)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Hospital Contacts"
    sheet.append(EXPORT_HEADERS)
    for row in rows:
        sheet.append([row.get(header, "") for header in EXPORT_HEADERS])
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()
