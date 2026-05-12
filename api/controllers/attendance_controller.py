from database import get_session
from database.models import (
    AttendanceSession, AttendanceRecord, Student,
    Course, Schedule, Hall, Doctor, Device, Enrollment,
)
from datetime import datetime
import config
from utils.date_utils import is_session_expired
from utils.time_provider import now as tp_now, today as tp_today


def open_session(doctor_id, schedule_id=None, hall_id=None, course_id=None):
    session = get_session()
    try:
        # ─── فحص العطلة لليوم ───
        from database.models import Holiday
        today = tp_today()
        holiday = session.query(Holiday).filter_by(holiday_date=today).first()
        if holiday:
            return None, f"اليوم عطلة ({holiday.holiday_name}). لا يمكن فتح جلسة."

        active = session.query(AttendanceSession).filter_by(
            doctor_id=doctor_id, is_active=True
        ).first()
        if active:
            return None, "Doctor already has an active session"

        resolved_course_id = course_id
        if not resolved_course_id and schedule_id:
            sched = session.query(Schedule).filter_by(id=schedule_id).first()
            if sched:
                resolved_course_id = sched.course_id

        new_session = AttendanceSession(
            schedule_id=schedule_id,
            course_id=resolved_course_id,
            doctor_id=doctor_id,
            session_date=tp_today(),
            start_timestamp=tp_now(),
            is_active=True,
        )
        session.add(new_session)
        session.commit()
        session.refresh(new_session)

        # تنبيه الواجهة
        try:
            from api.routes.scanner_routes import _bump_live_counter
            _bump_live_counter({"type": "session_opened",
                                 "session_id": new_session.id,
                                 "doctor_id": doctor_id})
        except Exception:
            pass

        return new_session.id, "Session opened successfully"

    except Exception as e:
        session.rollback()
        return None, f"Error opening session: {str(e)}"
    finally:
        session.close()


def close_session(session_id):
    session = get_session()
    try:
        active = session.query(AttendanceSession).filter_by(
            id=session_id, is_active=True
        ).first()
        if not active:
            return False, "No active session found"

        active.is_active = False
        active.end_timestamp = tp_now()

        enrolled = session.query(Enrollment).filter_by(course_id=active.course_id).all()
        for enr in enrolled:
            existing = session.query(AttendanceRecord).filter_by(
                session_id=active.id, student_id=enr.student_id
            ).first()
            if not existing:
                session.add(AttendanceRecord(
                    session_id=active.id,
                    student_id=enr.student_id,
                    check_in_time=tp_now(),
                    status="absent",
                ))
        session.commit()

        try:
            from api.routes.scanner_routes import _bump_live_counter
            _bump_live_counter({"type": "session_closed",
                                 "session_id": session_id})
        except Exception:
            pass

        try:
            from api.controllers.alert_controller import check_attendance_alerts
            import threading
            threading.Thread(target=check_attendance_alerts, daemon=True).start()
        except Exception:
            pass

        return True, "Session closed successfully"

    except Exception as e:
        session.rollback()
        return False, f"Error closing session: {str(e)}"
    finally:
        session.close()


def record_attendance(session_id, student_id):
    session = get_session()
    try:
        existing = session.query(AttendanceRecord).filter_by(
            session_id=session_id, student_id=student_id
        ).first()
        if existing:
            return None, "Duplicate scan detected"

        record = AttendanceRecord(
            session_id=session_id,
            student_id=student_id,
            check_in_time=tp_now(),
            status="present",
        )
        session.add(record)
        session.commit()
        session.refresh(record)

        try:
            from api.routes.scanner_routes import _bump_live_counter
            _bump_live_counter({"type": "attendance_recorded",
                                 "session_id": session_id,
                                 "student_id": student_id})
        except Exception:
            pass

        return record.id, "Attendance recorded successfully"

    except Exception as e:
        session.rollback()
        return None, f"Error recording attendance: {str(e)}"
    finally:
        session.close()


def check_duplicate_scan(session_id, student_id):
    session = get_session()
    try:
        return (
            session.query(AttendanceRecord)
            .filter_by(session_id=session_id, student_id=student_id)
            .first()
            is not None
        )
    finally:
        session.close()


def get_active_session_for_hall(hall_id):
    session = get_session()
    try:
        return (
            session.query(AttendanceSession)
            .join(Schedule, AttendanceSession.schedule_id == Schedule.id)
            .filter(Schedule.hall_id == hall_id, AttendanceSession.is_active == True)
            .first()
        )
    finally:
        session.close()


def get_active_session_for_doctor(doctor_id):
    session = get_session()
    try:
        return (
            session.query(AttendanceSession)
            .filter_by(doctor_id=doctor_id, is_active=True)
            .first()
        )
    finally:
        session.close()


def auto_close_sessions():
    session = get_session()
    try:
        active = session.query(AttendanceSession).filter_by(is_active=True).all()
        closed = 0
        for s in active:
            if is_session_expired(s.start_timestamp):
                s.is_active = False
                s.end_timestamp = tp_now()

                enrolled_q = session.query(Enrollment).filter_by(course_id=s.course_id).all()
                for enr in enrolled_q:
                    existing = session.query(AttendanceRecord).filter_by(
                        session_id=s.id, student_id=enr.student_id
                    ).first()
                    if not existing:
                        session.add(AttendanceRecord(
                            session_id=s.id,
                            student_id=enr.student_id,
                            check_in_time=tp_now(),
                            status="absent",
                        ))
                closed += 1
        session.commit()

        if closed > 0:
            try:
                from api.controllers.alert_controller import check_attendance_alerts
                import threading
                threading.Thread(target=check_attendance_alerts, daemon=True).start()
            except Exception:
                pass

        return closed, f"Auto-closed {closed} sessions"
    except Exception as e:
        session.rollback()
        return 0, f"Error: {str(e)}"
    finally:
        session.close()


def get_attendance_stats(session_id):
    session = get_session()
    try:
        records = session.query(AttendanceRecord).filter_by(session_id=session_id).all()
        total = len(records)
        present = sum(1 for r in records if r.status == "present")
        return {
            "total": total,
            "present": present,
            "absent": total - present,
            "percentage": round((present / total * 100), 1) if total > 0 else 0,
        }
    finally:
        session.close()
