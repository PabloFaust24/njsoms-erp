from datetime import datetime
from config import db, bcrypt
import json
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

# Many-to-Many association table for User-Role relationship
user_roles = db.Table('user_roles',
    db.Column('user_id', db.Integer, db.ForeignKey('user.id'), primary_key=True),
    db.Column('role_id', db.Integer, db.ForeignKey('role.id'), primary_key=True)
)

# Many-to-Many association table for User-Module relationship
user_modules = db.Table('user_modules',
    db.Column('user_id', db.Integer, db.ForeignKey('user.id'), primary_key=True),
    db.Column('module_id', db.Integer, db.ForeignKey('module.id'), primary_key=True)
)

# MODULES - System modules that can be assigned to users
class Module(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    display_name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(255))
    route_name = db.Column(db.String(100))
    icon = db.Column(db.String(50))
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'display_name': self.display_name,
            'description': self.description,
            'route_name': self.route_name,
            'icon': self.icon
        }

# ROLES
class Role(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True)

# USERS
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(120), unique=False, nullable=True)
    role_id = db.Column(db.Integer, db.ForeignKey('role.id'))
    ip_allowed = db.Column(db.String(20))
    last_login = db.Column(db.DateTime)
    
    roles = db.relationship('Role', secondary=user_roles, backref=db.backref('users', lazy='dynamic'))
    modules = db.relationship('Module', secondary=user_modules, backref=db.backref('users', lazy='dynamic'))

    def set_password(self, password):
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')

    def check_password(self, password):
        return bcrypt.check_password_hash(self.password_hash, password)
    
    def get_role_names(self):
        return [role.name for role in self.roles]
    
    def has_role(self, role_name):
        return role_name in self.get_role_names()
    
    def get_module_names(self):
        return [module.name for module in self.modules]
    
    def has_module_access(self, module_name):
        role = Role.query.get(self.role_id)
        if role and role.name == 'admin':
            return True
        if role and role.name == module_name:
            return True
        return module_name in self.get_module_names()
    
    def get_accessible_modules(self):
        role = Role.query.get(self.role_id)
        accessible = set()
        if role:
            if role.name == 'admin':
                all_modules = Module.query.all()
                accessible = set(m.name for m in all_modules)
            else:
                accessible.add(role.name)
        for module in self.modules:
            accessible.add(module.name)
        return list(accessible)

# PASSWORD RESET TOKENS
class PasswordResetToken(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    token = db.Column(db.String(6), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)
    expires_at = db.Column(db.DateTime, nullable=False)
    used = db.Column(db.Boolean, default=False)
    
    user = db.relationship('User', backref='reset_tokens')

# PASSWORD CHANGE NOTIFICATIONS
class PasswordChangeNotification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    username = db.Column(db.String(50))
    ip_address = db.Column(db.String(50))
    timestamp = db.Column(db.DateTime, default=datetime.now)
    read = db.Column(db.Boolean, default=False)
    
    user = db.relationship('User', backref='password_notifications')

# STUDENTS
class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100))
    grade_level = db.Column(db.String(20))
    section = db.Column(db.String(50))
    year_enrolled = db.Column(db.String(10))
    guardian_contact = db.Column(db.String(20))

    date_of_birth = db.Column(db.String(20))
    father_name = db.Column(db.String(100))
    father_contact = db.Column(db.String(50))
    mother_name = db.Column(db.String(100))
    mother_contact = db.Column(db.String(50))

    subjects_json = db.Column(db.Text)
    schedule_json = db.Column(db.Text)
    extra_notes = db.Column(db.Text)

    def get_subjects(self):
        try:
            return json.loads(self.subjects_json) if self.subjects_json else []
        except Exception:
            return []

    def set_subjects(self, subjects_list):
        self.subjects_json = json.dumps(subjects_list, ensure_ascii=False)

    def get_schedule(self):
        try:
            return json.loads(self.schedule_json) if self.schedule_json else []
        except Exception:
            return []

    def set_schedule(self, schedule_list):
        self.schedule_json = json.dumps(schedule_list, ensure_ascii=False)

