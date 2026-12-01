from datetime import timedelta
from flask import Blueprint, render_template, request, redirect, url_for, Response
from app.db import get_connection

main = Blueprint("main", __name__)


@main.route("/")
def dashboard():
    conn = get_connection()
    try:
        cur = conn.cursor()

        counts = []
        for table in ("instruments", "bookings", "usage_logs", "maintenance_events"):
            cur.execute("SELECT COUNT(*) FROM " + table)
            counts.append(cur.fetchone()[0])

        cur.execute("""
            SELECT status, COUNT(*)
            FROM bookings
            GROUP BY status
            ORDER BY status
        """)
        booking_status = cur.fetchall()

        cur.execute("""
            SELECT i.name,
                COALESCE(SUM(EXTRACT(EPOCH FROM (u.actual_end-u.actual_start))/3600), 0)
            FROM instruments i
            LEFT JOIN usage_logs u
                ON u.instrument_id=i.id AND u.actual_end IS NOT NULL
            GROUP BY i.id, i.name
            ORDER BY i.name
        """)
        usage_data = cur.fetchall()

        cur.close()
    finally:
        conn.close()

    return render_template(
        "dashboard.html",
        instrument_count=counts[0],
        booking_count=counts[1],
        usage_count=counts[2],
        maintenance_count=counts[3],
        booking_labels=[row[0] for row in booking_status],
        booking_values=[row[1] for row in booking_status],
        usage_labels=[row[0] for row in usage_data],
        usage_values=[round(float(row[1]), 2) for row in usage_data]
    )

@main.route("/instruments")
def instruments():
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, name, category, status FROM instruments ORDER BY id DESC")
        records = cur.fetchall()
        cur.close()
    finally:
        conn.close()
    return render_template("instruments.html", instruments=records)

@main.route("/instruments/add", methods=["POST"])
def add_instrument():
    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()
    status = request.form.get("status", "Available")
    if not name or not category:
        return redirect(url_for("main.instruments"))
    if status not in ("Available", "In Use", "Maintenance"):
        status = "Available"
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("INSERT INTO instruments (name, category, status) VALUES (%s, %s, %s)", (name, category, status))
        conn.commit()
        cur.close()
    finally:
        conn.close()
    return redirect(url_for("main.instruments"))

@main.route("/instruments/<int:instrument_id>/edit", methods=["GET", "POST"])
def edit_instrument(instrument_id):
    conn = get_connection()
    try:
        cur = conn.cursor()
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            category = request.form.get("category", "").strip()
            status = request.form.get("status", "Available")
            if name and category and status in ("Available", "In Use", "Maintenance"):
                cur.execute("UPDATE instruments SET name=%s, category=%s, status=%s WHERE id=%s", (name, category, status, instrument_id))
                conn.commit()
            cur.close()
            return redirect(url_for("main.instruments"))
        cur.execute("SELECT id, name, category, status FROM instruments WHERE id=%s", (instrument_id,))
        item = cur.fetchone()
        cur.close()
    finally:
        conn.close()
    if item is None:
        return redirect(url_for("main.instruments"))
    return render_template("edit_instrument.html", instrument=item)

@main.route("/instruments/<int:instrument_id>/delete", methods=["POST"])
def delete_instrument(instrument_id):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM instruments WHERE id=%s", (instrument_id,))
        conn.commit()
        cur.close()
    finally:
        conn.close()
    return redirect(url_for("main.instruments"))


from datetime import datetime

