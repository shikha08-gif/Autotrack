# AutoTrack - Vehicle Maintenance Tracker

AutoTrack is a command-line vehicle management app written in Python. It lets you keep track of your vehicles, expenses, maintenance, fuel usage, and important vehicle documents.

## Features

- Add, select, and remove vehicles
- Record fuel, repair, servicing, and miscellaneous expenses
- View fuel and maintenance records, expense summaries, and vehicle analysis
- Save document details and check expiry alerts
- View charts for expenses, fuel consumption, and mileage (optional)
- Save vehicle data locally in `vehicles.json`

## Requirements

- Python 3
- The `rich` package
- The `matplotlib` package is optional and enables charts

## Run on Windows

Open PowerShell or Command Prompt and go to the project folder:

```powershell
cd "D:\mca\vehicle_maintenace_tracker"
```

Install the required package:

```powershell
python -m pip install rich
```

To enable charts, install Matplotlib too:

```powershell
python -m pip install matplotlib
```

Start the application:

```powershell
python auto.py
```

If `python` is not recognized, try `py auto.py`. If neither command works, install Python and make sure it is available in your PATH.

## Data

The application stores vehicle data locally in `vehicles.json`. This file is not included in the repository. You do not need to create it manually: when it is missing, the application starts with an empty database and creates the file when you add your first vehicle.

Run `auto.py` from the project folder so the generated file is saved there. Keep a backup of `vehicles.json` if you want to preserve your records.

## First use

1. Choose **2 - Add Vehicle** from the main menu.
2. Enter the vehicle name, registration number, and average mileage.
3. Choose the vehicle type.
4. Select the vehicle from the main menu to access its records and reports.
5. Choose **0 - Exit** to close the application.
