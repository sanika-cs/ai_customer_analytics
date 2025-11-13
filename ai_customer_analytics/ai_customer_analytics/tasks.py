import frappe
from frappe import _
from .api.model_api import predict_customer_segment

def update_all_customer_segments():
    """Daily task to update customer segments for all customers"""
    try:
        # Get all customers with sales invoices in last 2 years
        customers = frappe.db.sql("""
            SELECT DISTINCT c.name, c.customer_name
            FROM `tabCustomer` c
            INNER JOIN `tabSales Invoice` si ON c.name = si.customer
            WHERE si.docstatus = 1
            AND si.is_return = 0
            AND si.posting_date >= DATE_SUB(CURDATE(), INTERVAL 2 YEAR)
        """, as_dict=1)
        
        for customer in customers:
            # Get or create Customer Payment Analytics record
            analytics_name = frappe.db.get_value(
                "Customer Payment Analytics",
                {"customer": customer.name},
                "name"
            )
            
            if not analytics_name:
                # Create new record if doesn't exist
                doc = frappe.new_doc("Customer Payment Analytics")
                doc.customer = customer.name
                doc.insert()
                analytics_name = doc.name
            
            try:
                # Get the analytics document
                doc = frappe.get_doc("Customer Payment Analytics", analytics_name)
                
                # Predict new segment using ML model
                segment_data = predict_customer_segment(customer.name)
                
                # Update document with new predictions
                if segment_data:
                    doc.segment = segment_data.get("segment")
                    doc.risk_level = segment_data.get("risk_level")
                    doc.risk_probability = segment_data.get("risk_probability")
                    
                    # Save changes
                    doc.save()
                    frappe.db.commit()
            
            except Exception as e:
                frappe.log_error(
                    title=f"Failed to update segments for customer {customer.name}",
                    message=str(e)
                )
        
        frappe.logger().info(f"Successfully updated segments for {len(customers)} customers")
    
    except Exception as e:
        frappe.log_error(
            title="Failed to run customer segment updates",
            message=str(e)
        )