"""
excel_manager.py
Handles reading, updating, and exporting Excel workbooks with zero corruption
of existing formulas, styles, staff salary data, and manual expense entries.
"""
import os
import shutil
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from datetime import datetime
from database import get_db, BASE_DIR, RUNTIME_DIR, IS_VERCEL

TEMPLATE_ACCOUNTS_EXCEL_PATH = os.path.join(BASE_DIR, "INDIAN RESTAURANT.xlsx")
ACCOUNTS_EXCEL_PATH = os.path.join(RUNTIME_DIR, "INDIAN RESTAURANT.xlsx")
BACKUP_DIR = os.path.join(RUNTIME_DIR, "backups")
EXPORT_DIR = os.path.join(RUNTIME_DIR, "exports")

def ensure_backup_dir():
    os.makedirs(BACKUP_DIR, exist_ok=True)

def backup_file(filepath):
    """Creates a timestamped backup copy of a file before modifying it."""
    if not os.path.exists(filepath):
        return None
    ensure_backup_dir()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = os.path.basename(filepath)
    backup_name = f"{os.path.splitext(base_name)[0]}_{timestamp}.xlsx"
    backup_path = os.path.join(BACKUP_DIR, backup_name)
    shutil.copy2(filepath, backup_path)
    return backup_path

def create_monthly_sheet_template(wb, sheet_name, start_date_str, days=31):
    """
    Creates a new monthly sheet following the exact original layout and formulas
    if an order falls on a month not yet in the workbook.
    """
    from datetime import date, timedelta
    ws = wb.create_sheet(title=sheet_name)
    
    # Title
    ws["B1"] = f"COST REPORT MONTH OF {sheet_name}"
    ws["B1"].font = Font(bold=True, size=12)
    ws["L1"] = f"SALARY DETAILS MONTH OF {sheet_name}"
    ws["L1"].font = Font(bold=True, size=12)

    cost_headers = ["DATE", "SALE PRICE", "COST PRICE", "GROCERY", "COST %", "STAFF ADVANCE", "ASSET EXP", "GAS"]
    for idx, h in enumerate(cost_headers, start=2):
        cell = ws.cell(row=2, column=idx, value=h)
        cell.font = Font(bold=True)
        cell.fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")

    staff_names = ["GENDU", "BABULI", "ALOK", "RAHUL", "SOMYA", "AMMA", "KAMABALI"]
    sal_headers = ["DATE"] + staff_names
    for idx, h in enumerate(sal_headers, start=12):
        cell = ws.cell(row=2, column=idx, value=h)
        cell.font = Font(bold=True)
        cell.fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")

    start_d = date.fromisoformat(start_date_str)
    curr = start_d
    r = 3
    for _ in range(days):
        d_str = curr.isoformat()
        ws.cell(row=r, column=2, value=d_str)
        ws.cell(row=r, column=12, value=d_str)
        ws.cell(row=r, column=6, value=f'=IF(C{r}>0, D{r}/C{r}*100, 0)')
        curr += timedelta(days=1)
        r += 1

    total_row = r
    ws.cell(row=total_row, column=2, value="TOTAL").font = Font(bold=True)
    ws.cell(row=total_row, column=3, value=f"=SUM(C3:C{total_row-1})").font = Font(bold=True)
    ws.cell(row=total_row, column=4, value=f"=SUM(D3:D{total_row-1})").font = Font(bold=True)
    ws.cell(row=total_row, column=5, value=f"=SUM(E3:E{total_row-1})").font = Font(bold=True)
    ws.cell(row=total_row, column=6, value=f"=IF(C{total_row}>0, D{total_row}/C{total_row}*100, 0)").font = Font(bold=True)
    ws.cell(row=total_row, column=7, value=f"=SUM(G3:G{total_row-1})").font = Font(bold=True)
    ws.cell(row=total_row, column=8, value=f"=SUM(H3:H{total_row-1})").font = Font(bold=True)
    ws.cell(row=total_row, column=9, value=f"=SUM(I3:I{total_row-1})").font = Font(bold=True)

    r += 2
    ws.cell(row=r, column=2, value="TOTAL COST").font = Font(bold=True)
    ws.cell(row=r, column=4, value=f"=D{total_row}+E{total_row}")
    r += 1
    ws.cell(row=r, column=2, value="TOTAL GAS COST").font = Font(bold=True)
    ws.cell(row=r, column=4, value=f"=I{total_row}")
    r += 1
    ws.cell(row=r, column=2, value="WITH GAS %").font = Font(bold=True)
    ws.cell(row=r, column=4, value=f"=IF(C{total_row}>0, (D{total_row}+E{total_row}+I{total_row})/C{total_row}*100, 0)")
    r += 1
    ws.cell(row=r, column=2, value="WITHOUT GAS %").font = Font(bold=True)
    ws.cell(row=r, column=4, value=f"=IF(C{total_row}>0, (D{total_row}+E{total_row})/C{total_row}*100, 0)")
    r += 1
    ws.cell(row=r, column=2, value="RENT").font = Font(bold=True)
    ws.cell(row=r, column=4, value=30000)
    r += 1
    ws.cell(row=r, column=2, value="TOTAL PROFIT").font = Font(bold=True)
    ws.cell(row=r, column=4, value=f"=C{total_row}-(D{total_row}+E{total_row}+I{total_row}+D{r-1})")

    return ws