@main.route("/bookings")
def bookings():
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT b.id, i.name, b.researcher, b.start_time,
                   b.end_time, b.status
            FROM bookings b
            JOIN instruments i ON i.id = b.instrument_id
            ORDER BY b.start_time DESC
        """)
        records = cur.fetchall()
        cur.execute("SELECT id, name FROM instruments ORDER BY name")
        instruments_list = cur.fetchall()
        cur.close()
    finally:
        conn.close()

    return render_template(
        "bookings.html",
        bookings=records,
        instruments=instruments_list
    )

@main.route("/bookings/add", methods=["POST"])
def add_booking():
    instrument_id = request.form.get("instrument_id", type=int)
    researcher = request.form.get("researcher", "").strip()

    try:
        start = datetime.fromisoformat(request.form.get("start_time", ""))
        end = datetime.fromisoformat(request.form.get("end_time", ""))
    except (ValueError, TypeError):
        return "Invalid booking date or time", 400

    if not instrument_id or not researcher or end <= start:
        return "Please enter valid booking details", 400

    if start < datetime.now():
        return "Booking start time cannot be in the past.", 400

    conn = get_connection()
    try:
        cur = conn.cursor()

        cur.execute(
            "SELECT id FROM instruments WHERE id=%s",
            (instrument_id,)
        )
        if cur.fetchone() is None:
            return "Instrument not found", 404

        cur.execute("""
            SELECT id FROM bookings
            WHERE instrument_id=%s
            AND status <> 'Cancelled'
            AND start_time < %s
            AND end_time > %s
        """, (instrument_id, end, start))

        if cur.fetchone():
            return "This instrument already has an overlapping booking.", 409

        cur.execute("""
            INSERT INTO bookings
            (instrument_id, researcher, start_time, end_time, status)
            VALUES (%s, %s, %s, %s, 'Booked')
        """, (instrument_id, researcher, start, end))

        conn.commit()
        cur.close()
    finally:
        conn.close()

    return redirect(url_for("main.bookings"))

@main.route("/bookings/<int:booking_id>/cancel", methods=["POST"])
def cancel_booking(booking_id):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            UPDATE bookings SET status='Cancelled'
            WHERE id=%s AND status='Booked'
        """, (booking_id,))
        conn.commit()
        cur.close()
    finally:
        conn.close()

    return redirect(url_for("main.bookings"))


@main.route("/usage-logs", methods=["GET", "POST"])
def usage_logs():
    conn = get_connection()
    try:
        cur = conn.cursor()

        if request.method == "POST":
            instrument_id = request.form.get("instrument_id", type=int)
            booking_id = request.form.get("booking_id", type=int) or None
            sample_id = request.form.get("sample_id", type=int) or None
            start = datetime.fromisoformat(request.form.get("actual_start", ""))
            end_value = request.form.get("actual_end", "").strip()
            end = datetime.fromisoformat(end_value) if end_value else None

            if not instrument_id or (end and end <= start):
                return "Invalid usage details", 400

            cur.execute("SELECT id FROM instruments WHERE id=%s", (instrument_id,))
            if not cur.fetchone():
                return "Instrument not found", 404

            if booking_id:
                cur.execute(
                    "SELECT id FROM bookings WHERE id=%s AND instrument_id=%s",
                    (booking_id, instrument_id)
                )
                if not cur.fetchone():
                    return "Booking does not match instrument", 400

            if sample_id:
                cur.execute("SELECT id FROM samples WHERE id=%s", (sample_id,))
                if not cur.fetchone():
                    return "Sample not found", 404

            cur.execute("""
                INSERT INTO usage_logs
                (booking_id, instrument_id, actual_start, actual_end, sample_id)
                VALUES (%s, %s, %s, %s, %s)
            """, (booking_id, instrument_id, start, end, sample_id))
            conn.commit()
            return redirect(url_for("main.usage_logs"))

        cur.execute("SELECT id, name FROM instruments ORDER BY name")
        instruments_list = cur.fetchall()

        cur.execute("""
            SELECT b.id, i.name, b.researcher
            FROM bookings b JOIN instruments i ON i.id=b.instrument_id
            WHERE b.status <> 'Cancelled'
            ORDER BY b.start_time DESC
        """)
        bookings_list = cur.fetchall()

        cur.execute("""
            SELECT id, sample_code, sample_name
            FROM samples
            ORDER BY sample_code
        """)
        samples_list = cur.fetchall()

        cur.execute("""
            SELECT u.id, i.name, u.booking_id, u.actual_start,
                   u.actual_end, s.sample_code
            FROM usage_logs u
            JOIN instruments i ON i.id=u.instrument_id
            LEFT JOIN samples s ON s.id=u.sample_id
            ORDER BY u.actual_start DESC
        """)
        records = cur.fetchall()
        cur.close()
    finally:
        conn.close()

    return render_template(
        "usage_logs.html",
        instruments=instruments_list,
        bookings=bookings_list,
        samples=samples_list,
        records=records
    )



