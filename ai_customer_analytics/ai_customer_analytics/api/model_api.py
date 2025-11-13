# ai_customer_analytics/api/model_api.py

import os
import pickle
import numpy as np
import pandas as pd
import frappe
from frappe import _
from typing import Dict, Optional

# ✅ COMPREHENSIVE FIX for sklearn pickle unpickling errors
import sys

# Fix for _RemainderColsList
try:
    import sklearn.compose._column_transformer
    if not hasattr(sklearn.compose._column_transformer, "_RemainderColsList"):
        class _RemainderColsList(list):
            """Dummy class to replace missing sklearn internal class"""
            pass
        sklearn.compose._column_transformer._RemainderColsList = _RemainderColsList
except Exception as e:
    frappe.logger().warning(f"sklearn compatibility patch warning: {str(e)}")

# Custom unpickler for additional compatibility
class CompatibleUnpickler(pickle.Unpickler):
    """Custom unpickler that handles sklearn version incompatibilities"""
    
    def find_class(self, module, name):
        # Handle missing sklearn internal classes
        if name == '_RemainderColsList':
            return list
        
        # Handle other potential missing classes
        if module == 'sklearn.compose._column_transformer':
            if name == '_RemainderColsList':
                return list
        
        try:
            return super().find_class(module, name)
        except (AttributeError, ModuleNotFoundError) as e:
            frappe.logger().warning(f"Unpickler find_class warning: {module}.{name} - {str(e)}")
            # Return a dummy class for unknown classes
            return type(name, (object,), {})

from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.pipeline import Pipeline

# Model Paths
MODEL_PATH = frappe.get_app_path("ai_customer_analytics", "models", "customer_segment_payment_kmeans.pkl")
SCALER_PATH = frappe.get_app_path("ai_customer_analytics", "models", "scaler_payment.pkl")
PURCHASE_MODEL_PATH = frappe.get_app_path("ai_customer_analytics", "models", "kmeans_purchase_model.pkl")
PURCHASE_SCALER_PATH = frappe.get_app_path("ai_customer_analytics", "models", "scaler_purchase.pkl")

SEGMENT_MAPPING = {
    0: "Prompt Payers (Low Risk)",
    1: "Chronic Late Payers (High Risk)",
    2: "High-Value – Medium Risk",
    3: "Defaulters / Inactive Customers",
    4: "Occasional Late Payers (Medium Risk)"
}

PURCHASE_SEGMENT_MAPPING = {
    0: "Potential Loyal",
    1: "Low-Value / Occasional",
    2: "At-Risk",
    3: "Loyal / VIP",
    4: "Lost Customers"
}

def load_pickle(path):
    """Safely load pickle with compatibility handling"""
    try:
        if not os.path.exists(path):
            frappe.log_error(f"File not found: {path}", "Model File Missing")
            return None
        
        # Try standard pickle first
        try:
            with open(path, "rb") as f:
                model = pickle.load(f)
            frappe.logger().info(f"Model loaded successfully: {path}")
            return model
        except (AttributeError, ModuleNotFoundError) as e:
            frappe.logger().warning(f"Standard pickle failed for {path}, trying compatible unpickler: {str(e)}")
            
            # Try with custom unpickler
            with open(path, "rb") as f:
                model = CompatibleUnpickler(f).load()
            frappe.logger().info(f"Model loaded with compatibility fixes: {path}")
            return model
            
    except Exception as e:
        frappe.log_error(
            message=f"Failed to load pickle {path}: {str(e)}\n\nTraceback: {frappe.get_traceback()}",
            title="Model Loading Error"
        )
        return None


