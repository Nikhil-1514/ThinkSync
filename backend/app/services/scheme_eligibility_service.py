from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, List, Optional

from app.models.enums import SchemeApplicationStatus, SchemeEligibilityStatus
from app.models.patient import Patient
from app.models.referral import AshaAssignment, Referral
from app.models.support import (
    GovernmentScheme,
    PatientEligibilityProfile,
    SchemeApplication,
)

SCHEME_CATEGORIES: list[str] = [
    "Health Insurance and Treatment Assistance",
    "Maternal and Pregnancy Benefits",
    "Child Health and Nutrition",
    "Disability Assistance",
    "Senior Citizen Welfare",
    "Financial and Social Security Assistance",
    "Transportation and Emergency Access Assistance",
    "Other Government Health and Welfare Programmes",
]


@dataclass
class SchemeEvaluationResult:
    scheme: GovernmentScheme
    eligibility_status: SchemeEligibilityStatus
    reasons: List[str] = field(default_factory=list)
    satisfied_conditions: List[str] = field(default_factory=list)
    missing_information: List[str] = field(default_factory=list)
    verification_required: List[str] = field(default_factory=list)
    unmet_mandatory_conditions: List[str] = field(default_factory=list)
    required_documents: List[str] = field(default_factory=list)
    is_stale: bool = False
    stale_warning: Optional[str] = None
    advisory_note: str = (
        "Advisory only. MediBridge does not determine official eligibility or submit government applications; confirm with the relevant authority."
    )


