# Combined app.py with user-provided new endpoints appended
from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from config import create_app, db
from models import User, Role, Attendance, Payroll, Transaction, Student, Employee, Module
from datetime import date, datetime, timedelta
from sqlalchemy import func, extract
from functools import wraps
from models import AuditTrail
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import random
from models import PasswordResetToken, PasswordChangeNotification
import json
from models import TransactionEditRequest, PayrollEditRequest

EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USER = 'johnpaulgatdula58@gmail.com'  # Your Gmail address
EMAIL_PASSWORD = 'sfpnmpswsygnridi'  # Your 16-character app password (no spaces)
EMAIL_FROM = 'NJSOMS ERP System <johnpaulgatdula58@gmail.com>'

app = create_app()



# ---------------- DAILY ATTENDANCE (Sun, Mon, Tue...) ----------------
def get_attendance_daily():
    data = []
    today = date.today()

    for i in range(6, -1, -1):
        day = today - timedelta(days=i)

        count = Attendance.query.filter(
            func.date(Attendance.checkin_time) == day
        ).count()

        data.append({
            "date": day.strftime('%a'),   # Sun, Mon, Tue, Wed...
            "count": count
        })

    return data


# ---------------- DAILY TRANSACTIONS (Sun, Mon, Tue...) ----------------
def get_transactions_daily():
    data = []
    today = date.today()

    for i in range(6, -1, -1):
        day = today - timedelta(days=i)

        total = db.session.query(func.sum(Transaction.amount)).filter(
            func.date(Transaction.txn_date) == day
        ).scalar() or 0

        data.append({
            "date": day.strftime('%a'),   # Sun, Mon, Tue
            "amount": float(total)
        })

    return data


# ---------------- WEEKLY ATTENDANCE (last 7 weeks) ----------------
def get_attendance_weekly():
    data = []
    today = date.today()

    # Get last Monday
    start_of_week = today - timedelta(days=today.weekday())

    for i in range(6, -1, -1):
        week_start = start_of_week - timedelta(days=i * 7)
        week_end = week_start + timedelta(days=6)

        count = Attendance.query.filter(
            func.date(Attendance.checkin_time) >= week_start,
            func.date(Attendance.checkin_time) <= week_end
        ).count()

        data.append({
            "week": f"{week_start.strftime('%b %d')} - {week_end.strftime('%b %d')}",
            "count": count
        })

    return data



# ---------------- WEEKLY TRANSACTIONS (last 7 weeks) ----------------
def get_transactions_weekly():
    data = []
    today = date.today()

    start_of_week = today - timedelta(days=today.weekday())

    for i in range(6, -1, -1):
        week_start = start_of_week - timedelta(days=i * 7)
        week_end = week_start + timedelta(days=6)

        total = db.session.query(func.sum(Transaction.amount)).filter(
            func.date(Transaction.txn_date) >= week_start,
            func.date(Transaction.txn_date) <= week_end
        ).scalar() or 0

        data.append({
            "week": f"{week_start.strftime('%b %d')} - {week_end.strftime('%b %d')}",
            "amount": float(total)
        })

    return data


# ---------------- MONTHLY ATTENDANCE (last 6 months) ----------------
def get_attendance_monthly():
    data = []
    today = date.today()

    for i in range(5, -1, -1):
        year = today.year
        month = today.month - i

        # Adjust year/month if past January
        while month <= 0:
            month += 12
            year -= 1

        month_start = date(year, month, 1)

        # find end of the month
        if month == 12:
            month_end = date(year + 1, 1, 1) - timedelta(days=1)
        else:
            month_end = date(year, month + 1, 1) - timedelta(days=1)

        count = Attendance.query.filter(
            func.date(Attendance.checkin_time) >= month_start,
            func.date(Attendance.checkin_time) <= month_end
        ).count()

        data.append({
            "month": month_start.strftime('%b'),
            "count": count
        })

    return data


# ---------------- MONTHLY TRANSACTIONS (last 6 months) ----------------
def get_transactions_monthly():
    data = []
    today = date.today()

    for i in range(5, -1, -1):
        year = today.year
        month = today.month - i

        while month <= 0:
            month += 12
            year -= 1

        month_start = date(year, month, 1)

        # end of the month
        if month == 12:
            month_end = date(year + 1, 1, 1) - timedelta(days=1)
        else:
            month_end = date(year, month + 1, 1) - timedelta(days=1)

        total = db.session.query(func.sum(Transaction.amount)).filter(
            func.date(Transaction.txn_date) >= month_start,
            func.date(Transaction.txn_date) <= month_end
        ).scalar() or 0

        data.append({
            "month": month_start.strftime('%b'),
            "amount": float(total)
        })

    return data


def send_email(to_email, subject, body):
    """Send email using SMTP"""
    try:
        msg = MIMEMultipart()
        msg['From'] = EMAIL_FROM
        msg['To'] = to_email
        msg['Subject'] = subject
        
        msg.attach(MIMEText(body, 'html'))
        
        server = smtplib.SMTP(EMAIL_HOST, EMAIL_PORT)
        server.starttls()
        server.login(EMAIL_USER, EMAIL_PASSWORD)
        text = msg.as_string()
        server.sendmail(EMAIL_USER, to_email, text)
        server.quit()
        return True
    except Exception as e:
        print(f"Email error: {e}")
        return False

def generate_otp():
    """Generate 6-digit OTP"""
    return ''.join([str(random.randint(0, 9)) for _ in range(6)])

# Register blueprint
from routes.attendance_routes import attendance
app.register_blueprint(attendance, url_prefix='/api')

from routes.registrar_routes import registrar
app.register_blueprint(registrar, url_prefix='/api')

from routes.accounting_routes import accounting
app.register_blueprint(accounting, url_prefix='/api')

from routes.payroll_routes import payroll
app.register_blueprint(payroll, url_prefix='/api')

from routes.teacher_routes import teacher
app.register_blueprint(teacher, url_prefix='/api')

with app.app_context():
    db.create_all()
    
    # Initialize default modules
    default_modules = [
        {'name': 'accounting', 'display_name': 'Accounting', 'description': 'Financial transactions and accounting', 'route_name': 'accounting_page', 'icon': 'accounting'},
        {'name': 'attendance', 'display_name': 'Attendance', 'description': 'Attendance tracking and management', 'route_name': 'attendance_page', 'icon': 'attendance'},
        {'name': 'payroll', 'display_name': 'Payroll', 'description': 'Employee payroll management', 'route_name': 'payroll_page', 'icon': 'payroll'},
        {'name': 'registrar', 'display_name': 'Registrar', 'description': 'Student registration and records', 'route_name': 'registrar_page', 'icon': 'registrar'},
        {'name': 'teacher', 'display_name': 'Teacher Portal', 'description': 'Teacher dashboard and tools', 'route_name': 'teacher.teacher_dashboard', 'icon': 'teacher'}
    ]
    
    for mod_data in default_modules:
        existing = Module.query.filter_by(name=mod_data['name']).first()
        if not existing:
            module = Module(
                name=mod_data['name'],
                display_name=mod_data['display_name'],
                description=mod_data['description'],
                route_name=mod_data['route_name'],
                icon=mod_data['icon']
            )
            db.session.add(module)
    
    try:
        db.session.commit()
    except:
        db.session.rollback()

# Add this helper function to manage role_ips dynamically
def get_role_ips():
    """Get role IPs from database users"""
    role_ips = {
        'admin': [],
        'attendance': [],
        'accounting': [],
        'registrar': [],
        'payroll': []
        # Note: 'teacher' role intentionally excluded - no IP restrictions
    }
    
    users = User.query.all()
    for user in users:
        role = Role.query.get(user.role_id)
        if role and user.ip_allowed and role.name in role_ips:
            if user.ip_allowed not in role_ips[role.name]:
                role_ips[role.name].append(user.ip_allowed)
    
    return role_ips
