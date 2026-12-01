# Research Laboratory Instrument Utilization
## Resource Analytics System

### 1. Project Overview
A resource analytics system designed to monitor laboratory instrument bookings, actual usage, maintenance activities, downtime and sample records.

The system compares booked duration with actual usage and identifies equipment that may require scheduling review.

### 2. Main Features
- Dashboard with activity summaries.
- Instrument management (Add, Edit, Delete).
- Booking management and cancellation tracking.
- Prevention of overlapping bookings.
- Actual usage logging with optional booking and sample references.
- Maintenance and downtime tracking.
- Booked versus actual usage analytics.
- Instrument utilization and downtime calculations.
- Recurring cancellation and scheduling review.
- Sample record management.
- CSV analytics report export.

### 3. Technology Stack
- Frontend: HTML and CSS
- Backend: Python Flask
- Database: PostgreSQL
- Database Driver: pg8000
- Charts: Chart.js
- Development Environment: Visual Studio Code

### 4. Project Structure
    Lab_Resource_Analytics/
    |-- app/
    |   |-- templates/
    |   |-- static/
    |   |   |-- css/
    |   |   |-- js/
    |   |-- __init__.py
    |   |-- db.py
    |   |-- routes.py
    |-- database/
    |-- reports/
    |-- requirements.txt
    |-- run.py
    |-- .env

### 5. Setup Instructions
1. Install Python and PostgreSQL.
2. Create a PostgreSQL database named lab_resource_analytics.
3. Open the project folder in VS Code.
4. Create a virtual environment:
   py -m venv .venv
5. Activate the environment:
   .venv\Scripts\Activate.ps1
6. Install dependencies:
   pip install -r requirements.txt
7. Configure database credentials in the .env file using the existing project configuration format.
8. Start the application:
   python run.py
9. Open http://127.0.0.1:5000 in your browser.

### 6. Metric Definitions
- Booked Hours: Total duration of non-cancelled bookings.
- Actual Usage Hours: Total duration recorded in actual usage logs.
- Unused Booked Hours: Positive difference between a booking duration and its linked actual usage duration.
- Utilization Rate: Actual usage hours divided by scheduled operating hours, multiplied by 100.
- Cancellation Rate: Cancelled bookings divided by total bookings, multiplied by 100.
- Downtime: Recorded maintenance and breakdown intervals, with overlapping intervals merged per instrument in the analytics calculation.

### 7. Demo Data and Assumptions
The project includes synthetic demonstration records for three laboratory instruments.

The assumed operating schedule is Monday to Friday, 9:00 AM to 5:00 PM. This is demonstration data and should be replaced with the actual laboratory schedule when available.

### 8. Expected Outcome
The system helps laboratory administrators compare planned and actual instrument usage, understand downtime, identify recurring cancellations and determine which equipment may need scheduling review.

---
Academic Mini Project
