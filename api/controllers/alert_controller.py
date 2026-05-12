from database import get_session
from database.models import (
    Alert, Student, Course, AttendanceRecord,
    AttendanceSession, Enrollment,
)
from datetime import datetime


def get_student_absences(student_id, course_id):
    session = get_session()
    try:
        total_sessions = (
            session.query(AttendanceSession)
            .filter(
                AttendanceSession.course_id == course_id,
                AttendanceSession.is_active == False,
            )
            .count()
        )
        attended = (
            session.query(AttendanceRecord)
            .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
            .filter(
                AttendanceRecord.student_id == student_id,
                AttendanceSession.course_id == course_id,
            )
            .count()
        )
        return max(0, total_sessions - attended)
    finally:
        session.close()


def calculate_attendance_percentage(student_id, course_id):
    session = get_session()
    try:
        total = (
            session.query(AttendanceSession)
            .filter(AttendanceSession.course_id == course_id)
            .count()
        )
        if total == 0:
            return 100.0
        attended = (
            session.query(AttendanceRecord)
            .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
            .filter(
                AttendanceRecord.student_id == student_id,
                AttendanceSession.course_id == course_id,
                AttendanceRecord.status == "present",
            )
            .count()
        )
        return round((attended / total) * 100, 1)
    finally:
        session.close()


def check_attendance_alerts():
    session = get_session()
    try:
        enrollments = session.query(Enrollment).all()
        created = 0

        for enrollment in enrollments:
            student_id = enrollment.student_id
            course_id = enrollment.course_id
            absences = get_student_absences(student_id, course_id)
            pct = calculate_attendance_percentage(student_id, course_id)

            checks = []
            if absences >= 4:
                checks.append("4_absences")
            if pct == 0:
                checks.append("zero_attendance")
            elif pct < 25:
                checks.append("low_percent")

            for alert_type in checks:
                exists = session.query(Alert).filter_by(
                    student_id=student_id,
                    course_id=course_id,
                    alert_type=alert_type,
                    is_read=False,
                ).first()
                if not exists:
                    session.add(Alert(
                        student_id=student_id,
                        course_id=course_id,
                        alert_type=alert_type,
                    ))
                    created += 1

        session.commit()
        return created, f"Generated {created} alerts"
    except Exception as e:
        session.rollback()
        return 0, f"Error: {str(e)}"
    finally:
        session.close()


def get_active_alerts(limit=50):
    session = get_session()
    try:
        alerts = (
            session.query(Alert)
            .filter_by(is_read=False)
            .order_by(Alert.alert_date.desc())
            .limit(limit)
            .all()
        )
        result = []
        for alert in alerts:
            student = session.query(Student).filter_by(id=alert.student_id).first()
            course = session.query(Course).filter_by(id=alert.course_id).first()
            result.append({
                "id": alert.id,
                "student_id": student.academic_id if student else None,
                "student_name": student.full_name if student else None,
                "course_name": course.course_name if course else None,
                "alert_type": alert.alert_type,
                "alert_date": alert.alert_date.isoformat(),
                "is_read": alert.is_read,
            })
        return result
    finally:
        session.close()


def mark_alert_as_read(alert_id):
    session = get_session()
    try:
        alert = session.query(Alert).filter_by(id=alert_id).first()
        if not alert:
            return False, "Alert not found"
        alert.is_read = True
        session.commit()
        return True, "Alert marked as read"
    except Exception as e:
        session.rollback()
        return False, f"Error: {str(e)}"
    finally:
        session.close()


def generate_weekly_report(course_id, week_number):
    session = get_session()
    try:
        from utils.date_utils import get_date_range_for_week

        week_start, week_end = get_date_range_for_week(week_number)
        course = session.query(Course).filter_by(id=course_id).first()
        if not course:
            return None, "Course not found"

        enrollments = session.query(Enrollment).filter_by(course_id=course_id).all()
        report = []

        for enr in enrollments:
            student = session.query(Student).filter_by(id=enr.student_id).first()
            if not student:
                continue

            sessions = (
                session.query(AttendanceSession)
                .filter(
                    AttendanceSession.course_id == course_id,
                    AttendanceSession.session_date >= week_start,
                    AttendanceSession.session_date <= week_end,
                )
                .all()
            )

            attendance = []
            for sess in sessions:
                record = session.query(AttendanceRecord).filter_by(
                    session_id=sess.id, student_id=student.id
                ).first()
                attendance.append({
                    "date": sess.session_date.isoformat(),
                    "status": "present" if record else "absent",
                })

            report.append({
                "student_id": student.academic_id,
                "student_name": student.full_name,
                "attendance": attendance,
                "percentage": calculate_attendance_percentage(student.id, course_id),
            })

        return report, "Report generated"
    except Exception as e:
        return None, f"Error: {str(e)}"
    finally:
        session.close()
