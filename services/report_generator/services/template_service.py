"""
Template service for loading Excel feasibility templates
and managing dynamic input fields (yellow cells).
"""

import openpyxl
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO

from core.config import settings, resolve_scheme_key
from services.cell_mapper import cell_mapper
import logging

logger = logging.getLogger(__name__)


@dataclass
class TemplateField:
    """Represents a yellow input cell in the template."""

    sheet: str
    cell: str
    row: int
    col: int
    current_value: any
    label: str = ""


class TemplateService:
    def __init__(self):
        self._cache: Dict[str, openpyxl.Workbook] = {}
        self._field_cache: Dict[str, List[TemplateField]] = {}

    def get_template_for_scheme(
        self, scheme: str, redevelopment_type: str = "CLUBBING"
    ) -> Path:
        """Get template file path for given scheme + redevelopment type.

        Args:
            scheme: DCPR regulation key (e.g. "30(A)", "33(20)(B)")
            redevelopment_type: "CLUBBING" (default) or "INSITU"
        """
        key = resolve_scheme_key(scheme, redevelopment_type)
        template_name = settings.SCHEME_TEMPLATE_MAP[key]

        template_path = settings.TEMPLATES_DIR / template_name
        if not template_path.exists():
            raise FileNotFoundError(f"Template not found: {template_path}")

        return template_path

    def _load_workbook(self, template_path: Path) -> openpyxl.Workbook:
        """Load workbook (cached)."""
        key = str(template_path)
        if key not in self._cache:
            self._cache[key] = openpyxl.load_workbook(template_path, data_only=False)
        return self._cache[key]

    def _is_yellow_cell(self, cell) -> bool:
        """Check if a cell has yellow fill."""
        if not cell.fill or not cell.fill.fgColor:
            return False
        color = cell.fill.fgColor.rgb if hasattr(cell.fill.fgColor, "rgb") else None
        if not color:
            return False
        color_str = str(color).upper()
        return "FFFF" in color_str or color_str in ["FFFFFF00", "FFFF99", "FFFFCC"]

    def _get_cell_label(self, ws, row: int, col: int) -> str:
        """Try to get a label for the cell from nearby cells."""
        col_letter = openpyxl.utils.get_column_letter(col)

        # Check if there's a label in column A or B for this row
        for check_col in [1, 2, 3]:
            cell = ws.cell(row=row, column=check_col)
            if cell.value and isinstance(cell.value, str) and len(str(cell.value)) > 2:
                return str(cell.value)[:50]

        # Check above cell
        if row > 1:
            above = ws.cell(row=row - 1, column=col)
            if above.value:
                return str(above.value)[:50]

        return f"{col_letter}{row}"

    def get_yellow_fields(
        self, scheme: str, redevelopment_type: str = "CLUBBING"
    ) -> List[TemplateField]:
        """Get all yellow (input) cells from template for given scheme."""
        key = resolve_scheme_key(scheme, redevelopment_type)
        if key in self._field_cache:
            return self._field_cache[key]

        template_path = self.get_template_for_scheme(scheme, redevelopment_type)
        wb = self._load_workbook(template_path)

        fields = []

        # Get sheets up to and including Profit & Loss Statement
        try:
            pl_idx = wb.sheetnames.index("Profit & Loss Statement")
            sheets_to_process = wb.sheetnames[: pl_idx + 1]
        except ValueError:
            sheets_to_process = wb.sheetnames[:8]  # Default first 8 sheets

        for sheet_name in sheets_to_process:
            ws = wb[sheet_name]
            for row in ws.iter_rows():
                for cell in row:
                    if self._is_yellow_cell(cell):
                        label = self._get_cell_label(ws, cell.row, cell.column)
                        fields.append(
                            TemplateField(
                                sheet=sheet_name,
                                cell=cell.coordinate,
                                row=cell.row,
                                col=cell.column,
                                current_value=cell.value,
                                label=label,
                            )
                        )

        self._field_cache[key] = fields
        return fields

    def get_template_sheets(
        self, scheme: str, redevelopment_type: str = "CLUBBING"
    ) -> List[str]:
        """Get list of sheets to copy (up to P&L)."""
        template_path = self.get_template_for_scheme(scheme, redevelopment_type)
        wb = self._load_workbook(template_path)

        try:
            pl_idx = wb.sheetnames.index("Profit & Loss Statement")
            return wb.sheetnames[: pl_idx + 1]
        except ValueError:
            return wb.sheetnames[:8]

    def apply_values(
        self, scheme: str, values: Dict[str, any], redevelopment_type: str = "CLUBBING"
    ) -> bytes:
        """Apply user values to template and return as bytes."""
        template_path = self.get_template_for_scheme(scheme, redevelopment_type)
        wb = openpyxl.load_workbook(template_path, data_only=False)

        # Apply ALL values from cell_mapper
        for key, value in values.items():
            if "!" in key:
                sheet_name, cell_coord = key.split("!", 1)
                if sheet_name in wb.sheetnames:
                    ws = wb[sheet_name]
                    
                    # Check if cell is part of a merged range
                    is_merged = False
                    merged_top_left = None
                    for merged_range in ws.merged_cells.ranges:
                        if cell_coord in merged_range:
                            is_merged = True
                            # Get the top-left cell of the merged range
                            min_col = merged_range.min_col
                            min_row = merged_range.min_row
                            from openpyxl.utils import get_column_letter
                            top_left_cell = f"{get_column_letter(min_col)}{min_row}"
                            merged_top_left = top_left_cell
                            break
                    
                    # Write to top-left cell if merged, otherwise write directly
                    target_cell = merged_top_left if merged_top_left else cell_coord
                    ws[target_cell] = value
                    logger.debug(f"Applied {key} = {value} to {target_cell}")

        output = BytesIO()
        wb.save(output)
        output.seek(0)
        return output.getvalue()

    def generate_full_report(
        self,
        scheme: str,
        all_data: Dict[str, any],
        output_path: Optional[str] = None,
        redevelopment_type: str = "CLUBBING",
    ) -> Tuple[bytes, str]:
        """Generate full feasibility report using template.

        Args:
            scheme: DCPR scheme (e.g., "33(20)(B)", "33(7)(B)")
            all_data: Dict containing all microservice data
            output_path: Optional path to save Excel file
            redevelopment_type: "CLUBBING" (default) or "INSITU"

        Returns:
            Tuple of (Excel bytes, file path or temp path)
        """
        # Resolve internal key for cell_mapper (e.g. "30(A)_INSITU")
        key = resolve_scheme_key(scheme, redevelopment_type)

        # Step 1: Map microservice data to yellow cells
        cell_values = cell_mapper.map_data_to_cells(key, all_data)

        # Step 2: Merge with manual cell overrides (if any use "Sheet!Cell" or bare "Cell" keys)
        manual_inputs = all_data.get("manual_inputs", {})
        if manual_inputs:
            for mk, mv in manual_inputs.items():
                if "!" in mk:
                    # Already has sheet prefix — use as-is
                    cell_values[mk] = mv
                # else: skip bare cell coords — they're field names not cell overrides

        # Step 3: Apply values to template
        excel_bytes = self.apply_values(scheme, cell_values, redevelopment_type)

        # Step 4: Save to file if path provided
        file_path = None
        if output_path:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "wb") as f:
                f.write(excel_bytes)
            file_path = output_path
        else:
            # Generate temp path
            from core.config import OUTPUT_DIR

            safe_name = all_data.get("society_name", "report").replace(" ", "_")
            output_path = str(
                OUTPUT_DIR
                / f"feasibility_{safe_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            )
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "wb") as f:
                f.write(excel_bytes)
            file_path = output_path

        return excel_bytes, file_path


template_service = TemplateService()
