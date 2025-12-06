from flask import Blueprint, request, jsonify
from models import db, Transaction, Student
from datetime import datetime, timedelta
from sqlalchemy import func, extract

accounting = Blueprint('accounting', __name__)

# ===================== TRANSACTION ROUTES =====================

@accounting.route('/transactions/add', methods=['POST'])
def add_transaction():
    try:
        data = request.get_json()
        
        # Validate required fields
        if not data.get('student_id') or not data.get('amount') or not data.get('purpose'):
            return jsonify({'success': False, 'error': 'Missing required fields'}), 400
        
        # Check if student exists
        student = Student.query.get(data['student_id'])
        if not student:
            return jsonify({'success': False, 'error': 'Student not found'}), 404
        
        txn = Transaction(
            student_id=data['student_id'],
            amount=float(data['amount']),
            purpose=data['purpose'],
            receipt_no=data.get('receipt_no', ''),
            txn_date=datetime.now()
        )
        db.session.add(txn)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Transaction recorded successfully',
            'transaction_id': txn.id
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@accounting.route('/transactions/list', methods=['GET'])
def list_transactions():
    try:
        # Get query parameters for filtering
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        student_id = request.args.get('student_id')
        purpose = request.args.get('purpose')
        
        query = Transaction.query
        
        # Apply filters
        if start_date:
            query = query.filter(Transaction.txn_date >= datetime.strptime(start_date, '%Y-%m-%d'))
        if end_date:
            end_datetime = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(Transaction.txn_date < end_datetime)
        if student_id:
            query = query.filter(Transaction.student_id == student_id)
        if purpose:
            query = query.filter(Transaction.purpose.ilike(f'%{purpose}%'))
        
        transactions = query.order_by(Transaction.txn_date.desc()).all()
        
        result = []
        for txn in transactions:
            student = Student.query.get(txn.student_id)
            result.append({
                'id': txn.id,
                'student_id': txn.student_id,
                'student_name': student.full_name if student else 'Unknown',
                'amount': txn.amount,
                'purpose': txn.purpose,
                'receipt_no': txn.receipt_no or '',
                'txn_date': txn.txn_date.strftime('%Y-%m-%d %H:%M:%S') if txn.txn_date else ''
            })
        
        return jsonify({'success': True, 'transactions': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@accounting.route('/transactions/delete/<int:txn_id>', methods=['DELETE'])
def delete_transaction(txn_id):
    try:
        txn = Transaction.query.get(txn_id)
        if not txn:
            return jsonify({'success': False, 'error': 'Transaction not found'}), 404
        
        db.session.delete(txn)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Transaction deleted successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@accounting.route('/transactions/update/<int:txn_id>', methods=['PUT'])
def update_transaction(txn_id):
    try:
        txn = Transaction.query.get(txn_id)
        if not txn:
            return jsonify({'success': False, 'error': 'Transaction not found'}), 404
        
        data = request.get_json()
        
        if 'amount' in data:
            txn.amount = float(data['amount'])
        if 'purpose' in data:
            txn.purpose = data['purpose']
        if 'receipt_no' in data:
            txn.receipt_no = data['receipt_no']
        
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Transaction updated successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


# ===================== REPORTS & ANALYTICS =====================

@accounting.route('/reports/summary', methods=['GET'])
def get_summary():
    try:
        # Get date range from query params (default: current month)
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        query = Transaction.query
        
        if start_date:
            query = query.filter(Transaction.txn_date >= datetime.strptime(start_date, '%Y-%m-%d'))
        if end_date:
            end_datetime = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(Transaction.txn_date < end_datetime)
        
        # Calculate totals
        total_revenue = db.session.query(func.sum(Transaction.amount)).filter(
            Transaction.id.in_([t.id for t in query.all()])
        ).scalar() or 0
        
        total_transactions = query.count()
        
        # Average transaction
        avg_transaction = total_revenue / total_transactions if total_transactions > 0 else 0
        
        # Group by purpose (top 5)
        purpose_breakdown = db.session.query(
            Transaction.purpose,
            func.sum(Transaction.amount).label('total'),
            func.count(Transaction.id).label('count')
        ).group_by(Transaction.purpose).order_by(func.sum(Transaction.amount).desc()).limit(5).all()
        
        purpose_data = [
            {'purpose': p.purpose, 'total': float(p.total), 'count': p.count}
            for p in purpose_breakdown
        ]
        
        # Monthly breakdown (last 6 months)
        six_months_ago = datetime.now() - timedelta(days=180)
        monthly_data = db.session.query(
            extract('year', Transaction.txn_date).label('year'),
            extract('month', Transaction.txn_date).label('month'),
            func.sum(Transaction.amount).label('total')
        ).filter(Transaction.txn_date >= six_months_ago).group_by('year', 'month').order_by('year', 'month').all()
        
        monthly_breakdown = [
            {'month': f"{int(m.year)}-{int(m.month):02d}", 'total': float(m.total)}
            for m in monthly_data
        ]
        
        return jsonify({
            'success': True,
            'summary': {
                'total_revenue': float(total_revenue),
                'total_transactions': total_transactions,
                'average_transaction': float(avg_transaction),
                'purpose_breakdown': purpose_data,
                'monthly_breakdown': monthly_breakdown
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@accounting.route('/students/search', methods=['GET'])
def search_students():
    try:
        query = request.args.get('q', '').strip()
        
        if not query:
            students = Student.query.limit(20).all()
        else:
            students = Student.query.filter(
                Student.full_name.ilike(f'%{query}%')
            ).limit(20).all()
        
        result = [
            {
                'id': s.id,
                'full_name': s.full_name,
                'grade_level': s.grade_level or '',
                'section': s.section or ''
            }
            for s in students
        ]
        
        return jsonify({'success': True, 'students': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@accounting.route('/reports/export', methods=['GET'])
def export_transactions():
    """Export transactions as CSV data"""
    try:
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        query = Transaction.query
        
        if start_date:
            query = query.filter(Transaction.txn_date >= datetime.strptime(start_date, '%Y-%m-%d'))
        if end_date:
            end_datetime = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(Transaction.txn_date < end_datetime)
        
        transactions = query.order_by(Transaction.txn_date.desc()).all()
        
        # Build CSV data
        csv_data = "Date,Receipt No,Student Name,Grade Level,Purpose,Amount\n"
        
        for txn in transactions:
            student = Student.query.get(txn.student_id)
            student_name = student.full_name if student else 'Unknown'
            grade_level = student.grade_level if student else ''
            date_str = txn.txn_date.strftime('%Y-%m-%d %H:%M') if txn.txn_date else ''
            
            csv_data += f'"{date_str}","{txn.receipt_no or ""}","{student_name}","{grade_level}","{txn.purpose}",{txn.amount}\n'
        
        return jsonify({'success': True, 'csv_data': csv_data})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500