@frappe.whitelist()
def predict_customer_segment(customer_id: str) -> Optional[Dict]:
    """Predict customer cluster using KMeans model"""
    try:
        model = load_pickle(MODEL_PATH)
        scaler = load_pickle(SCALER_PATH)

        if not model or not scaler:
            return {"error": "Model or Scaler not loaded"}

        query = """
            SELECT
                c.name AS customer_id,
                c.customer_name,
                COUNT(DISTINCT si.name) AS total_invoices,
                SUM(si.grand_total) AS total_invoice_amount,
                SUM(si.outstanding_amount) AS total_pending_amount,
                SUM(si.grand_total - si.outstanding_amount) AS total_paid_amount,
                ROUND(SUM(si.outstanding_amount) / NULLIF(SUM(si.grand_total), 0), 2) AS pending_ratio,
                ROUND(SUM(si.grand_total - si.outstanding_amount) / NULLIF(SUM(si.grand_total), 0), 2) AS paid_ratio,
                SUM(CASE WHEN si.due_date < CURDATE() AND si.outstanding_amount > 0 THEN 1 ELSE 0 END) AS total_overdue_invoices,
                ROUND(AVG(CASE WHEN si.due_date < CURDATE() AND si.outstanding_amount > 0 THEN DATEDIFF(CURDATE(), si.due_date) ELSE 0 END), 2) AS avg_days_overdue,
                ROUND(AVG(CASE WHEN si.due_date IS NOT NULL THEN DATEDIFF(si.modified, si.due_date) ELSE NULL END), 2) AS avg_payment_delay_days
            FROM `tabCustomer` AS c
            LEFT JOIN `tabSales Invoice` AS si ON c.name = si.customer
            WHERE c.name = %(customer)s
            AND si.docstatus = 1
            AND si.is_return = 0
            GROUP BY c.name
        """

        result = frappe.db.sql(query, {"customer": customer_id}, as_dict=True)
        if not result:
            return {"error": "No invoice data found"}

        row = result[0]

        features = [
            row["total_invoice_amount"] or 0,
            row["total_paid_amount"] or 0,
            row["total_pending_amount"] or 0,
            row["pending_ratio"] or 0,
            row["paid_ratio"] or 0,
            row["total_overdue_invoices"] or 0,
            row["avg_days_overdue"] or 0,
            row["avg_payment_delay_days"] or 0,
        ]

        values = np.array(features).reshape(1, -1)
        values_scaled = scaler.transform(values)

        cluster = model.predict(values_scaled)[0]
        segment = SEGMENT_MAPPING.get(int(cluster), "Unknown")

        return {
            "segment": segment,
            "risk_level": None,  # Will be set by predict_customer_risk
            "risk_probability": 0  # Will be set by predict_customer_risk
        }

    except Exception as e:
        frappe.log_error(
            message=f"Segment prediction error: {str(e)}\n\nTraceback: {frappe.get_traceback()}",
            title="Segment Prediction Error"
        )
        return {"error": "Internal error - check logs"}


