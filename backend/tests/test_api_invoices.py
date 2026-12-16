from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.invoices import get_extractor, get_session
from app.db.reference_repo import save_reference_data
from app.domain.models import ExtractedInvoice
from app.domain.reference import load_reference_data
from app.extraction.extractor import ExtractionError, ExtractionResult
from app.main import app


class FakeModel:
    """Stands in for the extractor: returns what the test sets, or raises."""

    def __init__(self):
        self.result: ExtractionResult | None = None
        self.error: Exception | None = None

    def __call__(self, path):
        if self.error:
            raise self.error
        return self.result


def clean_invoice(**overrides) -> ExtractedInvoice:
    data = dict(
        supplier_tax_id="FR83904173625",
        invoice_number="NB-F-5511",
        invoice_date="2026-04-01",
        currency="EUR",
        po_references=["PUR-4123"],
        total_amount="1900.80",
        lines=[
            {"description": "Till software, per terminal and month", "quantity": "36", "unit_price": "29.00"},
            {"description": "Online ordering module, per shop and month", "quantity": "12", "unit_price": "45.00"},
        ],
    )
    data.update(overrides)
    return ExtractedInvoice(**data)


@pytest.fixture
def model():
    fake = FakeModel()
    fake.result = ExtractionResult(is_invoice=True, document_type="invoice", invoice=clean_invoice())
    return fake


@pytest.fixture
def client(model, tmp_path, monkeypatch, db_engine):
    with Session(db_engine) as s:
        save_reference_data(s, load_reference_data())

    def override_session():
        with Session(db_engine) as s:
            yield s

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_extractor] = lambda: model
    monkeypatch.setattr("app.api.invoices.UPLOAD_DIR", tmp_path)
    monkeypatch.setenv("INTAKE_PASSWORD", "test-intake")
    monkeypatch.setenv("ANALYST_PASSWORD", "test-analyst")
    monkeypatch.setenv("MANAGER_PASSWORD", "test-manager")
    test_client = TestClient(app)
    test_client.auth = ("intake", "test-intake")
    yield test_client
    app.dependency_overrides.clear()


def upload(client, name="a.pdf", content=b"%PDF-fake", auth=None):
    options = {"auth": auth} if auth is not None else {}
    return client.post(
        "/invoices",
        files={"file": (name, content, "application/octet-stream")},
        **options,
    )


def test_upload_clean_invoice_is_auto_pay(client):
    response = upload(client)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "auto_pay"
    assert body["reasons"] == []
    assert body["extracted"] is None
    analyst_detail = client.get(f"/invoices/{body['id']}", auth=("analyst", "test-analyst")).json()
    assert analyst_detail["extracted"]["total_amount"] == "1900.80"


def test_get_and_list(client):
    created = upload(client).json()
    assert client.get(f"/invoices/{created['id']}").json()["invoice_number"] == "NB-F-5511"
    analyst = ("analyst", "test-analyst")
    assert len(client.get("/invoices", auth=analyst).json()) == 1
    assert len(client.get("/invoices", params={"status": "auto_pay"}, auth=analyst).json()) == 1
    assert client.get("/invoices", params={"status": "held_for_review"}, auth=analyst).json() == []


def test_audit_trail_endpoint(client):
    created = upload(client).json()
    events = client.get(f"/invoices/{created['id']}/audit", auth=("analyst", "test-analyst")).json()
    assert [e["event_type"] for e in events] == ["uploaded", "extracted", "evaluated"]
    assert events[0]["actor"] == "intake@local"


def test_second_copy_is_rejected_with_reason(client):
    upload(client)
    second = upload(client, name="b.pdf").json()
    assert second["status"] == "rejected"
    assert [r["code"] for r in second["reasons"]] == ["DUPLICATE_INVOICE"]


def test_quotation_is_stopped_at_intake(client, model):
    model.result = ExtractionResult(is_invoice=False, document_type="quotation", invoice=None)
    body = upload(client, name="quote.pdf").json()
    assert body["status"] == "not_invoice"
    assert body["reasons"] == []


def test_extraction_failure_returns_the_record(client, model):
    model.error = ExtractionError("Model call failed (500)")
    response = upload(client)
    assert response.status_code == 201
    assert response.json()["status"] == "extraction_failed"


def test_unsupported_file_type(client):
    assert upload(client, name="notes.txt", content=b"hello").status_code == 415


