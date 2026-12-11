import sqlite3

conn = sqlite3.connect("transactions.db")

print("=== Tables ===")
for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
    print(" -", row[0])

print("\n=== Transaction Summary ===")
for row in conn.execute("SELECT * FROM v_transaction_summary ORDER BY transaction_date DESC"):
    print(row)

print("\n=== Site Balances ===")
for row in conn.execute("SELECT * FROM v_site_account_balance ORDER BY site_code, account_code"):
    print(row)

print("\n=== Trial Balance ===")
for row in conn.execute(
    "SELECT a.type AS account_type, "
    "SUM(tl.debit_amount_base) AS total_debit, "
    "SUM(tl.credit_amount_base) AS total_credit "
    "FROM transaction_lines tl "
    "JOIN transactions t ON tl.transaction_id = t.id "
    "JOIN accounts a ON tl.account_id = a.id "
    "WHERE t.status = 'posted' "
    "GROUP BY a.type"
):
    print(row)

conn.close()
