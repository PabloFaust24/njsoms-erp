from flask import Blueprint, request, jsonify
from models import db, Attendance, User, Employee, Student
from werkzeug.utils import secure_filename
from datetime import datetime, date, time
import os
import xlrd
import openpyxl

attendance = Blueprint('attendance', __name__)

# Upload config
BASE_DIR = os.path.dirname(__file__)
UPLOAD_FOLDER = os.path.join(BASE_DIR, '..', 'uploads')
ALLOWED_EXTENSIONS = {'xls', 'xlsx'}
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def parse_excel_file(filepath):
    """Parse Excel file and extract: user_id, name, department, date, time_in, time_out"""
    ext = filepath.rsplit('.', 1)[1].lower()
    rows_out = []
    
    if ext == 'xls':
        wb = xlrd.open_workbook(filepath)
        ws = wb.sheet_by_index(0)
        # Skip first 2 header rows, start from row 2
        for r in range(2, ws.nrows):
            raw = []
            for c in range(6):
                if c < ws.ncols:
                    cell = ws.cell(r, c)
                    
                    # Check if it's a date/time cell
                    if cell.ctype == xlrd.XL_CELL_DATE:
                        try:
                            # Convert Excel date to Python datetime
                            date_tuple = xlrd.xldate_as_tuple(cell.value, wb.datemode)
                            # Check if year is valid (it's a full date)
                            if date_tuple[0] > 0:
                                dt = datetime(*date_tuple)
                                # Column 3 is Date - format as date
                                if c == 3:
                                    raw.append(dt.strftime("%Y-%m-%d"))
                                # Columns 4-5 are times - format as time
                                else:
                                    raw.append(dt.strftime("%H:%M:%S"))
                            else:
                                # Year is 0 - it's a time-only value
                                # Use a dummy date (1900-01-01) to create datetime, then extract time
                                time_tuple = date_tuple[3:]  # Get (hour, minute, second)
                                dt = datetime(1900, 1, 1, *time_tuple)
                                raw.append(dt.strftime("%H:%M:%S"))
                        except Exception as e:
                            print(f"Date conversion error at row {r}, col {c}: {e}, value: {cell.value}")
                            raw.append('')
                    
                    elif cell.ctype == xlrd.XL_CELL_EMPTY:
                        raw.append('')
                    
                    else:
                        # Convert number to string, remove .0 for integers
                        val = cell.value
                        if isinstance(val, float) and val.is_integer():
                            raw.append(str(int(val)))
                        else:
                            raw.append(str(val).strip())
                else:
                    raw.append('')
            
            rows_out.append({
                'user_id': str(raw[0]).strip() if raw[0] else '',
                'name': str(raw[1]).strip() if raw[1] else '',
                'department': str(raw[2]).strip() if raw[2] else '',
                'date': str(raw[3]).strip() if raw[3] else '',
                'time_in': str(raw[4]).strip() if raw[4] else '',
                'time_out': str(raw[5]).strip() if raw[5] else ''
            })
    else:
        # xlsx
        wb = openpyxl.load_workbook(filepath, data_only=True)
        ws = wb.active
        for idx, row in enumerate(ws.iter_rows(values_only=True)):
            # Skip first 2 header rows
            if idx < 2:
                continue
            cells = list(row[:6]) + [''] * max(0, 6 - len(row))
            rows_out.append({
                'user_id': str(cells[0]).strip() if cells[0] else '',
                'name': str(cells[1]).strip() if cells[1] else '',
                'department': str(cells[2]).strip() if cells[2] else '',
                'date': str(cells[3]).strip() if cells[3] else '',
                'time_in': str(cells[4]).strip() if cells[4] else '',
                'time_out': str(cells[5]).strip() if cells[5] else ''
            })
    print("DEBUG inside parse_excel_file:", rows_out)
    return rows_out

