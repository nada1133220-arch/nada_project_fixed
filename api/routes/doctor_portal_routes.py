from flask import Blueprint, request, jsonify
from database import get_session
from database.models import (
    Doctor, Student, Course, Enrollment, AttendanceSession,
    AttendanceRecord, DoctorNote, Schedule,
)
from sqlalchemy import desc
from api.auth import get_current_user, require_role

doctor_bp = Blueprint("doctor_portal", __name__)


@doctor_bp.route("/api/doctor/me/courses", methods=["GET"])
@require_role("doctor", "admin")
def my_courses():
    user = get_current_user()
    if not user or not user.get("doctor_id"):
        return jsonify({"success": False, "error": "No doctor profile"}), 403
    s = get_session()
    try:
        courses = s.query(Course).filter_by(doctor_id=user["doctor_id"]).all()
        return jsonify({
            "success": True,
            "courses": [{
                "id": c.id,
                "course_name": c.course_name,
                "course_code": c.course_code,
                "course_type": c.course_type,
                "enrollment_count": len(c.enrollments),
            } for c in courses],
        })
    finally:
        s.close()


@doctor_bp.route("/api/doctor/me/students", methods=["GET"])
@require_role("doctor", "admin")
def my_students():
    user = get_current_user()
    if not user or not user.get("doctor_id"):
        return jsonify({"success": False, "error": "No doctor profile"}), 403
    q = (request.args.get("q") or "").strip()
    s = get_session()
    try:
        course_ids = [c.id for c in s.query(Course).filter_by(doctor_id=user["doctor_id"]).all()]
        if not course_ids:
            return jsonify({"success": True, "students": []})
        enrollments = s.query(Enrollment).filter(Enrollment.course_id.in_(course_ids)).all()
        student_ids = list({e.student_id for e in enrollments})
        if not student_ids:
            return jsonify({"success": True, "students": []})
        query = s.query(Student).filter(Student.id.in_(student_ids))
        if q:
            query = query.filter(Student.full_name.ilike(f"%{q}%"))
        students = query.all()
        return jsonify({
            "success": True,
            "students": [{
                "id": st.id,
                "academic_id": st.academic_id,
                "full_name": st.full_name,
                "branch_id": st.branch_id,
            } for st in students],
        })
    finally:
        s.close()


@doctor_bp.route("/api/doctor/me/attendance", methods=["GET"])
@require_role("doctor", "admin")
def my_attendance():
    user = get_current_user()
    if not user or not user.get("doctor_id"):
        return jsonify({"success": False, "error": "No doctor profile"}), 403
    course_id = request.args.get("course_id", type=int)
    s = get_session()
    try:
        course_ids = [c.id for c in s.query(Course).filter_by(doctor_id=user["doctor_id"]).all()]
        if course_id and course_id not in course_ids:
            return jsonify({"success": False, "error": "forbidden"}), 403
        query = s.query(AttendanceSession).filter(
            AttendanceSession.doctor_id == user["doctor_id"]
        )
        if course_id:
            query = query.filter_by(course_id=course_id)
        sessions = query.order_by(desc(AttendanceSession.start_timestamp)).limit(50).all()
        result = []
        for sess in sessions:
            records = s.query(AttendanceRecord).filter_by(session_id=sess.id).all()
            result.append({
                "session_id": sess.id,
                "course_id": sess.course_id,
                "date": sess.session_date.isoformat() if sess.session_date else "",
                "start": sess.start_timestamp.isoformat() if sess.start_timestamp else "",
                "is_active": sess.is_active,
                "attendance_count": len(records),
            })
        return jsonify({"success": True, "sessions": result})
    finally:
        s.close()


@doctor_bp.route("/api/doctor/me/notes", methods=["GET"])
@require_role("doctor", "admin")
def my_notes():
    user = get_current_user()
    if not user or not user.get("doctor_id"):
        return jsonify({"success": False, "error": "No doctor profile"}), 403
    s = get_session()
    try:
        notes = s.query(DoctorNote).filter_by(doctor_id=user["doctor_id"]).order_by(
            desc(DoctorNote.created_at)).all()
        return jsonify({
            "success": True,
            "notes": [{
                "id": n.id,
                "student_id": n.student_id,
                "student_name": n.student.full_name if n.student else "",
                "course_id": n.course_id,
                "course_name": n.course.course_name if n.course else "",
                "note": n.note,
                "severity": n.severity,
                "is_read": n.is_read_by_secretary,
                "created_at": n.created_at.isoformat() if n.created_at else "",
            } for n in notes],
        })
    finally:
        s.close()