@main.route("/maintenance", methods=["GET", "POST"])
def maintenance():
    conn = get_connection()
    try:
        cur = conn.cursor()

        if request.method == "POST":
            instrument_id = request.form.get("instrument_id", type=int)
            description = request.form.get("description", "").strip()
            event_type = request.form.get("event_type", "")
            start = datetime.fromisoformat(request.form.get("start_time", ""))
            end_value = request.form.get("end_time", "").strip()
            end = datetime.fromisoformat(end_value) if end_value else None

            if not instrument_id or not description:
                return "Instrument and description are required", 400
            if event_type not in ("Planned Maintenance", "Unplanned Breakdown"):
                return "Invalid event type", 400
            if end and end <= start:
                return "End time must be after start time", 400

            cur.execute("SELECT id FROM instruments WHERE id=%s", (instrument_id,))
            if not cur.fetchone():
                return "Instrument not found", 404

            cur.execute("""
                INSERT INTO maintenance_events
                (instrument_id, description, start_time, end_time, event_type)
                VALUES (%s, %s, %s, %s, %s)
            """, (instrument_id, description, start, end, event_type))
            conn.commit()
            return redirect(url_for("main.maintenance"))

        cur.execute("SELECT id, name FROM instruments ORDER BY name")
        instruments_list = cur.fetchall()

        cur.execute("""
            SELECT m.id, i.name, m.description, m.start_time,
                   m.end_time, m.event_type
            FROM maintenance_events m
            JOIN instruments i ON i.id=m.instrument_id
            ORDER BY m.start_time DESC
        """)
        records = cur.fetchall()
        cur.close()
    finally:
        conn.close()

    return render_template(
        "maintenance.html",
        instruments=instruments_list,
        records=records
    )



