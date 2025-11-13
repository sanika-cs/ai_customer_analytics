# AI Customer Analytics Reports

This module provides two powerful reports for customer analysis and payment monitoring with integrated ML predictions.

---

## 📊 Report 1: Customer 360 Performance

**Type:** Script Report (Python-based with ML Integration)  
**Purpose:** ML-focused analytical report for deep insights into customer behavior and profitability

### What It Does
Provides comprehensive customer intelligence with machine learning predictions for strategic decision-making:
- **ML Predictions:** Payment segment, purchase segment, churn risk level (powered by AI models)
- **Customer Details:** Name, Group, Territory
- **Financial Metrics:** Total sales, invoice count, average invoice value, pending amount
- **Behavioral Metrics:** Last purchase date, recency (days since last purchase)
- **Payment Metrics:** Overdue invoices count, average overdue days
- **Profitability Analysis:** Real-time profitability segment calculation based on revenue, COGS, and payment behavior

### Key Features
✅ **ML-Powered Insights:** Real-time predictions for payment behavior, purchase patterns, and churn risk  
✅ **Profitability Calculation:** Automated profit = (Net Revenue - COGS) - Overdue Penalty  
✅ **5 Profitability Segments:** Profitable, Profitable but Risky, Standard, Non-Profitable, High Risk  
✅ **Color-Coded Display:** Green for good, yellow for caution, red for risk  
✅ **4 Interactive Charts:** Bar charts for segment distributions + pie chart for churn status  
✅ **Post-Filtering:** Filter by ML predictions after computation  

### ML Prediction Categories

**Payment Segments:**
- Excellent Payer (Green)
- Good Payer
- Average Payer
- Poor Payer
- High Risk Payer (Red)

**Purchase Segments:**
- High Value Customer
- Regular Customer
- Occasional Customer
- Low Value Customer
- Dormant Customer

**Churn Risk Levels:**
- Low Risk (Green)
- Medium Risk (Yellow)
- High Risk (Red)

**Profitability Segments:**
- Profitable (Green)
- Profitable but Risky (Orange)
- Standard (Yellow)
- Non-Profitable (Red)
- High Risk (Dark Red)

### Filters Available
- **Customer:** Filter by specific customer
- **Customer Group:** Filter by customer group
- **Territory:** Filter by territory
- **Payment Segment:** Filter by ML payment prediction
- **Purchase Segment:** Filter by ML purchase prediction
- **Profitability Segment:** Filter by profit classification
- **Churn Risk Level:** Filter by churn prediction

### Interactive Charts
1. **Payment Segment Distribution** - Bar chart showing customer count per payment segment
2. **Purchase Segment Distribution** - Bar chart showing customer count per purchase segment
3. **Profitability Segment Distribution** - Bar chart showing customer count per profitability level
4. **Churn Risk Distribution** - Pie chart showing risk level breakdown

### How to Use
1. Go to **Reports** → **Customer 360 Performance**
2. Click **Refresh** to generate report with ML predictions (computation takes 5-10 seconds)
3. Apply filters to narrow down specific segments
4. Review color-coded metrics for quick insights
5. Use **Generate Analytics for All** button to create AI Customer Analytics docs for batch processing

### Use Cases
- **Strategic Planning:** Identify high-value vs. at-risk customers using ML predictions
- **Churn Prevention:** Target high churn risk customers with retention campaigns
- **Credit Management:** Adjust credit limits based on payment segment predictions
- **Sales Prioritization:** Focus on profitable customers vs. resource-draining accounts
- **Executive Dashboards:** ML-driven customer portfolio health overview

### Sample Insights
- "50 customers predicted as 'High Risk Payer' - tighten credit terms"
- "30 'High Value Customer' + 'High Churn Risk' - immediate retention action needed"
- "20 customers in 'Non-Profitable' segment despite high sales - investigate COGS"

---

## 💳 Report 2: Due Payment Monitor

**Type:** Script Report (Python-based with ML Integration)  
**Purpose:** Operational payment tracking with ML payment segment predictions and status-based prioritization

### What It Does
Provides real-time payment status monitoring with machine learning insights for collections optimization:
- **5-Level Status System:** AI-driven prioritization based on due date proximity
- **ML Payment Segments:** Predicts customer payment behavior for proactive management
- **Aggregated View:** Customer-level aggregation (not invoice-level)
- **Action-Oriented:** Focuses on who needs attention, not just what's overdue

### Status Classification

