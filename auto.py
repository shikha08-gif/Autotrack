import json
import re
import math
from datetime import datetime

from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich import box
from rich.align import Align

try:
    import matplotlib.pyplot as mpl_plt
    from matplotlib.ticker import FuncFormatter, MaxNLocator
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    mpl_plt = None
    FuncFormatter = None
    MaxNLocator = None
    MATPLOTLIB_AVAILABLE = False

console = Console(color_system="auto", highlight=False)

def show(*values, **kwargs):
    """Print terminal output using consistent colours across the application."""
    text = " ".join(str(value) for value in values)
    stripped = text.strip()
    lower = stripped.lower()

    if not stripped:
        style = "white"
    elif any(word in lower for word in ("successfully", "saved successfully", "added successfully", "removed successfully")):
        style = "bold green"
    elif lower.startswith("no ") and "found" in lower:
        style = "yellow"
    elif any(word in lower for word in ("invalid", "error", "not found", "cannot", "must be", "greater than zero", "cannot be empty")):
        style = "bold red"
    elif any(word in lower for word in ("warning", "expiring", "cancelled", "please ensure", "already exists")):
        style = "bold yellow"
    elif re.fullmatch(r"[=\-─━]+", stripped):
        style = "bright_blue"
    elif stripped.isupper() and len(stripped) <= 60:
        style = "bold cyan"
    elif re.match(r"^\s*[0-9]+\.\s+", text):
        style = "bold yellow"
    elif any(stripped.startswith(label) for label in ("Total ", "Grand Total", "TOTAL ")):
        style = "bold green"
    elif any(stripped.startswith(label) for label in (
        "Vehicle", "Registration", "Date Added", "Quantity", "Cost",
        "Expense", "Document Type", "Document Number", "Expiry Date",
        "Repair Type", "Mileage", "Fuel", "Servicing", "Maintenance"
    )):
        style = "bold bright_cyan"
    else:
        style = "white"

    console.print(*values, style=style, **kwargs)

def ask(prompt=""):
    """Display every input prompt in yellow for clear visibility in CMD."""
    return console.input(f"[bold yellow]{prompt}[/bold yellow]")


def make_table(title, columns):
    """Create a full-width table with a coordinated, shaded colour theme."""
    table = Table(
        title=f"[bold bright_cyan]{title}[/bold bright_cyan]",
        box=box.ROUNDED,
        border_style="bright_cyan",
        header_style="bold white on #087E8B",
        row_styles=["on #102A43", "on #17324D"],
        show_lines=True,
        expand=True,
        width=max(40, console.size.width - 2),
        padding=(0, 1)
    )
    for column_name, justify in columns:
        name = column_name.lower()
        if any(word in name for word in ("amount", "cost", "value", "total")):
            column_style = "bold bright_green"
        elif any(word in name for word in ("option", "no.")):
            column_style = "bold bright_yellow"
        else:
            column_style = "white"
        table.add_column(
            column_name, justify=justify, overflow="fold", style=column_style
        )
    return table


def show_menu(title, options):
    """Display menu choices in a full-width table."""
    table = make_table(title, [("Option", "center"), ("Action", "left")])
    for option, action in options:
        table.add_row(f"[bold yellow]{option}[/bold yellow]", action)
    console.print(table)


def get_document_alert(vehicle):
    """Show a single no-documents message only when none are added.

    If some required documents exist, report the missing document types together
    and continue checking expiry dates for documents that have been added.
    """
    required_documents = ("RC", "Driving License", "PUC")
    documents = vehicle.get("documents", {})
    if not isinstance(documents, dict):
        documents = {}

    # Treat a document as added when its expected entry is a non-empty dictionary.
    added_documents = {
        document_type: documents.get(document_type)
        for document_type in required_documents
        if isinstance(documents.get(document_type), dict)
        and bool(documents.get(document_type))
    }

    if not added_documents:
        return "[bold red]No Documents added[/bold red]"

    missing_documents = [
        document_type for document_type in required_documents
        if document_type not in added_documents
    ]

    today = datetime.now().date()
    alerts = []

    # Keep missing-document information compact instead of showing one row per
    # missing document. A partially documented vehicle is not labelled as having
    # no documents at all.
    if missing_documents:
        alerts.append(
            "[bold yellow]DOCUMENTS NOT ADDED: "
            + ", ".join(missing_documents)
            + "[/bold yellow]"
        )

    for document_type, details in added_documents.items():
        document_number = str(details.get("number", "")).strip()
        expiry_text = str(details.get("expiry_date", "")).strip()

        if not document_number:
            alerts.append(
                f"[bold red]{document_type}: DOCUMENT NUMBER MISSING[/bold red]"
            )

        if not expiry_text:
            alerts.append(
                f"[bold red]{document_type}: EXPIRY DATE MISSING[/bold red]"
            )
            continue

        try:
            expiry_date = datetime.strptime(expiry_text, "%d-%m-%Y").date()
            days_left = (expiry_date - today).days

            if days_left < 0:
                alerts.append(
                    f"[bold red]{document_type}: EXPIRED "
                    f"({abs(days_left)} DAY(S) AGO)[/bold red]"
                )
            elif days_left == 0:
                alerts.append(f"[bold red]{document_type}: EXPIRES TODAY[/bold red]")
            elif days_left <= 30:
                alerts.append(
                    f"[bold yellow]{document_type}: EXPIRING IN "
                    f"{days_left} DAY(S)[/bold yellow]"
                )
        except ValueError:
            alerts.append(
                f"[bold red]{document_type}: INVALID EXPIRY DATE - CHECK FORMAT[/bold red]"
            )

    return "\n".join(alerts) if alerts else "-"


