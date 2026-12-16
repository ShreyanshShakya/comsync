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
    # Inventory
    "Product",
    "InventoryResult",
    "find_product_by_name",
    "find_product_by_id",
    "get_all_products",
    "add_inventory",
    "check_inventory",
    "get_low_stock_products",
    "validate_sale_quantity",
    # Transactions
    "Transaction",
    "SaleResult",
    "record_sale",
    "get_recent_transactions",
    "get_transactions_by_product",
    "get_transactions_by_type",
    # Analytics
    "ProductSales",
    "DailySummary",
    "get_daily_summary",
    "get_sales_by_date_range",
    # Reminders
    "PurchaseReminder",
    "ReminderResult",
    "create_purchase_reminder",
    "get_pending_reminders",
    "get_all_reminders",
    "update_reminder_status",
]