| Status | Condition | Priority | Color |
|--------|-----------|----------|-------|
| ☠️ At Risk | Overdue > 60-90 days | Highest | Dark Red |
| ❗ Critical | Overdue > 30 days | High | Red |
| 🔴 Overdue | Due date passed | Medium | Light Red |
| 🟡 Near Due | 1-15 days until due | Low | Yellow |
| 💚 Safe | Due > 15 days away | Monitoring | Green |

### Key Features
✅ **ML Payment Segment:** Real-time prediction using `predict_customer_segment()` from model_api  
✅ **Smart Status Logic:** Days-based calculation for accurate prioritization  
✅ **Customer Aggregation:** One row per customer (not per invoice)  
✅ **Color-Coded Display:** Visual indicators for quick scanning  
✅ **Interactive Bar Chart:** Status distribution visualization  
✅ **Flexible Date Range:** Filter by due date window  

### Columns
1. **Customer** - Customer ID (clickable link)
2. **Customer Name** - Full customer name
3. **Customer Group** - Customer group classification
4. **Territory** - Geographical territory
5. **Status** - Color-coded status badge with emoji
6. **Payment Segment** - ML prediction (Excellent/Good/Average/Poor/High Risk Payer)
7. **Pending Amount** - Total outstanding amount (currency formatted)
8. **Overdue Days** - Days past earliest due date (0 if not overdue, color-coded)

### Filters Available
- **From Due Date:** Start of due date range (default: 1 month ago)
- **To Due Date:** End of due date range (default: 1 month ahead)
- **Customer:** Filter by specific customer
- **Territory:** Filter by territory
- **Customer Group:** Filter by customer group
- **Payment Status:** Filter by status (Safe/Near Due/Overdue/Critical/At Risk)
- **Payment Segment:** Filter by ML segment (Excellent/Good/Average/Poor/High Risk Payer)

### Interactive Chart
**Payment Status Distribution (Bar Chart)**
- X-axis: Status categories (At Risk → Critical → Overdue → Near Due → Safe)
- Y-axis: Customer count
- Colors: Gradient from dark red (critical) to green (safe)
- Height: 280px with 0.5 space ratio for clear visibility

### How to Use
1. Go to **Reports** → **Due Payment Monitor**
2. Adjust date range (default shows 1 month before and after today)
3. Apply filters for specific segments or statuses
4. Click **Refresh** to generate report
5. Review color-coded results:
   - **☠️ At Risk (Dark Red):** Customers with 60-90+ days overdue - urgent legal/write-off consideration
   - **❗ Critical (Red):** Customers with 30+ days overdue - escalate to senior management
   - **🔴 Overdue (Light Red):** Payments past due - immediate collection action required
   - **🟡 Near Due (Yellow):** 1-15 days until due - proactive reminder calls
   - **💚 Safe (Green):** 15+ days until due - monitoring only

### Use Cases
- **Daily Collections:** Prioritize "At Risk" and "Critical" customers for immediate action
- **Proactive Management:** Target "Near Due" customers to prevent future overdue
- **ML Insights:** Cross-reference payment status with ML segment predictions
- **Resource Allocation:** Assign collection agents based on customer payment segments
- **Risk Assessment:** Identify "High Risk Payer" + "At Risk" status for credit limit review
- **Cash Flow Forecasting:** Monitor "Safe" status customers for expected payment timeline

### ML Integration Example
**Scenario:** Customer shows "Critical" status (30+ days overdue)
- If Payment Segment = "Excellent Payer" → Unusual behavior, investigate payment issues
- If Payment Segment = "Poor Payer" → Expected pattern, escalate collection
- If Payment Segment = "High Risk Payer" → Stop credit, consider legal action

### Calculation Logic
```python
# Status determination based on days difference
days_diff = date_diff(today, earliest_due_date)

if days_diff >= 90:
    status = "At Risk"      # 90+ days overdue
elif days_diff >= 60:
    status = "At Risk"      # 60-89 days overdue
elif days_diff > 30:
    status = "Critical"     # 31-59 days overdue
elif days_diff > 0:
    status = "Overdue"      # 1-30 days overdue
elif days_diff >= -15:
    status = "Near Due"     # Due within 1-15 days
else:
    status = "Safe"         # Due in 16+ days
```

### Sample Workflows

#### Daily Collections Routine
1. Open **Due Payment Monitor**
2. Filter: `Status = At Risk` or `Status = Critical`
3. Sort by **Pending Amount** (highest first)
4. Cross-check **Payment Segment** for prioritization
5. Call top priority customers immediately