@main.route("/reports")
def reports():
    conn = get_connection()
    try:
        cur = conn.cursor()

        cur.execute("""
            SELECT COALESCE(SUM(EXTRACT(EPOCH FROM (end_time-start_time))/3600), 0)
            FROM bookings WHERE status <> 'Cancelled'
        """)
        booked_hours = float(cur.fetchone()[0])

        cur.execute("""
            SELECT COALESCE(SUM(EXTRACT(EPOCH FROM (actual_end-actual_start))/3600), 0)
            FROM usage_logs WHERE actual_end IS NOT NULL
        """)
        actual_hours = float(cur.fetchone()[0])

        cur.execute("""
            SELECT COUNT(*) FROM bookings WHERE status = 'Cancelled'
        """)
        cancellations = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM bookings")
        total_bookings = cur.fetchone()[0]

        cur.execute("""
            SELECT b.id,
                   EXTRACT(EPOCH FROM (b.end_time-b.start_time))/3600,
                   COALESCE(SUM(EXTRACT(EPOCH FROM (u.actual_end-u.actual_start))/3600), 0)
            FROM bookings b
            LEFT JOIN usage_logs u
                ON u.booking_id = b.id AND u.actual_end IS NOT NULL
            WHERE b.status <> 'Cancelled'
            GROUP BY b.id, b.start_time, b.end_time
        """)
        booking_comparisons = cur.fetchall()

        unused_booked = sum(max(float(row[1]) - float(row[2]), 0) for row in booking_comparisons)

        cur.execute("""
            SELECT i.id, i.name,
                COALESCE((
                    SELECT SUM(EXTRACT(EPOCH FROM (b.end_time-b.start_time))/3600)
                    FROM bookings b
                    WHERE b.instrument_id=i.id AND b.status <> 'Cancelled'
                ), 0),
                COALESCE((
                    SELECT SUM(EXTRACT(EPOCH FROM (u.actual_end-u.actual_start))/3600)
                    FROM usage_logs u
                    WHERE u.instrument_id=i.id AND u.actual_end IS NOT NULL
                ), 0)
            FROM instruments i
            ORDER BY i.name
        """)
        instrument_data = cur.fetchall()

        cur.execute("""
            SELECT MIN(activity_date), MAX(activity_date)
            FROM (
                SELECT start_time::date AS activity_date FROM bookings
                UNION ALL
                SELECT actual_start::date FROM usage_logs
                UNION ALL
                SELECT start_time::date FROM maintenance_events
            ) activity_dates
        """)
        period_start, period_end = cur.fetchone()

        cur.execute("""
            SELECT day_of_week, start_time, end_time
            FROM operating_schedule
            WHERE is_working_day = TRUE
        """)
        schedule_data = cur.fetchall()

        cur.execute("""
            SELECT instrument_id, start_time, end_time, event_type
            FROM maintenance_events
            WHERE end_time IS NOT NULL
            ORDER BY instrument_id, start_time
        """)
        maintenance_data = cur.fetchall()
        cur.close()
    finally:
        conn.close()

    # Calculate scheduled operating hours for the recorded activity period.
    scheduled_hours = 0
    if period_start and period_end:
        current_day = period_start
        schedule = {
            row[0]: (row[1], row[2])
            for row in schedule_data
        }

        while current_day <= period_end:
            day_schedule = schedule.get(current_day.isoweekday())
            if day_schedule:
                start_time, end_time = day_schedule
                scheduled_hours += (
                    end_time.hour * 60 + end_time.minute
                    - start_time.hour * 60 - start_time.minute
                ) / 60
            current_day += timedelta(days=1)

    # The schedule applies to each instrument.
    scheduled_hours_per_instrument = scheduled_hours
    scheduled_hours = scheduled_hours_per_instrument * len(instrument_data)

    utilization_rate = (
        actual_hours / scheduled_hours * 100
        if scheduled_hours > 0 else 0
    )

    # Calculate downtime while avoiding double-counting overlapping intervals.
    # Planned and unplanned category totals are calculated separately.
    intervals_by_instrument = {}
    for instrument_id, start_time, end_time, event_type in maintenance_data:
        intervals_by_instrument.setdefault(instrument_id, []).append(
            (start_time, end_time, event_type)
        )

    downtime_hours = 0
    planned_downtime = 0
    unplanned_downtime = 0

    def merge_intervals(intervals):
        intervals.sort(key=lambda item: item[0])
        merged = []
        for start_time, end_time in intervals:
            if not merged or start_time > merged[-1][1]:
                merged.append([start_time, end_time])
            else:
                merged[-1][1] = max(merged[-1][1], end_time)
        return merged

    for intervals in intervals_by_instrument.values():
        # Overall downtime: merge all maintenance types for each instrument.
        all_intervals = [(start, end) for start, end, _ in intervals]
        for start_time, end_time in merge_intervals(all_intervals):
            downtime_hours += (end_time - start_time).total_seconds() / 3600

        # Planned maintenance only.
        planned_intervals = [
            (start, end)
            for start, end, event_type in intervals
            if event_type and event_type.strip().lower() == "planned maintenance"
        ]
        for start_time, end_time in merge_intervals(planned_intervals):
            planned_downtime += (end_time - start_time).total_seconds() / 3600

        # Unplanned breakdowns only.
        unplanned_intervals = [
            (start, end)
            for start, end, event_type in intervals
            if event_type and event_type.strip().lower() == "unplanned breakdown"
        ]
        for start_time, end_time in merge_intervals(unplanned_intervals):
            unplanned_downtime += (end_time - start_time).total_seconds() / 3600

    cancellation_rate = (
        cancellations / total_bookings * 100 if total_bookings else 0
    )

    instrument_rows = [
        (
            row[1],
            round(float(row[2]), 2),
            round(float(row[3]), 2),
            round(
                float(row[3]) / scheduled_hours_per_instrument * 100, 2
            ) if scheduled_hours_per_instrument > 0 else 0
        )
        for row in instrument_data
    ]

    chart_labels = [row[1] for row in instrument_data]
    chart_booked = [round(float(row[2]), 2) for row in instrument_data]
    chart_actual = [round(float(row[3]), 2) for row in instrument_data]

    return render_template(
        "reports.html",
        booked_hours=round(booked_hours, 2),
        scheduled_hours=round(scheduled_hours, 2),
        utilization_rate=round(utilization_rate, 2),
        actual_hours=round(actual_hours, 2),
        unused_booked=round(unused_booked, 2),
        downtime_hours=round(downtime_hours, 2),
        planned_downtime=round(planned_downtime, 2),
        unplanned_downtime=round(unplanned_downtime, 2),
        cancellations=cancellations,
        cancellation_rate=round(cancellation_rate, 1),
        instrument_rows=instrument_rows,
        chart_labels=chart_labels,
        chart_booked=chart_booked,
        chart_actual=chart_actual,
        other_bookings=max(total_bookings - cancellations, 0)
    )

