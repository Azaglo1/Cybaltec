"""Database router for the transaction ledger models."""

LEDGER_MODELS = {
    "LedgerSite",
    "LedgerAccount",
    "LedgerCurrency",
    "LedgerUser",
    "LedgerTransaction",
    "LedgerTransactionLine",
    "LedgerTransactionApproval",
    "LedgerPaymentWebhook",
    "LedgerPaymentGateway",
}


class LedgerRouter:
    """Route ledger models to the ledger database."""

    def db_for_read(self, model, **hints):
        if model.__name__ in LEDGER_MODELS:
            return "ledger"
        return None

    def db_for_write(self, model, **hints):
        if model.__name__ in LEDGER_MODELS:
            return "ledger"
        return None

    def allow_relation(self, obj1, obj2, **hints):
        if obj1.__class__.__name__ in LEDGER_MODELS or obj2.__class__.__name__ in LEDGER_MODELS:
            return True
        return None

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if model_name in LEDGER_MODELS:
            return db == "ledger"
        elif db == "ledger":
            return False
        return None