def test_empty_file(client):
    assert upload(client, content=b"").status_code == 400


def test_unknown_invoice_is_404(client):
    assert client.get("/invoices/999").status_code == 404
    assert client.get("/invoices/999/audit", auth=("analyst", "test-analyst")).status_code == 404


def test_roles_are_enforced_on_the_server(client):
    assert client.get("/invoices", auth=("intake", "test-intake")).status_code == 200
    assert client.get("/settings/rules", auth=("analyst", "test-analyst")).status_code == 403
    from fastapi.testclient import TestClient

    assert TestClient(app).get("/auth/me").status_code == 401
    assert client.get("/").status_code == 200


def test_intake_can_only_view_its_own_invoices(client, monkeypatch):
    monkeypatch.setenv("APP_USERS", "otto:intake:otto-pass")
    own_invoice = upload(client).json()
    other_invoice = upload(client, name="otto.pdf", auth=("otto", "otto-pass")).json()
    assert other_invoice["id"] != own_invoice["id"]

    all_invoices = client.get("/invoices", auth=("analyst", "test-analyst")).json()
    own_list = client.get("/invoices").json()
    assert len(all_invoices) == 2
    assert [invoice["id"] for invoice in own_list] == [own_invoice["id"]]
    assert client.get(f"/invoices/{own_invoice['id']}").status_code == 200
    assert client.get(f"/invoices/{other_invoice['id']}").status_code == 403


def test_manager_sees_default_parameters_before_any_edit(client):
    response = client.get("/settings/rules", auth=("manager", "test-manager"))
    assert response.status_code == 200
    assert response.json()["price_tolerance"] == "0.03"
    assert response.json()["analyst_approval_limit"] == "4000"


