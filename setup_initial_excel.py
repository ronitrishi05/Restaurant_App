"""
setup_initial_excel.py
Generates the original INDIAN RESTAURANT MENU-2.xlsx and INDIAN RESTAURANT.xlsx
with exact sheets, headers, and historical records provided by the user.
"""
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

def create_menu_workbook():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "MENU"
    
    # Title
    ws["B1"] = "INDIAN RESTAURANT C.T. Road, Puri-2"
    ws["B1"].font = Font(bold=True, size=14)
    
    # Headers
    headers = ["ITEM NAME", "COST PRICE", "CURRENT PRICE", "COST %", "PROPOSE PRICE", "COST %"]
    for col_idx, h in enumerate(headers, start=2):
        cell = ws.cell(row=2, column=col_idx, value=h)
        cell.font = Font(bold=True)
        cell.fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
    
    menu_data = [
        ("VEG CURRY", None, None, None, None, None),
        ("Puri Sabji", 15.0, 60.0, 0.25, 60.0, 0.25),
        ("Aloo Paratha", 8.62, 60.0, 0.14367, 60.0, 0.14367),
        ("Kadai Veg", 30.47, 140.0, 0.21764, 160.0, 0.19044),
        ("Kadai Paneer", 60.0, 200.0, 0.30, 240.0, 0.25),
        ("Mix Veg", 27.07, 120.0, 0.22558, 150.0, 0.18047),
        ("Alu Potal", 26.5, 110.0, 0.24091, 120.0, 0.22083),
        ("Alu Gobi", 25.2, 110.0, 0.22909, 120.0, 0.21),
        ("Mushroom Masala", 51.66, 190.0, 0.27189, 200.0, 0.2583),
        ("Chana Masala", 40.0, 120.0, 0.33333, 140.0, 0.28571),
        ("Paneer Butter Masala", 72.9, 200.0, 0.3645, 240.0, 0.30375),
        ("Veg Punjabi Masala", 22.48, 180.0, 0.12489, 190.0, 0.11832),
        ("Veg Hydrabadi", 35.07, 210.0, 0.167, 210.0, 0.167),
        ("Paneer Manchurian", 60.08, 210.0, 0.2861, 240.0, 0.25033),
        ("Mushroom Manchurian", 46.55, 220.0, 0.21159, 220.0, 0.21159),
        ("Paneer Hydrabadi", 64.76, 220.0, 0.29436, 240.0, 0.26983),
        ("Salad", 15.0, 50.0, 0.30, 50.0, 0.30),
        ("Chips", 15.0, 60.0, 0.25, 60.0, 0.25),
        ("Dahi", 30.0, 60.0, 0.50, 60.0, 0.50),
        
        ("CHINESE", None, None, None, None, None),
        ("Chilli Paneer", 60.71, 200.0, 0.30355, 240.0, 0.25296),
        ("Chilli Chicken", 55.96, 210.0, 0.26648, 220.0, 0.25436),
        ("Chilli Mushroom", 55.81, 180.0, 0.31006, 200.0, 0.27905),
        
        ("DAL", None, None, None, None, None),
        ("Egg Tadka", 35.34, 120.0, 0.2945, 130.0, 0.27185),
        ("Dal Tadka", 26.34, 100.0, 0.2634, 120.0, 0.2195),
        ("Dal Fry", 25.68, 90.0, 0.28533, 100.0, 0.2568),
        
        ("RICE", None, None, None, None, None),
        ("Veg Fried Rice", 19.72, 120.0, 0.16433, 130.0, 0.15169),
        ("Jeera Rice", 13.41, 110.0, 0.12191, 120.0, 0.11175),
        ("Chicken Fried Rice", 54.55, 160.0, 0.34094, 170.0, 0.32088),
        ("Egg Fried Rice", 33.25, 150.0, 0.22167, 160.0, 0.20781),
        ("Mix Fried Rice", 61.34, 170.0, 0.36082, 180.0, 0.34078),
        ("Rice", 10.0, 70.0, 0.14286, 70.0, 0.14286),
        ("Butter Rice", 17.0, 120.0, 0.14167, 120.0, 0.14167),
        
        ("BIRYANI", None, None, None, None, None),
        ("Chicken Biryani", 63.24, 220.0, 0.28745, 250.0, 0.25296),
        ("Egg Biryani", 49.79, 190.0, 0.26205, 200.0, 0.24895),
        ("Veg Biryani", 35.84, 180.0, 0.19911, 200.0, 0.1792),
        ("Chicken Biryani (Half)", 31.62, 140.0, 0.22586, 150.0, 0.2108),
        
        ("MUTTON", None, None, None, None, None),
        ("Mutton Curry", 130.0, 330.0, 0.39394, 450.0, 0.28889),
        ("Mutton Masala", 138.32, 350.0, 0.39519, 450.0, 0.30737),
        
        ("ROTI & NAAN", None, None, None, None, None),
        ("Tawa Roti", 2.5, 10.0, 0.25, 10.0, 0.25),
        ("Tawa Butter Roti", 3.5, 20.0, 0.175, 20.0, 0.175),
        ("Plain Tandoori Roti", 3.0, 20.0, 0.15, 20.0, 0.15),
        ("Butter Tandoori Roti", 5.0, 25.0, 0.20, 25.0, 0.20),
        ("Lachha Paratha", 14.0, 50.0, 0.28, 50.0, 0.28),
        ("Butter Naan", 8.0, 40.0, 0.20, 40.0, 0.20),
        ("Plain Naan", 5.25, 35.0, 0.15, 35.0, 0.15),
        ("Plain Paratha", 4.0, 25.0, 0.16, 25.0, 0.16),
        
        ("CHICKEN", None, None, None, None, None),
        ("Chicken Curry", 54.0, 190.0, 0.28421, 200.0, 0.27),
        ("Chicken Masala", 55.0, 210.0, 0.26190, 220.0, 0.25),
        ("Chicken Butter Masala", 72.0, 220.0, 0.32727, 240.0, 0.30),
        ("Chicken Dopiaza", 54.0, 220.0, 0.24545, 230.0, 0.23478),
        ("Kadai Chicken", 64.0, 220.0, 0.29091, 240.0, 0.26667),
        ("Chicken 65", 54.0, 220.0, 0.24545, 240.0, 0.225),
        ("Chicken Hydrabadi", 60.0, 230.0, 0.26087, 240.0, 0.25),
        ("Chicken Punjabi Masala", 64.0, 230.0, 0.27826, 240.0, 0.26667),
        ("Chicken Kasa", 59.0, 230.0, 0.25652, 240.0, 0.24583),
        ("Chicken Manchurian", 56.0, 220.0, 0.25455, 230.0, 0.24348),
        ("Garlic Chicken", 70.0, 270.0, 0.25926, 270.0, 0.25926),
        
        ("EGG", None, None, None, None, None),
        ("Egg Omlet", 18.0, 70.0, 0.25714, 70.0, 0.25714),
        ("Egg Curry", 24.0, 90.0, 0.26667, 100.0, 0.24),
        ("Egg Bhujia", 15.2, 110.0, 0.13818, 110.0, 0.13818),
        ("Egg Bhujia Curry", 18.0, 110.0, 0.16364, 110.0, 0.16364),
        ("Egg Kasha", 21.0, 120.0, 0.175, 120.0, 0.175),
        ("Egg Masala", 25.0, 120.0, 0.20833, 120.0, 0.20833),
        ("Egg Dopiaza", 25.0, 130.0, 0.19231, 130.0, 0.19231),
        
        ("PRAWN", None, None, None, None, None),
        ("Prawn Curry", 55.0, 270.0, 0.20370, 270.0, 0.20370),
        ("Prawn Masala", 60.0, 290.0, 0.20690, 290.0, 0.20690),
        ("Prawn Fry", 50.0, 260.0, 0.19231, 260.0, 0.19231),
        ("Prawn Malai", 65.0, 320.0, 0.20313, 320.0, 0.20313),
        
        ("FISH", None, None, None, None, None),
        ("Pomfret Masala", 150.0, 320.0, 0.46875, 400.0, 0.375),
        ("Fish Fry", 45.0, 100.0, 0.45, 120.0, 0.375),
        ("Fish Curry", 47.54, 110.0, 0.43218, 130.0, 0.36569),
        ("Fish Masala", 48.0, 130.0, 0.36923, 140.0, 0.34286),
        ("Fish Dopiaza", 47.0, 150.0, 0.31333, 150.0, 0.31333),
        ("Vola Vetki Masala", 0.0, 180.0, 0.0, 180.0, 0.0),
        ("Crab Masala", 145.0, 200.0, 0.725, 350.0, 0.41429),
        ("Pani Akhia /Patharmundi/Languda Modi", 50.0, 220.0, 0.22727, 220.0, 0.22727),
        ("Marua (Bangda)", 50.0, 220.0, 0.22727, 220.0, 0.22727),
        
        ("SOUTH INDIAN (DOSA)", None, None, None, None, None),
        ("Plain Dosa", 6.0, 50.0, 0.12, 50.0, 0.12),
        ("Masala Dosa", 12.0, 60.0, 0.20, 60.0, 0.20),
        ("Onion M. Dosa", 15.0, 70.0, 0.21429, 70.0, 0.21429),
        ("Onion P. Dosa", 8.0, 50.0, 0.16, 50.0, 0.16),
        ("Butter M. Dosa", 20.0, 70.0, 0.28571, 70.0, 0.28571),
        ("Butter P. Dosa", 11.0, 70.0, 0.15714, 70.0, 0.15714),
        ("Spl M. Dosa", 20.0, 70.0, 0.28571, 70.0, 0.28571),
        ("Spl P. Dosa", 15.0, 60.0, 0.25, 60.0, 0.25),
        ("Mysore M. Dosa", 25.0, 80.0, 0.3125, 80.0, 0.3125),
        ("Paneer Btr M. Dosa", 25.0, 80.0, 0.3125, 80.0, 0.3125),
        ("Spl Mix M. Dosa", 25.0, 100.0, 0.25, 100.0, 0.25),
        
        ("UTTAPAM", None, None, None, None, None),
        ("Plain Uttapam", 6.0, 40.0, 0.15, 40.0, 0.15),
        ("Onion Uttapam", 8.0, 50.0, 0.16, 50.0, 0.16),
        ("Tomato Uttapam", 8.0, 50.0, 0.16, 50.0, 0.16),
        ("Paneer Uttapam", 15.0, 70.0, 0.21429, 80.0, 0.1875),
        ("Mushroom Uttapam", 13.0, 70.0, 0.18571, 70.0, 0.18571),
        ("Spl. Mix Uttapam", 20.0, 90.0, 0.22222, 90.0, 0.22222),
        ("Rainbow Uttapam", 20.0, 90.0, 0.22222, 90.0, 0.22222),
        ("Sandwich Uttapam", 22.0, 70.0, 0.31429, 70.0, 0.31429),
        
        ("IDLI", None, None, None, None, None),
        ("Idli", 13.0, 40.0, 0.325, 40.0, 0.325),
        ("Fried Idli", 15.0, 50.0, 0.30, 50.0, 0.30),
        ("Butter Fried Idli", 16.0, 60.0, 0.26667, 60.0, 0.26667),
        ("Sambar Idli", 15.0, 60.0, 0.25, 60.0, 0.25),
        
        ("VADA", None, None, None, None, None),
        ("Plain Vada", 15.0, 40.0, 0.375, 40.0, 0.375),
        ("Dahi Vada", 16.0, 60.0, 0.26667, 60.0, 0.26667),
        ("Sambar Vada", 16.0, 60.0, 0.26667, 60.0, 0.26667)
    ]
    
    current_row = 3
    for item in menu_data:
        name, cost, cur_price, cost_pct, prop_price, prop_cost_pct = item
        if cost is None and cur_price is None:
            # Category Header
            cell = ws.cell(row=current_row, column=2, value=name)
            cell.font = Font(bold=True, color="1F497D")
            cell.fill = PatternFill(start_color="EDF2F8", end_color="EDF2F8", fill_type="solid")
        else:
            ws.cell(row=current_row, column=2, value=name)
            ws.cell(row=current_row, column=3, value=cost)
            ws.cell(row=current_row, column=4, value=cur_price)
            ws.cell(row=current_row, column=5, value=cost_pct)
            ws.cell(row=current_row, column=6, value=prop_price)
            ws.cell(row=current_row, column=7, value=prop_cost_pct)
        current_row += 1

    wb.save("INDIAN RESTAURANT MENU-2.xlsx")
    print("Created INDIAN RESTAURANT MENU-2.xlsx successfully!")

