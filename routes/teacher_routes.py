from flask import Blueprint, render_template, session, redirect, url_for, jsonify, Response, request
from models import Attendance, Student
from config import db
from datetime import datetime, date, timedelta
from sqlalchemy import func, and_, or_
import csv
from io import StringIO

teacher = Blueprint('teacher', __name__)

def teacher_required(f):
    """Decorator to ensure user is logged in as teacher"""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        if session.get('role') != 'teacher':
            return "Forbidden - Teachers only", 403
        return f(*args, **kwargs)
    return decorated


@teacher.route('/teacher-dashboard')
@teacher_required
def teacher_dashboard():
    """Main teacher dashboard - overview of student attendance"""
    today = date.today()
    
    # Get date range from query params (default: last 30 days)
    days_back = 30
    start_date = today - timedelta(days=days_back)
    
    # Get all students
    all_students = Student.query.order_by(Student.full_name).all()
    student_names = [s.full_name for s in all_students]
    
    # Create a dictionary for quick student lookup by name
    students_dict = {s.full_name.strip().lower(): s for s in all_students}
    
    # Get attendance records for students only
    attendance_records = Attendance.query.filter(
        and_(
            func.date(Attendance.checkin_time) >= start_date,
            or_(
                Attendance.department.ilike('%student%'),
                Attendance.employee_name.in_(student_names)
            )
        )
    ).order_by(Attendance.checkin_time.desc()).all()
    
    # Statistics
    total_students = len(all_students)
    
    # Today's attendance - only students
    present_today = Attendance.query.filter(
        and_(
            func.date(Attendance.checkin_time) == today,
            or_(
                Attendance.department.ilike('%student%'),
                Attendance.employee_name.in_(student_names)
            )
        )
    ).count()
    
    # Attendance rate for the period
    total_possible = total_students * days_back if total_students > 0 else 1
    total_present = len(attendance_records)
    attendance_rate = round((total_present / total_possible * 100), 1) if total_possible > 0 else 0
    
    # Prepare attendance data with student info
    attendance_data = []
    for attendance_record in attendance_records:
        # Look up student by name (case-insensitive)
        student_name_key = attendance_record.employee_name.strip().lower()
        student_record = students_dict.get(student_name_key)
        
        # Get grade level and section from Student table
        if student_record:
            grade_level = student_record.grade_level or 'N/A'
            section = student_record.section or 'N/A'
        else:
            grade_level = 'N/A'
            section = 'N/A'
        
        attendance_data.append({
            'id': attendance_record.id,
            'student_name': attendance_record.employee_name,
            'grade_level': grade_level,
            'section': section,
            'checkin_time': attendance_record.checkin_time,
            'checkout_time': attendance_record.checkout_time,
            'status': attendance_record.status or 'Present',
            'date': attendance_record.checkin_time.strftime('%Y-%m-%d'),
            'time': attendance_record.checkin_time.strftime('%I:%M %p')
        })
    
    return render_template('teacher.html',
        username=session.get('username'),
        total_students=total_students,
        present_today=present_today,
        attendance_rate=attendance_rate,
        attendance_records=attendance_data,
        days_back=days_back
    )


