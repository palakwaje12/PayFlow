import calendar
from datetime import date,timedelta,datetime
from fastapi.staticfiles import StaticFiles

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from backend.database import get_db_connection

from decimal import Decimal, ROUND_HALF_UP
from pydantic import BaseModel, Field

app = FastAPI()
app.mount("/frontend", StaticFiles(directory="frontend"), name="frontend")

class Employee(BaseModel):
    employee_ID: int
    employee_name: str
    email: str
    phone: str
    designation: str
    Date_of_Joining: str
    Bank_Account_No: str
    Department_ID: int

class EmployeeUpdate(BaseModel):
    employee_name: str
    email: str
    phone: str
    designation: str
    Date_of_Joining: date
    Bank_Account_No: str
    Department_ID: int

class AttendanceCreate(BaseModel):
    employee_ID: int
    attendance_data: date
    Status: str = "Present"

class SalaryStructureCreate(BaseModel):
    Employee_ID: int

    Basic_salary: Decimal = Field(gt=0)

    HRA_percentage: Decimal = Field(default=40, ge=0, le=100)
    DA_percentage: Decimal = Field(default=10, ge=0, le=100)
    PF_percentage: Decimal = Field(default=12, ge=0, le=100)

    TAX_deduction: Decimal = Field(default=0, ge=0)


class PayrollTransactionCreate(BaseModel):
    employee_ID: int

    Month: str = Field(
        min_length=3,
        max_length=15
    )

    Year: int = Field(ge=2000, le=2100)

    Payment_date: date

    @property
    def Month_number(self):
        try:
            return datetime.strptime(self.Month.strip(), "%B").month
        except ValueError:
            raise ValueError(
                "Month must be a valid full month name, e.g. December."
            )



@app.get("/")               #create a get request to check if the API is running
def home():
    return {"message": "Payroll Management System API is running!"}


@app.get("/test-db")
def test_database():

    connection = get_db_connection()                    #connect to my sql database

    if connection.is_connected():
        connection.close()
        return {"message": "MySQL database connected successfully!"}

    return {"message": "Database connection failed"}

@app.get("/employees")
def get_employees():

    connection = get_db_connection()

    cursor = connection.cursor(dictionary=True)

    cursor.execute("SELECT * FROM Employee")                     #run sql

    employees = cursor.fetchall()                                #get all the data from the table

    cursor.close()
    connection.close()

    return employees        #send data back to the user


@app.get("/departments")
def get_departments():
    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=500,
            detail="Could not connect to the database."
        )

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT department_ID, department_name, head_of_department
            FROM Department
            ORDER BY department_ID
        """

        cursor.execute(query)
        departments = cursor.fetchall()

        return departments

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch departments: {str(e)}"
        )

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


@app.put("/employees/{employee_id}")
def update_employee(employee_id: int, employee: EmployeeUpdate):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        UPDATE Employee
        SET employee_name = %s,
            email = %s,
            phone = %s,
            designation = %s,
            Date_of_Joining = %s,
            Bank_Account_No = %s,
            Department_ID = %s
        WHERE employee_ID = %s
        """,
        (
            employee.employee_name,
            employee.email,
            employee.phone,
            employee.designation,
            employee.Date_of_Joining,
            employee.Bank_Account_No,
            employee.Department_ID,
            employee_id
        )
    )

    if cursor.rowcount == 0:
        cursor.close()
        conn.close()
        raise HTTPException(status_code=404, detail="Employee not found")

    conn.commit()
    cursor.close()
    conn.close()

    return {"message": "Employee updated successfully!"}


@app.delete("/employees/{employee_id}")
def delete_employee(employee_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM Employee WHERE employee_ID = %s",
        (employee_id,)
    )

    if cursor.rowcount == 0:
        conn.rollback()
        cursor.close()
        conn.close()
        raise HTTPException(
            status_code=404,
            detail="Employee not found"
        )

    conn.commit()
    cursor.close()
    conn.close()

    return {"message": "Employee deleted successfully!"}
                                     

@app.get("/employees/{employee_id}")
def get_employee(employee_id: int):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM Employee WHERE employee_ID = %s",
        (employee_id,)
    )

    employee = cursor.fetchone()

    cursor.close()
    conn.close()

    if employee is None:
        return {"message": "Employee not found"}

    return employee