# --- Create test users (temporary) ---
@app.route('/create-test-users')
def create_test_users():
    roles = ['accounting', 'attendance', 'payroll', 'registrar', 'admin', 'teacher']  # Added 'teacher'
    for r in roles:
        if not Role.query.filter_by(name=r).first():
            db.session.add(Role(name=r))
    db.session.commit()

    # Replace the test_users list in create_test_users function
    test_users = [
        ('acct_user', 'test123', 'accounting', 'johnpaulgatdula24@gmail.com'),
        ('att_user', 'test123', 'attendance', None),
        ('pay_user', 'test123', 'payroll', None),
        ('reg_user', 'test123', 'registrar', None),
        ('admin_user', 'admin123', 'admin', None),
        ('teacher_user', 'test123', 'teacher', None)
    ]

    created_users = []
    for username, password, role_name, email in test_users:
        if User.query.filter_by(username=username).first():
            continue
        role = Role.query.filter_by(name=role_name).first()
        user = User(username=username, role_id=role.id, email=email)
        user.set_password(password)
        db.session.add(user)
        created_users.append(f"{username} / {password} / {role_name} / {email or 'No email'}")

    db.session.commit()
    return "<br>".join(created_users)


# --- Login page ---
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user_ip = request.remote_addr

        user = User.query.filter_by(username=username).first()
        if not user:
            return render_template('login.html', error="Invalid credentials")

        role = Role.query.get(user.role_id)
        role_name = role.name if role else None

        # --- IP restriction based on role (SKIP for teachers) ---
        if role_name != 'teacher':  # Teachers are exempt from IP restrictions
            role_ips = get_role_ips()  # This gets fresh data from DB
            allowed_ips = ['127.0.0.1']  # Always allow localhost
            
            if role_name and role_name in role_ips:
                allowed_ips += role_ips[role_name]

            # Also check the user's specific IP if set
            if user.ip_allowed and user.ip_allowed not in allowed_ips:
                allowed_ips.append(user.ip_allowed)

            if user_ip not in allowed_ips:
                return render_template('login.html', error=f"Access denied from IP {user_ip}")

        if not user.check_password(password):
            return render_template('login.html', error="Invalid credentials")

        session['user_id'] = user.id
        session['username'] = user.username
        session['role'] = role_name
        session['accessible_modules'] = user.get_accessible_modules()

        # Log successful login
        log_audit(
            action='Login',
            module='Authentication',
            details=f'User logged in successfully from IP {user_ip}'
        )      

        role_redirects = {
            'accounting': 'accounting_page',
            'attendance': 'attendance_page',
            'payroll': 'payroll_page',
            'registrar': 'registrar_page',
            'admin': 'admin_dashboard',
            'teacher': 'teacher.teacher_dashboard'
        }
        return redirect(url_for(role_redirects.get(session['role'], 'dashboard')))

    return render_template('login.html')


# --- Logout ---
@app.route('/logout')
def logout():
    if 'user_id' in session:
        log_audit('Logout', 'Authentication', 'User logged out')
    session.clear()
    return redirect(url_for('login'))


# --- Generic session check decorator ---
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def log_audit(action, module, details=None):
    """Log an audit trail entry"""
    try:
        if 'user_id' in session:
            audit = AuditTrail(
                user_id=session.get('user_id'),
                username=session.get('username'),
                ip_address=request.remote_addr,
                action=action,
                module=module,
                details=details
            )
            db.session.add(audit)
            db.session.commit()
    except Exception as e:
        print(f"Audit logging error: {e}")
        db.session.rollback()

# --- Dashboard page ---
@app.route('/dashboard')
@login_required
def dashboard():
    if session.get('role') != 'admin':
        return "Forbidden", 403
    
    from datetime import datetime, timedelta
    from sqlalchemy import func
    
    today = date.today()
    start_of_month = today.replace(day=1)
    
    # Attendance data
    checked_in_today = Attendance.query.filter(
        func.date(Attendance.checkin_time) == today
    ).count()
    
    checked_out_today = Attendance.query.filter(
        func.date(Attendance.checkout_time) == today
    ).count()
    
    checked_in_list = Attendance.query.filter(
        func.date(Attendance.checkin_time) == today
    ).all()
    
    checked_out_list = Attendance.query.filter(
        func.date(Attendance.checkout_time) == today
    ).all()
    
    # Weekly attendance trend (last 7 days)
    attendance_weekly = []
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        count = Attendance.query.filter(
            func.date(Attendance.checkin_time) == day
        ).count()
        attendance_weekly.append({
            'date': day.strftime('%a'),
            'count': count
        })
    
    # Monthly transactions (last 6 months)
    transactions_monthly = []
    for i in range(5, -1, -1):
        month_date = today - timedelta(days=i*30)
        month_start = month_date.replace(day=1)
        if i > 0:
            next_month = (month_date.replace(day=28) + timedelta(days=4)).replace(day=1)
            month_amount = db.session.query(
                func.sum(Transaction.amount)
            ).filter(
                func.date(Transaction.txn_date) >= month_start,
                func.date(Transaction.txn_date) < next_month
            ).scalar() or 0
        else:
            month_amount = db.session.query(
                func.sum(Transaction.amount)
            ).filter(
                func.date(Transaction.txn_date) >= month_start
            ).scalar() or 0
        
        transactions_monthly.append({
            'month': month_start.strftime('%b'),
            'amount': float(month_amount)
        })
    
    # Employee count
    total_employees = Employee.query.count()
    
    # Transaction stats
    total_transactions = Transaction.query.count()
    total_amount_collected = db.session.query(
        func.sum(Transaction.amount)
    ).scalar() or 0
    
    # Student count
    total_students = Student.query.count()
    
    # Payroll data
    payroll_data = {
        'count': Payroll.query.count(),
        'total': float(db.session.query(func.sum(Payroll.net_pay)).scalar() or 0)
    }
    
    # Get all users with role info
    users = []
    for u in User.query.all():
        role = Role.query.get(u.role_id)
        users.append({
            'id': u.id,
            'username': u.username,
            'role_id': u.role_id,
            'role_name': role.name if role else 'None',
            'ip_allowed': u.ip_allowed or 'Any'
        })
    
    # Get all roles
    roles = Role.query.all()
    
    return render_template('dashboard.html',
        email=session['username'],
        checked_in_today=checked_in_today,
        checked_out_today=checked_out_today,
        checked_in_list=checked_in_list,
        checked_out_list=checked_out_list,
        total_employees=total_employees,
        total_transactions=total_transactions,
        total_amount_collected=total_amount_collected,
        total_students=total_students,
        payroll_data=payroll_data,
        users=users,
        roles=roles,
        attendance_weekly=attendance_weekly,
        transactions_monthly=transactions_monthly
    )


# Helper function to check module access
def has_module_access(module_name):
    """Check if the current user has access to a specific module"""
    if session.get('role') == 'admin':
        return True
    if session.get('role') == module_name:
        return True
    accessible_modules = session.get('accessible_modules', [])
    return module_name in accessible_modules

# --- Module pages ---
@app.route('/attendance')
@login_required
def attendance_page():
    if not has_module_access('attendance'):
        return "Forbidden", 403
    log_audit('Access', 'Attendance', 'Accessed attendance module')
    return render_template('attendance.html')

@app.route('/payroll')
@login_required
def payroll_page():
    if not has_module_access('payroll'):
        return "Forbidden", 403
    log_audit('Access', 'Payroll', 'Accessed payroll module')
    return render_template('payroll.html')

@app.route('/accounting')
@login_required
def accounting_page():
    if not has_module_access('accounting'):
        return "Forbidden", 403
    log_audit('Access', 'Accounting', 'Accessed accounting module')
    return render_template('accounting.html')

@app.route('/registrar')
@login_required
def registrar_page():
    if not has_module_access('registrar'):
        return "Forbidden", 403
    log_audit('Access', 'Registrar', 'Accessed registrar module')
    return render_template('registrar.html')