@frappe.whitelist()
def predict_customer_risk(customer_id: str) -> Optional[Dict]:
    """Predict customer risk score using trained ML model"""
    try:
        model_path = frappe.get_app_path("ai_customer_analytics", "models", "customer_risk_score_pipeline.pkl")
        risk_model = load_pickle(model_path)

        if not risk_model:
            return {
                "risk_probability": "0%",
                "risk_level": "Unknown - Model Not Found"
            }

        query = """
            SELECT
                c.customer_group,
                c.territory,
                c.customer_type,
                COUNT(DISTINCT si.name) AS total_invoices,
                SUM(si.grand_total) AS total_invoice_amount,
                SUM(si.grand_total - si.outstanding_amount) AS total_paid_amount,
                ROUND(SUM(si.grand_total - si.outstanding_amount) / NULLIF(SUM(si.grand_total), 0), 2) AS paid_ratio,
                SUM(CASE WHEN si.due_date < CURDATE() AND si.outstanding_amount > 0 THEN 1 ELSE 0 END) AS total_overdue_invoices,
                ROUND(AVG(CASE WHEN si.due_date < CURDATE() AND si.outstanding_amount > 0 THEN DATEDIFF(CURDATE(), si.due_date) END), 2) AS avg_days_overdue,
                ROUND(AVG(CASE WHEN si.due_date IS NOT NULL THEN DATEDIFF(si.modified, si.due_date) END), 2) AS avg_payment_delay_days,
                ROUND(SUM(CASE WHEN si.is_return = 1 THEN 1 ELSE 0 END) / NULLIF(COUNT(si.name), 0), 2) AS return_refund_frequency,
                ROUND(SUM(si.outstanding_amount) / NULLIF(SUM(si.grand_total), 0), 2) AS credit_utilization_rate,
                DATEDIFF(CURDATE(), MAX(si.posting_date)) AS days_since_last_payment
            FROM `tabCustomer` AS c
            LEFT JOIN `tabSales Invoice` AS si ON c.name = si.customer
            WHERE c.name = %(customer)s
                AND si.docstatus = 1
                AND si.is_return = 0
            GROUP BY c.name
        """

        result = frappe.db.sql(query, {"customer": customer_id}, as_dict=True)

        if not result:
            return {
                "risk_probability": "0%",
                "risk_level": "Unknown - No Data"
            }

        r = result[0]

        # Prepare features for prediction
        features_df = pd.DataFrame([{
            'total_invoices': float(r.total_invoices or 0),
            'total_invoice_amount': float(r.total_invoice_amount or 0),
            'total_paid_amount': float(r.total_paid_amount or 0),
            'paid_ratio': float(r.paid_ratio or 0),
            'total_overdue_invoices': float(r.total_overdue_invoices or 0),
            'avg_days_overdue': float(r.avg_days_overdue or 0),
            'avg_payment_delay_days': float(r.avg_payment_delay_days or 0),
            'return_refund_frequency': float(r.return_refund_frequency or 0),
            'credit_utilization_rate': float(r.credit_utilization_rate or 0),
            'days_since_last_payment': float(r.days_since_last_payment or 0),
            'customer_group': r.customer_group or "Unknown",
            'territory': r.territory or "Unknown",
            'customer_type': r.customer_type or "Unknown"
        }])

        risk_proba = risk_model.predict_proba(features_df)[0]
        predicted_class = int(np.argmax(risk_proba))
        confidence = round(float(risk_proba[predicted_class]) * 100, 2)

        risk_map = {0: "Low Risk", 1: "Medium Risk", 2: "High Risk"}

        return {
            "risk_probability": f"{confidence}%",
            "risk_level": risk_map.get(predicted_class, "Unknown")
        }


    except Exception as e:
        frappe.log_error(
            message=f"Risk prediction error: {str(e)}\n\nTraceback: {frappe.get_traceback()}",
            title="Risk Prediction Error"
        )
        return {
            "risk_probability": "0%",
            "risk_level": "Error - See Logs"
        }


@frappe.whitelist()
def predict_customer_purchase_segment(customer_id: str) -> Optional[Dict]:
    """Predict customer segment using RFM-based ML model (scale only Frequency & Monetary)"""
    try:
        model = load_pickle(PURCHASE_MODEL_PATH)
        scaler = load_pickle(PURCHASE_SCALER_PATH)

        if not model or not scaler:
            return {"error": "Model or Scaler not loaded"}

        query = """
            SELECT
                DATEDIFF(CURDATE(), MAX(si.posting_date)) AS recency_days,
                COUNT(DISTINCT si.name) AS total_invoices,
                SUM(si.grand_total) AS total_purchase_value
            FROM `tabSales Invoice` si
            WHERE si.customer = %(customer)s
                AND si.docstatus = 1
                AND si.is_return = 0
            GROUP BY si.customer
        """

        result = frappe.db.sql(query, {"customer": customer_id}, as_dict=True)
        if not result:
            return {"error": "No invoice data found"}

        r = result[0]

        # Extract R,F,M
        recency = float(r.recency_days or 0)
        frequency = float(r.total_invoices or 0)
        monetary = float(r.total_purchase_value or 0)
        frequency = np.log1p(frequency)
        monetary = np.log1p(monetary)

        # Scale only F & M
        rfm_scaled = scaler.transform([[recency, frequency, monetary]])

        # Predict cluster
        cluster = model.predict(rfm_scaled)[0]
        segment = PURCHASE_SEGMENT_MAPPING.get(int(cluster), "Unknown")

        return {"segment": segment}

    except Exception as e:
        frappe.log_error(
            message=f"Purchase segmentation error: {str(e)}\n\nTraceback: {frappe.get_traceback()}",
            title="Purchase Segmentation Error"
        )
        return {"error": "Internal error - check logs"}


