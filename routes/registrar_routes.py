from flask import Blueprint, request, jsonify, send_file, current_app
from models import db, Student
from sqlalchemy import or_
import json
import io
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from datetime import datetime
import os

registrar = Blueprint('registrar', __name__)

# ===================== STUDENT ROUTES =====================

@registrar.route('/students/list', methods=['GET'])
def list_students():
    """Get all students or search by query - returns minimal info (for name-only table)"""
    try:
        search_query = request.args.get('q', '').strip()
        grade_filter = request.args.get('grade', '').strip()
        section_filter = request.args.get('section', '').strip()
        year_filter = request.args.get('year', '').strip()
        
        query = Student.query
        
        # Apply filters
        if grade_filter:
            query = query.filter(Student.grade_level == grade_filter)
        if section_filter:
            query = query.filter(Student.section == section_filter)
        if year_filter:
            query = query.filter(Student.year_enrolled == year_filter)
        
        # Apply search
        if search_query:
            query = query.filter(
                or_(
                    Student.full_name.ilike(f'%{search_query}%'),
                    Student.grade_level.ilike(f'%{search_query}%'),
                    Student.section.ilike(f'%{search_query}%')
                )
            )
        
        students = query.all()
        
        result = []
        for student in students:
            result.append({
                'id': student.id,
                'full_name': student.full_name,
                'grade_level': student.grade_level or '',
                'section': student.section or ''
            })
        
        return jsonify({'success': True, 'students': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@registrar.route('/students/filters', methods=['GET'])
def get_filters():
    """Get unique grade levels, sections, and years for filtering"""
    try:
        grades = db.session.query(Student.grade_level).distinct().filter(Student.grade_level != '').all()
        sections = db.session.query(Student.section).distinct().filter(Student.section != '').all()
        years = db.session.query(Student.year_enrolled).distinct().filter(Student.year_enrolled != '').all()
        
        return jsonify({
            'success': True,
            'grades': sorted([g[0] for g in grades if g[0]]),
            'sections': sorted([s[0] for s in sections if s[0]]),
            'years': sorted([y[0] for y in years if y[0]], reverse=True)
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@registrar.route('/students/detail/<int:student_id>', methods=['GET'])
def student_detail(student_id):
    """Return full student profile (including subjects, grades, schedule)"""
    try:
        student = Student.query.get(student_id)
        if not student:
            return jsonify({'success': False, 'error': 'Student not found'}), 404
        
        profile = {
            'id': student.id,
            'full_name': student.full_name,
            'grade_level': student.grade_level or '',
            'section': student.section or '',
            'year_enrolled': student.year_enrolled or '',
            'guardian_contact': student.guardian_contact or '',
            'date_of_birth': student.date_of_birth or '',
            'father_name': student.father_name or '',
            'father_contact': student.father_contact or '',
            'mother_name': student.mother_name or '',
            'mother_contact': student.mother_contact or '',
            'subjects': student.get_subjects(),
            'schedule': student.get_schedule(),
            'extra_notes': student.extra_notes or ''
        }
        
        return jsonify({'success': True, 'student': profile})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@registrar.route('/students/add', methods=['POST'])
def add_student():
    """Add a new student with extended fields"""
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['full_name', 'grade_level', 'section', 'year_enrolled', 
                          'guardian_contact', 'date_of_birth', 'father_name', 
                          'father_contact', 'mother_name', 'mother_contact']
        
        for field in required_fields:
            if not data.get(field, '').strip():
                field_name = field.replace('_', ' ').title()
                return jsonify({'success': False, 'error': f'{field_name} is required'}), 400
        
        new_student = Student(
            full_name=data['full_name'].strip(),
            grade_level=data['grade_level'].strip(),
            section=data['section'].strip(),
            year_enrolled=data['year_enrolled'].strip(),
            guardian_contact=data['guardian_contact'].strip(),
            date_of_birth=data['date_of_birth'].strip(),
            father_name=data['father_name'].strip(),
            father_contact=data['father_contact'].strip(),
            mother_name=data['mother_name'].strip(),
            mother_contact=data['mother_contact'].strip(),
            extra_notes=data.get('extra_notes', '').strip()
        )
        
        # Subjects: expect list of {subject, q1, q2, q3, q4} objects
        subjects = data.get('subjects', [])
        if isinstance(subjects, list):
            new_student.set_subjects(subjects)
        else:
            try:
                new_student.set_subjects(json.loads(subjects))
            except Exception:
                new_student.set_subjects([])
        
        # Schedule: expect list of {day, subject, time, teacher}
        schedule = data.get('schedule', [])
        if isinstance(schedule, list):
            new_student.set_schedule(schedule)
        else:
            try:
                new_student.set_schedule(json.loads(schedule))
            except Exception:
                new_student.set_schedule([])
        
        db.session.add(new_student)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Student {data["full_name"]} added successfully',
            'student_id': new_student.id
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@registrar.route('/students/update/<int:student_id>', methods=['PUT'])
def update_student(student_id):
    """Update student information including extended fields"""
    try:
        student = Student.query.get(student_id)
        if not student:
            return jsonify({'success': False, 'error': 'Student not found'}), 404
        
        data = request.get_json()
        
        # Validate required fields if present
        required_fields = ['full_name', 'grade_level', 'section', 'year_enrolled', 
                          'guardian_contact', 'date_of_birth', 'father_name', 
                          'father_contact', 'mother_name', 'mother_contact']
        
        for field in required_fields:
            if field in data and not data[field].strip():
                field_name = field.replace('_', ' ').title()
                return jsonify({'success': False, 'error': f'{field_name} is required'}), 400
        
        if 'full_name' in data:
            student.full_name = data['full_name'].strip()
        if 'grade_level' in data:
            student.grade_level = data['grade_level'].strip()
        if 'section' in data:
            student.section = data['section'].strip()
        if 'year_enrolled' in data:
            student.year_enrolled = data['year_enrolled'].strip()
        if 'guardian_contact' in data:
            student.guardian_contact = data['guardian_contact'].strip()
        if 'date_of_birth' in data:
            student.date_of_birth = data['date_of_birth'].strip()
        if 'father_name' in data:
            student.father_name = data['father_name'].strip()
        if 'father_contact' in data:
            student.father_contact = data['father_contact'].strip()
        if 'mother_name' in data:
            student.mother_name = data['mother_name'].strip()
        if 'mother_contact' in data:
            student.mother_contact = data['mother_contact'].strip()
        if 'extra_notes' in data:
            student.extra_notes = data['extra_notes'].strip()
        
        # Subjects and schedule (receive list or JSON string)
        if 'subjects' in data:
            subjects = data.get('subjects', [])
            if isinstance(subjects, list):
                student.set_subjects(subjects)
            else:
                try:
                    student.set_subjects(json.loads(subjects))
                except Exception:
                    pass
        
        if 'schedule' in data:
            schedule = data.get('schedule', [])
            if isinstance(schedule, list):
                student.set_schedule(schedule)
            else:
                try:
                    student.set_schedule(json.loads(schedule))
                except Exception:
                    pass
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Student updated successfully'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@registrar.route('/students/delete/<int:student_id>', methods=['DELETE'])
def delete_student(student_id):
    """Delete a student"""
    try:
        student = Student.query.get(student_id)
        if not student:
            return jsonify({'success': False, 'error': 'Student not found'}), 404
        
        db.session.delete(student)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Student deleted successfully'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


# ---------------- PDF EXPORT ----------------
def generate_student_pdf_bytes(student: Student):
    """
    Generate a PDF (bytes) for a student using reportlab.
    Returns BytesIO with the PDF content.
    """
    buffer = io.BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter

    # Try to add logo at top center
    logo_added = False
    try:
        logo_path = os.path.join(current_app.root_path, 'static', 'images', 'logo.jpg')
        if os.path.exists(logo_path):
            logo = ImageReader(logo_path)
            # Position at top center
            logo_width = 80
            logo_height = 80
            x_position = (width - logo_width) / 2
            p.drawImage(logo, x_position, height - 100, width=logo_width, height=logo_height, preserveAspectRatio=True, mask='auto')
            logo_added = True
    except Exception as e:
        print(f"Could not load logo: {e}")

    # Adjust starting Y position based on whether logo was added
    y_start = height - 120 if logo_added else height - 50

    # Title
    p.setFont("Helvetica-Bold", 16)
    title_text = "Student Information Report"
    title_width = p.stringWidth(title_text, "Helvetica-Bold", 16)
    p.drawString((width - title_width) / 2, y_start, title_text)

    p.setFont("Helvetica", 10)
    date_text = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    date_width = p.stringWidth(date_text, "Helvetica", 10)
    p.drawString((width - date_width) / 2, y_start - 20, date_text)
    p.line(40, y_start - 25, width - 40, y_start - 25)

    y = y_start - 45
    line_height = 14

    def write(k, v):
        nonlocal y
        p.setFont("Helvetica-Bold", 10)
        p.drawString(40, y, f"{k}:")
        p.setFont("Helvetica", 10)
        p.drawString(160, y, str(v))
        y -= line_height

    # Basic info
    write("Full Name", student.full_name or "")
    write("Grade Level", student.grade_level or "")
    write("Section", student.section or "")
    write("Year Enrolled", student.year_enrolled or "")
    write("Date of Birth", student.date_of_birth or "")
    write("Guardian Contact", student.guardian_contact or "")

    y -= 6
    p.setFont("Helvetica-Bold", 12)
    p.drawString(40, y, "Parent / Guardian Information")
    y -= line_height

    write("Father Name", student.father_name or "")
    write("Father Contact", student.father_contact or "")
    write("Mother Name", student.mother_name or "")
    write("Mother Contact", student.mother_contact or "")

    # Subjects & grades
    y -= 6
    p.setFont("Helvetica-Bold", 12)
    p.drawString(40, y, "Subjects & Grades")
    y -= line_height

    subjects = student.get_subjects()
    if not subjects:
        p.setFont("Helvetica", 10)
        p.drawString(40, y, "No subjects recorded")
        y -= line_height
    else:
        p.setFont("Helvetica-Bold", 9)
        p.drawString(50, y, "Subject")
        p.drawString(200, y, "Q1")
        p.drawString(250, y, "Q2")
        p.drawString(300, y, "Q3")
        p.drawString(350, y, "Q4")
        y -= line_height
        
        p.setFont("Helvetica", 9)
        for s in subjects:
            subj = s.get('subject', '')
            q1 = s.get('q1', '-')
            q2 = s.get('q2', '-')
            q3 = s.get('q3', '-')
            q4 = s.get('q4', '-')
            p.drawString(50, y, subj)
            p.drawString(200, y, str(q1))
            p.drawString(250, y, str(q2))
            p.drawString(300, y, str(q3))
            p.drawString(350, y, str(q4))
            y -= line_height
            if y < 80:
                p.showPage()
                y = height - 80

    # Schedule
    y -= 6
    p.setFont("Helvetica-Bold", 12)
    p.drawString(40, y, "Class Schedule")
    y -= line_height

    schedule = student.get_schedule()
    if not schedule:
        p.setFont("Helvetica", 10)
        p.drawString(40, y, "No schedule recorded")
        y -= line_height
    else:
        p.setFont("Helvetica-Bold", 9)
        p.drawString(50, y, "Day")
        p.drawString(120, y, "Time")
        p.drawString(240, y, "Subject")
        p.drawString(380, y, "Teacher")
        y -= line_height
        
        p.setFont("Helvetica", 9)
        for entry in schedule:
            day = entry.get('day', '')
            time = entry.get('time', '')
            subj = entry.get('subject', '')
            teacher = entry.get('teacher', '-')
            p.drawString(50, y, day)
            p.drawString(120, y, time)
            p.drawString(240, y, subj)
            p.drawString(380, y, teacher)
            y -= line_height
            if y < 80:
                p.showPage()
                y = height - 80

    # Extra notes
    y -= 6
    if student.extra_notes:
        p.setFont("Helvetica-Bold", 12)
        p.drawString(40, y, "Notes")
        y -= line_height
        p.setFont("Helvetica", 10)
        for line in (student.extra_notes or "").splitlines():
            p.drawString(50, y, line)
            y -= line_height
            if y < 80:
                p.showPage()
                y = height - 80

    p.showPage()
    p.save()
    buffer.seek(0)
    return buffer


@registrar.route('/students/download/<int:student_id>', methods=['GET'])
def download_student_pdf(student_id):
    """Return a PDF file for the student"""
    try:
        student = Student.query.get(student_id)
        if not student:
            return "Student not found", 404

        pdf_io = generate_student_pdf_bytes(student)
        filename = f"{student.full_name.replace(' ', '_')}_profile.pdf"
        return send_file(
            pdf_io,
            as_attachment=True,
            download_name=filename,
            mimetype='application/pdf'
        )
    except Exception as e:
        return str(e), 500