@app.post("/employees")
def create_employee(employee: Employee):

    connection = get_db_connection()

    cursor = connection.cursor()

    query = """
    INSERT INTO Employee
    (employee_ID, employee_name, email, phone, designation,
     Date_of_Joining, Bank_Account_No, Department_ID)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """

    values = (
        employee.employee_ID,
        employee.employee_name,
        employee.email,
        employee.phone,
        employee.designation,
        employee.Date_of_Joining,
        employee.Bank_Account_No,
        employee.Department_ID
    )

    cursor.execute(query, values)

    connection.commit()

    cursor.close()
    connection.close()

    return {"message": "Employee added successfully!"}

@app.get("/attendance")
def get_attendance():
    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=500,
            detail="Could not connect to the database."
        )

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT
                a.Attendance_ID,
                a.employee_ID,
                e.employee_name,
                a.attendance_data,
                a.Status
            FROM Attendance a
            JOIN Employee e
                ON a.employee_ID = e.employee_ID
            ORDER BY a.attendance_data DESC, a.Attendance_ID DESC
        """

        cursor.execute(query)
        records = cursor.fetchall()

        for record in records:
            if record["attendance_data"]:
                record["attendance_data"] = (
                    record["attendance_data"].isoformat()
                )

        return records

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch attendance: {str(e)}"
        )

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()

@app.post("/attendance")
def mark_attendance(attendance: AttendanceCreate):
    allowed_statuses = {"present", "absent", "leave"}

    if attendance.Status.lower() not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail="Status must be Present, Absent, or Leave."
        )

    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=500,
            detail="Could not connect to the database."
        )

    cursor = None

    try:
        cursor = connection.cursor()

        # Check if employee exists
        cursor.execute(
            "SELECT employee_ID FROM Employee WHERE employee_ID = %s",
            (attendance.employee_ID,)
        )

        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=404,
                detail="Employee not found."
            )

        # Prevent duplicate attendance for the same date
        cursor.execute(
            """
            SELECT Attendance_ID
            FROM Attendance
            WHERE employee_ID = %s AND attendance_data = %s
            """,
            (attendance.employee_ID, attendance.attendance_data)
        )

        if cursor.fetchone() is not None:
            raise HTTPException(
                status_code=409,
                detail="Attendance already exists for this employee on this date."
            )

        cursor.execute(
            """
            INSERT INTO Attendance
                (employee_ID, attendance_data, Status)
            VALUES (%s, %s, %s)
            """,
            (
                attendance.employee_ID,
                attendance.attendance_data,
                attendance.Status.capitalize()
            )
        )

        connection.commit()

        return {
            "message": "Attendance marked successfully",
            "Attendance_ID": cursor.lastrowid,
            "employee_ID": attendance.employee_ID,
            "attendance_data": attendance.attendance_data.isoformat(),
            "Status": attendance.Status.capitalize()
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception as e:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to mark attendance: {str(e)}"
        )

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


@app.get("/salary-structures")
def get_salary_structures():
    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=500,
            detail="Could not connect to the database."
        )

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT
                s.salary_ID,
                s.Employee_ID,
                e.employee_name,
                s.HRA,
                s.DA,
                s.PF_deduction,
                s.TAX_deduction,
                s.Net_salary
            FROM Salary_Structure s
            JOIN Employee e
                ON s.Employee_ID = e.employee_ID
            ORDER BY s.salary_ID
        """

        cursor.execute(query)
        records = cursor.fetchall()

        for record in records:
            for field in ("HRA", "DA", "PF_deduction",
                          "TAX_deduction", "Net_salary"):
                if record[field] is not None:
                    record[field] = float(record[field])

        return records

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch salary structures: {str(e)}"
        )

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