# EMPLOYEES
class Employee(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    position = db.Column(db.String(50))
    salary = db.Column(db.Float)
    hire_date = db.Column(db.Date)

# ATTENDANCE
class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    employee_name = db.Column(db.String(100))
    department = db.Column(db.String(100))
    grade_level = db.Column(db.String(20))
    section = db.Column(db.String(50))
    checkin_time = db.Column(db.DateTime, default=datetime.now)
    checkout_time = db.Column(db.DateTime)
    status = db.Column(db.String(20))
    device_id = db.Column(db.String(50))
    sms_status = db.Column(db.String(10))

    user = db.relationship('User', backref='attendances')

# PAYROLL
class Payroll(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    emp_id = db.Column(db.Integer, db.ForeignKey('employee.id'))
    period_start = db.Column(db.Date)
    period_end = db.Column(db.Date)
    base_salary = db.Column(db.Float)
    deductions = db.Column(db.Float)
    net_pay = db.Column(db.Float)
    status = db.Column(db.String(20), default='pending')  # Add this line

# TRANSACTIONS
class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'))
    amount = db.Column(db.Float)
    purpose = db.Column(db.String(100))
    receipt_no = db.Column(db.String(50))
    txn_date = db.Column(db.DateTime, default=datetime.now)

# AUDIT LOGS
class AuditTrail(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    username = db.Column(db.String(50))
    ip_address = db.Column(db.String(50))
    action = db.Column(db.String(200))
    module = db.Column(db.String(50))
    details = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.now)

    user = db.relationship('User', backref='audit_trails')

# TRANSACTION EDIT REQUESTS
class TransactionEditRequest(db.Model):
    __tablename__ = 'transaction_edit_request'

    id = db.Column(db.Integer, primary_key=True)

    transaction_id = db.Column(db.Integer, db.ForeignKey('transaction.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    reason = db.Column(db.Text, nullable=False)
    requested_at = db.Column(db.DateTime, default=datetime.utcnow)
    requested_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    reviewed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    reviewed_at = db.Column(db.DateTime)

    status = db.Column(db.String(20), default='pending')
    admin_notes = db.Column(db.Text)

    transaction = db.relationship('Transaction', backref='edit_requests')
    requester = db.relationship('User', foreign_keys=[requested_by], backref='edit_requests_made')
    reviewer = db.relationship('User', foreign_keys=[reviewed_by], backref='edit_requests_reviewed')

    def to_dict(self):
        return {
            'id': self.id,
            'transaction_id': self.transaction_id,
            'requested_by': self.requested_by,
            'requester_name': self.requester.username if self.requester else 'Unknown',
            'requested_at': self.requested_at.strftime('%Y-%m-%d %H:%M:%S'),
            'reason': self.reason,
            'status': self.status,
            'reviewed_by': self.reviewed_by,
            'reviewer_name': self.reviewer.username if self.reviewer else None,
            'reviewed_at': self.reviewed_at.strftime('%Y-%m-%d %H:%M:%S') if self.reviewed_at else None,
            'admin_notes': self.admin_notes,
            'transaction': self._get_transaction_data()
        }

    def _get_transaction_data(self):
        if not self.transaction:
            return None
        student = Student.query.get(self.transaction.student_id)
        return {
            'id': self.transaction.id,
            'student_name': student.full_name if student else 'Unknown',
            'amount': float(self.transaction.amount),
            'txn_date': self.transaction.txn_date.strftime('%Y-%m-%d'),
            'purpose': self.transaction.purpose,
            'receipt_no': self.transaction.receipt_no
        }


# PAYROLL EDIT REQUESTS
class PayrollEditRequest(db.Model):
    __tablename__ = 'payroll_edit_request'

    id = db.Column(db.Integer, primary_key=True)

    payroll_id = db.Column(db.Integer, db.ForeignKey('payroll.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    reason = db.Column(db.Text, nullable=False)
    requested_at = db.Column(db.DateTime, default=datetime.utcnow)
    requested_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    reviewed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    reviewed_at = db.Column(db.DateTime)

    status = db.Column(db.String(20), default='pending')
    admin_notes = db.Column(db.Text)

    payroll = db.relationship('Payroll', backref='edit_requests')
    requester = db.relationship('User', foreign_keys=[requested_by], backref='payroll_edit_requests_made')
    reviewer = db.relationship('User', foreign_keys=[reviewed_by], backref='payroll_edit_requests_reviewed')

    def to_dict(self):
        return {
            'id': self.id,
            'payroll_id': self.payroll_id,
            'request_type': 'payroll',
            'requested_by': self.requested_by,
            'requester_name': self.requester.username if self.requester else 'Unknown',
            'requested_at': self.requested_at.strftime('%Y-%m-%d %H:%M:%S'),
            'reason': self.reason,
            'status': self.status,
            'reviewed_by': self.reviewed_by,
            'reviewer_name': self.reviewer.username if self.reviewer else None,
            'reviewed_at': self.reviewed_at.strftime('%Y-%m-%d %H:%M:%S') if self.reviewed_at else None,
            'admin_notes': self.admin_notes,
            'payroll': self._get_payroll_data()
        }

    def _get_payroll_data(self):
        if not self.payroll:
            return None
        employee = Employee.query.get(self.payroll.emp_id)
        return {
            'id': self.payroll.id,
            'employee_name': employee.name if employee else 'Unknown',
            'employee_position': employee.position if employee else '',
            'period_start': self.payroll.period_start.strftime('%Y-%m-%d') if self.payroll.period_start else '',
            'period_end': self.payroll.period_end.strftime('%Y-%m-%d') if self.payroll.period_end else '',
            'base_salary': float(self.payroll.base_salary) if self.payroll.base_salary else 0,
            'deductions': float(self.payroll.deductions) if self.payroll.deductions else 0,
            'net_pay': float(self.payroll.net_pay) if self.payroll.net_pay else 0,
            'status': self.payroll.status
        }
