import streamlit as st
import sqlite3
import tempfile
import os
from datetime import datetime
from fpdf import FPDF
import base64

# Import the new PDF generator and database functions
from generate_pdf import generate_invoice_pdf
from db import init_db, get_all_services, insert_customer, get_customer_by_kfz, insert_invoice, insert_invoice_item, get_latest_invoice_number

# Konfiguration der Streamlit-Seite
st.set_page_config(
    page_title="Glanzwerk Rechnungssystem",
    page_icon="🚗",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# CSS für das Design
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(135deg, #2d5016 0%, #5a9216 100%);
        color: white;
        padding: 2rem;
        border-radius: 15px;
        text-align: center;
        margin-bottom: 2rem;
        box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2);
    }
    
    .main-header h1 {
        font-size: 2.5rem;
        margin-bottom: 0.5rem;
        text-shadow: 2px 2px 4px rgba(0, 0, 0, 0.3);
    }
    
    .main-header p {
        font-size: 1.2rem;
        opacity: 0.9;
        margin: 0;
    }
    
    .invoice-preview {
        background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%);
        padding: 2rem;
        border-radius: 15px;
        border-left: 5px solid #5a9216;
        margin-top: 2rem;
    }
    
    .discount-badge {
        background: linear-gradient(135deg, #ff6b6b 0%, #ee5a24 100%);
        color: white;
        padding: 0.5rem 1rem;
        border-radius: 20px;
        font-weight: bold;
        display: inline-block;
        margin-left: 10px;
    }
    
    .footer {
        text-align: center;
        padding: 1rem;
        color: #6c757d;
        font-size: 0.9rem;
        margin-top: 2rem;
    }
    
    .stButton > button {
        background: linear-gradient(135deg, #5a9216 0%, #2d5016 100%);
        color: white;
        border: none;
        border-radius: 10px;
        padding: 0.75rem 2rem;
        font-size: 1.1rem;
        font-weight: 600;
        width: 100%;
    }
    
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 5px 15px rgba(90, 146, 22, 0.3);
    }
</style>
""", unsafe_allow_html=True)

def create_download_link(file_path, filename):
    """Erstellt einen Download-Link für eine Datei"""
    with open(file_path, "rb") as f:
        bytes_data = f.read()
    b64 = base64.b64encode(bytes_data).decode()
    href = f'<a href="data:application/pdf;base64,{b64}" download="{filename}" style="background: linear-gradient(135deg, #28a745 0%, #20c997 100%); color: white; padding: 15px 30px; text-decoration: none; border-radius: 10px; font-weight: 600; display: inline-block; margin-top: 1rem;">📥 PDF-Rechnung herunterladen</a>'
    return href

def main():
    # Initialisiere Datenbank
    init_db()
    
    # Get services from the database
    services_data = get_all_services()
    SERVICE_PRICES = {service['name']: service['standard_price'] for service in services_data}

    # Header
    st.markdown("""
    <div class="main-header">
        <h1>🚗 Glanzwerk Rechnungssystem</h1>
        <p>Professionelle Fahrzeugpflege - Schnelle Rechnungserstellung</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Eingabeformular
    with st.form("invoice_form"):
        st.subheader("📋 Rechnungsdaten eingeben")
        
        col1, col2 = st.columns(2)
        
        with col1:
            customer_name = st.text_input("👤 Kundenname", placeholder="Geben Sie den Kundennamen ein")
            kfz_number = st.text_input("🚙 KFZ-Kennzeichen", placeholder="z.B. NR-AB 1234")
        
        with col2:
            phone_number = st.text_input("📞 Telefon (optional)", placeholder="Geben Sie die Telefonnummer ein")

        st.subheader("Rechnungspositionen")
        selected_service = st.selectbox(
            "Service auswählen",
            options=list(SERVICE_PRICES.keys()),
            format_func=lambda x: f"{x} ({SERVICE_PRICES[x]:.2f}€)"
        )
        
        submitted = st.form_submit_button("📄 Rechnung generieren")
    
    if submitted and customer_name and kfz_number and selected_service:
        # Add or get customer
        customer = get_customer_by_kfz(kfz_number)
        if customer:
            customer_id = customer['id']
        else:
            customer_id = insert_customer(customer_name, kfz_number, phone_number)
        
        # Calculate prices
        net_price = SERVICE_PRICES[selected_service]
        tax_rate = 0.19
        tax_amount = net_price * tax_rate
        gross_price = net_price + tax_amount
        
        # For simplicity, no discount logic here, as it was in the old app.py
        # If discount logic is needed, it should be re-implemented based on db.py capabilities
        discount_applied = False
        discount_amount = 0
        total_price = gross_price

        # Generate invoice number
        invoice_nr = f"INV-{datetime.now().strftime("%Y%m%d%H%M%S")}"

        # Insert invoice into DB
        invoice_id = insert_invoice(
            invoice_nr,
            datetime.now().strftime("%Y-%m-%d"),
            customer_id,
            net_price,
            discount_amount,
            tax_amount,
            total_price,
            "Bar" # Default payment method
        )

        # Insert invoice item into DB
        insert_invoice_item(invoice_id, selected_service, 1, net_price, net_price)

        # Rechnungsdaten für PDF-Generierung speichern
        invoice_data = {
            'invoice_nr': invoice_nr,
            'customer_name': customer_name,
            'kfz_number': kfz_number,
            'phone_number': phone_number,
            'service': selected_service,
            'net_price': net_price,
            'tax_amount': tax_amount,
            'discount_applied': discount_applied,
            'discount_amount': discount_amount,
            'total_price': total_price,
            'total_visits': 0 # Not used in this version, can be removed or adapted
        }
        
        # Rechnungsvorschau anzeigen
        st.markdown("""
        <div class="invoice-preview">
            <h2>📋 Rechnungsvorschau</h2>
        </div>
        """, unsafe_allow_html=True)
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.write(f"**Kunde:** {customer_name}")
            st.write(f"**Fahrzeug:** {kfz_number}")
            st.write(f"**Leistung:** {selected_service}")
        
        with col2:
            st.write(f"**Nettobetrag:** {net_price:.2f}€")
            st.write(f"**MwSt (19%):** {tax_amount:.2f}€")
            if discount_applied:
                st.markdown(f"**Stammkundenrabatt:** -{discount_amount:.2f}€ <span class=\'discount-badge\'>🎉 10% Rabatt!</span>", unsafe_allow_html=True)
        
        st.markdown(f"### **Gesamtbetrag: {total_price:.2f}€**")
        
        if discount_applied:
            st.success(f"🎊 Herzlichen Glückwunsch! Sie sind Stammkunde mit {invoice_data['total_visits']} Besuchen und erhalten 10% Rabatt!")
        
        # PDF generieren mit neuem Design
        pdf_path = generate_invoice_pdf(invoice_data)
        filename = f"Rechnung_{customer_name.replace(' ', '_')}.pdf"
        
        # Download-Link erstellen
        download_link = create_download_link(pdf_path, filename)
        st.markdown(download_link, unsafe_allow_html=True)
        
        # Temporäre Datei nach dem Download löschen
        if os.path.exists(pdf_path):
            os.unlink(pdf_path)
    
    elif submitted:
        st.error("Bitte füllen Sie alle Felder aus!")
    
    # Footer
    st.markdown("""
    <div class="footer">
        <p>💻 Entwickelt von <strong>Mazen Design</strong> | Glanzwerk Rheinland - Krasnaer Str. 1, 56566 Neuwied</p>
    </div>
    """, unsafe_allow_html=True)

if __name__ == "__main__":
    main()


