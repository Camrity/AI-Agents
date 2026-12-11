"""Publish a status snapshot and initialize a candidate-owned preparation worksheet."""

from secrets import randbelow

from src.workspace.google import SHEETS

SOURCE = "Camrity Jobs"
PREP = "Camrity Prep"
MARKER = "camrity.jobs.owner"


def cell(value):
    key = "numberValue" if isinstance(value, int) else "stringValue"
    return {"userEnteredValue": {key: value}}


def header(title):
    return {
        **cell(title),
        "userEnteredFormat": {
            "backgroundColor": {"red": 0.13, "green": 0.24, "blue": 0.32},
            "textFormat": {
                "bold": True,
                "foregroundColor": {"red": 1, "green": 1, "blue": 1},
            },
        },
    }


def sheet_requests(metadata, owner, jobs):
    sheets = metadata.get("sheets", [])
    source = next(
        (
            s
            for s in sheets
            if any(
                m.get("metadataKey") == MARKER and m.get("metadataValue") == owner
                for m in s.get("developerMetadata", [])
            )
        ),
        None,
    )
    requests = []
    count = max(1000, len(jobs) + 1)
    if source:
        props = source["properties"]
        source_id = props["sheetId"]
        if props["gridProperties"]["rowCount"] < count:
            requests.append(
                {
                    "appendDimension": {
                        "sheetId": source_id,
                        "dimension": "ROWS",
                        "length": count - props["gridProperties"]["rowCount"],
                    }
                }
            )
    else:
        if any(s["properties"]["title"] in {SOURCE, PREP} for s in sheets):
            raise ValueError(
                "Choose a workbook with free Camrity Jobs and Camrity Prep tab names."
            )
        used = {s["properties"]["sheetId"] for s in sheets}

        def new_id():
            while True:
                value = randbelow(2**30) + 1
                if value not in used:
                    used.add(value)
                    return value

        source_id, prep_id = new_id(), new_id()
        for sheet_id, title, columns in [
            (
                source_id,
                SOURCE,
                [
                    "Application ID",
                    "Company",
                    "Role",
                    "Submission",
                    "Latest mail update",
                ],
            ),
            (
                prep_id,
                PREP,
                [
                    "Application ID",
                    "Company",
                    "Submission",
                    "Latest mail update",
                    "Next action",
                    "Practice notes",
                    "Resource link",
                ],
            ),
        ]:
            requests.extend(
                [
                    {
                        "addSheet": {
                            "properties": {
                                "sheetId": sheet_id,
                                "title": title,
                                "gridProperties": {
                                    "frozenRowCount": 1,
                                    "rowCount": count,
                                    "columnCount": 26,
                                },
                            }
                        }
                    },
                    {
                        "updateCells": {
                            "start": {"sheetId": sheet_id},
                            "rows": [{"values": [header(c) for c in columns]}],
                            "fields": "userEnteredValue,userEnteredFormat",
                        }
                    },
                    {
                        "updateDimensionProperties": {
                            "range": {
                                "sheetId": sheet_id,
                                "dimension": "COLUMNS",
                                "startIndex": 0,
                                "endIndex": len(columns),
                            },
                            "properties": {"pixelSize": 180},
                            "fields": "pixelSize",
                        }
                    },
                ]
            )
        requests.append(
            {
                "createDeveloperMetadata": {
                    "developerMetadata": {
                        "metadataKey": MARKER,
                        "metadataValue": owner,
                        "visibility": "DOCUMENT",
                        "location": {"sheetId": source_id},
                    }
                }
            }
        )
        # Notes stay keyed to an ID the user selects. Sorting or replacing the source cannot move notes to a new job.
        values = [cell(jobs[0][0]) if jobs else {}]
        for column in (2, 4, 5):
            formula = f'=ARRAYFORMULA(IF(A2:A="","",IFNA(VLOOKUP(A2:A,\'{SOURCE}\'!A:E,{column},FALSE),"")))'
            values.append({"userEnteredValue": {"formulaValue": formula}})
        requests.append(
            {
                "updateCells": {
                    "start": {"sheetId": prep_id, "rowIndex": 1},
                    "rows": [{"values": values}],
                    "fields": "userEnteredValue",
                }
            }
        )
        requests.append(
            {
                "setDataValidation": {
                    "range": {
                        "sheetId": prep_id,
                        "startRowIndex": 1,
                        "startColumnIndex": 0,
                        "endColumnIndex": 1,
                    },
                    "rule": {
                        "condition": {
                            "type": "ONE_OF_RANGE",
                            "values": [{"userEnteredValue": f"='{SOURCE}'!$A$2:$A"}],
                        },
                        "showCustomUi": True,
                        "strict": True,
                    },
                }
            }
        )
    # Google clears trailing values in this range. Formats, headers and other tabs stay user-owned.
    requests.append(
        {
            "updateCells": {
                "range": {
                    "sheetId": source_id,
                    "startRowIndex": 1,
                    "startColumnIndex": 0,
                    "endColumnIndex": 5,
                },
                "rows": [{"values": [cell(v) for v in row]} for row in jobs],
                "fields": "userEnteredValue",
            }
        }
    )
    return requests


def publish(google, spreadsheet_id, owner, jobs, study=None):
    url = f"{SHEETS}/{spreadsheet_id}"
    meta = google.request(
        "GET",
        url,
        params={
            "fields": "sheets(properties(sheetId,title,gridProperties),developerMetadata)"
        },
    )
    commands = sheet_requests(meta, owner, jobs)
    if study is not None:
        reserved = {
            r["addSheet"]["properties"]["sheetId"] for r in commands if "addSheet" in r
        }
        commands.extend(study_requests(meta, owner, study, reserved))
    google.request(
        "POST",
        url + ":batchUpdate",
        json={"requests": commands},
    )


def study_requests(metadata, owner, rows, reserved):
    """Only replace columns A:D on the worksheet carrying this profile's marker."""
    marker = "camrity.study.owner"
    title = "Camrity Study"
    sheets = metadata.get("sheets", [])
    commands = []
    target = next(
        (
            s
            for s in sheets
            if any(
                m.get("metadataKey") == marker and m.get("metadataValue") == owner
                for m in s.get("developerMetadata", [])
            )
        ),
        None,
    )
    if target:
        sheet_id = target["properties"]["sheetId"]
    else:
        if any(s["properties"]["title"] == title for s in sheets):
            raise ValueError("Rename the existing Camrity Study tab before syncing.")
        used = {s["properties"]["sheetId"] for s in sheets} | reserved
        sheet_id = randbelow(2**30) + 1
        while sheet_id in used:
            sheet_id = randbelow(2**30) + 1
        commands = [
            {
                "addSheet": {
                    "properties": {
                        "sheetId": sheet_id,
                        "title": title,
                        "gridProperties": {"frozenRowCount": 1},
                    }
                }
            },
            {
                "createDeveloperMetadata": {
                    "developerMetadata": {
                        "metadataKey": marker,
                        "metadataValue": owner,
                        "visibility": "DOCUMENT",
                        "location": {"sheetId": sheet_id},
                    }
                }
            },
        ]
    values = [
        {
            "values": [
                header(k)
                for k in (
                    "Topic",
                    "Study Desk note",
                    "Next practice questions",
                    "Video lessons",
                )
            ]
        }
    ]
    values.extend({"values": [cell(v) for v in row]} for row in rows)
    commands.append(
        {
            "updateCells": {
                "start": {"sheetId": sheet_id},
                "rows": values,
                "fields": "userEnteredValue",
            }
        }
    )
    return commands