class VehicleManager:
    def __init__(self):
        try:

            with open("vehicles.json", "r") as json_file:
                self.vehicles = json.load(json_file)
        except FileNotFoundError:
            self.vehicles = {}
            show("vehicles.json not found. A new vehicle database will be created.")
        except json.JSONDecodeError:
            self.vehicles = {}
            show("vehicles.json contains invalid JSON. Starting with an empty database.")

    def save_vehicles(self):
        with open("vehicles.json", "w") as json_file:
            json.dump(self.vehicles, json_file, indent=4)

    
    def add_vehicle(self):
        name = ask("Enter Vehicle Name: ").strip()
        if name == "":
            show("Vehicle name cannot be empty")
            return
        number = ask("Enter Vehicle Number: ").upper().replace(" ", "")

        # Collect the vehicle's average mileage in kilometres per litre.
        while True:
            try:
                mileage = float(ask("Enter Average Mileage (km/litre): ").strip())
                if mileage <= 0:
                    show("Mileage must be greater than zero.")
                    continue
                break
            except ValueError:
                show("Invalid input! Please enter mileage as a number (e.g. 22 or 18.5).")
        
        while True:                                                           #Added this new "While" block which will ask for vehicle type so that the data will be stored in a standard format
            show("\nSelect Vehicle Type:")                                    
            show("1. Two Wheeler")
            show("2. Four Wheeler")

            vehicle_choice = ask("Enter your choice: ").strip()

            if vehicle_choice == "1":
                vehicle_type = "Two Wheeler"
                break
            elif vehicle_choice == "2":
                vehicle_type = "Four Wheeler"
                break
            else:
                show("Invalid choice! Please select 1 or 2.")

        if not re.fullmatch(r"[A-Z]{2}[0-9]{2}[A-Z]{2}[0-9]{4}", number):
            show("Invalid vehicle number!")
            show("Required format: MH 02 AB 4821")
            return

        number = f"{number[:2]} {number[2:4]} {number[4:6]} {number[6:]}"

        if number in self.vehicles:
            show("Vehicle already exists")
        else:
            self.vehicles[number] = {
                "name": name,
                "type": vehicle_type,
                "mileage": mileage,
                "fuel_records": [],
                "maintenance_records": [],
                "miscellaneous_records": []
            }
            self.save_vehicles()
            show("Vehicle added successfully")
            ask("\nEnter any key to return to previous Menu...")    #This line can be used after every output line so that the output remains and controll to the menu will be shifted only when any key is entered.



    def delete_vehicle(self):
        number = ask("Enter Vehicle Number to remove: ").upper().replace(" ", "")

        matched_number = next(
            (n for n in self.vehicles if n.replace(" ", "").upper() == number),
            None
        )

        if matched_number:
            confirm = ask("Are you sure you want to remove this vehicle? (yes/no): ").strip().lower()

            if confirm == "yes":
                del self.vehicles[matched_number]
                self.save_vehicles()
                show("Vehicle removed successfully")
                ask("\nEnter any key to return to previous Menu...")

            elif confirm=="no":
                show("Deletion cancelled")
                ask("\nEnter any key to return to previous Menu...")
        
            else:
                show("Invalid choice. Vehicle deletion cancelled.")
        else:
            show("Vehicle not found. Please re-check and enter the exact number. ")


    
    def vehicle_menu(self, selected_vehicle):
        while True:
            show_menu("VEHICLE MANAGEMENT", [
                ("1", "Add Expense"),
                ("2", "Fuel Records"),
                ("3", "Maintenance Records"),
                ("4", "Document Details"),
                ("5", "Expense Summary"),
                ("6", "Vehicle Analysis"),
                ("7", "Graphs & Visual Analytics"),
                ("0", "Back to Main Page")
            ])

            choice = ask("Enter your choice: ")

            if choice == "0":
                break
            elif choice == "1":
                self.expense_menu(selected_vehicle)
            elif choice == "2":
                self.fuel_records_menu(selected_vehicle)
            elif choice == "3":
                self.maintenance_menu(selected_vehicle)
            elif choice == "4":
                self.document_menu(selected_vehicle)
            elif choice == "5":
                self.expense_summary(selected_vehicle)
                ask("\nEnter any key to return to previous Menu...")
            elif choice == "6":
                self.vehicle_analysis(selected_vehicle)
                ask("\nEnter any key to return to previous Menu...")
            elif choice == "7":
                self.graphs_menu(selected_vehicle)

            else:
                show("Invalid choice")

        
    def expense_menu(self, selected_vehicle):
        while True:
            show_menu("ADD / VIEW EXPENSE", [
                ("1", "Fuel Expense"),
                ("2", "Repair"),
                ("3", "Servicing"),
                ("4", "Miscellaneous"),
                ("0", "Back to Vehicle Management")
            ])

            choice = ask("Enter your choice: ")

            if choice == "0":
                break
            elif choice == "1":
                self.add_fuel_expense(selected_vehicle)
            elif choice == "2":
                self.add_repair_expense(selected_vehicle)
            elif choice == "3":
                self.add_servicing_expense(selected_vehicle)
            elif choice == "4":
                self.add_miscellaneous_expense(selected_vehicle)
            else:
                show("Invalid choice")

    
    def add_fuel_expense(self, selected_vehicle):
        # Validate fuel quantity.
        while True:
            try:
                quantity = float(ask("Enter fuel quantity in litres: ").strip())
                if not (0 < quantity <= 500):
                    show("Fuel quantity must be greater than zero and not exceed 500 litres.")
                    continue
                break
            except ValueError:
                show("Invalid input! Please enter a numeric fuel quantity.")

        # Fuel price is a fixed project requirement: Rs. 75 per litre.
        cost = 75 * quantity

        # Odometer readings must never move backwards.
        records = selected_vehicle.setdefault("fuel_records", [])
        previous_readings = [
            r.get("odometer_reading") for r in records
            if isinstance(r.get("odometer_reading"), (int, float))
        ]
        last_reading = max(previous_readings) if previous_readings else None

        while True:
            try:
                odometer = float(ask("Enter current odometer reading (KM): ").strip())
                if odometer < 0:
                    show("Odometer reading cannot be negative.")
                    continue
                if last_reading is not None and odometer < last_reading:
                    show(f"Odometer reading cannot be less than the previous reading ({last_reading:,.1f} KM).")
                    continue
                if last_reading is not None and odometer == last_reading:
                    show("Warning: This odometer reading is the same as the previous reading.")
                    confirm = ask("Do you want to continue? (yes/no): ").strip().lower()
                    if confirm not in ("yes", "y"):
                        continue
                break
            except ValueError:
                show("Invalid input! Enter the odometer reading as a number.")

        while True:
            full_tank_choice = ask("Was the tank filled completely? (yes/no): ").strip().lower()
            if full_tank_choice in ("yes", "y"):
                full_tank = True
                break
            if full_tank_choice in ("no", "n"):
                full_tank = False
                break
            show("Invalid choice. Please enter yes or no.")

        records.append({
            "quantity": quantity,
            "cost": cost,
            "odometer_reading": odometer,
            "full_tank": full_tank,
            "date_added": datetime.now().strftime("%d-%m-%Y %I:%M %p")
        })

        self.save_vehicles()
        show("Fuel expense added successfully")
        show(f"Fuel Cost: Rs. {cost:,.2f} (Rs. 75 per litre)")
        ask("\nEnter any key to return to previous Menu...")

    def add_repair_expense(self, selected_vehicle):      # Needs to add validation to reject negative values and zero for cost and repair type should not be empty.
        repair_type = ask("Enter repair type: ")       # Needs to add validation to accept only non-empty strings alphabets for repair type and reject empty strings.
        repair_type = repair_type.strip()
        if not repair_type:
            show("Repair type cannot be empty.")
            ask("\nEnter any key to return to previous Menu...")
            return

        if not repair_type.replace(" ", "").isalpha():
            show("Repair type must contain only alphabets and spaces.")
            ask("\nEnter any key to return to previous Menu...")
            return

        try:
            cost = float(ask("Enter repair cost: "))
        except ValueError:
            show("Invalid input! Please enter a numeric value for the cost.")
            ask("\nEnter any key to return to previous Menu...")
            return

        if cost <= 0:
            show("Repair cost must be greater than zero.")
            ask("\nEnter any key to return to previous Menu...")
            return

        if "maintenance_records" not in selected_vehicle:
            selected_vehicle["maintenance_records"] = []

        selected_vehicle["maintenance_records"].append({
            "type": "Repair",
            "repair_type": repair_type,
            "cost": cost,
            "date_added": datetime.now().strftime("%d-%m-%Y %I:%M %p")
        })

        self.save_vehicles()
        show("Repair expense added successfully")
        ask("\nEnter any key to return to previous Menu...")

    
    def add_servicing_expense(self, selected_vehicle):
        try:
            cost = float(ask("Enter servicing cost: "))
            if cost <= 0:
                show("Servicing cost must be greater than zero.")
                ask("\nEnter any key to return to previous Menu...")
                return
        except ValueError:
            show("Invalid input! Please enter a numeric value for the cost.")
            ask("\nEnter any key to return to previous Menu...")
            return

        if "maintenance_records" not in selected_vehicle:
            selected_vehicle["maintenance_records"] = []

        selected_vehicle["maintenance_records"].append({
            "type": "Servicing",
            "cost": cost,
            "date_added": datetime.now().strftime("%d-%m-%Y %I:%M %p")
        })

        self.save_vehicles()
        show("Servicing expense added successfully")
        ask("\nEnter any key to return to previous Menu...")


    def add_miscellaneous_expense(self, selected_vehicle):
        name = ask("Enter expense name(Toll Tax, Parking, Accessory etc.): ").strip()
        if not name:
            show("Expense name cannot be empty.")
            ask("\nEnter any key to return to previous Menu...")
            return

        try:
            cost = float(ask("Enter expense cost: "))
            if cost <= 0:
                show("Expense cost must be greater than zero.")
                ask("\nEnter any key to return to previous Menu...")
                return
        except ValueError:
            show("Invalid input! Please enter a numeric value for the cost.")
            ask("\nEnter any key to return to previous Menu...")
            return

        if "miscellaneous_records" not in selected_vehicle:
            selected_vehicle["miscellaneous_records"] = []

        selected_vehicle["miscellaneous_records"].append({
            "name": name,
            "cost": cost,
            "date_added": datetime.now().strftime("%d-%m-%Y %I:%M %p")
        })

        self.save_vehicles()
        show("Miscellaneous expense added successfully")
        ask("\nEnter any key to return to previous Menu...")

    
    def view_fuel_records(self, selected_vehicle):
        records = selected_vehicle.get("fuel_records", [])
        if not records:
            show("No fuel records found.")
            return

        table = make_table("FUEL RECORDS", [
            ("No.", "center"), ("Date Added", "center"),
            ("Odometer (KM)", "right"), ("Quantity (Litres)", "right"),
            ("Full Tank", "center"), ("Cost (INR)", "right")
        ])
        for index, record in enumerate(records, start=1):
            table.add_row(
                str(index), record.get("date_added", "Not available"),
                f"{record.get('odometer_reading', 'N/A')}",
                f"{record.get('quantity', 0):,.2f}",
                "Yes" if record.get("full_tank") else "No / Legacy",
                f"₹{record.get('cost', 0):,.2f}"
            )
        console.print(table)


    def fuel_records_menu(self, selected_vehicle):
        while True:
            show_menu("FUEL RECORDS", [
                ("1", "View Records"),
                ("2", "Total Fuel Used"),
                ("3", "Total Fuel Cost"),
                ("0", "Back to Vehicle Management")
            ])

            choice = ask("Enter your choice: ")

            if choice == "0":
                break
            elif choice == "1":
                self.view_fuel_records(selected_vehicle)
                ask("\nEnter any key to return to previous Menu...")

            elif choice == "2":
                total_fuel = sum(
                    record["quantity"]
                    for record in selected_vehicle.get("fuel_records", [])
                )
                summary_table = make_table("FUEL CONSUMPTION SUMMARY", [
                    ("Metric", "left"), ("Value", "right")
                ])
                summary_table.add_row("Total Fuel Used", f"{total_fuel:,.2f} litres")
                console.print(summary_table)
                ask("\nEnter any key to return to previous Menu...")
            elif choice == "3":
                total_cost = sum(
                    record["cost"]
                    for record in selected_vehicle.get("fuel_records", [])
                )
                summary_table = make_table("FUEL EXPENDITURE SUMMARY", [
                    ("Metric", "left"), ("Value", "right")
                ])
                summary_table.add_row("Total Fuel Cost", f"₹{total_cost:,.2f}")
                console.print(summary_table)
                ask("\nEnter any key to return to previous Menu...")

            else:
                show("Invalid choice")

    
    def view_maintenance_records(self, selected_vehicle, record_type):
        records = [r for r in selected_vehicle.get("maintenance_records", [])
                   if r.get("type") == record_type]
        if not records:
            show(f"No {record_type} records found.")
            return

        columns = [("No.", "center"), ("Date Added", "center")]
        if record_type == "Repair":
            columns.append(("Repair Type", "left"))
        columns.append(("Cost (INR)", "right"))
        table = make_table(f"{record_type.upper()} RECORDS", columns)
        for index, record in enumerate(records, start=1):
            row = [str(index), record.get("date_added", "Not available")]
            if record_type == "Repair":
                row.append(record.get("repair_type", "Not available"))
            row.append(f"₹{record.get('cost', 0):,.2f}")
            table.add_row(*row)
        console.print(table)


    def maintenance_menu(self, selected_vehicle):
        while True:
            show_menu("MAINTENANCE RECORDS", [
                ("1", "Repair Records"),
                ("2", "Servicing Records"),
                ("3", "Miscellaneous Records"),
                ("0", "Back to Vehicle Management")
            ])

            choice = ask("Enter your choice: ")

            if choice == "0":
                break
            elif choice == "1":
                self.view_maintenance_records(selected_vehicle, "Repair")
            elif choice == "2":
                self.view_maintenance_records(selected_vehicle, "Servicing")
            elif choice == "3":
                self.view_miscellaneous_records(selected_vehicle)
            else:
                show("Invalid choice")

    
    def view_miscellaneous_records(self, selected_vehicle):
        records = selected_vehicle.get("miscellaneous_records", [])
        if not records:
            show("No miscellaneous records found.")
            return

        table = make_table("MISCELLANEOUS EXPENSE RECORDS", [
            ("No.", "center"), ("Date Added", "center"),
            ("Expense", "left"), ("Cost (INR)", "right")
        ])
        for index, record in enumerate(records, start=1):
            table.add_row(
                str(index), record.get("date_added", "Not available"),
                record.get("name", "Not available"),
                f"₹{record.get('cost', 0):,.2f}"
            )
        console.print(table)


    def validate_date(self, date_text):
        try:
            datetime.strptime(date_text, "%d-%m-%Y")
            return True
        except (ValueError, TypeError):
            return False

    def validate_document_number(self, document_type, document_number, selected_vehicle=None):
        """Validate and normalize document identifiers before saving them.

        RC: accepts optional spaces and any letter case; validates the common
        state/RTO/series/number structure without comparing it to the vehicle.
        Driving Licence: accepts optional spaces/hyphens and any letter case;
        stores a consistently hyphenated uppercase form.
        PUC: accepts a flexible issuer-specific identifier. Letter case is
        normalized, surrounding/repeated spaces are cleaned, and meaningful
        spaces, '/' and '-' separators are preserved.
        """
        raw_value = str(document_number).strip().upper()

        if document_type == "RC":
            value = re.sub(r"\s+", "", raw_value)
            match = re.fullmatch(r"([A-Z]{2})([0-9]{2})([A-Z]{1,2})([0-9]{1,4})", value)
            if not match:
                return False, "Please Enter Valid Format: MH 02 AB 4821 ."
            state_code, rto_code, series, registration_digits = match.groups()
            return True, f"{state_code} {rto_code} {series} {registration_digits.zfill(4)}"

        if document_type == "Driving License":
            # Accept spaces/hyphens as optional visual separators.
            value = re.sub(r"[\s-]+", "", raw_value)
            match = re.fullmatch(r"([A-Z]{2})([0-9]{2})([0-9]{4})([0-9]{7})", value)
            if not match:
                return False, "Format: MH14-2011-0067841 (2-letter state + 2-digit RTO + 4-digit year + 7-digit serial). Spaces, hyphens and lowercase letters are accepted."
            state_code, rto_code, issue_year, serial = match.groups()
            return True, f"{state_code}{rto_code}-{issue_year}-{serial}"

        if document_type == "PUC":
            # Keep meaningful separators; normalize only case and spacing.
            value = re.sub(r"\s+", " ", raw_value)
            value = re.sub(r"\s*([/-])\s*", r"\1", value)
            if not re.fullmatch(r"[A-Z0-9](?:[A-Z0-9 /-]{4,18})[A-Z0-9]", value):
                return False, "Enter the PUC certificate number as printed (6-20 characters; letters, numbers, spaces, '/' and '-' are accepted). Lowercase is normalized and meaningful separators are preserved."
            return True, value

        return False, "Unsupported document type."

    def add_document(self, selected_vehicle):
        show_menu("ADD / EDIT DOCUMENT", [
            ("1", "RC (Registration Certificate)"),
            ("2", "Driving License"),
            ("3", "PUC Certificate"),
            ("0", "Back")
        ])

        choice = ask("Select document: ")

        if choice == "0":
            return
        elif choice == "1":
            document_type = "RC"
        elif choice == "2":
            document_type = "Driving License"
        elif choice == "3":
            document_type = "PUC"
        else:
            show("Invalid choice")
            return

        format_guidance = {
            "RC": "Format example: MH 02 AB 4821 .",
            "Driving License": "Format example: MH14-2011-0067841 .",
            "PUC": "Enter the PUC certificate number as printed in the document (6-20 characters)."
        }
        show(format_guidance[document_type])
        document_number = ask("Enter document number: ").strip()
        if not document_number:
            show("Document number cannot be empty.")
            return

        is_valid, validation_message = self.validate_document_number(
            document_type, document_number, selected_vehicle
        )
        if not is_valid:
            show(f"Invalid {document_type} number. {validation_message}")
            return
        document_number = validation_message

        expiry_date = ask("Enter expiry date (DD-MM-YYYY): ").strip()
        if not self.validate_date(expiry_date):
            show("Invalid date! Please use DD-MM-YYYY (e.g. 25-12-2027).")
            return

        if "documents" not in selected_vehicle:
            selected_vehicle["documents"] = {}

        selected_vehicle["documents"][document_type] = {
            "number": document_number,
            "expiry_date": expiry_date
        }
    
        self.save_vehicles()
        show(f"{document_type} details saved successfully")

    def document_menu(self, selected_vehicle):
        while True:
            show_menu("DOCUMENT DETAILS", [
                ("1", "View Documents"),
                ("2", "Add / Edit Document"),
                ("0", "Back to Vehicle Management")
            ])

            choice = ask("Enter your choice: ")

            if choice == "0":
                break

            elif choice == "1":
                self.view_documents(selected_vehicle)

            elif choice == "2":
                self.add_document(selected_vehicle)

            else:
                show("Invalid choice")

    
    def view_documents(self, selected_vehicle):
        documents = selected_vehicle.get("documents", {})
        if not documents:
            show("No documents added yet.")
            return

        table = make_table("SAVED VEHICLE DOCUMENTS", [
            ("Document Type", "left"), ("Document Number", "left"),
            ("Expiry Date", "center"), ("Status", "center")
        ])
        today = datetime.now().date()
        for document_type, details in documents.items():
            if not isinstance(details, dict):
                details = {}
            number_text = str(details.get("number", "")).strip() or "Not available"
            expiry_text = str(details.get("expiry_date", "")).strip() or "Not available"
            status = "INCOMPLETE" if number_text == "Not available" or expiry_text == "Not available" else "UNKNOWN"
            try:
                expiry = datetime.strptime(expiry_text, "%d-%m-%Y").date()
                days_left = (expiry - today).days
                if days_left < 0:
                    status = "[bold red]EXPIRED[/bold red]"
                elif days_left == 0:
                    status = "[bold red]EXPIRES TODAY[/bold red]"
                elif days_left <= 30:
                    status = "[bold yellow]EXPIRING SOON[/bold yellow]"
                elif number_text != "Not available":
                    status = "[bold green]VALID[/bold green]"
            except (ValueError, TypeError):
                if expiry_text != "Not available":
                    status = "[bold red]INVALID EXPIRY DATE[/bold red]"
            table.add_row(document_type, number_text, expiry_text, status)
        console.print(table)


    def calculate_mileage_history(self, selected_vehicle):
        """Calculate full-to-full mileage; partial fills are accumulated between full tanks."""
        records = selected_vehicle.get("fuel_records", [])

        def record_date(record):
            try:
                return datetime.strptime(record.get("date_added", ""), "%d-%m-%Y %I:%M %p")
            except (ValueError, TypeError):
                return datetime.max

        ordered = sorted(
            [r for r in records if isinstance(r, dict)
             and isinstance(r.get("odometer_reading"), (int, float))
             and math.isfinite(float(r.get("odometer_reading")))],
            key=record_date
        )
        results = []
        anchor_reading = None
        litres_since_anchor = 0.0

        for record in ordered:
            try:
                reading = float(record["odometer_reading"])
                quantity = float(record.get("quantity", 0))
            except (ValueError, TypeError):
                continue
            if not math.isfinite(reading) or not math.isfinite(quantity) or quantity <= 0:
                continue

            if anchor_reading is None:
                if record.get("full_tank", False):
                    anchor_reading = reading
                    litres_since_anchor = 0.0
                continue

            # Every refill after the baseline full tank contributes to fuel consumed.
            litres_since_anchor += quantity
            if record.get("full_tank", False):
                distance = reading - anchor_reading
                if distance > 0 and litres_since_anchor > 0:
                    mileage = distance / litres_since_anchor
                    results.append((record.get("date_added", "Unknown"), mileage))
                # Reset at every full-tank fill, even if a bad reading prevented a result.
                anchor_reading = reading
                litres_since_anchor = 0.0

        return results

    def graphs_menu(self, selected_vehicle):
        while True:
            show_menu("GRAPHS & VISUAL ANALYTICS", [
                ("1", "Monthly Expense Trend"),
                ("2", "Expense Category Comparison"),
                ("3", "Actual Mileage Trend"),
                ("4", "Monthly Fuel Consumption"),
                ("0", "Back to Vehicle Management")
            ])
            choice = ask("Enter your choice: ").strip()
            if choice == "0":
                break
            if choice == "1":
                self.plot_monthly_expenses(selected_vehicle)
            elif choice == "2":
                self.plot_expense_categories(selected_vehicle)
            elif choice == "3":
                self.plot_actual_mileage(selected_vehicle)
            elif choice == "4":
                self.plot_monthly_fuel(selected_vehicle)
            else:
                show("Invalid choice. Please select 0 to 4.")
            ask("\nEnter any key to return to Graphs menu...")

    def _plot_or_message(self, title, labels, values, chart_type="bar", ylabel="Amount", insight=""):

        """Render a clean analytics chart in a separate Matplotlib window."""
        if not MATPLOTLIB_AVAILABLE:
            show("Matplotlib is not installed. Run: python -m pip install matplotlib")
            return
        if not labels or not values or len(labels) != len(values):
            show("No sufficient records available to generate this graph.")
            return

        try:
            numeric_values = [float(value) for value in values]
        except (ValueError, TypeError):
            show("Graph data contains an invalid numeric value and cannot be displayed.")
            return

        if not all(math.isfinite(value) for value in numeric_values):
            show("Graph data contains an invalid numeric value and cannot be displayed.")
            return
        if not any(value != 0 for value in numeric_values):
            show("No expense or fuel activity is available to generate this graph.")
            return

        # Consistent, presentation-friendly styling for all four analytics charts.
        fig, ax = mpl_plt.subplots(figsize=(11, 6.5))
        fig.patch.set_facecolor("#F4F7FB")
        ax.set_facecolor("#FFFFFF")
        title_color = "#17324D"
        accent = "#087E8B"
        secondary = "#5B7083"
        grid_color = "#DCE5ED"

        ax.set_title(title, fontsize=16, fontweight="bold", color=title_color, pad=18)
        if insight:
            fig.text(0.5, 0.955, insight, ha="center", va="top", fontsize=9,
                     color="#087E8B", wrap=True)
            fig.subplots_adjust(top=0.84, bottom=0.13, left=0.11, right=0.96)
        else:
            fig.subplots_adjust(top=0.90, bottom=0.13, left=0.11, right=0.96)
        ax.set_ylabel(ylabel, fontsize=10, color=secondary, labelpad=10)
        if chart_type != "horizontal":
            ax.set_xlabel("Period / Category", fontsize=10, color=secondary, labelpad=10)
        ax.tick_params(axis="both", labelsize=9, colors=secondary)
        ax.set_axisbelow(True)
        ax.grid(axis="y", linestyle="--", linewidth=0.8, color=grid_color, alpha=0.9)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        ax.spines["left"].set_color(grid_color)
        ax.spines["bottom"].set_color(grid_color)

        if chart_type == "line":
            positions = list(range(len(labels)))
            ax.plot(positions, numeric_values, color=accent, linewidth=2.8,
                    marker="o", markersize=7, markerfacecolor="#FFFFFF",
                    markeredgecolor=accent, markeredgewidth=2)
            ax.set_xticks(positions)
            ax.set_xticklabels([str(label) for label in labels], rotation=45, ha="right")
            ax.margins(x=0.08, y=0.18)
            for x, value in zip(positions, numeric_values):
                ax.annotate(f"{value:,.1f}", (x, value), xytext=(0, 9),
                            textcoords="offset points", ha="center", fontsize=8,
                            color=title_color, fontweight="bold")
        elif chart_type == "horizontal":
            positions = list(range(len(labels)))
            bars = ax.barh(positions, numeric_values, color=accent, height=0.58)
            ax.set_yticks(positions)
            ax.set_yticklabels([str(label) for label in labels])
            ax.invert_yaxis()
            ax.set_xlabel(ylabel, fontsize=10, color=secondary, labelpad=10)
            ax.grid(axis="x", linestyle="--", linewidth=0.8, color=grid_color, alpha=0.9)
            ax.grid(axis="y", visible=False)
            ax.margins(x=0.18)
            for bar, value in zip(bars, numeric_values):
                ax.annotate(f"₹{value:,.0f}" if "INR" in ylabel else f"{value:,.1f}",
                            (bar.get_width(), bar.get_y() + bar.get_height() / 2),
                            xytext=(7, 0), textcoords="offset points", va="center",
                            fontsize=9, color=title_color, fontweight="bold")
        else:
            positions = list(range(len(labels)))
            bars = ax.bar(positions, numeric_values, color=accent, width=0.62)
            ax.set_xticks(positions)
            ax.set_xticklabels([str(label) for label in labels], rotation=0, ha="center")
            ax.margins(y=0.18)
            for bar, value in zip(bars, numeric_values):
                label = f"₹{value:,.0f}" if "INR" in ylabel else f"{value:,.1f}"
                ax.annotate(label, (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                            xytext=(0, 6), textcoords="offset points", ha="center",
                            fontsize=8, color=title_color, fontweight="bold")

        # Format the numeric axis (x for horizontal bars, y for other charts).
        value_axis = ax.xaxis if chart_type == "horizontal" else ax.yaxis
        if "INR" in ylabel:
            value_axis.set_major_formatter(FuncFormatter(lambda value, _: f"₹{value:,.0f}"))
        elif "KM/L" in ylabel:
            value_axis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:,.1f}"))
        elif "Litres" in ylabel:
            value_axis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:,.0f}"))
        value_axis.set_major_locator(MaxNLocator(nbins=6))

        fig.text(0.99, 0.01, "AutoTrack | Vehicle Analytics", ha="right",
                 fontsize=8, color=secondary)
        mpl_plt.show()

    @staticmethod
    def _change_insight(metric, current, previous, unit, period_current, period_previous):
        """Create a factual latest-month comparison without inventing missing values."""
        if previous is None or previous == 0:
            return f"{metric}: {period_current} = {current:,.1f} {unit}; no comparable previous-month value is available."
        difference = current - previous
        percent = abs(difference) / abs(previous) * 100
        direction = "increased" if difference > 0 else "decreased" if difference < 0 else "remained unchanged"
        if difference == 0:
            return f"{metric} remained unchanged at {current:,.1f} {unit} in {period_current} compared with {period_previous}."
        return (f"{metric} {direction} by {abs(difference):,.1f} {unit} ({percent:.1f}%) "
                f"in {period_current} compared with {period_previous}.")

    @staticmethod
    def _month_label(key):
        return datetime.strptime(key, "%Y-%m").strftime("%b %Y")

    @staticmethod
    def _month_comparison(monthly):
        keys = sorted(monthly)
        if len(keys) < 2:
            return keys, None, None
        return keys, keys[-1], keys[-2]

    def _all_expense_entries(self, selected_vehicle):
        entries = []
        for record in selected_vehicle.get("fuel_records", []):
            entries.append((record.get("date_added"), float(record.get("cost", 0))))
        for record in selected_vehicle.get("maintenance_records", []):
            entries.append((record.get("date_added"), float(record.get("cost", 0))))
        for record in selected_vehicle.get("miscellaneous_records", []):
            entries.append((record.get("date_added"), float(record.get("cost", 0))))
        return entries

    def plot_monthly_expenses(self, selected_vehicle):
        monthly = {}
        for date_text, cost in self._all_expense_entries(selected_vehicle):
            try:
                date_value = datetime.strptime(date_text, "%d-%m-%Y %I:%M %p")
                key = date_value.strftime("%Y-%m")
                monthly[key] = monthly.get(key, 0.0) + float(cost)
            except (ValueError, TypeError):
                continue
        keys = sorted(monthly)
        month_labels = [self._month_label(key) for key in keys]
        insight = ""
        if keys:
            current = keys[-1]
            previous = keys[-2] if len(keys) > 1 else None
            insight = self._change_insight(
                "Total expenses", monthly[current], monthly[previous] if previous else None,
                "INR", self._month_label(current), self._month_label(previous) if previous else "")
        self._plot_or_message("MONTHLY EXPENSE TREND", month_labels,
                              [monthly[k] for k in keys], "bar", "Expense (INR)", insight)

    def plot_expense_categories(self, selected_vehicle):
        """Show category totals month by month using grouped bars."""
        monthly = {}

        def add_amount(date_text, category, amount):
            try:
                date_value = datetime.strptime(date_text, "%d-%m-%Y %I:%M %p")
                month_key = date_value.strftime("%Y-%m")
                monthly.setdefault(month_key, {"Fuel": 0.0, "Repair": 0.0,
                                               "Servicing": 0.0, "Other": 0.0})
                monthly[month_key][category] += float(amount)
            except (ValueError, TypeError):
                return

        for record in selected_vehicle.get("fuel_records", []):
            add_amount(record.get("date_added", ""), "Fuel", record.get("cost", 0))
        for record in selected_vehicle.get("maintenance_records", []):
            category = "Repair" if record.get("type") == "Repair" else (
                "Servicing" if record.get("type") == "Servicing" else None)
            if category:
                add_amount(record.get("date_added", ""), category, record.get("cost", 0))
        for record in selected_vehicle.get("miscellaneous_records", []):
            add_amount(record.get("date_added", ""), "Other", record.get("cost", 0))

        if not monthly:
            show("No dated expense records are available for the monthly category chart.")
            return

        month_keys = sorted(monthly)
        month_labels = [self._month_label(key) for key in month_keys]
        categories = ["Fuel", "Repair", "Servicing", "Other"]
        colors = ["#087E8B", "#F4A261", "#6C63FF", "#D1495B"]
        positions = list(range(len(month_keys)))
        width = 0.19
        fig, ax = mpl_plt.subplots(figsize=(13, 7))
        fig.patch.set_facecolor("#F4F7FB")
        ax.set_facecolor("#FFFFFF")
        for index, (category, color) in enumerate(zip(categories, colors)):
            offsets = [p + (index - 1.5) * width for p in positions]
            values = [monthly[key][category] for key in month_keys]
            ax.bar(offsets, values, width=width, label=category, color=color,
                   edgecolor="white", linewidth=0.6)

        latest = month_keys[-1]
        previous = month_keys[-2] if len(month_keys) > 1 else None
        insight = ""
        if previous:
            changes = {cat: monthly[latest][cat] - monthly[previous][cat] for cat in categories}
            largest = max(changes, key=lambda cat: abs(changes[cat]))
            delta = changes[largest]
            direction = "increased" if delta > 0 else "decreased" if delta < 0 else "did not change"
            insight = (f"Largest category movement: {largest} {direction} by "
                       f"₹{abs(delta):,.0f} in {self._month_label(latest)} "
                       f"compared with {self._month_label(previous)}.")
        else:
            largest = max(categories, key=lambda cat: monthly[latest][cat])
            insight = f"Highest expense category in {self._month_label(latest)}: {largest} (₹{monthly[latest][largest]:,.0f})."

        ax.set_title("MONTHLY EXPENSE CATEGORY COMPARISON", fontsize=16,
                     fontweight="bold", color="#17324D", pad=22)
        fig.text(0.5, 0.955, insight, ha="center", va="top", fontsize=9,
                 color="#087E8B", wrap=True)
        fig.subplots_adjust(top=0.84, bottom=0.16, left=0.09, right=0.97)
        ax.set_xlabel("Month", fontsize=10, color="#5B7083", labelpad=10)
        ax.set_ylabel("Expense (INR)", fontsize=10, color="#5B7083", labelpad=10)
        ax.set_xticks(positions)
        ax.set_xticklabels(month_labels, rotation=25, ha="right")
        ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"₹{value:,.0f}"))
        ax.yaxis.set_major_locator(MaxNLocator(nbins=7))
        ax.grid(axis="y", linestyle="--", linewidth=0.8, color="#DCE5ED")
        ax.set_axisbelow(True)
        ax.legend(title="Expense Category", frameon=False, ncols=4, loc="upper left")
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        ax.spines["left"].set_color("#DCE5ED")
        ax.spines["bottom"].set_color("#DCE5ED")
        fig.text(0.99, 0.01, "AutoTrack | Monthly Category Analysis",
                 ha="right", fontsize=8, color="#5B7083")
        mpl_plt.show()

    def plot_actual_mileage(self, selected_vehicle):
        history = self.calculate_mileage_history(selected_vehicle)
        labels = []
        values = []
        for date_text, mileage in history:
            try:
                labels.append(datetime.strptime(date_text, "%d-%m-%Y %I:%M %p").strftime("%b %Y"))
            except (ValueError, TypeError):
                labels.append(str(date_text))
            values.append(mileage)
        insight = ""
        if len(values) >= 2:
            change = values[-1] - values[-2]
            direction = "improved" if change > 0 else "dropped" if change < 0 else "remained unchanged"
            insight = (f"Actual mileage {direction} by {abs(change):.1f} km/litre "
                       f"in the latest full-tank interval ({values[-1]:.1f} km/litre).")
        elif values:
            insight = f"Latest calculated actual mileage: {values[-1]:.1f} km/litre; more full-tank intervals are needed for a trend."
        self._plot_or_message("ACTUAL MILEAGE TREND", labels, values,
                              "line", "Mileage (KM/L)", insight)

    def plot_monthly_fuel(self, selected_vehicle):
        monthly = {}
        fuel_cost_monthly = {}
        for record in selected_vehicle.get("fuel_records", []):
            try:
                date_value = datetime.strptime(record.get("date_added", ""), "%d-%m-%Y %I:%M %p")
                key = date_value.strftime("%Y-%m")
                monthly[key] = monthly.get(key, 0.0) + float(record.get("quantity", 0))
                fuel_cost_monthly[key] = fuel_cost_monthly.get(key, 0.0) + float(record.get("cost", 0))
            except (ValueError, TypeError):
                continue
        keys = sorted(monthly)
        month_labels = [self._month_label(key) for key in keys]
        insight = ""
        if keys:
            current = keys[-1]
            previous = keys[-2] if len(keys) > 1 else None
            if previous:
                litre_change = monthly[current] - monthly[previous]
                cost_change = fuel_cost_monthly[current] - fuel_cost_monthly[previous]
                direction_l = "increased" if litre_change > 0 else "decreased" if litre_change < 0 else "remained unchanged"
                direction_c = "increased" if cost_change > 0 else "decreased" if cost_change < 0 else "remained unchanged"
                insight = (f"Fuel consumption {direction_l} by {abs(litre_change):.1f} litres and fuel spending "
                           f"{direction_c} by ₹{abs(cost_change):,.0f} in {self._month_label(current)} "
                           f"compared with {self._month_label(previous)}.")
            else:
                insight = f"Fuel used in {self._month_label(current)}: {monthly[current]:.1f} litres (₹{fuel_cost_monthly[current]:,.0f})."
        self._plot_or_message("MONTHLY FUEL CONSUMPTION", month_labels,
                              [monthly[k] for k in keys], "bar", "Fuel (Litres)", insight)

    def expense_summary(self, selected_vehicle):
        fuel_records = selected_vehicle.get("fuel_records", [])
        maintenance_records = selected_vehicle.get("maintenance_records", [])
        miscellaneous_records = selected_vehicle.get("miscellaneous_records", [])

        total_fuel_cost = sum(record.get("cost", 0) for record in fuel_records)
        total_repair_cost = sum(record.get("cost", 0) for record in maintenance_records
                                if record.get("type") == "Repair")
        total_servicing_cost = sum(record.get("cost", 0) for record in maintenance_records
                                   if record.get("type") == "Servicing")
        total_miscellaneous_cost = sum(record.get("cost", 0) for record in miscellaneous_records)
        grand_total = total_fuel_cost + total_repair_cost + total_servicing_cost + total_miscellaneous_cost

        vehicle_number = next(
            (number for number, details in self.vehicles.items() if details is selected_vehicle),
            "Not available"
        )

        info = Table.grid(expand=True)
        info.add_column()
        info.add_row(f"[bold cyan]Vehicle:[/bold cyan] {selected_vehicle.get('name', 'Not available')}")
        info.add_row(f"[bold cyan]Registration:[/bold cyan] {vehicle_number}")
        vehicle_panel = Panel(
            info, title="[bold bright_blue]VEHICLE INFORMATION[/bold bright_blue]",
            border_style="bright_blue", expand=True
        )

        table = make_table("EXPENSE BREAKDOWN", [
            ("Expense Category", "left"), ("Amount (INR)", "right")
        ])
        table.add_row("Fuel Expense", f"[green]₹{total_fuel_cost:,.2f}[/green]")
        table.add_row("Repair Expense", f"[green]₹{total_repair_cost:,.2f}[/green]")
        table.add_row("Servicing Expense", f"[green]₹{total_servicing_cost:,.2f}[/green]")
        table.add_row("Miscellaneous", f"[green]₹{total_miscellaneous_cost:,.2f}[/green]")
        table.add_section()
        table.add_row(
            "GRAND TOTAL", f"₹{grand_total:,.2f}",
            style="bold white on #14532D"
        )

        report_time = datetime.now().strftime("%d-%m-%Y %I:%M %p")
        console.print(Panel(
            Group(vehicle_panel, table,
                  Align.right(f"[dim]Report generated: {report_time}[/dim]")),
            title="[bold white]AUTOTRACK - EXPENSE REPORT[/bold white]",
            border_style="cyan", expand=True, padding=(1, 2)
        ))

    def vehicle_analysis(self, selected_vehicle):
        fuel_records = selected_vehicle.get("fuel_records", [])
        maintenance_records = selected_vehicle.get("maintenance_records", [])
        miscellaneous_records = selected_vehicle.get("miscellaneous_records", [])

        total_fuel = sum(record.get("quantity", 0) for record in fuel_records)
        total_fuel_cost = sum(record.get("cost", 0) for record in fuel_records)
        total_maintenance_cost = sum(record.get("cost", 0) for record in maintenance_records)
        total_miscellaneous_cost = sum(record.get("cost", 0) for record in miscellaneous_records)
        total_expenses = total_fuel_cost + total_maintenance_cost + total_miscellaneous_cost

        table = make_table("VEHICLE ANALYSIS", [
            ("Performance Metric", "left"), ("Value", "right")
        ])
        table.add_row("Total Fuel Used", f"{total_fuel:,.2f} litres")
        table.add_row("Total Fuel Cost", f"₹{total_fuel_cost:,.2f}")
        table.add_row("Total Maintenance Cost", f"₹{total_maintenance_cost:,.2f}")
        table.add_row("Total Miscellaneous Cost", f"₹{total_miscellaneous_cost:,.2f}")
        table.add_row(
            "Total Expenses", f"₹{total_expenses:,.2f}",
            style="bold white on #14532D"
        )
        mileage = selected_vehicle.get("mileage")
        if isinstance(mileage, (int, float)) and mileage > 0:
            mileage_display = f"{mileage:,.2f} km/litre"
            cost_per_km_display = f"₹{75 / mileage:,.2f} per km"
        else:
            # Older vehicle entries may not have mileage saved yet.
            mileage_display = "Not provided"
            cost_per_km_display = "Not available"

        table.add_row("Reference Mileage (User Entered)", mileage_display)
        table.add_row("Reference Fuel Cost per KM", cost_per_km_display)
        actual_values = self.calculate_mileage_history(selected_vehicle)
        if actual_values:
            latest_actual = actual_values[-1][1]
            table.add_row("Latest Actual Mileage", f"{latest_actual:,.2f} km/litre")
        else:
            table.add_row("Latest Actual Mileage", "Not enough full-tank records")
        console.print(Panel(table, title="[bold cyan]VEHICLE PERFORMANCE REPORT[/bold cyan]",
                            border_style="cyan", expand=True))