def parse_time(s):
    """Parse time string HH:MM or HH:MM:SS -> time object"""
    if not s:
        return None
    s = s.strip()
    for fmt in ("%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(s, fmt).time()
        except:
            pass
    return None

def parse_date(s):
    """Parse date string -> date object"""
    if not s:
        return None
    s = s.strip()
    
    # Handle datetime strings that come from Excel (e.g., "2025-11-27 00:00:00")
    if ' ' in s:
        s = s.split(' ')[0]  # Take only the date part before the space
    
    # Try multiple date formats
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except:
            pass
    return None

def match_student_info(name):
    """Match attendance name with student in registrar database"""
    if not name:
        return None, None
    
    # Try exact match first
    student = Student.query.filter(Student.full_name.ilike(name.strip())).first()
    
    # If no exact match, try fuzzy matching (contains)
    if not student:
        name_parts = name.strip().split()
        if len(name_parts) >= 2:
            # Try matching with first and last name
            first_name = name_parts[0]
            last_name = name_parts[-1]
            student = Student.query.filter(
                db.and_(
                    Student.full_name.ilike(f'%{first_name}%'),
                    Student.full_name.ilike(f'%{last_name}%')
                )
            ).first()
    
    if student:
        return student.grade_level, student.section
    
    return None, None

@attendance.route('/attendance/preview', methods=['POST'])
def preview_file():
    """Return parsed rows for preview"""
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': 'No file'}), 400
    
    file = request.files['file']
    if file.filename == '' or not allowed_file(file.filename):
        return jsonify({'success': False, 'error': 'Invalid file'}), 400
    
    filename = secure_filename(file.filename)
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file.save(filepath)
    
    try:
        data = parse_excel_file(filepath)
    finally:
        try:
            os.remove(filepath)
        except:
            pass
    
    return jsonify({'success': True, 'data': data})

@attendance.route('/attendance/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': 'No file'}), 400
    
    file = request.files['file']
    if file.filename == '' or not allowed_file(file.filename):
        return jsonify({'success': False, 'error': 'Invalid file'}), 400
    
    filename = secure_filename(file.filename)
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file.save(filepath)

    # Debug: confirm file exists
    print("Saved file to:", filepath, "Exists:", os.path.exists(filepath))
    
    try:
        rows = parse_excel_file(filepath)

        # Debug: show parsed rows
        print("DEBUG after parse:", rows)
        print("DEBUG number of rows:", len(rows))

    except Exception as e:
        try:
            os.remove(filepath)
        except:
            pass
        return jsonify({'success': False, 'error': f'Parse error: {e}'}), 500

    
    uploaded = 0
    failed = []
    
    for r in rows:
        try:
            name = r.get('name', '').strip()
            department = r.get('department', '').strip()
            date_str = r.get('date', '').strip()
            tin_str = r.get('time_in', '').strip()
            tout_str = r.get('time_out', '').strip()
            
            # Skip rows with no name or "Total" rows
            if not name or 'total' in name.lower():
                print(f"SKIPPING row: name={name}")
                continue
            
            # Match student info from registrar database
            grade_level, section = match_student_info(name)
            
            # Parse date and times
            date_obj = parse_date(date_str)
            if not date_obj:
                failed.append(f'{name} (bad date: {date_str})')
                print(f"FAILED to parse date for {name}: {date_str}")
                continue
            
            tin_time = parse_time(tin_str)
            tout_time = parse_time(tout_str)
            
            # Combine date + time
            checkin_dt = datetime.combine(date_obj, tin_time) if tin_time else datetime.combine(date_obj, time(0, 0))
            checkout_dt = datetime.combine(date_obj, tout_time) if tout_time else None
            
            # Determine status
            if tin_time and tout_time:
                status = 'Present'
            elif tin_time and not tout_time:
                status = 'Present'
            elif not tin_time and tout_time:
                status = 'Partial'
            else:
                status = 'Absent'
            
            # Create record with Excel data and matched student info
            rec = Attendance(
                user_id=None,
                employee_name=name,
                department=department,
                grade_level=grade_level,
                section=section,
                checkin_time=checkin_dt,
                checkout_time=checkout_dt,
                status=status,
                sms_status='Uploaded'
            )
            db.session.add(rec)
            uploaded += 1
            print(f"SUCCESS: Added {name} - Grade {grade_level} Section {section} - {date_obj} - {tin_time} to {tout_time}")
            
        except Exception as ex:
            failed.append(f'{name}: {ex}')
            print(f"ERROR processing row: {ex}")
            continue
    
    try:
        db.session.commit()
        print(f"COMMITTED {uploaded} records to database")
    except Exception as e:
        db.session.rollback()
        print(f"COMMIT FAILED: {e}")
        return jsonify({'success': False, 'error': f'Database error: {e}'}), 500
    
    try:
        os.remove(filepath)
    except:
        pass
    
    return jsonify({
        'success': True,
        'uploaded': uploaded,
        'failed_count': len(failed),
        'failed': failed
    })
      
