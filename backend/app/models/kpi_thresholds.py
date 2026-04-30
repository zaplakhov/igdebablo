"""
Пользовательские пороги KPI для дашборда.
"""
from sqlalchemy import Column, Integer, Numeric, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class KPIThresholds(Base):
    __tablename__ = "kpi_thresholds"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    margin_warn = Column(Numeric(6, 2), nullable=False, default=20)
    margin_critical = Column(Numeric(6, 2), nullable=False, default=10)

    drr_warn = Column(Numeric(6, 2), nullable=False, default=30)
    drr_critical = Column(Numeric(6, 2), nullable=False, default=40)

    returns_warn = Column(Numeric(6, 2), nullable=False, default=8)
    returns_critical = Column(Numeric(6, 2), nullable=False, default=12)

    logistics_warn = Column(Numeric(6, 2), nullable=False, default=20)
    logistics_critical = Column(Numeric(6, 2), nullable=False, default=28)

    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("user_id", name="uq_kpi_thresholds_user_id"),
    )

    user = relationship("User")
