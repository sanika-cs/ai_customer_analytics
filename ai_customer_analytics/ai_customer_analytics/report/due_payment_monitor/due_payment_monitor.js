// Copyright (c) 2025, TBO and contributors
// For license information, please see license.txt

frappe.query_reports["Due Payment Monitor"] = {
	"filters": [
		{
			fieldname: "from_date",
			label: __("From Due Date"),
			fieldtype: "Date",
			default: frappe.datetime.add_months(frappe.datetime.get_today(), -1)
		},
		{
			fieldname: "to_date",
			label: __("To Due Date"),
			fieldtype: "Date",
			default: frappe.datetime.add_months(frappe.datetime.get_today(), 1)
		},
		{
			fieldname: "customer",
			label: __("Customer"),
			fieldtype: "Link",
			options: "Customer"
		},
		{
			fieldname: "territory",
			label: __("Territory"),
			fieldtype: "Link",
			options: "Territory"
		},
		{
			fieldname: "customer_group",
			label: __("Customer Group"),
			fieldtype: "Link",
			options: "Customer Group"
		},
		{
			fieldname: "status",
			label: __("Payment Status"),
			fieldtype: "Select",
			options: [
				"",
				"Safe",
				"Near Due",
				"Overdue",
				"Critical",
				"At Risk"
			]
		},
		{
			fieldname: "payment_segment",
			label: __("Payment Segment"),
			fieldtype: "Select",
			options: [
				"",
				"Prompt Payers (Low Risk)",
				"Chronic Late Payers (High Risk)",
				"High-Value – Medium Risk",
				"Defaulters / Inactive Customers",
				"Occasional Late Payers (Medium Risk)"
			]
		}
	],
	
	"formatter": function(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		
		// Style Payment Status column
		if (column.fieldname === "status" && data && data.status) {
			const statusStyles = {
				"At Risk": {
					bg: "#8b0000",
					color: "white",
					icon: "⚠️"
				},
				"Critical": {
					bg: "#dc3545",
					color: "white",
					icon: "❗"
				},
				"Overdue": {
					bg: "#f56565",
					color: "white",
					icon: "🔴"
				},
				"Near Due": {
					bg: "#ffc107",
					color: "#856404",
					icon: "⏰"
				},
				"Safe": {
					bg: "#28a745",
					color: "white",
					icon: "✅"
				}
			};
			
			const style = statusStyles[data.status];
			if (style) {
				value = `<span style="display: inline-block; background-color: ${style.bg}; color: ${style.color}; font-weight: bold; padding: 5px 12px; border-radius: 4px; font-size: 12px; white-space: nowrap;">
					${style.icon} ${data.status}
				</span>`;
			}
		}
		
		// Style Payment Segment column
		if (column.fieldname === "payment_segment" && data && data.payment_segment) {
			const segmentColors = {
				"Prompt Payers (Low Risk)": "#28a745",
				"High-Value – Medium Risk": "#17a2b8",
				"Occasional Late Payers (Medium Risk)": "#ffc107",
				"Chronic Late Payers (High Risk)": "#fd7e14",
				"Defaulters / Inactive Customers": "#dc3545"
			};
			
			const color = segmentColors[data.payment_segment] || "#6c757d";
			value = `<span style="color: ${color}; font-weight: 600; font-size: 12px;">${data.payment_segment}</span>`;
		}
		
		// Style Overdue Days column
		if (column.fieldname === "overdue_days" && data) {
			const days = data.overdue_days || 0;
			let color = "#666";
			let weight = "normal";
			
			if (days >= 90) {
				color = "#8b0000";
				weight = "bold";
			} else if (days >= 60) {
				color = "#dc3545";
				weight = "bold";
			} else if (days >= 30) {
				color = "#f56565";
				weight = "bold";
			} else if (days > 0) {
				color = "#ffc107";
				weight = "600";
			}
			
			value = `<span style="color: ${color}; font-weight: ${weight}; font-size: 13px;">${days}</span>`;
		}
		
		// Style Pending Amount column
		if (column.fieldname === "pending_amount" && data && data.pending_amount) {
			let color = "#2c3e50";
			if (data.pending_amount >= 100000) {
				color = "#dc3545";
			} else if (data.pending_amount >= 50000) {
				color = "#fd7e14";
			}
			value = `<span style="color: ${color}; font-weight: 600;">${value}</span>`;
		}
		
		// Style Customer Name - make it bold
		if (column.fieldname === "customer_name") {
			value = `<span style="font-weight: 600; color: #2c3e50;">${value}</span>`;
		}
		
		return value;
	},
	
	"onload": function(report) {
		// Add custom buttons
		report.page.add_inner_button(__("Export to Excel"), function() {
			frappe.tools.downloadify(report.get_report_data(), null, report);
		});
		
		report.page.add_inner_button(__("Refresh ML Segments"), function() {
			frappe.msgprint({
				title: __("Refresh ML Segments"),
				message: __("This will re-predict payment segments for all customers. Continue?"),
				primary_action: {
					label: __("Yes, Refresh"),
					action: function() {
						frappe.call({
							method: "ai_customer_analytics.api.model_api.bulk_predict_segments",
							callback: function(r) {
								frappe.show_alert({
									message: __("ML segments refreshed successfully"),
									indicator: "green"
								}, 5);
								report.refresh();
							}
						});
					}
				}
			});
		});
	},
	
	"after_datatable_render": function(datatable) {
		// Add custom styling to the report
		if (datatable && datatable.wrapper) {
			// Style the report title
			const reportTitle = datatable.wrapper.closest('.page-content').querySelector('.page-title h3');
			if (reportTitle) {
				reportTitle.style.color = '#2c3e50';
				reportTitle.style.fontWeight = '600';
			}
			
			// Add custom CSS for better table appearance
			const style = document.createElement('style');
			style.textContent = `
				.datatable .dt-cell {
					padding: 0px 8px !important;
					vertical-align: middle !important;
				}
				
				.datatable .dt-cell__content {
					line-height: 1.4 !important;
				}
				
				.datatable .dt-row:hover {
					background-color: #f8f9fa !important;
				}
				
				.datatable .dt-scrollable {
					border: 1px solid #dee2e6;
					border-radius: 4px;
				}
				
				.datatable .dt-header {
					background-color: #f8f9fa !important;
					font-weight: 600 !important;
					color: #495057 !important;
					border-bottom: 2px solid #dee2e6 !important;
				}
				
				.report-summary {
					margin-bottom: 15px;
					padding: 15px;
					background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
					border-radius: 8px;
					box-shadow: 0 2px 8px rgba(0,0,0,0.1);
				}
				
				.report-summary .summary-item {
					color: white;
					padding: 10px;
					text-align: center;
				}
				
				.report-summary .summary-value {
					font-size: 24px;
					font-weight: bold;
					padding-top: 1px;
				}
				
				.report-summary .summary-label {
					font-size: 12px;
					opacity: 0.9;
					text-transform: uppercase;
					margin-top: 5px;
				}

				.dt-instance-1 .dt-cell {
    				height: 68px;
				}
			`;
			document.head.appendChild(style);
		}
		
		// Render enhanced chart
		if (datatable && datatable.datamanager && datatable.datamanager.data) {
			const data = datatable.datamanager.data;
			
			// Count customers by status
			const statusCounts = {};
			data.forEach(row => {
				// Get status from correct column index (column 6)
				let status = row[6]?.content || row[6] || "Unknown";
				if (typeof status === 'string') {
					status = status.replace(/<[^>]*>/g, '').replace(/[⚠️❗🔴⏰✅]/g, '').trim();
				}
				statusCounts[status] = (statusCounts[status] || 0) + 1;
			});
			
			// Sort by severity
			const statusOrder = ["At Risk", "Critical", "Overdue", "Near Due", "Safe"];
			const labels = statusOrder.filter(s => statusCounts[s]);
			const values = labels.map(s => statusCounts[s]);
			
			// Color mapping
			const colorMap = {
				"At Risk": "#8b0000",
				"Critical": "#dc3545",
				"Overdue": "#f56565",
				"Near Due": "#ffc107",
				"Safe": "#28a745"
			};
			const colors = labels.map(l => colorMap[l] || "#1E88E5");
			
			// Create chart container
			let chartContainer = document.querySelector('.due-payment-chart');
			if (!chartContainer) {
				chartContainer = document.createElement('div');
				chartContainer.className = 'due-payment-chart';
				chartContainer.style.marginTop = '20px';
				chartContainer.style.marginBottom = '20px';
				chartContainer.style.padding = '20px';
				chartContainer.style.background = 'white';
				chartContainer.style.borderRadius = '8px';
				chartContainer.style.boxShadow = '0 2px 8px rgba(0,0,0,0.1)';
				datatable.wrapper.parentElement.insertBefore(chartContainer, datatable.wrapper);
			}
			
			// Clear and render chart
			chartContainer.innerHTML = '';
			
			if (labels.length > 0) {
				new frappe.Chart(chartContainer, {
					title: "Payment Status Distribution",
					data: {
						labels: labels,
						datasets: [{
							name: "Customers",
							values: values
						}]
					},
					type: 'bar',
					height: 300,
					colors: colors,
					barOptions: {
						spaceRatio: 0.3
					},
					tooltipOptions: {
						formatTooltipY: d => d + " customers"
					}
				});
			}
		}
	}
};