@app.post("/salary-structures")
def create_salary_structure(salary: SalaryStructureCreate):
    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=500,
            detail="Could not connect to the database."
        )

    cursor = None

    try:
        cursor = connection.cursor()

        # Check whether employee exists
        cursor.execute(
            "SELECT employee_ID FROM Employee WHERE employee_ID = %s",
            (salary.Employee_ID,)
        )

        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=404,
                detail="Employee not found."
            )

        # Check for an existing salary structure
        cursor.execute(
            """
            SELECT salary_ID
            FROM Salary_Structure
            WHERE Employee_ID = %s
            """,
            (salary.Employee_ID,)
        )

        if cursor.fetchone() is not None:
            raise HTTPException(
                status_code=409,
                detail="A salary structure already exists for this employee."
            )

        # Calculate salary components
        basic_salary = salary.Basic_salary

        hra = basic_salary * salary.HRA_percentage / Decimal("100")
        da = basic_salary * salary.DA_percentage / Decimal("100")
        pf = basic_salary * salary.PF_percentage / Decimal("100")

        # Calculate gross and net salary
        gross_salary = basic_salary + hra + da
        net_salary = gross_salary - pf - salary.TAX_deduction

        # Validate deductions
        if net_salary <= 0:
            raise HTTPException(
                status_code=400,
                detail="Total deductions must be less than gross salary."
            )

        # Insert calculated salary into database
        cursor.execute(
            """
            INSERT INTO Salary_Structure
            (Employee_ID, Basic_salary, HRA, DA,
             PF_deduction, TAX_deduction, Gross_salary, Net_salary)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                salary.Employee_ID,
                basic_salary,
                hra,
                da,
                pf,
                salary.TAX_deduction,
                gross_salary,
                net_salary
            )
        )

        connection.commit()

        return {
            "message": "Salary structure created successfully.",
            "salary_ID": cursor.lastrowid,
            "Employee_ID": salary.Employee_ID,
            "Basic_salary": float(basic_salary),
            "HRA": float(hra),
            "DA": float(da),
            "PF_deduction": float(pf),
            "TAX_deduction": float(salary.TAX_deduction),
            "Gross_salary": float(gross_salary),
            "Net_salary": float(net_salary)
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception as e:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create salary structure: {str(e)}"
        )

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()

@app.get("/payroll-transactions")
def get_payroll_transactions():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        query = """
            SELECT
                pt.payroll_id,
                pt.employee_ID,
                e.employee_name,
                pt.Month,
                pt.Year,
                pt.Payment_date,
                pt.Net_pay,
                pt.trasaction_id
            FROM Payroll_Transaction pt
            JOIN Employee e
                ON pt.employee_ID = e.employee_ID
            ORDER BY pt.Year DESC, pt.Payment_date DESC,
                     pt.payroll_id DESC
        """

        cursor.execute(query)
        records = cursor.fetchall()

        for record in records:
            if record["Net_pay"] is not None:
                record["Net_pay"] = float(record["Net_pay"])

        return records

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        cursor.close()
        conn.close()



@app.post("/payroll-transactions", status_code=201)
def create_payroll_transaction(
    transaction: PayrollTransactionCreate
):
    conn = get_db_connection()

    if conn is None:
        raise HTTPException(
            status_code=500,
            detail="Could not connect to the database."
        )

    cursor = None

    try:
        cursor = conn.cursor(dictionary=True)

        # 1. Check whether employee exists
        cursor.execute(
            """
            SELECT employee_ID
            FROM Employee
            WHERE employee_ID = %s
            """,
            (transaction.employee_ID,)
        )

        if not cursor.fetchone():
            raise HTTPException(
                status_code=404,
                detail="Employee not found."
            )

        # 2. Fetch saved monthly net salary
        cursor.execute(
            """
            SELECT Net_salary
            FROM Salary_Structure
            WHERE Employee_ID = %s
            """,
            (transaction.employee_ID,)
        )

        salary = cursor.fetchone()

        if not salary:
            raise HTTPException(
                status_code=400,
                detail="Salary structure not found for this employee."
            )

        monthly_salary = Decimal(str(salary["Net_salary"]))

        # 3. Calculate expected working days (Monday-Friday)
        total_days = calendar.monthrange(
            transaction.Year,
            transaction.Month_number
        )[1]

        expected_dates = []

        for day in range(1, total_days + 1):
            current_date = date(
                transaction.Year,
                transaction.Month_number,
                day
            )

            if current_date.weekday() < 5:
                expected_dates.append(current_date)

        working_days = len(expected_dates)

        # 4. Fetch attendance for working days only
        cursor.execute(
            """
            SELECT
                COUNT(*) AS recorded_days,
                SUM(CASE WHEN LOWER(TRIM(Status)) = 'present'
                    THEN 1 ELSE 0 END) AS present_days,
                SUM(CASE WHEN LOWER(TRIM(Status)) = 'absent'
                    THEN 1 ELSE 0 END) AS absent_days,
                SUM(CASE WHEN LOWER(TRIM(Status)) = 'leave'
                    THEN 1 ELSE 0 END) AS unpaid_leave_days
            FROM Attendance
            WHERE employee_ID = %s
              AND attendance_data >= %s
              AND attendance_data < %s
              AND WEEKDAY(attendance_data) < 5
            """,
            (
                transaction.employee_ID,
                date(transaction.Year, transaction.Month_number, 1),
                date(
                    transaction.Year + (transaction.Month_number // 12),
                    (transaction.Month_number % 12) + 1,
                    1
                )
            )
        )

        attendance = cursor.fetchone()

        recorded_days = int(attendance["recorded_days"] or 0)

        # 5. Reject incomplete attendance
        if recorded_days != working_days:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Attendance incomplete. Expected {working_days} "
                    f"working-day records but found {recorded_days}. "
                    "Complete attendance before generating payroll."
                )
            )

        # 6. Calculate unpaid days
        absent_days = int(attendance["absent_days"] or 0)
        leave_days = int(attendance["unpaid_leave_days"] or 0)

        unpaid_days = absent_days + leave_days

        # 7. Calculate attendance deduction
        daily_salary = monthly_salary / Decimal(working_days)

        attendance_deduction = (
            daily_salary * Decimal(unpaid_days)
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

        final_net_pay = (
            monthly_salary - attendance_deduction
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

        # 8. Prevent duplicate payroll
        cursor.execute(
            """
            SELECT payroll_id
            FROM Payroll_Transaction
            WHERE employee_ID = %s
              AND LOWER(TRIM(Month)) = LOWER(TRIM(%s))
              AND Year = %s
            LIMIT 1
            """,
            (
                transaction.employee_ID,
                transaction.Month,
                transaction.Year
            )
        )

        if cursor.fetchone():
            raise HTTPException(
                status_code=409,
                detail="Payroll already exists for this employee, month and year."
            )

        # 9. Save payroll transaction
        cursor.execute(
            """
            INSERT INTO Payroll_Transaction
            (
                employee_ID,
                Month,
                Year,
                Payment_date,
                Net_pay,
                Working_days,
                Unpaid_days,
                Attendance_deduction
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                transaction.employee_ID,
                transaction.Month.strip().title(),
                transaction.Year,
                transaction.Payment_date,
                final_net_pay,
                working_days,
                unpaid_days,
                attendance_deduction
            )
        )

        new_payroll_id = cursor.lastrowid
        conn.commit()

        return {
            "message": "Attendance-based payroll generated successfully.",
            "payroll_id": new_payroll_id,
            "employee_ID": transaction.employee_ID,
            "Month": transaction.Month.strip().title(),
            "Year": transaction.Year,
            "Working_days": working_days,
            "Recorded_days": recorded_days,
            "Present_days": int(attendance["present_days"] or 0),
            "Absent_days": absent_days,
            "Unpaid_leave_days": leave_days,
            "Unpaid_days": unpaid_days,
            "Monthly_net_salary": float(monthly_salary),
            "Attendance_deduction": float(attendance_deduction),
            "Net_pay": float(final_net_pay)
        }

    except HTTPException:
        conn.rollback()
        raise

    except Exception as e:
        conn.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate payroll: {str(e)}"
        )

    finally:
        if cursor is not None:
            cursor.close()
        conn.close()