@doctor_bp.route("/api/doctor/me/notes", methods=["POST"])
@require_role("doctor", "admin")
def add_note():
    user = get_current_user()
    if not user or not user.get("doctor_id"):
        return jsonify({"success": False, "error": "No doctor profile"}), 403
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "error": "No data"}), 400
    student_id = data.get("student_id")
    note_text = (data.get("note") or "").strip()
    if not student_id or not note_text:
        return jsonify({"success": False, "error": "student_id and note required"}), 400
    s = get_session()
    try:
        note = DoctorNote(
            doctor_id=user["doctor_id"],
            student_id=student_id,
            course_id=data.get("course_id"),
            note=note_text,
            severity=data.get("severity", "info"),
        )
        s.add(note)
        s.commit()
        return jsonify({"success": True, "id": note.id})
    except Exception as e:
        s.rollback()
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        s.close()


@doctor_bp.route("/api/doctor/me/notes/<int:nid>", methods=["DELETE"])
@require_role("doctor", "admin")
def delete_note(nid):
    user = get_current_user()
    if not user or not user.get("doctor_id"):
        return jsonify({"success": False, "error": "No doctor profile"}), 403
    s = get_session()
    try:
        note = s.query(DoctorNote).filter_by(id=nid, doctor_id=user["doctor_id"]).first()
        if not note:
            return jsonify({"success": False, "error": "Not found"}), 404
        s.delete(note)
        s.commit()
        return jsonify({"success": True})
    except Exception as e:
        s.rollback()
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        s.close()


@doctor_bp.route("/api/students/<int:student_id>/notes", methods=["GET"])
@require_role("admin", "dean", "dean_assistant", "secretary", "doctor")
def student_notes(student_id):
    user = get_current_user()
    s = get_session()
    try:
        query = s.query(DoctorNote).filter_by(student_id=student_id)
        if user and user["role"] == "doctor":
            query = query.filter_by(doctor_id=user.get("doctor_id"))
        notes = query.order_by(desc(DoctorNote.created_at)).all()
        return jsonify({
            "success": True,
            "notes": [{
                "id": n.id,
                "doctor_id": n.doctor_id,
                "doctor_name": n.doctor.full_name if n.doctor else "",
                "course_name": n.course.course_name if n.course else "",
                "note": n.note,
                "severity": n.severity,
                "is_read": n.is_read_by_secretary,
                "created_at": n.created_at.isoformat() if n.created_at else "",
            } for n in notes],
        })
    finally:
        s.close()


@doctor_bp.route("/api/doctor-notes/<int:nid>/mark-read", methods=["POST"])
@require_role("admin", "dean", "dean_assistant", "secretary")
def mark_note_read(nid):
    s = get_session()
    try:
        note = s.query(DoctorNote).filter_by(id=nid).first()
        if not note:
            return jsonify({"success": False, "error": "Not found"}), 404
        note.is_read_by_secretary = True
        s.commit()
        return jsonify({"success": True})
    except Exception as e:
        s.rollback()
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        s.close()


@doctor_bp.route("/api/doctor-notes/unread", methods=["GET"])
@require_role("admin", "dean", "dean_assistant", "secretary")
def unread_notes():
    s = get_session()
    try:
        notes = s.query(DoctorNote).filter_by(is_read_by_secretary=False).order_by(
            desc(DoctorNote.created_at)).limit(200).all()
        return jsonify({
            "success": True,
            "notes": [{
                "id": n.id,
                "doctor_id": n.doctor_id,
                "doctor_name": n.doctor.full_name if n.doctor else "",
                "student_id": n.student_id,
                "student_name": n.student.full_name if n.student else "",
                "course_name": n.course.course_name if n.course else "",
                "note": n.note,
                "severity": n.severity,
                "created_at": n.created_at.isoformat() if n.created_at else "",
            } for n in notes],
            "count": len(notes),
        })
    finally:
        s.close()
