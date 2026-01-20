from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional
import pymysql
from datetime import date, datetime
import os
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import StreamingResponse, HTMLResponse


app = FastAPI()

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Database connection
def get_db_connection():
    return pymysql.connect(
        host='localhost',
        user='root',
        password='Sam@130201',
        database='delivery_challan',
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor
    )

# Pydantic models
class ChallanItem(BaseModel):
    description: str
    hsn_code: str
    uom: str
    quantity: int
    unit_price: float
    ass_value: float
    tax_percentage: int
    tax_amount: float

class DeliveryChallan(BaseModel):
    challan_date: str
    transport_mode: str
    vehicle_number: str
    transport_name: str
    consignee_name: str
    consignee_location: str
    gstin: str
    items: List[ChallanItem]

class Consignee(BaseModel):
    name: str
    location: str
    gstin: Optional[str] = None

# API Endpoints
templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("delivery_system_challan.html", {"request": request})


@app.get("/api/commodities")
def get_commodities():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM list ORDER BY Commidity")
        commodities = cursor.fetchall()
        cursor.close()
        conn.close()
        return commodities
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/commodity/{srno}")
def get_commodity(srno: int):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM list WHERE srno = %s", (srno,))
        commodity = cursor.fetchone()
        cursor.close()
        conn.close()
        if commodity:
            return commodity
        raise HTTPException(status_code=404, detail="Commodity not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/consignees")
def get_consignees():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM consignees ORDER BY name")
        consignees = cursor.fetchall()
        cursor.close()
        conn.close()
        return consignees
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/consignees")
def add_consignee(consignee: Consignee):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO consignees (name, location, gstin) VALUES (%s, %s, %s)",
            (consignee.name, consignee.location, consignee.gstin)
        )
        conn.commit()
        consignee_id = cursor.lastrowid
        cursor.close()
        conn.close()
        return {"id": consignee_id, "message": "Consignee added successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/next-challan-number")
def get_next_challan_number():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT challan_no FROM delivery_challans ORDER BY id DESC LIMIT 1"
        )
        result = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if result:
            last_challan = result['challan_no']
            last_number = int(last_challan.split('/')[-1])
            next_number = last_number + 1
        else:
            next_number = 1
        
        challan_no = f"AW01/25-26/{next_number:04d}"
        return {"challan_no": challan_no}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/delivery-challan")