@app.get("/analytics/monthly-payroll")
def get_monthly_payroll():
    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=500,
            detail="Could not connect to the database."
        )

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT
                Year,
                Month,
                SUM(Net_pay) AS total_net_pay
            FROM Payroll_Transaction
            GROUP BY Year, Month
            ORDER BY Year, FIELD(
                Month,
                'January', 'February', 'March',
                'April', 'May', 'June',
                'July', 'August', 'September',
                'October', 'November', 'December'
            )
        """

        cursor.execute(query)
        records = cursor.fetchall()

        for record in records:
            if record["total_net_pay"] is not None:
                record["total_net_pay"] = float(
                    record["total_net_pay"]
                )

        return records

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch monthly payroll: {str(e)}"
        )

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()

@app.get("/analytics/department-employees")
def get_department_employee_analytics():
    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=500,
            detail="Could not connect to the database."
        )

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT
                d.department_ID,
                d.department_name,
                COUNT(e.employee_ID) AS employee_count
            FROM Department d
            LEFT JOIN Employee e
                ON d.department_ID = e.department_ID
            GROUP BY d.department_ID, d.department_name
            ORDER BY d.department_ID
        """

        cursor.execute(query)
        records = cursor.fetchall()

        for record in records:
            record["employee_count"] = int(
                record["employee_count"]
            )

        return records

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch department analytics: {str(e)}"
        )

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


