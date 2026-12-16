import json
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.auth import User, require_roles
from app.api.invoices import (
    InvoiceDetail,
    UtcDatetime,
    build_detail,
    get_or_404,
    get_session,
)
from app.db.invoice_repo import (
    append_audit_event,
    attach_extraction,
    get_audit_trail,
    load_previous_invoices,
    record_evaluation,
    set_status,
)
from app.db.reference_repo import load_reference_from_db
from app.db.rule_parameter_repo import (
    add_parameter_version,
    get_current_parameters,
    list_parameter_versions,
)
from app.domain.engine import BASE_CURRENCY, evaluate
from app.services.intake import EVALUATION_LOCK
from app.domain.models import ExtractedInvoice, HumanDecision, HumanAction, RuleParameters

router = APIRouter(tags=["analyst review"])
settings_router = APIRouter(prefix="/settings", tags=["rule parameters"])


class ParameterVersionOut(BaseModel):
    price_tolerance: Decimal
    analyst_approval_limit: Decimal
    changed_by: str | None = None
    changed_at: UtcDatetime | None = None


def parameter_version_out(row) -> ParameterVersionOut:
    return ParameterVersionOut(
        price_tolerance=row.price_tolerance,
        analyst_approval_limit=row.analyst_approval_limit,
        changed_by=row.actor,
        changed_at=row.created_at,
    )


@settings_router.get("/rules", response_model=ParameterVersionOut)
def read_rule_parameters(
    session: Session = Depends(get_session),
    user: User = Depends(require_roles("manager")),
):
    versions = list_parameter_versions(session)
    if versions:
        return parameter_version_out(versions[0])
    return ParameterVersionOut(**get_current_parameters(session).model_dump())


@settings_router.get("/rules/history", response_model=list[ParameterVersionOut])
def read_rule_parameter_history(
    session: Session = Depends(get_session),
    user: User = Depends(require_roles("manager")),
):
    return [parameter_version_out(row) for row in list_parameter_versions(session)]


@settings_router.put("/rules", response_model=ParameterVersionOut)
def change_rule_parameters(
    parameters: RuleParameters,
    session: Session = Depends(get_session),
    user: User = Depends(require_roles("manager")),
):
    previous = get_current_parameters(session)
    row = add_parameter_version(session, parameters, user.actor)
    append_audit_event(
        session,
        None,
        "rule_parameters_changed",
        user.actor,
        {"from": previous.model_dump(mode="json"), "to": parameters.model_dump(mode="json")},
    )
    session.commit()
    return parameter_version_out(row)


def has_human_decision(session: Session, invoice_id: int) -> bool:
    return last_human_decision(session, invoice_id) is not None


def last_human_decision(session: Session, invoice_id: int) -> dict | None:
    """Details of the most recent human decision, or None if no person has decided yet."""
    for event in reversed(get_audit_trail(session, invoice_id)):
        if event.event_type == "human_decision":
            return {**json.loads(event.details_json or "{}"), "actor": event.actor, "at": str(event.created_at)}
    return None


# Status each human action leads to
ACTION_STATUS = {
    HumanAction.APPROVE: "approved",
    HumanAction.REJECT: "rejected",
    HumanAction.REQUEST_CREDIT_NOTE: "credit_note_requested",
}
# Decisions that close the case; changing them needs a manager.
# A credit-note request is not final: the analyst decides again when the credit note arrives.
FINAL_STATUSES = {"approved", "rejected"}


def extraction_versions(session: Session, row) -> list[ExtractedInvoice]:
    """Every version of the extracted data: the current one, plus the before and after of
    each correction recorded in the audit trail."""
    versions = []
    if row.extracted_json:
        versions.append(ExtractedInvoice.model_validate_json(row.extracted_json))
    for event in get_audit_trail(session, row.id):
        if event.event_type == "extraction_corrected" and event.details_json:
            details = json.loads(event.details_json)
            for key in ("previous", "corrected"):
                if details.get(key):
                    versions.append(ExtractedInvoice.model_validate(details[key]))
    return versions