#### Proactive Payment Management
1. Open **Due Payment Monitor**
2. Filter: `Status = Near Due`, `Payment Segment = Average Payer`
3. Send courtesy reminder emails
4. Schedule follow-up calls 2-3 days before due date

#### ML-Driven Risk Analysis
1. Open **Due Payment Monitor**
2. Filter: `Payment Segment = High Risk Payer`
3. Review all statuses for this segment
4. Tighten credit limits or move to COD terms

---

## 📂 File Structure

```
ai_customer_analytics/report/
├── __init__.py
├── customer_360_performance/
│   ├── __init__.py
│   ├── customer_360_performance.py      # Python logic for calculations
│   ├── customer_360_performance.json    # Report metadata
│   └── customer_360_performance.js      # Filters and formatting
└── due_payment_monitor/
    ├── __init__.py
    ├── due_payment_monitor.py           # SQL query and helpers
    ├── due_payment_monitor.json         # Report metadata
    └── due_payment_monitor.js           # Filters and actions
```

---

## 🚀 Installation & Setup

### 1. Restart Bench
After creating the reports, restart your bench to load them:
```bash
cd /Users/sanikacs/frappe-bench
bench restart
```

### 2. Clear Cache (if reports don't appear)
```bash
bench clear-cache
bench clear-website-cache
```

### 3. Verify Reports
1. Login to your Frappe site
2. Go to **Home** → **Reports**
3. Search for:
   - **Customer 360 Performance**
   - **Due Payment Monitor**

### 4. Set Permissions
Reports are available to:
- System Manager
- Sales Manager
- Sales User
- Accounts Manager
- Accounts User

To customize permissions, edit the `roles` section in the `.json` files.

---

## 🎯 Key Differences Between Reports

| Feature | Customer 360 Performance | Due Payment Monitor |
|---------|-------------------------|-------------------|
| **Type** | Script Report (Python) | Query Report (SQL) |
| **Purpose** | Strategic analysis | Operational tracking |
| **Update Frequency** | Weekly/Monthly | Daily/Real-time |
| **User Persona** | Managers, Executives | Collections team, AR staff |
| **Complexity** | High (multi-table joins, calculations) | Medium (focused query) |
| **Action Items** | Review strategy, adjust credit policy | Call customers, send reminders |
| **Time Range** | Historical (12+ months) | Current (today + 7 days) |
| **Performance** | Slower (complex calculations) | Fast (optimized SQL) |

---

## 💡 Tips & Best Practices

### Customer 360 Performance
- Run monthly to track customer profitability trends
- Export to Excel for board presentations
- Use "Risk Level" to prioritize account manager interventions
- Compare "Total Sales" vs "Gross Profit" to identify margin erosion
- Filter by negative profit margin to find problematic accounts

### Due Payment Monitor
- Check daily at start of business day
- Set **Upcoming Days = 3** for urgent follow-up list
- Use **Min Outstanding** filter to focus on high-value invoices
- Export CSV and import into CRM for automated calling campaigns
- Track "Days Overdue" metric to measure collections effectiveness

---

## 🔧 Customization

### Add Custom Columns
Edit the `get_columns()` function in the Python file:
```python
{
    "fieldname": "custom_field",
    "label": _("Custom Label"),
    "fieldtype": "Data",
    "width": 120
}
```

### Modify Risk Scoring
Edit `determine_risk_level()` in `customer_360_performance.py`:
```python
if outstanding_ratio > 50:
    risk_score += 3  # Adjust weighting
```

### Change Email Template
Edit `send_payment_reminders()` in `due_payment_monitor.py` to customize the email message.

---

## 📞 Support & Troubleshooting

### Reports Not Showing?
```bash
bench migrate
bench clear-cache
bench restart
```

### Permission Denied?
Check user roles in the `.json` file and ensure your user has the required role.

### Slow Performance?
- Add database indexes on frequently filtered columns
- Reduce date range in filters
- For Customer 360, consider running during off-peak hours

---

## 📈 Future Enhancements

Potential additions:
- [ ] **Chart visualizations** in Customer 360 report
- [ ] **Bulk SMS reminders** in Due Payment Monitor
- [ ] **ML-based payment prediction** integration
- [ ] **Automated email scheduling** for payment reminders
- [ ] **Dashboard widgets** for quick KPI view

---

**Created:** November 12, 2025  
**Version:** 1.0  
**Module:** AI Customer Analytics
