import frappe
import subprocess
import sys
import os

def after_install():
    """
    This function is executed after the app is installed.
    It runs the install.sh script to install required Python packages.
    """
    # Get the path to the app's install.sh script
    app_path = frappe.get_app_path("ai_customer_analytics")
    script_path = os.path.join(app_path, "install.sh")
    
    # Get the pip executable from the current environment
    pip_executable = sys.executable.replace("python", "pip")
    
    # Check if the script exists and is executable
    if os.path.exists(script_path) and os.access(script_path, os.X_OK):
        try:
            # Run the script with the correct pip
            subprocess.check_call([script_path, pip_executable],
                                  stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE)
            frappe.db.commit()
            frappe.msgprint("Successfully installed Python dependencies for AI Customer Analytics.")
        except subprocess.CalledProcessError as e:
            frappe.log_error(f"Failed to install dependencies: {e.stderr.decode()}",
                             "AI Customer Analytics Installation")
            frappe.msgprint("Failed to install Python dependencies. Please check the logs for details.")
    else:
        frappe.log_error("install.sh script not found or not executable.",
                         "AI Customer Analytics Installation")
        frappe.msgprint("install.sh script not found or not executable.")
