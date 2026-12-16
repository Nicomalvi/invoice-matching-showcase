from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.tables import RuleParametersRow
from app.domain.models import RuleParameters


def get_current_parameters(session: Session) -> RuleParameters:
    row = session.scalars(
        select(RuleParametersRow).order_by(RuleParametersRow.id.desc())
    ).first()
    if row is None:
        return RuleParameters()
    return RuleParameters(
        price_tolerance=row.price_tolerance,
        analyst_approval_limit=row.analyst_approval_limit,
    )


def list_parameter_versions(session: Session) -> list[RuleParametersRow]:
    return list(
        session.scalars(select(RuleParametersRow).order_by(RuleParametersRow.id.desc()))
    )


def add_parameter_version(
    session: Session,
    parameters: RuleParameters,
    actor: str,
) -> RuleParametersRow:
    row = RuleParametersRow(
        price_tolerance=parameters.price_tolerance,
        analyst_approval_limit=parameters.analyst_approval_limit,
        actor=actor,
    )
    session.add(row)
    session.flush()
    return row