@app.get("/attendance-summary/{employee_id}/{year}/{month}")
def get_attendance_summary(
    employee_id: int,
    year: int,
    month: int
):
    if month < 1 or month > 12:
        raise HTTPException(
            status_code=400,
            detail="Month must be between 1 and 12."
        )

    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=500,
            detail="Could not connect to the database."
        )

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        # Check employee
        cursor.execute(
            "SELECT employee_ID FROM Employee WHERE employee_ID = %s",
            (employee_id,)
        )

        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=404,
                detail="Employee not found."
            )

        # Get attendance summary
        cursor.execute(
            """
            SELECT
                COUNT(*) AS total_recorded_days,
                SUM(CASE WHEN LOWER(Status) = 'present' THEN 1 ELSE 0 END)
                    AS present_days,
                SUM(CASE WHEN LOWER(Status) = 'absent' THEN 1 ELSE 0 END)
                    AS absent_days,
                SUM(CASE WHEN LOWER(Status) = 'leave' THEN 1 ELSE 0 END)
                    AS unpaid_leave_days
            FROM Attendance
            WHERE employee_ID = %s
              AND YEAR(attendance_data) = %s
              AND MONTH(attendance_data) = %s
            """,
            (employee_id, year, month)
        )

        summary = cursor.fetchone()

        return {
            "employee_ID": employee_id,
            "year": year,
            "month": month,
            "total_recorded_days": summary["total_recorded_days"],
            "present_days": summary["present_days"],
            "absent_days": summary["absent_days"],
            "unpaid_leave_days": summary["unpaid_leave_days"]
        }

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


@app.get("/attendance-completeness/{employee_id}/{year}/{month}")
def check_attendance_completeness(
    employee_id: int,
    year: int,
    month: int
):
    if month < 1 or month > 12:
        raise HTTPException(
            status_code=400,
            detail="Month must be between 1 and 12."
        )

    if year < 2000 or year > 2100:
        raise HTTPException(
            status_code=400,
            detail="Invalid year."
        )

    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=500,
            detail="Could not connect to the database."
        )

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        # Check employee
        cursor.execute(
            "SELECT employee_ID FROM Employee WHERE employee_ID = %s",
            (employee_id,)
        )

        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=404,
                detail="Employee not found."
            )

        # Get all attendance dates for the selected month
        cursor.execute(
            """
            SELECT attendance_data
            FROM Attendance
            WHERE employee_ID = %s
              AND YEAR(attendance_data) = %s
              AND MONTH(attendance_data) = %s
            """,
            (employee_id, year, month)
        )

        recorded_dates = {
            row["attendance_data"]
            for row in cursor.fetchall()
        }

        # Generate expected working days (Monday-Friday)
        total_days = calendar.monthrange(year, month)[1]
        expected_dates = []

        for day in range(1, total_days + 1):
            current_date = date(year, month, day)

            if current_date.weekday() < 5:
                expected_dates.append(current_date)

        # Find missing dates
        missing_dates = [
            current_date.isoformat()
            for current_date in expected_dates
            if current_date not in recorded_dates
        ]

        return {
            "employee_ID": employee_id,
            "year": year,
            "month": month,
            "expected_working_days": len(expected_dates),
            "recorded_working_days": len(expected_dates) - len(missing_dates),
            "missing_dates": missing_dates,
            "attendance_complete": len(missing_dates) == 0
        }

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()