@main.route("/scheduling-review")
def scheduling_review():
    conn = get_connection()
    try:
        cur = conn.cursor()

        cur.execute("""
            SELECT i.id, i.name,
                COUNT(b.id) FILTER (WHERE b.status = 'Cancelled'),
                COUNT(b.id),
                COALESCE(SUM(
                    CASE WHEN b.status = 'Cancelled' THEN 0
                    ELSE EXTRACT(EPOCH FROM (b.end_time-b.start_time))/3600
                    END
                ), 0)
            FROM instruments i
            LEFT JOIN bookings b ON b.instrument_id = i.id
            GROUP BY i.id, i.name
            ORDER BY i.name
        """)
        booking_stats = cur.fetchall()

        cur.execute("""
            SELECT b.instrument_id, b.id,
                EXTRACT(EPOCH FROM (b.end_time-b.start_time))/3600,
                COALESCE(SUM(
                    EXTRACT(EPOCH FROM (u.actual_end-u.actual_start))/3600
                ), 0)
            FROM bookings b
            JOIN usage_logs u ON u.booking_id = b.id
            WHERE b.status <> 'Cancelled' AND u.actual_end IS NOT NULL
            GROUP BY b.instrument_id, b.id, b.start_time, b.end_time
        """)
        mismatch_data = cur.fetchall()

        cur.execute("""
            SELECT instrument_id, start_time, end_time
            FROM maintenance_events
            WHERE end_time IS NOT NULL
              AND LOWER(TRIM(event_type)) = 'unplanned breakdown'
            ORDER BY instrument_id, start_time
        """)
        downtime_data = cur.fetchall()

        cur.close()
    finally:
        conn.close()

    reviews = []

    for instrument_id, name, cancelled, total, booked in booking_stats:
        reasons = []

        if cancelled >= 3:
            reasons.append({
                "issue": "Repeated cancellations",
                "evidence": f"{cancelled} cancelled bookings out of {total}",
                "recommendation": "Review booking demand, scheduling conflicts and cancellation reasons."
            })

        linked = [
            row for row in mismatch_data
            if row[0] == instrument_id and float(row[2]) > 0
        ]

        if len(linked) >= 3:
            mismatch_percent = sum(
                abs(float(row[2]) - float(row[3])) / float(row[2]) * 100
                for row in linked
            ) / len(linked)

            if mismatch_percent > 25:
                reasons.append({
                    "issue": "Booked vs actual usage mismatch",
                    "evidence": f"Average duration mismatch: {mismatch_percent:.1f}% across {len(linked)} linked bookings",
                    "recommendation": "Review booking slot durations using actual usage history."
                })

        intervals = sorted(
            [
                (row[1], row[2])
                for row in downtime_data
                if row[0] == instrument_id
            ],
            key=lambda item: item[0]
        )

        merged = []
        for start_time, end_time in intervals:
            if not merged or start_time > merged[-1][1]:
                merged.append([start_time, end_time])
            else:
                merged[-1][1] = max(merged[-1][1], end_time)

        unplanned_hours = sum(
            (end - start).total_seconds() / 3600
            for start, end in merged
        )

        if unplanned_hours >= 2:
            reasons.append({
                "issue": "High unplanned downtime",
                "evidence": f"{unplanned_hours:.2f} hours of unplanned downtime",
                "recommendation": "Inspect equipment condition and review preventive maintenance."
            })

        for reason in reasons:
            reviews.append({
                "instrument": name,
                "issue": reason["issue"],
                "evidence": reason["evidence"],
                "recommendation": reason["recommendation"]
            })

    return render_template(
        "scheduling_review.html",
        reviews=reviews,
        review_count=len(reviews),
        instrument_count=len(booking_stats)
    )

