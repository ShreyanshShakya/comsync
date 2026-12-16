"""Services package exports."""

from backend.services.inventory import (
    Product,
    InventoryResult,
    find_product_by_name,
    find_product_by_id,
    get_all_products,
    add_inventory,
    check_inventory,
    get_low_stock_products,
    validate_sale_quantity,
)

from backend.services.transactions import (
    Transaction,
    SaleResult,
    record_sale,
    get_recent_transactions,
    get_transactions_by_product,
    get_transactions_by_type,
)

from backend.services.analytics import (
    ProductSales,
    DailySummary,
    get_daily_summary,
    get_sales_by_date_range,
)

from backend.services.reminders import (
    PurchaseReminder,
    ReminderResult,
    create_purchase_reminder,
    get_pending_reminders,
    get_all_reminders,
    update_reminder_status,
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