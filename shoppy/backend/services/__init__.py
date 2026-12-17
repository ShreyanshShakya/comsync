"""Services package exports."""

from backend.services.analytics import (
    DailySummary,
    ProductSales,
    get_daily_summary,
    get_sales_by_date_range,
)
from backend.services.inventory import (
    InventoryResult,
    Product,
    add_inventory,
    check_inventory,
    find_product_by_id,
    find_product_by_name,
    get_all_products,
    get_low_stock_products,
    validate_sale_quantity,
)
from backend.services.reminders import (
    PurchaseReminder,
    ReminderResult,
    create_purchase_reminder,
    get_all_reminders,
    get_pending_reminders,
    update_reminder_status,
)
from backend.services.transactions import (
    SaleResult,
    Transaction,
    get_recent_transactions,
    get_transactions_by_product,
    get_transactions_by_type,
    record_sale,
)

__all__ = [
    "DailySummary",
    "InventoryResult",
    "Product",
    "ProductSales",
    "PurchaseReminder",
    "ReminderResult",
    "SaleResult",
    "Transaction",
    "add_inventory",
    "check_inventory",
    "create_purchase_reminder",
    "find_product_by_id",
    "find_product_by_name",
    "get_all_products",
    "get_all_reminders",
    "get_daily_summary",
    "get_low_stock_products",
    "get_pending_reminders",
    "get_recent_transactions",
    "get_sales_by_date_range",
    "get_transactions_by_product",
    "get_transactions_by_type",
    "record_sale",
    "update_reminder_status",
    "validate_sale_quantity",
]