@attendance.route('/attendance/records', methods=['GET'])
def records():
    """Get all attendance records with grade and section"""
    recs = Attendance.query.order_by(Attendance.checkin_time.desc()).all()
    out = []
    for r in recs:
        checkin_str = r.checkin_time.strftime("%Y-%m-%d %H:%M:%S") if r.checkin_time else ''
        checkout_str = r.checkout_time.strftime("%Y-%m-%d %H:%M:%S") if r.checkout_time else ''
        
        # Use employee_name from Excel, fallback to user.username if needed
        name = r.employee_name if r.employee_name else (r.user.username if r.user else 'Unknown')
        department = r.department if r.department else ''
        
        out.append({
            'id': r.id,
            'name': name or '',
            'department': department,
            'grade_level': r.grade_level or '',
            'section': r.section or '',
            'checkin_time': checkin_str,
            'checkout_time': checkout_str,
            'status': r.status or ''
        })
    
    return jsonify(out)

@attendance.route('/attendance/grades-sections', methods=['GET'])
def get_grades_sections():
    """Get unique grades and sections from attendance records"""
    try:
        # Get unique grade levels and sections
        grades = db.session.query(Attendance.grade_level).distinct().filter(
            Attendance.grade_level.isnot(None),
            Attendance.grade_level != ''
        ).all()
        
        sections = db.session.query(Attendance.section).distinct().filter(
            Attendance.section.isnot(None),
            Attendance.section != ''
        ).all()
        
        grades_list = sorted([g[0] for g in grades if g[0]])
        sections_list = sorted([s[0] for s in sections if s[0]])
        
        return jsonify({
            'success': True,
            'grades': grades_list,
            'sections': sections_list
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# --- DELETE ONE RECORD ---
@attendance.route('/attendance/delete/<int:record_id>', methods=['DELETE'])
def delete_record(record_id):
    rec = Attendance.query.get(record_id)
    if not rec:
        return jsonify({'success': False, 'error': 'Record not found'}), 404

    try:
        db.session.delete(rec)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


# --- CLEAR ALL RECORDS ---
@attendance.route('/attendance/clear', methods=['DELETE'])
def clear_all_records():
    try:
        Attendance.query.delete()
        db.session.commit()
        return jsonify({'success': True, 'message': 'All attendance cleared'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500
    
    # --- DELETE BY DATE FILTERS ---
@attendance.route('/attendance/delete-by-date', methods=['DELETE'])
def delete_by_date():
    """Delete attendance records filtered by year, month, and/or day"""
    try:
        year = request.args.get('year')
        month = request.args.get('month')
        day = request.args.get('day')
        
        if not year and not month and not day:
            return jsonify({'success': False, 'error': 'At least one date filter required'}), 400
        
        query = Attendance.query
        
        # Build filter based on provided parameters
        if year and month and day:
            # Specific date
            date_str = f"{year}-{month}-{day}"
            query = query.filter(db.func.date(Attendance.checkin_time) == date_str)
        elif year and month:
            # Specific month in year
            query = query.filter(
                db.func.strftime('%Y', Attendance.checkin_time) == year,
                db.func.strftime('%m', Attendance.checkin_time) == month
            )
        elif year and day:
            # Specific day across all months in year
            query = query.filter(
                db.func.strftime('%Y', Attendance.checkin_time) == year,
                db.func.strftime('%d', Attendance.checkin_time) == day
            )
        elif month and day:
            # Specific day and month across all years
            query = query.filter(
                db.func.strftime('%m', Attendance.checkin_time) == month,
                db.func.strftime('%d', Attendance.checkin_time) == day
            )
        elif year:
            # All records in year
            query = query.filter(db.func.strftime('%Y', Attendance.checkin_time) == year)
        elif month:
            # All records in month (across all years)
            query = query.filter(db.func.strftime('%m', Attendance.checkin_time) == month)
        elif day:
            # All records on day (across all months/years)
            query = query.filter(db.func.strftime('%d', Attendance.checkin_time) == day)
        
        deleted_count = query.delete(synchronize_session=False)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'deleted_count': deleted_count,
            'message': f'Deleted {deleted_count} record(s)'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500