@main.route("/reports/export")
def export_reports():
    import csv
    import io

    conn = get_connection()
    try:
        cur = conn.cursor()
        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "Instrument", "Booked Hours", "Actual Usage Hours",
            "Unused Booked Hours", "Cancellation Count",
            "Planned Downtime Hours", "Unplanned Downtime Hours"
        ])

        cur.execute("""
            SELECT i.id, i.name,
                COALESCE((
                    SELECT SUM(EXTRACT(EPOCH FROM (b.end_time-b.start_time))/3600)
                    FROM bookings b
                    WHERE b.instrument_id=i.id AND b.status <> 'Cancelled'
                ), 0),
                COALESCE((
                    SELECT SUM(EXTRACT(EPOCH FROM (u.actual_end-u.actual_start))/3600)
                    FROM usage_logs u
                    WHERE u.instrument_id=i.id AND u.actual_end IS NOT NULL
                ), 0),
                (SELECT COUNT(*) FROM bookings b
                 WHERE b.instrument_id=i.id AND b.status='Cancelled'),
                COALESCE((
                    SELECT SUM(EXTRACT(EPOCH FROM (m.end_time-m.start_time))/3600)
                    FROM maintenance_events m
                    WHERE m.instrument_id=i.id AND m.end_time IS NOT NULL
                    AND LOWER(TRIM(m.event_type)) = 'planned maintenance'
                ), 0),
                COALESCE((
                    SELECT SUM(EXTRACT(EPOCH FROM (m.end_time-m.start_time))/3600)
                    FROM maintenance_events m
                    WHERE m.instrument_id=i.id AND m.end_time IS NOT NULL
                    AND LOWER(TRIM(m.event_type)) = 'unplanned breakdown'
                ), 0)
            FROM instruments i
            ORDER BY i.name
        """)

        for row in cur.fetchall():
            instrument_id, name, booked, actual, cancellations, planned, unplanned = row

            cur.execute("""
                SELECT b.id,
                    EXTRACT(EPOCH FROM (b.end_time-b.start_time))/3600,
                    COALESCE(SUM(EXTRACT(EPOCH FROM (u.actual_end-u.actual_start))/3600), 0)
                FROM bookings b
                LEFT JOIN usage_logs u
                    ON u.booking_id=b.id AND u.actual_end IS NOT NULL
                WHERE b.instrument_id=%s AND b.status <> 'Cancelled'
                GROUP BY b.id, b.start_time, b.end_time
            """, (instrument_id,))

            comparisons = cur.fetchall()
            unused = sum(max(float(x[1])-float(x[2]), 0) for x in comparisons)

            writer.writerow([
                name, round(float(booked), 2), round(float(actual), 2),
                round(unused, 2), cancellations,
                round(float(planned), 2), round(float(unplanned), 2)
            ])

        cur.close()
    finally:
        conn.close()

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=lab_analytics_report.csv"}
    )



