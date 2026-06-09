"""Export utilities for PDF and Excel generation"""

import os
from pathlib import Path
from typing import List, Dict
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors


def generate_excel_export(
    predictions: List[Dict],
    filename: str,
    run_name: str,
    include_stats: bool = False,
    stats_data: Dict = None
) -> str:
    """Generate Excel export of predictions"""
    
    exports_dir = Path(__file__).parent.parent.parent / "exports"
    exports_dir.mkdir(exist_ok=True)
    
    filepath = exports_dir / filename
    wb = Workbook()
    ws = wb.active
    ws.title = "Predictions"
    
    # Header styling
    header_fill = PatternFill(start_color="FF6B35", end_color="FF6B35", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=12)
    center_alignment = Alignment(horizontal="center", vertical="center")
    border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    
    # Add title
    ws.merge_cells('A1:H1')
    title_cell = ws['A1']
    title_cell.value = f"Lottery Predictions - {run_name}"
    title_cell.font = Font(bold=True, size=14)
    title_cell.alignment = center_alignment
    
    # Add generated date
    ws.merge_cells('A2:H2')
    date_cell = ws['A2']
    date_cell.value = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    date_cell.font = Font(size=10, italic=True)
    
    # Add headers
    headers = ["Rank", "Number 1", "Number 2", "Number 3", "Number 4", "Number 5", "Bonus", "Distance", "Confidence"]
    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=4, column=col_num)
        cell.value = header
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center_alignment
        cell.border = border
    
    # Add prediction data
    for row_num, pred in enumerate(predictions, 5):
        ws.cell(row=row_num, column=1).value = pred.get('rank', '')
        ws.cell(row=row_num, column=2).value = pred.get('number_1', '')
        ws.cell(row=row_num, column=3).value = pred.get('number_2', '')
        ws.cell(row=row_num, column=4).value = pred.get('number_3', '')
        ws.cell(row=row_num, column=5).value = pred.get('number_4', '')
        ws.cell(row=row_num, column=6).value = pred.get('number_5', '')
        ws.cell(row=row_num, column=7).value = pred.get('bonus_ball', '')
        ws.cell(row=row_num, column=8).value = round(pred.get('distance', 0.0), 4)
        ws.cell(row=row_num, column=9).value = round(pred.get('confidence_interval', 0.0), 4)
        
        # Apply borders and center alignment
        for col in range(1, 10):
            cell = ws.cell(row=row_num, column=col)
            cell.border = border
            cell.alignment = center_alignment
    
    # Adjust column widths
    ws.column_dimensions['A'].width = 8
    for col in ['B', 'C', 'D', 'E', 'F', 'G', 'H', 'I']:
        ws.column_dimensions[col].width = 12
    
    # Add statistics sheet if requested
    if include_stats and stats_data:
        stats_ws = wb.create_sheet("Statistics")
        
        # Add stats title
        stats_ws.merge_cells('A1:B1')
        stats_title = stats_ws['A1']
        stats_title.value = "Number Frequency Statistics"
        stats_title.font = Font(bold=True, size=12)
        stats_title.alignment = center_alignment
        
        # Add main numbers stats
        stats_ws['A3'] = "Main Numbers Frequency"
        stats_ws['A3'].font = Font(bold=True, size=11)
        stats_ws['A4'] = "Number"
        stats_ws['B4'] = "Frequency"
        stats_ws['C4'] = "Percentage"
        
        for i, stat in enumerate(stats_data.get('main_numbers', [])[:15], 5):
            stats_ws[f'A{i}'].value = stat['number']
            stats_ws[f'B{i}'].value = stat['frequency']
            stats_ws[f'C{i}'].value = f"{stat['percentage']:.2f}%"
        
        stats_ws.column_dimensions['A'].width = 12
        stats_ws.column_dimensions['B'].width = 12
        stats_ws.column_dimensions['C'].width = 12
    
    wb.save(str(filepath))
    return str(filepath)


def generate_pdf_export(
    predictions: List[Dict],
    filename: str,
    run_name: str,
    include_stats: bool = False,
    stats_data: Dict = None
) -> str:
    """Generate PDF export of predictions"""
    
    exports_dir = Path(__file__).parent.parent.parent / "exports"
    exports_dir.mkdir(exist_ok=True)
    
    filepath = exports_dir / filename
    
    # Create PDF
    doc = SimpleDocTemplate(str(filepath), pagesize=letter, topMargin=0.5*inch, bottomMargin=0.5*inch)
    elements = []
    
    # Title
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        textColor=colors.HexColor('#FF6B35'),
        spaceAfter=6
    )
    
    title = Paragraph(f"Lottery Predictions - {run_name}", title_style)
    elements.append(title)
    
    date_style = ParagraphStyle(
        'DateStyle',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.grey,
        spaceAfter=12
    )
    date_text = Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", date_style)
    elements.append(date_text)
    
    # Prepare predictions table data
    table_data = [["Rank", "Numbers", "Bonus", "Distance", "Confidence"]]
    
    for pred in predictions:
        numbers = f"{pred['number_1']:02d}-{pred['number_2']:02d}-{pred['number_3']:02d}-{pred['number_4']:02d}-{pred['number_5']:02d}"
        table_data.append([
            str(pred['rank']),
            numbers,
            str(pred['bonus_ball']),
            f"{pred['distance']:.4f}",
            f"{pred['confidence_interval']:.4f}"
        ])
    
    # Create table
    table = Table(table_data, colWidths=[0.7*inch, 2.5*inch, 0.6*inch, 0.8*inch, 0.8*inch])
    
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#FF6B35')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
    ]))
    
    elements.append(table)
    
    # Add statistics if requested
    if include_stats and stats_data:
        elements.append(PageBreak())
        
        stats_title = Paragraph("Number Frequency Statistics", title_style)
        elements.append(stats_title)
        elements.append(Spacer(1, 0.2*inch))
        
        # Main numbers table
        stats_table_data = [["Number", "Frequency", "Percentage"]]
        for stat in stats_data.get('main_numbers', [])[:15]:
            stats_table_data.append([
                str(stat['number']),
                str(stat['frequency']),
                f"{stat['percentage']:.2f}%"
            ])
        
        stats_table = Table(stats_table_data, colWidths=[1.5*inch, 1.5*inch, 1.5*inch])
        stats_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#004E89')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ]))
        
        elements.append(stats_table)
    
    # Build PDF
    doc.build(elements)
    return str(filepath)