@frappe.whitelist()
def predict_customer_churn(customer_id: str, customer_metrics: Dict = None) -> Dict:
    """Predict customer churn probability using ML model
    
    Args:
        customer_id: Customer ID for prediction
        customer_metrics: Optional pre-calculated metrics dict
        
    Returns:
        Dict with churn_probability, churn_status, and churn_risk_level
    """
    try:
        # Load churn prediction model
        churn_model_path = frappe.get_app_path("ai_customer_analytics", "models", "customer_churn_pipeline.pkl")
        churn_model = load_pickle(churn_model_path)
        
        if not churn_model:
            frappe.log_error(
                f"Churn prediction model not found at: {churn_model_path}",
                "Churn Model Missing"
            )
            return {
                "churn_probability": 0,
                "churn_status": "Unknown",
                "churn_risk_level": "Model Not Found",
                "error": "Model file not found"
            }
        
        # Use provided metrics or fetch from database
        if customer_metrics:
            metrics = customer_metrics
        else:
            # Fetch customer details and metrics
            customer_query = """
                SELECT customer_group, territory, customer_type
                FROM `tabCustomer`
                WHERE name = %(customer)s
            """
            customer_result = frappe.db.sql(customer_query, {"customer": customer_id}, as_dict=True)
            
            if not customer_result:
                return {
                    "churn_probability": 0,
                    "churn_status": "Unknown",
                    "churn_risk_level": "Customer Not Found",
                    "error": "Customer not found"
                }
            
            customer_data = customer_result[0]
            
            # Calculate customer metrics
            metrics_query = """
                SELECT
                    COUNT(DISTINCT si.name) AS total_invoices,
                    SUM(si.grand_total) AS total_invoice_amount,
                    SUM(si.grand_total - si.outstanding_amount) AS total_paid_amount,
                    CASE 
                        WHEN SUM(si.grand_total) > 0 
                        THEN (SUM(si.grand_total - si.outstanding_amount) / SUM(si.grand_total)) * 100
                        ELSE 0
                    END AS paid_ratio,
                    CASE 
                        WHEN SUM(si.grand_total) > 0 
                        THEN (SUM(si.outstanding_amount) / SUM(si.grand_total)) * 100
                        ELSE 0
                    END AS pending_ratio,
                    DATEDIFF(CURDATE(), MAX(si.posting_date)) AS recency_days,
                    COUNT(DISTINCT si.name) AS frequency_value,
                    SUM(si.grand_total) AS monetary_value,
                    SUM(CASE WHEN si.is_return = 1 THEN 1 ELSE 0 END) AS return_refund_frequency,
                    CASE 
                        WHEN SUM(si.grand_total) > 0 
                        THEN (SUM(si.outstanding_amount) / SUM(si.grand_total)) * 100
                        ELSE 0
                    END AS credit_utilization_rate
                FROM `tabSales Invoice` si
                WHERE si.customer = %(customer)s
                    AND si.docstatus = 1
                GROUP BY si.customer
            """
            
            metrics_result = frappe.db.sql(metrics_query, {"customer": customer_id}, as_dict=True)
            
            if not metrics_result:
                # No invoice data - return low risk default
                return {
                    "churn_probability": 10.0,
                    "churn_status": "Low Risk",
                    "churn_risk_level": "Low",
                    "error": "No invoice history"
                }
            
            m = metrics_result[0]
            
            # Prepare features
            metrics = {
                "total_invoices": float(m.total_invoices or 0),
                "total_invoice_amount": float(m.total_invoice_amount or 0),
                "total_paid_amount": float(m.total_paid_amount or 0),
                "pending_ratio": float(m.pending_ratio or 0),
                "paid_ratio": float(m.paid_ratio or 0),
                "return_refund_frequency": float(m.return_refund_frequency or 0),
                "credit_utilization_rate": float(m.credit_utilization_rate or 0),
                "frequency_value": float(m.frequency_value or 0),
                "monetary_value": float(m.monetary_value or 0),
                "customer_group": customer_data.customer_group or "Unknown",
                "territory": customer_data.territory or "Unknown",
                "customer_type": customer_data.customer_type or "Company"
            }
        
        # Prepare features for model prediction
        features_dict = {
            'total_invoices': metrics.get('total_invoices', 0),
            'total_invoice_amount': metrics.get('total_invoice_amount', 0),
            'total_paid_amount': metrics.get('total_paid_amount', 0),
            'pending_ratio': metrics.get('pending_ratio', 0),
            'paid_ratio': metrics.get('paid_ratio', 0),
            'return_refund_frequency': metrics.get('return_refund_frequency', 0),
            'credit_utilization_rate': metrics.get('credit_utilization_rate', 0),
            'frequency_value': metrics.get('frequency_value', 0),
            'monetary_value': metrics.get('monetary_value', 0),
            'customer_group': metrics.get('customer_group', 'Unknown'),
            'territory': metrics.get('territory', 'Unknown'),
            'customer_type': metrics.get('customer_type', 'Company')
        }
        
        # Convert to DataFrame (model expects DataFrame)
        features_df = pd.DataFrame([features_dict])
        
        frappe.logger().info(f"[CHURN API] Features for {customer_id}: {features_dict}")
        
        # Predict probability
        churn_proba = churn_model.predict_proba(features_df)[0]
        
        # Get probability of churn (class 1)
        if len(churn_proba) >= 2:
            churn_probability = round(churn_proba[1] * 100, 2)
        else:
            churn_probability = round(churn_proba[0] * 100, 2)
        
        # Determine risk level and status
        if churn_probability >= 70:
            churn_status = "Critical Risk"
            churn_risk_level = "Critical"
        elif churn_probability >= 50:
            churn_status = "High Risk"
            churn_risk_level = "High"
        elif churn_probability >= 30:
            churn_status = "Moderate Risk"
            churn_risk_level = "Moderate"
        elif churn_probability >= 15:
            churn_status = "Low Risk"
            churn_risk_level = "Low"
        else:
            churn_status = "Very Low Risk"
            churn_risk_level = "Very Low"
        
        frappe.logger().info(f"[CHURN API SUCCESS] {customer_id}: {churn_probability}% - {churn_status}")
        
        return {
            "churn_probability": churn_probability,
            "churn_status": churn_status,
            "churn_risk_level": churn_risk_level,
            "features_used": features_dict
        }
        
    except Exception as e:
        frappe.log_error(
            message=f"Churn prediction API error for {customer_id}: {str(e)}\n\nTraceback: {frappe.get_traceback()}",
            title="Churn Prediction API Error"
        )
        return {
            "churn_probability": 0,
            "churn_status": "Unknown",
            "churn_risk_level": "Error",
            "error": str(e)
        }


@frappe.whitelist()
def test_model_loading() -> Dict:
    """Test all model loading to diagnose issues"""
    results = {}
    
    models_to_test = {
        "Payment Segment Model": MODEL_PATH,
        "Payment Scaler": SCALER_PATH,
        "Purchase Model": PURCHASE_MODEL_PATH,
        "Purchase Scaler": PURCHASE_SCALER_PATH,
        "Churn Model": frappe.get_app_path("ai_customer_analytics", "models", "customer_churn_pipeline.pkl"),
        "Risk Model": frappe.get_app_path("ai_customer_analytics", "models", "customer_risk_score_pipeline.pkl")
    }
    
    for name, path in models_to_test.items():
        try:
            exists = os.path.exists(path)
            model = load_pickle(path) if exists else None
            
            results[name] = {
                "path": path,
                "exists": exists,
                "loaded": model is not None,
                "has_predict": hasattr(model, 'predict') if model else False,
                "type": str(type(model)) if model else None
            }
        except Exception as e:
            results[name] = {
                "path": path,
                "error": str(e)
            }
    
    return results