def evaluate_scheme_for_patient(
    *,
    scheme: GovernmentScheme,
    patient: Patient,
    profile: Optional[PatientEligibilityProfile],
    referral: Optional[Referral] = None,
    assignment: Optional[AshaAssignment] = None,
    existing_application: Optional[SchemeApplication] = None,
    today: Optional[date] = None,
) -> SchemeEvaluationResult:
    """Deterministic, explainable, non-inferential scheme eligibility evaluation."""
    ref_date = today or date.today()
    rules: dict[str, Any] = scheme.eligibility_rules or {}

    satisfied: List[str] = []
    missing: List[str] = []
    verification_req: List[str] = []
    unmet: List[str] = []
    reasons: List[str] = []

    is_stale = bool(scheme.next_review_date and scheme.next_review_date < ref_date)
    stale_warning = (
        f"Scheme catalogue entry review date ({scheme.next_review_date.isoformat()}) has passed and requires manual verification."
        if is_stale and scheme.next_review_date
        else None
    )

    # 1. Location / State / District check (mandatory)
    scope = (scheme.state_scope or "").strip()
    p_state = (patient.state or "").strip()
    if scope:
        if not p_state:
            missing.append("Patient state is not recorded.")
        elif scope.lower() == "all india" or scope.lower() == p_state.lower():
            satisfied.append(f"Patient state ({p_state}) falls under {scope} coverage.")
            reasons.append(f"Location matches {scope} coverage.")
        else:
            unmet.append(
                f"Scheme applies to {scope}, whereas patient state is recorded as {p_state}."
            )

    if scheme.applicable_districts:
        p_dist = (patient.district or "").strip().lower()
        allowed_dists = [d.strip().lower() for d in scheme.applicable_districts]
        if not p_dist:
            missing.append("Patient district is not recorded.")
        elif p_dist in allowed_dists:
            satisfied.append(f"Patient district ({patient.district}) is covered.")
        else:
            unmet.append(
                f"Scheme is restricted to specific districts ({', '.join(scheme.applicable_districts)})."
            )

    # 2. Age check (mandatory if min_age or max_age specified)
    min_age = rules.get("min_age")
    max_age = rules.get("max_age")
    if min_age is not None or max_age is not None:
        if patient.age_years is None:
            missing.append("Patient age is not recorded.")
        else:
            age_ok = True
            if min_age is not None and patient.age_years < int(min_age):
                age_ok = False
            if max_age is not None and patient.age_years > int(max_age):
                age_ok = False
            if age_ok:
                satisfied.append(
                    f"Recorded patient age ({patient.age_years} yrs) meets age criteria."
                )
                reasons.append("Patient age is within scheme limits.")
            else:
                unmet.append(
                    f"Recorded patient age ({patient.age_years} yrs) is outside eligible age range"
                    + (f" ({min_age or 0}–{max_age or '+'} yrs)" if True else "")
                    + "."
                )

    # 3. Gender check (only when explicitly required by scheme rules)
    req_gender = rules.get("gender")
    if req_gender:
        p_gender = patient.gender.value if patient.gender else None
        if not p_gender:
            missing.append("Patient gender is not recorded.")
        elif p_gender.lower() == str(req_gender).lower():
            satisfied.append(f"Recorded gender ({p_gender}) matches scheme requirement.")
        else:
            unmet.append(f"Scheme is designated for {req_gender} beneficiaries.")

    # 4. Explicit consented beneficiary attributes (NEVER inferred)
    consented_profile = profile if (profile and profile.consent_confirmed) else None

    if rules.get("requires_pregnancy"):
        if consented_profile is None or consented_profile.is_pregnant_or_lactating is None:
            missing.append(
                "Pregnancy/lactation status is not recorded with patient consent."
            )
        elif consented_profile.is_pregnant_or_lactating is True:
            satisfied.append("Patient explicitly recorded as pregnant/lactating.")
            reasons.append("Maternal beneficiary status recorded.")
            if consented_profile.pregnancy_registered:
                satisfied.append("Pregnancy registration (MCP card) recorded.")
            else:
                verification_req.append("Verify MCP card / pregnancy registration.")
        else:
            unmet.append("Patient is not recorded as pregnant or lactating.")

    if rules.get("requires_disability"):
        if consented_profile is None or consented_profile.has_disability is None:
            missing.append("Disability status is not recorded with patient consent.")
        elif consented_profile.has_disability is True:
            satisfied.append("Disability status recorded with patient consent.")
            reasons.append("Disability support criteria recorded.")
            if consented_profile.disability_certificate_available:
                verification_req.append(
                    "Verify official disability certificate percentage with authority."
                )
            else:
                missing.append("Disability certificate availability not confirmed.")
        else:
            unmet.append("Patient is not recorded under disability category.")

    if rules.get("requires_tb_notification"):
        if consented_profile is None or consented_profile.is_tb_notified is None:
            missing.append(
                "TB Ni-kshay notification status is not recorded with consent."
            )
        elif consented_profile.is_tb_notified is True:
            satisfied.append("Patient recorded as TB-notified.")
            reasons.append("Ni-kshay TB nutritional support may apply.")
            verification_req.append("Confirm active Ni-kshay portal registration.")
        else:
            unmet.append("Patient is not recorded as TB-notified.")

    if rules.get("requires_bpl_or_ration"):
        if consented_profile is None or (
            consented_profile.is_bpl is None and consented_profile.has_ration_card is None
        ):
            missing.append(
                "BPL / Ration card status is not recorded (self-reported or verified)."
            )
        elif consented_profile.is_bpl is False and consented_profile.has_ration_card is False:
            unmet.append("Patient recorded as neither BPL nor ration-card holder.")
        else:
            if consented_profile.bpl_verified:
                satisfied.append("BPL / Ration card status marked verified.")
                reasons.append("Verified BPL/ration-card criteria recorded.")
            else:
                satisfied.append("Self-reported BPL / Ration card availability recorded.")
                verification_req.append(
                    "Self-reported BPL/Ration card requires official authority verification."
                )

    # 5. Optional context: referral / ASHA assistance alignment
    if referral is not None and rules.get("healthcare_referral_relevant"):
        satisfied.append("Active specialist hospital referral exists.")
        if not reasons:
            reasons.append("Relevant to active hospital referral coordination.")
    if assignment is not None and any(
        "transport" in c.lower() for c in (assignment.assistance_categories or [])
    ) and scheme.category == "Transportation and Emergency Access Assistance":
        satisfied.append("Hospital requested transportation coordination.")
        reasons.append("Matches hospital-requested transport assistance.")

    # Always require official verification for government authority rules
    if not verification_req and not unmet:
        verification_req.append(
            f"Final eligibility must be confirmed by {scheme.authority or scheme.official_source_name}."
        )

    # Determine final status (OFFICIALLY_VERIFIED only when an approved application exists)
    if existing_application is not None and existing_application.status in {
        SchemeApplicationStatus.APPROVED,
        SchemeApplicationStatus.APPLICATION_APPROVED,
    }:
        final_status = SchemeEligibilityStatus.OFFICIALLY_VERIFIED
        if "Officially approved/verified by authority." not in satisfied:
            satisfied.append("Existing assistance case recorded as officially approved.")
    elif unmet:
        final_status = SchemeEligibilityStatus.NOT_MATCHED
    elif missing:
        final_status = SchemeEligibilityStatus.NEEDS_INFORMATION
    else:
        final_status = SchemeEligibilityStatus.POTENTIALLY_ELIGIBLE

    if not reasons:
        if final_status == SchemeEligibilityStatus.NOT_MATCHED:
            reasons.append("One or more mandatory scheme conditions were not met.")
        elif final_status == SchemeEligibilityStatus.NEEDS_INFORMATION:
            reasons.append("Additional patient/beneficiary information is needed to assess applicability.")
        else:
            reasons.append("Recorded patient criteria align with general scheme guidelines.")

    return SchemeEvaluationResult(
        scheme=scheme,
        eligibility_status=final_status,
        reasons=reasons,
        satisfied_conditions=satisfied,
        missing_information=missing,
        verification_required=verification_req,
        unmet_mandatory_conditions=unmet,
        required_documents=scheme.required_documents or [],
        is_stale=is_stale,
        stale_warning=stale_warning,
    )


def evaluate_schemes_for_patient(
    *,
    schemes: List[GovernmentScheme],
    patient: Patient,
    profile: Optional[PatientEligibilityProfile],
    referral: Optional[Referral] = None,
    assignment: Optional[AshaAssignment] = None,
    applications_by_scheme: Optional[dict[Any, SchemeApplication]] = None,
    today: Optional[date] = None,
) -> List[SchemeEvaluationResult]:
    apps = applications_by_scheme or {}
    results = [
        evaluate_scheme_for_patient(
            scheme=s,
            patient=patient,
            profile=profile,
            referral=referral,
            assignment=assignment,
            existing_application=apps.get(s.id),
            today=today,
        )
        for s in schemes
    ]
    order = {
        SchemeEligibilityStatus.OFFICIALLY_VERIFIED: 0,
        SchemeEligibilityStatus.POTENTIALLY_ELIGIBLE: 1,
        SchemeEligibilityStatus.NEEDS_INFORMATION: 2,
        SchemeEligibilityStatus.NOT_MATCHED: 3,
    }
    results.sort(
        key=lambda r: (
            order.get(r.eligibility_status, 9),
            -len(r.satisfied_conditions),
            r.scheme.name.lower(),
        )
    )
    return results