def create_accounts_workbook():
    wb = openpyxl.Workbook()
    # Remove default sheet
    wb.remove(wb.active)
    
    months = [
        ("OCTOBER-2026", "2026-10-07", "2026-11-06"),
        ("NOVEMBER-2026", "2026-11-07", "2026-12-06"),
        ("DECEMBER-2026", "2026-12-07", "2027-01-05")
    ]
    
    import datetime
    
    # November 2026 sample data from user prompt
    nov_sample_data = {
        "2026-11-07": {"sale": 6530, "cost": 1210, "grocery": None, "advance": 700, "gas": 0},
        "2026-11-08": {"sale": 21384, "cost": 4070, "grocery": None, "advance": 700, "gas": 0},
        "2026-11-09": {"sale": 10300, "cost": 5440, "grocery": 10000, "advance": 850, "gas": 0},
        "2026-11-10": {"sale": 8040, "cost": 1580, "grocery": None, "advance": 500, "gas": 6153},
        "2026-11-11": {"sale": 11810, "cost": 2070, "grocery": None, "advance": 1000, "gas": 0},
        "2026-11-12": {"sale": 8330, "cost": 3110, "grocery": None, "advance": 200, "gas": 0},
        "2026-11-13": {"sale": 15750, "cost": 3115, "grocery": 5000, "advance": 200, "gas": 0},
        "2026-11-14": {"sale": 10930, "cost": 4375, "grocery": None, "advance": 1100, "gas": 1900},
        "2026-11-15": {"sale": 10120, "cost": 3321, "grocery": 6500, "advance": 800, "gas": 0},
        "2026-11-16": {"sale": 10436, "cost": 2830, "grocery": None, "advance": 820, "gas": 3080},
        "2026-11-17": {"sale": 7840, "cost": 4520, "grocery": None, "advance": 700, "gas": 0},
        "2026-11-18": {"sale": 12620, "cost": 2240, "grocery": None, "advance": 800, "gas": 3080},
        "2026-11-19": {"sale": 15760, "cost": 2702, "grocery": 2218, "advance": 2250, "gas": 0},
        "2026-11-20": {"sale": 10610, "cost": 2360, "grocery": 1750, "advance": 400, "gas": 0},
        "2026-11-21": {"sale": 8500, "cost": 2725, "grocery": None, "advance": 400, "gas": 0},
        "2026-11-22": {"sale": 15890, "cost": 2030, "grocery": None, "advance": 600, "gas": 3080},
    }

    staff_names = ["GENDU", "BABULI", "ALOK", "RAHUL", "SOMYA", "AMMA", "KAMABALI"]

    for m_name, start_date_str, end_date_str in months:
        ws = wb.create_sheet(title=m_name)
        
        # Headers Top
        ws["B1"] = f"COST REPORT MONTH OF {m_name}"
        ws["B1"].font = Font(bold=True, size=12)
        
        ws["L1"] = f"SALARY DETAILS MONTH OF {m_name}"
        ws["L1"].font = Font(bold=True, size=12)
        
        # Cost report table headers
        cost_headers = ["DATE", "SALE PRICE", "COST PRICE", "GROCERY", "COST %", "STAFF ADVANCE", "ASSET EXP", "GAS"]
        for idx, h in enumerate(cost_headers, start=2):
            cell = ws.cell(row=2, column=idx, value=h)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
            
        # Salary details headers
        sal_headers = ["DATE"] + staff_names
        for idx, h in enumerate(sal_headers, start=12):
            cell = ws.cell(row=2, column=idx, value=h)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
            
        start_d = datetime.date.fromisoformat(start_date_str)
        end_d = datetime.date.fromisoformat(end_date_str)
        curr = start_d
        
        r = 3
        while curr <= end_d:
            d_str = curr.isoformat()
            ws.cell(row=r, column=2, value=d_str)
            ws.cell(row=r, column=12, value=d_str)
            
            # If November and exists in sample data
            if m_name == "NOVEMBER-2026" and d_str in nov_sample_data:
                info = nov_sample_data[d_str]
                ws.cell(row=r, column=3, value=info["sale"])
                ws.cell(row=r, column=4, value=info["cost"])
                if info["grocery"]:
                    ws.cell(row=r, column=5, value=info["grocery"])
                ws.cell(row=r, column=6, value=f"=D{r}/C{r}*100")
                ws.cell(row=r, column=7, value=info["advance"])
                ws.cell(row=r, column=8, value=0)
                ws.cell(row=r, column=9, value=info["gas"])
            else:
                ws.cell(row=r, column=6, value=f'=IF(C{r}>0, D{r}/C{r}*100, 0)')
                
            curr += datetime.timedelta(days=1)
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
        
        # Summary metrics below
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

    wb.save("INDIAN RESTAURANT.xlsx")
    print("Created INDIAN RESTAURANT.xlsx successfully!")

if __name__ == "__main__":
    create_menu_workbook()
    create_accounts_workbook()
