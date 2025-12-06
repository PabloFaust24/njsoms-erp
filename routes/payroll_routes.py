from flask import Blueprint, request, jsonify
from models import db, Payroll, Employee
from datetime import datetime, timedelta
from sqlalchemy import extract, func

payroll = Blueprint('payroll', __name__)

@payroll.route('/payroll/mark-paid/<int:payroll_id>', methods=['PUT'])
def mark_payroll_paid(payroll_id):
    """Mark a payroll record as paid"""
    try:
        payroll_record = Payroll.query.get(payroll_id)
        if not payroll_record:
            return jsonify({'success': False, 'error': 'Payroll record not found'}), 404
        
        payroll_record.status = 'paid'
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Payroll marked as paid successfully'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# ===================== EMPLOYEE ROUTES =====================

@payroll.route('/employees/list', methods=['GET'])
def list_employees():
    """Get all employees"""
    try:
        search_query = request.args.get('q', '').strip()
        
        if search_query:
            employees = Employee.query.filter(
                Employee.name.ilike(f'%{search_query}%')
            ).all()
        else:
            employees = Employee.query.all()
        
        result = []
        for emp in employees:
            result.append({
                'id': emp.id,
                'name': emp.name,
                'position': emp.position or '',
                'salary': float(emp.salary) if emp.salary else 0,
                'hire_date': emp.hire_date.strftime('%Y-%m-%d') if emp.hire_date else ''
            })
        
        return jsonify({'success': True, 'employees': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@payroll.route('/employees/add', methods=['POST'])
def add_employee():
    """Add a new employee"""
    try:
        data = request.get_json()
        
        if not data.get('name'):
            return jsonify({'success': False, 'error': 'Employee name is required'}), 400
        
        hire_date = None
        if data.get('hire_date'):
            try:
                hire_date = datetime.strptime(data['hire_date'], '%Y-%m-%d').date()
            except:
                pass
        
        new_employee = Employee(
            name=data['name'].strip(),
            position=data.get('position', '').strip(),
            salary=float(data.get('salary', 0)),
            hire_date=hire_date
        )
        
        db.session.add(new_employee)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Employee {data["name"]} added successfully',
            'employee_id': new_employee.id
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@payroll.route('/employees/update/<int:employee_id>', methods=['PUT'])
def update_employee(employee_id):
    """Update employee information"""
    try:
        employee = Employee.query.get(employee_id)
        if not employee:
            return jsonify({'success': False, 'error': 'Employee not found'}), 404
        
        data = request.get_json()
        
        if 'name' in data:
            employee.name = data['name'].strip()
        if 'position' in data:
            employee.position = data['position'].strip()
        if 'salary' in data:
            employee.salary = float(data['salary'])
        if 'hire_date' in data and data['hire_date']:
            try:
                employee.hire_date = datetime.strptime(data['hire_date'], '%Y-%m-%d').date()
            except:
                pass
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Employee updated successfully'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@payroll.route('/employees/delete/<int:employee_id>', methods=['DELETE'])
def delete_employee(employee_id):
    """Delete an employee"""
    try:
        employee = Employee.query.get(employee_id)
        if not employee:
            return jsonify({'success': False, 'error': 'Employee not found'}), 404
        
        db.session.delete(employee)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Employee deleted successfully'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


# ===================== PAYROLL ROUTES =====================

@payroll.route('/payroll/list', methods=['GET'])
def list_payroll():
    """Get all payroll records"""
    try:
        # Optional filters
        employee_id = request.args.get('employee_id')
        month = request.args.get('month')  # Format: YYYY-MM
        
        query = Payroll.query
        
        if employee_id:
            query = query.filter(Payroll.emp_id == employee_id)
        
        if month:
            try:
                year, month_num = month.split('-')
                query = query.filter(
                    extract('year', Payroll.period_start) == int(year),
                    extract('month', Payroll.period_start) == int(month_num)
                )
            except:
                pass
        
        payrolls = query.order_by(Payroll.period_start.desc()).all()
        
        result = []
        for pr in payrolls:
            employee = Employee.query.get(pr.emp_id)
            result.append({
    'id': pr.id,
    'emp_id': pr.emp_id,
    'employee_name': employee.name if employee else 'Unknown',
    'position': employee.position if employee else '',
    'period_start': pr.period_start.strftime('%Y-%m-%d') if pr.period_start else '',
    'period_end': pr.period_end.strftime('%Y-%m-%d') if pr.period_end else '',
    'base_salary': float(pr.base_salary) if pr.base_salary else 0,
    'deductions': float(pr.deductions) if pr.deductions else 0,
    'net_pay': float(pr.net_pay) if pr.net_pay else 0,
    'status': pr.status if pr.status else 'pending'  # Add this line
})
        
        return jsonify({'success': True, 'payrolls': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@payroll.route('/payroll/compute', methods=['POST'])
def compute_payroll():
    """Compute and save payroll"""
    try:
        data = request.get_json()
        
        emp_id = data.get('emp_id')
        if not emp_id:
            return jsonify({'success': False, 'error': 'Employee ID is required'}), 400
        
        emp = Employee.query.get(emp_id)
        if not emp:
            return jsonify({'success': False, 'error': 'Employee not found'}), 404
        
        if not emp.salary:
            return jsonify({'success': False, 'error': 'Employee has no salary set'}), 400
        
        # Parse dates
        try:
            period_start = datetime.strptime(data['period_start'], "%Y-%m-%d").date()
            period_end = datetime.strptime(data['period_end'], "%Y-%m-%d").date()
        except:
            return jsonify({'success': False, 'error': 'Invalid date format. Use YYYY-MM-DD'}), 400
        
        if period_end < period_start:
            return jsonify({'success': False, 'error': 'End date must be after start date'}), 400
        
        # Check for duplicate payroll
        existing = Payroll.query.filter(
            Payroll.emp_id == emp_id,
            Payroll.period_start == period_start,
            Payroll.period_end == period_end
        ).first()
        
        if existing:
            return jsonify({'success': False, 'error': 'Payroll for this period already exists'}), 400
        
        deductions = float(data.get('deductions', 0))
        base_salary = float(emp.salary)
        net_pay = base_salary - deductions
        
        if net_pay < 0:
            return jsonify({'success': False, 'error': 'Deductions cannot exceed base salary'}), 400
        
        record = Payroll(
            emp_id=emp.id,
            period_start=period_start,
            period_end=period_end,
            base_salary=base_salary,
            deductions=deductions,
            net_pay=net_pay
        )
        
        db.session.add(record)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Payroll computed for {emp.name}',
            'payroll_id': record.id,
            'net_pay': net_pay
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@payroll.route('/payroll/delete/<int:payroll_id>', methods=['DELETE'])
def delete_payroll(payroll_id):
    """Delete a payroll record"""
    try:
        payroll_record = Payroll.query.get(payroll_id)
        if not payroll_record:
            return jsonify({'success': False, 'error': 'Payroll record not found'}), 404
        
        db.session.delete(payroll_record)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Payroll record deleted successfully'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@payroll.route('/payroll/summary', methods=['GET'])
def payroll_summary():
    """Get payroll summary statistics"""
    try:
        # Total employees
        total_employees = Employee.query.count()
        
        # Total payroll this month
        today = datetime.now()
        current_month_payroll = db.session.query(
            func.sum(Payroll.net_pay)
        ).filter(
            extract('year', Payroll.period_start) == today.year,
            extract('month', Payroll.period_start) == today.month
        ).scalar() or 0
        
        # Total payroll all time
        total_payroll = db.session.query(
            func.sum(Payroll.net_pay)
        ).scalar() or 0
        
        # Average salary
        avg_salary = db.session.query(
            func.avg(Employee.salary)
        ).scalar() or 0
        
        # Payroll records count
        payroll_count = Payroll.query.count()
        
        return jsonify({
            'success': True,
            'summary': {
                'total_employees': total_employees,
                'current_month_payroll': float(current_month_payroll),
                'total_payroll': float(total_payroll),
                'average_salary': float(avg_salary),
                'payroll_records': payroll_count
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500