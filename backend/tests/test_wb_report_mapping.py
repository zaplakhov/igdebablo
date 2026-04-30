from decimal import Decimal

import pytest

from app.services.metrics_service import MetricsService
from app.services.wb_client import WildberriesClient
from app.utils.wb_parser import normalize_sales_data


class ReportRow:
    def __init__(
        self,
        *,
        price: Decimal,
        quantity: int,
        commission: Decimal,
        for_pay_amount: Decimal,
        operation_type: str,
        acquiring_fee: Decimal = Decimal("0"),
    ) -> None:
        self.price = price
        self.quantity = quantity
        self.commission = commission
        self.for_pay_amount = for_pay_amount
        self.operation_type = operation_type
        self.payment_reason = "Продажа" if operation_type == "sale" else "Возврат"
        self.document_type = self.payment_reason
        self.cost_price = Decimal("0")
        self.logistics = Decimal("0")
        self.delivery_rub = Decimal("0")
        self.storage_fee = Decimal("0")
        self.penalty = Decimal("0")
        self.acquiring_fee = acquiring_fee
        self.advertising = Decimal("0")
        self.cashback_commission_change = Decimal("0")
        self.nm_id = "1001"


class OrderRow:
    def __init__(self, *, price_with_disc: Decimal, finished_price: Decimal, is_cancel: bool) -> None:
        self.price_with_disc = price_with_disc
        self.finished_price = finished_price
        self.is_cancel = is_cancel


def test_normalize_sales_data_preserves_ppvz_for_pay() -> None:
    normalized = normalize_sales_data(
        {
            "nmId": "1001",
            "supplierArticle": "SKU-1",
            "date": "2026-04-10",
            "priceWithDisc": 1000,
            "quantity": 2,
            "commissionAmount": 500,
            "ppvz_for_pay": 1500,
            "doc_type_name": "Продажа",
            "supplier_oper_name": "Продажа",
        }
    )

    assert normalized["for_pay_amount"] == Decimal("1500")


def test_dashboard_commission_uses_marketplace_withholding_from_wb_for_pay() -> None:
    sales = [
        ReportRow(
            price=Decimal("1000"),
            quantity=2,
            commission=Decimal("400"),
            for_pay_amount=Decimal("1370"),
            acquiring_fee=Decimal("40"),
            operation_type="sale",
        ),
        ReportRow(
            price=Decimal("1000"),
            quantity=1,
            commission=Decimal("200"),
            for_pay_amount=Decimal("685"),
            acquiring_fee=Decimal("20"),
            operation_type="return",
        ),
    ]

    result = MetricsService.calculate_all_kpis(sales_data=sales)

    assert result["sales"] == Decimal("2000")
    assert result["returns"] == Decimal("1000")
    assert result["revenue"] == Decimal("1000")
    assert result["expenses_breakdown"]["commission"] == Decimal("295")
    assert result["expenses_breakdown"]["acquiring"] == Decimal("20")


def test_dashboard_ordered_uses_wb_finished_price_and_return_quantity() -> None:
    orders = [
        OrderRow(price_with_disc=Decimal("1200"), finished_price=Decimal("1000"), is_cancel=False),
        OrderRow(price_with_disc=Decimal("600"), finished_price=Decimal("500"), is_cancel=True),
    ]
    sales = [
        ReportRow(
            price=Decimal("1000"),
            quantity=1,
            commission=Decimal("250"),
            for_pay_amount=Decimal("750"),
            operation_type="return",
        ),
    ]

    result = MetricsService.calculate_all_kpis(sales_data=sales, orders_data=orders)

    assert result["ordered"] == Decimal("2500")
    assert result["ordered_quantity"] == 3


@pytest.mark.asyncio
async def test_report_detail_mapping_keeps_unit_price_and_for_pay(monkeypatch) -> None:
    client = WildberriesClient("test-token")

    async def fake_report(date_from: str, date_to: str, limit: int, rrdid: int):
        return [
            {
                "nm_id": 1001,
                "sa_name": "SKU-1",
                "rr_dt": "2026-04-10",
                "quantity": 2,
                "retail_price_withdisc_rub": 1000,
                "retail_amount": 1800,
                "ppvz_for_pay": 1370,
                "ppvz_sales_commission": 400,
                "acquiring_fee": 40,
                "delivery_rub": 40,
                "cashback_commission_change": -20,
                "doc_type_name": "Продажа",
                "supplier_oper_name": "Продажа",
                "rrd_id": 777,
            }
        ]

    monkeypatch.setattr(client, "get_report_detail_by_period", fake_report)

    try:
        rows = await client.get_sales_from_report("2026-04-01", "2026-04-30")
    finally:
        await client.session.aclose()
        await client.adv_session.aclose()

    assert rows[0]["priceWithDisc"] == 1000
    assert rows[0]["forPay"] == 1370
    assert rows[0]["commissionAmount"] == 590
    assert rows[0]["cashbackCommissionChange"] == -20