def escalation_reasons(session: Session, row, limit: Decimal) -> list[str]:
    """Why an analyst approval must go to a manager; empty when the analyst may approve.
    Every version of the data counts, so a correction cannot lower the total or change the
    currency to move an invoice out of the manager's authority."""
    versions = extraction_versions(session, row)
    reasons = []
    totals = [v.total_amount for v in versions if v.total_amount is not None]
    if totals and max(totals) > limit:
        reasons.append(f"Highest total seen {max(totals)} exceeds the analyst limit {limit} {BASE_CURRENCY}.")
    currencies = {(v.currency or "").strip().upper() for v in versions}
    if currencies - {BASE_CURRENCY}:
        shown = ", ".join(sorted(c or "unreadable" for c in currencies - {BASE_CURRENCY}))
        reasons.append(
            f"Currency {shown} is not {BASE_CURRENCY}: the limit cannot be checked without an exchange rate."
        )
    return reasons


def current_pending_request(session: Session, invoice_id: int) -> dict | None:
    events = get_audit_trail(session, invoice_id)
    for event in reversed(events):
        if event.event_type == "manager_approval_requested":
            return json.loads(event.details_json or "{}")
    return None


def ensure_can_re_evaluate(session: Session, row, verb: str) -> None:
    """Corrections and re-evaluations only before a person has decided: both
    re-run the rules and would silently replace an approval, a rejection or a pending request."""
    if row.extracted_json is None or row.document_type == "not_invoice":
        raise HTTPException(status_code=409, detail=f"This record has no invoice data to {verb}")
    if row.status == "pending_manager_approval":
        raise HTTPException(
            status_code=409,
            detail=f"This invoice is waiting for a manager decision and cannot be {verb}d",
        )
    if has_human_decision(session, row.id):
        raise HTTPException(
            status_code=409,
            detail=f"This invoice already has a final human decision and cannot be {verb}d",
        )


def run_rules_again(session: Session, row, invoice: ExtractedInvoice, trigger: str, actor: str):
    """Evaluate with the current parameters and append a new evaluation."""
    parameters = get_current_parameters(session)
    with EVALUATION_LOCK:
        result = evaluate(
            invoice,
            load_reference_from_db(session),
            load_previous_invoices(session, exclude_invoice_id=row.id),
            parameters,
        )
        record_evaluation(session, row, result, parameters)
        append_audit_event(
            session,
            row.id,
            "re_evaluated",
            "system",
            {
                "trigger": trigger,
                "requested_by": actor,
                "outcome": result.outcome.value,
                "reason_codes": [reason.code for reason in result.reasons],
                "parameters": parameters.model_dump(mode="json"),
            },
        )
        session.commit()


@router.post("/invoices/{invoice_id}/re-evaluate", response_model=InvoiceDetail)
def re_evaluate(
    invoice_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(require_roles("analyst", "manager")),
):
    """Run the rules again on unchanged data, for example after the manager changed a
    parameter or another invoice was approved."""
    row = get_or_404(session, invoice_id)
    ensure_can_re_evaluate(session, row, "re-evaluate")
    run_rules_again(session, row, ExtractedInvoice.model_validate_json(row.extracted_json), "manual", user.actor)
    return build_detail(session, row, user)


@router.put("/invoices/{invoice_id}/extracted", response_model=InvoiceDetail)
def correct_extraction(
    invoice_id: int,
    corrected: ExtractedInvoice,
    session: Session = Depends(get_session),
    user: User = Depends(require_roles("analyst", "manager")),
):
    row = get_or_404(session, invoice_id)
    ensure_can_re_evaluate(session, row, "correct")

    previous_json = row.extracted_json
    attach_extraction(session, row, row.document_type, corrected)
    append_audit_event(
        session,
        row.id,
        "extraction_corrected",
        user.actor,
        {
            "previous": ExtractedInvoice.model_validate_json(previous_json).model_dump(mode="json"),
            "corrected": corrected.model_dump(mode="json"),
        },
    )
    run_rules_again(session, row, corrected, "correction", user.actor)
    return build_detail(session, row, user)


