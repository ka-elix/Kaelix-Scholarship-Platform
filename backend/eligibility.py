from datetime import date


def _as_date(d):
    if isinstance(d, str):
        return date.fromisoformat(d[:10])
    return d


def evaluate(profile: dict, scholarship: dict) -> dict:
    """Return {is_eligible, match_score, passed_criteria, failed_criteria}."""
    passed, failed = [], []

    if not scholarship.get("is_active", True):
        failed.append("Scholarship is inactive")

    dl = _as_date(scholarship["deadline"])
    if dl < date.today():
        failed.append(f"Deadline {dl.isoformat()} has passed")

    # CGPA
    if float(profile["cgpa"]) >= float(scholarship["min_cgpa"]):
        passed.append(f"CGPA {profile['cgpa']} >= {scholarship['min_cgpa']:.2f}")
    else:
        failed.append(f"CGPA {profile['cgpa']} < {scholarship['min_cgpa']:.2f}")

    # Income
    max_inc = scholarship.get("max_family_income")
    if max_inc is None:
        passed.append("No income cap")
    elif float(profile["annual_family_income"]) <= float(max_inc):
        passed.append(
            f"Income {float(profile['annual_family_income']):.0f} <= {float(max_inc):.0f}"
        )
    else:
        failed.append(
            f"Income {float(profile['annual_family_income']):.0f} > {float(max_inc):.0f}"
        )

    # Degree / Department / Category / Gender
    field_map = {
        "eligible_degree": ("Degree", "degree_level"),
        "eligible_department": ("Department", "department"),
        "eligible_category": ("Category", "category"),
        "eligible_gender": ("Gender", "gender"),
    }
    for sch_field, (label, prof_field) in field_map.items():
        req = scholarship.get(sch_field, "Any")
        actual = profile.get(prof_field)
        if req == "Any" or req == actual:
            passed.append(f"{label} {actual} matches")
        else:
            failed.append(f"{label} {actual} != {req}")

    if failed:
        return {
            "is_eligible": False,
            "match_score": 0.0,
            "passed_criteria": passed,
            "failed_criteria": failed,
        }

    # Score: 50 base + up to 20 CGPA headroom + up to 15 income headroom + 5/specific field
    score = 50.0
    min_cgpa = float(scholarship["min_cgpa"])
    cgpa_span = max(10.0 - min_cgpa, 0.1)
    cgpa_over = min(float(profile["cgpa"]) - min_cgpa, cgpa_span)
    score += 20.0 * max(0.0, cgpa_over / cgpa_span)

    if max_inc and float(max_inc) > 0:
        ratio = max(0.0, 1.0 - float(profile["annual_family_income"]) / float(max_inc))
        score += 15.0 * ratio

    for f in ("eligible_degree", "eligible_department", "eligible_category", "eligible_gender"):
        if scholarship.get(f) != "Any":
            score += 5.0

    return {
        "is_eligible": True,
        "match_score": round(min(100.0, score), 2),
        "passed_criteria": passed,
        "failed_criteria": failed,
    }