def create_delivery_challan(challan: DeliveryChallan):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get next challan number
        cursor.execute(
            "SELECT challan_no FROM delivery_challans ORDER BY id DESC LIMIT 1"
        )
        result = cursor.fetchone()
        
        if result:
            last_challan = result['challan_no']
            last_number = int(last_challan.split('/')[-1])
            next_number = last_number + 1
        else:
            next_number = 1
        
        challan_no = f"AW01/25-26/{next_number:04d}"
        
        # Calculate totals
        total_quantity = sum(item.quantity for item in challan.items)
        total_ass_value = sum(item.ass_value for item in challan.items)
        total_tax_amount = sum(item.tax_amount for item in challan.items)
        
        # Insert challan
        cursor.execute(
            """INSERT INTO delivery_challans 
            (challan_no, challan_date, transport_mode, vehicle_number, transport_name,
             consignee_name, consignee_location, gstin, total_quantity, total_ass_value, total_tax_amount)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (challan_no, challan.challan_date, challan.transport_mode, challan.vehicle_number,
             challan.transport_name, challan.consignee_name, challan.consignee_location,
             challan.gstin, total_quantity, total_ass_value, total_tax_amount)
        )
        
        challan_id = cursor.lastrowid
        
        # Insert items
        for item in challan.items:
            cursor.execute(
                """INSERT INTO challan_items 
                (challan_id, description, hsn_code, uom, quantity, unit_price, ass_value, tax_percentage, tax_amount)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (challan_id, item.description, item.hsn_code, item.uom, item.quantity,
                 item.unit_price, item.ass_value, item.tax_percentage, item.tax_amount)
            )
        
        conn.commit()
        cursor.close()
        conn.close()
        
        return {
            "id": challan_id,
            "challan_no": challan_no,
            "message": "Delivery challan created successfully"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.put("/api/delivery-challan/{challan_id}")
def update_delivery_challan(challan_id: int, challan: DeliveryChallan):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Calculate totals
        total_quantity = sum(item.quantity for item in challan.items)
        total_ass_value = sum(item.ass_value for item in challan.items)
        total_tax_amount = sum(item.tax_amount for item in challan.items)
        
        # Update challan
        cursor.execute(
            """UPDATE delivery_challans 
            SET challan_date = %s, transport_mode = %s, vehicle_number = %s, transport_name = %s,
                consignee_name = %s, consignee_location = %s, gstin = %s, 
                total_quantity = %s, total_ass_value = %s, total_tax_amount = %s
            WHERE id = %s""",
            (challan.challan_date, challan.transport_mode, challan.vehicle_number,
             challan.transport_name, challan.consignee_name, challan.consignee_location,
             challan.gstin, total_quantity, total_ass_value, total_tax_amount, challan_id)
        )
        
        # Delete existing items
        cursor.execute("DELETE FROM challan_items WHERE challan_id = %s", (challan_id,))
        
        # Insert updated items
        for item in challan.items:
            cursor.execute(
                """INSERT INTO challan_items 
                (challan_id, description, hsn_code, uom, quantity, unit_price, ass_value, tax_percentage, tax_amount)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (challan_id, item.description, item.hsn_code, item.uom, item.quantity,
                 item.unit_price, item.ass_value, item.tax_percentage, item.tax_amount)
            )
        
        conn.commit()
        cursor.close()
        conn.close()
        
        return {
            "id": challan_id,
            "message": "Delivery challan updated successfully"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/delivery-challans")
def get_all_challans():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM delivery_challans ORDER BY id DESC"
        )
        challans = cursor.fetchall()
        cursor.close()
        conn.close()
        return challans
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/delivery-challan/{challan_id}")
def get_challan_details(challan_id: int):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get challan
        cursor.execute(
            "SELECT * FROM delivery_challans WHERE id = %s", (challan_id,)
        )
        challan = cursor.fetchone()
        
        if not challan:
            raise HTTPException(status_code=404, detail="Challan not found")
        
        # Get items
        cursor.execute(
            "SELECT * FROM challan_items WHERE challan_id = %s", (challan_id,)
        )
        items = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        challan['items'] = items
        return challan
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/download-challan/{challan_id}")
def download_challan_pdf(challan_id: int):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get challan
        cursor.execute(
            "SELECT * FROM delivery_challans WHERE id = %s", (challan_id,)
        )
        challan = cursor.fetchone()
        
        if not challan:
            raise HTTPException(status_code=404, detail="Challan not found")
        
        # Get items
        cursor.execute(
            "SELECT * FROM challan_items WHERE challan_id = %s", (challan_id,)
        )
        items = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        # Generate PDF
        pdf_filename = f"challan_{challan['challan_no'].replace('/', '_')}.pdf"
        pdf_path = os.path.join("pdfs", pdf_filename)
        
        # Create pdfs directory if not exists
        os.makedirs("pdfs", exist_ok=True)
        
        generate_challan_pdf(challan, items, pdf_path)
        
        return FileResponse(
            pdf_path,
            media_type='application/pdf',
            filename=pdf_filename
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def generate_challan_pdf(challan, items, pdf_path):
    # Reduced margins to maximize space
    doc = SimpleDocTemplate(pdf_path, pagesize=A4,
                           rightMargin=15, leftMargin=15,
                           topMargin=15, bottomMargin=15)
    
    elements = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=11,
        textColor=colors.black,
        spaceAfter=0,
        spaceBefore=0,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )
    
    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontSize=6,
        alignment=TA_CENTER,
        fontName='Helvetica',
        spaceAfter=0,
        spaceBefore=0
    )
    
    small_style = ParagraphStyle(
        'Small',
        parent=styles['Normal'],
        fontSize=6,
        fontName='Helvetica',
        spaceAfter=0,
        spaceBefore=0
    )
    
    # Calculate total value of goods
    total_value_of_goods = challan["total_ass_value"] + challan["total_tax_amount"]
    
    # Function to create a single challan
    def create_challan_elements():
        challan_elements = []
        
        # Header
        header_data = [
            [Paragraph('<b>Mahindra & Mahindra Limited</b>', title_style)],
            [Paragraph('Plot No. 54, MIDC Satpur,Trambak Road,Nashik -422007', normal_style)],
            [Paragraph('GSTIN: 27AAACM3025E1ZZ', normal_style)]
        ]
        
        header_table = Table(header_data, colWidths=[7.8*inch])
        header_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
            ('TOPPADDING', (0, 0), (-1, -1), 0),
        ]))
        challan_elements.append(header_table)
        
        # Delivery Challan Title
        title_data = [[Paragraph('<b>Delivery Challan</b>', title_style)]]
        title_table = Table(title_data, colWidths=[7.8*inch])
        title_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOX', (0, 0), (-1, -1), 1, colors.black),
            ('TOPPADDING', (0, 0), (-1, -1), 0.5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 0.5),
        ]))
        challan_elements.append(title_table)
        
        # Rule reference
        rule_data = [[Paragraph(
            '<font size=5>( Issued under Rule 55 of CGST/SGST Rules 2017, (c) transportation of goods for reasons other than by way of supply.)</font>',
            normal_style
        )]]
        rule_table = Table(rule_data, colWidths=[7.8*inch])
        rule_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 0.5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 0.5),
        ]))
        challan_elements.append(rule_table)
        
        # Challan details - 2 rows with 4 columns each
        details_data = [
            [
                Paragraph('<b>Delivery Challan No:</b>', small_style),
                Paragraph(f'{challan["challan_no"]}', small_style),
                Paragraph('<b>Transport Mode:</b>', small_style),
                Paragraph(f'{challan["transport_mode"]}', small_style)
            ],
            [
                Paragraph('<b>Date of Challan:</b>', small_style),
                Paragraph(f'{challan["challan_date"]}', small_style),
                Paragraph('<b>Vehicle number:</b>', small_style),
                Paragraph(f'{challan["vehicle_number"]}', small_style)
            ]
        ]
        
        details_table = Table(details_data, colWidths=[1.5*inch, 2.4*inch, 1.5*inch, 2.4*inch])
        details_table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 1.5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 1.5),
            ('TOPPADDING', (0, 0), (-1, -1), 1),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
        ]))
        challan_elements.append(details_table)
        
        # State, Code and Transport Name row
        state_data = [
            [
                Paragraph('<b>State:</b>', small_style),
                Paragraph('MAHARASHTRA', small_style),
                Paragraph('<b>Code</b>', small_style),
                Paragraph('27', small_style),
                Paragraph('<b>Transport Name :</b>', small_style),
                Paragraph(f'{challan["transport_name"]}', small_style)
            ]
        ]
        
        state_table = Table(state_data, colWidths=[0.6*inch, 1.4*inch, 0.6*inch, 0.6*inch, 1.5*inch, 3.1*inch])
        state_table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 1.5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 1.5),
            ('TOPPADDING', (0, 0), (-1, -1), 1),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
        ]))
        challan_elements.append(state_table)
        
        # Consignee details
        consignee_data = [
            [Paragraph('<font size=5><b>Name of Job Worker/Consignee/Receiver</b></font>', small_style)],
            [Paragraph(f'<font size=7><b>{challan["consignee_name"]}</b></font>', small_style)],
            [Paragraph(f'<font size=6>{challan["consignee_location"]}</font>', small_style)]
        ]
        
        gstin_data = [
            [Paragraph('<b>GSTIN</b>', small_style)],
            [Paragraph(f'{challan["gstin"]}', small_style)]
        ]
        
        consignee_table = Table([[
            Table(consignee_data, colWidths=[5.2*inch]),
            Table(gstin_data, colWidths=[2.6*inch])
        ]], colWidths=[5.2*inch, 2.6*inch])
        
        consignee_table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 1.5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 1.5),
            ('TOPPADDING', (0, 0), (-1, -1), 1),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
        ]))
        challan_elements.append(consignee_table)
        
        # Items table - only actual items
        items_header = [
            Paragraph('<b>S.N.</b>', small_style),
            Paragraph('<b>Description of Goods</b>', small_style),
            Paragraph('<b>HSN Code</b>', small_style),
            Paragraph('<b>UOM</b>', small_style),
            Paragraph('<b>Qty</b>', small_style),
            Paragraph('<b>Unit Price</b>', small_style),
            Paragraph('<b>Ass Value</b>', small_style),
            Paragraph('<b>Tax%</b>', small_style),
            Paragraph('<b>Tax Amount</b>', small_style)
        ]
        
        items_data = [items_header]
        
        # Add only actual items
        for idx, item in enumerate(items, 1):
            items_data.append([
                Paragraph(str(idx), small_style),
                Paragraph(item['description'], small_style),
                Paragraph(str(item['hsn_code']), small_style),
                Paragraph(item['uom'], small_style),
                Paragraph(str(item['quantity']), small_style),
                Paragraph(str(int(item['unit_price'])), small_style),
                Paragraph(str(int(item['ass_value'])), small_style),
                Paragraph(f"{item['tax_percentage']}%", small_style),
                Paragraph(str(int(item['tax_amount'])), small_style)
            ])
        
        # Total row - "Total :" and total amount in same cell without separation
        total_row_index = len(items_data)
        items_data.append([
            Paragraph('<b>Total :</b>                                                             <b>' + str(int(total_value_of_goods)) + '</b>', small_style),
            Paragraph('', small_style),
            Paragraph('', small_style),
            Paragraph('', small_style),
            Paragraph('', small_style),
            Paragraph('', small_style),
            Paragraph(f'<b>{int(challan["total_ass_value"])}</b>', small_style),
            Paragraph('', small_style),
            Paragraph(f'<b>{int(challan["total_tax_amount"])}</b>', small_style)
        ])
        
        items_table = Table(items_data, 
                           colWidths=[0.35*inch, 2.55*inch, 0.75*inch, 0.45*inch, 0.75*inch, 0.75*inch, 0.75*inch, 0.5*inch, 0.95*inch])
        
        items_table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('ALIGN', (2, 1), (8, -1), 'CENTER'),
            ('LEFTPADDING', (0, 0), (-1, -1), 1.5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 1.5),
            ('TOPPADDING', (0, 0), (-1, -1), 1),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
            ('BACKGROUND', (0, 0), (-1, 0), colors.white),
            # Span "Total :" across first 5 columns in the total row
            ('SPAN', (0, total_row_index), (4, total_row_index)),
            # Remove internal vertical lines in the spanned total row section
            ('LINEAFTER', (0, total_row_index), (3, total_row_index), 0, colors.white),
        ]))
        challan_elements.append(items_table)
        
        # Footer
        footer_data = [
            [
                Paragraph('<b>Total Value of Goods</b>', small_style),
                Paragraph(f'<b>#NAME?</b>', small_style),
                Paragraph('<font size=5>Certified that the particulars given above are true and<br/>correct For <b>Mahindra & Mahindra Limited</b></font>', small_style)
            ]
        ]
        
        footer_table = Table(footer_data, colWidths=[1.4*inch, 3.2*inch, 3.2*inch])
        footer_table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 1.5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 1.5),
            ('TOPPADDING', (0, 0), (-1, -1), 1),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
        ]))
        challan_elements.append(footer_table)
        
        # Remark and signature
        remark_data = [
            [
                Paragraph('<font size=5><b>Remark :</b> Supplier\'s empty packaging sending back to supplier, this is not for sale/Supply,Non commercial transaction</font>', small_style),
                Paragraph('<font size=5>Authorised signatory<br/>Name & Designation</font>', small_style)
            ]
        ]
        
        remark_table = Table(remark_data, colWidths=[4.8*inch, 3*inch])
        remark_table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 1.5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 1.5),
            ('TOPPADDING', (0, 0), (-1, -1), 1),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        challan_elements.append(remark_table)
        
        # Office section
        office_data = [
            [
                Paragraph('<font size=5>Head Office : Gateway Building, Appollo Bunder, Mumbai 400 001</font>', small_style)
            ]
        ]
        
        office_table = Table(office_data, colWidths=[7.8*inch])
        office_table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 1.5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 1.5),
            ('TOPPADDING', (0, 0), (-1, -1), 1),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
        ]))
        challan_elements.append(office_table)
        
        # Signature section - with CIN at right
        signature_data = [
            [
                Paragraph('<font size=5>Security Name &<br/>Signature</font>', small_style),
                Paragraph('<font size=5>Received By<br/>Name &<br/>Signature</font>', small_style),
                Paragraph('<font size=5>Prepared By Name &<br/>Signature</font>', small_style)
            ]
        ]
        
        signature_table = Table(signature_data, colWidths=[2.6*inch, 2.6*inch, 2.6*inch])
        signature_table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 1.5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 1.5),
            ('TOPPADDING', (0, 0), (-1, -1), 1),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        challan_elements.append(signature_table)
        
        # CIN
        cin_data = [[Paragraph('<font size=5>CIN NO : L65990MH1945PLC004558</font>', small_style)]]
        cin_table = Table(cin_data, colWidths=[7.8*inch])
        cin_table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
            ('LEFTPADDING', (0, 0), (-1, -1), 1.5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 1.5),
            ('TOPPADDING', (0, 0), (-1, -1), 1),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
        ]))
        challan_elements.append(cin_table)
        
        return challan_elements
    
    # Create first challan
    elements.extend(create_challan_elements())
    
    # Add minimal separator
    elements.append(Spacer(1, 0.05*inch))
    separator_data = [[Paragraph('<font size=8>- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -</font>', normal_style)]]
    separator_table = Table(separator_data, colWidths=[7.8*inch])
    separator_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    elements.append(separator_table)
    elements.append(Spacer(1, 0.05*inch))
    
    # Create second challan (duplicate)
    elements.extend(create_challan_elements())
    
    doc.build(elements)