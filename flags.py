"""Transparent flag rules for current-student check-in answers."""

from datetime import date

QUESTIONS = {
    "P-SHARE": "Is there anything else you'd like to share about how you're doing?",
    "P-FIN": "Are you experiencing any financial stress that's affecting your academics?",
    "P-ADV": "Do you need help or support from your advisor this week?",
    "P-WL": "How manageable does your current workload feel?",
}

WORKLOAD_TOO_MUCH = "5 = Too much"

FLAG_META = {
    "share": {
        "label": "Open comment to review",
        "rule": '%s — student wrote a response' % QUESTIONS["P-SHARE"],
        "help": False,
    },
    "financial": {
        "label": "Financial stress",
        "rule": "%s = Yes" % QUESTIONS["P-FIN"],
        "help": True,
    },
    "advisor": {
        "label": "Advisor support requested",
        "rule": "%s = Yes" % QUESTIONS["P-ADV"],
        "help": True,
    },
    "workload": {
        "label": "Workload too much",
        "rule": "%s = 5 (Too much)" % QUESTIONS["P-WL"],
        "help": True,
    },
}


def _text(value):
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return " ".join(str(v) for v in value).strip()
    return str(value).strip()


def is_yes(value):
    return _text(value).lower() == "yes"


def is_workload_too_much(value):
    text = _text(value)
    return text.startswith("5") or text == "5"


def answers_from_checkin(row):
    """Map stored check-in fields to survey question ids."""
    if not row:
        return {}
    if row.get("answers"):
        return dict(row["answers"])
    answers = {}
    if row.get("share") or row.get("comment"):
        answers["P-SHARE"] = row.get("share") or row.get("comment")
    if "financial_stress" in row:
        answers["P-FIN"] = row["financial_stress"]
    elif row.get("financial") == 5:
        answers["P-FIN"] = "Yes"
    if "advisor_help" in row:
        answers["P-ADV"] = row["advisor_help"]
    elif row.get("advising") is True:
        answers["P-ADV"] = "Yes"
    elif row.get("advising") is False:
        answers["P-ADV"] = "No"
    if row.get("workload_choice"):
        answers["P-WL"] = row["workload_choice"]
    elif row.get("workload") == 5:
        answers["P-WL"] = WORKLOAD_TOO_MUCH
    return answers


def evaluate_answers(answers):
    """Return flag dicts (no student identity) for a set of survey answers."""
    answers = answers or {}
    found = []
    share = _text(answers.get("P-SHARE"))
    if share:
        found.append({"code": "share", "value": share, **FLAG_META["share"]})
    if is_yes(answers.get("P-FIN")):
        found.append({"code": "financial", "value": "Yes", **FLAG_META["financial"]})
    if is_yes(answers.get("P-ADV")):
        found.append({"code": "advisor", "value": "Yes", **FLAG_META["advisor"]})
    if is_workload_too_much(answers.get("P-WL")):
        found.append(
            {
                "code": "workload",
                "value": _text(answers.get("P-WL")) or WORKLOAD_TOO_MUCH,
                **FLAG_META["workload"],
            }
        )
    return found


def flags_for_student(student, status="active"):
    latest = student["checkins"][-1] if student.get("checkins") else None
    if not latest:
        return []
    rows = []
    submitted = latest.get("date") or str(date.today())
    for item in evaluate_answers(answers_from_checkin(latest)):
        rows.append(
            {
                "id": "%s-%s-%s" % (student["id"], item["code"], submitted),
                "student_id": student["id"],
                "student": student["name"],
                "type": item["label"],
                "code": item["code"],
                "rule": item["rule"],
                "value": item["value"],
                "help": item["help"],
                "status": status,
                "date": submitted,
            }
        )
    return rows


def all_flags(students, reviewed_ids=None):
    reviewed_ids = set(reviewed_ids or [])
    rows = []
    for student in students:
        for flag in flags_for_student(student):
            if flag["id"] in reviewed_ids:
                flag["status"] = "reviewed"
            rows.append(flag)
    return rows


def students_needing_help(students, flags):
    active_help = {f["student_id"] for f in flags if f["status"] == "active" and f["help"]}
    return [s for s in students if s["id"] in active_help]


def flag_totals(flags):
    active = [f for f in flags if f["status"] == "active"]
    help_flags = [f for f in active if f["help"]]
    codes = {code: 0 for code in FLAG_META}
    for flag in active:
        codes[flag["code"]] = codes.get(flag["code"], 0) + 1
    student_help = {f["student_id"] for f in help_flags}
    student_comments = {f["student_id"] for f in active if f["code"] == "share"}
    return {
        "active": len(active),
        "help_flags": len(help_flags),
        "students_help": len(student_help),
        "comments": codes["share"],
        "students_comments": len(student_comments),
        "financial": codes["financial"],
        "advisor": codes["advisor"],
        "workload": codes["workload"],
    }