@router.post("/invoices/{invoice_id}/decision", response_model=InvoiceDetail)
def decide_invoice(
    invoice_id: int,
    decision: HumanDecision,
    session: Session = Depends(get_session),
    user: User = Depends(require_roles("analyst", "manager")),
):
    row = get_or_404(session, invoice_id)
    if row.extracted_json is None:
        raise HTTPException(status_code=409, detail="This record has no invoice data to decide")
    if row.status == "pending_manager_approval" and user.role != "manager":
        raise HTTPException(status_code=403, detail="Only a manager can resolve this approval request")

    invoice = ExtractedInvoice.model_validate_json(row.extracted_json)
    parameters = get_current_parameters(session)
    pending_request = current_pending_request(session, row.id) if row.status == "pending_manager_approval" else None

    # A manager sends an escalated request back to the analyst queue.
    # It is not a final decision, so the invoice can be corrected and decided again.
    if decision.action == HumanAction.RETURN_TO_REVIEW:
        if user.role != "manager":
            raise HTTPException(status_code=403, detail="Only a manager can return a request to review")
        if row.status != "pending_manager_approval":
            raise HTTPException(status_code=409, detail="Only an escalated request can be returned to review")
        set_status(session, row, "held_for_review")
        append_audit_event(
            session,
            row.id,
            "manager_request_returned",
            user.actor,
            {
                "from_status": "pending_manager_approval",
                "to_status": "held_for_review",
                "comment": decision.comment,
                "manager_request": pending_request,
            },
        )
        session.commit()
        return build_detail(session, row, user)

    # A decision a person already made: repeating it changes nothing, and
    # reversing a final one (approved <-> rejected) is a manager's call.
    previous_decision = last_human_decision(session, row.id)
    if previous_decision is not None and previous_decision.get("to_status") == ACTION_STATUS[decision.action] == row.status:
        raise HTTPException(
            status_code=409,
            detail=f"This invoice is already {row.status.replace('_', ' ')} by {previous_decision['actor']}",
        )
    changes_final_decision = previous_decision is not None and row.status in FINAL_STATUSES
    if changes_final_decision and user.role != "manager":
        raise HTTPException(
            status_code=403,
            detail="This invoice already has a final decision; only a manager can change it",
        )

    # Only approvals need the manager above the limit: a rejection or a credit-note request
    # releases no money.
    escalate_because = (
        escalation_reasons(session, row, parameters.analyst_approval_limit)
        if user.role == "analyst" and decision.action == HumanAction.APPROVE
        else []
    )
    if escalate_because:
        original_status = row.status
        set_status(session, row, "pending_manager_approval")
        append_audit_event(
            session,
            row.id,
            "manager_approval_requested",
            user.actor,
            {
                "requested_action": decision.action.value,
                "comment": decision.comment,
                "from_status": original_status,
                "invoice_total": str(invoice.total_amount),
                "escalation_reasons": escalate_because,
                "analyst_approval_limit": str(parameters.analyst_approval_limit),
            },
        )
        session.commit()
        return build_detail(session, row, user)

    # Checking the available quantity and recording the approval happen under the same lock
    # as automatic evaluations, so two approvals cannot use the same goods.
    with EVALUATION_LOCK:
        if decision.action == HumanAction.APPROVE:
            if invoice.total_amount is None:
                raise HTTPException(status_code=409, detail="Cannot approve an invoice without a readable total")
            available_result = evaluate(
                invoice,
                load_reference_from_db(session),
                load_previous_invoices(session, exclude_invoice_id=row.id),
                parameters,
            )
            quantity_issue = next(
                (reason for reason in available_result.reasons if reason.code == "QUANTITY_EXCEEDS_AVAILABLE"),
                None,
            )
            if quantity_issue is not None:
                append_audit_event(
                    session,
                    row.id,
                    "approval_blocked",
                    user.actor,
                    {"reason": quantity_issue.model_dump(), "comment": decision.comment},
                )
                session.commit()
                raise HTTPException(status_code=409, detail=quantity_issue.message)
            new_status = "approved"
        elif decision.action == HumanAction.REJECT:
            new_status = "rejected"
        else:
            new_status = "credit_note_requested"

        old_status = row.status
        set_status(session, row, new_status)
        details = {
            "action": decision.action.value,
            "from_status": old_status,
            "to_status": new_status,
            "comment": decision.comment,
        }
        if pending_request is not None:
            details["manager_request"] = pending_request
        if changes_final_decision:
            details["changes_decision"] = {
                key: previous_decision.get(key) for key in ("action", "to_status", "comment", "actor", "at")
            }
        append_audit_event(session, row.id, "human_decision", user.actor, details)
        session.commit()
        return build_detail(session, row, user)


router.include_router(settings_router)