@main.route("/samples", methods=["GET", "POST"])
def samples():
    conn = get_connection()
    try:
        cur = conn.cursor()

        if request.method == "POST":
            sample_code = request.form.get("sample_code", "").strip()
            sample_name = request.form.get("sample_name", "").strip()
            researcher = request.form.get("researcher", "").strip()
            received_date = request.form.get("received_date", "").strip()
            status = request.form.get("status", "Pending").strip()

            if not all([sample_code, sample_name, researcher, received_date]):
                return "All sample fields are required.", 400

            if status not in ["Pending", "In Progress", "Completed"]:
                return "Invalid sample status.", 400

            cur.execute(
                "SELECT id FROM samples WHERE LOWER(sample_code)=LOWER(%s)",
                (sample_code,)
            )
            if cur.fetchone():
                return "Sample code already exists. Please enter a unique sample code.", 409

            try:
                cur.execute("""
                    INSERT INTO samples
                        (sample_code, sample_name, researcher, received_date, status)
                    VALUES (%s, %s, %s, %s, %s)
                """, (sample_code, sample_name, researcher, received_date, status))
                conn.commit()
            except Exception:
                conn.rollback()
                raise

            return redirect(url_for("main.samples"))

        cur.execute("""
            SELECT id, sample_code, sample_name, researcher, received_date, status
            FROM samples
            ORDER BY id DESC
        """)
        sample_records = cur.fetchall()

        return render_template("samples.html", samples=sample_records)

    finally:
        conn.close()


@main.route("/samples/<int:sample_id>/edit", methods=["GET", "POST"])
def edit_sample(sample_id):
    conn = get_connection()
    try:
        cur = conn.cursor()

        if request.method == "POST":
            sample_code = request.form.get("sample_code", "").strip()
            sample_name = request.form.get("sample_name", "").strip()
            researcher = request.form.get("researcher", "").strip()
            received_date = request.form.get("received_date", "").strip()
            status = request.form.get("status", "").strip()

            if not all([sample_code, sample_name, researcher, received_date]):
                return "All sample fields are required.", 400

            if status not in ["Pending", "In Progress", "Completed"]:
                return "Invalid sample status.", 400

            cur.execute("""
                SELECT id FROM samples
                WHERE LOWER(sample_code)=LOWER(%s) AND id<>%s
            """, (sample_code, sample_id))

            if cur.fetchone():
                return "Sample code already exists. Please enter a unique sample code.", 409

            cur.execute("""
                UPDATE samples
                SET sample_code=%s, sample_name=%s, researcher=%s,
                    received_date=%s, status=%s
                WHERE id=%s
            """, (sample_code, sample_name, researcher, received_date, status, sample_id))
            conn.commit()
            return redirect(url_for("main.samples"))

        cur.execute("""
            SELECT id, sample_code, sample_name, researcher, received_date, status
            FROM samples WHERE id=%s
        """, (sample_id,))
        sample = cur.fetchone()

        if not sample:
            return "Sample not found.", 404

        return render_template("edit_sample.html", sample=sample)
    finally:
        conn.close()


@main.route("/samples/<int:sample_id>/delete", methods=["POST"])
def delete_sample(sample_id):
    conn = get_connection()
    try:
        cur = conn.cursor()

        cur.execute("SELECT COUNT(*) FROM usage_logs WHERE sample_id=%s", (sample_id,))
        if cur.fetchone()[0] > 0:
            return "This sample is linked to usage records and cannot be deleted.", 400

        cur.execute("DELETE FROM samples WHERE id=%s", (sample_id,))
        conn.commit()
        return redirect(url_for("main.samples"))
    finally:
        conn.close()