manager = VehicleManager()

while True:
    show_menu("AUTOTRACK | PERSONAL VEHICLE MANAGEMENT SYSTEM", [
        ("1", "Select Vehicle"),
        ("2", "Add Vehicle"),
        ("3", "Remove Vehicle"),
        ("0", "Exit")
    ])

    try:
        choice = int(ask("Enter Your Choice:"))

        if choice == 1:
            if not manager.vehicles:
                show("No vehicles found. Please add a vehicle first.")
            else:
                vehicle_table = make_table("SAVED VEHICLES", [
                    ("Registration Number", "center"),
                    ("Vehicle Name", "left"),
                    ("Vehicle Type", "center"),
                    ("Alert", "left")
                ])
                for number, details in manager.vehicles.items():
                    alert = get_document_alert(details)
                    vehicle_table.add_row(
                        number,
                        details.get("name", "Not available"),
                        details.get("type", "Not available"),
                        alert
                    )
                console.print(vehicle_table)

                vehicle_choice = ask("Select the Vehicle: ").upper().replace(" ", "")

                for number in manager.vehicles:
                    if number.replace(" ", "").upper() == vehicle_choice:
                        selected_vehicle = manager.vehicles[number]
                        show("Vehicle selected successfully")
                        show(f"Welcome to {selected_vehicle['name']} ({selected_vehicle['type']})")
                        selected_alert = get_document_alert(selected_vehicle)
                        if selected_alert != "-":
                            console.print(Panel(
                                selected_alert,
                                title="[bold yellow]DOCUMENT ALERT[/bold yellow]",
                                border_style="yellow",
                                expand=True
                            ))
                        manager.vehicle_menu(selected_vehicle)
                        break
                else:
                    show("Vehicle not found")

        elif choice == 2:
            manager.add_vehicle()

        elif choice == 3:
            if not manager.vehicles:
                show("No vehicles found. Please add a vehicle first.")
            else:
                manager.delete_vehicle()

        elif choice == 0:
            break

        else:
            show("Invalid Choice")
    except ValueError:
        show("Invalid input. Please enter a valid number.")