@app.route('/admin-dashboard')
@login_required
def admin_dashboard():
    if session.get('role') != 'admin':
        return "Forbidden", 403
    
    log_audit('Access', 'Admin', 'Accessed admin dashboard')

    today = date.today()
    
    # Get counts
    total_students = Student.query.count()
    total_employees = Employee.query.count()
    
    checked_in_today = Attendance.query.filter(
        db.func.date(Attendance.checkin_time) == today
    ).count()
    
    checked_out_today = Attendance.query.filter(
        Attendance.checkout_time.isnot(None),
        db.func.date(Attendance.checkout_time) == today
    ).count()
    
    checked_in_list = Attendance.query.filter(
        db.func.date(Attendance.checkin_time) == today
    ).order_by(Attendance.checkin_time.desc()).all()
    
    checked_out_list = Attendance.query.filter(
        Attendance.checkout_time.isnot(None),
        db.func.date(Attendance.checkout_time) == today
    ).order_by(Attendance.checkout_time.desc()).all()
    
    total_transactions = Transaction.query.count()
    total_amount_collected = db.session.query(
        db.func.sum(Transaction.amount)
    ).scalar() or 0

    # Get ALL analytics data - FIXED: Call the functions properly
    attendance_daily = get_attendance_daily()
    transactions_daily = get_transactions_daily()
    attendance_weekly = get_attendance_weekly()
    transactions_weekly = get_transactions_weekly()
    attendance_monthly = get_attendance_monthly()
    transactions_monthly = get_transactions_monthly()
    payroll_data = get_payroll_summary()
    
    # Debug: Print the data to console
    print("=== DEBUG ANALYTICS DATA ===")
    print("Attendance Daily:", attendance_daily)
    print("Transactions Daily:", transactions_daily)
    print("Attendance Weekly:", attendance_weekly)
    print("Transactions Monthly:", transactions_monthly)
    print("===========================")
    
    # Get all users and roles for user management
    all_users = User.query.all()
    all_roles = Role.query.all()
    
    # Prepare user data with role names
    users_data = []
    for user in all_users:
        role = Role.query.get(user.role_id)
        users_data.append({
            'id': user.id,
            'username': user.username,
            'role_name': role.name if role else 'N/A',
            'role_id': user.role_id,
            'ip_allowed': user.ip_allowed or 'Not set',
            'email': user.email or ''
        })

        

    return render_template('dashboard.html',
        email=session['username'],
        total_students=total_students,
        total_employees=total_employees,
        checked_in_today=checked_in_today,
        checked_out_today=checked_out_today,
        checked_in_list=checked_in_list,
        checked_out_list=checked_out_list,
        total_transactions=total_transactions,
        total_amount_collected=total_amount_collected,
        attendance_daily=json.dumps(attendance_daily),
        transactions_daily=json.dumps(transactions_daily),
        attendance_weekly=json.dumps(attendance_weekly),
        transactions_weekly=json.dumps(transactions_weekly),
        attendance_monthly=json.dumps(attendance_monthly),
        transactions_monthly=json.dumps(transactions_monthly),
        payroll_data=payroll_data,
        users=users_data,
        roles=all_roles
    )

# =======================
# GET ALL TRANSACTION EDIT REQUESTS (Dashboard)
# =======================


def get_transactions_monthly():
    """Get transaction totals for the last 6 months"""
    data = []
    today = date.today()
    
    for i in range(5, -1, -1):
        # Calculate the start of the target month
        months_back = i
        year = today.year
        month = today.month - months_back
        
        while month <= 0:
            month += 12
            year -= 1
        
        month_start = date(year, month, 1)
        
        # Calculate the end of the month
        if month == 12:
            month_end = date(year + 1, 1, 1) - timedelta(days=1)
        else:
            month_end = date(year, month + 1, 1) - timedelta(days=1)
        
        # Get total for this month
        total = db.session.query(
            func.sum(Transaction.amount)
        ).filter(
            func.date(Transaction.txn_date) >= month_start,
            func.date(Transaction.txn_date) <= month_end
        ).scalar() or 0
        
        data.append({
            'month': month_start.strftime('%b'),
            'amount': float(total)
        })
    
    return data


def get_payroll_summary():
    """Get payroll summary"""
    total_payroll = db.session.query(
        func.sum(Payroll.net_pay)
    ).scalar() or 0
    
    payroll_count = Payroll.query.count()
    
    return {
        'total': float(total_payroll),
        'count': payroll_count
    }

# =======================
# APPROVE OR REJECT TRANSACTION EDIT REQUEST
# =======================
@app.route('/api/transaction-edit/<int:request_id>/<string:status>', methods=['PUT'])
@login_required
def handle_transaction_edit_request(request_id, status):
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403

    if status not in ["approved", "rejected"]:
        return jsonify({'error': 'Invalid status'}), 400

    data = request.get_json() or {}
    admin_notes = data.get("admin_notes", "")

    req = TransactionEditRequest.query.get(request_id)
    if not req:
        return jsonify({'error': 'Request not found'}), 404

    req.status = status
    req.admin_notes = admin_notes
    req.reviewed_by = session.get('user_id')
    req.reviewed_at = datetime.utcnow()

    db.session.commit()

    return jsonify({'message': f'Request {status} successfully'}), 200