def test_analyst_decision_requires_comment_and_is_audited(client):
    invoice = upload(client).json()
    analyst = ("analyst", "test-analyst")
    path = f"/invoices/{invoice['id']}/decision"
    assert client.post(path, json={"action": "approve", "comment": "  "}, auth=analyst).status_code == 422

    response = client.post(
        path,
        json={"action": "approve", "comment": "Verified against the delivery note."},
        auth=analyst,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    events = client.get(f"/invoices/{invoice['id']}/audit", auth=analyst).json()
    assert events[-1]["event_type"] == "human_decision"
    assert events[-1]["actor"] == "analyst@local"
    assert events[-1]["details"]["comment"] == "Verified against the delivery note."


def test_high_value_analyst_approval_is_escalated_to_manager(client, model):
    model.result.invoice = clean_invoice().model_copy(update={"total_amount": Decimal("6000")})
    invoice = upload(client).json()
    path = f"/invoices/{invoice['id']}/decision"
    analyst_response = client.post(
        path,
        json={"action": "approve", "comment": "Looks correct."},
        auth=("analyst", "test-analyst"),
    )
    assert analyst_response.status_code == 200
    assert analyst_response.json()["status"] == "pending_manager_approval"
    assert analyst_response.json()["pending_action"] == "approve"
    assert client.post(
        path,
        json={"action": "approve", "comment": "Trying again."},
        auth=("analyst", "test-analyst"),
    ).status_code == 403

    manager_response = client.post(
        path,
        json={"action": "approve", "comment": "Approved within policy."},
        auth=("manager", "test-manager"),
    )
    assert manager_response.status_code == 200
    assert manager_response.json()["status"] == "approved"
    events = client.get(f"/invoices/{invoice['id']}/audit", auth=("manager", "test-manager")).json()
    assert events[-1]["details"]["manager_request"]["requested_action"] == "approve"


@pytest.mark.parametrize(
    ("action", "expected_status"),
    [("reject", "rejected"), ("request_credit_note", "credit_note_requested")],
)
def test_analyst_can_reject_or_request_credit_note(client, action, expected_status):
    invoice = upload(client).json()
    response = client.post(
        f"/invoices/{invoice['id']}/decision",
        json={"action": action, "comment": "Please review this with the supplier."},
        auth=("analyst", "test-analyst"),
    )
    assert response.status_code == 200
    assert response.json()["status"] == expected_status


def test_manager_can_change_parameters_and_history_is_kept(client, model):
    manager = ("manager", "test-manager")
    changed = client.put(
        "/settings/rules",
        json={"price_tolerance": "0.05", "analyst_approval_limit": "7000"},
        auth=manager,
    )
    assert changed.status_code == 200
    assert changed.json()["changed_by"] == "manager@local"
    history = client.get("/settings/rules/history", auth=manager).json()
    assert len(history) == 1
    assert history[0]["price_tolerance"] == "0.05"
    assert history[0]["analyst_approval_limit"] == "7000"


def test_updated_tolerance_applies_to_new_evaluations(client, model):
    client.put(
        "/settings/rules",
        json={"price_tolerance": "0.05", "analyst_approval_limit": "4000"},
        auth=("manager", "test-manager"),
    )
    model.result.invoice = clean_invoice(
        invoice_number="NB-F-5514",
        lines=[
            {"description": "Till software, per terminal and month", "quantity": "36", "unit_price": "29.00"},
            {"description": "Online ordering module, per shop and month", "quantity": "12", "unit_price": "46.50"},
        ],
    )
    assert upload(client).json()["status"] == "auto_pay"


def test_analyst_can_approve_at_the_limit(client, model):
    model.result.invoice = clean_invoice(total_amount="4000")
    invoice = upload(client).json()
    response = client.post(
        f"/invoices/{invoice['id']}/decision",
        json={"action": "approve", "comment": "Exactly at the analyst limit."},
        auth=("analyst", "test-analyst"),
    )
    assert response.json()["status"] == "approved"


def test_correction_creates_a_new_evaluation(client):
    uploaded = upload(client).json()
    analyst = ("analyst", "test-analyst")
    corrected = clean_invoice(
        lines=[
            {"description": "Till software, per terminal and month", "quantity": "36", "unit_price": "29.00"},
            {"description": "Online ordering module, per shop and month", "quantity": "12", "unit_price": "46.50"},
        ]
    )
    response = client.put(
        f"/invoices/{uploaded['id']}/extracted",
        json=corrected.model_dump(mode="json"),
        auth=analyst,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "held_for_review"
    events = client.get(f"/invoices/{uploaded['id']}/audit", auth=analyst).json()
    assert [event["event_type"] for event in events][-2:] == ["extraction_corrected", "re_evaluated"]


def test_manager_cannot_approve_received_quantity_twice(client, model):
    first = upload(client).json()
    model.result.invoice = clean_invoice(
        invoice_number="NB-F-5512",
        invoice_date="2026-04-02",
    )
    second = upload(client, name="second.pdf").json()
    assert first["status"] == "auto_pay"
    assert second["status"] == "held_for_review"
    response = client.post(
        f"/invoices/{second['id']}/decision",
        json={"action": "approve", "comment": "Please pay this invoice."},
        auth=("manager", "test-manager"),
    )
    assert response.status_code == 409
    assert "only 0 available" in response.json()["detail"]

# --- Corrections and the approval limit ---

def test_analyst_cannot_lower_the_total_to_avoid_the_manager(client, model):
    analyst = ("analyst", "test-analyst")
    model.result.invoice = clean_invoice(total_amount="8219.14")
    invoice = upload(client).json()
    client.put(
        f"/invoices/{invoice['id']}/extracted",
        json=clean_invoice(total_amount="3999.00").model_dump(mode="json"),
        auth=analyst,
    )
    response = client.post(
        f"/invoices/{invoice['id']}/decision",
        json={"action": "approve", "comment": "Total corrected."},
        auth=analyst,
    )
    assert response.json()["status"] == "pending_manager_approval"
    events = client.get(f"/invoices/{invoice['id']}/audit", auth=analyst).json()
    assert "8219.14" in events[-1]["details"]["escalation_reasons"][0]


def test_correction_after_a_human_decision_is_blocked(client):
    analyst = ("analyst", "test-analyst")
    invoice = upload(client).json()
    client.post(
        f"/invoices/{invoice['id']}/decision",
        json={"action": "reject", "comment": "Wrong supplier contact."},
        auth=analyst,
    )
    response = client.put(
        f"/invoices/{invoice['id']}/extracted",
        json=clean_invoice().model_dump(mode="json"),
        auth=("manager", "test-manager"),
    )
    assert response.status_code == 409
    assert client.get(f"/invoices/{invoice['id']}", auth=analyst).json()["status"] == "rejected"


def test_correction_while_waiting_for_the_manager_is_blocked(client, model):
    analyst = ("analyst", "test-analyst")
    model.result.invoice = clean_invoice(total_amount="6000")
    invoice = upload(client).json()
    client.post(
        f"/invoices/{invoice['id']}/decision",
        json={"action": "approve", "comment": "Looks correct."},
        auth=analyst,
    )
    response = client.put(
        f"/invoices/{invoice['id']}/extracted",
        json=clean_invoice(total_amount="6000").model_dump(mode="json"),
        auth=analyst,
    )
    assert response.status_code == 409
    detail = client.get(f"/invoices/{invoice['id']}", auth=analyst).json()
    assert detail["status"] == "pending_manager_approval"


def test_automatic_outcome_can_still_be_corrected(client, model):
    # A misread PO number gives an automatic rejection; nobody has decided yet
    model.result.invoice = clean_invoice(po_references=["PUR-4132"])
    invoice = upload(client).json()
    assert invoice["status"] == "rejected"
    response = client.put(
        f"/invoices/{invoice['id']}/extracted",
        json=clean_invoice().model_dump(mode="json"),
        auth=("analyst", "test-analyst"),
    )
    assert response.status_code == 200
    assert response.json()["status"] == "auto_pay"


# --- Approval limit scope, currency and the manager's answer ---

def escalate(client, invoice_id):
    return client.post(
        f"/invoices/{invoice_id}/decision",
        json={"action": "approve", "comment": "Checked with the requester."},
        auth=("analyst", "test-analyst"),
    )


def test_auto_pay_above_the_limit_needs_no_manager(client, model):
    model.result.invoice = clean_invoice(total_amount="6000")
    assert upload(client).json()["status"] == "auto_pay"


@pytest.mark.parametrize(
    ("action", "expected_status"),
    [("reject", "rejected"), ("request_credit_note", "credit_note_requested")],
)
def test_analyst_can_reject_above_the_limit_without_the_manager(client, model, action, expected_status):
    model.result.invoice = clean_invoice(total_amount="6000")
    invoice = upload(client).json()
    response = client.post(
        f"/invoices/{invoice['id']}/decision",
        json={"action": action, "comment": "Not ours to pay."},
        auth=("analyst", "test-analyst"),
    )
    assert response.json()["status"] == expected_status


def test_foreign_currency_approval_is_escalated_even_below_the_limit(client, model):
    model.result.invoice = clean_invoice(currency="USD")
    invoice = upload(client).json()
    assert invoice["status"] == "held_for_review"
    response = escalate(client, invoice["id"])
    assert response.json()["status"] == "pending_manager_approval"
    events = client.get(f"/invoices/{invoice['id']}/audit", auth=("analyst", "test-analyst")).json()
    assert "USD" in events[-1]["details"]["escalation_reasons"][0]


def test_correcting_the_currency_does_not_avoid_the_manager(client, model):
    analyst = ("analyst", "test-analyst")
    model.result.invoice = clean_invoice(currency="USD")
    invoice = upload(client).json()
    client.put(f"/invoices/{invoice['id']}/extracted", json=clean_invoice().model_dump(mode="json"), auth=analyst)
    assert escalate(client, invoice["id"]).json()["status"] == "pending_manager_approval"


def test_manager_can_reject_an_escalated_request(client, model):
    model.result.invoice = clean_invoice(total_amount="6000")
    invoice = upload(client).json()
    escalate(client, invoice["id"])
    response = client.post(
        f"/invoices/{invoice['id']}/decision",
        json={"action": "reject", "comment": "Supplier must reissue."},
        auth=("manager", "test-manager"),
    )
    assert response.json()["status"] == "rejected"


def test_manager_can_return_an_escalated_request_to_review(client, model):
    analyst, manager = ("analyst", "test-analyst"), ("manager", "test-manager")
    model.result.invoice = clean_invoice(total_amount="6000")
    invoice = upload(client).json()
    escalate(client, invoice["id"])
    path = f"/invoices/{invoice['id']}/decision"
    body = {"action": "return_to_review", "comment": "Check the second delivery note first."}

    assert client.post(path, json=body, auth=analyst).status_code == 403
    response = client.post(path, json=body, auth=manager)
    assert response.json()["status"] == "held_for_review"
    events = client.get(f"/invoices/{invoice['id']}/audit", auth=manager).json()
    assert events[-1]["event_type"] == "manager_request_returned"
    assert events[-1]["details"]["manager_request"]["requested_action"] == "approve"
    # Not a final decision: the analyst can still correct the data
    corrected = clean_invoice(total_amount="6000").model_dump(mode="json")
    assert client.put(f"/invoices/{invoice['id']}/extracted", json=corrected, auth=analyst).status_code == 200


def test_return_to_review_only_applies_to_escalated_requests(client):
    invoice = upload(client).json()
    response = client.post(
        f"/invoices/{invoice['id']}/decision",
        json={"action": "return_to_review", "comment": "Nothing to return."},
        auth=("manager", "test-manager"),
    )
    assert response.status_code == 409


# --- Documents, plain-language status, users, re-evaluation ---

def test_content_must_match_the_extension(client):
    response = upload(client, name="invoice.pdf", content=b"\x89PNG\r\n\x1a\nfake")
    assert response.status_code == 415
    assert "not a PDF" in response.json()["detail"]


def test_original_document_is_stored_and_can_be_opened(client):
    invoice = upload(client, content=b"%PDF-original").json()
    assert invoice["has_document"] is True
    own = client.get(f"/invoices/{invoice['id']}/document")
    assert own.status_code == 200
    assert own.content == b"%PDF-original"
    assert own.headers["content-type"] == "application/pdf"
    assert client.get(f"/invoices/{invoice['id']}/document", auth=("analyst", "test-analyst")).status_code == 200


def test_intake_cannot_open_another_users_document(client, monkeypatch):
    monkeypatch.setenv("APP_USERS", "otto:intake:otto-pass")
    invoice = upload(client).json()
    assert client.get(f"/invoices/{invoice['id']}/document", auth=("otto", "otto-pass")).status_code == 403


def test_model_output_is_available_to_staff_only(client):
    invoice = upload(client).json()
    assert client.get(f"/invoices/{invoice['id']}/extraction-runs").status_code == 403
    runs = client.get(f"/invoices/{invoice['id']}/extraction-runs", auth=("analyst", "test-analyst")).json()
    assert len(runs) == 1 and runs[0]["error"] is None


def test_intake_sees_plain_language_status_and_reasons(client):
    upload(client)
    second = upload(client, name="b.pdf").json()
    assert second["status_text"] == "Rejected: this invoice will not be paid."
    assert second["explanation"] == ["This invoice was already received. It will not be paid twice."]


def test_intake_sees_the_comment_of_a_human_decision(client):
    invoice = upload(client).json()
    client.post(
        f"/invoices/{invoice['id']}/decision",
        json={"action": "reject", "comment": "The supplier billed the wrong cost centre."},
        auth=("analyst", "test-analyst"),
    )
    detail = client.get(f"/invoices/{invoice['id']}").json()
    assert detail["decision"]["action"] == "reject"
    assert detail["decision"]["comment"] == "The supplier billed the wrong cost centre."
    assert detail["decision"]["decided_by"] == "analyst@local"


def test_named_users_identify_the_person_in_the_audit_trail(client, monkeypatch):
    monkeypatch.setenv("APP_USERS", "ana:analyst:ana-pass, carla:manager:carla:pass")
    invoice = upload(client).json()
    client.post(
        f"/invoices/{invoice['id']}/decision",
        json={"action": "approve", "comment": "Checked."},
        auth=("ana", "ana-pass"),
    )
    events = client.get(f"/invoices/{invoice['id']}/audit", auth=("carla", "carla:pass")).json()
    assert events[-1]["actor"] == "ana@local"
    assert client.get("/auth/me", auth=("carla", "carla:pass")).json()["role"] == "manager"


def test_invalid_user_entries_are_ignored(client, monkeypatch):
    monkeypatch.setenv("APP_USERS", "eve:admin:x,broken-entry,Bad Name:analyst:x")
    assert client.get("/auth/me", auth=("eve", "x")).status_code == 401
    assert client.get("/auth/me", auth=("analyst", "test-analyst")).status_code == 200


def test_wrong_password_and_unknown_user_are_refused(client):
    assert client.get("/auth/me", auth=("analyst", "wrong")).status_code == 401
    assert client.get("/auth/me", auth=("nobody", "test-analyst")).status_code == 401


def test_re_evaluation_applies_a_new_tolerance(client, model):
    model.result.invoice = clean_invoice(lines=[
        {"description": "Till software, per terminal and month", "quantity": "36", "unit_price": "29.00"},
        {"description": "Online ordering module, per shop and month", "quantity": "12", "unit_price": "46.50"},
    ])
    invoice = upload(client).json()
    assert invoice["status"] == "held_for_review"
    client.put(
        "/settings/rules",
        json={"price_tolerance": "0.05", "analyst_approval_limit": "4000"},
        auth=("manager", "test-manager"),
    )
    response = client.post(f"/invoices/{invoice['id']}/re-evaluate", auth=("analyst", "test-analyst"))
    assert response.json()["status"] == "auto_pay"
    events = client.get(f"/invoices/{invoice['id']}/audit", auth=("analyst", "test-analyst")).json()
    assert events[-1]["details"]["trigger"] == "manual"
    assert events[-1]["details"]["parameters"]["price_tolerance"] == "0.05"


def test_re_evaluation_after_a_human_decision_is_refused(client):
    invoice = upload(client).json()
    client.post(
        f"/invoices/{invoice['id']}/decision",
        json={"action": "approve", "comment": "Paid."},
        auth=("analyst", "test-analyst"),
    )
    assert client.post(f"/invoices/{invoice['id']}/re-evaluate", auth=("analyst", "test-analyst")).status_code == 409


def test_intake_cannot_re_evaluate(client):
    invoice = upload(client).json()
    assert client.post(f"/invoices/{invoice['id']}/re-evaluate").status_code == 403


# --- Changing a decision ---

def decide(client, invoice_id, action, auth, comment="Reviewed."):
    return client.post(f"/invoices/{invoice_id}/decision", json={"action": action, "comment": comment}, auth=auth)


ANALYST = ("analyst", "test-analyst")
MANAGER = ("manager", "test-manager")


def test_analyst_cannot_reverse_a_final_decision(client):
    invoice = upload(client).json()
    assert decide(client, invoice["id"], "approve", ANALYST).json()["status"] == "approved"
    response = decide(client, invoice["id"], "reject", ANALYST)
    assert response.status_code == 403
    assert "only a manager" in response.json()["detail"]
    assert client.get(f"/invoices/{invoice['id']}", auth=ANALYST).json()["status"] == "approved"


def test_manager_can_reverse_a_final_decision_and_it_is_audited(client):
    invoice = upload(client).json()
    decide(client, invoice["id"], "approve", ANALYST, "Matches the delivery.")
    response = decide(client, invoice["id"], "reject", MANAGER, "Supplier billed us twice for this order.")
    assert response.json()["status"] == "rejected"
    event = client.get(f"/invoices/{invoice['id']}/audit", auth=MANAGER).json()[-1]
    assert event["details"]["changes_decision"]["to_status"] == "approved"
    assert event["details"]["changes_decision"]["actor"] == "analyst@local"
    assert event["details"]["changes_decision"]["comment"] == "Matches the delivery."


def test_repeating_the_same_decision_is_refused(client):
    invoice = upload(client).json()
    decide(client, invoice["id"], "reject", ANALYST)
    response = decide(client, invoice["id"], "reject", MANAGER)
    assert response.status_code == 409
    assert "already rejected" in response.json()["detail"]


def test_an_automatic_outcome_can_be_confirmed(client):
    upload(client)
    duplicate = upload(client, name="b.pdf").json()
    assert duplicate["status"] == "rejected"
    # Confirming an automatic rejection is a decision in its own right
    assert decide(client, duplicate["id"], "reject", ANALYST, "Confirmed duplicate.").status_code == 200


def test_after_a_credit_note_request_the_analyst_decides_again(client):
    invoice = upload(client).json()
    decide(client, invoice["id"], "request_credit_note", ANALYST)
    response = decide(client, invoice["id"], "approve", ANALYST, "Credit note received.")
    assert response.json()["status"] == "approved"


def test_reversing_to_approved_still_checks_the_received_quantity(client, model):
    first = upload(client).json()
    decide(client, first["id"], "reject", ANALYST)
    model.result.invoice = clean_invoice(invoice_number="NB-F-5513", invoice_date="2026-04-02")
    second = upload(client, name="second.pdf").json()
    assert second["status"] == "auto_pay"   # the rejected first one does not use the quantity
    response = decide(client, first["id"], "approve", MANAGER, "Rejected by mistake.")
    assert response.status_code == 409
    assert "only 0 available" in response.json()["detail"]


# --- Segregation of duties ---

@pytest.mark.parametrize("auth", [("analyst", "test-analyst"), ("manager", "test-manager")])
def test_only_intake_can_upload(client, auth):
    assert upload(client, auth=auth).status_code == 403
