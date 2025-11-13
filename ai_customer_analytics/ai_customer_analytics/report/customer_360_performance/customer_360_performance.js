// Copyright (c) 2025, TBO and contributors
// For license information, please see license.txt

frappe.query_reports["Customer 360 Performance"] = {
	"filters": [
		{
			"fieldname": "customer",
			"label": __("Customer"),
			"fieldtype": "Link",
			"options": "Customer"
		},
		{
			"fieldname": "customer_group",
			"label": __("Customer Group"),
			"fieldtype": "Link",
			"options": "Customer Group"
		},
		{
			"fieldname": "territory",
			"label": __("Territory"),
			"fieldtype": "Link",
			"options": "Territory"
		},
		{
			"fieldname": "payment_segment",
			"label": __("Payment Segment"),
			"fieldtype": "Select",
			"options": [
				"",
				"Prompt Payers (Low Risk)",
				"Chronic Late Payers (High Risk)",
				"High-Value – Medium Risk",
				"Defaulters / Inactive Customers",
				"Occasional Late Payers (Medium Risk)"
			]
		},
		{
			"fieldname": "purchase_segment",
			"label": __("Purchase Segment"),
			"fieldtype": "Select",
			"options": [
				"",
				"Potential Loyal",
				"Low-Value / Occasional",
				"At-Risk",
				"Loyal / VIP",
				"Lost Customers"
			]
		},
		{
			"fieldname": "profitability_segment",
			"label": __("Profitability"),
			"fieldtype": "Select",
			"options": [
				"",
				"Profitable",
				"Profitable but Risky",
				"Non-Profitable",
				"High Risk",
				"Standard"
			]
		},
		{
			"fieldname": "churn_risk_level",
			"label": __("Churn Risk Level"),
			"fieldtype": "Select",
			"options": [
				"",
				"Low Risk",
				"Medium Risk",
				"High Risk"
			]
		}
	],
	
	"formatter": function(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		
		// Color-code payment segments
		if (column.fieldname == "payment_segment" && data) {
			if (data.payment_segment.includes("Prompt Payers")) {
				value = `<span style="color: green; font-weight: bold;">${data.payment_segment}</span>`;
			} else if (data.payment_segment.includes("Chronic Late") || data.payment_segment.includes("Defaulters")) {
				value = `<span style="color: red; font-weight: bold;">${data.payment_segment}</span>`;
			} else if (data.payment_segment.includes("Medium Risk")) {
				value = `<span style="color: orange; font-weight: bold;">${data.payment_segment}</span>`;
			} else if (data.payment_segment.includes("High-Value")) {
				value = `<span style="color: #FF8C00; font-weight: bold;">${data.payment_segment}</span>`;
			}
		}
		
		// Color-code purchase segments
		if (column.fieldname == "purchase_segment" && data) {
			if (data.purchase_segment.includes("Loyal") || data.purchase_segment.includes("VIP")) {
				value = `<span style="color: green; font-weight: bold;">${data.purchase_segment}</span>`;
			} else if (data.purchase_segment.includes("Lost") || data.purchase_segment.includes("At-Risk")) {
				value = `<span style="color: red; font-weight: bold;">${data.purchase_segment}</span>`;
			} else if (data.purchase_segment.includes("Low-Value")) {
				value = `<span style="color: orange;">${data.purchase_segment}</span>`;
			}
		}
		
		// Color-code profitability
		if (column.fieldname == "profitability_segment" && data) {
			if (data.profitability_segment === "Profitable") {
				value = `<span style="color: green; font-weight: bold;">${data.profitability_segment}</span>`;
			} else if (data.profitability_segment === "Non-Profitable" || data.profitability_segment === "High Risk") {
				value = `<span style="color: red; font-weight: bold;">${data.profitability_segment}</span>`;
			} else if (data.profitability_segment === "Profitable but Risky") {
				value = `<span style="color: orange; font-weight: bold;">${data.profitability_segment}</span>`;
			}
		}
		
		// Color-code churn risk
		if (column.fieldname == "churn_risk_level" && data) {
			if (data.churn_risk_level === "High Risk") {
				value = `<span style="color: white; background-color: red; padding: 3px 8px; border-radius: 3px; font-weight: bold;">${data.churn_risk_level}</span>`;
			} else if (data.churn_risk_level === "Medium Risk") {
				value = `<span style="color: white; background-color: orange; padding: 3px 8px; border-radius: 3px; font-weight: bold;">${data.churn_risk_level}</span>`;
			} else if (data.churn_risk_level === "Low Risk") {
				value = `<span style="color: white; background-color: green; padding: 3px 8px; border-radius: 3px;">${data.churn_risk_level}</span>`;
			}
		}
		
		// Highlight high overdue days
		if (column.fieldname == "overdue_days" && data && data.overdue_days > 0) {
			if (data.overdue_days > 30) {
				value = `<span style="color: red; font-weight: bold;">${value}</span>`;
			} else if (data.overdue_days > 15) {
				value = `<span style="color: orange; font-weight: bold;">${value}</span>`;
			}
		}
		
		return value;
	},
	
	"onload": function(report) {
		// Add refresh button
		report.page.add_inner_button(__("Generate Analytics for All"), function() {
			frappe.confirm(
				__("This will run ML predictions on all customers. This may take several minutes. Continue?"),
				function() {
					frappe.call({
						method: "ai_customer_analytics.ai_customer_analytics.doctype.ai_customer_analytics.ai_customer_analytics.bulk_generate_analytics",
						args: {
							limit: 1000
						},
						callback: function(r) {
							if (r.message) {
								frappe.msgprint({
									title: __("Bulk Analytics Complete"),
									message: __(`Successfully generated: ${r.message.success}<br>Failed: ${r.message.failed}`),
									indicator: "green"
								});
								report.refresh();
							}
						}
					});
				}
			);
		});
	},
	
	"after_datatable_render": function(datatable) {
		// Add custom charts after report loads
		const report_data = frappe.query_report.data;
		
		if (!report_data || report_data.length === 0) {
			return;
		}
		
		// Prepare chart data
		const payment_segments = {};
		const purchase_segments = {};
		const profitability_segments = {};
		const churn_levels = {};
		
		report_data.forEach(row => {
			// Count payment segments
			const payment_seg = row.payment_segment || "Unknown";
			payment_segments[payment_seg] = (payment_segments[payment_seg] || 0) + 1;
			
			// Count purchase segments
			const purchase_seg = row.purchase_segment || "Unknown";
			purchase_segments[purchase_seg] = (purchase_segments[purchase_seg] || 0) + 1;
			
			// Count profitability segments
			const profit_seg = row.profitability_segment || "Unknown";
			profitability_segments[profit_seg] = (profitability_segments[profit_seg] || 0) + 1;
			
			// Count churn levels
			const churn = row.churn_risk_level || "Unknown";
			churn_levels[churn] = (churn_levels[churn] || 0) + 1;
		});
		
		// Remove existing charts
		$('.chart-container').remove();
		
		// Create chart container
		const chart_area = $('<div class="chart-container" style="margin: 20px 0; display: grid; grid-template-columns: 1fr 1fr; gap: 20px;"></div>');
		$(frappe.query_report.$report).prepend(chart_area);
		
		// Chart 1: Payment Segment Distribution (Bar)
		const payment_chart_wrapper = $('<div style="background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"><h4 style="margin-bottom: 15px;">Payment Segment Distribution</h4><div id="payment_segment_chart"></div></div>');
		chart_area.append(payment_chart_wrapper);
		
		new frappe.Chart("#payment_segment_chart", {
			data: {
				labels: Object.keys(payment_segments),
				datasets: [{
					name: "Customers",
					values: Object.values(payment_segments)
				}]
			},
			type: 'bar',
			height: 250,
			colors: ['#7CD6FD']
		});
		
		// Chart 2: Purchase Segment Distribution (Bar)
		const purchase_chart_wrapper = $('<div style="background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"><h4 style="margin-bottom: 15px;">Purchase Segment Distribution</h4><div id="purchase_segment_chart"></div></div>');
		chart_area.append(purchase_chart_wrapper);
		
		new frappe.Chart("#purchase_segment_chart", {
			data: {
				labels: Object.keys(purchase_segments),
				datasets: [{
					name: "Customers",
					values: Object.values(purchase_segments)
				}]
			},
			type: 'bar',
			height: 250,
			colors: ['#743ee2']
		});
		
		// Chart 3: Profitability Distribution (Bar)
		const profit_chart_wrapper = $('<div style="background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"><h4 style="margin-bottom: 15px;">Profitability Segment Distribution</h4><div id="profitability_chart"></div></div>');
		chart_area.append(profit_chart_wrapper);
		
		new frappe.Chart("#profitability_chart", {
			data: {
				labels: Object.keys(profitability_segments),
				datasets: [{
					name: "Customers",
					values: Object.values(profitability_segments)
				}]
			},
			type: 'bar',
			height: 250,
			colors: ['#5e64ff']
		});
		
		// Chart 4: Churn Risk Distribution (Pie)
		const churn_chart_wrapper = $('<div style="background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"><h4 style="margin-bottom: 15px;">Churn Risk Distribution</h4><div id="churn_risk_chart"></div></div>');
		chart_area.append(churn_chart_wrapper);
		
		new frappe.Chart("#churn_risk_chart", {
			data: {
				labels: Object.keys(churn_levels),
				datasets: [{
					name: "Customers",
					values: Object.values(churn_levels)
				}]
			},
			type: 'pie',
			height: 250,
			colors: ['#28a745', '#ffc107', '#dc3545', '#6c757d']
		});
	}
};