# --- User Management API Endpoints ---
@app.route('/api/users', methods=['GET'])
@login_required
def get_users():
    """Get all users"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        users = User.query.all()
        users_data = []
        for user in users:
            role = Role.query.get(user.role_id)
            user_modules = [{'id': m.id, 'name': m.name, 'display_name': m.display_name} for m in user.modules]
            users_data.append({
                'id': user.id,
                'username': user.username,
                'role_id': user.role_id,
                'role_name': role.name if role else 'N/A',
                'ip_allowed': user.ip_allowed or '',
                'email': user.email or '',
                'modules': user_modules,
                'module_count': len(user_modules)
            })
        return jsonify(users_data), 200
    except Exception as e:
        print(f"Error getting users: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Server error: {str(e)}'}), 500


@app.route('/api/users', methods=['POST'])
@login_required
def create_user():
    """Create a new user"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        data = request.json
        print("Received data:", data)  # Debug log
        
        # Validate required fields
        username = data.get('username', '').strip()
        password = data.get('password', '')
        role_id = data.get('role_id')
        ip_allowed = data.get('ip_allowed', '').strip()
        email = data.get('email', '').strip()
        
        print(f"Username: {username}, Password: *****, Role ID: {role_id}, IP: {ip_allowed}")  # Debug
        
        if not username:
            return jsonify({'error': 'Username is required'}), 400
        
        if not password:
            return jsonify({'error': 'Password is required'}), 400
        
        if not role_id:
            return jsonify({'error': 'Role is required'}), 400
        
        if not ip_allowed:
            return jsonify({'error': 'IP address is required'}), 400
        
        # Check if username already exists
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            return jsonify({'error': 'Username already exists'}), 400
        
        # Validate IP format (basic check)
        ip_parts = ip_allowed.split('.')
        if len(ip_parts) != 4:
            return jsonify({'error': 'Invalid IP address format. Expected format: xxx.xxx.xxx.xxx'}), 400
        
        for part in ip_parts:
            if not part.isdigit():
                return jsonify({'error': 'Invalid IP address format. All parts must be numbers'}), 400
            if not (0 <= int(part) <= 255):
                return jsonify({'error': 'Invalid IP address format. Each part must be between 0 and 255'}), 400
        
        # Verify role exists
        role = Role.query.get(role_id)
        if not role:
            return jsonify({'error': 'Invalid role selected'}), 400
        
        # Create new user
        user = User(
            username=username,
            role_id=role_id,
            ip_allowed=ip_allowed,
            email=email if email else None
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        print(f"User created successfully: {user.id}, {user.username}")  # Debug
        
        return jsonify({
            'message': 'User created successfully',
            'id': user.id,
            'username': user.username,
            'role_name': role.name,
            'ip_allowed': user.ip_allowed
        }), 201
        
    except Exception as e:
        db.session.rollback()
        print(f"Error creating user: {str(e)}")  # Debug
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Server error: {str(e)}'}), 500


@app.route('/api/users/<int:user_id>', methods=['PUT'])
@login_required
def update_user(user_id):
    """Update an existing user"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        data = request.json
        print("Update data:", data)  # Debug
        
        # Update username if provided
        if 'username' in data and data['username'].strip():
            new_username = data['username'].strip()
            existing = User.query.filter_by(username=new_username).first()
            if existing and existing.id != user_id:
                return jsonify({'error': 'Username already exists'}), 400
            user.username = new_username
        
        # Update role if provided
        if 'role_id' in data:
            role = Role.query.get(data['role_id'])
            if not role:
                return jsonify({'error': 'Invalid role selected'}), 400
            user.role_id = data['role_id']
        
        # Update IP if provided
        if 'ip_allowed' in data:
            ip_allowed = data['ip_allowed'].strip()
            if not ip_allowed:
                return jsonify({'error': 'IP address is required'}), 400
            
            # Validate IP format
            ip_parts = ip_allowed.split('.')
            if len(ip_parts) != 4:
                return jsonify({'error': 'Invalid IP address format'}), 400
            
            for part in ip_parts:
                if not part.isdigit() or not (0 <= int(part) <= 255):
                    return jsonify({'error': 'Invalid IP address format'}), 400
            
            user.ip_allowed = ip_allowed
        
        # ADD THIS â€” Update email
        if 'email' in data:
            user.email = data['email'].strip() if data['email'] else None
        
        # Update password if provided
        if 'password' in data and data['password']:
            user.set_password(data['password'])
        
        # Commit all changes
        db.session.commit()
        
        role = Role.query.get(user.role_id)
        return jsonify({
            'message': 'User updated successfully',
            'id': user.id,
            'username': user.username,
            'role_name': role.name if role else 'N/A',
            'ip_allowed': user.ip_allowed,
            'email': user.email
        }), 200
        
    except Exception as e:
        db.session.rollback()
        print(f"Error updating user: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Server error: {str(e)}'}), 500



@app.route('/api/users/<int:user_id>', methods=['DELETE'])
@login_required
def delete_user(user_id):
    """Delete a user"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Prevent deleting yourself
        if user.id == session.get('user_id'):
            return jsonify({'error': 'Cannot delete your own account'}), 400
        
        username = user.username  # Save for response message
        
        db.session.delete(user)
        db.session.commit()
        
        return jsonify({
            'message': f'User "{username}" deleted successfully'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        print(f"Error deleting user: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Server error: {str(e)}'}), 500


# --- Module Management API Endpoints ---
@app.route('/api/modules', methods=['GET'])
@login_required
def get_modules():
    """Get all available modules"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        modules = Module.query.all()
        return jsonify([m.to_dict() for m in modules]), 200
    except Exception as e:
        print(f"Error getting modules: {str(e)}")
        return jsonify({'error': f'Server error: {str(e)}'}), 500


@app.route('/api/users/<int:user_id>/modules', methods=['GET'])
@login_required
def get_user_modules(user_id):
    """Get modules assigned to a specific user"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        user_module_ids = [m.id for m in user.modules]
        all_modules = Module.query.all()
        
        modules_data = []
        for module in all_modules:
            modules_data.append({
                'id': module.id,
                'name': module.name,
                'display_name': module.display_name,
                'assigned': module.id in user_module_ids
            })
        
        return jsonify({
            'user_id': user_id,
            'username': user.username,
            'modules': modules_data
        }), 200
    except Exception as e:
        print(f"Error getting user modules: {str(e)}")
        return jsonify({'error': f'Server error: {str(e)}'}), 500


@app.route('/api/users/<int:user_id>/modules', methods=['PUT'])
@login_required
def update_user_modules(user_id):
    """Update modules assigned to a specific user"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        data = request.json
        module_ids = data.get('module_ids', [])
        
        # Clear existing module assignments
        user.modules = []
        
        # Add new module assignments
        for module_id in module_ids:
            module = Module.query.get(module_id)
            if module:
                user.modules.append(module)
        
        db.session.commit()
        
        log_audit(
            action='Update',
            module='Admin',
            details=f'Updated module access for user {user.username}'
        )
        
        return jsonify({
            'message': f'Modules updated for user {user.username}',
            'user_id': user.id,
            'assigned_modules': [m.name for m in user.modules]
        }), 200
        
    except Exception as e:
        db.session.rollback()
        print(f"Error updating user modules: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Server error: {str(e)}'}), 500


@app.route('/debug-attendance')
@login_required
def debug_attendance():
    today = date.today()
    all_attendance = Attendance.query.all()
    today_checkins = Attendance.query.filter(
        db.func.date(Attendance.checkin_time) == today
    ).all()
    
    debug_html = f"""
    <h2>Debug Attendance Data</h2>
    <p><strong>Today's Date:</strong> {today}</p>
    <p><strong>Total Attendance Records in DB:</strong> {len(all_attendance)}</p>
    <p><strong>Today's Check-ins Found:</strong> {len(today_checkins)}</p>
    
    <h3>All Attendance Records:</h3>
    <table border="1" cellpadding="5">
        <tr>
            <th>ID</th>
            <th>Employee Name</th>
            <th>Department</th>
            <th>Check-in Time</th>
            <th>Check-out Time</th>
        </tr>
    """
    
    for att in all_attendance:
        debug_html += f"""
        <tr>
            <td>{att.id}</td>
            <td>{att.employee_name or 'N/A'}</td>
            <td>{att.department or 'N/A'}</td>
            <td>{att.checkin_time}</td>
            <td>{att.checkout_time or 'Not checked out'}</td>
        </tr>
        """
    
    debug_html += """
    </table>
    
    <h3>Today's Records (filtered):</h3>
    <ul>
    """
    
    for att in today_checkins:
        debug_html += f"<li>{att.employee_name} - {att.checkin_time}</li>"
    
    debug_html += "</ul>"
    
    return debug_html


# --- Set admin IP ---
with app.app_context():
    admin_user = User.query.filter_by(username='admin_user').first()
    if admin_user:
        admin_user.ip_allowed = '192.168.1.101'
        db.session.commit()
        print("Updated:", admin_user.username, admin_user.ip_allowed)

# Add this debug route to your app.py (temporary, for debugging)
@app.route('/debug-users')
def debug_users():
    """Debug route to see all users in the database"""
    users = User.query.all()
    
    html = f"""
    <html>
    <head>
        <title>Debug Users</title>
        <style>
            body {{ font-family: Arial; padding: 20px; }}
            table {{ border-collapse: collapse; width: 100%; margin-top: 20px; }}
            th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
            th {{ background-color: #c71c0f; color: white; }}
            tr:nth-child(even) {{ background-color: #f2f2f2; }}
            h1 {{ color: #c71c0f; }}
        </style>
    </head>
    <body>
        <h1>All Users in Database</h1>
        <p><strong>Total Users:</strong> {len(users)}</p>
        <table>
            <tr>
                <th>ID</th>
                <th>Username</th>
                <th>Role ID</th>
                <th>Role Name</th>
                <th>IP Allowed</th>
            </tr>
    """
    
    
    for user in users:
        role = Role.query.get(user.role_id)
        role_name = role.name if role else 'N/A'
        html += f"""
            <tr>
                <td>{user.id}</td>
                <td>{user.username}</td>
                <td>{user.role_id}</td>
                <td>{role_name}</td>
                <td>{user.ip_allowed or 'Not set'}</td>
            </tr>
        """
    
    html += """
        </table>
        <br>
        <a href="/admin-dashboard">Ã¢â€ Â Back to Dashboard</a>
    </body>
    </html>
    """
    
    return html

# Add this temporary route to your app.py to update your admin IP
@app.route('/update-my-ip')
def update_my_ip():
    """Update the logged-in user's IP to current IP"""
    current_ip = request.remote_addr
    
    # Update admin_user IP
    admin_user = User.query.filter_by(username='admin_user').first()
    if admin_user:
        old_ip = admin_user.ip_allowed
        admin_user.ip_allowed = current_ip
        db.session.commit()
        return f"""
        <html>
        <body style="font-family: Arial; padding: 20px;">
            <h2>IP Updated Successfully!</h2>
            <p><strong>User:</strong> {admin_user.username}</p>
            <p><strong>Old IP:</strong> {old_ip}</p>
            <p><strong>New IP:</strong> {current_ip}</p>
            <br>
            <a href="/admin-dashboard">Go to Dashboard</a>
        </body>
        </html>
        """
    else:
        return "Admin user not found", 404
    
    # --- Audit Trail API Endpoints ---
@app.route('/api/audit-trail', methods=['GET'])
@login_required
def get_audit_trail():
    """Get audit trail records with optional filters"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        # Get query parameters for filtering
        module_filter = request.args.get('module', '')
        action_filter = request.args.get('action', '')
        username_filter = request.args.get('username', '')
        limit = int(request.args.get('limit', 100))
        
        # Build query
        query = AuditTrail.query
        
        if module_filter:
            query = query.filter(AuditTrail.module == module_filter)
        
        if action_filter:
            query = query.filter(AuditTrail.action == action_filter)
        
        if username_filter:
            query = query.filter(AuditTrail.username.ilike(f'%{username_filter}%'))
        
        # Get records ordered by most recent first
        records = query.order_by(AuditTrail.timestamp.desc()).limit(limit).all()
        
        # Format response
        audit_data = []
        for record in records:
            audit_data.append({
                'id': record.id,
                'username': record.username,
                'ip_address': record.ip_address,
                'action': record.action,
                'module': record.module,
                'details': record.details,
                'timestamp': record.timestamp.strftime('%Y-%m-%d %H:%M:%S')
            })
        
        return jsonify(audit_data), 200
        
    except Exception as e:
        print(f"Error getting audit trail: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/audit-trail/stats', methods=['GET'])
@login_required
def get_audit_stats():
    """Get audit trail statistics"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        total_logs = AuditTrail.query.count()
        
        # Get counts by module
        module_stats = db.session.query(
            AuditTrail.module,
            func.count(AuditTrail.id)
        ).group_by(AuditTrail.module).all()
        
        # Get counts by action
        action_stats = db.session.query(
            AuditTrail.action,
            func.count(AuditTrail.id)
        ).group_by(AuditTrail.action).all()
        
        # Get unique users
        unique_users = db.session.query(
            func.count(func.distinct(AuditTrail.username))
        ).scalar()
        
        return jsonify({
            'total_logs': total_logs,
            'unique_users': unique_users,
            'by_module': dict(module_stats),
            'by_action': dict(action_stats)
        }), 200
        
    except Exception as e:
        print(f"Error getting audit stats: {e}")
        return jsonify({'error': str(e)}), 500
    
    # --- Password Reset Routes ---
@app.route('/api/forgot-password', methods=['POST'])
def forgot_password():
    """Send OTP to user's email"""
    try:
        data = request.json
        username = data.get('username', '').strip()
        
        if not username:
            return jsonify({'error': 'Username is required'}), 400
        
        user = User.query.filter_by(username=username).first()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        if not user.email:
            return jsonify({'error': 'No email address associated with this account. Please contact the administrator.'}), 400
        
        # Generate OTP
        otp = generate_otp()
        
        # Calculate expiry (10 minutes from now)
        expires_at = datetime.now() + timedelta(minutes=10)
        
        # Save token to database
        token = PasswordResetToken(
            user_id=user.id,
            token=otp,
            expires_at=expires_at
        )
        db.session.add(token)
        db.session.commit()
        
        # Send email
        email_body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; padding: 20px;">
            <div style="max-width: 600px; margin: 0 auto; background: #f9f9f9; padding: 30px; border-radius: 10px;">
                <h2 style="color: #c71c0f;">Password Reset Request</h2>
                <p>Hello <strong>{user.username}</strong>,</p>
                <p>You have requested to reset your password. Please use the following verification code:</p>
                <div style="background: white; padding: 20px; border-radius: 5px; text-align: center; margin: 20px 0;">
                    <h1 style="color: #c71c0f; letter-spacing: 10px; margin: 0;">{otp}</h1>
                </div>
                <p><strong>This code will expire in 10 minutes.</strong></p>
                <p>If you did not request this password reset, please ignore this email.</p>
                <hr style="border: none; border-top: 1px solid #ddd; margin: 20px 0;">
                <p style="color: #666; font-size: 12px;">NJSOMS ERP System</p>
            </div>
        </body>
        </html>
        """
        
        if send_email(user.email, 'Password Reset - NJSOMS ERP', email_body):
            return jsonify({'message': f'Verification code sent to {user.email}'}), 200
        else:
            return jsonify({'error': 'Failed to send email. Please try again.'}), 500
            
    except Exception as e:
        db.session.rollback()
        print(f"Forgot password error: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/verify-otp', methods=['POST'])
def verify_otp():
    """Verify OTP code"""
    try:
        data = request.json
        username = data.get('username', '').strip()
        otp = data.get('otp', '').strip()
        
        if not username or not otp:
            return jsonify({'error': 'Username and OTP are required'}), 400
        
        user = User.query.filter_by(username=username).first()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Find valid token
        token = PasswordResetToken.query.filter_by(
            user_id=user.id,
            token=otp,
            used=False
        ).filter(
            PasswordResetToken.expires_at > datetime.now()
        ).first()
        
        if not token:
            return jsonify({'error': 'Invalid or expired code'}), 400
        
        return jsonify({'message': 'Code verified successfully'}), 200
        
    except Exception as e:
        print(f"Verify OTP error: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/reset-password', methods=['POST'])
def reset_password():
    """Reset user password"""
    try:
        data = request.json
        username = data.get('username', '').strip()
        new_password = data.get('new_password', '')
        
        if not username or not new_password:
            return jsonify({'error': 'Username and new password are required'}), 400
        
        if len(new_password) < 6:
            return jsonify({'error': 'Password must be at least 6 characters'}), 400
        
        user = User.query.filter_by(username=username).first()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Find and mark token as used
        token = PasswordResetToken.query.filter_by(
            user_id=user.id,
            used=False
        ).filter(
            PasswordResetToken.expires_at > datetime.now()
        ).first()
        
        if not token:
            return jsonify({'error': 'Invalid or expired reset session'}), 400
        
        # Update password
        user.set_password(new_password)
        token.used = True
        
        # Create notification for admin
        notification = PasswordChangeNotification(
            user_id=user.id,
            username=user.username,
            ip_address=request.remote_addr
        )
        db.session.add(notification)
        
        db.session.commit()
        
        # Log audit trail
        log_audit('Password Reset', 'Authentication', f'User {username} reset their password via forgot password flow')
        
        return jsonify({'message': 'Password reset successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        print(f"Reset password error: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/password-notifications', methods=['GET'])
@login_required
def get_password_notifications():
    """Get password change notifications for admin"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        notifications = PasswordChangeNotification.query.order_by(
            PasswordChangeNotification.timestamp.desc()
        ).limit(50).all()
        
        data = []
        for notif in notifications:
            data.append({
                'id': notif.id,
                'username': notif.username,
                'ip_address': notif.ip_address,
                'timestamp': notif.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                'read': notif.read
            })
        
        return jsonify(data), 200
        
    except Exception as e:
        print(f"Error getting notifications: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/password-notifications/<int:notif_id>/mark-read', methods=['POST'])
@login_required
def mark_notification_read(notif_id):
    """Mark notification as read"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        notif = PasswordChangeNotification.query.get(notif_id)
        if not notif:
            return jsonify({'error': 'Notification not found'}), 404
        
        notif.read = True
        db.session.commit()
        
        return jsonify({'message': 'Marked as read'}), 200
        
    except Exception as e:
        db.session.rollback()
        print(f"Error marking notification: {e}")
        return jsonify({'error': str(e)}), 500
    
    # Add these routes after your existing routes in app.py

@app.route('/api/analytics/attendance/daily')
@login_required
def api_attendance_daily():
    """API endpoint for daily attendance data"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    return jsonify(get_attendance_daily())

@app.route('/api/analytics/transactions/daily')
@login_required
def api_transactions_daily():
    """API endpoint for daily transactions data"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    return jsonify(get_transactions_daily())

@app.route('/api/analytics/attendance/weekly')
@login_required
def api_attendance_weekly():
    """API endpoint for weekly attendance data"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    return jsonify(get_attendance_weekly())

@app.route('/api/analytics/transactions/weekly')
@login_required
def api_transactions_weekly():
    """API endpoint for weekly transactions data"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    # For now, return monthly data - you can modify this
    return jsonify(get_transactions_monthly())

@app.route('/api/transaction-edit-requests', methods=['GET'])
@login_required
def get_transaction_edit_requests():
    """Get all transaction edit requests (admin only)"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        status_filter = request.args.get('status', '')
        
        query = TransactionEditRequest.query
        
        if status_filter:
            query = query.filter_by(status=status_filter)
        
        requests = query.order_by(TransactionEditRequest.requested_at.desc()).all()
        
        return jsonify([req.to_dict() for req in requests]), 200
        
    except Exception as e:
        print(f"Error getting edit requests: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/transaction-edit-requests/<int:request_id>/approve', methods=['POST'])
@login_required
def approve_edit_request(request_id):
    """Approve a transaction edit request"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        edit_request = TransactionEditRequest.query.get(request_id)
        if not edit_request:
            return jsonify({'error': 'Request not found'}), 404
        
        if edit_request.status != 'pending':
            return jsonify({'error': 'Request already processed'}), 400
        
        data = request.get_json()
        admin_notes = data.get('admin_notes', '')
        
        edit_request.status = 'approved'
        edit_request.reviewed_by = session['user_id']
        edit_request.reviewed_at = datetime.now()
        edit_request.admin_notes = admin_notes
        
        db.session.commit()
        
        log_audit(
            action='Approve',
            module='Admin',
            details=f'Approved edit request #{request_id} for transaction #{edit_request.transaction_id}'
        )
        
        return jsonify({
            'message': 'Edit request approved successfully',
            'request': edit_request.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        print(f"Error approving request: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/transaction-edit-requests/<int:request_id>/reject', methods=['POST'])
@login_required
def reject_edit_request(request_id):
    """Reject a transaction edit request"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        edit_request = TransactionEditRequest.query.get(request_id)
        if not edit_request:
            return jsonify({'error': 'Request not found'}), 404
        
        if edit_request.status != 'pending':
            return jsonify({'error': 'Request already processed'}), 400
        
        data = request.get_json()
        admin_notes = data.get('admin_notes', '')
        
        if not admin_notes:
            return jsonify({'error': 'Please provide a reason for rejection'}), 400
        
        edit_request.status = 'rejected'
        edit_request.reviewed_by = session['user_id']
        edit_request.reviewed_at = datetime.now()
        edit_request.admin_notes = admin_notes
        
        db.session.commit()
        
        log_audit(
            action='Reject',
            module='Admin',
            details=f'Rejected edit request #{request_id} for transaction #{edit_request.transaction_id}'
        )
        
        return jsonify({
            'message': 'Edit request rejected',
            'request': edit_request.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        print(f"Error rejecting request: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/transaction-edit-requests/stats', methods=['GET'])
@login_required
def get_edit_request_stats():
    """Get statistics for transaction edit requests"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        pending_count = TransactionEditRequest.query.filter_by(status='pending').count()
        approved_count = TransactionEditRequest.query.filter_by(status='approved').count()
        rejected_count = TransactionEditRequest.query.filter_by(status='rejected').count()
        total_count = TransactionEditRequest.query.count()
        
        return jsonify({
            'pending': pending_count,
            'approved': approved_count,
            'rejected': rejected_count,
            'total': total_count
        }), 200
        
    except Exception as e:
        print(f"Error getting stats: {e}")
        return jsonify({'error': str(e)}), 500


# ============ USER ENDPOINTS FOR TRANSACTION EDIT REQUESTS ============

@app.route('/api/transactions/request-edit/<int:transaction_id>', methods=['POST'])
@login_required
def request_transaction_edit(transaction_id):
    """Create a transaction edit request (for accounting users)"""
    try:
        transaction = Transaction.query.get(transaction_id)
        if not transaction:
            return jsonify({'error': 'Transaction not found'}), 404
        
        data = request.get_json()
        reason = data.get('reason', '').strip()
        
        if not reason:
            return jsonify({'error': 'Please provide a reason for the edit request'}), 400
        
        existing = TransactionEditRequest.query.filter_by(
            transaction_id=transaction_id,
            requested_by=session['user_id'],
            status='pending'
        ).first()
        
        if existing:
            return jsonify({'error': 'You already have a pending request for this transaction'}), 400
        
        edit_request = TransactionEditRequest(
            transaction_id=transaction_id,
            user_id=session['user_id'],
            requested_by=session['user_id'],
            reason=reason,
            status='pending'
        )
        
        db.session.add(edit_request)
        db.session.commit()
        
        log_audit(
            action='Request Edit',
            module='Accounting',
            details=f'Requested edit for transaction #{transaction_id}'
        )
        
        return jsonify({
            'message': 'Edit request submitted successfully',
            'request': edit_request.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        print(f"Error creating edit request: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/transaction-edit/user-requests', methods=['GET'])
@login_required
def get_my_transaction_edit_requests():
    """Get all edit requests made by the current user (for accounting module)"""
    try:
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'error': 'Unauthorized'}), 401

        # Get all requests made by this user
        requests = TransactionEditRequest.query.filter_by(
            requested_by=user_id
        ).order_by(TransactionEditRequest.requested_at.desc()).all()

        result = []
        for req in requests:
            # Get transaction details
            txn = Transaction.query.get(req.transaction_id)
            student = Student.query.get(txn.student_id) if txn else None
            
            result.append({
                "id": req.id,
                "transaction_id": req.transaction_id,
                "reason": req.reason,
                "status": req.status,
                "admin_notes": req.admin_notes,
                "requested_at": req.requested_at.strftime("%Y-%m-%d %H:%M:%S") if req.requested_at else None,
                "reviewed_at": req.reviewed_at.strftime("%Y-%m-%d %H:%M:%S") if req.reviewed_at else None,
                "transaction": {
                    "id": txn.id if txn else None,
                    "student_name": student.full_name if student else "Unknown",
                    "amount": float(txn.amount) if txn else 0,
                    "purpose": txn.purpose if txn else "",
                    "receipt_no": txn.receipt_no if txn else "",
                    "txn_date": txn.txn_date.strftime("%Y-%m-%d") if txn else None
                } if txn else None
            })

        return jsonify(result), 200
        
    except Exception as e:
        print(f"Error getting user edit requests: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/transaction-edit/user-status/<int:txn_id>', methods=['GET'])
@login_required
def get_my_transaction_edit_status(txn_id):
    """Check if current user has an edit request for this transaction"""
    try:
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'error': 'Unauthorized'}), 401

        # Get the most recent request for this transaction by this user
        req = TransactionEditRequest.query.filter_by(
            transaction_id=txn_id,
            requested_by=user_id
        ).order_by(TransactionEditRequest.requested_at.desc()).first()

        if not req:
            return jsonify({'status': 'none'}), 200

        return jsonify({
            'id': req.id,
            'status': req.status,
            'admin_notes': req.admin_notes,
            'requested_at': req.requested_at.strftime('%Y-%m-%d %H:%M:%S') if req.requested_at else None,
            'reviewed_at': req.reviewed_at.strftime('%Y-%m-%d %H:%M:%S') if req.reviewed_at else None
        }), 200
        
    except Exception as e:
        print(f"Error checking edit status: {e}")
        return jsonify({'error': str(e)}), 500


# ============ ADMIN ENDPOINTS - MANAGE REQUESTS ============

@app.route('/api/transaction-edit/requests', methods=['GET'])
@login_required
def get_all_edit_requests_admin():
    """Get all transaction edit requests (admin only)"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        status_filter = request.args.get('status', '')
        
        query = TransactionEditRequest.query
        
        if status_filter:
            query = query.filter_by(status=status_filter)
        
        requests = query.order_by(TransactionEditRequest.requested_at.desc()).all()
        
        return jsonify([req.to_dict() for req in requests]), 200
        
    except Exception as e:
        print(f"Error getting edit requests: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/transaction-edit/<int:request_id>/approved', methods=['PUT'])
@login_required  
def admin_approve_edit_request(request_id):
    """Approve a transaction edit request (admin only)"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        edit_request = TransactionEditRequest.query.get(request_id)
        if not edit_request:
            return jsonify({'error': 'Request not found'}), 404
        
        if edit_request.status != 'pending':
            return jsonify({'error': 'Request already processed'}), 400
        
        data = request.get_json() or {}
        admin_notes = data.get('admin_notes', '')
        
        edit_request.status = 'approved'
        edit_request.reviewed_by = session['user_id']
        edit_request.reviewed_at = datetime.now()
        edit_request.admin_notes = admin_notes
        
        db.session.commit()
        
        log_audit('Approve', 'Admin', f'Approved edit request #{request_id}')
        
        return jsonify({
            'message': 'Edit request approved',
            'request': edit_request.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        print(f"Error approving request: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/transaction-edit/<int:request_id>/rejected', methods=['PUT'])
@login_required
def admin_reject_edit_request(request_id):
    """Reject a transaction edit request (admin only)"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        edit_request = TransactionEditRequest.query.get(request_id)
        if not edit_request:
            return jsonify({'error': 'Request not found'}), 404
        
        if edit_request.status != 'pending':
            return jsonify({'error': 'Request already processed'}), 400
        
        data = request.get_json() or {}
        admin_notes = data.get('admin_notes', '')
        
        if not admin_notes:
            return jsonify({'error': 'Please provide a reason for rejection'}), 400
        
        edit_request.status = 'rejected'
        edit_request.reviewed_by = session['user_id']
        edit_request.reviewed_at = datetime.now()
        edit_request.admin_notes = admin_notes
        
        db.session.commit()
        
        log_audit('Reject', 'Admin', f'Rejected edit request #{request_id}')
        
        return jsonify({
            'message': 'Edit request rejected',
            'request': edit_request.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        print(f"Error rejecting request: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/transactions/edit-requests', methods=['GET'])
@login_required
def get_user_transaction_edit_requests():
    """List user's own transaction edit requests"""
    try:
        requests_list = TransactionEditRequest.query.filter_by(
            requested_by=session['user_id']
        ).order_by(TransactionEditRequest.requested_at.desc()).all()
        
        return jsonify([req.to_dict() for req in requests_list]), 200
        
    except Exception as e:
        print(f"Error getting user edit requests: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/transactions/can-edit/<int:transaction_id>', methods=['GET'])
@login_required
def can_edit_transaction(transaction_id):
    """Check if user can edit transaction (has approved request or is admin)"""
    try:
        if session.get('role') == 'admin':
            return jsonify({'can_edit': True, 'reason': 'admin'}), 200
        
        approved_request = TransactionEditRequest.query.filter_by(
            transaction_id=transaction_id,
            requested_by=session['user_id'],
            status='approved'
        ).first()
        
        if approved_request:
            return jsonify({'can_edit': True, 'reason': 'approved', 'request_id': approved_request.id}), 200
        
        pending_request = TransactionEditRequest.query.filter_by(
            transaction_id=transaction_id,
            requested_by=session['user_id'],
            status='pending'
        ).first()
        
        if pending_request:
            return jsonify({'can_edit': False, 'reason': 'pending', 'request_id': pending_request.id}), 200
        
        return jsonify({'can_edit': False, 'reason': 'no_request'}), 200
        
    except Exception as e:
        print(f"Error checking edit permission: {e}")
        return jsonify({'error': str(e)}), 500


# ============ USER ENDPOINTS FOR PAYROLL EDIT REQUESTS ============

@app.route('/api/payroll/request-edit/<int:payroll_id>', methods=['POST'])
@login_required
def request_payroll_edit(payroll_id):
    """Create a payroll edit request (for payroll users)"""
    try:
        payroll_record = Payroll.query.get(payroll_id)
        if not payroll_record:
            return jsonify({'error': 'Payroll record not found'}), 404
        
        data = request.get_json()
        reason = data.get('reason', '').strip()
        
        if not reason:
            return jsonify({'error': 'Please provide a reason for the edit request'}), 400
        
        existing = PayrollEditRequest.query.filter_by(
            payroll_id=payroll_id,
            requested_by=session['user_id'],
            status='pending'
        ).first()
        
        if existing:
            return jsonify({'error': 'You already have a pending request for this payroll record'}), 400
        
        edit_request = PayrollEditRequest(
            payroll_id=payroll_id,
            user_id=session['user_id'],
            requested_by=session['user_id'],
            reason=reason,
            status='pending'
        )
        
        db.session.add(edit_request)
        db.session.commit()
        
        log_audit(
            action='Request Edit',
            module='Payroll',
            details=f'Requested edit for payroll record #{payroll_id}'
        )
        
        return jsonify({
            'message': 'Edit request submitted successfully',
            'request': edit_request.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        print(f"Error creating payroll edit request: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/payroll/edit-requests', methods=['GET'])
@login_required
def get_user_payroll_edit_requests():
    """List user's own payroll edit requests"""
    try:
        requests_list = PayrollEditRequest.query.filter_by(
            requested_by=session['user_id']
        ).order_by(PayrollEditRequest.requested_at.desc()).all()
        
        return jsonify([req.to_dict() for req in requests_list]), 200
        
    except Exception as e:
        print(f"Error getting user payroll edit requests: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/payroll/can-edit/<int:payroll_id>', methods=['GET'])
@login_required
def can_edit_payroll(payroll_id):
    """Check if user can edit payroll (has approved request or is admin)"""
    try:
        if session.get('role') == 'admin':
            return jsonify({'can_edit': True, 'reason': 'admin'}), 200
        
        approved_request = PayrollEditRequest.query.filter_by(
            payroll_id=payroll_id,
            requested_by=session['user_id'],
            status='approved'
        ).first()
        
        if approved_request:
            return jsonify({'can_edit': True, 'reason': 'approved', 'request_id': approved_request.id}), 200
        
        pending_request = PayrollEditRequest.query.filter_by(
            payroll_id=payroll_id,
            requested_by=session['user_id'],
            status='pending'
        ).first()
        
        if pending_request:
            return jsonify({'can_edit': False, 'reason': 'pending', 'request_id': pending_request.id}), 200
        
        return jsonify({'can_edit': False, 'reason': 'no_request'}), 200
        
    except Exception as e:
        print(f"Error checking payroll edit permission: {e}")
        return jsonify({'error': str(e)}), 500


# ============ ADMIN ENDPOINTS FOR PAYROLL EDIT REQUESTS ============

@app.route('/api/payroll-edit-requests', methods=['GET'])
@login_required
def get_payroll_edit_requests():
    """Get all payroll edit requests (admin only)"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        status_filter = request.args.get('status', '')
        
        query = PayrollEditRequest.query
        
        if status_filter:
            query = query.filter_by(status=status_filter)
        
        requests_list = query.order_by(PayrollEditRequest.requested_at.desc()).all()
        
        return jsonify([req.to_dict() for req in requests_list]), 200
        
    except Exception as e:
        print(f"Error getting payroll edit requests: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/payroll-edit-requests/<int:request_id>/approve', methods=['POST'])
@login_required
def approve_payroll_edit_request(request_id):
    """Approve a payroll edit request"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        edit_request = PayrollEditRequest.query.get(request_id)
        if not edit_request:
            return jsonify({'error': 'Request not found'}), 404
        
        if edit_request.status != 'pending':
            return jsonify({'error': 'Request already processed'}), 400
        
        data = request.get_json()
        admin_notes = data.get('admin_notes', '')
        
        edit_request.status = 'approved'
        edit_request.reviewed_by = session['user_id']
        edit_request.reviewed_at = datetime.now()
        edit_request.admin_notes = admin_notes
        
        db.session.commit()
        
        log_audit(
            action='Approve',
            module='Admin',
            details=f'Approved payroll edit request #{request_id} for payroll #{edit_request.payroll_id}'
        )
        
        return jsonify({
            'message': 'Payroll edit request approved successfully',
            'request': edit_request.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        print(f"Error approving payroll request: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/payroll-edit-requests/<int:request_id>/reject', methods=['POST'])
@login_required
def reject_payroll_edit_request(request_id):
    """Reject a payroll edit request"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        edit_request = PayrollEditRequest.query.get(request_id)
        if not edit_request:
            return jsonify({'error': 'Request not found'}), 404
        
        if edit_request.status != 'pending':
            return jsonify({'error': 'Request already processed'}), 400
        
        data = request.get_json()
        admin_notes = data.get('admin_notes', '')
        
        if not admin_notes:
            return jsonify({'error': 'Please provide a reason for rejection'}), 400
        
        edit_request.status = 'rejected'
        edit_request.reviewed_by = session['user_id']
        edit_request.reviewed_at = datetime.now()
        edit_request.admin_notes = admin_notes
        
        db.session.commit()
        
        log_audit(
            action='Reject',
            module='Admin',
            details=f'Rejected payroll edit request #{request_id} for payroll #{edit_request.payroll_id}'
        )
        
        return jsonify({
            'message': 'Payroll edit request rejected',
            'request': edit_request.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        print(f"Error rejecting payroll request: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/payroll-edit-requests/stats', methods=['GET'])
@login_required
def get_payroll_edit_request_stats():
    """Get statistics for payroll edit requests"""
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    
    try:
        pending_count = PayrollEditRequest.query.filter_by(status='pending').count()
        approved_count = PayrollEditRequest.query.filter_by(status='approved').count()
        rejected_count = PayrollEditRequest.query.filter_by(status='rejected').count()
        total_count = PayrollEditRequest.query.count()
        
        return jsonify({
            'pending': pending_count,
            'approved': approved_count,
            'rejected': rejected_count,
            'total': total_count
        }), 200
        
    except Exception as e:
        print(f"Error getting payroll stats: {e}")
        return jsonify({'error': str(e)}), 500

    
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)

# ---- USER PROVIDED UPDATED ENDPOINTS (ADDED) ----

# ============ COMBINED ENDPOINT FOR DASHBOARD ============

@app.route('/api/transaction-edit/<int:request_id>/approved', methods=['PUT'])
@login_required
def approve_transaction_edit(request_id):
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    try:
        edit_request = TransactionEditRequest.query.get(request_id)
        if not edit_request:
            return jsonify({'error': 'Request not found'}), 404
        if edit_request.status != 'pending':
            return jsonify({'error': 'Request already processed'}), 400
        data = request.get_json() or {}
        admin_notes = data.get('admin_notes', '')
        edit_request.status = 'approved'
        edit_request.reviewed_by = session['user_id']
        edit_request.reviewed_at = datetime.now()
        edit_request.admin_notes = admin_notes
        db.session.commit()
        log_audit('Approve','Admin',f'Approved edit request #{request_id}')
        return jsonify({'message': 'Edit request approved','request': edit_request.to_dict()}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/transaction-edit/<int:request_id>/rejected', methods=['PUT'])
@login_required
def reject_transaction_edit(request_id):
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    try:
        edit_request = TransactionEditRequest.query.get(request_id)
        if not edit_request:
            return jsonify({'error': 'Request not found'}), 404
        if edit_request.status != 'pending':
            return jsonify({'error': 'Request already processed'}), 400
        data = request.get_json() or {}
        admin_notes = data.get('admin_notes', '')
        if not admin_notes:
            return jsonify({'error': 'Please provide a reason for rejection'}), 400
        edit_request.status = 'rejected'
        edit_request.reviewed_by = session['user_id']
        edit_request.reviewed_at = datetime.now()
        edit_request.admin_notes = admin_notes
        db.session.commit()
        log_audit('Reject','Admin',f'Rejected edit request #{request_id}')
        return jsonify({'message': 'Edit request rejected','request': edit_request.to_dict()}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/transaction-edit/user-status/<int:txn_id>', methods=['GET'])
@login_required
def get_transaction_edit_request_status(txn_id):
    """Return the current user's edit request status for this transaction"""
    
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'error': 'Unauthorized'}), 401

    # Look up the user's edit request for this transaction
    req = TransactionEditRequest.query.filter_by(
        transaction_id=txn_id,
        requester_id=user_id
    ).order_by(TransactionEditRequest.requested_at.desc()).first()

    if not req:
        return jsonify({'status': 'none'})  # No request exists

    return jsonify({
        'id': req.id,
        'status': req.status,             # pending / approved / rejected
        'admin_notes': req.admin_notes,
        'requested_at': req.requested_at.strftime('%Y-%m-%d %H:%M:%S')
    })


# ============ PAYROLL EDIT REQUEST FIXES ============
@app.route('/api/payroll-edit-requests/<int:request_id>/approve', methods=['POST'])
@login_required
def approve_payroll_request(request_id):
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    try:
        edit_request = PayrollEditRequest.query.get(request_id)
        if not edit_request:
            return jsonify({'error': 'Request not found'}), 404
        if edit_request.status != 'pending':
            return jsonify({'error': f'Request already {edit_request.status}'}), 400
        data = request.get_json() or {}
        admin_notes = data.get('admin_notes', '')
        edit_request.status = 'approved'
        edit_request.reviewed_by = session['user_id']
        edit_request.reviewed_at = datetime.now()
        edit_request.admin_notes = admin_notes
        db.session.commit()
        log_audit('Approve','Admin',f'Approved payroll edit request #{request_id}')
        return jsonify({'message': 'Payroll edit request approved','request': edit_request.to_dict()}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/payroll-edit-requests/<int:request_id>/reject', methods=['POST'])
@login_required
def reject_payroll_request(request_id):
    if session.get('role') != 'admin':
        return jsonify({'error': 'Forbidden'}), 403
    try:
        edit_request = PayrollEditRequest.query.get(request_id)
        if not edit_request:
            return jsonify({'error': 'Request not found'}), 404
        if edit_request.status != 'pending':
            return jsonify({'error': f'Request already {edit_request.status}'}), 400
        data = request.get_json() or {}
        admin_notes = data.get('admin_notes', '')
        if not admin_notes:
            return jsonify({'error': 'Please provide a reason for rejection'}), 400
        edit_request.status = 'rejected'
        edit_request.reviewed_by = session['user_id']
        edit_request.reviewed_at = datetime.now()
        edit_request.admin_notes = admin_notes
        db.session.commit()
        log_audit('Reject','Admin',f'Rejected payroll edit request #{request_id}')
        return jsonify({'message': 'Payroll edit request rejected','request': edit_request.to_dict()}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)