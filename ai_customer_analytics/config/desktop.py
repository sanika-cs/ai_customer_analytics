from frappe import _

def get_data():
    return [
        {
            "module_name": "AI Customer Analytics",
            "color": "grey",
            "icon": "octicon octicon-graph",
            "type": "module",
            "label": _("AI Customer Analytics"),
            "category": "Domains",
            "onboard_present": 1,
            "description": "Customer payment behavior analysis and segmentation"
        }
    ]
