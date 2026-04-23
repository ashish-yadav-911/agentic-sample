import openpyxl
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

file = "Testing 1 33 (20) B feasibility Clubbing  Format 10.04.2025.xlsx"
wb = openpyxl.load_workbook(file, data_only=False)
ws = wb["Details"]

print("=== Row 53 full structure (B-K columns) ===")
for col in ["B", "C", "D", "E", "F", "G", "H", "I", "J", "K"]:
    cell = ws[f"{col}53"]
    print(f"{col}53: {repr(cell.value)[:60]}")

print("\n=== Row 54 (ASR of Construction) ===")
for col in ["B", "J", "K"]:
    cell = ws[f"{col}54"]
    print(f"{col}54: {repr(cell.value)[:60]}")

# Check which cells are empty in row 53
print("\n=== Row 53 columns that are None/empty ===")
for col_letter in "CDEFGHIJKL":
    cell = ws[f"{col_letter}53"]
    if cell.value is None or cell.value == "":
        print(f"{col_letter}53 is empty")