@teacher.route('/teacher/attendance-data')
@teacher_required
def get_attendance_data():
    """API endpoint to get attendance data with filters"""
    try:
        # Get filter parameters
        start_date_str = request.args.get('start_date')
        end_date_str = request.args.get('end_date')
        grade_level = request.args.get('grade_level')
        section = request.args.get('section')
        
        # Default to last 30 days if no dates provided
        if not end_date_str:
            end_date = date.today()
        else:
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        
        if not start_date_str:
            start_date = end_date - timedelta(days=30)
        else:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        
        # Get all students (for filtering)
        students_query = Student.query
        if grade_level:
            students_query = students_query.filter_by(grade_level=grade_level)
        if section:
            students_query = students_query.filter_by(section=section)
        
        students = students_query.all()
        student_names = [s.full_name for s in students]
        
        # Create dictionary for quick lookup
        students_dict = {s.full_name.strip().lower(): s for s in students}
        
        # Get attendance records
        attendance_records = Attendance.query.filter(
            and_(
                func.date(Attendance.checkin_time) >= start_date,
                func.date(Attendance.checkin_time) <= end_date,
                or_(
                    Attendance.department.ilike('%student%'),
                    Attendance.employee_name.in_(student_names)
                )
            )
        )
        
        # Apply grade level and section filters if provided
        if grade_level or section:
            attendance_records = attendance_records.filter(
                Attendance.employee_name.in_(student_names)
            )
        
        attendance_records = attendance_records.order_by(Attendance.checkin_time.desc()).all()
        
        # Format data
        data = []
        for attendance_record in attendance_records:
            # Look up student info
            student_name_key = attendance_record.employee_name.strip().lower()
            student_record = students_dict.get(student_name_key)
            
            grade_level_val = student_record.grade_level if student_record and student_record.grade_level else 'N/A'
            section_val = student_record.section if student_record and student_record.section else 'N/A'
            
            data.append({
                'student_name': attendance_record.employee_name,
                'grade_level': grade_level_val,
                'section': section_val,
                'date': attendance_record.checkin_time.strftime('%Y-%m-%d'),
                'checkin_time': attendance_record.checkin_time.strftime('%I:%M %p'),
                'checkout_time': attendance_record.checkout_time.strftime('%I:%M %p') if attendance_record.checkout_time else 'N/A',
                'status': attendance_record.status or 'Present'
            })
        
        return jsonify(data), 200
        
    except Exception as e:
        print(f"Error getting attendance data: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@teacher.route('/teacher/export-attendance')
@teacher_required
def export_attendance():
    """Export attendance data to CSV"""
    try:
        # Get filter parameters
        start_date_str = request.args.get('start_date')
        end_date_str = request.args.get('end_date')
        grade_level = request.args.get('grade_level')
        section = request.args.get('section')
        
        # Default to last 30 days
        if not end_date_str:
            end_date = date.today()
        else:
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        
        if not start_date_str:
            start_date = end_date - timedelta(days=30)
        else:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        
        # Get filtered students
        students_query = Student.query
        if grade_level:
            students_query = students_query.filter_by(grade_level=grade_level)
        if section:
            students_query = students_query.filter_by(section=section)
        
        students = students_query.all()
        student_names = [s.full_name for s in students]
        
        # Create dictionary for quick lookup
        students_dict = {s.full_name.strip().lower(): s for s in students}
        
        # Get attendance records
        attendance_records = Attendance.query.filter(
            and_(
                func.date(Attendance.checkin_time) >= start_date,
                func.date(Attendance.checkin_time) <= end_date,
                or_(
                    Attendance.department.ilike('%student%'),
                    Attendance.employee_name.in_(student_names)
                )
            )
        )
        
        # Apply grade level and section filters if provided
        if grade_level or section:
            attendance_records = attendance_records.filter(
                Attendance.employee_name.in_(student_names)
            )
        
        attendance_records = attendance_records.order_by(Attendance.checkin_time.desc()).all()
        
        # Create CSV
        output = StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow([
            'Student Name',
            'Grade Level',
            'Section',
            'Date',
            'Check-in Time',
            'Check-out Time',
            'Status'
        ])
        
        # Write data
        for attendance_record in attendance_records:
            # Look up student info
            student_name_key = attendance_record.employee_name.strip().lower()
            student_record = students_dict.get(student_name_key)
            
            grade_level_val = student_record.grade_level if student_record and student_record.grade_level else 'N/A'
            section_val = student_record.section if student_record and student_record.section else 'N/A'
            
            writer.writerow([
                attendance_record.employee_name,
                grade_level_val,
                section_val,
                attendance_record.checkin_time.strftime('%Y-%m-%d'),
                attendance_record.checkin_time.strftime('%I:%M %p'),
                attendance_record.checkout_time.strftime('%I:%M %p') if attendance_record.checkout_time else 'N/A',
                attendance_record.status or 'Present'
            ])
        
        # Prepare response
        output.seek(0)
        filename = f"student_attendance_{start_date}_{end_date}.csv"
        
        return Response(
            output.getvalue(),
            mimetype='text/csv',
            headers={'Content-Disposition': f'attachment; filename={filename}'}
        )
        
    except Exception as e:
        print(f"Error exporting attendance: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500