def sync_orders_to_excel(excel_path=None):
    """
    Safely synchronizes daily sales and food costs from SQLite to the existing
    INDIAN RESTAURANT.xlsx workbook, and appends/updates the ORDER_DETAILS sheet.
    """
    if excel_path is None:
        excel_path = ACCOUNTS_EXCEL_PATH
    if not os.path.exists(excel_path):
        if IS_VERCEL and excel_path == ACCOUNTS_EXCEL_PATH and os.path.exists(TEMPLATE_ACCOUNTS_EXCEL_PATH):
            os.makedirs(os.path.dirname(excel_path), exist_ok=True)
            shutil.copy2(TEMPLATE_ACCOUNTS_EXCEL_PATH, excel_path)
        else:
            from setup_initial_excel import create_accounts_workbook
            create_accounts_workbook()

    # Safety backup before any write operation
    backup_file(excel_path)

    wb = openpyxl.load_workbook(excel_path)

    conn = get_db()
    cursor = conn.cursor()

    # 1. Fetch daily totals for completed orders
    cursor.execute("""
        SELECT order_date, 
               COALESCE(SUM(total_sale), 0) as total_sale, 
               COALESCE(SUM(total_cost), 0) as total_cost 
        FROM orders 
        WHERE status = 'COMPLETED' 
        GROUP BY order_date
    """)
    daily_orders = {row["order_date"]: {"sale": row["total_sale"], "cost": row["total_cost"]} for row in cursor.fetchall()}

    # 2. Fetch recorded expenses if any
    cursor.execute("""
        SELECT date, category, SUM(amount) as total_amount
        FROM expenses
        GROUP BY date, category
    """)
    daily_expenses = {}
    for row in cursor.fetchall():
        d = row["date"]
        cat = row["category"]
        amt = row["total_amount"]
        if d not in daily_expenses:
            daily_expenses[d] = {}
        daily_expenses[d][cat] = amt

    # 3. Locate each date across existing monthly sheets
    # Build a lookup map of date -> (sheet_name, row_number)
    date_to_cell = {}
    for sheet_name in wb.sheetnames:
        if sheet_name == "ORDER_DETAILS":
            continue
        ws = wb[sheet_name]
        for row in range(3, min(ws.max_row + 1, 40)):
            cell_val = ws.cell(row=row, column=2).value
            if cell_val:
                d_str = str(cell_val).strip()
                # Handle possible datetime objects
                if hasattr(cell_val, 'strftime'):
                    d_str = cell_val.strftime('%Y-%m-%d')
                if len(d_str) >= 10:
                    d_key = d_str[:10]
                    date_to_cell[d_key] = (sheet_name, row)

    updated_dates = []

    # Update daily sales and costs
    for d_str, totals in daily_orders.items():
        if d_str in date_to_cell:
            s_name, row_idx = date_to_cell[d_str]
            ws = wb[s_name]
            # Write SALE PRICE (Col 3) and COST PRICE (Col 4)
            ws.cell(row=row_idx, column=3, value=round(totals["sale"], 2))
            ws.cell(row=row_idx, column=4, value=round(totals["cost"], 2))
            
            # COST % (Col 6) formula or calculation
            ws.cell(row=row_idx, column=6, value=f'=IF(C{row_idx}>0, D{row_idx}/C{row_idx}*100, 0)')

            # Update expenses only if recorded through app
            if d_str in daily_expenses:
                exp = daily_expenses[d_str]
                if 'GROCERY' in exp:
                    ws.cell(row=row_idx, column=5, value=round(exp['GROCERY'], 2))
                if 'STAFF ADVANCE' in exp:
                    ws.cell(row=row_idx, column=7, value=round(exp['STAFF ADVANCE'], 2))
                if 'ASSET EXP' in exp:
                    ws.cell(row=row_idx, column=8, value=round(exp['ASSET EXP'], 2))
                if 'GAS' in exp:
                    ws.cell(row=row_idx, column=9, value=round(exp['GAS'], 2))

            updated_dates.append(d_str)
        else:
            # Date is outside existing monthly sheets: create a new sheet for that month
            try:
                dt = datetime.strptime(d_str, "%Y-%m-%d")
                new_sheet_name = dt.strftime("%B-%Y").upper()
                if new_sheet_name not in wb.sheetnames:
                    create_monthly_sheet_template(wb, new_sheet_name, f"{dt.year}-{dt.month:02d}-01")
                    # Re-index
                    ws = wb[new_sheet_name]
                    for r in range(3, min(ws.max_row + 1, 40)):
                        cv = str(ws.cell(row=r, column=2).value or '')[:10]
                        if cv:
                            date_to_cell[cv] = (new_sheet_name, r)
                    
                    if d_str in date_to_cell:
                        s_name, row_idx = date_to_cell[d_str]
                        ws = wb[s_name]
                        ws.cell(row=row_idx, column=3, value=round(totals["sale"], 2))
                        ws.cell(row=row_idx, column=4, value=round(totals["cost"], 2))
                        ws.cell(row=row_idx, column=6, value=f'=IF(C{row_idx}>0, D{row_idx}/C{row_idx}*100, 0)')
                        updated_dates.append(d_str)
            except Exception as e:
                print(f"Notice: could not auto-create sheet for date {d_str}: {e}")

    # 4. Populate / Refresh the ORDER_DETAILS sheet
    if "ORDER_DETAILS" in wb.sheetnames:
        wb.remove(wb["ORDER_DETAILS"])

    ws_orders = wb.create_sheet(title="ORDER_DETAILS")
    
    headers = [
        "Order No", "Date", "Time", "Food Item", "Category", 
        "Quantity", "Selling Price (Rs)", "Cost Price (Rs)", 
        "Line Total (Rs)", "Line Cost (Rs)", "Gross Profit (Rs)", 
        "Payment Method", "Status", "Created By"
    ]
    
    header_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    
    for col_idx, h in enumerate(headers, start=1):
        cell = ws_orders.cell(row=1, column=col_idx, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    cursor.execute("""
        SELECT o.order_number, o.order_date, o.order_time,
               oi.item_name, oi.category_name, oi.quantity,
               oi.unit_sale_price, oi.unit_cost_price,
               oi.line_sale_total, oi.line_cost_total,
               (oi.line_sale_total - oi.line_cost_total) as line_profit,
               o.payment_method, o.status,
               o.created_by_username, o.created_by_phone
        FROM orders o
        JOIN order_items oi ON o.id = oi.order_id
        ORDER BY o.order_date DESC, o.order_time DESC, oi.id ASC
    """)
    order_rows = cursor.fetchall()

    thin_border = Border(
        left=Side(style='thin', color='D9D9D9'),
        right=Side(style='thin', color='D9D9D9'),
        top=Side(style='thin', color='D9D9D9'),
        bottom=Side(style='thin', color='D9D9D9')
    )

    for row_idx, r in enumerate(order_rows, start=2):
        creator_label = "-"
        if r["created_by_username"] and r["created_by_phone"]:
            creator_label = f"{r['created_by_username']} ({r['created_by_phone']})"
        elif r["created_by_username"] or r["created_by_phone"]:
            creator_label = r["created_by_username"] or r["created_by_phone"]
        data = [
            r["order_number"], r["order_date"], r["order_time"],
            r["item_name"], r["category_name"], r["quantity"],
            r["unit_sale_price"], r["unit_cost_price"],
            r["line_sale_total"], r["line_cost_total"], r["line_profit"],
            r["payment_method"], r["status"], creator_label
        ]
        for col_idx, val in enumerate(data, start=1):
            cell = ws_orders.cell(row=row_idx, column=col_idx, value=val)
            cell.border = thin_border
            if col_idx in [6]:
                cell.alignment = Alignment(horizontal="center")
            elif col_idx in [7, 8, 9, 10, 11]:
                cell.alignment = Alignment(horizontal="right")
                cell.number_format = '#,##0.00'
            elif col_idx in [12, 13, 14]:
                cell.alignment = Alignment(horizontal="center")

    # Auto-adjust column widths
    for col in ws_orders.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val_str = str(cell.value or '')
            if len(val_str) > max_len:
                max_len = len(val_str)
        ws_orders.column_dimensions[col_letter].width = max(max_len + 3, 12)

    wb.save(excel_path)
    conn.close()
    return {
        "success": True,
        "updated_dates": updated_dates,
        "total_order_lines_exported": len(order_rows),
        "filepath": excel_path
    }

def generate_downloadable_export(date_from=None, date_to=None):
    """
    Generates a standalone export workbook containing Daily, Category, 
    Payment Method, and Item-wise breakdown reports.
    """
    wb = openpyxl.Workbook()
    wb.remove(wb.active) # remove default

    conn = get_db()
    cursor = conn.cursor()

    # Sheet 1: Daily Summary
    ws_daily = wb.create_sheet(title="Daily Sales & Cost")
    d_headers = ["Date", "Orders Count", "Total Sales (Rs)", "Total Food Cost (Rs)", "Gross Profit (Rs)", "Food Cost %", "Cash Sales", "UPI Sales", "Credit Sales", "Other Sales"]
    ws_daily.append(d_headers)
    for col_num in range(1, len(d_headers) + 1):
        cell = ws_daily.cell(row=1, column=col_num)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
        cell.alignment = Alignment(horizontal="center")

    query = """
        SELECT order_date,
               COUNT(id) as orders_count,
               COALESCE(SUM(total_sale), 0) as total_sale,
               COALESCE(SUM(total_cost), 0) as total_cost,
               COALESCE(SUM(gross_profit), 0) as gross_profit,
               COALESCE(SUM(CASE WHEN payment_method='Cash' THEN total_sale ELSE 0 END), 0) as cash_sale,
               COALESCE(SUM(CASE WHEN payment_method='UPI' THEN total_sale ELSE 0 END), 0) as upi_sale,
               COALESCE(SUM(CASE WHEN payment_method='Credit' THEN total_sale ELSE 0 END), 0) as credit_sale,
               COALESCE(SUM(CASE WHEN payment_method='Other' THEN total_sale ELSE 0 END), 0) as other_sale
        FROM orders
        WHERE status = 'COMPLETED'
    """
    params = []
    if date_from:
        query += " AND order_date >= ?"
        params.append(date_from)
    if date_to:
        query += " AND order_date <= ?"
        params.append(date_to)
    query += " GROUP BY order_date ORDER BY order_date DESC"

    cursor.execute(query, params)
    for r in cursor.fetchall():
        sale = r["total_sale"]
        cost = r["total_cost"]
        cost_pct = (cost / sale * 100) if sale > 0 else 0
        ws_daily.append([
            r["order_date"], r["orders_count"], round(sale, 2), round(cost, 2),
            round(r["gross_profit"], 2), round(cost_pct, 2),
            round(r["cash_sale"], 2), round(r["upi_sale"], 2),
            round(r["credit_sale"], 2), round(r["other_sale"], 2)
        ])

    for col in ws_daily.columns:
        col_letter = get_column_letter(col[0].column)
        ws_daily.column_dimensions[col_letter].width = 16

    # Sheet 2: Item-wise Sales
    ws_items = wb.create_sheet(title="Item-wise Sales")
    i_headers = ["Item Name", "Category", "Quantity Sold", "Total Revenue (Rs)", "Total Food Cost (Rs)", "Gross Profit (Rs)"]
    ws_items.append(i_headers)
    for col_num in range(1, len(i_headers) + 1):
        cell = ws_items.cell(row=1, column=col_num)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="203764", end_color="203764", fill_type="solid")
        cell.alignment = Alignment(horizontal="center")

    item_query = """
        SELECT oi.item_name, oi.category_name,
               SUM(oi.quantity) as total_qty,
               SUM(oi.line_sale_total) as total_revenue,
               SUM(oi.line_cost_total) as total_cost,
               SUM(oi.line_sale_total - oi.line_cost_total) as gross_profit
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.id
        WHERE o.status = 'COMPLETED'
    """
    item_params = []
    if date_from:
        item_query += " AND o.order_date >= ?"
        item_params.append(date_from)
    if date_to:
        item_query += " AND o.order_date <= ?"
        item_params.append(date_to)
    item_query += " GROUP BY oi.item_name, oi.category_name ORDER BY total_qty DESC"

    cursor.execute(item_query, item_params)
    for r in cursor.fetchall():
        ws_items.append([
            r["item_name"], r["category_name"], r["total_qty"],
            round(r["total_revenue"], 2), round(r["total_cost"], 2),
            round(r["gross_profit"], 2)
        ])

    for col in ws_items.columns:
        col_letter = get_column_letter(col[0].column)
        ws_items.column_dimensions[col_letter].width = 18

    # Sheet 3: Full Detailed Orders
    ws_orders = wb.create_sheet(title="Detailed Orders")
    o_headers = ["Order No", "Date", "Time", "Item Name", "Category", "Quantity", "Selling Price", "Cost Price", "Line Total", "Line Cost", "Gross Profit", "Payment Method", "Created By"]
    ws_orders.append(o_headers)
    for col_num in range(1, len(o_headers) + 1):
        cell = ws_orders.cell(row=1, column=col_num)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="305496", end_color="305496", fill_type="solid")
        cell.alignment = Alignment(horizontal="center")

    full_order_query = """
        SELECT o.order_number, o.order_date, o.order_time,
               oi.item_name, oi.category_name, oi.quantity,
               oi.unit_sale_price, oi.unit_cost_price,
               oi.line_sale_total, oi.line_cost_total,
               (oi.line_sale_total - oi.line_cost_total) as line_profit,
               o.payment_method,
               o.created_by_username, o.created_by_phone
        FROM orders o
        JOIN order_items oi ON o.id = oi.order_id
        WHERE o.status = 'COMPLETED'
    """
    full_params = []
    if date_from:
        full_order_query += " AND o.order_date >= ?"
        full_params.append(date_from)
    if date_to:
        full_order_query += " AND o.order_date <= ?"
        full_params.append(date_to)
    full_order_query += " ORDER BY o.order_date DESC, o.order_time DESC"

    cursor.execute(full_order_query, full_params)
    for r in cursor.fetchall():
        creator_label = "-"
        if r["created_by_username"] and r["created_by_phone"]:
            creator_label = f"{r['created_by_username']} ({r['created_by_phone']})"
        elif r["created_by_username"] or r["created_by_phone"]:
            creator_label = r["created_by_username"] or r["created_by_phone"]
        ws_orders.append([
            r["order_number"], r["order_date"], r["order_time"],
            r["item_name"], r["category_name"], r["quantity"],
            round(r["unit_sale_price"], 2), round(r["unit_cost_price"], 2),
            round(r["line_sale_total"], 2), round(r["line_cost_total"], 2),
            round(r["line_profit"], 2), r["payment_method"], creator_label
        ])

    for col in ws_orders.columns:
        col_letter = get_column_letter(col[0].column)
        ws_orders.column_dimensions[col_letter].width = 16

    conn.close()

    os.makedirs(EXPORT_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    export_filename = f"RESTAURANT_SALES_REPORT_{stamp}.xlsx"
    export_filepath = os.path.join(EXPORT_DIR, export_filename)
    wb.save(export_filepath)
    return export_filepath, export_filename

if __name__ == "__main__":
    res = sync_orders_to_excel()
    print("Excel Sync Result:", res)
